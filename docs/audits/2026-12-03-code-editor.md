# Code Editor identity and native UI

Kate remains the editor engine, with its authors, license, sessions, shortcuts,
syntax highlighting, plugins and recovery intact. DevOS presents the launcher as
Code Editor, separately from Notepad and DevOS Code (VS Code).

`devos-editor` selects the correct desktop identity and loads an app-local Qt 6
generic plugin. The plugin updates the display name, window icon and only the
trailing product name in captions; filenames and the modified marker survive.
Native window controls remain managed by the desktop. Menu, toolbar and tab
spacing uses light/dark palette colors. It never patches the Kate executable.

The plugin is compiled against the installed Qt by `devos-build-editor-ui`.
The image hook and live updater install the compiler/Qt development dependencies.
The live updater does not close an editor or change existing editor preferences.
Save and close existing Kate instances normally before reopening files, since
reusing a running instance cannot load a new startup plugin.

Validation: compiled native Qt harness covers filename changes, filenames that
contain Kate, unsaved indicators, theme changes and normal application shutdown.
33 branding/identity checks plus two subtests passed. Two existing unrelated
checks remain failing: the feature catalog's Storage Sense expectation and an
old Engine=none splash expectation. They were excluded from the focused run.
An installed-DevOS screenshot and interactive editing check remain outstanding.

References: [Kate command-line interface](https://docs.kde.org/stable_kf6/en/kate/kate/fundamentals.html),
[KAboutData application identity](https://api.kde.org/kaboutdata.html),
[Qt plugin command-line handling](https://raw.githubusercontent.com/qt/qtbase/dev/src/gui/kernel/qguiapplication.cpp).
