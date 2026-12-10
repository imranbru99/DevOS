"""Studio harmonic alert chimes and natural DevOS voice synthesis for Reminders.

Generates warm polyphonic stereo WAV chimes in pure Python (no external audio
assets needed) and speaks the reminder title using DevOS's neural voice
(edge-tts in ~/.local/share/devos/tts-venv, respecting voice_prefs gender) with
automatic English/Bangla detection and offline espeak-ng/spd-say fallback.
"""
from __future__ import annotations

import hashlib
import math
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import wave

SAMPLE_RATE = 44100
_BENGALI_RE = re.compile(r"[\u0980-\u09FF]")
_TTS_VENV = Path.home() / ".local/share/devos/tts-venv"

_EDGE_VOICES = {
    ("en", "female"): "en-US-JennyNeural",
    ("en", "male"): "en-US-GuyNeural",
    ("bn", "female"): "bn-BD-NabanitaNeural",
    ("bn", "male"): "bn-BD-PradeepNeural",
}

SOUND_LABELS = {
    "aurora": "Aurora Chime",
    "crystal": "Crystal Bell",
    "soft": "Soft Pulse",
}

# Active playback tracking so Dismiss immediately stops both chime and voice.
_PLAY_LOCK = threading.Lock()
_PLAY_GEN = 0
_ACTIVE_PROCS: list[subprocess.Popen] = []


def detect_language(text: str) -> str:
    return "bn" if _BENGALI_RE.search(text or "") else "en"


def build_speech_text(title: str, language: str | None = None) -> str:
    cleaned = " ".join((title or "").split()).strip()
    if not cleaned:
        return ""
    lang = language or detect_language(cleaned)
    if lang == "bn":
        return f"রিমাইন্ডার। {cleaned}।"
    return f"Reminder. {cleaned}."


def _tts_gender() -> str:
    try:
        assistant_dir = str(Path(__file__).resolve().parent.parent / "assistant")
        if assistant_dir not in sys.path:
            sys.path.insert(0, assistant_dir)
        import voice_prefs  # type: ignore
        g = str(voice_prefs.tts_gender() or "female").lower()
        if g in ("female", "male"):
            return g
    except Exception:
        pass
    return "female"


def cache_dir() -> Path:
    base = Path(os.environ.get("XDG_CACHE_HOME") or (Path.home() / ".cache"))
    folder = base / "devos/reminders"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _render_notes(notes: list[tuple[float, float, float, float, float]], total_s: float) -> bytes:
    """Synthesize warm polyphonic harmonic chime notes into 16-bit stereo PCM.

    Each note tuple is (start_s, freq_hz, duration_s, gain, pan[-1..1]).
    """
    n_frames = int(SAMPLE_RATE * total_s)
    left = [0.0] * n_frames
    right = [0.0] * n_frames

    for start_s, freq, dur_s, gain, pan in notes:
        i0 = max(0, int(start_s * SAMPLE_RATE))
        i1 = min(n_frames, int((start_s + dur_s) * SAMPLE_RATE))
        pan_l = math.cos((pan + 1.0) * math.pi * 0.25)
        pan_r = math.sin((pan + 1.0) * math.pi * 0.25)
        attack = 0.008
        for i in range(i0, i1):
            t = (i - i0) / SAMPLE_RATE
            env = (t / attack) if t < attack else math.exp(-3.4 * (t - attack) / max(0.05, dur_s))
            if t > dur_s - 0.04:
                env *= max(0.0, (dur_s - t) / 0.04)
            # Fundamental + warm octave + subtle crystalline 3rd harmonic.
            sample = (
                0.70 * math.sin(2.0 * math.pi * freq * t)
                + 0.22 * math.sin(2.0 * math.pi * (freq * 2.0) * t) * math.exp(-2.0 * t)
                + 0.08 * math.sin(2.0 * math.pi * (freq * 3.0) * t) * math.exp(-4.5 * t)
            ) * env * gain
            left[i] += sample * pan_l
            right[i] += sample * pan_r

    peak = max(max((abs(v) for v in left), default=1.0), max((abs(v) for v in right), default=1.0), 1e-6)
    scale = min(1.0, 0.88 / peak) * 32767.0
    out = bytearray(n_frames * 4)
    pack = struct.pack_into
    for i in range(n_frames):
        lv = int(max(-32767, min(32767, left[i] * scale)))
        rv = int(max(-32767, min(32767, right[i] * scale)))
        pack("<hh", out, i * 4, lv, rv)
    return bytes(out)


