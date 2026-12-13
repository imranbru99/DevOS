# Chrome startup and tab crashes

If Chrome exits with code 139, record whether it happens immediately, after
opening New Tab or Settings, or after a long session. Code 139 commonly means
SIGSEGV; a launcher notification alone does not identify the faulty component.

If only a tab shows error code 11 while browser windows are still open, examine
the tab crash separately. Chromium's Linux process status uses signal 11 for
SIGSEGV. Capture the kernel journal and Crashpad metadata around the time shown
before changing any profile or graphics settings.

Recent DevOS launchers leave renderer placement and process limits to Chrome.
Earlier installations could reapply these options through the diverted Chrome
launcher even if `devos-browser` was already updated. After fully exiting and
reopening Chrome, open `chrome://version` and check **Command Line** for
`--process-per-site` and `--renderer-process-limit`. The incident report records
those switches locally without including open page URLs from process arguments.

## Update the installed browser first

Save your work and close Chrome and Windows App normally. Both can use Chrome
processes. On a system with Google's signed Chrome APT repository configured:

```bash
sudo apt-get update &&
sudo apt-get install --reinstall google-chrome-stable
/opt/google/chrome/chrome --version
```

This reinstalls the package, or upgrades it if a newer candidate is available;
it does not request a profile purge. Stop if repository signature verification
fails. Do not bypass verification or downgrade a profile to an older browser.

In a reported December 3, 2026 incident, updating Chrome from 158.0.8127.88 to
158.0.8127.107 was followed by successful user testing after repeated startup,
Settings and New Tab crashes. This does not establish the underlying bug or
guarantee stability on another device.

Google recommends using the Linux package manager for Chrome updates:
[Update Google Chrome](https://support.google.com/chrome/answer/95414).

## Verify normal use, not just a blank page

Test the normal pinned launcher, New Tab, Settings, multiple profiles and Windows
App. A blank page opening for a few seconds is not sufficient evidence of a fix.
If a test used `--disable-extensions`, `--disable-gpu` or `--disable-sync`, record
that limitation and separately test normal launches before declaring recovery.

Keep profile backups until normal use has been verified. Resetting Preferences,
sessions or service-worker data can affect extension settings, restored tabs,
offline content and installed web apps. Do not repeatedly reset data to silence
console messages, delete Chrome's lock files, or disable its sandbox.

## Keep useful crash evidence

The DevOS launcher includes a failure-log path in its notification. Preserve that
log and the crash time before attempting another repair. From a source checkout:

```bash
python3 tools/inspect-chrome-minidumps.py
python3 tools/diagnose-chrome-worker-log.py /path/to/the/actual/chrome-launch-log
bash tools/collect-chrome-crash-report.sh '2 hours ago' now
```

Use the real log path from the notification, not the example placeholder. Review
reports before sharing: system logs can contain private paths and application
details. The minidump inspector summarizes metadata without uploading raw dumps.

An XNNPACK initialization line is not itself an error. Extension-worker errors,
portal errors and GLib assertions should be assessed against broken behavior;
they do not independently prove the cause of a SIGSEGV. Crashpad snapshot errors
can occur while gathering crash evidence and are not a usable stack trace.

The optional [shared-root recovery helper](../tools/recover-chrome-data-root.py)
stages copies of existing profiles before explicit activation. It is a recovery
experiment, not a substitute for updating Chrome or a guarantee against crashes.
