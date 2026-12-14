import importlib.util
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]


def component(folder, filename):
    path = ROOT / "components" / folder / filename
    spec = importlib.util.spec_from_file_location("performance_" + path.stem, path)
    module = importlib.util.module_from_spec(spec)
    with patch.object(sys, "path", [str(path.parent)] + sys.path):
        spec.loader.exec_module(module)
    return module


opt = component("optimizer", "optimizer.py")
ai = component("ai-core", "server.py")
task = component("taskman", "taskman.py")


class Performance(unittest.TestCase):
    def test_cadence(self):
        mem = dict(total=8*opt.GB, available=4*opt.GB)
        self.assertEqual(opt.monitor_interval("Automatic", mem, "Unknown"), 60)
        self.assertEqual(opt.monitor_interval("Automatic", mem, "Battery"), 180)
        self.assertEqual(opt.monitor_interval("Standard", mem, "Battery"), 60)
        mem["available"] = opt.GB
        self.assertEqual(opt.monitor_interval("Automatic", mem, "Plugged in"), 120)
        mem["total"] = 4*opt.GB
        self.assertEqual(opt.monitor_interval("Automatic", mem, "Plugged in"), 180)

    def test_config(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, XDG_CONFIG_HOME=tmp):
            self.assertEqual(task.refresh_seconds(), 1)
            opt.save_config({"monitor_mode": "Lightweight"})
            self.assertEqual(task.refresh_seconds(), 3)
            opt.save_config({"monitor_mode": []})
            self.assertEqual(opt.load_config()["monitor_mode"], "Automatic")

    def test_recovery(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, XDG_CONFIG_HOME=tmp), patch.object(opt.subprocess, "run") as run:
            run.return_value.stdout = "loaded"
            opt.recovery(True)
            files = list(Path(tmp).rglob("*.conf"))
            self.assertEqual(len(files), 3)
            opt.recovery(False)
            self.assertFalse(any(p.exists() for p in files))
            files[0].write_text("custom")
            with self.assertRaises(ValueError):
                opt.recovery(True)
            self.assertEqual(files[0].read_text(), "custom")

    def test_growth(self):
        watch = opt.GrowthWatch()
        for i in range(6):
            result = watch.update(i*180, {"app:1": dict(name="Editor", rss=(100+i*120)*opt.MB)})
            self.assertEqual(bool(result), i == 5)
        self.assertFalse(watch.update(3000, {"app:1": dict(name="Editor", rss=2*opt.GB)}))
        watch.update(3180, {})
        self.assertFalse(watch.samples)

    def test_idle(self):
        engine = ai.DevOSAIEngine.__new__(ai.DevOSAIEngine)
        engine.idle_timeout_seconds = 600
        with patch.object(ai, "agent_endurance_active", return_value=False) as active, patch.object(ai, "mem_available_mb", return_value=500) as free:
            self.assertEqual(engine.effective_idle_timeout(), 60)
            free.return_value = 4096
            self.assertEqual(engine.effective_idle_timeout(), 600)
            active.return_value = True
            with patch.dict(os.environ, XDG_RUNTIME_DIR="/missing"), patch.object(os, "getuid", return_value=1000, create=True):
                self.assertGreaterEqual(engine.effective_idle_timeout(), 600)
