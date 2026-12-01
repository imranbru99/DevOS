# Complete DevOS app and feature catalog

Generated from [`components/features/feature_catalog.py`](../components/features/feature_catalog.py) on **2 December 2026**.

All **121 selectable entries** are listed below. This is the catalog, not a list of applications installed on every PC. Presets, hardware filters, accounts, licenses, and package availability affect installation.

Delivery labels describe the configured source: base-image flag, DevOS handler, distribution package, Flatpak, web app, or setup script. A base-image flag can still be changed by installer selection. Optional packages may need downloads even on images with an offline archive.

## Office & documents

| App / feature | Catalog ID | Configured delivery |
| --- | --- | --- |
| ONLYOFFICE (Word, Excel, PowerPoint look-alike) | `onlyoffice` | Flatpak |
| LibreOffice Writer, Calc, Impress | `libreoffice` | Distribution packages |
| WPS Office | `wps` | Flatpak |
| Office-compatible fonts | `officefonts` | Distribution packages |
| Microsoft core fonts (Arial, Times New Roman, Verdana…) | `msfonts` | Distribution packages |
| PDF tools: merge, split, sign, annotate | `pdftools` | Distribution packages |
| Joplin notes | `notes` | Flatpak |
| Obsidian | `obsidian` | Flatpak |
| Calendar & reminders | `calendar` | Distribution packages |
| XMind mind maps | `mindmap` | Flatpak |
| Calibre | `calibre` | Distribution packages |

## Internet & email

| App / feature | Catalog ID | Configured delivery |
| --- | --- | --- |
| Google Chrome | `chrome` | DevOS handler, Setup script |
| Microsoft Edge | `edge` | Flatpak |
| Firefox | `firefox` | Flatpak |
| Brave | `brave` | Flatpak |
| Thunderbird email | `thunderbird` | Flatpak |
| Windows App (Microsoft) | `winapp` | Web app |
| Microsoft 365 (Word, Excel, PowerPoint online) | `m365web` | Web app |
| Outlook (Microsoft) | `outlookweb` | Web app |
| qBittorrent | `torrent` | Distribution packages |
| FileZilla | `filezilla` | Distribution packages |

## Calls & messaging

| App / feature | Catalog ID | Configured delivery |
| --- | --- | --- |
| WhatsApp | `whatsapp` | Flatpak |
| Zoom | `zoom` | Flatpak |
| Microsoft Teams | `teams` | Flatpak |
| Telegram | `telegram` | Flatpak |
| Discord | `discord` | Flatpak |
| Slack | `slack` | Flatpak |
| Signal | `signal` | Flatpak |

## Music & video

| App / feature | Catalog ID | Configured delivery |
| --- | --- | --- |
| VLC media player | `vlc` | Distribution packages |
| Spotify | `spotify` | Flatpak |
| Camera | `webcam` | Base-image flag, Distribution packages |
| Voice Recorder | `recorder` | Distribution packages |
| mpv | `mpv` | Distribution packages |
| Mixxx | `mixxx` | Distribution packages |
| Kid3 | `kid3` | Distribution packages |

## Photo, design & video editing

| App / feature | Catalog ID | Configured delivery |
| --- | --- | --- |
| Paint (KolourPaint) | `paint` | Distribution packages |
| Photoshop Alternative (Photopea) | `photopea` | Web app |
| Adobe Photoshop Web | `photoshop_web` | Web app |
| GIMP | `gimp` | Distribution packages |
| Krita | `krita` | Flatpak |
| Inkscape | `inkscape` | Distribution packages |
| Kdenlive video editor | `kdenlive` | Flatpak |
| OBS Studio | `obs` | Flatpak |
| Audacity | `audacity` | Flatpak |
| Blender | `blender` | Flatpak |
| HandBrake | `handbrake` | Flatpak |
| Scribus | `scribus` | Distribution packages |
| Darktable | `darktable` | Distribution packages |

## Games

| App / feature | Catalog ID | Configured delivery |
| --- | --- | --- |
| Steam | `steam` | Flatpak |
| Heroic (Epic Games, GOG, Amazon) | `heroic` | Flatpak |
| Lutris | `lutris` | Flatpak |
| ProtonUp-Qt | `protonup` | Flatpak |
| Xbox | `xbox` | Web app |

## Developer tools

| App / feature | Catalog ID | Configured delivery |
| --- | --- | --- |
| Google Antigravity | `antigravity` | DevOS handler, Setup script |
| Antigravity IDE | `antigravity-kde` | DevOS handler, Setup script |
| Cursor AI Code Editor | `cursor` | Setup script |
| Cursor Agent | `cursor-agent` | DevOS handler, Setup script |
| ChatGPT Desktop & Coding Agent | `chatgpt` | Flatpak |
| Claude Desktop | `claude` | Flatpak |
| OpenAI Codex CLI | `codex` | Setup script |
| PuTTY SSH & Telnet Client | `putty` | Distribution packages |
| Visual Studio Code | `vscode` | DevOS handler, Setup script |
| Web servers & databases | `devservers` | Distribution packages |
| Postman | `postman` | Flatpak |
| DBeaver | `dbeaver` | Flatpak |
| GitHub Desktop | `githubdesktop` | Flatpak |
| Android Studio | `androidstudio` | Flatpak |
| KiCad | `kicad` | Distribution packages |
| Geany | `geany` | Distribution packages |
| Meld | `meld` | Distribution packages |

