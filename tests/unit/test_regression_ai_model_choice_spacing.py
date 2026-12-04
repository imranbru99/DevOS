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
source = ROOT / 'components/ai-core/model_catalog.py'
sys.path.insert(0, str(source.parent))
spec = importlib.util.spec_from_file_location('_regression_ai_model_choice_spacing', source)
if spec is None:
    from importlib.machinery import SourceFileLoader
    spec = importlib.util.spec_from_loader('_regression_ai_model_choice_spacing', SourceFileLoader('_regression_ai_model_choice_spacing', str(source)))
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


def test_human_entered_compact_choice_keeps_model_and_extras():
    expected = m.parse_choice('medium+vision+coder')
    assert expected['chat'] == 'medium'
    assert m.parse_choice(' MEDIUM + VISION + CODER ') == expected
    assert m.parse_choice('medium + + vision')['vision'] is True
