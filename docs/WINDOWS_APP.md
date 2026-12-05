# Windows App on DevOS

Windows App uses Microsoft's official web portal at https://windows.cloud.microsoft/.
The launcher prefers Google Chrome, then Microsoft Edge or Chromium. Its normal
launch uses the browser profile that registered Windows App. Setting
`DEVOS_WINDOWS_APP_ISOLATED=1` selects a persistent profile under
`~/.local/share/devos/windows-app/<browser>`.

Cloud PC uses `window.open()` inside the portal. That stays in the Windows App
window only when launch uses an installed PWA (`--app-id`) plus Chrome's
`PwaNavigationCapturing` flag. A plain `--app=URL` window sends Cloud PC into a
normal Chrome tab — DevOS therefore prefers the everyday Chrome/Edge PWA (same
path as other Features web apps via `devos-pwa`), and only falls back to the
isolated profile when `DEVOS_WINDOWS_APP_ISOLATED=1`. Set `DEVOS_WINDOWS_APP_ID`
to pin an id.

The first launch of the isolated profile requires signing in. Existing browser
profiles and active Cloud PC sessions are left intact; no cookies or credentials
are copied. Browser startup errors are written to
`~/.local/state/devos/windows-app-browser.log`. Existing Windows App shortcuts are
routed through the same launcher. The DevOS reminder remains a local timer, not a
live measurement of the remote connection.

The DevOS companion follows the DevOS theme. Microsoft's web portal has its own
setting: Settings (cog) → Dark Mode off for light mode. The portal does not pass
that preference to the Cloud PC. Inside remote Windows, use Settings →
Personalization → Colors → Choose your mode → Light.

Microsoft reference: https://learn.microsoft.com/en-us/windows-app/display-settings

Remmina is an alternative for an administrator-provided compatible RDP connection;
it is not assumed to be a drop-in replacement for a Windows 365 web sign-in.

The normal Start-menu **Windows App** shortcut opens Microsoft's web Windows App
as a real app window (Chrome/Edge `--app-id` PWA). That keeps Cloud PC login and
remote apps inside Windows App. It does **not** use `xdg-open` (plain Chrome tab)
and does **not** prompt for the unofficial Flatpak client. Use
`devos-windows-app --install-client` only if you explicitly want that Flatpak.

Run `devos-windows-app --reminder` for the optional reminder companion. Opening a
login page does not start its countdown; start reminders after connecting.

The installed Chrome PWA keeps its native window identity, including Cloud PC
popups. In windowed mode, use the title bar to minimize or close the local
window. For a full-screen Cloud PC session, leave full screen from the session
toolbar to bring the title bar back. Close and reopen Windows App after a launcher
update.
