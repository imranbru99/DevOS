"""Verify staging uses a complete checked bundle before the sudo install phase."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = (ROOT / 'tools/update-modesty-filter.sh').read_text()
STAGE = SCRIPT.split("<<'PY_STAGE'\n", 1)[1].split('\nPY_STAGE', 1)[0]
EXPECTED = json.loads(STAGE.split('expected = ', 1)[1].split('\nfor relative, digest', 1)[0])


class ModestyUpdaterTests(unittest.TestCase):
    def test_complete_cached_bundle_stages_without_network_or_changing_install(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            target, stage = base / 'installed', base / 'staged'
            stage.mkdir()
            for relative, digest in EXPECTED.items():
                source = ROOT / 'components/modesty' / relative
                data = source.read_bytes()
                if source.suffix in ('.py', '.js', '.json', '.html', '.css', '.mjs'):
                    data = data.replace(b'\r\n', b'\n')
                self.assertEqual(hashlib.sha256(data).hexdigest(), digest, relative)
                dest = target / relative
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(data)
            with patch('sys.argv', ['stage', 'abcdef0', str(stage), str(target)]), \
                    patch('urllib.request.urlopen', side_effect=AssertionError('Unexpected download')), \
                    contextlib.redirect_stdout(io.StringIO()):
                exec(compile(STAGE, 'update-modesty-stage', 'exec'), {})
            for relative, digest in EXPECTED.items():
                self.assertEqual(hashlib.sha256((stage / relative).read_bytes()).hexdigest(), digest)
                self.assertEqual(hashlib.sha256((target / relative).read_bytes()).hexdigest(), digest)

    def test_bad_download_aborts_before_install(self):
        with tempfile.TemporaryDirectory() as temp:
            stage = Path(temp) / 'stage'
            stage.mkdir()
            target = Path(temp) / 'installed'
            with patch('sys.argv', ['stage', 'abcdef0', str(stage), str(target)]), \
                    patch('urllib.request.urlopen', return_value=io.BytesIO(b'bad bundle')):
                with self.assertRaisesRegex(SystemExit, 'nothing installed'):
                    exec(compile(STAGE, 'update-modesty-stage', 'exec'), {})
            self.assertFalse(target.exists())


if __name__ == '__main__':
    unittest.main()
