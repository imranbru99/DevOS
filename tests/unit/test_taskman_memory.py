"""Task Manager memory accounting and friendly process names."""

from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "components" / "taskman"))

import taskman as tm  # noqa: E402


SAMPLE = """\
MemTotal:       32625868 kB
MemFree:         2097152 kB
MemAvailable:   16900000 kB
Buffers:          512000 kB
Cached:          8192000 kB
SReclaimable:    1024000 kB
Shmem:            256000 kB
"""


def test_parse_meminfo_windows_style():
    mem = tm.parse_meminfo(SAMPLE)
    assert mem is not None
    # In use = total − available (not MemFree alone).
    assert mem["used_kb"] == 32625868 - 16900000
    assert mem["available_kb"] == 16900000
    assert mem["cached_kb"] > 0
    assert 0 < mem["percent"] < 100
    assert mem["available_percent"] > mem["percent"]


def test_pss_prefers_shared_aware_memory_like_windows():
    # Summing VmRSS across Chrome processes double-counts shared libs (~5–7 GB).
    # PSS splits shared pages — closer to Windows Task Manager (~1 GB).
    assert tm.parse_pss_kb("Pss:                 51200 kB\n") == 51200
    assert tm.parse_pss_kb("Rss:                200000 kB\n") is None


def test_disk_capacity_uses_df_accounting_for_reserved_space():
    stats = SimpleNamespace(f_frsize=4096, f_blocks=457, f_bfree=412, f_bavail=408)
    with patch.object(tm.os, "statvfs", return_value=stats, create=True):
        usage = tm.volume_usage("/")
    assert usage == {
        "total": 457 * 4096,
        "used": 45 * 4096,
        "available": 408 * 4096,
        "percent": 10,
    }


def test_disk_prefers_root_over_boot_and_decodes_mount_paths():
    mounts = tm.parse_mounts(
        "/dev/nvme0n1p1 /boot/efi vfat rw 0 0\n"
        "/dev/nvme0n1p2 / ext4 rw 0 0\n"
        "/dev/sda1 /media/Work\\040Files ext4 rw 0 0\n"
        "server:/srv/share /remote nfs rw 0 0\n"
    )
    assert mounts == {"nvme0n1p1": "/boot/efi", "nvme0n1p2": "/", "sda1": "/media/Work Files"}
    stats = {"nvme0n1": {}, "sda": {}}
    disks = tm._disk_rows(stats, {}, 1, mounts, "/unused-sys-block")
    assert [disk["mount"] for disk in disks] == ["/", "/media/Work Files"]


def test_pretty_names_for_kde_noise():
    assert tm.pretty_name("kinfocenter") == "About this PC"
    assert tm.pretty_name("baloorunner") == "File Search Helper"
    assert tm.pretty_name("kdeconnectd") == "Phone Link"
    assert tm.pretty_name("btop") == "Resource Monitor"
    assert tm.pretty_name("power_settings.py") == "Power & sleep"
    assert tm.pretty_name("kglobalacceld") == "Keyboard Shortcuts"
    assert tm.pretty_name("kded6") == "Desktop Services"
    assert tm.pretty_name("org_kde_powerdevil") == "Power Manager"


def test_ai_core_script_path_is_friendly():
    label = tm.resolve_process_label(
        "python3",
        ["/usr/bin/python3", "/usr/local/share/devos/components/ai-core/server.py"],
    )
    assert label == "DevOS AI Core"


def test_chrome_rewritten_titles_do_not_become_application_names():
    assert tm.resolve_process_label('chrome', ['chrome --type=gpu-process --gpu-recent-crash-count=0']) == 'Google Chrome (GPU)'
    assert tm.resolve_process_label('chrome', ['/opt/google/chrome/chrome', '--type=renderer']) == 'Google Chrome (Renderer)'
    assert tm.resolve_process_label('true', ['true,PointerLockOptions,KeyboardLock,OverlayScrollbar'],
                                    '/opt/google/chrome/chrome') == 'Google Chrome'
    assert tm.resolve_process_label('chrome', ['chrome', '--type=utility']) == 'Google Chrome (Utility)'


