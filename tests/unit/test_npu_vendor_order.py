import os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../components/ai-core")))
from npu_accelerator import NPUAccelerator


def test_amd_wins_over_generic_accel():
    present = {"/dev/accel/accel0", "/sys/module/amdxdna"}
    info = NPUAccelerator.classify_npu(present.__contains__)
    assert info["vendor"] == "AMD"
    intel = NPUAccelerator.classify_npu({"/dev/accel/accel0"}.__contains__)
    assert intel["vendor"] == "Intel"
    none = NPUAccelerator.classify_npu(lambda _path: False)
    assert none["npu_detected"] is False
