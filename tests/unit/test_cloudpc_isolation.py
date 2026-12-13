from pathlib import Path
import json
import sys
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'components/cloudpc'))
from browser_launch import (
    discover_app_id,
    focus_existing_window,
    launch_command,
    launch_via_default_pwa,
    open_via_devos_pwa,
    restore_menu_entry,
    _portal_command,
    PWA_NAV,
)
from launchers import integrate


def test_isolated_fallback_keeps_pwa_navigation_capturing(tmp_path,monkeypatch):
    monkeypatch.setenv('XDG_DATA_HOME',str(tmp_path))
    monkeypatch.setenv('DEVOS_WINDOWS_APP_ISOLATED','1')
    with patch('browser_launch.browser_binary',return_value=('chrome','/browser')):
        cmd=launch_command()
    assert '--user-data-dir='+str(tmp_path/'devos/windows-app/chrome') in cmd
    assert '--profile-directory=Default' in cmd
    assert ('--app=https://windows.cloud.microsoft/' in cmd) or any(a.startswith('--app-id=') for a in cmd)
    assert '--class=chrome-windows.cloud.microsoft__-Default' in cmd
    assert any(PWA_NAV in arg for arg in cmd)
    assert not any('force-dark' in arg or 'no-sandbox' in arg for arg in cmd)
    assert (tmp_path/'devos/windows-app/chrome').stat().st_mode & 0o777 == 0o700


def test_installed_pwa_uses_app_id_not_plain_app_url(tmp_path,monkeypatch):
    monkeypatch.setenv('XDG_DATA_HOME',str(tmp_path))
    app_id='a'*32
    apps=tmp_path/'applications'
    apps.mkdir(parents=True)
    (apps / f"chrome-{app_id}-Default.desktop").write_text(
        f"[Desktop Entry]\nName=Windows App\nExec=chrome --app-id={app_id}\n"
    )
    with patch('browser_launch.browser_binary',return_value=('chrome','/browser')):
        cmd=launch_command()
    assert f'--app-id={app_id}' in cmd
    assert not any(a.startswith('--app=https://') for a in cmd)
    assert any(PWA_NAV in arg for arg in cmd)
    assert not any(a.startswith('--user-data-dir=') for a in cmd)


def test_discover_app_id_from_chrome_preferences(tmp_path, monkeypatch):
    monkeypatch.setenv('HOME', str(tmp_path))
    monkeypatch.setenv('XDG_DATA_HOME', str(tmp_path / 'share'))
    chrome = tmp_path / '.config/google-chrome/Default'
    chrome.mkdir(parents=True)
    app_id = 'c' * 32
    (chrome / 'Preferences').write_text(
        json.dumps({"web_apps": {"app_id": app_id, "url": "https://windows.cloud.microsoft/"}}),
        encoding='utf-8',
    )
    assert discover_app_id(None) == app_id


def test_default_pwa_launch_command_shape():
    with patch('browser_launch.browser_binary',return_value=('chrome','/browser')):
        cmd=launch_via_default_pwa('b'*32)
    assert cmd[0]=='/browser'
    assert '--app-id='+('b'*32) in cmd
    assert any(PWA_NAV in arg for arg in cmd)
    assert '--class=chrome-windows.cloud.microsoft__-Default' in cmd


def test_pwa_launch_preserves_registration_profile(tmp_path, monkeypatch):
    monkeypatch.setenv('XDG_DATA_HOME', str(tmp_path))
    apps = tmp_path / 'applications'
    apps.mkdir()
    app_id = 'b' * 32
    shortcut = apps / f'chrome-{app_id}-Profile_2.desktop'
    shortcut.write_text('[Desktop Entry]\nName=Windows App\nExec=/usr/local/bin/devos-windows-app\n')
    with patch('browser_launch.browser_binary', return_value=('chrome', '/browser')):
        cmd = launch_via_default_pwa(app_id)
    assert '--profile-directory=Profile 2' in cmd
    assert '--profile-directory=Default' not in cmd
    shortcut.write_text('[Desktop Entry]\nName=Windows App\n'
                        'Exec=chrome --user-data-dir="/private/app data" --profile-directory="Profile 3"\n')
    with patch('browser_launch.browser_binary', return_value=('chrome', '/browser')):
        cmd = launch_via_default_pwa(app_id)
    assert '--profile-directory=Profile 3' in cmd
    assert '--user-data-dir=/private/app data' in cmd