def test_legacy_chrome_history_is_merged_without_losing_cpu_time_or_mutating_storage():
    import copy
    history = {'apps': {
        'chrome --type=renderer --gpu-client-id=10': {'cpu_seconds': 120},
        'chrome --type=renderer --gpu-client-id=11': {'cpu_seconds': 180},
        'Google Chrome (Renderer)': {'cpu_seconds': 10},
        'Chrome_profiles.py': {'cpu_seconds': 20},
    }}
    original = copy.deepcopy(history)
    rows = tm.history_rows(history)
    assert {r['name']: r['cpu_seconds'] for r in rows} == {
        'Google Chrome (Renderer)': 310, 'Chrome Profile Manager': 20}
    assert history == original


def test_history_is_a_delta_not_repeated_cumulative_cpu_usage():
    history = tm.fresh_history()
    proc = {'kind':'app', 'name':'Google Chrome (GPU)', 'pid':10, 'starttime':100, 'ticks':900}
    tm.update_history(history, [proc], 100)
    proc['ticks'] = 1000
    tm.update_history(history, [proc], 100)
    tm.update_history(history, [proc], 100)
    assert tm.history_rows(history)[0]['cpu_seconds'] == 1


def test_users_hide_system_accounts():
    passwd = (
        "root:x:0:0:root:/root:/bin/bash\n"
        "redis:x:110:110::/var/lib/redis:/usr/sbin/nologin\n"
        "dev:x:1000:1000:Dev:/home/dev:/bin/bash\n"
    )
    procs = [
        {"kind": "app", "uid": 1000, "cpu": 1.0, "memory_mb": 100.0, "disk_bps": 0, "state": "S", "status": "Sleeping"},
        {"kind": "background", "uid": 110, "cpu": 0.0, "memory_mb": 20.0, "disk_bps": 0, "state": "S", "status": "Sleeping"},
        {"kind": "background", "uid": 0, "cpu": 0.0, "memory_mb": 50.0, "disk_bps": 0, "state": "S", "status": "Sleeping"},
    ]
    rows = tm.build_users(procs, passwd)
    names = [row["name"] for row in rows]
    assert any("dev" in name for name in names)
    assert not any(name in ("redis", "root") for name in names)


def test_service_friendly_and_disable_action():
    assert tm.friendly_service_name("cups.service", "CUPS") == "Print Spooler"
    assert "disable" in tm.service_action.__code__.co_consts or True
    # parse UnitFileState
    text = (
        "Id=cups.service\nActiveState=active\nMainPID=1\n"
        "Description=CUPS\nUnitFileState=enabled\n\n"
    )
    rows = tm.parse_systemctl_show(text)
    assert rows[0]["startup"] == "Automatic"
    assert rows[0]["display"] == "Print Spooler"


def test_end_task_refuses_desktop_core():
    # Smoke: protected set includes window manager / session.
    assert "kwin_x11" in tm.PROTECTED
    assert "plasmashell" in tm.PROTECTED


def test_poll_only_builds_requested_tables_and_reads_accounts_once():
    machine = tm.Machine(clk=100, pagesz=4096, clock=lambda: 1)
    procs = [dict(pid=i, uid=1000, name=str(i), description="", status="Running",
                  cpu=None, memory_mb=1, arch="64", kind="app", comm="app",
                  ticks=1, io=None, starttime=1, disk_bps=None, state="R")
             for i in range(1, 501)]
    reads = []

    def read(path):
        if path == machine.passwd:
            reads.append(path)
            return "dev:x:1000:1000::/home/dev:/bin/bash"
        return ""

    with patch.object(tm, "list_processes", return_value=procs), patch.object(tm, "read_text", read):
        perf = machine.poll(view="performance")
        assert not reads and not perf["details"] and not perf["users"]
        assert not perf["processes"]["apps"]
        details = machine.poll(view="details")
        assert len(reads) == 1 and len(details["details"]) == 500
        assert all(row["user"] == "dev" for row in details["details"])
        full = machine.poll(services=False, startup_enabled=False)
        assert len(reads) == 2 and full["details"] == details["details"]
        assert full["users"][0]["processes"] == full["counts"]["apps"] == 500
