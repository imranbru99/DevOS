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
  <a href="#built-for-your-day">Features</a> ·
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
| [Feature inventory](docs/FEATURES.md) | [Local AI](docs/LOCAL_AI.md) |
| [Coming from Windows](docs/COMING_FROM_WINDOWS.md) | [AI Pipeline](docs/AI_PIPELINE.md) |
| [Updates](docs/UPDATES.md) | [Storage & recovery](docs/STORAGE_MANAGEMENT.md) |
| [Hardware & networking](docs/HARDWARE_DRIVERS_AND_NETWORKING.md) | [Maintenance](docs/LONG_TERM_MAINTENANCE.md) |
| [Screenshot gallery](docs/SCREENSHOTS.md) | [Changelog](CHANGELOG.md) |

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
