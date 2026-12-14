<a name="top"></a>
<p align="center">
  <img src="build/includes.chroot/etc/calamares/branding/devos/logo.png" width="72" alt="DevOS">
</p>
<h1 align="center">DevOS 26.04 LTS</h1>
<p align="center"><strong>A familiar desktop for everyday work, local AI and software development.</strong><br>
Ubuntu 26.04 LTS · KDE Plasma · 64-bit Intel and AMD PCs</p>

<p align="center">
  <a href="https://drive.google.com/drive/folders/1RHM8niXwkPsqzOkiMxxp4tpf41bnyJ01?usp=sharing"><img src="docs/images/showcase/download-iso.svg" width="356" alt="Download DevOS ISO from the Google Drive folder"></a>
</p>

<p align="center">
  <strong><a href="https://drive.google.com/drive/folders/1RHM8niXwkPsqzOkiMxxp4tpf41bnyJ01?usp=sharing">Open ISO downloads</a></strong> ·
  <a href="#try-devos">USB &amp; installation guide</a> ·
  <a href="#keep-an-existing-installation-current">Update an existing PC</a>
</p>

> **Looking for the installer?** Open the folder above, select a file ending in `.iso` and choose **Download**.
> GitHub’s **Code → Download ZIP** gives you source code. The `devos-update.tar.gz` release asset updates an existing installation.
> If the folder has no visible ISO, [report a missing download](https://github.com/imranbru99/DevOS/issues/new) or [build from source](#build-and-contribute).

<p align="center">
  <a href="#a-closer-look">Screenshots</a> ·
  <a href="#complete-feature-guide">Feature guide</a> ·
  <a href="#app-directory">120 app choices</a> ·
  <a href="#first-day-with-devos">First steps</a> ·
  <a href="#troubleshooting">Help</a> ·
  <a href="#documentation">Docs</a>
</p>

![DevOS — Your desktop. Your intelligence.](docs/images/showcase/hero.svg)

**DevOS is a Linux desktop built around the way you work.** Open This PC to manage drives, dictate a note in Bangla or English, ask a local model to explain a log, or run the same development workflow across several projects. Choose optional apps during setup and change them later in DevOS Features.

| I want to… | Start here | What to expect |
| --- | --- | --- |
| Move from Windows | [Migration guide](docs/COMING_FROM_WINDOWS.md) | Familiar menus, shortcuts, file management and alternatives for common Windows apps |
| Try it before installing | [Hardware and USB guide](#try-devos) | Check display, audio and networking before changing partitions |
| Work offline | [Local AI](docs/LOCAL_AI.md) | Chat and a local API once the engine and model are available |
| Build software | [Developer workstation](docs/DEVELOPER_WORKSTATION.md) | Editors, local services, browser profiles and repeatable [agent workflows](docs/AI_PIPELINE.md) |
| Set up a shared PC | [Personal and family tools](#optional-islamic-features) | Optional reminders, reading, Kids Mode and browser filtering |
| Find an app | [Browse by category](#app-directory) | Individual choices, setup methods and feature IDs |

**Source guide · 15 December 2026** · [Release notes](https://github.com/imranbru99/DevOS/releases) · [Changelog](CHANGELOG.md) · [MIT project license](LICENSE)

This guide describes the repository. An ISO or update bundle can contain an earlier set of features. Check the version and checksum supplied with your download.

## Built for your day

| What you want to do | What DevOS brings |
| --- | --- |
| **Feel at home** | A familiar taskbar, app menu, desktop shortcuts, light/dark appearance, branded wallpapers, and guided setup. |
| **Think with local AI** | Chat history, streamed replies, document/OCR workflows, model selection, voice interaction, recurring reminders, and local memory controls. |
| **Build with less repetition** | DevOS Code, a coding agent, local development helpers, and an AI Pipeline with named command groups and project queues. |
| **Keep your work moving** | Tabbed File Explorer, clipboard history, Notepad, Notes, emoji search, screenshots, recording, and voice typing. |
| **Understand your PC** | Task Manager, Dashboard, Storage & Boot Doctor, power controls, and a reviewable cleanup workflow. |
| **Connect your tools** | Optional Chrome profiles, Windows App access, Windows/Android compatibility helpers, Phone Link, sharing, and cloud backup integrations. |
| **Choose personal features** | Prayer reminders, Qibla, sourced daily readings, hourly dhikr, Kids Mode, and an optional local browser Modesty Filter. |

### AI that starts on your PC

Choose a local model that fits your hardware and workload. Ask questions, work with
text and documents, or get help opening apps and finding system settings. Bangla and
English voice workflows make the desktop useful beyond the keyboard.

- **Chat and context:** saved conversations, streaming responses, remember/list/forget controls.
- **Voice and text:** hands-free interaction, voice typing, OCR and document-reading paths.
- **Desktop help:** system information, app/settings actions, troubleshooting checks, and install offers.
- **Developer access:** a local OpenAI-compatible API for your own applications.
- **Model choice:** smaller models for lighter tasks; larger and coding models when resources allow.

Local inference runs on your machine. Model downloads, web requests, cloud agents,
and some speech providers use the network. Voice availability and answer speed depend
on the selected engine, model, hardware, and settings. See the [local AI guide](docs/LOCAL_AI.md).

### A workflow you can reuse

**Name a command group. Add its commands. Apply it to a project. Follow the queue.**

The AI Command Pipeline organizes repeatable work using named command groups,
project fields, batch workflows, imports, blueprints, and activity logs. Choose
Balanced, Quality, Overnight, or Speed presets, and use local or configured external agents.

Commands run in order within their workflow; failed, blocked, or unverified work
holds dependent steps. External providers need their own installation, sign-in,
and applicable access. An agent reporting completion is not an independent
correctness guarantee. [Explore the Pipeline](docs/AI_PIPELINE.md).

### A desktop with the useful details

- **File Explorer:** tabs, breadcrumbs, search, Home/Gallery/This PC, bookmarks, file operations,
  archive tools, and Details/Preview panes.
- **DevOS Browser:** tabbed browsing, address/search bar, bookmarks, a branded new-tab page,
  new windows, and window controls. Optional Google Chrome remains separate.
- **Chrome profiles:** profile launchers and avatar badges for distinguishing multiple accounts;
  taskbar behavior depends on the desktop session and installed update.
- **Clipboard:** history, per-item copy feedback, and keyboard access with **Win+V**.
- **Writing:** Notepad, Notes, selected-text AI actions, emoji search, and voice typing.
- **Recording:** screen/audio capture, a signal meter, clip trimming, and audio/export tools.

[Coming from Windows](docs/COMING_FROM_WINDOWS.md) · [Recorder guide](docs/SCREEN_RECORDER.md)

### System care you can see

Task Manager brings process, performance, startup, history, and service views into
one app. Dashboard and Storage & Boot Doctor help you inspect hardware, drives,
and system health. Optimizer offers cleanup categories you can review before deletion.

Compressed memory, workload scheduling controls, and adaptive tuning help manage
contention. Separate screen-off and sleep timeouts integrate with Plasma power
settings. These tools do not guarantee that upstream applications or drivers never crash.

[Storage management](docs/STORAGE_MANAGEMENT.md) ·
[Performance & cleanup](docs/HEAVY_LOAD_AND_STORAGE_OPTIMIZATION.md) ·
[Long-term maintenance](docs/LONG_TERM_MAINTENANCE.md)

### Security, family, and recovery tools

DevOS includes firewall integration, update status, ClamAV-based scanning and quarantine
paths, download/USB monitoring, suspicious-link checks, and Disk Guard. Optional Family
Safety settings provide additional browsing controls. These are practical defenses,
not a guarantee that every threat will be detected.

Storage tools include filesystem diagnostics and Btrfs snapshot/restore workflows where
configured. Keep an external backup: a snapshot on the same disk cannot protect you
from a failed drive. [Recovery guide](docs/BTRFS_RECOVERY.md).

### Optional Islamic features

Prayer times, Qibla direction, Hijri adjustment, daily Ayah/Hadith readings, and a
searchable library of **40 sourced dhikr and duas** are available in DevOS Islamic.
**24 general entries** participate in hourly rotation, with Arabic speech and translation.

Settings now separates **Location**, **Prayer times**, **Notifications**, and **Hourly dhikr**.
Use the **Enable quiet hours** checkbox to pause hourly dhikr during your chosen
interval, or uncheck it and save to allow reminders throughout the day and night.
The PC and reminder service must be running; missed hours are not replayed.

The separate **Modesty Filter** processes browser media locally. It includes automatic
matching, optional **Blur all videos (strict)**, and video-reading diagnostics.
Automatic age/gender estimates can be wrong or missed. Strict mode blurs every video,
including videos without people. [Filter behavior and limits](components/modesty/README.md).

Prayer reminders and browser filtering have independent controls. Downloaded texts
and speech setup may require internet; hourly timing is a personal reminder preference.

## Complete feature guide

Expand a section to see the tools available for that workflow.
Features can be built in, enabled by a preset, or installed on demand. The
[complete app and feature catalog](docs/APP_CATALOG.md) lists **all 120 catalog entries**
with their delivery method, rather than assuming every optional app ships installed.

<details open>
<summary><strong>Installation, desktop, files, and app management</strong></summary>

### Installer and first boot

- Guided Calamares installation with local account setup, language, disk, and package choices.
- Manual partitioning or automatic erase-disk installation; ext4 default, with Btrfs options
  and encryption where supported by the chosen installation path.
- Optional data-drive planning for eligible additional drives, with volume sizes and explicit
  formatting choices. Review the final disk summary before installation.
- AI model selection based on available hardware; optional model downloads after installation.
- App presets and individual selections, followed by Features controls after installation.
- First-boot guidance for disks, sign-in, language, and the desktop.

### Desktop and appearance

- KDE Plasma, DevOS sign-in branding, taskbar, Start menu, tray, clock, and desktop shortcuts.
- Light/dark appearance, Flagship wallpapers and the wider wallpaper collection, night light,
  scaling, and consistent application identities/dialogs.
- Window snapping, desktop navigation, screen locking, and familiar keyboard shortcuts.
- Session restoration and application-specific document recovery where configured;
  restoration depends on each application's support.
- Tray overflow controls organize background icons; Chrome profile launchers provide
  account-specific identities and badges on supported sessions.

### Files, archives, and everyday applications

- Tabbed File Explorer; Home, Gallery, This PC, quick access, breadcrumbs, search,
  file properties, copy/move/delete, and Details/Preview panes.
- Personal folder and drive cards, network browsing paths, and a Recycle Bin.
- ZIP/7z creation and extraction through the archive helper and context menus.
- DevOS Browser tabs, bookmarks, search, new windows, and a branded start page;
  optional Chrome, Chromium-family browsers, and Firefox through the feature catalog.
- Installed Apps search and filtering across supported Linux, Windows, and Android entries;
  uninstall, cache cleanup, and app/browser data-reset controls.
- App Hub accepts supported app-store links and looks for native, web, or compatibility-layer paths.
  Availability varies by application.
- Notepad tabs, find/replace, go-to-line, zoom, word wrap, status information, and session recovery.
- Notes with notebooks, sticky notes, voice notes, and AI summarize/to-do/translation tools.

</details>

<details open>
<summary><strong>AI, voice, coding, and developer services</strong></summary>

### Assistant actions and conversation tools

- History search, rename/delete, streaming answers, Stop, copy/regenerate, starter cards,
  and attachment workflows.
- Real system-information tools for PC configuration, RAM, installed applications, and status.
- App launching, web searches, media playback controls, volume/brightness/settings shortcuts,
  screenshots, and file/folder actions through supported tools.
- Notes, timers, one-time reminders, and recurring daily/weekday/weekly schedules;
  scheduled actions require the PC and relevant service to be running.
- Durable remember/list/forget controls, webpage fetch/summarize/read-aloud workflows,
  email/social drafting, and reviewed install/uninstall actions.
- Troubleshooting routes for networking, sound, Bluetooth, printers, missing programs,
  updates, storage, and suspicious links. Checks do not guarantee a repair.
- Custom agent profiles with instructions, permitted folder/diagnostic/app capabilities,
  reviewable actions, and Markdown report export.
- Quran/Hadith lookup paths grounded in downloaded source datasets rather than generated scripture.

### Documents, vision, and languages

- PDF, supported Word/text attachments, and text extraction/OCR workflows.
- English and Bangla image-text reading; optional vision assets for photo-description tasks.
- Bangla, English, and Romanized Bangla interaction paths, with Auto/English/Bangla reply controls.
- Local model selection from smaller desktop models through larger and coding options.
  Exact models, sizes, downloads, and resource recommendations depend on the installed release.
- Models can idle/unload according to engine settings; inference acceleration depends on the build and drivers.

### Voice typing and spoken interaction

- Push-to-talk assistant commands and optional hands-free mode with controls to pause listening.
- Voice Typing into supported focused application fields with **Win+Alt+A / Win+Alt+H**,
  click/hotkey-to-stop behavior, and clipboard fallback.
- Bangla/English speech recognition paths and neural or offline speech output where available.
- Plasma Wayland input integration and a local Notepad insertion socket.
- Selected-text AI actions: rewrite, fix grammar, shorten, translate, summarize, and draft replies.
- Speech engines have separate download/network requirements; local text inference does not
  imply every voice provider operates offline.

### DevOS Code and Code Agent

- VS Code integration, local AI assistance, and configured autocomplete/chat extensions.
- Code Agent planning, repository reading, diff review, prompt queues, cancellation,
  retry/rerun, terminal execution, and development preview workflows.
- Local inference and optional external providers with their own credentials and costs.
- Coding automations for commit-message suggestions, review, explaining errors, summarizing
  files, and optional Git hooks. Review generated code and commands before use.

### AI Command Pipeline

- Multiple project fields; project titles/prompts; named **command groups** and command editing.
- Group-selection modal, batch projects, specification imports, Hold controls, blueprints,
  recipes, activity logs, and agent slots.
- Balanced, Quality, Overnight, and Speed presets; handoff memory, watchdog, quality-gate,
  quota/failover, and scorecard paths as configured.
- Local, Codex, Cursor, Claude, and Antigravity integration paths, depending on installed tools.
- Dependent work waits for the required completion result; externally reported success still
  needs review. Starting an external conversation does not prove the task completed.

### Local AI API and agent browsers

- OpenAI-compatible API at `http://127.0.0.1:11434/v1`, API docs at
  `http://127.0.0.1:11434/docs`, and health/OpenAPI endpoints.
- Local chat/coding/embedding model routes where installed and supported.
- Optional API sharing on the local network using an API key and explicit network configuration.
- Per-agent Chrome profiles, capacity checks, staged launches, and workload controls for
  parallel browser tasks; capacity depends on hardware and workload.

### Local development stack

- Git/Git LFS/GitHub CLI, Node.js/npm, Python/pip/venv/pipx, PHP/Composer, and database tooling.
- MariaDB, PostgreSQL, Redis, SQLite, Podman/compose tooling, and optional developer applications.
- Neovim, tmux, ripgrep, fzf, btop, and jq in the development tooling paths.
- `devos serve` project helpers for Laravel, Next.js, and FastAPI; local service status,
  domain/HTTPS setup paths, and project directory workflows.
- Develop DevOS itself from source; installed Python/Qt apps generally need reopening after changes.

</details>

<details open>
<summary><strong>Compatibility, networking, sharing, and backup</strong></summary>

### Windows, Android, and Linux applications

- Windows `.exe`/`.msi` launch and diagnostic helpers, isolated Wine environments,
  optional Bottles, and native-app alternatives.
- Optional Windows VM tooling when a full Windows installation is needed;
  supply the appropriate image/license. Compatibility with anti-cheat, drivers, and apps varies.
- APK installation through Waydroid, one-time Android image setup, installed-app launchers,
  and native alternatives for selected popular apps.
- Linux packages, Flathub applications, AppImages, and selectable web apps.
- Graphics, kernel, session, DRM, and provider constraints can affect compatibility.

### Windows App and remote access

- Dedicated Microsoft Windows App launch paths, persistent sign-in/profile handling,
  application identity/window detection, and launcher error logs.
- Separate local reminder companion with configurable timing, pause/reset, and tray controls.
  The timer cannot measure or reset a remote provider's inactivity policy.
- Optional AnyDesk, RustDesk, and Remmina catalog entries. Remote service availability,
  Windows entitlements, and unattended Wayland support depend on the chosen tool.

### Hardware, broadband, display, and power

- NetworkManager Wi-Fi/Ethernet, Bluetooth, PipeWire audio, printing/scanning, and driver helpers.
- PPPoE Broadband Connection for compatible direct ONU/modem setups: ISP credentials,
  connection state, service/MTU configuration, and reconnection paths.
- Display resolution, refresh and scaling controls, with keep/revert where supported;
  native Plasma settings remain available for session-specific display configuration.
- AC/battery power preferences, separate screen-off and sleep timeouts, power modes,
  and supported lid/button actions. Hibernate requires compatible system configuration.
- Hardware qualification/status tools report this PC's capabilities rather than universal certification.

### Phone Link and public sharing

- Phone Link browser pairing using QR/code flows, removable per-phone access keys,
  PC statistics, clipboard/file transfer, screenshots, assistant access, and permitted controls.
- KDE Connect integration for supported phone notifications, file exchange, and clipboard workflows.
- DevOS Share public links/QR codes for local development servers; Cloudflare Quick Tunnel,
  SSH tunnel, and direct/UPnP paths where supported. Public tunnels use external services.

### Cloud backup and recovery

- Optional Google Drive/OneDrive sign-in and folder selection for backup workflows.
- Scheduled and download-triggered backup paths, restore controls, and cloud-side folder organization.
- Deletion/retention behavior follows the selected backup implementation; check settings
  and verify a restore before relying on a backup.
- Btrfs/Snapper snapshot tools where configured; external backups remain necessary.
- DevOS Vault provides password-protected folder encryption; it is distinct from full-disk encryption.

</details>

<details open>
<summary><strong>Performance, security, family, and personal tools</strong></summary>

### Task Manager, Dashboard, and Optimizer

- Task Manager processes, CPU/memory/disk/network performance, app history, startup,
  users/details, and service views; friendly process roles and accumulated CPU-time labels.
- Dashboard hardware/storage overview, setup guidance, runtime/subsystem status, and disk tools.
- Optimizer idle-app suggestions, Close/Keep/Don't ask controls, cache/temporary-file cleanup,
  size previews, low-space warnings, and an AI-help route.
- Optional bounded automatic cleanup of disposable aged caches; personal files require separate choices.
- zram compression, workload priorities, AI resource budgets, and sustained-memory-pressure handling.
- Storage & Boot Doctor disk/partition inspection, EFI/boot diagnostics, unformatted-volume discovery,
  filesystem tools, formatting, and snapshot integration. Formatting is destructive.
- Read-only crash/session collectors and private Chrome-launch failure logs aid diagnosis.
  Resource tuning does not prevent all browser, application, driver, or hardware failures.

### Security and sign-in

- ClamAV scanning/quarantine paths, download/USB monitoring, compatibility-file checks,
  signature updates, and a Security overview with configuration/status actions.
- Browser/DNS protection policies, look-alike URL/scam checks, and local LinkGuard tooling.
- Firewall, AppArmor integration, security-update controls, and account/encryption status checks.
- Disk Guard identifies disk-filling writers and offers pause/stop workflows under its policy.
- Password/PIN setup, supported fingerprint integration, optional password-manager apps,
  and company-network/Active Directory tools.
- Detections and security scores are aids, not a promise to block every attack.

### Islamic features and family controls

- Prayer calculations, city/manual coordinates, calculation/Asr methods, Qibla,
  Hijri adjustment, prayer notifications, pre-prayer reminders, optional audio, and daily texts.
- Arabic Quran/Hadith with source references and available Bangla/English translations;
  downloaded texts are separate from model-generated explanations.
- **40 dhikr/dua entries**, **24 hourly entries**, search/category filters, Arabic speech,
  meanings, Listen/Stop, persistent delivery history, and the **quiet-hours checkbox**.
- Modesty Filter automatic matching, whole-media blur, strict video option, video diagnostics,
  and read/capture fallbacks. Age/gender estimates can be wrong or missed.
- Optional Family Safety content/DNS/browser settings, SafeSearch/Restricted Mode policy paths,
  and parent PIN controls. Provider, browser, privilege, and network limits apply.
- Kids Mode's interactive space playground keeps background work running, with its configured
  exit/PIN controls. It does not replace a restricted child account.

### Creative, office, language, and accessibility tools

- Screen Recorder with audio selection, signal meter, tray controls, trimming,
  mute/cut/copy ranges, voice-track mixing/replacement, and MP4 export paths.
- Clipboard history with Copy/Copied feedback, emoji search, screenshots, and desktop utilities.
- Selectable office suites, PDF annotation/arrangement, mail/messaging, photo/vector tools,
  audio/video editors, game launchers, and remote-desktop applications.
- Bangla phonetic typing, multilingual fonts, on-screen keyboard, magnifier, and screen-reader options.
- DevOS Features manages selections and default handlers for documents, sheets, presentations,
  PDF, browser, mail, music, video, and images.
- Presets include everyday, student, development, creator, gamer, business, family,
  Islamic, minimal, and choose-later paths; actual selections depend on the release and hardware.

</details>

## App directory

**120 selectable entries across 13 categories.** Open **DevOS Features → Apps & features**, choose a preset or search for a single app, then review the changes before applying them. A preset can change several selections at once.

These groups show the choices in the [source catalog](components/features/feature_catalog.py). A setup entry may provide several programs. A web app opens an online service. An offline installer cached on the USB does not mean the app is already installed.

| Category | Choices | Examples |
| --- | ---: | --- |
| Office & documents | 11 | ONLYOFFICE, LibreOffice, Calibre |
| Internet & email | 10 | Chrome, Firefox, Outlook |
| Calls & messaging | 7 | Zoom, Signal, Telegram |
| Music & video | 7 | VLC, Spotify, Mixxx |
| Photo, design & video editing | 13 | Krita, Blender, OBS Studio |
| Games | 5 | Steam, Heroic, Lutris |
| Developer tools | 17 | Antigravity, Cursor, VS Code |
| Everyday tools | 20 | File Explorer, Terminal, Timeshift |
| Security & privacy | 6 | KeePassXC, Bitwarden, firewall |
| Language & fonts | 2 | Bangla input, Noto fonts |
| Windows & Android apps | 4 | Bottles, Windows VM, Android |
| DevOS tools | 14 | Voice Typing, Phone Link, Vault |
| Islamic & family | 4 | Islamic, Kids Mode, Family Safety |

Expand any category for its full list, or [open the searchable catalog on one page](docs/APP_CATALOG.md).

<details>
<summary><strong>Office &amp; documents</strong> · 11 choices</summary>

| App or feature | Feature ID | Delivery |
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

</details>

<details>
<summary><strong>Internet &amp; email</strong> · 10 choices</summary>

| App or feature | Feature ID | Delivery |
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
| File Transfer (FileZilla) | `filezilla` | Distribution packages |

</details>

<details>
<summary><strong>Calls &amp; messaging</strong> · 7 choices</summary>

| App or feature | Feature ID | Delivery |
| --- | --- | --- |
| WhatsApp | `whatsapp` | Flatpak |
| Zoom | `zoom` | Flatpak |
| Microsoft Teams | `teams` | Flatpak |
| Telegram | `telegram` | Flatpak |
| Discord | `discord` | Flatpak |
| Slack | `slack` | Flatpak |
| Signal | `signal` | Flatpak |

</details>

<details>
<summary><strong>Music &amp; video</strong> · 7 choices</summary>

| App or feature | Feature ID | Delivery |
| --- | --- | --- |
| VLC media player | `vlc` | Distribution packages |
| Spotify | `spotify` | Flatpak |
| Camera | `webcam` | Base-image flag, Distribution packages |
| Voice Recorder | `recorder` | Distribution packages |
| mpv | `mpv` | Distribution packages |
| Mixxx | `mixxx` | Distribution packages |
| Kid3 | `kid3` | Distribution packages |

</details>

<details>
<summary><strong>Photo, design &amp; video editing</strong> · 13 choices</summary>

| App or feature | Feature ID | Delivery |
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

</details>

<details>
<summary><strong>Games</strong> · 5 choices</summary>

| App or feature | Feature ID | Delivery |
| --- | --- | --- |
| Steam | `steam` | Flatpak |
| Heroic (Epic Games, GOG, Amazon) | `heroic` | Flatpak |
| Lutris | `lutris` | Flatpak |
| ProtonUp-Qt | `protonup` | Flatpak |
| Xbox | `xbox` | Web app |

</details>

<details>
<summary><strong>Developer tools</strong> · 17 choices</summary>

| App or feature | Feature ID | Delivery |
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

</details>

<details>
<summary><strong>Everyday tools</strong> · 20 choices</summary>

| App or feature | Feature ID | Delivery |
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
| Storage Sense (disk usage map) | `diskusage` | Distribution packages |
| Remote desktop (AnyDesk + RustDesk) | `remote` | Flatpak |
| Remote Desktop (Remmina) | `remmina` | Distribution packages |
| Scanner app | `scanner` | Distribution packages |
| System restore points (Timeshift) | `timeshift` | Distribution packages |
| Accessibility (screen reader, magnifier, on-screen keyboard) | `access` | Distribution packages |
| Flatpak app manager (Warehouse) | `appstore` | Flatpak |
| Nextcloud Desktop | `nextcloud` | Distribution packages |
| Stellarium | `stellarium` | Distribution packages |

</details>

<details>
<summary><strong>Security &amp; privacy</strong> · 6 choices</summary>

| App or feature | Feature ID | Delivery |
| --- | --- | --- |
| Firewall (on) | `firewall` | Base-image flag, Distribution packages |
| ClamTk virus scanner window | `antivirus` | Distribution packages |
| Password Manager (KeePassXC) | `passwords` | Distribution packages |
| Bitwarden | `bitwarden` | Flatpak |
| Fingerprint sign-in | `fingerprint` | Distribution packages |
| Company network (Active Directory) | `domain` | Distribution packages |

</details>

<details>
<summary><strong>Language &amp; fonts</strong> · 2 choices</summary>

| App or feature | Feature ID | Delivery |
| --- | --- | --- |
| Bangla typing (Avro phonetic) | `bangla` | Distribution packages |
| Fonts for all languages | `notofonts` | Base-image flag, Distribution packages |

</details>

<details>
<summary><strong>Windows &amp; Android apps</strong> · 4 choices</summary>

| App or feature | Feature ID | Delivery |
| --- | --- | --- |
| Windows apps (.exe, .msi) | `winapps` | Distribution packages |
| Windows virtual machine | `winvm` | Distribution packages |
| Bottles | `bottles` | Flatpak |
| Android apps (.apk) | `android` | Distribution packages |

</details>

<details>
<summary><strong>DevOS tools</strong> · 14 choices</summary>

| App or feature | Feature ID | Delivery |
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

</details>

<details>
<summary><strong>Islamic &amp; family</strong> · 4 choices</summary>

| App or feature | Feature ID | Delivery |
| --- | --- | --- |
| Islamic DevOS: prayer times, Quran & Hadith | `islamic` | Base-image flag, DevOS handler |
| Kids Mode (parent PIN exit) | `kids` | Base-image flag, DevOS handler |
| Family Safety: block adult content | `familysafe` | Base-image flag, DevOS handler |
| Modesty filter: blur adult women body regions | `modesty` | Base-image flag, DevOS handler |

</details>

[Back to downloads](#try-devos) · [Everyday commands](#everyday-commands)

## A closer look

| Installation | Local AI |
| --- | --- |
| ![DevOS installer welcome page](docs/images/gallery_installer_welcome.png) | ![DevOS AI model choices](docs/images/devos_ai_models.png) |
| **Developer workflows** | **Performance** |
| ![AI Command Pipeline project view](docs/images/real_ai_pipeline_gui.png) | ![Task Manager memory usage](docs/images/real_task_manager_memory_zram.png) |

Open a screenshot to inspect it at full size. These captures span multiple builds. [Browse the full gallery](docs/SCREENSHOTS.md).


### Your files, clearly arranged

![DevOS File Explorer in light mode](docs/images/devos_thispc_light.png)

*File Explorer capture from the repository gallery. Layouts can vary by installed version.*

### Dhikr settings with a dedicated quiet-hours control

![DevOS Islamic hourly dhikr settings with an Enable quiet hours checkbox](docs/images/showcase/islamic-settings.png)

*Current-code Qt capture rendered offscreen, November 2026. This is an application capture,
not a photograph of the running desktop.*

<details>
<summary><strong>Explore the dhikr library and clipboard preview</strong></summary>

![Searchable Arabic dhikr with Bangla meaning and source](docs/images/showcase/dhikr-library.png)

*Current-code library capture: Arabic, pronunciation, meaning, source link, and Listen/Stop controls.*

![Clipboard light-theme UI preview with copy feedback](docs/images/showcase/clipboard-light-preview.png)

*Clipboard UI preview, shown with sample content. It is a design preview, not live user data.*

</details>

<details>
<summary><strong>See installation on real hardware</strong></summary>

![DevOS installed on an ASRock i5 desktop](docs/images/real_about_system_asrock_i5.png)

*Earlier real-hardware capture: ASRock H610M, Intel Core i5-13500, 32 GiB RAM.*

![DevOS installer completed on a physical PC](docs/images/real_installer_finish_all_done.jpg)

*Earlier physical installation photo. These photographs document installations;
they do not certify every device or the current release.*

</details>

[Full screenshot gallery and provenance](docs/SCREENSHOTS.md)

## Try DevOS

<p align="center">
  <a href="https://drive.google.com/drive/folders/1RHM8niXwkPsqzOkiMxxp4tpf41bnyJ01?usp=sharing"><img src="docs/images/showcase/download-iso.svg" width="356" alt="Download DevOS ISO from the Google Drive folder"></a>
</p>

**[Open the ISO folder in Google Drive](https://drive.google.com/drive/folders/1RHM8niXwkPsqzOkiMxxp4tpf41bnyJ01?usp=sharing)** · [Check release notes](https://github.com/imranbru99/DevOS/releases)

### From download to first boot

1. **Get the image.** Choose a DevOS `.iso` for an amd64 PC. In Drive, use the file’s **⋮ → Download** menu. If a matching `.sha256` file is available, download it alongside the ISO. A large disk image does not need to open in Drive’s preview.
2. **Check the file.** Compare its SHA-256 with the published value for that exact image. Stop if the values differ. A checksum for the update archive cannot verify an ISO.
3. **Write a USB drive.** Back up the USB first. Use an **8 GB or larger** drive and an image writer such as [Rufus](https://rufus.ie/) or [balenaEtcher](https://etcher.balena.io/). Select the ISO, confirm the USB device by size and name, then write the image. **This erases the USB.**
4. **Boot the USB.** Restart and select the USB in your PC’s boot menu. The key varies by manufacturer. Prefer the UEFI entry for a modern UEFI installation. If the display stays blank, try the compatibility graphics option when offered.
5. **Check the live session.** Test Wi-Fi or Ethernet, speakers, keyboard, touchpad and screen scaling. Connect a laptop to power. Back up the destination PC before partitioning.
6. **Choose the target carefully.** Erase disk removes everything on the selected disk. To keep another OS, review the manual partition choices and existing EFI partition before continuing. Leave additional drives untouched unless you intend to change them.
7. **Review the summary.** Confirm the disk, account, time zone, AI model and app choices. Proceed only when the planned changes match your selections. Remove the USB when prompted and boot from the internal disk.

<details>
<summary><strong>Verify the ISO on Windows, Linux or macOS</strong></summary>

Open a terminal in the download folder. Replace the example filename if your image has a different name.

**Windows PowerShell**

```powershell
Get-FileHash -Algorithm SHA256 .\devos-26.04-amd64.iso
```

**Linux**

```bash
sha256sum devos-26.04-amd64.iso
```

**macOS**

```bash
shasum -a 256 devos-26.04-amd64.iso
```

Compare all 64 hexadecimal characters. Without an independently published checksum, computing a hash only gives you a local reference.

</details>

### Hardware planning

| | Starting point | More comfortable for daily work |
| --- | --- | --- |
| CPU | x86-64, 2 cores | 4+ cores |
| Memory | 4 GB for a light desktop | 8 GB+; additional RAM for AI, Android and many browser profiles |
| Storage | 32 GB | 64 GB+ SSD, with more room for models and projects |
| Boot | UEFI or legacy BIOS build support | Test the image on your firmware before installation |
| Graphics | A supported Linux driver | Hardware-specific testing for acceleration and compatibility layers |

These are planning guidelines, not performance benchmarks. Larger AI models need
more memory and may respond slowly on CPU-only systems. The amd64 image is intended
for x86-64 PCs; ARM devices and Apple Silicon need a different build.

### If Bash says devos command not found

The examples below use the `devos` launcher. Check whether your shell can find it.

```bash
command -v devos
ls -l /usr/local/bin/devos /usr/local/share/devos/components/devos_cli.py
```

If the launcher exists and is executable, try `/usr/local/bin/devos features list`.
If that works, run `export PATH="/usr/local/bin:$PATH"` in the current terminal.
If the launcher is missing, these commands access the installed components directly without changing the system.

```bash
/usr/bin/python3 /usr/local/share/devos/components/features/features_cli.py list
/usr/bin/python3 /usr/local/share/devos/components/ai-core/models_cli.py list
```

If `devos_cli.py` exists, you can also use a temporary Bash function for the rest of this terminal session.

```bash
if [ -r /usr/local/share/devos/components/devos_cli.py ]; then
  devos() { /usr/bin/python3 /usr/local/share/devos/components/devos_cli.py "$@"; }
fi
```

If the Python files are missing too, check the [update guide](docs/UPDATES.md) for your installed version.

### Keep an existing installation current

Use the stable updater included with your installed image:

```bash
devos update --check
devos update
```

Stable releases and source commits are different update channels. A source change
appearing here does not mean it is already in the latest stable bundle or ISO.
If `devos` is unavailable on an older installation, follow its matching update
instructions rather than replacing unrelated components. [Update guide](docs/UPDATES.md).

## First day with DevOS

### Choose what runs on your PC

| Task | Where to go | What to check |
| --- | --- | --- |
| Change the software selection | **DevOS Features → Apps & features** | Inspect selected items and pending downloads before **Apply changes** |
| Remove an installed app | **Apps → Installed apps → ⋯ → Uninstall** | Check the publisher and location. Some system components are protected. |
| Change the browser or PDF reader | **DevOS Features → Default apps** | Pick an installed application for each file type |
| Reduce background activity | **Task Manager → Startup apps** | Disable optional launchers you recognize. Check **Processes** again after signing in. |
| Understand memory use | **Task Manager → Performance → Memory** | Compare available memory and the largest processes while running your usual apps |
| Save a terminal transcript | **Terminal → Copy All** | Use **Copy** for a selection. Review the transcript for passwords, tokens and private paths before sharing. |
| Prepare for recovery | **Backup** and **Restore** | Keep an independent copy of important files and test restoring a sample |

**Installed apps, menu shortcuts and feature selections answer different questions.** A menu result can be a website or a profile shortcut. A selected feature can still be waiting for a download. For example, Cursor and Cursor Agent are separate choices, as are Google Antigravity and Antigravity IDE. Check the exact entry before removing either one.

### Try a local AI workflow

1. Open **DevOS AI** and check the active model. Start small on a machine with limited memory.
2. Ask *“What hardware does this PC have?”* Then attach a short document and ask for a summary. Review answers before using them for important decisions.
3. For dictation, select the microphone in system settings and test a sentence in Voice Typing. Check the language and speech provider if recognition is inaccurate.
4. For development, try the local endpoint below after starting the AI service. Leave network sharing off if only this PC needs access.

```bash
curl -fsS http://127.0.0.1:11434/health
```

<details>
<summary><strong>Send a chat request from a terminal</strong></summary>

```bash
curl -fsS http://127.0.0.1:11434/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"devos-ai","stream":false,"messages":[{"role":"user","content":"Explain this Linux command in one sentence: df -h"}]}'
```

See the [API guide](docs/LOCAL_AI.md) for streaming, client configuration and network access. The loopback address refers to the machine running the command.

</details>

### Pick the right way to run an app

| What you have | Start with | Before you rely on it |
| --- | --- | --- |
| A Linux app or Flatpak | DevOS Features or the app store | Check its package source and permissions |
| A Microsoft 365 or Outlook account | Web app | Confirm your account, connectivity and subscription |
| A Windows installer | [Windows compatibility guide](docs/WINDOWS_COMPAT.md) | Test your exact version and plugins. Some drivers and anti-cheat systems need Windows. |
| A remote Windows desktop | [Microsoft Windows App](docs/WINDOWS_APP.md) | You need access to a compatible remote service or workspace |
| An Android app | [Android setup](docs/ANDROID_COMPAT.md) | Check kernel, graphics and app service requirements |
| A PC game | Steam, Heroic or Lutris | Check the game, graphics driver and compatibility layer together |

### Know what goes online

| Activity | Network and privacy considerations |
| --- | --- |
| Local chat | Inference can run on the PC after setup. Downloads, web searches and cloud agents can contact external services. |
| Voice | The configured speech provider determines whether audio stays local. Check it before dictating sensitive information. |
| Browser profiles | Separate profiles help organize sessions. Account sync is controlled by the browser. |
| Phone Link and sharing | Review the paired device. A public share can expose your local service to people outside your network. Stop sharing after the demo. |
| Backup | Review the destination account and selected folders. Keep recovery credentials separate from the computer. |

## Connect the apps you need

| Integration | What to expect |
| --- | --- |
| **Windows App** | Launch Microsoft’s web Windows App; remote Windows access needs a compatible Cloud PC/remote environment, account, entitlement, and network. |
| **Windows software** | Wine/Bottles helpers for compatible applications. Compatibility varies; Windows drivers and every Windows program are not supported. |
| **Android** | Waydroid integration where the kernel, graphics, session, and image support it. |
| **Phone and sharing** | Phone Link/KDE Connect paths, local sharing tools, and optional public tunnels. Network access and setup vary by tool. |
| **Cloud backup** | Optional Google Drive/OneDrive integrations requiring your account and network access. |
| **Developer services** | Project starters, local server helpers, database/tool integrations, and optional IDEs/providers. Some stacks download dependencies. |

[Windows App](docs/WINDOWS_APP.md) · [Windows compatibility](docs/WINDOWS_COMPAT.md) ·
[Android compatibility](docs/ANDROID_COMPAT.md) · [Developer workstation](docs/DEVELOPER_WORKSTATION.md)

## Shortcuts worth knowing

| Shortcut | Action |
| --- | --- |
| **Win+V** | Clipboard history |
| **Win+Alt+A / Win+Alt+H** | Voice typing |
| **Win+Alt+Shift+A** | AI actions on selected text |
| **Win+K** | Kids Mode |

Availability depends on the installed feature and desktop shortcut configuration.
Kids Mode is a supervised playground, not an OS-level security boundary.

## Everyday commands

These commands require an installation that includes the corresponding component.
For available options, use that command's `--help`.

| Command | Opens or manages |
| --- | --- |
| `devos features list` | Selectable features |
| `devos apps search zoom` | App search |
| `devos models list` | AI models |
| `devos models api lan on` | Explicit local-network API sharing |
| `devos pipeline gui` | AI Command Pipeline |
| `devos serve status` | Development services |
| `devos agents capacity` | Agent-browser capacity |
| `devos auto review` | Local coding review workflow |
| `devos win doctor app.exe` | Windows-app diagnostics |
| `devos android setup` | Android setup |
| `devos task` | Task Manager |
| `devos disk` | Storage tools |
| `devos link` | Phone Link |
| `devos share start 3000` | Public sharing for a local server |
| `devos backup` | Cloud Backup |
| `devos vault` | Folder encryption |
| `devos restore` | Configured restore-point tools |
| `devos recorder` | Screen Recorder |
| `devos islamic gui` | Islamic settings and daily information |
| `devos modesty status` | Browser-filter status |
| `devos update --check` | Stable update check |

## Troubleshooting

| Symptom | First check |
| --- | --- |
| I see only a ZIP or a small update archive | Use the [ISO folder](https://drive.google.com/drive/folders/1RHM8niXwkPsqzOkiMxxp4tpf41bnyJ01?usp=sharing) and look for the `.iso` extension. If it is missing, report the folder and build you expected. |
| The PC returns to the installer | Remove the USB after setup and choose the internal boot entry. The USB menu is separate from the installed system’s GRUB menu. |
| The screen goes black during startup | Try the USB graphics fallback and note the GPU model and the last visible screen. See [hardware and drivers](docs/HARDWARE_DRIVERS_AND_NETWORKING.md). |
| A selected app is missing | Check pending or failed tasks in Features, network access and available space. The installer may need to fetch optional packages. |
| An app still appears after removal | Refresh Installed apps and check whether the menu item is a web app, another profile or a separate agent. |
| Chrome shows “Aw, Snap!” | Record the error code, affected site and whether other programs crash too. Follow [Chrome diagnostics](docs/CHROME_TROUBLESHOOTING.md). |
| My system slows down | Compare CPU, available memory and disk activity over time in Task Manager. Review [heavy workloads](docs/HEAVY_LOAD_AND_STORAGE_OPTIMIZATION.md). |
| A drive or snapshot will not mount | Record the device and filesystem first. Avoid formatting or repair attempts until you have a backup. See [Btrfs recovery](docs/BTRFS_RECOVERY.md). |

<details>
<summary><strong>Collect a small diagnostic report</strong></summary>

Run the relevant read-only commands on the affected PC. Review the output and redact personal information before posting it.

```bash
cat /etc/os-release
uname -r
df -h /
free -h
systemctl --failed --no-pager
systemctl --user --failed --no-pager
journalctl -b -p err --no-pager | tail -40
```

For an issue from the previous boot, replace `-b` with `-b -1` if the journal retained that boot.

</details>

## Build and contribute

DevOS’s source targets **Ubuntu 26.04 LTS (Resolute), amd64**. Build with a compatible
Linux host or a privileged Linux build container, network access, and sufficient
space for the chroot, package cache, and ISO.

```bash
git clone https://github.com/imranbru99/DevOS.git
cd DevOS
make iso-docker
```

Output: `out/devos-26.04-amd64.iso` (unless overridden). See the
[build script](build/build-iso.sh), [Makefile](Makefile), and
[developer guide](docs/DEVELOPER_WORKSTATION.md) for configuration.

### What the ISO build checks

The [image verifier](build/verify-image.py) checks the [required source inventory](build/required-sources.txt), records the build inputs and compares the application files with the prepared filesystem and the compressed image. The [boot checks](tests/boot/verify-iso-bootability.sh) inspect the boot layout. These checks help catch missing files and stale launchers before publication.

For release testing, boot both BIOS and UEFI virtual machines, install to a disposable disk, remove the ISO and reboot. Check the installed boot menu, sign-in, terminal toolbar, optional app selection and removal. Repeat on the hardware you plan to support.

| Repository area | Purpose |
| --- | --- |
| [components](components/) | Applications, services and the feature catalog |
| [build/includes.chroot](build/includes.chroot/) | Files staged into the operating system |
| [build/hooks](build/hooks/) | Changes applied during image assembly |
| [tools](tools/) | Packaging, diagnostics and maintenance scripts |
| [tests](tests/) | Unit checks and boot validation |
| [docs](docs/) | User guides, screenshots and engineering notes |

For a change, run the relevant tests on its supported platform. For example:

```bash
python3 -m unittest discover -s tests/unit -p 'test_islamic*.py'
node tests/modesty/rules.test.cjs
node tests/modesty/video.test.cjs
```

Focused checks cover specific behavior; they are not a full hardware certification
or a long-duration stability test. Known issues and validation evidence are kept
in the [audit notes](docs/audits/2026-11-29-os-review.md).

**Found a bug?** [Open an issue](https://github.com/imranbru99/DevOS/issues) with your
DevOS version, hardware, desktop session, reproduction steps, and a relevant log
excerpt. Review logs for private information before sharing them.

## Documentation

| Start here | Go deeper |
| --- | --- |
| [Complete app catalog — 120 entries](docs/APP_CATALOG.md) | [Local AI](docs/LOCAL_AI.md) |
| [Coming from Windows](docs/COMING_FROM_WINDOWS.md) | [AI Pipeline](docs/AI_PIPELINE.md) |
| [Updates](docs/UPDATES.md) | [Storage & recovery](docs/STORAGE_MANAGEMENT.md) |
| [Hardware & networking](docs/HARDWARE_DRIVERS_AND_NETWORKING.md) | [Maintenance](docs/LONG_TERM_MAINTENANCE.md) |
| [Screenshot gallery](docs/SCREENSHOTS.md) | [Changelog](CHANGELOG.md) |

For browser startup or tab crashes, see [Chrome troubleshooting](docs/CHROME_TROUBLESHOOTING.md).

Some detailed guides describe earlier layouts. This README’s source date and each
release’s notes help distinguish current code from an installed image.

## Made by Imran Ahmed

Created and maintained by **Imran Ahmed (Imran Dev)** in Bangladesh.

[Portfolio](https://imrandev.bd/) · [GitHub](https://github.com/imranbru99) ·
[LinkedIn](https://linkedin.com/in/imranbru99) · [Email](mailto:devos@imrandev.bd)

DevOS project code is available under the [MIT License](LICENSE).
Bundled operating-system packages, models, media, and third-party tools retain
their respective licenses. See component notices such as the
[Modesty Filter credits](components/modesty/THIRD_PARTY.txt).

---

<p align="center">
  <a href="https://drive.google.com/drive/folders/1RHM8niXwkPsqzOkiMxxp4tpf41bnyJ01?usp=sharing"><img src="docs/images/showcase/download-iso.svg" width="356" alt="Download DevOS ISO from the Google Drive folder"></a>
</p>

<p align="center"><a href="#top">Back to top</a> · <a href="#try-devos">Installation guide</a> · <a href="https://github.com/imranbru99/DevOS/issues">Get help</a></p>
