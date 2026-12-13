"""Exercise the repository explorer, without changing the user's preferences."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import runpy
import shutil
import stat
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
MODULE = runpy.run_path(str(ROOT / 'build/includes.chroot/usr/local/bin/devos-files'))

class ExplorerStateTests(unittest.TestCase):
    def test_context_quick_actions_support_mouse_and_keyboard(self):
        from PyQt5.QtCore import QPoint, Qt
        from PyQt5.QtTest import QTest

        menu = MODULE["make_menu"]()
        calls = []

        def command(name):
            return lambda: calls.append((name, menu.isVisible()))

        actions = MODULE["ExplorerQuickActions"](menu, *(command(name) for name in (
            "cut", "copy", "rename", "delete"
        )))
        menu.addSeparator()
        open_action = menu.addAction("Open")
        menu.popup(QPoint(40, 40))
        self.app.processEvents()
        QTest.keyClick(menu, Qt.Key_Tab)
        self.assertTrue(actions.buttons[0].hasFocus())
        QTest.keyClick(actions.buttons[0], Qt.Key_Right)
        self.assertTrue(actions.buttons[1].hasFocus())
        QTest.keyClick(actions.buttons[1], Qt.Key_Return)
        self.assertEqual(calls, [("copy", False)])

        menu.popup(QPoint(40, 40))
        self.app.processEvents()
        QTest.keyClick(menu, Qt.Key_Tab)
        QTest.keyClick(actions.buttons[0], Qt.Key_Down)
        self.assertIs(menu.activeAction(), open_action)
        QTest.mouseClick(actions.buttons[-1], Qt.LeftButton)
        self.assertEqual(calls, [("copy", False), ("delete", False)])

    def test_icon_labels_follow_theme_even_when_palette_is_stale(self):
        from PyQt5.QtCore import QRect, QSize
        from PyQt5.QtGui import QImage, QPainter, QColor, QPalette
        from PyQt5.QtWidgets import QStyleOptionViewItem, QStyle
        w = self.window(self.temp.name)
        view = w.list_view
        view.clear()
        view.addItem('Readable filename.txt')
        view.setIconSize(QSize(48, 48))
        for light in (True, False):
            for selected in (True, False):
                with patch.object(w, '_icon_view_is_light', return_value=light):
                    option = QStyleOptionViewItem()
                    option.widget = view
                    option.rect = QRect(0, 0, 180, 110)
                    option.state = QStyle.State_Enabled | (QStyle.State_Selected if selected else QStyle.State_None)
                    option.palette.setColor(QPalette.Base, QColor('#000000' if light else '#ffffff'))
                    image = QImage(180, 110, QImage.Format_ARGB32)
                    image.fill(QColor('#ffffff' if light else '#0c131f'))
                    painter = QPainter(image)
                    view.itemDelegate().paint(painter, option, view.model().index(0, 0))
                    painter.end()
                    pixels = [image.pixelColor(x, y) for x in range(6, 174) for y in range(56, 90)]
                    ink = sum(c.lightness() < 90 if light else c.lightness() > 180 for c in pixels)
                    self.assertGreater(ink, 20, (light, selected))

    def test_column_width_and_visibility_survive_reopening(self):
        w = self.window(self.temp.name)
        header = w.table_view.horizontalHeader()
        self.assertEqual(header.sectionResizeMode(0), MODULE["QHeaderView"].Interactive)
        w.table_view.setColumnWidth(0, 555)
        w.table_view.setColumnWidth(1, 240)
        w._set_column_visible(2, False)
        w.close()
        restored = self.window(self.temp.name)
        self.assertEqual(restored.table_view.columnWidth(0), 555)
        self.assertEqual(restored.table_view.columnWidth(1), 240)
        self.assertTrue(restored.table_view.isColumnHidden(2))
        restored._set_column_visible(0, False)
        self.assertFalse(restored.table_view.isColumnHidden(0))
        restored._reset_detail_columns()
        self.assertFalse(restored.table_view.isColumnHidden(2))
        self.assertEqual(restored.table_view.columnWidth(0), 420)

    def test_column_menu_toggles_optional_fields(self):
        w = self.window(self.temp.name)
        menu = MODULE["QMenu"]()
        w._populate_columns_menu(menu)
        self.assertFalse(menu.actions()[0].isEnabled())
        menu.actions()[1].trigger()
        self.assertTrue(w.table_view.isColumnHidden(1))
        menu.actions()[1].trigger()
        self.assertFalse(w.table_view.isColumnHidden(1))

    @classmethod
    def setUpClass(cls):
        cls.app = MODULE['QApplication'].instance() or MODULE['QApplication']([])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.cls = MODULE['WindowsFileExplorer']
        self.old = (self.cls.CONFIG_DIR, self.cls.SETTINGS_FILE, self.cls.PINNED_FILE)
        self.cls.CONFIG_DIR = self.temp.name
        self.cls.SETTINGS_FILE = self.temp.name + '/settings.json'
        self.cls.PINNED_FILE = self.temp.name + '/pins.json'
        self.windows = []

    def tearDown(self):
        for w in self.windows:
            w.close()
        self.cls.CONFIG_DIR, self.cls.SETTINGS_FILE, self.cls.PINNED_FILE = self.old
        self.temp.cleanup()

    def window(self, *args, **kwargs):
        w = self.cls(*args, **kwargs)
        self.windows.append(w)
        return w

    def test_nontext_preview_uses_existing_file_icon_resolver(self):
        w = self.window(self.temp.name)
        for suffix in ('.zip', '.pdf', '.docx', '.bin', '.png'):
            with self.subTest(suffix=suffix):
                file = Path(self.temp.name) / ('preview' + suffix)
                file.write_bytes(b'not an image; test the fallback icon')
                w._render_preview([str(file)])
                pixmap = w.preview_image.pixmap()
                self.assertIsNotNone(pixmap)
                self.assertFalse(pixmap.isNull())
                self.assertEqual(w.preview_name.text(), file.name)

    def test_icon_label_wraps_before_eliding(self):
        from PyQt5.QtGui import QFont, QFontMetrics
        metrics = QFontMetrics(QFont('Sans', 10))
        label = 'Annual sales report 2026.xlsx'
        lines = MODULE['icon_label_lines'](label, metrics, 110, 3)
        self.assertGreater(len(lines), 1)
        self.assertEqual(' '.join(lines), label)
        self.assertTrue(all(metrics.horizontalAdvance(line) <= 110 for line in lines))
        long_lines = MODULE['icon_label_lines']('a' * 300, metrics, 110, 3)
        self.assertEqual(len(long_lines), 3)
        self.assertTrue(long_lines[-1].endswith('\u2026'))

    def test_tab_close_button_tracks_tab_after_another_closes(self):
        w = self.window(self.temp.name)
        w._new_tab(self.temp.name)
        w._new_tab(self.temp.name)
        last = w.folder_tabs.tabButton(2, MODULE['QTabBar'].RightSide)
        w._close_tab(0)
        self.assertEqual(w.folder_tabs.count(), 2)
        last.click()
        self.assertEqual(w.folder_tabs.count(), 1)

    def test_details_header_and_preview_have_clear_controls(self):
        w = self.window(self.temp.name)
        header = w.table_view.horizontalHeader()
        self.assertTrue(header.defaultAlignment() & MODULE['Qt'].AlignLeft)
        self.assertEqual(header.height(), 34)
        w.show()
        w.preview.show()
        self.app.processEvents()
        w.preview_button.setChecked(True)
        w.preview_close_button.click()
        self.assertTrue(w.preview.isHidden())
        self.assertFalse(w.preview_button.isChecked())

    def test_root_has_a_readable_caption(self):
        self.assertEqual(MODULE['folder_caption']('/'), 'DevOS (C:)')
        self.assertEqual(MODULE['folder_caption'](''), 'This PC')
        self.assertEqual(MODULE['folder_caption']('/home/dev/Downloads/'), 'Downloads')

    def test_drive_properties_distinguish_reserved_space_from_usage(self):
        drive = dict(title="Data (D:)", letter="D", label="Data", path="/dev/sdb1",
                     mount=self.temp.name, fstype="ext4", total=916 * 2**30,
                     free=869 * 2**30, used=2**30)
        dialog = MODULE["WindowsDrivePropertiesDialog"](drive)
        labels = [label.text() for label in dialog.findChildren(MODULE["QLabel"])]
        self.assertIn("EXT4", labels)
        self.assertIn("Available space:", labels)
        self.assertIn("System reserved:", labels)
        pie = dialog.findChild(MODULE["DrivePieWidget"])
        self.assertEqual((pie.used, pie.free, pie.reserved), (2**30, 869 * 2**30, 46 * 2**30))
        dialog.close()

    def test_only_the_root_owned_recovery_directory_is_protected(self):
        recovery = MODULE["is_volume_recovery_folder"]
        path = self.temp.name + "/lost+found"
        protected = SimpleNamespace(st_mode=stat.S_IFDIR | 0o700, st_uid=0)
        with patch("os.path.ismount", return_value=True), patch("os.stat", return_value=protected):
            self.assertTrue(recovery(path))
            self.assertFalse(recovery(self.temp.name + "/ordinary"))
        with patch("os.path.ismount", return_value=False):
            self.assertFalse(recovery(path))
        protected.st_uid = 1000
        with patch("os.path.ismount", return_value=True), patch("os.stat", return_value=protected):
            self.assertFalse(recovery(path))

    def test_recycle_bin_failure_leaves_the_source_in_place(self):
        source = Path(self.temp.name) / "keep.txt"
        source.write_text("keep me")
        worker = MODULE["FileOpWorker"]("trash", [str(source)])
        with (
            patch("os.path.expanduser", side_effect=lambda path: path.replace("~", self.temp.name)),
            patch("shutil.which", return_value=None),
            patch("os.rename", side_effect=PermissionError("blocked")),
        ):
            errors = worker._trash()
        self.assertTrue(errors)
        self.assertEqual(source.read_text(), "keep me")

    def test_picker_resumes_explorer_but_explicit_folder_wins(self):
        folder = Path(self.temp.name) / 'chosen'
        folder.mkdir()
        self.window(str(folder))
        self.assertEqual(self.window(picker_mode=True)._current_path, str(folder))
        self.assertEqual(self.window(self.temp.name, picker_mode=True)._current_path, self.temp.name)

    def test_long_filter_does_not_expand_dialog(self):
        w = self.window(self.temp.name, picker_mode=True, picker_options={
            'filters': [('Images (' + '*.png ' * 200 + ')', ['*.png'])]})
        w.show()
        self.app.processEvents()
        self.assertLessEqual(w.width(), self.app.primaryScreen().availableGeometry().width())

    def test_latest_screenshot_is_first(self):
        folder = Path(self.temp.name) / 'Screenshots'
        folder.mkdir()
        for name, timestamp in [('old.png', 100), ('new.png', 200)]:
            p = folder / name
            p.touch()
            os.utime(p, (timestamp, timestamp))
        w = self.window(str(folder), picker_mode=True)
        self.assertEqual(w.table_view.item(0, 0).text(), 'new.png')

    def test_sort_is_shared_by_views_and_restored(self):
        for name in ('a.txt', 'b.txt'):
            (Path(self.temp.name) / name).touch()
        w = self.window(self.temp.name)
        w.table_view.sortItems(0, MODULE['Qt'].DescendingOrder)
        table_names = [w.table_view.item(r, 0).text() for r in range(w.table_view.rowCount())]
        icon_names = [w.list_view.item(r).text() for r in range(w.list_view.count())]
        self.assertEqual(table_names, icon_names)
        other = self.window(self.temp.name)
        self.assertEqual(other.table_view.horizontalHeader().sortIndicatorOrder(), MODULE['Qt'].DescendingOrder)

    def test_upload_resume_overrides_application_default(self):
        folder = Path(self.temp.name) / 'Screenshots'
        folder.mkdir()
        self.window(str(folder))
        w = self.window(self.temp.name, picker_mode=True, picker_options={'resume': True})
        self.assertEqual(w._current_path, str(folder))
        self.assertTrue(w.btn_cut.isHidden())
        self.assertTrue(w.btn_compress.isHidden())

    def test_new_screenshot_appears_without_reopening(self):
        from PyQt5.QtTest import QTest
        w = self.window(self.temp.name, picker_mode=True)
        w.search_box.setText('new')
        (Path(self.temp.name) / 'new.png').touch()
        QTest.qWait(700)
        names = [w.table_view.item(r, 0).text() for r in range(w.table_view.rowCount())]
        self.assertIn('new.png', names)
        self.assertEqual(w.search_box.text(), 'new')

    def test_quick_access_is_populated_on_direct_folder_start(self):
        w = self.window(self.temp.name, picker_mode=True)
        labels = [w.qa_sidebar_layout.itemAt(i).widget().text() for i in range(w.qa_sidebar_layout.count())]
        for name in ('Desktop', 'Downloads', 'Documents', 'Pictures', 'Music', 'Videos'):
            self.assertIn(name, labels)

    def test_icon_preference_survives_reopening(self):
        w = self.window(self.temp.name)
        w.toggle_view_mode()
        self.assertEqual(self.window(self.temp.name)._view_mode, 'icons')

    def test_extensions_are_display_only_and_search_uses_real_name(self):
        (Path(self.temp.name) / 'report.txt').touch()
        w = self.window(self.temp.name)
        w._settings.update(extensions=False, wildcards=True)
        w.refresh()
        w.search_box.setText('*.txt')
        matches = [w.table_view.item(r, 0) for r in range(w.table_view.rowCount()) if not w.table_view.isRowHidden(r)]
        self.assertEqual([item.text() for item in matches], ['report'])
        self.assertTrue(matches[0].data(MODULE['Qt'].UserRole).endswith('report.txt'))

    def test_appearance_preferences_apply(self):
        w = self.window(self.temp.name)
        w._settings.update(compact=True, status_bar=False)
        w._apply_appearance()
        self.assertEqual(w.table_view.verticalHeader().defaultSectionSize(), 28)
        self.assertTrue(w.status.isHidden())

    def test_timeshift_snapshots_are_offered_for_permanent_delete(self):
        folder = Path(self.temp.name) / "timeshift" / "snapshots" / "2026-11-14_07-50-33"
        folder.mkdir(parents=True)
        (folder / "keep").write_text("snapshot")
        worker = MODULE["FileOpWorker"]("trash", [str(folder)])
        with patch("shutil.which", return_value=None):
            errors = worker._trash()
        self.assertEqual(worker.needs_permanent, [str(folder)])
        self.assertTrue(errors)
        self.assertEqual((folder / "keep").read_text(), "snapshot")

    def test_other_disk_delete_uses_that_disk_recycle_bin(self):
        disk = Path(self.temp.name) / "disk"
        disk.mkdir()
        source = disk / "notes.txt"
        source.write_text("notes")
        files = disk / "bin" / "files"
        info = disk / "bin" / "info"

        def fake_dirs(path):
            files.mkdir(parents=True, exist_ok=True)
            info.mkdir(parents=True, exist_ok=True)
            return str(files), str(info)

        worker = MODULE["FileOpWorker"]("trash", [str(source)])
        with (
            patch("shutil.which", return_value=None),
            patch.dict(worker._trash.__globals__, trash_directories=fake_dirs),
        ):
            errors = worker._trash()
        self.assertEqual(errors, [])
        self.assertFalse(source.exists())
        self.assertEqual((files / "notes.txt").read_text(), "notes")
        info_text = (info / "notes.txt.trashinfo").read_text()
        self.assertIn(str(source), info_text)
        self.assertEqual(MODULE["get_trash_info"](str(files / "notes.txt"))[0], str(source))

    def test_volume_trash_is_part_of_the_recycle_bin(self):
        uid = os.getuid()
        self.assertTrue(MODULE["is_recycle_bin_path"](f"/run/media/me/A/.Trash-{uid}/files/shot"))
        self.assertTrue(MODULE["is_system_snapshot"]("/run/media/me/A/timeshift/snapshots/2026-11-14_07-50-33"))
        self.assertTrue(MODULE["is_system_snapshot"]("/run/media/me/A/timeshift"))
        self.assertFalse(MODULE["is_system_snapshot"]("/home/me/Projects/app"))
        self.assertFalse(MODULE["is_recycle_bin_path"]("/run/media/me/A/timeshift/snapshots/shot"))

    def test_admin_delete_refuses_system_roots(self):
        self.assertFalse(MODULE["_safe_delete_target"]("/"))
        self.assertFalse(MODULE["_safe_delete_target"](os.path.expanduser("~")))
        refused = MODULE["remove_privileged"](["/"])
        self.assertTrue(refused)
        self.assertIn("Refusing", refused[0])

    def test_admin_delete_removes_a_protected_snapshot_folder(self):
        folder = Path(self.temp.name) / "disk" / "timeshift" / "snapshots" / "2026-11-14_07-50-33"
        folder.mkdir(parents=True)
        (folder / "file").write_text("old")
        calls = []

        def runner(argv, **kwargs):
            calls.append(argv)
            shutil.rmtree(folder)
            return SimpleNamespace(returncode=0, stdout="", stderr="")

        errors = MODULE["remove_privileged"]([str(folder)], runner=runner)
        self.assertEqual(errors, [])
        self.assertEqual(calls[0][:4], ["pkexec", "rm", "-rf", "--"])
        self.assertEqual(calls[0][4], str(folder))
        self.assertFalse(folder.exists())

    def test_permission_denied_delete_asks_for_one_admin_command(self):
        folder = Path(self.temp.name) / "disk" / "timeshift" / "snapshots" / "2026-11-14_08-03-18"
        folder.mkdir(parents=True)

        def denied(path, allow_privileged=True):
            return "privileged"

        worker = MODULE["FileOpWorker"]("delete", [str(folder)])
        with patch.dict(worker._delete.__globals__, remove_path=denied):
            errors = worker._delete()
        self.assertEqual(errors, [])
        self.assertEqual(worker.needs_admin, [str(folder)])

    def test_admin_delete_does_not_hide_the_password_window(self):
        folder = Path(self.temp.name) / "disk" / "timeshift"
        folder.mkdir(parents=True)
        seen = {}

        def runner(argv, **kwargs):
            seen["argv"] = argv
            seen["kwargs"] = kwargs
            shutil.rmtree(folder)
            return SimpleNamespace(returncode=0, stdout="", stderr="")

        errors = MODULE["remove_privileged"]([str(folder)], runner=runner)
        self.assertEqual(errors, [])
        self.assertNotIn("stdout", seen["kwargs"])
        self.assertEqual(seen["argv"][:4], ["pkexec", "rm", "-rf", "--"])

    def test_new_window_setting_dispatches_real_folder(self):
        from unittest.mock import patch
        folder = Path(self.temp.name) / 'child'
        folder.mkdir()
        w = self.window(self.temp.name)
        w._settings['new_window'] = True
        item = next(w.table_view.item(r, 0) for r in range(w.table_view.rowCount()) if w.table_view.item(r, 0).text() == 'child')
        with patch.dict(w._on_table_item_double_clicked.__globals__, open_in_new_window=lambda path: self.assertEqual(path, str(folder))):
            w._on_table_item_double_clicked(item)
        self.assertEqual(w._current_path, self.temp.name)
