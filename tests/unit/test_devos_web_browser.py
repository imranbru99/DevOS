"""DevOS Browser must render modern sites with a current engine."""

import os
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def read(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as handle:
        return handle.read()


class TestDevOSWebBrowser(unittest.TestCase):
    def test_compact_navigation_has_no_duplicate_menu_arrows(self):
        text = read("components/browser/web_browser.py")
        self.assertIn("QToolButton::menu-indicator {{ image: none;", text)
        self.assertIn('self.new_tab_button.setText("+")', text)
        self.assertIn("Search the web. Find your next idea.", text)
        self.assertNotIn("Private browsing · Local bookmarks · Always on DevOS", text)
        self.assertIn("self.centralWidget().layout().insertWidget(0, tabs_row)", text)
        self.assertNotIn("self.setMenuWidget(title)", text)
        self.assertIn('command("New window", self.open_window, "Ctrl+N")', text)
        self.assertIn('new_window.setText("New window")', text)
        self.assertIn("flags.WindowMinMaxButtonsHint | flags.WindowCloseButtonHint", text)
        self.assertNotIn("FramelessWindowHint", text)
        self.assertNotIn("window_buttons", text)
        self.assertIn('show_window(window, "devos-browser")', text)

    def test_launcher_opens_the_devos_window(self):
        text = read("build/includes.chroot/usr/local/bin/devos-web-browser")
        self.assertNotIn("google-chrome", text)
        self.assertNotIn("CHROME_DESKTOP", text)
        self.assertIn("web_browser.py", text)
        self.assertIn("DevOS Browser opens its own window", text)

    def test_builtin_window_enables_javascript_and_does_not_mark_the_client(self):
        text = read("components/browser/web_browser.py")
        image = read("build/includes.chroot/usr/local/share/devos/components/browser/web_browser.py")
        self.assertEqual(text, image)
        self.assertIn("JavascriptEnabled", text)
        self.assertIn("WebGLEnabled", text)
        self.assertIn("QT_MAJOR", text)
        self.assertIn("from PyQt6.QtWebEngineWidgets import QWebEngineView", text)
        self.assertIn('tabs_row.setObjectName("browserTabRow")', text)
        self.assertNotIn("DevOSBrowser/2.0", text)
        self.assertNotIn('setText("Sec"', text)
        desktop = read("build/includes.chroot/usr/share/applications/devos-browser.desktop")
        self.assertIn("Exec=/usr/local/bin/devos-web-browser %U", desktop)
        self.assertIn("Name=DevOS Browser", desktop)


if __name__ == "__main__":
    unittest.main()
