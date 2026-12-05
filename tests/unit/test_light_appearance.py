import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'components'))
from devos_appearance import (
    Appearance, adapt_stylesheet, current_mode, dark_stylesheet,
    light_stylesheet, sheet_looks_light,
)
from PyQt5 import QtWidgets


def test_selected_icon_name_stays_dark_on_a_pale_tile_in_light_mode():
    source = Path(__file__).resolve().parents[2].joinpath(
        "build/includes.chroot/usr/local/bin/devos-files"
    ).read_text()
    start = source.index("QListWidget#fileList { font-size")
    sheet = source[start:source.index('"""', start)]
    assert "#235073" not in sheet
    light = adapt_stylesheet(sheet, "light")
    selected = light.split("item:selected:hover")[1].split("}", 1)[0]
    assert "#d7e9fb" in selected
    assert "#0f172a" in selected
    assert "#235073" not in selected
    dark = adapt_stylesheet(sheet, "dark")
    dark_selected = dark.split("item:selected:hover")[1].split("}", 1)[0]
    assert "#0f172a" not in dark_selected
    assert "#f1f5f9" in dark_selected or "#ffffff" in dark_selected


def test_light_surfaces_text_and_action_contrast():
    result=light_stylesheet('QWidget {background:#0b1220;color:#f8fafc;border:1px solid #283344;} QPushButton {background:#0078d4;color:#ffffff;}')
    assert 'background: #ffffff' in result
    assert 'color: #0f172a' in result or 'color: #172438' in result
    assert '#64748b' in result
    assert 'background: #0078d4' in result
    assert 'color: #ffffff' in result


def test_command_button_keeps_a_visible_bottom_edge_in_light_mode():
    result = light_stylesheet(
        'QPushButton#cmdIconBtn { background: #162337; border: 1px solid #2a3f5c; color: #e8f1ff; }'
    )
    assert 'border: 1px solid #64748b' in result
    assert '#cbd5e1' not in result


def test_pastel_primary_keeps_dark_ink():
    # Sky cyan buttons are authored dark-on-pastel; light mode must not force white.
    result = light_stylesheet(
        'QPushButton#primary { background: #38bdf8; color: #0b0f19; }'
    )
    assert 'background: #38bdf8' in result
    assert 'color: #ffffff' not in result
    assert '#0b0f19' in result or '#0f172a' in result


def test_hex8_wash_does_not_force_white_labels():
    from devos_appearance import normalize_stylesheet_colors, adapt_stylesheet
    raw = 'QPushButton#contactBtn:hover { background: #0ea5e914; color: #38bdf8; }'
    normalized = normalize_stylesheet_colors(raw)
    assert 'rgba(14, 165, 233' in normalized
    light = adapt_stylesheet(raw, 'light')
    assert 'color: #ffffff' not in light
    assert '38bdf8' in light.lower() or '0ea5e9' in light.lower() or '14, 165, 233' in light


def test_white_glass_becomes_slate_glass_in_light():
    result = light_stylesheet(
        'QPushButton#ghost { background: rgba(255,255,255,0.08); color: #f8fafc; }'
    )
    assert 'rgba(15, 23, 42' in result
    assert 'color: #0f172a' in result or 'color: #334155' in result


def test_dark_stylesheet_inverts_light_authored_chrome():
    light='QWidget {background:#f4f7fb;color:#0f172a;} QLineEdit {background:#ffffff;color:#0f172a;}'
    assert sheet_looks_light(light)
    dark=dark_stylesheet(light)
    assert '#0b101e' in dark or '#111827' in dark
    assert '#f1f5f9' in dark or '#e2e8f0' in dark


def test_adapt_stylesheet_roundtrip_roles():
    dark_src='QLabel {background:#0b101e;color:#f8fafc;}'
    light=adapt_stylesheet(dark_src,'light')
    assert 'color: #0f172a' in light or 'color: #172438' in light
    back=adapt_stylesheet(light,'dark')
    # Round-trip may not be bitwise identical; dark mode must keep light text.
    assert sheet_looks_light(back) is False or '#f' in back.lower()


def test_style_roundtrip_and_new_dynamic_style():
    app=QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    manager=Appearance(app);manager.mode='light'
    widget=QtWidgets.QWidget();original='background:#101828;color:#edf3fc;'
    widget.setStyleSheet(original);manager.style(widget)
    assert widget.styleSheet()!=original
    manager.mode='dark';manager.style(widget)
    assert widget.styleSheet().split("/* DevOS semantic control affordances */", 1)[0]==original
    widget.setStyleSheet('color:#94a3b8;');manager.mode='light';manager.style(widget)
    assert '#475569' in widget.styleSheet() or '#334155' in widget.styleSheet() or '#0f172a' in widget.styleSheet() or '#172438' in widget.styleSheet()
    widget.deleteLater()


def test_native_kde_change_overrides_old_saved_mode(monkeypatch,tmp_path):
    monkeypatch.setenv('XDG_CONFIG_HOME',str(tmp_path))
    (tmp_path/'devos').mkdir()
    (tmp_path/'devos/settings.json').write_text('{"appearance":{"theme":"dark"}}')
    (tmp_path/'kdeglobals').write_text('[General]\nColorScheme=DevOS-Light\n')
    assert current_mode()=='light'


