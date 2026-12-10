"""Studio harmonic alert chimes and natural DevOS voice synthesis for Reminders.

Generates lush polyphonic stereo 44.1 kHz WAV chimes with stereo chorus shimmer
and gentle acoustic reverb purely in Python (no external sound assets needed),
then speaks the reminder title using DevOS's neural voice (edge-tts respecting
voice_prefs gender) with automatic English/Bangla detection and offline fallback.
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
    "aurora": "Celestial Chime",
    "crystal": "Golden Bell",
    "soft": "Velvet Marimba",
    "focus": "Focus Signal",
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


def _render_notes(
    notes: list[tuple[float, float, float, float, float]],
    total_s: float,
    *,
    overtones: tuple[tuple[float, float, float], ...] = ((1.0, 0.66, 0.0), (2.0, 0.22, 1.8), (3.0, 0.09, 4.2), (4.0, 0.03, 6.5)),
    detune_hz: float = 0.9,
) -> bytes:
    """Synthesize warm polyphonic stereo chimes with shimmer chorus and reverb tail.

    Each note tuple is (start_s, freq_hz, duration_s, gain, pan[-1..1]).
    """
    n_frames = int(SAMPLE_RATE * total_s)
    left = [0.0] * n_frames
    right = [0.0] * n_frames
    two_pi = 2.0 * math.pi

    for start_s, freq, dur_s, gain, pan in notes:
        i0 = max(0, int(start_s * SAMPLE_RATE))
        i1 = min(n_frames, int((start_s + dur_s) * SAMPLE_RATE))
        pan_l = math.cos((pan + 1.0) * math.pi * 0.25)
        pan_r = math.sin((pan + 1.0) * math.pi * 0.25)
        attack = 0.009
        inv_dur = 1.0 / max(0.08, dur_s)
        for i in range(i0, i1):
            t = (i - i0) / SAMPLE_RATE
            env = (t / attack) if t < attack else math.exp(-3.1 * (t - attack) * inv_dur)
            if t > dur_s - 0.05:
                env *= max(0.0, (dur_s - t) / 0.05)
            sig_l = 0.0
            sig_r = 0.0
            for mult, weight, damp in overtones:
                w = weight * math.exp(-damp * t) if damp else weight
                base_f = freq * mult
                if detune_hz and mult == 1.0:
                    sig_l += w * math.sin(two_pi * (base_f - detune_hz * 0.5) * t)
                    sig_r += w * math.sin(two_pi * (base_f + detune_hz * 0.5) * t)
                else:
                    v = w * math.sin(two_pi * base_f * t)
                    sig_l += v
                    sig_r += v
            amp = env * gain
            left[i] += sig_l * amp * pan_l
            right[i] += sig_r * amp * pan_r

    # Subtle stereo acoustic room reflection (115 ms cross-tap + 220 ms tail).
    d1 = int(0.115 * SAMPLE_RATE)
    d2 = int(0.220 * SAMPLE_RATE)
    for i in range(d1, n_frames):
        left[i] += 0.20 * right[i - d1]
        right[i] += 0.20 * left[i - d1]
    for i in range(d2, n_frames):
        left[i] += 0.11 * left[i - d2]
        right[i] += 0.11 * right[i - d2]

    peak = max(max((abs(v) for v in left), default=1.0), max((abs(v) for v in right), default=1.0), 1e-6)
    scale = (0.94 / peak) * 32767.0
    out = bytearray(n_frames * 4)
    pack = struct.pack_into
    for i in range(n_frames):
        lv = int(max(-32767, min(32767, left[i] * scale)))
        rv = int(max(-32767, min(32767, right[i] * scale)))
        pack("<hh", out, i * 4, lv, rv)
    return bytes(out)


def chime_wav_path(style: str = "aurora", directory: Path | None = None) -> Path:
    """Return path to a cached stereo 44.1 kHz WAV chime, generating it once."""
    chosen = style if style in SOUND_LABELS else "aurora"
    folder = directory if directory is not None else cache_dir()
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"chime-{chosen}-v2.wav"
    if target.is_file() and target.stat().st_size > 1024:
        return target

    if chosen == "crystal":
        # Golden Bell: resonant E-major shimmer bell with shimmering bell partials
        notes = [
            (0.00, 659.25, 1.60, 0.72, -0.25),   # E5
            (0.14, 987.77, 1.55, 0.66, 0.22),    # B5
            (0.28, 1318.51, 1.75, 0.62, 0.00),   # E6
            (0.68, 987.77, 1.35, 0.48, -0.18),   # B5
            (0.82, 1318.51, 1.85, 0.68, 0.18),   # E6
            (0.84, 1661.22, 1.70, 0.38, 0.00),   # G#6 shimmer
        ]
        pcm = _render_notes(
            notes,
            2.75,
            overtones=((1.0, 0.62, 0.0), (2.0, 0.24, 1.4), (2.756, 0.09, 3.2), (4.0, 0.05, 5.0)),
            detune_hz=1.2,
        )
    elif chosen == "soft":
        # Velvet Marimba: warm wooden double phrase
        notes = [
            (0.00, 392.00, 0.85, 0.78, -0.24),   # G4
            (0.11, 493.88, 0.90, 0.72, -0.06),   # B4
            (0.22, 587.33, 0.95, 0.72, 0.12),    # D5
            (0.33, 783.99, 1.25, 0.68, 0.26),    # G5
            (0.76, 587.33, 0.95, 0.58, -0.14),   # D5
            (0.88, 783.99, 1.40, 0.70, 0.14),    # G5
        ]
        pcm = _render_notes(
            notes,
            2.35,
            overtones=((1.0, 0.82, 0.0), (2.0, 0.12, 3.8), (4.0, 0.06, 7.5)),
            detune_hz=0.4,
        )
    elif chosen == "focus":
        # Focus Signal: crisp studio chord pulse for meetings / Cloud PC alerts
        notes = [
            (0.00, 523.25, 0.95, 0.70, -0.25),   # C5
            (0.08, 783.99, 1.00, 0.68, 0.25),    # G5
            (0.18, 1174.66, 1.25, 0.66, 0.00),   # D6
            (0.54, 523.25, 1.15, 0.55, -0.20),   # C5
            (0.62, 1046.50, 1.45, 0.72, 0.20),   # C6
            (0.64, 1567.98, 1.55, 0.52, 0.00),   # G6
        ]
        pcm = _render_notes(
            notes,
            2.25,
            overtones=((1.0, 0.68, 0.0), (2.0, 0.22, 2.2), (3.0, 0.10, 4.8)),
            detune_hz=1.0,
        )
    else:
        # Celestial Chime: warm D-major-9 ascending glass celesta + chord resolution
        notes = [
            (0.00, 587.33, 1.55, 0.70, -0.32),   # D5
            (0.12, 739.99, 1.50, 0.66, -0.12),   # F#5
            (0.24, 880.00, 1.55, 0.68, 0.10),    # A5
            (0.36, 1108.73, 1.60, 0.62, 0.28),   # C#6
            (0.50, 1318.51, 1.85, 0.64, 0.00),   # E6
            (0.96, 880.00, 1.45, 0.48, -0.18),   # A5 warm resolve
            (1.06, 1174.66, 1.75, 0.68, 0.18),   # D6 bright resolve
        ]
        pcm = _render_notes(notes, 2.90, detune_hz=1.1)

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
    edge_cli = shutil.which("edge-tts")
    if (not py.is_file() and not edge_cli) or not _audio_player_command(Path("sample.mp3")):
        return False
    voice = _EDGE_VOICES.get((language, gender), _EDGE_VOICES[("en", "female")])
    key = hashlib.sha256(f"{voice}\0{text}".encode("utf-8")).hexdigest()[:24]
    folder = cache_dir() / "voice"
    folder.mkdir(parents=True, exist_ok=True)
    clip = folder / f"{key}.mp3"
    if not (clip.is_file() and clip.stat().st_size > 64):
        fd, tmp = tempfile.mkstemp(prefix=".tts-", suffix=".mp3", dir=str(folder))
        os.close(fd)
        try:
            if py.is_file():
                synth_script = (
                    "import asyncio, sys, edge_tts\n"
                    "async def main():\n"
                    "    c = edge_tts.Communicate(sys.argv[1], sys.argv[2], rate='-4%')\n"
                    "    await c.save(sys.argv[3])\n"
                    "asyncio.run(main())\n"
                )
                rc = _run_tracked([str(py), "-c", synth_script, text, voice, tmp], gen, timeout=14.0)
            else:
                rc = _run_tracked(
                    [str(edge_cli), "--voice", voice, "--rate=-4%", "--text", text, "--write-media", tmp],
                    gen,
                    timeout=14.0,
                )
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
    """Play the studio harmonic chime, then speak the reminder title in DevOS's voice."""
    gen = _begin_session()
    try:
        wav = chime_wav_path(sound)
        _play_file(wav, gen, timeout=10.0)
    except OSError:
        pass
    if not speak or _is_cancelled(gen):
        return
    time.sleep(0.20)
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