def test_uninstalled_app_opens_once_without_parallel_installer():
    import browser_launch as b
    with patch.object(b, 'restore_menu_entry'), patch.object(b, 'focus_existing_window', return_value=False), \
         patch.object(b, 'discover_app_id', return_value=None), \
         patch.object(b, 'open_via_devos_pwa') as installer, \
         patch.object(b, '_portal_command', return_value=['/browser', '--app='+b.URL]), \
         patch.object(b, '_spawn') as spawn:
        b.open_isolated()
    installer.assert_not_called()
    spawn.assert_called_once_with(['/browser', '--app='+b.URL])


def test_pwa_that_maps_after_handoff_does_not_open_a_second_portal_window():
    import browser_launch as b
    with patch.object(b, 'restore_menu_entry'), patch.object(b, 'focus_existing_window', side_effect=[False, False, True]), \
         patch.object(b, 'discover_app_id', return_value='b' * 32), \
         patch.object(b, 'launch_via_default_pwa', return_value=['/browser', '--app-id=' + 'b' * 32]), \
         patch.dict(b.os.environ, {'DISPLAY': ':0'}), patch.object(b.shutil, 'which', return_value='/usr/bin/wmctrl'), \
         patch.object(b.time, 'sleep'), \
         patch.object(b, '_portal_command') as portal, patch.object(b, '_spawn') as spawn:
        spawn.return_value.wait.return_value = 0
        assert b.open_isolated() is spawn.return_value
    spawn.assert_called_once()
    portal.assert_not_called()


def test_pwa_handoff_without_a_window_still_opens_the_portal_as_an_app():
    import browser_launch as b
    with patch.object(b, 'restore_menu_entry'), patch.object(b, 'focus_existing_window', return_value=False), \
         patch.object(b, 'discover_app_id', return_value='b' * 32), \
         patch.object(b, 'launch_via_default_pwa', return_value=['/browser', '--app-id=' + 'b' * 32]), \
         patch.object(b.time, 'monotonic', side_effect=[0, 2]), \
         patch.object(b, '_portal_command', return_value=['/browser', '--app=' + b.URL]), \
         patch.object(b, '_spawn') as spawn:
        spawn.return_value.wait.return_value = 0
        b.open_isolated()
    assert spawn.call_count == 2
    assert spawn.call_args.args[0] == ['/browser', '--app=' + b.URL]


def test_rewritten_shortcut_still_launches_app_id(tmp_path, monkeypatch):
    """An update replaces Exec with devos-windows-app and drops --app-id."""
    monkeypatch.setenv('XDG_DATA_HOME', str(tmp_path))
    app_id = 'e' * 32
    apps = tmp_path / 'applications'
    apps.mkdir()
    (apps / f'chrome-{app_id}-Default.desktop').write_text(
        "[Desktop Entry]\nName=Windows App\n"
        "Exec=/usr/local/bin/devos-windows-app\nNoDisplay=true\n"
    )
    with patch('browser_launch.browser_binary', return_value=('chrome', '/browser')):
        cmd = launch_command()
    assert f'--app-id={app_id}' in cmd
    assert not any(a.startswith('--app=') for a in cmd)
    assert not any(a.startswith('--user-data-dir=') for a in cmd)


def test_portal_fallback_is_an_app_window_not_a_browser_tab():
    with patch('browser_launch.browser_binary', return_value=('chrome', '/browser')):
        cmd = _portal_command()
    assert cmd[0] == '/browser'
    assert '--app=https://windows.cloud.microsoft/' in cmd
    assert '--new-window' not in cmd
    assert not any(a == 'https://windows.cloud.microsoft/' for a in cmd)


def test_focus_existing_ignores_a_process_that_is_not_a_window(monkeypatch):
    monkeypatch.setattr('browser_launch.shutil.which', lambda cmd: None)

    def boom(*_args, **_kwargs):
        raise AssertionError('must not scan the process list')

    monkeypatch.setattr('browser_launch.subprocess.check_output', boom)
    assert focus_existing_window() is False


def test_focus_existing_raises_mapped_window(monkeypatch):
    calls = []
    monkeypatch.setattr(
        'browser_launch.shutil.which',
        lambda cmd: '/usr/bin/wmctrl' if cmd == 'wmctrl' else None,
    )

    def check_output(cmd, **_kwargs):
        assert cmd == ['wmctrl', '-lx']
        return (
            '0x0420000a 0 chrome-windows.cloud.microsoft__-Default.Windows_App host '
            'Windows App\n'
        )

    def run(cmd, **_kwargs):
        calls.append(cmd)
        return type('R', (), {'returncode': 0})()

    monkeypatch.setattr('browser_launch.subprocess.check_output', check_output)
    monkeypatch.setattr('browser_launch.subprocess.run', run)
    assert focus_existing_window() is True
    assert calls == [['wmctrl', '-ia', '0x0420000a']]


