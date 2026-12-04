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
source = ROOT / 'components/browser/chrome_start_menu.py'
sys.path.insert(0, str(source.parent))
spec = importlib.util.spec_from_file_location('_regression_chrome_menu_host_matching', source)
if spec is None:
    from importlib.machinery import SourceFileLoader
    spec = importlib.util.spec_from_loader('_regression_chrome_menu_host_matching', SourceFileLoader('_regression_chrome_menu_host_matching', str(source)))
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


def test_query_text_cannot_impersonate_a_companion_web_app():
    assert m.friendly_url_name('https://evil.example/?next=windows.cloud.microsoft') != 'Windows App'
    assert m.friendly_url_name('https://github.com.evil.example/') != 'GitHub'

def test_specific_service_host_wins_over_parent_domain():
    assert m.friendly_url_name('https://outlook.office.com/mail/') == 'Outlook'
    assert m.friendly_url_name('https://windows.cloud.microsoft/') == 'Windows App'
