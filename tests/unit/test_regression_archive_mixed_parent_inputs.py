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
source = ROOT / 'build/includes.chroot/usr/local/bin/devos-archive'
sys.path.insert(0, str(source.parent))
spec = importlib.util.spec_from_file_location('_regression_archive_mixed_parent_inputs', source)
if spec is None:
    from importlib.machinery import SourceFileLoader
    spec = importlib.util.spec_from_loader('_regression_archive_mixed_parent_inputs', SourceFileLoader('_regression_archive_mixed_parent_inputs', str(source)))
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


@pytest.mark.parametrize('method', ['compress_zip', 'compress_7z'])
def test_seven_zip_receives_each_selected_source_path(tmp_path, method):
    first, second = tmp_path/'one/a.txt', tmp_path/'two/b.txt'
    first.parent.mkdir()
    second.parent.mkdir()
    first.write_text('first')
    second.write_text('second')
    def run(argv, **kwargs):
        assert str(first) in argv and str(second) in argv
        Path(argv[4]).write_bytes(b'archive fixture')
        return SimpleNamespace(returncode=0)
    with patch.object(m.shutil, 'which', return_value='/usr/bin/7z'), patch.object(m.subprocess, 'run', side_effect=run), patch.object(m, 'notify'):
        assert Path(getattr(m, method)([str(first), str(second)])).is_file()