def test_regular_browser_tab_title_does_not_swallow_windows_app_launch(monkeypatch):
    import browser_launch as b
    monkeypatch.setattr(b.shutil, 'which', lambda name: '/usr/bin/wmctrl' if name=='wmctrl' else None)
    monkeypatch.setattr(b.subprocess, 'check_output', lambda *a, **kw:
                        '0x12345678 0 google-chrome.Google-chrome host Windows App - windows.cloud.microsoft\n')
    with patch.object(b.subprocess, 'run') as activate:
        assert not b.focus_existing_window()
        activate.assert_not_called()
    with patch.object(b, 'restore_menu_entry'), patch.object(b, 'discover_app_id', return_value=None), \
         patch.object(b, 'open_via_devos_pwa', return_value=False), \
         patch.object(b, '_portal_command', return_value=['/browser', '--app='+b.URL]), \
         patch.object(b, '_spawn') as spawn:
        b.open_isolated()
        spawn.assert_called_once_with(['/browser', '--app='+b.URL])


def test_failed_window_activation_falls_through_instead_of_claiming_success(monkeypatch):
    import browser_launch as b
    monkeypatch.setattr(b.shutil, 'which', lambda _: '/usr/bin/wmctrl')
    monkeypatch.setattr(b.subprocess, 'check_output', lambda *a, **kw:
                        '0x12345678 0 '+b.WM_CLASS+'.Windows_App host Windows App\n')
    with patch.object(b.subprocess, 'run', return_value=type('R', (), {'returncode':1})()):
        assert not b.focus_existing_window()
    with patch.object(b.subprocess, 'run', side_effect=b.subprocess.TimeoutExpired('wmctrl', 3)):
        assert not b.focus_existing_window()


def test_facebook_with_inherited_windows_app_class_still_opens_the_app(monkeypatch):
    import browser_launch as b
    # Actual report: google-chrome.<Windows App class>, but a normal Facebook tab.
    monkeypatch.setattr(b.shutil, 'which', lambda name: '/usr/bin/'+name)
    monkeypatch.setattr(b.subprocess, 'check_output', lambda *a, **kw:
                        '0x01202223 0 google-chrome.'+b.WM_CLASS+' imran Facebook - Google Chrome\n')
    with patch.object(b.subprocess, 'run') as activate:
        assert not b.focus_existing_window()
        activate.assert_not_called()
    with patch.object(b, 'restore_menu_entry'), patch.object(b, 'discover_app_id', return_value=None), \
         patch.object(b, 'open_via_devos_pwa', return_value=False), \
         patch.object(b, '_portal_command', return_value=['/browser', '--app='+b.URL]), \
         patch.object(b, '_spawn') as spawn:
        b.open_isolated()
        spawn.assert_called_once()


def test_browser_role_is_rejected_even_if_title_says_windows_app(monkeypatch):
    import browser_launch as b
    monkeypatch.setattr(b.shutil, 'which', lambda name: '/usr/bin/'+name)
    def output(command, **kwargs):
        if command[0]=='wmctrl':
            return '0x01202223 0 google-chrome.'+b.WM_CLASS+' imran Windows App\n'
        return 'WM_WINDOW_ROLE(STRING) = "browser"\n'
    monkeypatch.setattr(b.subprocess, 'check_output', output)
    with patch.object(b.subprocess, 'run') as activate:
        assert not b.focus_existing_window()
        activate.assert_not_called()


def test_app_popup_with_microsoft_login_title_can_be_activated(monkeypatch):
    import browser_launch as b
    monkeypatch.setattr(b.shutil, 'which', lambda name: '/usr/bin/'+name)
    def output(command, **kwargs):
        if command[0]=='wmctrl':
            return '0x01202223 0 google-chrome.'+b.WM_CLASS+' imran Sign in to your account\n'
        return 'WM_WINDOW_ROLE(STRING) = "pop-up"\n'
    monkeypatch.setattr(b.subprocess, 'check_output', output)
    with patch.object(b.subprocess, 'run', return_value=type('R', (), {'returncode':0})()):
        assert b.focus_existing_window()


def test_restore_menu_entry_drops_hidden_user_override(tmp_path, monkeypatch):
    monkeypatch.setenv('XDG_DATA_HOME', str(tmp_path))
    monkeypatch.setattr('browser_launch.shutil.which', lambda _cmd: None)
    apps = tmp_path / 'applications'
    apps.mkdir()
    stub = apps / 'devos-web-winapp.desktop'
    stub.write_text('[Desktop Entry]\nType=Application\nHidden=true\nX-DevOS-Hidden=true\n')
    restore_menu_entry()
    assert not stub.exists()

    full = apps / 'devos-web-winapp.desktop'
    full.write_text(
        '[Desktop Entry]\nType=Application\nName=Windows App\n'
        'Exec=/usr/local/bin/devos-windows-app\nHidden=true\nNoDisplay=true\n'
    )
    restore_menu_entry()
    text = full.read_text()
    assert 'Exec=/usr/local/bin/devos-windows-app' in text
    assert 'Hidden=true' not in text
    assert 'NoDisplay=true' not in text


