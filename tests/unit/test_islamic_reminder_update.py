"""Run the actual live installer using fixture downloads and a fake service bus."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class ReminderUpdateTests(unittest.TestCase):
    def test_update_records_already_heard_daily_text_and_preserves_service_state(self):
        for active in (False, True):
            with self.subTest(active=active), tempfile.TemporaryDirectory() as temp:
                base = Path(temp)
                target = base/'installed'
                target.mkdir()
                shutil.copyfile(ROOT/'components/islamic/prayer_times.py', target/'prayer_times.py')
                binaries = base/'bin'
                binaries.mkdir()
                scripts = {
                    'id': '#!/bin/sh\necho 1000\n',
                    'sudo': '#!/bin/sh\nexec "$@"\n',
                    'curl': '#!/bin/sh\ncp "$SOURCES/${2##*/}" "$4"\n',
                    'systemctl': '''#!/bin/sh
echo "$*" >> "$CALLS"
case "$2" in
is-active) test "$(cat "$ACTIVE")" = 1 ;;
stop) echo 0 > "$ACTIVE" ;;
start) echo 1 > "$ACTIVE" ;;
*) exit 1 ;;
esac
''',
                }
                for name, body in scripts.items():
                    p = binaries/name
                    p.write_text(body)
                    p.chmod(0o755)
                (base/'active').write_text('1' if active else '0')
                config = base/'config/devos/islamic.json'
                config.parent.mkdir(parents=True)
                config.write_text(json.dumps({'hourly_dhikr': False, 'city': 'Dhaka'}))
                source = (ROOT/'tools/update-islamic-dhikr.sh').read_text()
                source = source.replace('target=/usr/local/share/devos/components/islamic', 'target='+str(target))
                env = dict(os.environ, PATH=str(binaries)+os.pathsep+os.environ['PATH'],
                           SOURCES=str(ROOT/'components/islamic'), ACTIVE=str(base/'active'),
                           CALLS=str(base/'calls'), XDG_CONFIG_HOME=str(base/'config'),
                           XDG_STATE_HOME=str(base/'state'))
                result = subprocess.run(['bash', '-s', '--', 'test-revision', '--daily-read-today'],
                                        input=source, env=env, text=True, capture_output=True, timeout=20)
                self.assertEqual(result.returncode, 0, result.stderr)
                state = json.loads((base/'state/devos/islamic-dhikr.json').read_text())
                self.assertEqual(len(state), 2)
                self.assertEqual({key.split(':', 1)[0] for key in state['fired']}, {'ayah', 'hadith'})
                self.assertFalse(json.loads(config.read_text())['hourly_dhikr'])
                self.assertEqual((base/'active').read_text().strip(), '1' if active else '0')
                calls = (base/'calls').read_text()
                self.assertNotIn('enable', calls)
                self.assertEqual('stop devos-islamic.service' in calls, active)


if __name__ == '__main__':
    unittest.main()
