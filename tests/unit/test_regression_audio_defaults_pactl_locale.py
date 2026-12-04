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
source = ROOT / 'components/audio/mic_defaults.py'
sys.path.insert(0, str(source.parent))
spec = importlib.util.spec_from_file_location('_regression_audio_defaults_pactl_locale', source)
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


def test_pactl_runs_in_parser_locale_without_changing_desktop_environment():
    with patch.dict(os.environ, {'LC_ALL': 'bn_BD.UTF-8'}), patch.object(m.subprocess, 'check_output', return_value='Source #1\n') as run:
        assert m._run(['pactl', 'list', 'sources'])[0] == 0
        assert run.call_args.kwargs['env']['LC_ALL'] == 'C'
        assert os.environ['LC_ALL'] == 'bn_BD.UTF-8'
