import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import Mock, patch
import pytest
ROOT = Path(__file__).resolve().parents[2]
source = ROOT / 'components/power/power_settings.py'
sys.path.insert(0, str(source.parent))
spec = importlib.util.spec_from_file_location('_regression_power_invalid_saved_values', source)
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


def test_bad_saved_timeouts_do_not_crash_the_settings_or_daemon(tmp_path):
    file = tmp_path/'power.json'
    file.write_text(json.dumps({'screen_timeout_plugged': [], 'screen_timeout_battery': -5,
                               'sleep_timeout_plugged': None, 'sleep_timeout_battery': 0.5,
                               'power_mode': 'unknown', 'power_button': {}, 'lid_close': 'invalid'}))
    cfg = m.load_config(str(file))
    for key in m.DEFAULT_CONFIG:
        assert cfg[key] == m.DEFAULT_CONFIG[key]

def test_numeric_string_and_never_are_retained(tmp_path):
    file = tmp_path/'power.json'
    file.write_text(json.dumps({'screen_timeout_plugged': '3600', 'sleep_timeout_plugged': 0}))
    cfg = m.load_config(str(file))
    assert cfg['screen_timeout_plugged'] == 3600
    assert cfg['sleep_timeout_plugged'] == 0
