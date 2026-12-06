#!/usr/bin/env python3
"""
DevOS Islamic - prayer times, Qibla, Hijri date, Ayah and Hadith of the day.

Opt-in: nothing runs and nothing is downloaded until the user presses
"Turn on" (or runs `devos-islamic enable`).

CLI:
  islamic_app.py [gui]               open the window (default)
  islamic_app.py enable              download the verified texts if missing (system-wide via
                                     pkexec, or into your home folder if that is declined) and
                                     start the reminder service for this account
  islamic_app.py disable             stop the reminder service (texts are kept)
  islamic_app.py times [--date D]    print the day's prayer times (D = YYYY-MM-DD)
  islamic_app.py today               today's times, Hijri date, Qibla, ayah and hadith as JSON
  islamic_app.py fetch-content [--system|--user]
                                     download + verify the Quran and Hadith texts

Settings live in ~/.config/devos/islamic.json (see notifier.DEFAULTS).
Everything above the GUI section is plain stdlib so it can be unit-tested;
PyQt5 is imported only when the window opens.
"""

import argparse
import html
import datetime as _dt
import json
import math
import os
import shutil
import subprocess
import sys
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import content  # noqa: E402
import notifier  # noqa: E402
import prayer_times as pt  # noqa: E402

APP_NAME = "DevOS Islamic"
SERVICE = "devos-islamic.service"
LAUNCHER = "/usr/local/bin/devos-islamic"
TEXT_SIZE_NOTE = "about 97 MB, downloaded once"


# ---------------------------------------------------------------------------
# Plain logic shared by the CLI and the window
# ---------------------------------------------------------------------------

def today_info(settings, now=None):
    """Everything the 'Today' screen shows, as plain data (also the `today` JSON)."""
    loc = pt.resolve_location(settings)
    now = (now or _dt.datetime.now(_dt.timezone.utc)).astimezone(loc["tz"])
    times = pt.times_for_settings(now.date(), settings)
    nxt = pt.next_prayer(times, now)
    if nxt is None:  # after Isha: the next one is tomorrow's Fajr
        tomorrow = pt.times_for_settings(now.date() + _dt.timedelta(days=1), settings)
        nxt = ("fajr", tomorrow["fajr"])
    y, m, d = pt.hijri_date(now.date(), settings.get("hijri_adjust", 0))
    return {
        "location": {"name": loc["name"], "lat": loc["lat"], "lon": loc["lon"],
                     "tz": str(getattr(loc["tz"], "key", loc["tz"]))},
        "date": now.date().isoformat(),
        "gregorian": now.strftime("%A, %d %B %Y"),
        "hijri": {"year": y, "month": m, "day": d, "month_name": pt.HIJRI_MONTHS[m - 1],
                  "month_arabic": pt.HIJRI_MONTHS_AR[m - 1],
                  "text": "%d %s %d AH" % (d, pt.HIJRI_MONTHS[m - 1], y)},
        "method": pt.METHODS[settings["method"]]["name"],
        "asr": "Hanafi" if settings["asr"] == "hanafi" else "Shafi'i / Maliki / Hanbali",
        "times": {k: v.strftime("%H:%M") for k, v in times.items()},
        "next": {"prayer": nxt[0], "at": nxt[1].isoformat(timespec="minutes"),
                 "seconds": int((nxt[1] - now).total_seconds())},
        "qibla": round(pt.qibla(loc["lat"], loc["lon"]), 1),
        "qibla_point": pt.compass_point(pt.qibla(loc["lat"], loc["lon"])),
        "_times": times, "_now": now,
    }


def arabic_digits(number):
    return str(number).translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))


def bangla_digits(number):
    return str(number).translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯"))


def lookup_public_place(timeout=12):
    """Ask a public IP-location service where this PC is. Raises on failure."""
    import urllib.request
    errors = []
    for url in ("https://ipwho.is/", "https://ipapi.co/json/"):
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": "DevOS-Islamic/1", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            return pt.parse_public_place(data)
        except Exception as exc:
            errors.append(str(exc))
    raise OSError(errors[-1] if errors else "Could not detect this PC's location.")


def local_timezone_name():
    """The PC's configured time zone, when the system will say."""
    try:
        out = subprocess.run(["timedatectl", "show", "-p", "Timezone", "--value"],
                             capture_output=True, text=True, timeout=3)
        name = (out.stdout or "").strip()
        if name and name != "n/a":
            return name
    except Exception:
        pass
    return ""


def app_icon_paths():
    """The copy beside this file, then the installed theme icons."""
    paths = [os.path.join(HERE, "devos-islamic.png"), os.path.join(HERE, "devos-islamic.svg")]
    for size in ("512x512", "256x256", "128x128", "64x64", "48x48", "32x32", "24x24", "22x22", "16x16"):
        paths.append("/usr/share/icons/hicolor/%s/apps/devos-islamic.png" % size)
    paths.append("/usr/share/icons/hicolor/scalable/apps/devos-islamic.svg")
    paths.append("/usr/share/pixmaps/devos-islamic.png")
    return [path for path in paths if os.path.isfile(path)]


def load_app_icon():
    """The crescent mark for the title bar, taskbar and the window header."""
    from PyQt5.QtGui import QIcon
    icon = QIcon()
    for path in app_icon_paths():
        icon.addFile(path)
    if icon.isNull():
        icon = QIcon.fromTheme("devos-islamic")
    return icon


def format_countdown(seconds):
    seconds = max(0, int(seconds))
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    return "%d:%02d:%02d" % (h, m, s) if h else "%02d:%02d" % (m, s)


def service_enabled():
    if not shutil.which("systemctl"):
        return False
    out = subprocess.run(["systemctl", "--user", "is-enabled", SERVICE],
                         capture_output=True, text=True)
    return out.stdout.strip() == "enabled"


def _self_command():
    if os.path.exists(LAUNCHER):
        return [LAUNCHER]
    return [sys.executable, os.path.abspath(__file__)]


def ensure_content(log=print):
    """Texts present? If not: system-wide via pkexec, else into the home folder."""
    if content.have_content():
        return content.data_dir()
    if content.is_root():
        return content.fetch_content(content.SYSTEM_DIR, log)
    if shutil.which("pkexec"):
        log("Asking for administrator approval to save the texts for every account on this PC…")
        rc = subprocess.call(["pkexec"] + _self_command() + ["fetch-content", "--system"])
        if rc == 0 and content.have_content():
            return content.data_dir()
        log("Saving the texts in your home folder instead.")
    return content.fetch_content(content.user_dir(), log)


def cmd_enable(_args):
    try:
        ensure_content()
    except content.ContentError as exc:
        # Prayer reminders work without the texts, so still turn them on.
        print("Texts not downloaded yet: %s" % exc)
    if not os.path.exists(notifier.settings_path()):
        notifier.save_settings(notifier.load_settings())
    try:
        notifier.ensure_clear_voice()
    except Exception:
        pass
    rc = subprocess.call(["systemctl", "--user", "enable", "--now", SERVICE])
    print("Prayer reminders are on." if rc == 0 else "Could not start the reminder service.")
    return rc


def cmd_disable(_args):
    rc = subprocess.call(["systemctl", "--user", "disable", "--now", SERVICE])
    print("Prayer reminders are off." if rc == 0 else "Could not stop the reminder service.")
    return rc


def cmd_times(args):
    settings = notifier.load_settings()
    loc = pt.resolve_location(settings)
    day = _dt.date.fromisoformat(args.date) if args.date else _dt.datetime.now(loc["tz"]).date()
    times = pt.times_for_settings(day, settings)
    print("%s · %s · %s" % (loc["name"], day.strftime("%a %d %b %Y"),
                            pt.hijri_text(day, settings.get("hijri_adjust", 0))))
    print("%s, Asr %s" % (pt.METHODS[settings["method"]]["name"], settings["asr"].capitalize()))
    for name in pt.PRAYERS:
        print("  %-8s %s" % (pt.PRAYER_LABELS[name], times[name].strftime("%H:%M")))
    return 0


def cmd_today(_args):
    settings = notifier.load_settings()
    info = today_info(settings)
    day = _dt.date.fromisoformat(info["date"])
    out = {k: v for k, v in info.items() if not k.startswith("_")}
    out["ayah"] = content.ayah_of_the_day(day)
    out["hadith"] = content.hadith_of_the_day(day)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


def cmd_fetch(args):
    if args.system and not content.is_root():
        print("--system needs administrator rights (run through pkexec).")
        return 1
    target = content.SYSTEM_DIR if args.system else (content.user_dir() if args.user else None)
    try:
        # flush=True so the window's progress line updates while it downloads
        content.fetch_content(target, lambda msg: print(msg, flush=True))
    except (content.ContentError, OSError) as exc:
        print("Download failed: %s" % exc)
        return 1
    return 0


# ---------------------------------------------------------------------------
# GUI (PyQt5 imported lazily)
# ---------------------------------------------------------------------------

STYLE = """
QWidget { background: #0b0f1a; color: #e2e8f0; font-family: "Inter", "Noto Sans"; font-size: 14px; }
QLabel, QCheckBox, QRadioButton { background: transparent; }
QLabel#title { font-size: 26px; font-weight: 700; color: #f8fafc; }
QLabel#hijri { font-size: 19px; font-weight: 600; color: #f8fafc; }
QLabel#muted { color: #94a3b8; }
QLabel#small { color: #64748b; font-size: 12px; }
QLabel#section { font-size: 16px; font-weight: 600; color: #f8fafc; }
QLabel#countdown { font-size: 40px; font-weight: 700; color: #f8fafc; }
QLabel#nextname { font-size: 15px; font-weight: 600; color: #7dd3fc; }
QLabel#ailabel { color: #fbbf24; font-size: 12px; font-weight: 600; }
QLabel#reference { color: #7dd3fc; font-size: 13px; font-weight: 600; }
QFrame#card { background: #0f172a; border: 1px solid #1e293b; border-radius: 16px; }
QFrame#hero { border: 1px solid #1e3a5f; border-radius: 18px;
  background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0c4a6e, stop:0.55 #0f172a, stop:1 #111827); }
QFrame#tile { background: #0f172a; border: 1px solid #1e293b; border-radius: 14px; }
QFrame#tileNext { border: 1px solid #38bdf8; border-radius: 14px;
  background: rgba(14, 165, 233, 0.18); }
QFrame#aibox { background: #111827; border: 1px dashed #334155; border-radius: 10px; }
QPushButton { background: #1e293b; border: 1px solid #334155; border-radius: 9px; padding: 7px 14px; color: #e2e8f0; }
QPushButton:hover { border-color: #38bdf8; }
QPushButton#primary { background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0284c7, stop:1 #0ea5e9);
  border-color: #38bdf8; color: white; font-weight: 600; }
QPushButton#nav { background: transparent; border: 1px solid transparent; color: #94a3b8; font-weight: 600; }
QPushButton#nav:checked { background: #0f172a; border-color: #1e293b; color: #f8fafc; }
QPushButton#seg { background: #0b1220; border: 1px solid #1e293b; border-radius: 8px; padding: 4px 10px; color: #94a3b8; }
QPushButton#seg:checked { background: #0c4a6e; border-color: #38bdf8; color: #f8fafc; }
QPushButton#speak { background: #0b1220; border: 1px solid #1e293b; border-radius: 8px; padding: 4px 12px;
  color: #7dd3fc; font-weight: 600; }
QPushButton#speak:hover { border-color: #38bdf8; color: #f8fafc; }
QPushButton#speak:checked { background: #0c4a6e; border-color: #38bdf8; color: #f8fafc; }
QPushButton:disabled { color: #64748b; }
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QTimeEdit {
  background: #0f172a; border: 1px solid #1e293b; border-radius: 8px; padding: 6px; }
QLineEdit#readSearch { background: #0f172a; border: 1px solid #334155; border-radius: 14px;
  padding: 12px 16px; font-size: 16px; color: #f8fafc; }
QLineEdit#readSearch:focus { border-color: #38bdf8; }
QPushButton#chip { background: #0b1220; border: 1px solid #1e293b; border-radius: 14px;
  padding: 6px 12px; color: #94a3b8; font-weight: 600; }
QPushButton#chip:hover { border-color: #38bdf8; color: #e2e8f0; }
QPushButton#chip:checked { background: #0c4a6e; border-color: #38bdf8; color: #f8fafc; }
QFrame#passage { background: #0c1222; border: 1px solid #1e3a5f; border-radius: 14px; }
QWidget#readRow { background: transparent; }
QListWidget { background: #0f172a; border: 1px solid #1e293b; border-radius: 8px; }
QListWidget::item { padding: 7px 12px; margin: 2px 4px; border-radius: 6px; }
QListWidget::item:hover { background: #e0f2fe; }
QListWidget::item:selected { background: #dbeafe; color: #0f172a; }
QCheckBox { spacing: 10px; padding: 5px 0; }
QCheckBox::indicator { width: 20px; height: 20px; border: 1px solid #64748b; border-radius: 5px; background: #0f172a; }
QCheckBox::indicator:checked { background: #0284c7; border: 3px solid #7dd3fc; }
QTabWidget#settingsTabs::pane { border: none; padding-top: 14px; }
QTabWidget#settingsTabs QTabBar::tab { padding: 12px 24px; margin-right: 8px; border-radius: 9px; color: #94a3b8; }
QTabWidget#settingsTabs QTabBar::tab:selected { background: #0c4a6e; color: #f8fafc; }
QTimeEdit:disabled { color: #64748b; border-color: #334155; }
QScrollArea { border: none; background: #0f172a; }
QWidget#cardbody { background: #0f172a; }
QScrollBar:vertical { background: transparent; width: 8px; }
QScrollBar::handle:vertical { background: #334155; border-radius: 4px; min-height: 30px; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; }
"""


