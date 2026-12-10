"""Unit tests for DevOS Reminders (store, chime synthesis, voice, daemon, packaging)."""
from __future__ import annotations

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import wave

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "components/reminders"))

import audio  # noqa: E402
import daemon  # noqa: E402
import store  # noqa: E402


class ReminderStoreTests(unittest.TestCase):
    def test_add_claim_snooze_dismiss_and_clear_lifecycle(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "reminders.json"
            item = store.add_reminder("Join Cloud PC standup", minutes=15, now=1000.0, path=db)
            self.assertEqual(item.title, "Join Cloud PC standup")
            self.assertEqual(item.due_at, 1900.0)
            self.assertEqual(item.status, "pending")
            self.assertTrue(item.speak)

            # Not due before due_at.
            self.assertEqual(store.claim_due_reminders(now=1899.0, path=db), [])

            # Claimed exactly once when due.
            due = store.claim_due_reminders(now=1900.0, path=db)
            self.assertEqual([r.id for r in due], [item.id])
            self.assertEqual(store.claim_due_reminders(now=1905.0, path=db), [])

            # Snoozing puts it back into pending with a new due_at.
            snoozed = store.snooze_reminder(item.id, minutes=10, now=1905.0, path=db)
            self.assertIsNotNone(snoozed)
            self.assertEqual(snoozed.status, "pending")
            self.assertEqual(snoozed.due_at, 2505.0)

            # Dismiss and clear completed.
            self.assertTrue(store.dismiss_reminder(item.id, path=db))
            self.assertEqual(store.clear_completed(path=db), 1)
            self.assertEqual(store.list_reminders(path=db), [])

    def test_rejects_empty_title_and_invalid_duration(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "reminders.json"
            with self.assertRaises(ValueError):
                store.add_reminder("   ", minutes=10, path=db)
            with self.assertRaises(ValueError):
                store.add_reminder("Standup", minutes=0, path=db)
            with self.assertRaises(ValueError):
                store.add_reminder("Standup", minutes=2000, path=db)
            with self.assertRaises(ValueError):
                store.add_reminder("Past", due_at=500.0, now=1000.0, path=db)

    def test_prefs_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "prefs.json"
            self.assertEqual(store.load_prefs(cfg), {"sound": "aurora", "speak": True})
            store.save_prefs(sound="crystal", speak=False, path=cfg)
            self.assertEqual(store.load_prefs(cfg), {"sound": "crystal", "speak": False})


class ReminderAudioAndVoiceTests(unittest.TestCase):
    def test_synthesizes_valid_stereo_44k_wav_for_every_sound(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for style in store.SOUNDS:
                wav = audio.chime_wav_path(style, directory=folder)
                self.assertTrue(wav.is_file())
                with wave.open(str(wav), "rb") as wf:
                    self.assertEqual(wf.getnchannels(), 2)
                    self.assertEqual(wf.getsampwidth(), 2)
                    self.assertEqual(wf.getframerate(), 44100)
                    self.assertGreater(wf.getnframes(), 44100)

    def test_detects_english_and_bangla_speech(self):
        self.assertEqual(audio.detect_language("Join standup"), "en")
        self.assertEqual(audio.build_speech_text("Join standup"), "Reminder. Join standup.")
        self.assertEqual(audio.detect_language("নামাজের সময়"), "bn")
        self.assertEqual(audio.build_speech_text("নামাজের সময়"), "রিমাইন্ডার। নামাজের সময়।")

    def test_play_alert_plays_chime_then_speaks_title_with_offline_fallback(self):
        events = []
        with patch.object(audio, "chime_wav_path", return_value=Path("/tmp/aurora.wav")), \
             patch.object(audio, "_play_file", side_effect=lambda p, g, timeout=25.0: events.append(("chime", str(p))) or True), \
             patch.object(audio, "_speak_edge_tts", return_value=False), \
             patch.object(audio, "_speak_offline", side_effect=lambda text, lang, g, gen: events.append(("voice", text, lang)) or True), \
             patch.object(audio.time, "sleep"):
            audio.play_alert("Call client", sound="aurora", speak=True)
        self.assertEqual(events[0], ("chime", "/tmp/aurora.wav"))
        self.assertEqual(events[1], ("voice", "Reminder. Call client.", "en"))


class ReminderDaemonAndPackagingTests(unittest.TestCase):
    def test_daemon_poll_fires_due_item_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "reminders.json"
            item = store.add_reminder("Drink water", minutes=10, now=100.0, path=db)
            with patch.object(daemon, "trigger_reminder", return_value=True) as trig:
                self.assertEqual(daemon.poll_once(now=699.0, path=db), [])
                trig.assert_not_called()
                fired = daemon.poll_once(now=700.0, path=db)
                self.assertEqual([r.id for r in fired], [item.id])
                trig.assert_called_once()
                # Second poll must not double-fire.
                self.assertEqual(daemon.poll_once(now=705.0, path=db), [])
                trig.assert_called_once()

    def test_desktop_service_launcher_and_chroot_sync(self):
        desktop = (ROOT / "build/includes.chroot/usr/share/applications/devos-reminders.desktop").read_text(encoding="utf-8")
        self.assertIn("Name=Reminders", desktop)
        self.assertIn("Exec=/usr/local/bin/devos-reminders", desktop)
        self.assertIn("Icon=devos-reminders", desktop)
        service = (ROOT / "build/includes.chroot/usr/lib/systemd/user/devos-reminders.service").read_text(encoding="utf-8")
        self.assertIn("/usr/local/share/devos/components/reminders/daemon.py", service)
        icon = ROOT / "build/includes.chroot/usr/share/icons/hicolor/scalable/apps/devos-reminders.svg"
        self.assertTrue(icon.is_file())
        for sz in ("48x48", "128x128", "256x256"):
            png = ROOT / f"build/includes.chroot/usr/share/icons/hicolor/{sz}/apps/devos-reminders.png"
            self.assertTrue(png.is_file(), f"Missing PNG icon: {png}")
            self.assertGreater(png.stat().st_size, 1000)
        installer = (ROOT / "tools/install-reminders.sh").read_text(encoding="utf-8")
        self.assertIn("ln -sfn /usr/local/bin/devos-reminders /usr/bin/devos-reminders", installer)
        for name in ("__init__.py", "store.py", "audio.py", "daemon.py", "app.py"):
            a = (ROOT / "components/reminders" / name).read_bytes()
            b = (ROOT / "build/includes.chroot/usr/local/share/devos/components/reminders" / name).read_bytes()
            self.assertEqual(a, b, f"Chroot copy out of sync: {name}")

    def test_app_and_daemon_do_not_shadow_components_audio_package(self):
        out = subprocess.check_output(
            [
                sys.executable, "-c",
                "import importlib.util; "
                "spec = importlib.util.spec_from_file_location('rem_app', 'components/reminders/app.py'); "
                "mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); "
                "assert hasattr(mod.audio, 'SOUND_LABELS') and hasattr(mod.audio, 'play_alert'); "
                "assert hasattr(mod.daemon.audio, 'play_alert_async'); "
                "print('OK')"
            ],
            cwd=str(ROOT),
            text=True,
        )
        self.assertEqual(out.strip(), "OK")

    def test_shell_scripts_have_valid_syntax(self):
        for rel in ("build/includes.chroot/usr/local/bin/devos-reminders", "tools/install-reminders.sh"):
            raw = (ROOT / rel).read_bytes()
            self.assertNotIn(b"\r\n", raw, f"CRLF found in {rel}")
            subprocess.run(["bash", "-n", str(ROOT / rel)], check=True)


if __name__ == "__main__":
    unittest.main()
