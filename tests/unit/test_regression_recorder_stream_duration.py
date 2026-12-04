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
source = ROOT / 'components/recorder/media_edit.py'
sys.path.insert(0, str(source.parent))
spec = importlib.util.spec_from_file_location('_regression_recorder_stream_duration', source)
if spec is None:
    from importlib.machinery import SourceFileLoader
    spec = importlib.util.spec_from_loader('_regression_recorder_stream_duration', SourceFileLoader('_regression_recorder_stream_duration', str(source)))
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


def test_usable_video_stream_duration_is_a_container_fallback():
    info = {'streams': [{'codec_type': 'video', 'duration': '4.5'}, {'codec_type': 'audio'}], 'format': {}}
    with patch.object(m.subprocess, 'run', return_value=SimpleNamespace(stdout=json.dumps(info))):
        assert m.probe('recording.webm') == (4.5, True)

def test_missing_duration_is_a_clear_validation_error():
    info = {'streams': [{'codec_type': 'video'}]}
    with patch.object(m.subprocess, 'run', return_value=SimpleNamespace(stdout=json.dumps(info))):
        with pytest.raises(ValueError, match='duration'):
            m.probe('recording.webm')