def test_default_mode_is_light_when_unconfigured(monkeypatch,tmp_path):
    monkeypatch.setenv('XDG_CONFIG_HOME',str(tmp_path))
    (tmp_path/'devos').mkdir()
    assert current_mode()=='light'


def test_construction_keeps_original_style_for_dark_roundtrip(monkeypatch,tmp_path):
    from devos_appearance import install
    monkeypatch.setenv('XDG_CONFIG_HOME',str(tmp_path))
    (tmp_path/'devos').mkdir()
    (tmp_path/'devos/settings.json').write_text('{"appearance":{"theme":"light"}}')
    (tmp_path/'kdeglobals').write_text('[General]\nColorScheme=DevOS-Light\n')
    app=QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    install(app)
    widget=QtWidgets.QWidget()
    original='QWidget {background:#101828;color:#edf3fc;}'
    widget.setStyleSheet(original)
    assert widget.styleSheet().split("/* DevOS semantic control affordances */", 1)[0]==original
    widget.show();app.processEvents()
    assert widget.styleSheet()!=original
    manager=app._devos_appearance;manager.mode='dark';manager.busy=True
    try:manager.style(widget)
    finally:manager.busy=False
    assert widget.styleSheet().split("/* DevOS semantic control affordances */", 1)[0]==original
    widget.close()


def test_app_identity_installs_appearance():
    text=(Path(__file__).resolve().parents[2]/'components/app_identity.py').read_text(encoding='utf-8')
    assert 'install_appearance' in text


def test_appearance_refresh_always_restyles(monkeypatch, tmp_path):
    monkeypatch.setenv('XDG_CONFIG_HOME', str(tmp_path))
    (tmp_path / 'devos').mkdir()
    (tmp_path / 'devos/settings.json').write_text('{"appearance":{"theme":"light"}}')
    (tmp_path / 'kdeglobals').write_text('[General]\nColorScheme=DevOS-Light\n')
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    manager = Appearance(app)
    manager.mode = 'light'
    calls = []
    monkeypatch.setattr(manager, 'sync_app', lambda: calls.append('sync'))
    monkeypatch.setattr(manager, 'style', lambda _w: calls.append('style'))
    manager.refresh()
    assert 'sync' in calls
    assert manager.mode == 'light'


def test_apps_manager_picks_papirus_by_mode():
    text = (Path(__file__).resolve().parents[2] / 'components/apps/apps_manager.py').read_text(encoding='utf-8')
    assert 'current_mode()' in text
    assert 'icon_theme = "Papirus" if current_mode()' in text
    assert 'Papirus-Dark' in text


def test_semantic_control_colors_have_readable_contrast_and_no_editor_border():
    from devos_appearance import control_affordances
    def luminance(value):
        channels = [int(value[i:i+2], 16)/255 for i in (1, 3, 5)]
        channels = [v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4 for v in channels]
        return sum(a*b for a,b in zip(channels, (.2126,.7152,.0722)))
    for mode in ('light','dark'):
        sheet = control_affordances(mode)
        import re
        body = sheet.split('QMenuBar::item {',1)[1].split('}',1)[0]
        bg = re.search(r'background: (#[0-9a-f]+)',body)[1]
        fg = re.search(r'color: (#[0-9a-f]+)',body)[1]
        a,b = sorted((luminance(bg),luminance(fg)))
        assert (b+.05)/(a+.05) >= 4.5
        assert 'QPlainTextEdit' not in sheet
        assert 'QPushButton#primary { background: #2563eb; color: #ffffff;' in sheet


def test_shared_control_styles_do_not_accumulate_on_refresh():
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    app.setStyleSheet('QMenuBar { padding: 2px; }')
    manager = Appearance(app)
    for mode in ('light','dark','light','dark'):
        manager.mode = mode
        manager.sync_app()
        manager.sync_app()
        assert app.styleSheet().count('/* DevOS semantic control affordances */') == 1
        assert app.styleSheet().count('QMenuBar { padding: 2px; }') == 1


def test_popups_retheme_without_changing_confirmation_defaults(monkeypatch):
    import devos_appearance

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    mode = "light"
    monkeypatch.setattr(devos_appearance, "current_mode", lambda: mode)
    manager = devos_appearance.install(app)
    menu = QtWidgets.QMenu()
    menu.addAction("Open")
    box = QtWidgets.QMessageBox(
        QtWidgets.QMessageBox.Warning, "Remove item?", "Move this item to the Recycle Bin?",
        QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
    )
    box.setDefaultButton(QtWidgets.QMessageBox.No)
    try:
        for mode, surface in (("light", "#fbfcff"), ("dark", "#182236"), ("light", "#fbfcff")):
            manager.refresh()
            assert surface in menu.styleSheet()
            assert box.defaultButton() is box.button(QtWidgets.QMessageBox.No)
            assert box.styleSheet().count("QMessageBox QLabel#qt_msgbox_label") == 1
    finally:
        menu.close()
        box.close()
