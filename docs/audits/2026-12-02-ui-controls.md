# Shared control styling review — 2 December 2026

## Change

Menus and action buttons now have subtle surfaces, boundaries, hover/pressed states,
and visible keyboard focus. Notepad menu labels have dropdown cues and keyboard
mnemonics. Islamic navigation and settings tabs have distinct selected states;
city rows have larger hit areas. AI Models choices and Features preset chips are
recognizable selectable controls. Primary actions retain white text on blue.
Writing surfaces are not given a new outline.

The shared appearance adapter applies semantic light/dark colors after application
styles, including top-level styles that previously hid shared control rules.
Third-party native apps, web pages, Plasma/QML, and GTK widgets use separate styling
systems and are not changed by this Qt update.

## Visual evidence

Eight representative applications were captured offscreen in light and dark:
Notepad, Islamic, Features, Task Manager, Power & Sleep, AI Models, File Explorer,
and Clipboard. Settings, empty states and sample documents were inspected; this is
not a claim to have opened every dialog or tested every hardware/session state.
No current personal desktop screenshots were fabricated or upscaled.

Review images remain in the workspace under `tools/notepad-modern-*`,
`tools/islamic-controls-*`, and `tools/review-*`. They are not runtime assets.

## Checks

- 62 focused tests and 2 subtests passed on the final changes.
- Appearance tests cover text contrast and non-accumulating theme changes.
- Existing Notepad persistence and Islamic delivery/restart tests were included.
- Update script stages and SHA-256 verifies all files before installation, compiles
  Python, installs the shared dependency first, and leaves user apps/settings intact.
- Existing ISO from earlier today predates this styling; update source/installations
  separately or rebuild the image before distributing this version in an ISO.

## Source integration inventory

This is a static source inventory, not a visual pass for each row. An integration
reference means the file mentions the shared identity/dialog/appearance bridge;
source references alone do not prove every nested custom widget inherits styling.

| Qt source | Shared bridge reference |
| --- | --- |
| [`components/about/about.py`](../../components/about/about.py) | Yes |
| [`components/ai-agent/pipeline_gui.py`](../../components/ai-agent/pipeline_gui.py) | Yes |
| [`components/ai-core/models_gui.py`](../../components/ai-core/models_gui.py) | Yes |
| [`components/aiactions/aiactions.py`](../../components/aiactions/aiactions.py) | Yes |
| [`components/apphub/apphub_gui.py`](../../components/apphub/apphub_gui.py) | Yes |
| [`components/apps/apps_manager.py`](../../components/apps/apps_manager.py) | Yes |
| [`components/appwindow/devos_webapp.py`](../../components/appwindow/devos_webapp.py) | Yes |
| [`components/assistant/agent_dialog.py`](../../components/assistant/agent_dialog.py) | No direct reference — inspect entry point |
| [`components/assistant/assistant.py`](../../components/assistant/assistant.py) | Yes |
| [`components/assistant/listen.py`](../../components/assistant/listen.py) | Yes |
| [`components/assistant/overlay.py`](../../components/assistant/overlay.py) | No direct reference — inspect entry point |
| [`components/assistant/vision.py`](../../components/assistant/vision.py) | No direct reference — inspect entry point |
| [`components/backup/cloud_backup.py`](../../components/backup/cloud_backup.py) | Yes |
| [`components/broadband/broadband.py`](../../components/broadband/broadband.py) | Yes |
| [`components/browser/web_browser.py`](../../components/browser/web_browser.py) | Yes |
| [`components/clipboard/clipboard.py`](../../components/clipboard/clipboard.py) | Yes |
| [`components/clipboard/quick_selection.py`](../../components/clipboard/quick_selection.py) | No direct reference — inspect entry point |
| [`components/cloudpc/cloudpc.py`](../../components/cloudpc/cloudpc.py) | Yes |
| [`components/code/code_setup.py`](../../components/code/code_setup.py) | Yes |
| [`components/code-agent/agent_gui.py`](../../components/code-agent/agent_gui.py) | Yes |
| [`components/emoji/emoji.py`](../../components/emoji/emoji.py) | Yes |
| [`components/familysafe/familysafe.py`](../../components/familysafe/familysafe.py) | Yes |
| [`components/features/features_gui.py`](../../components/features/features_gui.py) | Yes |
| [`components/islamic/islamic_app.py`](../../components/islamic/islamic_app.py) | Yes |
| [`components/networkusage/networkusage.py`](../../components/networkusage/networkusage.py) | Yes |
| [`components/notepad/notepad.py`](../../components/notepad/notepad.py) | Yes |
| [`components/notes/notes.py`](../../components/notes/notes.py) | Yes |
| [`components/optimizer/optimizer.py`](../../components/optimizer/optimizer.py) | Yes |
| [`components/phonelink/phonelink.py`](../../components/phonelink/phonelink.py) | Yes |
| [`components/power/power_settings.py`](../../components/power/power_settings.py) | Yes |
| [`components/recorder/audio_meter.py`](../../components/recorder/audio_meter.py) | No direct reference — inspect entry point |
| [`components/recorder/editor.py`](../../components/recorder/editor.py) | No direct reference — inspect entry point |
| [`components/recorder/recorder.py`](../../components/recorder/recorder.py) | Yes |
| [`components/security/security_center.py`](../../components/security/security_center.py) | Yes |
| [`components/settings/disk_doctor_gui.py`](../../components/settings/disk_doctor_gui.py) | Yes |
| [`components/settings/owner_profile.py`](../../components/settings/owner_profile.py) | Yes |
| [`components/settings/storage_widgets.py`](../../components/settings/storage_widgets.py) | No direct reference — inspect entry point |
| [`components/share/share.py`](../../components/share/share.py) | Yes |
| [`components/taskman/taskman.py`](../../components/taskman/taskman.py) | Yes |
| [`components/voicetype/voicetype.py`](../../components/voicetype/voicetype.py) | Yes |

## Design references

- [Microsoft: menus and context menus](https://learn.microsoft.com/en-us/windows/apps/develop/ui/controls/menus-and-context-menus)
- [Qt stylesheet reference](https://doc.qt.io/qt-5/stylesheet-reference.html)

These references inform interaction states and control presentation; this is a
DevOS implementation, not a copy of Microsoft application functionality.