## Everyday tools

| App / feature | Catalog ID | Configured delivery |
| --- | --- | --- |
| Calculator | `calculator` | Distribution packages |
| Notepad | `notepad` | Base-image flag, DevOS handler |
| Snipping Tool | `snip` | Distribution packages |
| Photos | `photos` | Base-image flag, DevOS handler |
| File Explorer | `explorer` | Base-image flag, DevOS handler |
| Terminal | `terminal` | Base-image flag, DevOS handler |
| Character Map | `charmap` | Distribution packages |
| Clock & alarms | `alarms` | Flatpak |
| Weather | `weather` | Web app |
| Maps | `maps` | Web app |
| OneDrive | `onedrive` | Web app |
| Disk usage map | `diskusage` | Distribution packages |
| Remote desktop (AnyDesk + RustDesk) | `remote` | Flatpak |
| Remote Desktop (Remmina) | `remmina` | Distribution packages |
| Scanner app | `scanner` | Distribution packages |
| System restore points (Timeshift) | `timeshift` | Distribution packages |
| Accessibility (screen reader, magnifier, on-screen keyboard) | `access` | Distribution packages |
| Flatpak app manager (Warehouse) | `appstore` | Flatpak |
| Nextcloud Desktop | `nextcloud` | Distribution packages |
| Stellarium | `stellarium` | Distribution packages |

## Security & privacy

| App / feature | Catalog ID | Configured delivery |
| --- | --- | --- |
| Firewall (on) | `firewall` | Base-image flag, Distribution packages |
| ClamTk virus scanner window | `antivirus` | Distribution packages |
| KeePassXC password manager | `passwords` | Distribution packages |
| Bitwarden | `bitwarden` | Flatpak |
| Fingerprint sign-in | `fingerprint` | Distribution packages |
| Company network (Active Directory) | `domain` | Distribution packages |
| KeePassXC | `keepassxc` | Distribution packages |

## Language & fonts

| App / feature | Catalog ID | Configured delivery |
| --- | --- | --- |
| Bangla typing (Avro phonetic) | `bangla` | Distribution packages |
| Fonts for all languages | `notofonts` | Base-image flag, Distribution packages |

## Windows & Android apps

| App / feature | Catalog ID | Configured delivery |
| --- | --- | --- |
| Windows apps (.exe, .msi) | `winapps` | Distribution packages |
| Windows virtual machine | `winvm` | Distribution packages |
| Bottles | `bottles` | Flatpak |
| Android apps (.apk) | `android` | Distribution packages |

## DevOS tools

| App / feature | Catalog ID | Configured delivery |
| --- | --- | --- |
| Task Manager | `taskman` | Base-image flag, DevOS handler |
| Network Usage | `netusage` | Base-image flag, DevOS handler |
| DevOS Security | `security` | Base-image flag, DevOS handler |
| DevOS Notes | `devosnotes` | Base-image flag, DevOS handler |
| Voice Typing (Win+Alt+A / H) | `voicetype` | Base-image flag, DevOS handler |
| AI on selected text (Win+Alt+Shift+A) | `aiactions` | Base-image flag, DevOS handler |
| Clipboard history (Win+V) | `clipboard` | Base-image flag, DevOS handler |
| Emoji panel (Win+.) | `emoji` | Base-image flag, DevOS handler |
| DevOS AI Code Agent | `codeagent` | Base-image flag, DevOS handler |
| Phone Link | `phonelink` | Base-image flag, DevOS handler |
| DevOS Share | `share` | Base-image flag, DevOS handler |
| Cloud Backup | `backup` | Base-image flag, DevOS handler |
| DevOS Vault | `vault` | Base-image flag, DevOS handler |
| Restore points | `restore` | Base-image flag, DevOS handler |

## Islamic & family

| App / feature | Catalog ID | Configured delivery |
| --- | --- | --- |
| Islamic DevOS: prayer times, Quran & Hadith | `islamic` | Base-image flag, DevOS handler |
| Kids Mode (parent PIN exit) | `kids` | Base-image flag, DevOS handler |
| Family Safety: block adult content | `familysafe` | Base-image flag, DevOS handler |
| Modesty filter: blur adult women body regions | `modesty` | Base-image flag, DevOS handler |

## Browse or change your selection

Open **DevOS Features**, or list the available entries:

```bash
devos-features list
```

Use the Features UI to review a selection and its download/setup requirements.
Third-party names identify the apps; they do not imply endorsement or universal compatibility.

[Back to the complete feature guide](../README.md#complete-feature-guide)
