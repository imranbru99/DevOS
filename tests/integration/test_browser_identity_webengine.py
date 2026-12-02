"""Real localhost request/JS identity check. Requires Qt 6 WebEngine."""
import importlib.util
import json
import os
from pathlib import Path
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from PyQt6.QtCore import QEventLoop, QTimer, QUrl
from PyQt6.QtWidgets import QApplication
from PyQt6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
from PyQt6 import sip

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('identity', ROOT/'components/browser/identity.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
requests = []


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        requests.append(dict(self.headers))
        self.send_response(200)
        self.send_header('Content-Type', 'text/html')
        self.end_headers()
        self.wfile.write(b'<!doctype html><title>Local identity test</title><p>Local test only</p>')
    def log_message(self, *args): pass


app = QApplication(['devos-identity-test'])
server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
try:
    for mode, expected in [('windows', 'Windows'), ('macos', 'macOS')]:
        profile = QWebEngineProfile(app)
        original = profile.httpUserAgent()
        status = m.apply_profile(profile, mode)
        assert status['client_hints'] == 'configured', status
        page = QWebEnginePage(profile, app)
        loop = QEventLoop()
        result = []
        def ready(ok):
            if not ok:
                result.append({'error': 'load failed'})
                loop.quit()
                return
            page.runJavaScript('JSON.stringify({ua:navigator.userAgent, platform:navigator.userAgentData.platform})',
                               lambda value: (result.append(json.loads(value)), loop.quit()))
        page.loadFinished.connect(ready)
        page.load(QUrl(f'http://127.0.0.1:{server.server_port}/?mode={mode}'))
        QTimer.singleShot(15000, loop.quit)
        loop.exec()
        assert result and 'error' not in result[0], result
        assert result[0]['platform'] == expected, result
        assert ('Windows' if mode == 'windows' else 'Macintosh') in result[0]['ua'], result
        headers = next(h for h in reversed(requests) if h.get('User-Agent') == profile.httpUserAgent())
        assert expected in {k.lower(): v for k, v in headers.items()}.get('sec-ch-ua-platform', ''), headers
        print(mode+': actual User-Agent and Client Hints matched in HTTP and JavaScript')
        sip.delete(page)
        sip.delete(profile)
finally:
    server.shutdown()
