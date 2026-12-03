import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('worker_log', ROOT/'tools/diagnose-chrome-worker-log.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class WorkerLogTests(unittest.TestCase):
    def test_counts_resolves_names_and_omits_raw_log_urls(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            identity = 'a'*32
            extension = root/'Default/Extensions'/identity/'1.0'
            extension.mkdir(parents=True)
            manifest = extension/'manifest.json'
            manifest.write_text(json.dumps({'name': 'Example extension', 'version': '1.0'}))
            log = root/'failure.log'
            log.write_text(('ERROR: DidStartWorkerFail '+identity+': 5\n')*3+'https://private.example/secret\n')
            original = manifest.read_bytes()
            result = m.summarize(log, root)
            self.assertEqual(result['worker_failure_count'], 3)
            self.assertEqual(result['extensions'][0]['installed'][0]['name'], 'Example extension')
            self.assertNotIn('private.example', json.dumps(result))
            self.assertEqual(manifest.read_bytes(), original)

    def test_localized_manifest_name(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            identity = 'b'*32
            extension = root/'Profile 1/Extensions'/identity/'2.0'
            (extension/'_locales/en').mkdir(parents=True)
            (extension/'manifest.json').write_text(json.dumps({'name': '__MSG_name__', 'default_locale': 'en'}))
            (extension/'_locales/en/messages.json').write_text(json.dumps({'name': {'message': 'Translated extension'}}))
            self.assertEqual(m.extension_names(root, {identity})[identity][0]['name'], 'Translated extension')


if __name__ == '__main__': unittest.main()
