"""Unit tests for DevOS Anti-Freeze Protection Shield and Freeze Diagnostic."""
from __future__ import annotations

import contextlib
import importlib.machinery
import importlib.util
import io
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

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

    def test_normal_boot_messages_are_not_freeze_signatures(self):
        mod = _load_freeze_check()
        sample = "\n".join([
            "kernel: i915 0000:00:02.0: vgaarb: VGA decodes changed: olddecodes=io+mem,decodes=io+mem:owns=io+mem",
            "kernel: NMI watchdog: Enabled. Permanently consumes one hw-PMU counter.",
            "kernel: MCE: In-kernel MCE decoding enabled.",
            "kernel: nvme nvme0: pci function 0000:03:00.0",
            "chrome[312]: system under pressure",
            "kernel: hung_task: task logging disabled",
        ])
        self.assertEqual(mod.analyze_logs(sample), [])
        self.assertEqual(
            mod.analyze_logs("kernel: i915 0000:00:02.0: [drm] Resetting rcs0 for stopped heartbeat on rcs0")[0][0],
            "GPU / Graphics Driver Hang",
        )

    def test_diagnostic_uses_boot_ids_and_scans_full_selected_windows(self):
        mod = _load_freeze_check()
        boot_ids = ("a" * 32, "b" * 32, "c" * 32)
        journal_calls = []

        def run(command, timeout=12):
            if "--list-boots" in command:
                return 0, "\n".join(
                    f" {offset} {boot_id} Thu 2026-12-10 12:00:00 +06"
                    for offset, boot_id in zip((-2, -1, 0), boot_ids)
                )
            journal_calls.append(command)
            if "--grep" in command:
                if "GPU HANG" in command[command.index("--grep") + 1] and f"--boot={boot_ids[0]}" in command:
                    return 0, "kernel: i915: [drm] GPU HANG: ecode 12:1"
                return 1, ""
            return 0, "last entry"

        output = io.StringIO()
        with patch.object(mod, "_run", side_effect=run), patch.object(mod, "_report_health"), \
             patch.object(mod.os, "geteuid", return_value=0, create=True), contextlib.redirect_stdout(output):
            self.assertEqual(mod.main(["--since", "today"]), 0)
        self.assertIn("[EVIDENCE] GPU / Graphics Driver Hang", output.getvalue())
        used_boots = {arg for cmd in journal_calls for arg in cmd if arg.startswith("--boot=")}
        self.assertEqual(used_boots, {f"--boot={boot_id}" for boot_id in boot_ids[:2]})
        self.assertTrue(all("today" in command for command in journal_calls))

    def test_diagnostic_finds_nested_pstore_records(self):
        mod = _load_freeze_check()
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp)
            record = archive / "1796913302" / "001" / "dmesg.txt"
            record.parent.mkdir(parents=True)
            record.write_text(
                "".join(f"Oops#1 Part{part}\nkernel stack\n" for part in range(30, 0, -1))
                + "Oops: general protection fault\n"
                + "RIP: 0010:i915_request_free_capture_list+0x2c/0x90 [i915]\n",
                encoding="utf-8",
            )
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                mod._report_pstore(archive)
            self.assertIn(f"{record.relative_to(archive)} (Oops)", output.getvalue())
            self.assertIn("i915_request_free_capture_list", output.getvalue())
            self.assertNotIn("Oops#1 Part", output.getvalue())
            self.assertNotIn("kernel stack", output.getvalue())

    def test_grub_defaults_preserve_custom_kernel_flags(self):
        bash = shutil.which("bash") or "bash"
        fragment = "build/includes.chroot/etc/default/grub.d/devos.cfg"
        script = (
            "GRUB_CMDLINE_LINUX_DEFAULT='quiet crashkernel=512M i915.enable_psr=1'; "
            ". \"$1\"; . \"$1\"; printf '%s' \"$GRUB_CMDLINE_LINUX_DEFAULT\""
        )
        args = subprocess.check_output([bash, "-c", script, "test", fragment], cwd=ROOT, text=True).split()
        self.assertIn("crashkernel=512M", args)
        self.assertIn("i915.enable_psr=1", args)
        self.assertNotIn("i915.enable_psr=0", args)
        self.assertEqual(args.count("usbcore.autosuspend=-1"), 1)
        self.assertEqual(args.count("i915.enable_dc=0"), 1)

    def test_installer_syntax_and_lf_line_endings(self):
        for rel in ("tools/install-freeze-shield.sh", "build/includes.chroot/usr/local/bin/devos-stable-graphics"):
            self.assertNotIn(b"\r\n", (ROOT / rel).read_bytes())
            subprocess.run([shutil.which("bash") or "bash", "-n", rel], cwd=ROOT, check=True)
        diag = ROOT / "build/includes.chroot/usr/local/bin/devos-freeze-check"
        self.assertNotIn(b"\r\n", diag.read_bytes())
        subprocess.run([sys.executable, "-m", "py_compile", str(diag)], check=True)


if __name__ == "__main__":
    unittest.main()
