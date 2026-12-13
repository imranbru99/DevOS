import json
import os
from pathlib import Path
import subprocess
import importlib.util

ROOT = Path(__file__).resolve().parents[2]
LAUNCHER = ROOT / 'build/includes.chroot/usr/local/bin/devos-pdf'


def invoke(tmp_path, plugin_exists, disabled=False):
    plugin = tmp_path / 'plugins'
    if plugin_exists:
        (plugin / 'generic').mkdir(parents=True)
        (plugin / 'generic/libdevospdf.so').write_bytes(b'fixture')
    fake = tmp_path / 'fake-okular'
    fake.write_text('#!/usr/bin/python3\nimport os,json,sys\nprint(json.dumps({"args":sys.argv[1:],"marker":os.environ.get("DEVOS_PDF_READER"),"plugins":os.environ.get("QT_PLUGIN_PATH")}))\n')
    fake.chmod(0o755)
    script = tmp_path / 'devos-pdf'
    script.write_text(LAUNCHER.read_text().replace('/usr/local/lib/devos/pdf-plugins', str(plugin)).replace('exec /usr/bin/okular', 'exec "$FAKE_OKULAR"'))
    env = dict(os.environ, FAKE_OKULAR=str(fake), QT_PLUGIN_PATH='/existing/plugins')
    env.pop('DEVOS_PDF_READER', None)
    if disabled:
        env['DEVOS_PDF_UI'] = 'off'
    result = subprocess.run(['bash', str(script), '/home/dev/My document.pdf', '--page', '2'],
                            env=env, text=True, capture_output=True, check=True)
    return json.loads(result.stdout)


def test_plugin_and_file_arguments_are_scoped_to_reader(tmp_path):
    result = invoke(tmp_path, True)
    assert result['args'][:6] == ['--desktopfile', 'devos-pdf', '--qwindowicon', 'devos-pdf', '--plugin', 'devospdf']
    assert result['args'][-3:] == ['/home/dev/My document.pdf', '--page', '2']
    assert result['marker'] == '1'
    assert result['plugins'].endswith(':/existing/plugins')


def test_missing_plugin_keeps_original_reader_available(tmp_path):
    result = invoke(tmp_path, False)
    assert '--plugin' not in result['args']
    assert result['marker'] is None
    assert result['plugins'] == '/existing/plugins'


def test_presentation_can_be_disabled_without_uninstalling(tmp_path):
    result = invoke(tmp_path, True, disabled=True)
    assert '--plugin' not in result['args']
    assert result['marker'] is None


def test_desktop_entries_have_the_clear_reader_name():
    for name in ['usr/share/applications/devos-pdf.desktop', 'etc/skel/Desktop/pdf.desktop']:
        text = (ROOT / 'build/includes.chroot' / name).read_text()
        assert 'Name=DevOS PDF Reader\n' in text
        assert 'Exec=/usr/local/bin/devos-pdf %U' in text


def installer():
    spec = importlib.util.spec_from_file_location('pdf_installer', ROOT / 'tools/install-pdf-reader.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_pdf_default_preserves_existing_entry_without_terminal_newline():
    result = installer().pdf_default('[Default Applications]\ntext/plain=editor.desktop;')
    assert 'text/plain=editor.desktop;\napplication/pdf=devos-pdf.desktop;\n' in result


def test_pdf_default_replaces_only_pdf_and_keeps_other_groups():
    text = '[Default Applications]\napplication/pdf=old.desktop;\nimage/png=photos.desktop;\n[Added Associations]\ntext/plain=editor.desktop;\n'
    result = installer().pdf_default(text)
    assert 'application/pdf=devos-pdf.desktop;' in result
    assert 'image/png=photos.desktop;' in result
    assert '[Added Associations]\ntext/plain=editor.desktop;' in result


def test_localized_main_name_is_branded_and_upstream_actions_remain():
    source = '[Desktop Entry]\nName=Okular\nName[bn]=Okular\nExec=okular %U\n[Desktop Action Print]\nName=Print\nName[bn]=Print translation\nExec=okular --print %U\n'
    result = installer().branded_desktop(source, hidden=True)
    assert 'Name=DevOS PDF Reader\n' in result
    assert 'Name[bn]=Okular' not in result
    assert 'Name[bn]=Print translation' in result
    assert 'NoDisplay=true\n[Desktop Action Print]' in result
