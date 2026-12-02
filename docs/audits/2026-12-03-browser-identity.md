# Installer browser compatibility identity

The installer offers Default (Linux), Windows compatibility and macOS
compatibility. Default leaves native browser behavior untouched. The selected
choice appears in the summary, is persisted by devospreserve, and is applied
after preservation and before the features planner consumes install-choices.

The system default lives in `/etc/devos/browser-identity.json`. A user's
`~/.config/devos/browser-identity.json` overrides it. Browser Compatibility in
the app menu, the DevOS Browser menu or `devos-browser-identity --gui` can change
the user preference later. CLI commands `default`, `windows` and `macos` also
work. Invalid or damaged configuration falls back safely to native identity.

## Exact coverage

- DevOS Browser changes the platform segment of the actual engine User-Agent,
  preserving its version. Qt's Client Hints API also updates platform/version
  metadata where supported. Older Qt engines receive only the UA change.
- Chrome through the existing DevOS managed launcher gets a User-Agent flag.
  Its actual installed major version is retained in Chrome's reduced-UA format.
  No fixed fake Chrome release is shipped. Explicit caller UA arguments win.
  Client Hints and other platform signals are not overridden for Chrome.
- Browsers must be fully exited and reopened normally. The updater does not
  terminate them, delete profiles, change sandbox flags or add remote debugging.
- Other browsers and launches bypassing the managed wrapper are unchanged.

This is a compatibility preference, not Windows emulation, a speed/stability
setting, or a guarantee nobody can identify Linux. The installer and settings
explicitly state those limitations. Fonts, graphics, navigator.platform, workers,
browser capabilities and other signals can differ from Windows/macOS. Sites can
also offer the wrong native downloads for the selected compatibility identity.

## Validation

Six identity/installer tests and seven existing installer-boot tests pass.
A real Qt 6 WebEngine localhost integration test verifies Windows and macOS
User-Agent and Client Hints in both HTTP requests and JavaScript. A real QML
page test with mocked Calamares storage restores a saved choice, clicks the
Windows card and verifies packageChoice. The latter container lacks an SVG
decoder for one background fallback; the selection test still passes.
The full physical installer and installed Chrome have not been tested end to
end. Existing ISO files are unchanged until a new build is made.

Primary references: [Qt Client Hints API](https://doc.qt.io/qt-6/qwebengineclienthints.html),
[Chromium User-Agent override behavior](https://chromium.googlesource.com/chromium/src.git/+/main/docs/user_agent/README.md).