def chime_wav_path(style: str = "aurora", directory: Path | None = None) -> Path:
    """Return path to a cached stereo 44.1kHz WAV chime, generating it once."""
    chosen = style if style in SOUND_LABELS else "aurora"
    folder = directory if directory is not None else cache_dir()
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"chime-{chosen}-v1.wav"
    if target.is_file() and target.stat().st_size > 1024:
        return target

    if chosen == "crystal":
        # Silvery E-major shimmer bell
        notes = [
            (0.00, 659.25, 1.35, 0.72, -0.25),  # E5
            (0.14, 987.77, 1.30, 0.65, 0.20),   # B5
            (0.28, 1318.51, 1.55, 0.62, 0.00),  # E6
            (0.62, 987.77, 1.20, 0.45, -0.15),  # B5
            (0.76, 1318.51, 1.65, 0.68, 0.15),  # E6
        ]
        total_s = 2.45
    elif chosen == "soft":
        # Gentle warm marimba double pulse
        notes = [
            (0.00, 392.00, 0.90, 0.72, -0.20),  # G4
            (0.12, 587.33, 0.95, 0.68, 0.20),   # D5
            (0.24, 783.99, 1.15, 0.62, 0.00),   # G5
            (0.65, 587.33, 0.95, 0.55, -0.15),  # D5
            (0.77, 783.99, 1.35, 0.68, 0.15),   # G5
        ]
        total_s = 2.15
    else:
        # Aurora Chime: lush major-9th ascending glass bell arpeggio
        notes = [
            (0.00, 523.25, 1.45, 0.70, -0.30),  # C5
            (0.12, 659.25, 1.40, 0.68, -0.10),  # E5
            (0.24, 783.99, 1.45, 0.68, 0.10),   # G5
            (0.36, 987.77, 1.50, 0.62, 0.28),   # B5
            (0.50, 1174.66, 1.80, 0.66, 0.00),  # D6
            (0.95, 783.99, 1.25, 0.45, -0.15),  # G5 echo
            (1.08, 1046.50, 1.65, 0.65, 0.15),  # C6 resolve
        ]
        total_s = 2.75

    pcm = _render_notes(notes, total_s)
    fd, tmp = tempfile.mkstemp(prefix=".chime-", suffix=".wav", dir=str(folder))
    os.close(fd)
    try:
        with wave.open(tmp, "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(SAMPLE_RATE)
            wf.writeframes(pcm)
        os.replace(tmp, target)
    finally:
        if os.path.exists(tmp):
            try:
                os.unlink(tmp)
            except OSError:
                pass
    return target


def stop_playback() -> None:
    """Immediately stop any currently playing chime or voice announcement."""
    global _PLAY_GEN
    with _PLAY_LOCK:
        _PLAY_GEN += 1
        procs = list(_ACTIVE_PROCS)
        _ACTIVE_PROCS.clear()
    for proc in procs:
        try:
            proc.terminate()
        except OSError:
            pass
    for proc in procs:
        try:
            proc.wait(timeout=0.5)
        except Exception:
            try:
                proc.kill()
            except OSError:
                pass


def _begin_session() -> int:
    global _PLAY_GEN
    stop_playback()
    with _PLAY_LOCK:
        _PLAY_GEN += 1
        return _PLAY_GEN


def _is_cancelled(gen: int) -> bool:
    with _PLAY_LOCK:
        return gen != _PLAY_GEN


def _run_tracked(cmd: list[str], gen: int, timeout: float = 30.0) -> int:
    if _is_cancelled(gen):
        return -1
    try:
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except OSError:
        return -1
    with _PLAY_LOCK:
        if gen != _PLAY_GEN:
            try:
                proc.terminate()
            except OSError:
                pass
            return -1
        _ACTIVE_PROCS.append(proc)
    try:
        return proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            proc.terminate()
        except OSError:
            pass
        return -1
    finally:
        with _PLAY_LOCK:
            if proc in _ACTIVE_PROCS:
                _ACTIVE_PROCS.remove(proc)


def _audio_player_command(audio_path: Path) -> list[str] | None:
    suffix = audio_path.suffix.lower()
    if suffix == ".wav":
        for tool, args in (
            ("paplay", [str(audio_path)]),
            ("pw-play", [str(audio_path)]),
            ("ffplay", ["-nodisp", "-autoexit", "-loglevel", "quiet", str(audio_path)]),
            ("aplay", ["-q", str(audio_path)]),
        ):
            exe = shutil.which(tool)
            if exe:
                return [exe, *args]
    else:
        for tool, args in (
            ("ffplay", ["-nodisp", "-autoexit", "-loglevel", "quiet", str(audio_path)]),
            ("paplay", [str(audio_path)]),
            ("pw-play", [str(audio_path)]),
            ("mpg123", ["-q", str(audio_path)]),
        ):
            exe = shutil.which(tool)
            if exe:
                return [exe, *args]
    return None


def _play_file(audio_path: Path, gen: int, timeout: float = 25.0) -> bool:
    cmd = _audio_player_command(audio_path)
    if not cmd:
        return False
    return _run_tracked(cmd, gen, timeout=timeout) == 0


def _speak_edge_tts(text: str, language: str, gender: str, gen: int) -> bool:
    py = _TTS_VENV / "bin/python"
    if not py.is_file() or not _audio_player_command(Path("sample.mp3")):
        return False
    voice = _EDGE_VOICES.get((language, gender), _EDGE_VOICES[("en", "female")])
    key = hashlib.sha256(f"{voice}\0{text}".encode("utf-8")).hexdigest()[:24]
    folder = cache_dir() / "voice"
    folder.mkdir(parents=True, exist_ok=True)
    clip = folder / f"{key}.mp3"
    if not (clip.is_file() and clip.stat().st_size > 64):
        fd, tmp = tempfile.mkstemp(prefix=".tts-", suffix=".mp3", dir=str(folder))
        os.close(fd)
        synth_script = (
            "import asyncio, sys, edge_tts\n"
            "async def main():\n"
            "    c = edge_tts.Communicate(sys.argv[1], sys.argv[2], rate='-4%')\n"
            "    await c.save(sys.argv[3])\n"
            "asyncio.run(main())\n"
        )
        try:
            rc = _run_tracked([str(py), "-c", synth_script, text, voice, tmp], gen, timeout=14.0)
            if rc != 0 or _is_cancelled(gen) or not os.path.isfile(tmp) or os.path.getsize(tmp) < 64:
                return False
            os.replace(tmp, clip)
        finally:
            if os.path.exists(tmp):
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
    return _play_file(clip, gen, timeout=30.0)


def _speak_offline(text: str, language: str, gender: str, gen: int) -> bool:
    espeak = shutil.which("espeak-ng") or shutil.which("espeak")
    if espeak:
        variant = "+f3" if gender == "female" else "+m3"
        voice = ("bn" if language == "bn" else "en-us") + variant
        speed = "112" if language == "bn" else "148"
        pitch = "58" if gender == "female" else "42"
        return _run_tracked([espeak, "-v", voice, "-s", speed, "-p", pitch, "-a", "185", text], gen, timeout=25.0) == 0
    spd = shutil.which("spd-say")
    if spd:
        lang_flag = "bn" if language == "bn" else "en"
        return _run_tracked([spd, "-l", lang_flag, "-t", gender, "-w", text], gen, timeout=25.0) == 0
    return False


def play_alert(title: str, *, sound: str = "aurora", speak: bool = True) -> None:
    """Play the harmonic chime, then speak the reminder title in DevOS's voice."""
    gen = _begin_session()
    try:
        wav = chime_wav_path(sound)
        _play_file(wav, gen, timeout=10.0)
    except OSError:
        pass
    if not speak or _is_cancelled(gen):
        return
    time.sleep(0.22)
    if _is_cancelled(gen):
        return
    lang = detect_language(title)
    spoken = build_speech_text(title, lang)
    if not spoken:
        return
    gender = _tts_gender()
    if _speak_edge_tts(spoken, lang, gender, gen):
        return
    if _is_cancelled(gen):
        return
    _speak_offline(spoken, lang, gender, gen)


def play_alert_async(title: str, *, sound: str = "aurora", speak: bool = True, on_done=None) -> threading.Thread:
    def _worker():
        try:
            play_alert(title, sound=sound, speak=speak)
        finally:
            if callable(on_done):
                try:
                    on_done()
                except Exception:
                    pass

    thread = threading.Thread(target=_worker, daemon=True)
    thread.start()
    return thread
