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
spec = importlib.util.spec_from_file_location('_regression_pipeline_recipe_field_validation', source)
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


@pytest.mark.parametrize('steps', [7, [{'prompt': 5}], [{'prompt': 'build', 'agent': 5}], [{'prompt': 'build', 'create_repo': 'false'}]])
def test_bad_recipe_is_a_validation_error_not_a_crash_or_repo_creation(steps):
    with pytest.raises(ValueError):
        m.import_recipe({'kind': 'devos-pipeline-recipe', 'steps': steps})

def test_valid_recipe_preserves_explicit_false():
    _, _, steps = m.import_recipe({'kind': 'devos-pipeline-recipe', 'steps': [{'prompt': 'build', 'agent': 'LOCAL', 'create_repo': False}]})
    assert steps == [('build', 'local', False)]
