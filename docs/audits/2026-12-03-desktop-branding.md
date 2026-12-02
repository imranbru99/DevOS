# DevOS desktop branding audit

Scope: repository desktop metadata and common Python UI labels, plus unpacked
Ubuntu 26.04 desktop packages plasma-workspace, plasma-desktop (6.6.7), and
systemsettings. This is a source/package audit, not a claim that every installed
application dialog or translated binary string has been visually inspected.

## Findings and changes

- The unsolicited annual donation notice is KDED's `donationmessage` module.
  Upstream checks for December and an installation at least 14 days old. It is
  independent of ordinary desktop notifications.
- KDED 6 still reads `kded5rc`. Disable only `[Module-donationmessage] autoload`.
  Keep the existing wallet compatibility policy. Merge the setting for current
  users, unload only that module when possible, and apply it at subsequent login.
- Friendly labels now cover disk tools, desktop-cache descriptions, voice typing,
  repository notices, Storage Sense, File Transfer and Password Manager. Photos,
  PDF and Terminal references use their DevOS desktop identities.
- Existing branding is rerun for installed desktop entries, session labels,
  settings metadata and the supported QML strings. Technical plugin identifiers,
  executable names, package origins, DBus names and upstream license/author data
  remain intact. A prior recursive metadata pass could rename author names;
  it now excludes author, credit, copyright, license and translator objects.
- The image metadata scan has zero findings. The common Python UI-call scan has
  one intentional third-party name: Antigravity KDE. Changing it would confuse
  the identity of that distinct external integration.

## Validation

The extracted desktop package fixture had 549 visible-string candidates before
the branding pass and zero afterward within the scanner's supported fields.
All 90 desktop files retained their Exec, TryExec, OnlyShowIn and X-KDE fields.
Policy tests cover persistent preferences, idempotence, failed atomic writes,
unrelated module preservation, permissions, targeted unloading, attribution and
technical identifiers. Shell syntax and modified Python compilation also pass.

The live updater leaves applications and the shell running. Reopen settings and
applications for new text; shell wording may need the next normal sign-in. A
notification already delivered may still need to be dismissed once. A report
`~/devos-desktop-branding-audit.json` lists remaining candidates on the actual PC.

Unscanned areas include text compiled into third-party binaries, arbitrary
webpages, dynamically generated labels, and translations that do not contain
the scanned English names. Credits/About/legal views intentionally remain true
to the upstream components; DevOS is a KDE/Ubuntu-based distribution.

## Reproduce

```bash
python3 components/desktop/branding.py --audit-root build/includes.chroot
python3 components/desktop/branding.py --audit-components components
python3 -m unittest discover -s tests/unit -p test_desktop_branding.py
# Only for an unpacked disposable package fixture:
python3 tools/check-branding-package-fixture.py /tmp/plasma-audit
```

Primary references: [donation module source](https://raw.githubusercontent.com/KDE/plasma-workspace/master/donationmessage/donationmessage.cpp),
[KDED configuration](https://raw.githubusercontent.com/KDE/kded/master/src/kded.cpp),
[targeted module management](https://raw.githubusercontent.com/KDE/kded/master/src/kdedadaptor.h).