def run_gui(screenshot=None):
    from PyQt5 import QtCore, QtGui, QtWidgets

    def pick_family(candidates, fallback):
        families = set(QtGui.QFontDatabase().families())
        for name in candidates:
            if name in families:
                return name
        return fallback

    class AiWorker(QtCore.QThread):
        done = QtCore.pyqtSignal(str)

        def __init__(self, item, lang, parent=None):
            super().__init__(parent)
            self.item, self.lang = item, lang

        def run(self):
            self.done.emit(content.ai_reflection(self.item, self.lang))

    class SpeakWorker(QtCore.QThread):
        """Speak one card's text off the UI thread; notifier waits so voices never overlap."""
        finished = QtCore.pyqtSignal()

        def __init__(self, text, lang, parent=None):
            super().__init__(parent)
            self.text, self.lang = text, lang

        def run(self):
            try:
                # full=True reads the whole card. Notifications stay shorter.
                notifier.speak_text(self.text, self.lang, full=True)
            finally:
                self.finished.emit()

    class PlaceWorker(QtCore.QThread):
        """Find this PC's city from its internet address. Does not save settings."""
        found = QtCore.pyqtSignal(object)

        def run(self):
            try:
                self.found.emit(lookup_public_place())
            except Exception as exc:
                self.found.emit({"error": str(exc)})

    class SearchWorker(QtCore.QThread):
        """Word search over the stored texts. The model is not asked."""
        done = QtCore.pyqtSignal(int, object)

        def __init__(self, token, query, scope, parent=None):
            super().__init__(parent)
            self.token, self.query, self.scope = token, query, scope

        def run(self):
            try:
                hits = content.search_library(self.query, self.scope)
            except Exception:
                hits = []
            self.done.emit(self.token, hits)

    class DhikrSpeakWorker(QtCore.QObject):
        """Daemon worker lets the preview close during slow voice setup."""
        finished = QtCore.pyqtSignal()

        def __init__(self, text):
            super().__init__()
            self.text = text
            self._running = False

        def isRunning(self):
            return self._running

        def start(self):
            self._running = True
            def work():
                try:
                    notifier.speak_text(self.text, "ar", full=True)
                finally:
                    self._running = False
                    try:
                        self.finished.emit()
                    except RuntimeError:
                        pass  # Application has already closed.
            threading.Thread(target=work, daemon=True, name="devos-dhikr-preview").start()

    class QiblaDial(QtWidgets.QWidget):
        """A compass rose with a needle at the Qibla bearing (from true north)."""

        def __init__(self, parent=None):
            super().__init__(parent)
            self.bearing = 0.0
            self.setMinimumSize(210, 210)

        def set_bearing(self, bearing):
            self.bearing = bearing
            self.update()

        def paintEvent(self, _event):
            p = QtGui.QPainter(self)
            p.setRenderHint(QtGui.QPainter.Antialiasing)
            side = min(self.width(), self.height()) - 8
            p.translate(self.width() / 2, self.height() / 2)
            r = side / 2
            light = False
            try:
                from devos_appearance import current_mode
                light = current_mode() in ("light", "mac-light")
            except Exception:
                pass
            grad = QtGui.QRadialGradient(0, 0, r)
            if light:
                grad.setColorAt(0, QtGui.QColor("#f8fafc"))
                grad.setColorAt(1, QtGui.QColor("#e2e8f0"))
                ring, tick_major, tick_minor = "#94a3b8", "#0284c7", "#cbd5e1"
                ink_n, ink_other = "#0f172a", "#64748b"
            else:
                grad.setColorAt(0, QtGui.QColor("#13213a"))
                grad.setColorAt(1, QtGui.QColor("#0b1220"))
                ring, tick_major, tick_minor = "#1e3a5f", "#38bdf8", "#334155"
                ink_n, ink_other = "#f8fafc", "#94a3b8"
            p.setBrush(grad)
            p.setPen(QtGui.QPen(QtGui.QColor(ring), 2))
            p.drawEllipse(QtCore.QPointF(0, 0), r, r)
            for deg in range(0, 360, 15):
                p.save()
                p.rotate(deg)
                major = deg % 90 == 0
                p.setPen(QtGui.QPen(QtGui.QColor(tick_major if major else tick_minor), 2 if major else 1))
                p.drawLine(QtCore.QPointF(0, -r + 4), QtCore.QPointF(0, -r + (14 if major else 9)))
                p.restore()
            font = p.font()
            font.setPointSizeF(max(8.0, r / 9))
            font.setBold(True)
            p.setFont(font)
            for label, deg in (("N", 0), ("E", 90), ("S", 180), ("W", 270)):
                rad = math.radians(deg)
                x, y = math.sin(rad) * (r - 28), -math.cos(rad) * (r - 28)
                p.setPen(QtGui.QColor(ink_n if label == "N" else ink_other))
                p.drawText(QtCore.QRectF(x - 12, y - 12, 24, 24), QtCore.Qt.AlignCenter, label)
            # needle
            p.save()
            p.rotate(self.bearing)
            needle = QtGui.QPolygonF([QtCore.QPointF(0, -r + 34), QtCore.QPointF(7, 0),
                                      QtCore.QPointF(0, 10), QtCore.QPointF(-7, 0)])
            ng = QtGui.QLinearGradient(0, -r, 0, 10)
            ng.setColorAt(0, QtGui.QColor("#fbbf24"))
            ng.setColorAt(1, QtGui.QColor("#38bdf8"))
            p.setPen(QtCore.Qt.NoPen)
            p.setBrush(ng)
            p.drawPolygon(needle)
            # Kaaba marker at the tip
            p.setBrush(QtGui.QColor("#111827"))
            p.setPen(QtGui.QPen(QtGui.QColor("#fbbf24"), 1.5))
            p.drawRect(QtCore.QRectF(-7, -r + 18, 14, 14))
            p.restore()
            p.setBrush(QtGui.QColor("#e2e8f0"))
            p.setPen(QtCore.Qt.NoPen)
            p.drawEllipse(QtCore.QPointF(0, 0), 4, 4)
            p.end()

    class TextCard(QtWidgets.QFrame):
        """Ayah / Hadith card: Arabic (RTL) + translation + source + optional AI reflection."""

        # Only one card speaks at a time across the whole window.
        _active_speak = None

        def __init__(self, title, fonts, parent=None):
            super().__init__(parent)
            self.setObjectName("card")
            self.fonts = fonts
            self.title = title
            self.item = None
            self.lang = "bn"
            self.worker = None
            self.speak_worker = None
            outer = QtWidgets.QVBoxLayout(self)
            outer.setContentsMargins(18, 16, 18, 16)
            outer.setSpacing(10)
            head = QtWidgets.QHBoxLayout()
            label = QtWidgets.QLabel(title)
            label.setObjectName("section")
            head.addWidget(label)
            head.addStretch(1)
            self.seg = QtWidgets.QButtonGroup(self)
            for code, text in (("bn", "বাংলা"), ("en", "English"), ("both", "Both")):
                b = QtWidgets.QPushButton(text)
                b.setObjectName("seg")
                b.setCheckable(True)
                b.setProperty("lang", code)
                if code == "bn":
                    b.setStyleSheet("font-family: '%s';" % fonts["bn"])
                self.seg.addButton(b)
                head.addWidget(b)
            self.seg.buttonClicked.connect(lambda b: self.set_lang(b.property("lang")))
            self.speak_btn = QtWidgets.QPushButton("Speak")
            self.speak_btn.setObjectName("speak")
            self.speak_btn.setToolTip(
                "Read this whole card aloud in one voice (Bangla neural TTS when online). "
                "Stop ends the reading.")
            self.speak_btn.setEnabled(False)
            self.speak_btn.clicked.connect(self.toggle_speak)
            head.addWidget(self.speak_btn)
            outer.addLayout(head)

            self.ref = QtWidgets.QLabel("")
            self.ref.setObjectName("reference")
            self.ref.setWordWrap(True)
            outer.addWidget(self.ref)

            body = QtWidgets.QWidget()
            body.setObjectName("cardbody")
            self.body_layout = QtWidgets.QVBoxLayout(body)
            self.body_layout.setContentsMargins(0, 0, 6, 0)
            self.body_layout.setSpacing(10)
            self.arabic = QtWidgets.QLabel("")
            self.arabic.setWordWrap(True)
            # AlignAbsolute: keep it on the right even though the paragraph is RTL
            # (plain AlignRight is mirrored to the left for right-to-left text).
            self.arabic.setLayoutDirection(QtCore.Qt.RightToLeft)
            self.arabic.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignAbsolute | QtCore.Qt.AlignTop)
            # Fonts go in the label's own style sheet: the window-wide QWidget rule
            # would otherwise override setFont() and shrink the Arabic to 14px.
            self.arabic.setStyleSheet("color: #f8fafc; font-family: '%s'; font-size: 27px;" % fonts["ar"])
            self.arabic.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
            self.bn = QtWidgets.QLabel("")
            self.bn.setWordWrap(True)
            self.bn.setStyleSheet("font-family: '%s'; font-size: 16px; color: #e2e8f0;" % fonts["bn"])
            self.bn.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
            self.en = QtWidgets.QLabel("")
            self.en.setWordWrap(True)
            self.en.setStyleSheet("font-size: 15px; color: #cbd5e1;")
            self.en.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
            for w in (self.arabic, self.bn, self.en):
                self.body_layout.addWidget(w)
            self.body_layout.addStretch(1)
            scroll = QtWidgets.QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(body)
            scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
            outer.addWidget(scroll, 1)

            self.translator = QtWidgets.QLabel("")
            self.translator.setObjectName("small")
            self.translator.setWordWrap(True)
            outer.addWidget(self.translator)

            row = QtWidgets.QHBoxLayout()
            self.explain = QtWidgets.QPushButton("✦  Explain with DevOS AI")
            self.explain.clicked.connect(self.ask_ai)
            row.addWidget(self.explain)
            row.addStretch(1)
            outer.addLayout(row)
            self.aibox = QtWidgets.QFrame()
            self.aibox.setObjectName("aibox")
            ai_layout = QtWidgets.QVBoxLayout(self.aibox)
            ai_layout.setContentsMargins(12, 10, 12, 10)
            ai_label = QtWidgets.QLabel(content.AI_LABEL)
            ai_label.setObjectName("ailabel")
            ai_label.setWordWrap(True)
            self.ai_text = QtWidgets.QLabel("")
            self.ai_text.setWordWrap(True)
            self.ai_text.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
            ai_layout.addWidget(ai_label)
            ai_layout.addWidget(self.ai_text)
            self.aibox.hide()
            outer.addWidget(self.aibox)

        def set_lang(self, lang):
            self.lang = lang
            for b in self.seg.buttons():
                b.setChecked(b.property("lang") == lang)
            self.bn.setVisible(lang in ("bn", "both"))
            self.en.setVisible(lang in ("en", "both"))
            self.show_translators()

        def show_translators(self):
            if not self.item:
                return
            tr = self.item["translators"]
            parts = ["Arabic: %s" % tr.get("ar", "")]
            if self.lang in ("bn", "both"):
                parts.append("Bangla: %s" % tr.get("bn", ""))
            if self.lang in ("en", "both") and (self.item.get("en") or "").strip():
                parts.append("English: %s" % tr.get("en", ""))
            self.translator.setText("  ·  ".join(parts))

        def set_item(self, item, missing_text=""):
            self.item = item
            self.aibox.hide()
            self.explain.setEnabled(bool(item))
            self.speak_btn.setEnabled(bool(item))
            if not item:
                self.ref.setText("")
                self.arabic.hide()
                self.bn.hide()
                self.en.setText(missing_text)
                self.en.show()
                self.translator.setText("")
                for button in self.seg.buttons():
                    button.setVisible(button.property("lang") == "bn")
                return
            has_en = bool((item.get("en") or "").strip())
            for button in self.seg.buttons():
                button.setVisible(has_en or button.property("lang") == "bn")
            if not has_en and self.lang != "bn":
                self.lang = "bn"
            self.ref.setText(item["reference"])
            self.arabic.show()
            self.arabic.setText(item["ar"])
            self.bn.setText(item["bn"])
            self.en.setText(item.get("en") or "")
            self.set_lang(self.lang)

        def speak_text_for_card(self):
            """Translation in the selected language (Bangla or English), with a short intro."""
            if not self.item:
                return "", "bn"
            lang = "bn" if self.lang == "bn" else "en"
            body = " ".join((self.item.get(lang) or self.item.get("bn") or "").split())
            if self.title.lower().startswith("ayah"):
                intro = "আজকের আয়াত। " if lang == "bn" else "Ayah of the day. "
            else:
                intro = "আজকের হাদিস। " if lang == "bn" else "Hadith of the day. "
            return intro + body, lang

        def toggle_speak(self):
            if self.speak_worker and self.speak_worker.isRunning():
                notifier._stop_speech()
                return
            # Stop any other card that is still speaking.
            other = TextCard._active_speak
            if other and other is not self and other.speak_worker and other.speak_worker.isRunning():
                notifier._stop_speech()
                other.speak_worker.wait(1500)
                other._speak_idle()
            text, lang = self.speak_text_for_card()
            if not text.strip():
                return
            self.speak_btn.setText("Stop")
            self.speak_btn.setEnabled(True)
            TextCard._active_speak = self
            self.speak_worker = SpeakWorker(text, lang, self)
            self.speak_worker.finished.connect(self._speak_idle)
            self.speak_worker.start()

        def _speak_idle(self):
            self.speak_btn.setText("Speak")
            self.speak_btn.setEnabled(bool(self.item))
            if TextCard._active_speak is self:
                TextCard._active_speak = None
            self.speak_worker = None

        def ask_ai(self):
            if not self.item or self.worker:
                return
            self.explain.setEnabled(False)
            self.explain.setText("Thinking…")
            self.aibox.show()
            self.ai_text.setText("DevOS AI is writing a short reflection…")
            lang = "bn" if self.lang == "bn" else "en"
            self.worker = AiWorker(self.item, lang, self)
            self.worker.done.connect(self.ai_done)
            self.worker.start()

        def ai_done(self, text):
            self.ai_text.setText(text)
            self.explain.setEnabled(True)
            self.explain.setText("✦  Explain with DevOS AI")
            self.worker = None

    class IslamicWindow(QtWidgets.QWidget):
        def __init__(self):
            super().__init__()
            self.setWindowTitle(APP_NAME)
            self._icon = load_app_icon()
            if not self._icon.isNull():
                self.setWindowIcon(self._icon)
            self.resize(1180, 820)
            self.setStyleSheet(STYLE)
            self.settings = notifier.load_settings()
            self.fonts = {
                # Amiri Quran (fonts-hosny-amiri) if the user installed it, else Noto Naskh
                # Arabic from fonts-noto-core, which covers every mark in the Uthmani text.
                "ar": pick_family(["Amiri Quran", "Noto Naskh Arabic", "Amiri", "Noto Sans Arabic"], "Sans"),
                "bn": pick_family(["Noto Sans Bengali", "Noto Serif Bengali", "Lohit Bengali"], "Sans"),
            }
            self.info = None
            self.loaded_day = None
            self.proc = None

            root = QtWidgets.QVBoxLayout(self)
            root.setContentsMargins(24, 18, 24, 18)
            root.setSpacing(14)

            # --- header
            self.header_box = QtWidgets.QWidget()
            header = QtWidgets.QHBoxLayout(self.header_box)
            header.setContentsMargins(0, 0, 0, 0)
            if not self._icon.isNull():
                mark = QtWidgets.QLabel()
                mark.setPixmap(self._icon.pixmap(40, 40))
                mark.setFixedSize(40, 40)
                header.addWidget(mark)
                header.addSpacing(10)
            titles = QtWidgets.QVBoxLayout()
            titles.setSpacing(2)
            title = QtWidgets.QLabel("DevOS Islamic")
            title.setObjectName("title")
            self.subtitle = QtWidgets.QLabel("")
            self.subtitle.setObjectName("muted")
            self.subtitle.setWordWrap(True)
            titles.addWidget(title)
            titles.addWidget(self.subtitle)
            header.addLayout(titles)
            header.addStretch(1)
            self.nav = QtWidgets.QButtonGroup(self)
            for i, text in enumerate(("Today", "Read", "Settings")):
                b = QtWidgets.QPushButton(text)
                b.setObjectName("nav")
                b.setCheckable(True)
                b.setChecked(i == 0)
                self.nav.addButton(b, i)
                header.addWidget(b)
            self.nav.buttonClicked[int].connect(lambda i: self.stack.setCurrentIndex(i))
            root.addWidget(self.header_box)

            self._read_ready = False
            self._rows = []
            self._hit_items = []
            self._page_rows = []
            self._page_offset = 0
            self._search_token = 0
            self._search_worker = None
            self._read_scale = 1
            self._read_show_en = False
            self._reading_focus = False
            self._focus_saved_scale = 1
            self.stack = QtWidgets.QStackedWidget()
            self.stack.addWidget(self.build_today())
            self.stack.addWidget(self.build_read())
            self.stack.addWidget(self.build_settings())
            root.addWidget(self.stack, 1)

            self.timer = QtCore.QTimer(self)
            self.timer.timeout.connect(self.tick)
            self.timer.start(1000)
            self.refresh()

        # ----- Today page
        def build_today(self):
            page = QtWidgets.QWidget()
            grid = QtWidgets.QGridLayout(page)
            grid.setContentsMargins(0, 0, 0, 0)
            grid.setHorizontalSpacing(14)
            grid.setVerticalSpacing(14)

            hero = QtWidgets.QFrame()
            hero.setObjectName("hero")
            h = QtWidgets.QHBoxLayout(hero)
            h.setContentsMargins(22, 16, 22, 16)
            dates = QtWidgets.QVBoxLayout()
            self.hijri_ar = QtWidgets.QLabel("")
            self.hijri_ar.setStyleSheet("color: #fbbf24; font-family: '%s'; font-size: 22px;" % self.fonts["ar"])
            self.hijri = QtWidgets.QLabel("")
            self.hijri.setObjectName("hijri")
            self.greg = QtWidgets.QLabel("")
            self.greg.setObjectName("muted")
            self.place = QtWidgets.QLabel("")
            self.place.setObjectName("small")
            for w in (self.hijri_ar, self.hijri, self.greg, self.place):
                dates.addWidget(w)
            h.addLayout(dates)
            h.addStretch(1)
            nextbox = QtWidgets.QVBoxLayout()
            nextbox.setSpacing(0)
            self.next_name = QtWidgets.QLabel("")
            self.next_name.setObjectName("nextname")
            self.next_name.setAlignment(QtCore.Qt.AlignRight)
            self.countdown = QtWidgets.QLabel("")
            self.countdown.setObjectName("countdown")
            self.countdown.setAlignment(QtCore.Qt.AlignRight)
            self.next_at = QtWidgets.QLabel("")
            self.next_at.setObjectName("muted")
            self.next_at.setAlignment(QtCore.Qt.AlignRight)
            for w in (self.next_name, self.countdown, self.next_at):
                nextbox.addWidget(w)
            h.addLayout(nextbox)
            grid.addWidget(hero, 0, 0, 1, 2)

            tiles = QtWidgets.QHBoxLayout()
            tiles.setSpacing(10)
            self.tiles = {}
            for name in pt.PRAYERS:
                f = QtWidgets.QFrame()
                f.setObjectName("tile")
                v = QtWidgets.QVBoxLayout(f)
                v.setContentsMargins(14, 10, 14, 10)
                n = QtWidgets.QLabel(pt.PRAYER_LABELS[name])
                n.setStyleSheet("color: #94a3b8; font-weight: 600;")
                t = QtWidgets.QLabel("--:--")
                t.setStyleSheet("font-size: 24px; font-weight: 700; color: #f8fafc;")
                v.addWidget(n)
                v.addWidget(t)
                tiles.addWidget(f)
                self.tiles[name] = (f, n, t)
            grid.addLayout(tiles, 1, 0, 1, 2)

            cards = QtWidgets.QHBoxLayout()
            cards.setSpacing(14)
            self.ayah_card = TextCard("Ayah of the day", self.fonts)
            self.hadith_card = TextCard("Hadith of the day", self.fonts)
            cards.addWidget(self.ayah_card, 1)
            cards.addWidget(self.hadith_card, 1)
            grid.addLayout(cards, 2, 0)

            side = QtWidgets.QFrame()
            side.setObjectName("card")
            side.setFixedWidth(270)
            s = QtWidgets.QVBoxLayout(side)
            s.setContentsMargins(16, 14, 16, 14)
            q = QtWidgets.QLabel("Qibla direction")
            q.setObjectName("section")
            s.addWidget(q)
            self.dial = QiblaDial()
            s.addWidget(self.dial, 1)
            self.qibla_text = QtWidgets.QLabel("")
            self.qibla_text.setAlignment(QtCore.Qt.AlignCenter)
            self.qibla_text.setStyleSheet("font-size: 18px; font-weight: 700; color: #f8fafc;")
            s.addWidget(self.qibla_text)
            hint = QtWidgets.QLabel("Degrees clockwise from true north. Line up north with a compass "
                                    "or your phone, then face the gold marker.")
            hint.setObjectName("small")
            hint.setWordWrap(True)
            s.addWidget(hint)
            s.addSpacing(8)
            self.reminder_state = QtWidgets.QLabel("")
            self.reminder_state.setObjectName("muted")
            self.reminder_state.setWordWrap(True)
            s.addWidget(self.reminder_state)
            self.toggle_btn = QtWidgets.QPushButton("")
            self.toggle_btn.setObjectName("primary")
            self.toggle_btn.clicked.connect(self.toggle_service)
            s.addWidget(self.toggle_btn)
            self.method_text = QtWidgets.QLabel("")
            self.method_text.setObjectName("small")
            self.method_text.setWordWrap(True)
            s.addWidget(self.method_text)
            grid.addWidget(side, 2, 1)
            grid.setRowStretch(2, 1)
            return page

        # ----- Read page: search and browse the downloaded texts
        def build_read(self):
            page = QtWidgets.QWidget()
            layout = QtWidgets.QVBoxLayout(page)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(10)

            self.read_tools_host = QtWidgets.QWidget()
            tools = QtWidgets.QHBoxLayout(self.read_tools_host)
            tools.setContentsMargins(0, 0, 0, 0)
            tools.setSpacing(8)
            self.read_search = QtWidgets.QLineEdit()
            self.read_search.setObjectName("readSearch")
            self.read_search.setPlaceholderText("খুঁজুন — আল্লাহ, নামাজ, رحمة")
            self.read_search.setClearButtonEnabled(True)
            self.read_search.setStyleSheet("font-family: '%s';" % self.fonts["bn"])
            tools.addWidget(self.read_search, 1)
            bn_font = "font-family: '%s';" % self.fonts["bn"]
            self.read_smaller = QtWidgets.QPushButton("ছোট")
            self.read_larger = QtWidgets.QPushButton("বড়")
            self.read_english = QtWidgets.QPushButton("ইংরেজি")
            self.read_english.setCheckable(True)
            self.read_english.setObjectName("chip")
            self.read_toc_btn = QtWidgets.QPushButton("তালিকা")
            self.read_toc_btn.setCheckable(True)
            self.read_toc_btn.setChecked(True)
            self.read_toc_btn.setObjectName("chip")
            self.read_full = QtWidgets.QPushButton("পূর্ণ উইন্ডো")
            self.read_full.setObjectName("primary")
            self.read_focus = QtWidgets.QPushButton("পূর্ণ পড়া")
            self.read_focus.setObjectName("primary")
            for button in (self.read_smaller, self.read_larger, self.read_english,
                           self.read_toc_btn, self.read_full, self.read_focus):
                button.setStyleSheet(bn_font)
                button.setCursor(QtCore.Qt.PointingHandCursor)
            self.read_smaller.clicked.connect(lambda: self.change_read_scale(-1))
            self.read_larger.clicked.connect(lambda: self.change_read_scale(1))
            self.read_english.clicked.connect(self.toggle_read_english)
            self.read_toc_btn.clicked.connect(self.toggle_read_list)
            self.read_full.clicked.connect(self.toggle_full_window)
            self.read_focus.clicked.connect(self.toggle_reading_focus)
            for button in (self.read_smaller, self.read_larger, self.read_english,
                           self.read_toc_btn, self.read_full, self.read_focus):
                tools.addWidget(button)
            layout.addWidget(self.read_tools_host)

            self.read_scope = QtWidgets.QButtonGroup(self)
            self.read_scope.setExclusive(True)
            # Two rows so the book names stay whole on a laptop, not squeezed into one line.
            scopes = [
                ("quran", "Quran"),
                ("bukhari", "Bukhari"),
                ("muslim", "Muslim"),
                ("abudawud", "Abu Dawud"),
                ("tirmidhi", "Tirmidhi"),
                ("nasai", "Nasa'i"),
                ("ibnmajah", "Ibn Majah"),
                ("nawawi", "Nawawi"),
                ("all", "All"),
            ]
            self.read_chips_host = QtWidgets.QWidget()
            chips_col = QtWidgets.QVBoxLayout(self.read_chips_host)
            chips_col.setContentsMargins(0, 0, 0, 0)
            chips_col.setSpacing(6)
            chip_rows = [QtWidgets.QHBoxLayout(), QtWidgets.QHBoxLayout()]
            for index, (key, label) in enumerate(scopes):
                button = QtWidgets.QPushButton(label)
                button.setObjectName("chip")
                button.setCheckable(True)
                button.setProperty("scope", key)
                button.setChecked(key == "quran")
                button.setSizePolicy(QtWidgets.QSizePolicy.Minimum, QtWidgets.QSizePolicy.Fixed)
                self.read_scope.addButton(button)
                chip_rows[0 if index < 5 else 1].addWidget(button)
            for row in chip_rows:
                row.setSpacing(6)
                row.addStretch(1)
                chips_col.addLayout(row)
            layout.addWidget(self.read_chips_host)

            credit = QtWidgets.QLabel(
                "আরবি মূল পাঠ। কুরআনের বাংলা মুহিউদ্দীন খান। হাদিসের বাংলা অনুবাদকের নাম ডাটাসেটে নেই। এআই আয়াত লেখে না।")
            credit.setObjectName("small")
            credit.setWordWrap(True)
            credit.setToolTip(content.LIBRARY_NOTE)
            self.read_credit = credit
            layout.addWidget(credit)
            self.read_missing = QtWidgets.QLabel("")
            self.read_missing.setObjectName("muted")
            self.read_missing.setWordWrap(True)
            self.read_missing.hide()
            layout.addWidget(self.read_missing)

            self.read_stack = QtWidgets.QStackedWidget()
            empty = QtWidgets.QFrame()
            empty.setObjectName("card")
            empty_layout = QtWidgets.QVBoxLayout(empty)
            empty_layout.setContentsMargins(28, 28, 28, 28)
            empty_layout.setSpacing(12)
            empty_title = QtWidgets.QLabel("Quran and Hadith are not on this PC yet")
            empty_title.setObjectName("section")
            empty_body = QtWidgets.QLabel(
                "Download the verified texts once (%s). Then search a Bangla or Arabic word, "
                "or open a surah and read. The words on screen are those texts. "
                "DevOS AI does not write them." % TEXT_SIZE_NOTE)
            empty_body.setObjectName("muted")
            empty_body.setWordWrap(True)
            open_download = QtWidgets.QPushButton("Open download in Settings")
            open_download.setObjectName("primary")
            open_download.clicked.connect(self.open_settings)
            empty_layout.addWidget(empty_title)
            empty_layout.addWidget(empty_body)
            empty_layout.addWidget(open_download, 0, QtCore.Qt.AlignLeft)
            empty_layout.addStretch(1)
            self.read_stack.addWidget(empty)

            browser = QtWidgets.QWidget()
            split = QtWidgets.QHBoxLayout(browser)
            split.setContentsMargins(0, 0, 0, 0)
            split.setSpacing(12)
            self.read_list_wrap = QtWidgets.QWidget()
            left = QtWidgets.QVBoxLayout(self.read_list_wrap)
            left.setContentsMargins(0, 0, 0, 0)
            self.read_heading = QtWidgets.QLabel("সূরাসমূহ")
            self.read_heading.setObjectName("section")
            self.read_heading.setStyleSheet("font-family: '%s';" % self.fonts["bn"])
            self.read_list = QtWidgets.QListWidget()
            self.read_list.setSpacing(2)
            self.read_list.currentRowChanged.connect(self.read_open_current)
            left.addWidget(self.read_heading)
            left.addWidget(self.read_list, 1)
            split.addWidget(self.read_list_wrap, 2)

            right = QtWidgets.QVBoxLayout()
            self.read_focus_bar = QtWidgets.QWidget()
            focus_row = QtWidgets.QHBoxLayout(self.read_focus_bar)
            focus_row.setContentsMargins(0, 0, 0, 0)
            self.read_exit_focus = QtWidgets.QPushButton("ফিরে যান")
            self.read_exit_focus.setObjectName("primary")
            self.read_exit_focus.setStyleSheet("font-family: '%s';" % self.fonts["bn"])
            self.read_exit_focus.clicked.connect(self.toggle_reading_focus)
            focus_row.addWidget(self.read_exit_focus)
            focus_row.addStretch(1)
            self.read_focus_bar.hide()
            right.addWidget(self.read_focus_bar)
            self.read_title = QtWidgets.QLabel("একটি সূরা বেছে নিন")
            self.read_title.setWordWrap(True)
            self.read_title.setStyleSheet("font-family: '%s'; font-size: 28px; font-weight: 700;" % self.fonts["bn"])
            self.read_subtitle = QtWidgets.QLabel("")
            self.read_subtitle.setObjectName("muted")
            self.read_subtitle.setWordWrap(True)
            self.read_scroll = QtWidgets.QScrollArea()
            self.read_scroll.setWidgetResizable(True)
            self.read_body = QtWidgets.QWidget()
            self.read_body.setObjectName("cardbody")
            self.read_passages = QtWidgets.QVBoxLayout(self.read_body)
            self.read_passages.setContentsMargins(0, 0, 8, 0)
            self.read_passages.setSpacing(10)
            self.read_scroll.setWidget(self.read_body)
            pager = QtWidgets.QHBoxLayout()
            self.read_prev = QtWidgets.QPushButton("আগের")
            self.read_next = QtWidgets.QPushButton("পরের")
            self.read_prev.setStyleSheet("font-family: '%s';" % self.fonts["bn"])
            self.read_next.setStyleSheet("font-family: '%s';" % self.fonts["bn"])
            self.read_prev.clicked.connect(lambda: self.read_turn(-1))
            self.read_next.clicked.connect(lambda: self.read_turn(1))
            self.read_page_label = QtWidgets.QLabel("")
            self.read_page_label.setObjectName("small")
            pager.addWidget(self.read_prev)
            pager.addWidget(self.read_next)
            pager.addWidget(self.read_page_label)
            pager.addStretch(1)
            right.addWidget(self.read_title)
            right.addWidget(self.read_subtitle)
            right.addWidget(self.read_scroll, 1)
            right.addLayout(pager)
            split.addLayout(right, 3)
            self.read_stack.addWidget(browser)
            layout.addWidget(self.read_stack, 1)

            self._search_timer = QtCore.QTimer(self)
            self._search_timer.setSingleShot(True)
            self._search_timer.setInterval(280)
            self._search_timer.timeout.connect(self.read_search_now)
            self.read_search.textChanged.connect(lambda _text: self._search_timer.start())
            self.read_scope.buttonClicked.connect(lambda _button: self.read_scope_changed())
            return page

        def open_settings(self):
            self.nav.button(2).setChecked(True)
            self.stack.setCurrentIndex(2)

        def _read_scope(self):
            button = self.read_scope.checkedButton()
            return button.property("scope") if button else "quran"

        def read_reload(self):
            ready = content.have_content()
            self.read_stack.setCurrentIndex(1 if ready else 0)
            missing = content.missing_books() if ready else []
            if missing:
                names = ", ".join(content.HADITH_COLLECTIONS[key]["name"] for key in missing)
                self.read_missing.setText(
                    "Not on this PC yet: %s. Download the texts again in Settings (%s) to add them."
                    % (names, TEXT_SIZE_NOTE))
                self.read_missing.show()
            else:
                self.read_missing.hide()
            if ready and not self._read_ready:
                self._read_ready = True
                self.read_show_toc()
            if not ready:
                self._read_ready = False

        def read_scope_changed(self):
            if len(content.fold_text(self.read_search.text())) >= 2:
                self.read_search_now()
            else:
                self.read_show_toc()

        def read_search_now(self):
            query = self.read_search.text()
            if len(content.fold_text(query)) < 2:
                self.read_show_toc()
                return
            self._search_token += 1
            token = self._search_token
            self.read_heading.setText("Searching…")
            worker = SearchWorker(token, query, self._read_scope(), self)
            worker.done.connect(self.read_search_done)
            self._search_worker = worker
            worker.start()

        def read_search_done(self, token, hits):
            if token != self._search_token:
                return
            self._hit_items = list(hits)
            self._fill_rows([])
            self.read_heading.setText("%d result%s" % (len(hits), "" if len(hits) == 1 else "s"))
            if not hits:
                self.read_title.setText("এই শব্দটি সেভ করা লেখায় নেই")
                self.read_subtitle.setText("")
                self._page_rows = []
                self._page_offset = 0
                self._show_passages()
                self._fill_rows([("No match", "Try another Bangla or Arabic word.", self.fonts["bn"],
                                  {"type": "info"})])
                return
            rows = []
            for index, hit in enumerate(hits):
                font = self.fonts["ar"] if hit.get("match_lang") == "ar" else self.fonts["bn"]
                rows.append((self._reader_label(hit), hit.get("snippet") or "", font, {"type": "hit", "index": index}))
            self._fill_rows(rows)
            self.read_list.setCurrentRow(0)

        def read_show_toc(self):
            scope = self._read_scope()
            self._hit_items = []
            if scope == "quran":
                self.read_heading.setText("সূরাসমূহ")
                self.read_title.setText("একটি সূরা বেছে নিন")
                self.read_subtitle.setText("")
                rows = []
                for surah in content.surahs():
                    name = content.bangla_surah_name(surah["number"]) or surah.get("english") or ""
                    title = "%s   %s" % (bangla_digits(surah["number"]), name)
                    rows.append((title, surah.get("arabic") or "", self.fonts["ar"],
                                 {"type": "surah", "number": surah["number"]}))
                self._fill_rows(rows)
            elif scope in content.HADITH_COLLECTIONS:
                spec = content.HADITH_COLLECTIONS[scope]
                self.read_heading.setText(spec["name"])
                self.read_title.setText("একটি অধ্যায় বেছে নিন")
                self.read_subtitle.setText("")
                rows = [(section["name"], "", self.fonts["bn"],
                         {"type": "section", "book": section["book"], "collection": scope,
                          "name": section["name"]})
                        for section in content.sections(scope)]
                self._fill_rows(rows)
            else:
                self.read_heading.setText("All books")
                self.read_title.setText("কুরআন ও সব হাদিস বইয়ে খুঁজতে একটি বাংলা বা আরবি শব্দ লিখুন")
                self.read_subtitle.setText("")
                self._page_rows = []
                self._page_offset = 0
                self._show_passages()
                self._fill_rows([("Search", "Matches come from the downloaded text only.", self.fonts["bn"],
                                  {"type": "info"})])
                return
            if self.read_list.count():
                self.read_list.setCurrentRow(0)

        def _fill_rows(self, rows):
            self.read_list.blockSignals(True)
            self.read_list.clear()
            self._rows = []
            for title, detail, font, payload in rows:
                item = QtWidgets.QListWidgetItem()
                item.setSizeHint(QtCore.QSize(0, 72 if detail else 42))
                self.read_list.addItem(item)
                self._rows.append(payload)
                wrap = QtWidgets.QWidget()
                wrap.setObjectName("readRow")
                wrap.setStyleSheet("background: transparent;")
                column = QtWidgets.QVBoxLayout(wrap)
                column.setContentsMargins(8, 4, 8, 4)
                column.setSpacing(2)
                heading = QtWidgets.QLabel(title)
                heading.setObjectName("reference")
                heading.setWordWrap(True)
                if any("\u0980" <= ch <= "\u09ff" for ch in title):
                    heading.setObjectName("")
                    heading.setStyleSheet(
                        "font-family: '%s'; font-size: 15px; font-weight: 600; color: #0f172a; background: transparent;"
                        % self.fonts["bn"])
                column.addWidget(heading)
                if detail:
                    line = QtWidgets.QLabel(detail)
                    line.setObjectName("muted")
                    line.setWordWrap(True)
                    line.setStyleSheet("font-family: '%s'; font-size: 13px; background: transparent;" % font)
                    column.addWidget(line)
                self.read_list.setItemWidget(item, wrap)
            self.read_list.blockSignals(False)

        def read_open_current(self, row):
            if row < 0 or row >= len(self._rows):
                return
            payload = self._rows[row]
            kind = payload.get("type")
            if kind == "surah":
                ayahs = content.read_surah(payload["number"])
                surah = next((item for item in content.surahs() if item["number"] == payload["number"]), None)
                name = content.bangla_surah_name(payload["number"]) or (surah or {}).get("english") or str(payload["number"])
                self.read_title.setText("সূরা %s" % name)
                bits = []
                if surah and surah.get("arabic"):
                    bits.append(surah["arabic"])
                if surah and surah.get("english"):
                    bits.append(surah["english"])
                self.read_subtitle.setText("    ".join(bits))
                self._page_rows = ayahs
                self._page_offset = 0
                self._show_passages()
            elif kind == "section":
                self.read_subtitle.setText("")
                self.read_title.setText("%s · %s" % (
                    content.HADITH_COLLECTIONS[payload["collection"]]["name"], payload.get("name") or ""))
                self._page_rows = content.read_section(payload["collection"], payload["book"])
                self._page_offset = 0
                self._show_passages()
            elif kind == "hit":
                hit = self._hit_items[payload["index"]]
                self.read_title.setText(self._reader_label(hit))
                self.read_subtitle.setText(hit.get("reference") or "")
                self._page_rows = [hit]
                self._page_offset = 0
                self._show_passages()

        def read_turn(self, direction):
            nxt = self._page_offset + direction * 24
            if nxt < 0 or nxt >= len(self._page_rows):
                return
            self._page_offset = nxt
            self._show_passages()

        def _reader_label(self, item):
            if item.get("kind") == "ayah" and item.get("surah"):
                name = content.bangla_surah_name(item["surah"])
                if name:
                    return "%s %s:%s" % (name, bangla_digits(item["surah"]), bangla_digits(item["ayah"]))
            return item.get("reference") or ""

        def change_read_scale(self, step):
            self._read_scale = max(0, min(3, self._read_scale + step))
            self._show_passages(keep_scroll=True)

        def toggle_read_english(self):
            self._read_show_en = self.read_english.isChecked()
            self._show_passages(keep_scroll=True)

        def toggle_read_list(self):
            self.read_list_wrap.setVisible(self.read_toc_btn.isChecked())

        def toggle_full_window(self):
            if self.isMaximized():
                self.showNormal()
            else:
                self.showMaximized()
            self._sync_full_window_button()

        def toggle_reading_focus(self):
            """Hide everything except the surah title and the ayahs."""
            self._reading_focus = not self._reading_focus
            on = self._reading_focus
            self.header_box.setVisible(not on)
            self.read_tools_host.setVisible(not on)
            self.read_chips_host.setVisible(not on)
            self.read_credit.setVisible(not on)
            if on:
                self._missing_was_visible = self.read_missing.isVisible()
                self.read_missing.hide()
                self.read_list_wrap.hide()
                self.read_focus_bar.show()
                self._focus_saved_scale = self._read_scale
                if self._read_scale < 2:
                    self._read_scale = 2
                    self._show_passages(keep_scroll=True)
                self._was_maximized = self.isMaximized()
                self.layout().setContentsMargins(40, 20, 40, 20)
                self.showMaximized()
            else:
                self.read_focus_bar.hide()
                if getattr(self, "_missing_was_visible", False):
                    self.read_missing.show()
                self.read_list_wrap.setVisible(self.read_toc_btn.isChecked())
                self._read_scale = self._focus_saved_scale
                self._show_passages(keep_scroll=True)
                self.layout().setContentsMargins(24, 18, 24, 18)
                if not getattr(self, "_was_maximized", False):
                    self.showNormal()

        def keyPressEvent(self, event):
            if event.key() == QtCore.Qt.Key_Escape and self._reading_focus:
                self.toggle_reading_focus()
                return
            super().keyPressEvent(event)

        def _sync_full_window_button(self):
            full = bool(self.windowState() & QtCore.Qt.WindowMaximized)
            self.read_full.setText("আগের আকার" if full else "পূর্ণ উইন্ডো")

        def changeEvent(self, event):
            if event.type() == QtCore.QEvent.WindowStateChange and getattr(self, "read_full", None) is not None:
                self._sync_full_window_button()
            super().changeEvent(event)

        def _read_sizes(self):
            step = max(0, min(3, self._read_scale))
            return 26 + step * 6, 17 + step * 3

        def _show_passages(self, keep_scroll=False):
            while self.read_passages.count():
                child = self.read_passages.takeAt(0)
                widget = child.widget()
                if widget is not None:
                    widget.deleteLater()
            rows = self._page_rows
            if self._page_offset >= len(rows):
                self._page_offset = max(0, ((len(rows) - 1) // 24) * 24) if rows else 0
            offset = self._page_offset
            chunk = rows[offset:offset + 24]
            if not chunk:
                note = QtWidgets.QLabel("এখনো কিছু খোলা হয়নি।")
                note.setObjectName("muted")
                note.setStyleSheet("font-family: '%s';" % self.fonts["bn"])
                self.read_passages.addWidget(note)
            for item in chunk:
                self.read_passages.addWidget(self._passage(item))
            self.read_passages.addStretch(1)
            if rows:
                last = min(len(rows), offset + 24)
                self.read_page_label.setText("%s–%s / %s" % (
                    bangla_digits(offset + 1), bangla_digits(last), bangla_digits(len(rows))))
            else:
                self.read_page_label.setText("")
            self.read_prev.setEnabled(offset > 0)
            self.read_next.setEnabled(offset + 24 < len(rows))
            bar = self.read_scroll.verticalScrollBar()
            bar.setValue(bar.value() if keep_scroll else 0)

        def _passage(self, item):
            arabic_px, bangla_px = self._read_sizes()
            frame = QtWidgets.QFrame()
            frame.setObjectName("passage")
            column = QtWidgets.QVBoxLayout(frame)
            column.setContentsMargins(18, 12, 18, 14)
            column.setSpacing(8)
            ref = QtWidgets.QLabel(self._reader_label(item))
            ref.setObjectName("reference")
            ref.setWordWrap(True)
            ref.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
            ref.setStyleSheet("font-family: '%s';" % self.fonts["bn"])
            arabic = QtWidgets.QLabel(item["ar"])
            arabic.setWordWrap(True)
            arabic.setLayoutDirection(QtCore.Qt.RightToLeft)
            arabic.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignAbsolute | QtCore.Qt.AlignTop)
            arabic.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
            arabic.setStyleSheet("color: #f8fafc; font-family: '%s'; font-size: %dpx; background: transparent;"
                                 % (self.fonts["ar"], arabic_px))
            bangla = QtWidgets.QLabel(item["bn"])
            bangla.setWordWrap(True)
            bangla.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
            bangla.setStyleSheet("font-family: '%s'; font-size: %dpx; color: #e2e8f0; background: transparent;"
                                 % (self.fonts["bn"], bangla_px))
            column.addWidget(ref)
            column.addWidget(arabic)
            column.addWidget(bangla)
            english = (item.get("en") or "").strip()
            if english and self._read_show_en:
                line = QtWidgets.QLabel(english)
                line.setWordWrap(True)
                line.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
                line.setStyleSheet("font-size: 15px; color: #94a3b8; background: transparent;")
                column.addWidget(line)
            return frame

        # ----- Settings page
        def build_settings(self):
            page = QtWidgets.QWidget()
            cols = QtWidgets.QVBoxLayout(page)
            cols.setContentsMargins(0, 0, 0, 0)
            cols.setSpacing(14)
            tabs = QtWidgets.QTabWidget()
            tabs.setObjectName("settingsTabs")
            cols.addWidget(tabs, 1)

            def add_tab(widget, title):
                scroll = QtWidgets.QScrollArea()
                scroll.setWidgetResizable(True)
                scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
                scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
                scroll.setWidget(widget)
                tabs.addTab(scroll, title)

            loc = QtWidgets.QFrame()
            loc.setObjectName("card")
            l = QtWidgets.QVBoxLayout(loc)
            l.setContentsMargins(18, 16, 18, 16)
            t = QtWidgets.QLabel("Location")
            t.setObjectName("section")
            l.addWidget(t)
            detect_row = QtWidgets.QHBoxLayout()
            self.detect_btn = QtWidgets.QPushButton("Detect my location")
            self.detect_btn.setObjectName("primary")
            self.detect_btn.clicked.connect(self.detect_location)
            self.detect_status = QtWidgets.QLabel("Uses this PC's internet address to pick the city. Press Save after.")
            self.detect_status.setObjectName("muted")
            self.detect_status.setWordWrap(True)
            detect_row.addWidget(self.detect_btn)
            detect_row.addWidget(self.detect_status, 1)
            l.addLayout(detect_row)
            self.city_search = QtWidgets.QLineEdit()
            self.city_search.setPlaceholderText("Search a city — e.g. Dhaka, Sylhet, London, Makkah")
            self.city_search.textChanged.connect(self.fill_cities)
            l.addWidget(self.city_search)
            self.city_list = QtWidgets.QListWidget()
            self.city_list.setMinimumHeight(180)
            l.addWidget(self.city_list, 1)
            self.manual = QtWidgets.QCheckBox("Use my own coordinates instead")
            l.addWidget(self.manual)
            form = QtWidgets.QFormLayout()
            self.lat = QtWidgets.QDoubleSpinBox()
            self.lat.setRange(-90, 90)
            self.lat.setDecimals(4)
            self.lon = QtWidgets.QDoubleSpinBox()
            self.lon.setRange(-180, 180)
            self.lon.setDecimals(4)
            self.tzname = QtWidgets.QLineEdit()
            self.tzname.setPlaceholderText("Time zone, e.g. Asia/Dhaka")
            form.addRow("Latitude", self.lat)
            form.addRow("Longitude", self.lon)
            form.addRow("Time zone", self.tzname)
            l.addLayout(form)
            add_tab(loc, "Location")

            calc = QtWidgets.QFrame()
            calc.setObjectName("card")
            c = QtWidgets.QVBoxLayout(calc)
            c.setContentsMargins(18, 16, 18, 16)
            t = QtWidgets.QLabel("Calculation")
            t.setObjectName("section")
            c.addWidget(t)
            f2 = QtWidgets.QFormLayout()
            self.method = QtWidgets.QComboBox()
            for key, m in pt.METHODS.items():
                self.method.addItem(m["name"], key)
            self.asr = QtWidgets.QComboBox()
            self.asr.addItem("Hanafi (later Asr)", "hanafi")
            self.asr.addItem("Shafi'i, Maliki, Hanbali", "shafi")
            self.hijri_adj = QtWidgets.QSpinBox()
            self.hijri_adj.setRange(-2, 2)
            self.hijri_adj.setSuffix(" day(s)")
            f2.addRow("Method", self.method)
            f2.addRow("Asr", self.asr)
            f2.addRow("Hijri date adjust", self.hijri_adj)
            c.addLayout(f2)
            note = QtWidgets.QLabel("Bangladesh, Pakistan and India mostly use Karachi + Hanafi. "
                                    "If your local mosque or moon sighting differs by a day, adjust the Hijri date.")
            note.setObjectName("small")
            note.setWordWrap(True)
            c.addWidget(note)

            c.addStretch(1)
            add_tab(calc, "Prayer times")
            notifications = QtWidgets.QFrame()
            notifications.setObjectName("card")
            c = QtWidgets.QVBoxLayout(notifications)
            c.setContentsMargins(24, 22, 24, 22)
            c.setSpacing(14)
            t = QtWidgets.QLabel("Notifications")
            t.setObjectName("section")
            c.addSpacing(8)
            c.addWidget(t)
            self.at_prayer = QtWidgets.QCheckBox("Notify me at each prayer time")
            c.addWidget(self.at_prayer)
            f3 = QtWidgets.QFormLayout()
            self.before = QtWidgets.QSpinBox()
            self.before.setRange(0, 120)
            self.before.setSuffix(" min before (0 = off)")
            f3.addRow("Reminder", self.before)
            c.addLayout(f3)
            self.daily = QtWidgets.QCheckBox("Daily Ayah and Hadith notification at")
            self.daily_time = QtWidgets.QTimeEdit()
            self.daily_time.setDisplayFormat("HH:mm")
            row = QtWidgets.QHBoxLayout()
            row.addWidget(self.daily)
            row.addWidget(self.daily_time)
            row.addStretch(1)
            c.addLayout(row)
            f4 = QtWidgets.QFormLayout()
            self.language = QtWidgets.QComboBox()
            self.language.addItem("বাংলা (Bangla)", "bn")
            self.language.addItem("English", "en")
            f4.addRow("Translation & spoken language", self.language)
            c.addLayout(f4)
            self.play_sound = QtWidgets.QCheckBox(
                "Play prayer and daily alert sounds")
            self.speak = QtWidgets.QCheckBox(
                "Speak prayer names and daily Ayah/Hadith")
            c.addWidget(self.play_sound)
            c.addWidget(self.speak)
            daily_note = QtWidgets.QLabel(
                "If the PC was off at the daily time, Ayah and Hadith still notify "
                "once later the same day — about a minute after you sign in.")
            daily_note.setObjectName("muted")
            daily_note.setWordWrap(True)
            c.addWidget(daily_note)
            notification_layout = c
            dhikr_group = QtWidgets.QFrame()
            dhikr_group.setObjectName("card")
            dhikr_layout = QtWidgets.QVBoxLayout(dhikr_group)
            dhikr_layout.setContentsMargins(24, 22, 24, 22)
            dhikr_layout.setSpacing(18)
            heading = QtWidgets.QLabel("Hourly dhikr")
            heading.setObjectName("section")
            dhikr_layout.addWidget(heading)
            self.hourly_dhikr = QtWidgets.QCheckBox("Enable hourly dhikr reminders")
            self.dhikr_speak = QtWidgets.QCheckBox("Speak the short dhikr in Arabic")
            dhikr_layout.addWidget(self.hourly_dhikr)
            dhikr_layout.addWidget(self.dhikr_speak)
            quiet = QtWidgets.QHBoxLayout()
            self.dhikr_quiet_enabled = QtWidgets.QCheckBox("Enable quiet hours")
            dhikr_layout.addWidget(self.dhikr_quiet_enabled)
            quiet.addWidget(QtWidgets.QLabel("Pause reminders from"))
            self.dhikr_quiet_start = QtWidgets.QTimeEdit()
            self.dhikr_quiet_end = QtWidgets.QTimeEdit()
            for clock in (self.dhikr_quiet_start, self.dhikr_quiet_end):
                clock.setDisplayFormat("HH:mm")
            quiet.addWidget(self.dhikr_quiet_start)
            quiet.addWidget(QtWidgets.QLabel("to"))
            quiet.addWidget(self.dhikr_quiet_end)
            quiet.addStretch(1)
            self.dhikr_quiet_enabled.toggled.connect(self.dhikr_quiet_start.setEnabled)
            self.dhikr_quiet_enabled.toggled.connect(self.dhikr_quiet_end.setEnabled)
            preview = QtWidgets.QPushButton("Preview && listen")
            preview.clicked.connect(self.preview_dhikr)
            dhikr_layout.addLayout(quiet)
            dhikr_layout.addWidget(preview)
            explanation = QtWidgets.QLabel(
                "%d sourced dhikr and duas; %d general entries rotate hourly. "
                "No missed-hour replay. Prayer and daily readings take priority. "
                "Uncheck quiet hours to allow reminders throughout the day and night. Browse occasion-specific duas in the library."
                % (len(notifier.dhikr.DHIKR), len(notifier.dhikr.HOURLY_DHIKR)))
            explanation.setWordWrap(True)
            explanation.setObjectName("small")
            dhikr_layout.addWidget(explanation)
            dhikr_layout.addStretch(1)
            add_tab(dhikr_group, "Hourly dhikr")
            c = notification_layout
            snd = QtWidgets.QHBoxLayout()
            self.sound = QtWidgets.QLineEdit()
            self.sound.setReadOnly(True)
            self.sound.setPlaceholderText("Optional adhan file — leave empty for the system chime")
            choose = QtWidgets.QPushButton("Choose…")
            choose.clicked.connect(self.choose_sound)
            clear = QtWidgets.QPushButton("Clear")
            clear.clicked.connect(lambda: self.sound.setText(""))
            test = QtWidgets.QPushButton("Test")
            test.clicked.connect(self.test_notify)
            snd.addWidget(self.sound, 1)
            snd.addWidget(choose)
            snd.addWidget(clear)
            snd.addWidget(test)
            c.addWidget(QtWidgets.QLabel("Optional adhan / reminder audio file"))
            c.addLayout(snd)
            c.addStretch(1)
            buttons = QtWidgets.QHBoxLayout()
            self.fetch_btn = QtWidgets.QPushButton("Download Quran && Hadith texts")
            self.fetch_btn.clicked.connect(self.fetch_texts)
            save = QtWidgets.QPushButton("Save")
            save.setObjectName("primary")
            save.clicked.connect(self.save)
            buttons.addWidget(self.fetch_btn)
            buttons.addStretch(1)
            buttons.addWidget(save)
            cols.addLayout(buttons)
            self.fetch_status = QtWidgets.QLabel("")
            self.fetch_status.setObjectName("muted")
            self.fetch_status.setWordWrap(True)
            self.fetch_bar = QtWidgets.QProgressBar()
            self.fetch_bar.setFixedHeight(18)
            self.fetch_bar.setTextVisible(True)
            self.fetch_bar.hide()
            cols.addWidget(self.fetch_status)
            cols.addWidget(self.fetch_bar)
            add_tab(notifications, "Notifications")
            # Put general notifications before the dedicated dhikr page.
            tabs.tabBar().moveTab(3, 2)
            self.load_form()
            return page

        def load_form(self):
            s = self.settings
            self.city_search.setText("")
            self.fill_cities("")
            items = self.city_list.findItems(s.get("city", "Dhaka"), QtCore.Qt.MatchExactly)
            if items:
                self.city_list.setCurrentItem(items[0])
            m = s.get("manual") or {}
            self.manual.setChecked(bool(s.get("manual")))
            self.lat.setValue(float(m.get("lat", 23.8103)))
            self.lon.setValue(float(m.get("lon", 90.4125)))
            self.tzname.setText(m.get("tz", "Asia/Dhaka"))
            self.method.setCurrentIndex(max(0, self.method.findData(s["method"])))
            self.asr.setCurrentIndex(max(0, self.asr.findData(s["asr"])))
            self.hijri_adj.setValue(int(s.get("hijri_adjust", 0)))
            self.at_prayer.setChecked(bool(s.get("notify_at_prayer", True)))
            self.before.setValue(int(s.get("remind_before_min", 10)))
            self.daily.setChecked(bool(s.get("daily_text", True)))
            hh, mm = notifier._parse_hhmm(s.get("daily_time"))
            self.daily_time.setTime(QtCore.QTime(hh, mm))
            self.language.setCurrentIndex(max(0, self.language.findData(s.get("language", "bn"))))
            self.play_sound.setChecked(bool(s.get("play_sound", True)))
            self.speak.setChecked(bool(s.get("speak", True)))
            self.sound.setText(s.get("sound", ""))
            self.hourly_dhikr.setChecked(bool(s.get("hourly_dhikr", True)))
            self.dhikr_speak.setChecked(bool(s.get("dhikr_speak", True)))
            enabled = s.get("dhikr_quiet_enabled", True)
            self.dhikr_quiet_enabled.setChecked(enabled)
            self.dhikr_quiet_start.setEnabled(enabled)
            self.dhikr_quiet_end.setEnabled(enabled)
            for widget, key in ((self.dhikr_quiet_start, "dhikr_quiet_start"), (self.dhikr_quiet_end, "dhikr_quiet_end")):
                hh, mm = notifier._parse_hhmm(s.get(key))
                widget.setTime(QtCore.QTime(hh, mm))

        def preview_dhikr(self):
            import dhikr
            dialog = QtWidgets.QDialog(self)
            dialog.setWindowTitle("Dhikr & dua library")
            dialog.setMinimumWidth(520)
            dialog.resize(680, 620)
            layout = QtWidgets.QVBoxLayout(dialog)
            category = QtWidgets.QComboBox()
            category.setObjectName("dhikr_category")
            category.addItem("All categories", "all")
            for key, label in dhikr.CATEGORIES.items():
                category.addItem(label, key)
            search = QtWidgets.QLineEdit()
            search.setObjectName("dhikr_search")
            search.setPlaceholderText("Search by title, Arabic, pronunciation or meaning")
            choices = QtWidgets.QComboBox()
            choices.setObjectName("dhikr_entries")
            choices.setSizeAdjustPolicy(QtWidgets.QComboBox.AdjustToMinimumContentsLengthWithIcon)
            choices.setMinimumContentsLength(20)
            count = QtWidgets.QLabel()
            for widget in (category, search, choices, count):
                layout.addWidget(widget)
            viewer = QtWidgets.QTextBrowser()
            viewer.setObjectName("dhikr_text")
            viewer.setOpenExternalLinks(True)
            viewer.setFrameShape(QtWidgets.QFrame.NoFrame)
            viewer.setStyleSheet("QTextBrowser { padding: 8px; background: transparent; }")
            layout.addWidget(viewer, 1)
            note = QtWidgets.QLabel("Arabic speech uses a synthesized voice; an internet connection may be needed. Preview reads the selected text once.")
            note.setWordWrap(True)
            layout.addWidget(note)
            buttons = QtWidgets.QHBoxLayout()
            listen = QtWidgets.QPushButton("Listen")
            close = QtWidgets.QPushButton("Close")
            buttons.addWidget(listen)
            buttons.addWidget(close)
            layout.addLayout(buttons)
            by_id = {item["id"]: item for item in dhikr.DHIKR}
            dialog.speech_worker = None
            def stop():
                if dialog.speech_worker and dialog.speech_worker.isRunning():
                    notifier._stop_speech()
            def selected():
                return by_id.get(choices.currentData())
            def update():
                stop()
                item = selected()
                listen.setEnabled(bool(item))
                if not item:
                    viewer.setPlainText("No matching entries. Try another search or category.")
                    return
                lang = self.language.currentData() or "bn"
                rotation = "Included in hourly rotation." if item["hourly"] else "Browse and listen for this occasion."
                text = (
                    '<p dir="rtl" align="center" style="font-family: &quot;%s&quot;; font-size: 30px; line-height: 150%%;">%s</p>'
                    '<p>%s</p><p>%s</p><p><a href="%s">%s</a></p><p>%s · %s</p><p>%s</p>'
                    % tuple(html.escape(str(value), quote=True) for value in (
                        self.fonts["ar"], item["ar"], item["transliteration"], item[lang],
                        item["url"], item["source"], dhikr.CATEGORIES[item["category"]], rotation, item["context"]))
                )
                viewer.setHtml(text)
                viewer.verticalScrollBar().setValue(0)
            def refill(*_):
                previous = choices.currentData()
                matches = dhikr.search(search.text(), category.currentData() or "all")
                choices.blockSignals(True)
                choices.clear()
                for item in matches:
                    choices.addItem(item["title"], item["id"])
                index = choices.findData(previous)
                if index >= 0:
                    choices.setCurrentIndex(index)
                choices.blockSignals(False)
                count.setText("%d of %d entries · %d in hourly rotation" % (len(matches), len(dhikr.DHIKR), len(dhikr.HOURLY_DHIKR)))
                update()
            def speak():
                if dialog.speech_worker and dialog.speech_worker.isRunning():
                    stop()
                    return
                item = selected()
                if not item:
                    return
                listen.setText("Stop")
                dialog.speech_worker = DhikrSpeakWorker(item["ar"])
                dialog.speech_worker.finished.connect(lambda: listen.setText("Listen"))
                dialog.speech_worker.start()
            choices.currentIndexChanged.connect(update)
            category.currentIndexChanged.connect(refill)
            search.textChanged.connect(refill)
            listen.clicked.connect(speak)
            close.clicked.connect(dialog.accept)
            dialog.finished.connect(stop)
            refill()
            if screenshot:
                def grab_preview():
                    root, ext = os.path.splitext(screenshot)
                    dialog.grab().save(root + "-dhikr" + ext)
                    category.setCurrentIndex(category.findData("morning_evening"))
                    app.processEvents()
                    dialog.grab().save(root + "-dhikr-morning" + ext)
                    dialog.accept()
                QtCore.QTimer.singleShot(250, grab_preview)
            dialog.exec_()
            self._dhikr_dialog = dialog

        def test_notify(self):
            lang = self.language.currentData() or "bn"
            fake = {
                "play_sound": self.play_sound.isChecked(),
                "speak": self.speak.isChecked(),
                "sound": self.sound.text(),
                "language": lang,
            }
            sound = notifier.resolve_sound(fake, "prayer") if fake["play_sound"] else ""
            speak = notifier.prayer_speech("dhuhr", fake) if fake["speak"] else ""
            notifier.notify(
                "Dhuhr time",
                "Test: this is how a prayer reminder looks and sounds.",
                sound=sound, speak=speak, language=lang,
            )

        def fill_cities(self, text):
            current = self.city_list.currentItem().text() if self.city_list.currentItem() else None
            self.city_list.clear()
            for name in pt.search_cities(text, limit=200):
                self.city_list.addItem(name)
            if current:
                items = self.city_list.findItems(current, QtCore.Qt.MatchExactly)
                if items:
                    self.city_list.setCurrentItem(items[0])

        def choose_sound(self):
            path, _ = QtWidgets.QFileDialog.getOpenFileName(
                self, "Choose a sound", os.path.expanduser("~"), "Audio (*.ogg *.oga *.wav *.flac *.mp3)")
            if path:
                self.sound.setText(path)

        def save(self):
            s = dict(self.settings)
            item = self.city_list.currentItem()
            if item:
                s["city"] = item.text()
            if self.manual.isChecked():
                tzname = self.tzname.text().strip()
                tz = pt.get_tz(tzname, None)
                s["manual"] = {"name": "My location", "lat": self.lat.value(), "lon": self.lon.value(),
                               "tz": tzname,
                               "offset": pt.utc_offset_hours(tz, _dt.date.today())}
            else:
                s["manual"] = None
            s["method"] = self.method.currentData()
            s["asr"] = self.asr.currentData()
            s["hijri_adjust"] = self.hijri_adj.value()
            s["notify_at_prayer"] = self.at_prayer.isChecked()
            s["remind_before_min"] = self.before.value()
            s["daily_text"] = self.daily.isChecked()
            s["daily_time"] = self.daily_time.time().toString("HH:mm")
            s["language"] = self.language.currentData()
            s["play_sound"] = self.play_sound.isChecked()
            s["speak"] = self.speak.isChecked()
            s["sound"] = self.sound.text()
            s["hourly_dhikr"] = self.hourly_dhikr.isChecked()
            s["dhikr_speak"] = self.dhikr_speak.isChecked()
            s["dhikr_quiet_enabled"] = self.dhikr_quiet_enabled.isChecked()
            s["dhikr_quiet_start"] = self.dhikr_quiet_start.time().toString("HH:mm")
            s["dhikr_quiet_end"] = self.dhikr_quiet_end.time().toString("HH:mm")
            notifier.save_settings(s)
            self.settings = notifier.load_settings()
            self.loaded_day = None
            self.refresh()
            self.nav.button(0).setChecked(True)
            self.stack.setCurrentIndex(0)

        def detect_location(self):
            if getattr(self, "_place_worker", None) and self._place_worker.isRunning():
                return
            self.detect_btn.setEnabled(False)
            self.detect_status.setText("Finding this PC's location…")
            self._place_worker = PlaceWorker(self)
            self._place_worker.found.connect(self._place_found)
            self._place_worker.start()

        def _place_found(self, place):
            self.detect_btn.setEnabled(True)
            if not isinstance(place, dict) or place.get("error"):
                self.detect_status.setText(
                    "Could not detect the location. Check the internet, or pick a city from the list.")
                return
            if not place.get("tz"):
                place = dict(place)
                place["tz"] = local_timezone_name()
            self.apply_detected_place(place)

        def apply_detected_place(self, place):
            choice = pt.choose_detected_place(
                place["lat"], place["lon"], place.get("city") or "", place.get("tz") or "")
            if choice["kind"] == "city":
                self.manual.setChecked(False)
                self.city_search.setText("")
                self.fill_cities("")
                items = self.city_list.findItems(choice["name"], QtCore.Qt.MatchExactly)
                if items:
                    self.city_list.setCurrentItem(items[0])
                    self.city_list.scrollToItem(items[0])
                km = choice.get("km")
                where = choice["name"] if km is None else "%s (about %d km)" % (choice["name"], round(km))
                self.detect_status.setText("This PC looks like %s. Press Save." % where)
                return
            self.manual.setChecked(True)
            self.lat.setValue(float(choice["lat"]))
            self.lon.setValue(float(choice["lon"]))
            self.tzname.setText(choice.get("tz") or local_timezone_name() or "Asia/Dhaka")
            near = choice.get("near") or "the nearest listed city"
            self.detect_status.setText(
                "No listed city is close. Using %.4f, %.4f near %s. Press Save."
                % (choice["lat"], choice["lon"], near))

        def _show_fetch(self, message):
            self.fetch_btn.setEnabled(False)
            self.fetch_btn.setText("Downloading…")
            self.fetch_status.setText(message)
            self.fetch_bar.setRange(0, 0)
            self.fetch_bar.setFormat("Starting…")
            self.fetch_bar.show()
            self._fetch_seen = 0

        def fetch_texts(self):
            if self.proc:
                return
            steps = content.download_step_count()
            self._fetch_total = steps
            self._show_fetch(
                "Downloading the Quran and Hadith (%s, %d files). A password window opens so every account on this PC can read them. If you cancel that window, they are saved only for you."
                % (TEXT_SIZE_NOTE, steps))
            self._start_fetch(["pkexec"] + _self_command() + ["fetch-content", "--system"], system=True)

        def _start_fetch(self, argv, system):
            self._fetch_system = system
            self.proc = QtCore.QProcess(self)
            self.proc.setProcessChannelMode(QtCore.QProcess.MergedChannels)
            self.proc.readyReadStandardOutput.connect(self.fetch_progress)
            self.proc.finished.connect(self.fetch_done)
            self.proc.start(argv[0], argv[1:])

        def fetch_progress(self):
            if not self.proc:
                return
            chunk = bytes(self.proc.readAllStandardOutput()).decode(errors="replace")
            for line in chunk.splitlines():
                line = line.strip()
                if not line:
                    continue
                if line.lower().startswith("downloading "):
                    self._fetch_seen = getattr(self, "_fetch_seen", 0) + 1
                    total = getattr(self, "_fetch_total", content.download_step_count())
                    self.fetch_bar.setRange(0, total)
                    self.fetch_bar.setValue(min(self._fetch_seen, total))
                    self.fetch_bar.setFormat("%d / %d" % (min(self._fetch_seen, total), total))
                    name = line.split(" ", 1)[-1]
                    self.fetch_status.setText("Downloading %s (%d of %d)" % (name, self._fetch_seen, total))
                else:
                    self.fetch_status.setText(line)

        def fetch_done(self, code, _status):
            proc = self.proc
            failed_start = proc is not None and proc.error() == QtCore.QProcess.FailedToStart
            self.proc = None
            if getattr(self, "_fetch_system", False) and (failed_start or code in (126, 127)):
                # Approval declined, or no password window: keep a private copy.
                why = ("The password window was cancelled." if code in (126, 127)
                       else "Administrator approval is not available on this PC.")
                self.fetch_status.setText("%s Saving the texts in your home folder instead…" % why)
                self.fetch_bar.setRange(0, 0)
                self._start_fetch(
                    [sys.executable, os.path.abspath(__file__), "fetch-content", "--user"], system=False)
                return
            self.fetch_finished(code)

        def fetch_finished(self, code):
            self.proc = None
            self.fetch_btn.setEnabled(True)
            self.fetch_btn.setText("Download Quran && Hadith texts")
            if code == 0 and not content.missing_books():
                self.fetch_status.setText("Texts downloaded and verified. Open Read to use them.")
                total = getattr(self, "_fetch_total", 1) or 1
                self.fetch_bar.setRange(0, total)
                self.fetch_bar.setValue(total)
                self.fetch_bar.setFormat("Done")
            elif code == 0:
                missing = ", ".join(content.missing_books())
                self.fetch_status.setText("Saved, but these books are still missing: %s. Try the download again." % missing)
            else:
                self.fetch_status.setText(
                    "The download did not finish. Check the internet connection and try again.")
                self.fetch_bar.hide()
            self.loaded_day = None
            self.refresh()

        def toggle_service(self):
            on = service_enabled()
            if on:
                subprocess.call(["systemctl", "--user", "disable", "--now", SERVICE])
            else:
                if not os.path.exists(notifier.settings_path()):
                    notifier.save_settings(self.settings)
                subprocess.call(["systemctl", "--user", "enable", "--now", SERVICE])
                if not content.have_content():
                    self.open_settings()
                    self.fetch_texts()
            self.update_service_state()

        def update_service_state(self):
            on = service_enabled()
            self.reminder_state.setText(
                "Prayer reminders are on." if on else
                "Prayer reminders are off. Turn them on to get a notification at each prayer time.")
            self.toggle_btn.setText("Turn reminders off" if on else "Turn on reminders")

        # ----- refresh / tick
        def refresh(self):
            self.info = today_info(self.settings)
            info = self.info
            self.hijri_ar.setText("%s %s %s هـ" % (arabic_digits(info["hijri"]["day"]), info["hijri"]["month_arabic"],
                                                 arabic_digits(info["hijri"]["year"])))
            self.hijri.setText(info["hijri"]["text"])
            self.greg.setText(info["gregorian"])
            self.place.setText("%s · %.4f, %.4f · %s" % (info["location"]["name"], info["location"]["lat"],
                                                        info["location"]["lon"], info["location"]["tz"]))
            self.subtitle.setText("Prayer times, Qibla, and the Quran and Hadith — search a word and read")
            self.read_reload()
            for name, (frame, _n, t) in self.tiles.items():
                t.setText(info["times"][name])
            q = info["qibla"]
            self.dial.set_bearing(q)
            self.qibla_text.setText("%.1f° %s" % (q, info["qibla_point"]))
            self.method_text.setText("%s · Asr: %s" % (info["method"], info["asr"]))
            self.update_service_state()
            day = _dt.date.fromisoformat(info["date"])
            if day != self.loaded_day:
                self.loaded_day = day
                lang = self.settings.get("language", "bn")
                missing = ("The Quran and Hadith texts are not on this PC yet. Open Settings and press "
                           "\"Download Quran & Hadith texts\" (%s)." % TEXT_SIZE_NOTE)
                for card, item in ((self.ayah_card, content.ayah_of_the_day(day)),
                                   (self.hadith_card, content.hadith_of_the_day(day))):
                    card.lang = lang
                    card.set_item(item, missing)
            self.tick()

        def tick(self):
            if not self.info:
                return
            now = _dt.datetime.now(_dt.timezone.utc)
            local = now.astimezone(self.info["_now"].tzinfo)
            if local.date().isoformat() != self.info["date"]:
                self.refresh()
                return
            nxt = pt.next_prayer(self.info["_times"], now)
            if nxt is None:
                tomorrow = pt.times_for_settings(local.date() + _dt.timedelta(days=1), self.settings)
                nxt = ("fajr", tomorrow["fajr"])
            name, at = nxt
            self.next_name.setText("Next: %s" % pt.PRAYER_LABELS[name])
            self.countdown.setText(format_countdown((at - now).total_seconds()))
            self.next_at.setText("at %s" % at.strftime("%H:%M"))
            for key, (frame, n, t) in self.tiles.items():
                is_next = key == name and at.date() == local.date()
                want = "tileNext" if is_next else "tile"
                if frame.objectName() != want:
                    frame.setObjectName(want)
                    frame.style().unpolish(frame)
                    frame.style().polish(frame)
                light = False
                try:
                    from devos_appearance import current_mode
                    light = current_mode() in ("light", "mac-light")
                except Exception:
                    pass
                if is_next:
                    # tileNext stays a blue wash; use dark ink in light mode.
                    ink = "#0f172a" if light else "#e0f2fe"
                elif key == "sunrise":
                    ink = "#64748b"
                else:
                    ink = "#334155" if light else "#94a3b8"
                n.setStyleSheet("color: %s; font-weight: 600;" % ink)

    # Keep confirmation and input dialogs consistent across DevOS apps.
    import sys as _dialog_sys
    from pathlib import Path as _DialogPath
    _dialog_sys.path.insert(0, str(_DialogPath(__file__).resolve().parent.parent))
    from devos_dialogs import install as _install_dialog_style
    from app_identity import prepare as prepare_identity
    prepare_identity("devos-islamic")
    app = QtWidgets.QApplication(sys.argv)
    _install_dialog_style(app)
    app.setApplicationName("devos-islamic")
    app.setApplicationDisplayName("DevOS Islamic")
    app.setDesktopFileName("devos-islamic")
    from app_identity import apply as apply_identity, show_window
    apply_identity(app, "devos-islamic")
    icon = load_app_icon()
    if not icon.isNull():
        app.setWindowIcon(icon)
    window = IslamicWindow()
    show_window(window, "devos-islamic")
    if screenshot:
        def grab():
            if os.environ.get("DEVOS_ISLAMIC_SHOT_QUERY"):
                window.resize(1240, 820)
                app.processEvents()
            window.grab().save(screenshot)
            window.stack.setCurrentIndex(1)
            window.nav.button(1).setChecked(True)
            QtCore.QTimer.singleShot(300, grab_read)

        def grab_read():
            root, ext = os.path.splitext(screenshot)
            scope = os.environ.get("DEVOS_ISLAMIC_SHOT_SCOPE", "")
            if scope:
                for button in window.read_scope.buttons():
                    if button.property("scope") == scope:
                        button.setChecked(True)
                        break
                app.processEvents()
            query = os.environ.get("DEVOS_ISLAMIC_SHOT_QUERY", "")
            if query and content.have_content():
                window.read_search.setText(query)
                window.read_search_now()
                for _ in range(40):
                    app.processEvents()
                    if window.read_heading.text() != "Searching…":
                        break
                    QtCore.QThread.msleep(50)
                app.processEvents()
            if os.environ.get("DEVOS_ISLAMIC_SHOT_FOCUS"):
                if not window._reading_focus:
                    window.toggle_reading_focus()
                app.processEvents()
            window.grab().save(root + "-read" + ext)
            window.stack.setCurrentIndex(2)
            window.nav.button(2).setChecked(True)
            QtCore.QTimer.singleShot(300, grab_settings)

        def grab_settings():
            root, ext = os.path.splitext(screenshot)
            window.grab().save(root + "-settings" + ext)
            tabs = window.findChild(QtWidgets.QTabWidget, "settingsTabs")
            tabs.setCurrentIndex(3)
            window.dhikr_quiet_enabled.setChecked(False)
            assert not window.dhikr_quiet_start.isEnabled()
            assert not window.dhikr_quiet_end.isEnabled()
            window.dhikr_quiet_enabled.setChecked(True)
            assert window.dhikr_quiet_start.isEnabled()
            assert window.dhikr_quiet_end.isEnabled()
            app.processEvents()
            window.grab().save(root + "-dhikr-settings" + ext)
            window.preview_dhikr()
            app.quit()
        QtCore.QTimer.singleShot(800, grab)
    return app.exec_()


def _normalize_argv(argv):
    """Drop a duplicated leading 'gui' (launcher + .desktop both used to pass it)."""
    if argv is None:
        return None
    argv = list(argv)
    while len(argv) >= 2 and argv[0] == "gui" and argv[1] == "gui":
        argv.pop(0)
    return argv


def main(argv=None):
    parser = argparse.ArgumentParser(prog="devos-islamic", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="cmd")
    gui = sub.add_parser("gui", help="open the window (default)")
    gui.add_argument("--screenshot", help=argparse.SUPPRESS)
    sub.add_parser("enable", help="download texts if needed and turn on prayer reminders")
    sub.add_parser("disable", help="turn off prayer reminders")
    times = sub.add_parser("times", help="print prayer times")
    times.add_argument("--date", help="YYYY-MM-DD (default: today)")
    sub.add_parser("today", help="today's information as JSON")
    fetch = sub.add_parser("fetch-content", help="download and verify the Quran and Hadith texts")
    where = fetch.add_mutually_exclusive_group()
    where.add_argument("--system", action="store_true", help="into %s (needs root)" % content.SYSTEM_DIR)
    where.add_argument("--user", action="store_true", help="into ~/.local/share/DevOS/islamic")
    args = parser.parse_args(_normalize_argv(argv))
    if args.cmd in (None, "gui"):
        return run_gui(getattr(args, "screenshot", None))
    return {"enable": cmd_enable, "disable": cmd_disable, "times": cmd_times,
            "today": cmd_today, "fetch-content": cmd_fetch}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
