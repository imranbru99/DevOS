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
source = ROOT / 'components/networkusage/collector.py'
sys.path.insert(0, str(source.parent))
spec = importlib.util.spec_from_file_location('_regression_network_selected_interface_totals', source)
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


def test_missing_selected_adapter_has_zero_usage_in_every_period():
    today = m.date.today().isoformat()
    store = {'ifaces': {'eth0': {'days': {today: {'rx': 100, 'tx': 50}}}}}
    assert m.sum_rows(m.daily_totals(store, 'removed-adapter'))['total'] == 0
    assert m.sum_rows(m.current_month_days(store, 'removed-adapter'))['total'] == 0
    assert m.sum_rows(m.monthly_totals(store, 'removed-adapter'))['total'] == 0
    assert m.sum_rows(m.daily_totals(store))['total'] == 150
