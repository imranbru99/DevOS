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
source = ROOT / 'components/ai-agent/pipeline_premium.py'
sys.path.insert(0, str(source.parent))
spec = importlib.util.spec_from_file_location('_regression_pipeline_unscoped_handoff', source)
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


def test_empty_project_paths_do_not_make_different_slugs_siblings():
    queue = [{'id': 1, 'status': 'COMPLETED', 'project_slug': 'unrelated', 'completion_summary': 'wrong project'}]
    task = {'id': 2, 'project_slug': 'current'}
    assert m.previous_step_summary(queue, task) is None

def test_matching_slug_still_supplies_handoff_without_a_path():
    queue = [{'id': 1, 'status': 'COMPLETED', 'project_slug': 'current', 'completion_summary': 'right project'}]
    result = m.previous_step_summary(queue, {'id': 2, 'project_slug': 'current'})
    assert result and 'right project' in str(result)


def test_path_objects_still_supply_project_handoff(tmp_path):
    queue = [{'id': 1, 'status': 'COMPLETED', 'project': str(tmp_path), 'completion_summary': 'path sibling'}]
    result = m.previous_step_summary(queue, {'id': 2, 'project': tmp_path})
    assert result and 'path sibling' in result
