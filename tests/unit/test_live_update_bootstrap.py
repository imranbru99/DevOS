"""The explicit live installer must reject corrupted downloads before execution."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]


def test_invalid_bundle_digest_stops_before_bundle_code_or_installation(tmp_path):
    source = (ROOT/'tools/update-live-os.sh').read_text()
    script = source.split("<<'PY'\n", 1)[1].split('\nPY\n', 1)[0]
    bundle = tmp_path/'bad.tar.gz'
    bundle.write_bytes(b'corrupted download')
    result = subprocess.run([sys.executable, '-', str(bundle), '0'*64, 'v26.04.3-audit.1'],
                            input=script, text=True, capture_output=True)
    assert result.returncode != 0
    assert 'checksum differs; nothing was installed' in result.stderr


def test_bootstrap_shell_syntax():
    result = subprocess.run(['bash', '-n', str(ROOT/'tools/update-live-os.sh')],
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
