from pathlib import Path
import runpy

log = runpy.run_path(str(Path(__file__).resolve().parents[2] / "build/includes.chroot/usr/local/bin/devos-chrome-log"))


def test_signals():
    classify = log["classify"]
    assert classify("chrome[9161]: segfault at 1 ip 123 error 4 in chrome[355e700,123]")[2] == "SIGSEGV (11) chrome+355e700"
    assert classify("traps: ThreadPoolForeg[9392] trap invalid opcode ip:123 in chrome[40b3794,123]")[2] == "SIGILL (4) chrome+40b3794"
    assert classify("python3[88823]: segfault at 1 ip 123 error 4 in python3.14[208885,42]")[0] == "Other/unknown"
    assert classify("systemd-oomd.socket listening") is None


def test_replay_and_time_window(tmp_path, capsys):
    def event(t, text, boot="old"):
        log["record"]({"__REALTIME_TIMESTAMP":t*1000000,"__MONOTONIC_TIMESTAMP":t*1000000,
                       "_BOOT_ID":boot,"MESSAGE":text}, tmp_path, "new", 1000)
    event(1,"USB hub_ext_port_status failed")
    event(98,"Hardware error","new")
    event(99,"i915 GPU HANG in chrome [4501]")
    for t in (100,100,104):
        event(t,"chrome[12]: segfault at 1 error 4 in chrome[123abc,123] private-url")
    log["report"](tmp_path)
    text=capsys.readouterr().out
    assert "Chrome faults: 2" in text and "2 x SIGSEGV" in text
    assert text.count("Nearby: GPU hang/reset\n")==2
    assert all("private-url" not in p.read_text() for p in tmp_path.iterdir())
