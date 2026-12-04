<p align="center">
  <img src="build/includes.chroot/etc/calamares/branding/devos/logo.png" width="76" alt="DevOS logo">
</p>
<h1 align="center">DevOS</h1>
<p align="center"><strong>Your desktop. Your intelligence.</strong><br>
A familiar Linux desktop with local AI, developer workflows, and thoughtful everyday tools.</p>
<p align="center">
  <a href="https://github.com/imranbru99/DevOS/releases"><img src="https://img.shields.io/badge/Explore-Releases-2563eb?style=flat-square" alt="Explore releases"></a>
  <img src="https://img.shields.io/badge/Base-Ubuntu_26.04_LTS-334155?style=flat-square&amp;logo=ubuntu&amp;logoColor=white" alt="Ubuntu 26.04 LTS source target">
  <img src="https://img.shields.io/badge/Desktop-KDE_Plasma-334155?style=flat-square&amp;logo=kde&amp;logoColor=white" alt="KDE Plasma">
  <a href="LICENSE"><img src="https://img.shields.io/badge/Code-MIT-10b981?style=flat-square" alt="MIT licensed project code"></a>
</p>
<p align="center">
  <a href="#try-devos">Download &amp; install</a> ·
  <a href="#a-closer-look">Screenshots</a> ·
  <a href="#complete-feature-guide">All features</a> ·
  <a href="#build-and-contribute">Build from source</a>
</p>

![DevOS — Your desktop. Your intelligence.](docs/images/showcase/hero.svg)

**Start with a desktop you recognize. Make it your own with tools that work together.**
DevOS brings a Windows-familiar workspace to KDE Plasma, adds an on-device assistant,
and connects coding, files, voice, system care, and optional personal features in one place.
Use it for everyday browsing, building your next project, or exploring local AI on your own hardware.

> **Source updated: 2 December 2026.** This page describes the current repository.
> Published ISOs and stable update bundles may contain an earlier feature set;
> check the release notes for the version you install.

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

The sections below restore the detailed feature coverage alongside the product overview.
Features can be built in, enabled by a preset, or installed on demand. The
[complete app and feature catalog](docs/APP_CATALOG.md) lists **all 121 catalog entries**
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

## A closer look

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

**[Browse releases](https://github.com/imranbru99/DevOS/releases)** ·
**[Browse published ISO files](https://drive.google.com/drive/folders/1RHM8niXwkPsqzOkiMxxp4tpf41bnyJ01?usp=sharing)**

1. **Choose an image.** Read its release notes and verify its checksum when provided.
2. **Create a bootable USB.** Use Rufus, balenaEtcher, or an equivalent image writer.
   Choose a USB large enough for the downloaded ISO; writing it erases that USB.
3. **Boot and try the live desktop.** Check Wi-Fi/Ethernet, display, sound, and your peripherals.
4. **Install when ready.** Back up your files and review the installer’s target disk and partition
   summary carefully. Erase-disk installation deletes the selected disk’s contents.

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
| [Complete app catalog — 121 entries](docs/APP_CATALOG.md) | [Local AI](docs/LOCAL_AI.md) |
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
