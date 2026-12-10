"""Unit tests for DevOS Anti-Freeze Protection Shield and Freeze Diagnostic."""
from __future__ import annotations

import importlib.machinery
import importlib.util
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[2]


def _load_freeze_check():
    path = ROOT / "build/includes.chroot/usr/local/bin/devos-freeze-check"
    loader = importlib.machinery.SourceFileLoader("devos_freeze_check", str(path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


class FreezeShieldTests(unittest.TestCase):
    def test_anti_freeze_configs_present_and_valid(self):
        sysctl = (ROOT / "build/includes.chroot/etc/sysctl.d/99-devos-anti-freeze.conf").read_text(encoding="utf-8")
        self.assertIn("vm.min_free_kbytes = 131072", sysctl)
        self.assertIn("kernel.sysrq = 1", sysctl)
        self.assertIn("kernel.nmi_watchdog = 1", sysctl)

        oomd = (ROOT / "build/includes.chroot/etc/systemd/oomd.conf").read_text(encoding="utf-8")
        self.assertIn("DefaultMemoryPressureDurationSec=15s", oomd)
        self.assertIn("SwapUsedLimit=65%", oomd)

        session = (ROOT / "build/includes.chroot/etc/systemd/user/session.slice.d/30-devos-anti-freeze.conf").read_text(encoding="utf-8")
        self.assertIn("MemoryMin=512M", session)

        app_slice = (ROOT / "build/includes.chroot/etc/systemd/user/app.slice.d/30-devos-anti-freeze.conf").read_text(encoding="utf-8")
        self.assertIn("ManagedOOMMemoryPressure=kill", app_slice)

        watchdog = (ROOT / "build/includes.chroot/etc/systemd/system.conf.d/60-devos-watchdog.conf").read_text(encoding="utf-8")
        self.assertIn("RuntimeWatchdogSec=30s", watchdog)

        journal = (ROOT / "build/includes.chroot/etc/systemd/journald.conf.d/60-devos-anti-freeze.conf").read_text(encoding="utf-8")
        self.assertIn("Storage=persistent", journal)
        self.assertIn("SyncIntervalSec=5s", journal)

    def test_freeze_check_classifies_gpu_oom_thermal_and_disk_hangs(self):
        mod = _load_freeze_check()
        sample = "\n".join([
            "2026-12-10T20:30:01+0600 imran kernel: i915 0000:00:02.0: [drm] GPU HANG: ecode 12:1:85dffffb",
            "2026-12-10T20:30:02+0600 imran systemd-oomd[500]: Killed /user.slice/app.slice due to memory pressure",
            "2026-12-10T20:30:03+0600 imran kernel: nvme0n1: I/O error, dev nvme0n1, sector 1024",
            "2026-12-10T20:30:04+0600 imran kernel: Package temperature above threshold, cpu clock throttled",
        ])
        findings = mod.analyze_logs(sample)
        names = [f[0] for f in findings]
        self.assertIn("GPU / Graphics Driver Hang", names)
        self.assertIn("Out-of-Memory (RAM / Swap Exhaustion)", names)
        self.assertIn("Disk / NVMe / Filesystem I/O Stall", names)
        self.assertIn("Thermal Overheating / Hardware Error", names)

    def test_installer_syntax_and_lf_line_endings(self):
        installer = ROOT / "tools/install-freeze-shield.sh"
        self.assertNotIn(b"\r\n", installer.read_bytes())
        subprocess.run(["bash", "-n", str(installer)], check=True)
        diag = ROOT / "build/includes.chroot/usr/local/bin/devos-freeze-check"
        self.assertNotIn(b"\r\n", diag.read_bytes())
        subprocess.run(["python3", "-m", "py_compile", str(diag)], check=True)


if __name__ == "__main__":
    unittest.main()
