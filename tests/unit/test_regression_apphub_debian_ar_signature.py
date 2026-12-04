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
source = ROOT / 'components/apphub/type_router.py'
sys.path.insert(0, str(source.parent))
spec = importlib.util.spec_from_file_location('_regression_apphub_debian_ar_signature', source)
if spec is None:
    from importlib.machinery import SourceFileLoader
    spec = importlib.util.spec_from_loader('_regression_apphub_debian_ar_signature', SourceFileLoader('_regression_apphub_debian_ar_signature', str(source)))
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


def test_static_library_is_not_sent_to_apt(tmp_path):
    file = tmp_path/'library.a'
    file.write_bytes(b'!<arch>\n' + b'object.o/'.ljust(16, b' ') + b' '*44 + b'ELF')
    assert m.AppTypeRouter.identify_type(str(file))['detected_runtime'] != m.AppTypeRouter.TARGET_DEB

def test_debian_first_member_still_routes_to_package_handler(tmp_path):
    file = tmp_path/'package.deb'
    file.write_bytes(b'!<arch>\n' + b'debian-binary'.ljust(16, b' ') + b' '*44 + b'2.0\n')
    assert m.AppTypeRouter.identify_type(str(file))['detected_runtime'] == m.AppTypeRouter.TARGET_DEB