def test_pwa_helper_does_not_reenter(monkeypatch):
    monkeypatch.setenv('DEVOS_WINDOWS_APP_IN_PWA', '1')
    assert open_via_devos_pwa() is False


def test_profile_shortcut_uses_same_isolated_launcher(tmp_path):
    p=tmp_path/('chrome-'+'a'*32+'-Profile_2.desktop')
    p.write_text('[Desktop Entry]\nName=Windows App\nExec=chrome --app-id='+'a'*32+'\n')
    assert integrate(tmp_path,'/local/launcher')==1
    assert 'Exec=/local/launcher\n' in p.read_text()
    alias = tmp_path / f'devos-winapp-crx-{"a"*32}.desktop'
    assert alias.is_file()
    alias_text = alias.read_text()
    assert f'StartupWMClass=crx_{"a"*32}' in alias_text
    assert 'Icon=devos-web-winapp' in alias_text
    assert integrate(tmp_path,'/local/launcher')==0


def test_pinned_pwa_registration_preserves_profile_and_crx_icon_mapping(tmp_path, monkeypatch):
    import browser_launch as b
    monkeypatch.setenv('XDG_DATA_HOME', str(tmp_path / 'share'))
    monkeypatch.setenv('XDG_CONFIG_HOME', str(tmp_path / 'config'))
    app_id = 'd' * 32
    pin = tmp_path / 'config/devos/windows-app-pwa'
    pin.parent.mkdir(parents=True)
    pin.write_text(f'{app_id}\nProfile 2\n', encoding='utf-8')
    assert b.discover_app_id(None) == app_id
    with patch('browser_launch.browser_binary', return_value=('chrome', '/browser')):
        cmd = b.launch_via_default_pwa(app_id)
    assert '--profile-directory=Profile 2' in cmd
    assert f'--app-id={app_id}' in cmd
    assert f'--class={b.WM_CLASS}' in cmd
    assert any(b.PWA_NAV in arg for arg in cmd)
    mapping = b.ensure_pwa_icon_mapping(app_id)
    assert mapping is not None and mapping.is_file()
    text = mapping.read_text(encoding='utf-8')
    assert f'StartupWMClass=crx_{app_id}' in text
    assert 'Icon=devos-web-winapp' in text
    assert 'Exec=/usr/local/bin/devos-windows-app' in text
    assert 'NoDisplay=true' in text


def test_focus_existing_recognizes_crx_window_and_rejects_chrome_tab(monkeypatch):
    import browser_launch as b
    app_id = 'f' * 32
    monkeypatch.setattr(b.shutil, 'which', lambda name: '/usr/bin/wmctrl' if name == 'wmctrl' else None)
    monkeypatch.setattr(
        b.subprocess, 'check_output',
        lambda *a, **kw: f'0x05500001 0 crx_{app_id}.Google-chrome host CPC-Work-01\n',
    )
    with patch.object(b.subprocess, 'run', return_value=type('R', (), {'returncode': 0})()) as activate:
        assert b.focus_existing_window(app_id) is True
        activate.assert_called_once_with(['wmctrl', '-ia', '0x05500001'], check=False, timeout=3)
    monkeypatch.setattr(
        b.subprocess, 'check_output',
        lambda *a, **kw: f'0x05500001 0 crx_{app_id}.Google-chrome host Windows App - Google Chrome\n',
    )
    with patch.object(b.subprocess, 'run') as activate:
        assert b.focus_existing_window(app_id) is False
        activate.assert_not_called()


def test_spawn_marks_windows_app_identity_and_isolation_env(tmp_path, monkeypatch):
    import browser_launch as b
    monkeypatch.setenv('XDG_STATE_HOME', str(tmp_path))
    captured = {}
    def fake_popen(cmd, **kwargs):
        captured['cmd'] = cmd
        captured['env'] = kwargs['env']
        return type('P', (), {'pid': 123})()
    with patch.object(b.subprocess, 'Popen', side_effect=fake_popen):
        b._spawn(['/usr/bin/google-chrome-stable', '--app-id=' + 'a' * 32])
    assert captured['env']['CHROME_DESKTOP'] == 'devos-web-winapp.desktop'
    assert captured['env']['DEVOS_WINDOWS_APP_LAUNCH'] == '1'
    assert captured['env']['DEVOS_SKIP_CHROME_SYNC'] == '1'
