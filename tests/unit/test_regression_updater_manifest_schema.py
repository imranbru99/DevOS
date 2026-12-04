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
source = ROOT / 'components/updater/updater.py'
sys.path.insert(0, str(source.parent))
spec = importlib.util.spec_from_file_location('_regression_updater_manifest_schema', source)
if spec is None:
    from importlib.machinery import SourceFileLoader
    spec = importlib.util.spec_from_loader('_regression_updater_manifest_schema', SourceFileLoader('_regression_updater_manifest_schema', str(source)))
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


def archive_with_manifest(value):
    stream = io.BytesIO()
    with m.tarfile.open(fileobj=stream, mode='w:gz') as archive:
        if value is not None:
            raw = json.dumps(value).encode()
            member = m.tarfile.TarInfo('manifest.json')
            member.size = len(raw)
            archive.addfile(member, io.BytesIO(raw))
    return stream.getvalue()

@pytest.mark.parametrize('value', [None, [], {'format': 1, 'version': '1', 'files': []}, {'format': True, 'version': '1', 'files': {}}])
def test_invalid_manifest_is_rejected_before_install(value):
    with pytest.raises(ValueError):
        m.unpack(archive_with_manifest(value))

def test_valid_empty_manifest_still_decodes():
    manifest, files = m.unpack(archive_with_manifest({'format': 1, 'version': '1', 'files': {}}))
    assert manifest['version'] == '1' and files == {}
