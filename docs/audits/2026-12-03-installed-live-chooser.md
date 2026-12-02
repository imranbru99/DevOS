# Installed PC sometimes shows the graphical Try/Install chooser

The user reports no installer USB or VM ISO attached and a graphical chooser,
not the black firmware/GRUB menu. This shifts the leading hypothesis toward an
old live-session selection or installer startup configuration inside the booted
system. The actual root filesystem and SDDM logs are needed to confirm it.

## Source findings

- ISO GRUB intentionally contains Try DevOS / Install and passes live boot args.
- `devos-force-installer.service` and its script already checked boot=casper.
- `devos-live-session` did not independently check the root before opening
  boot_ui.py. A stale SDDM session or another direct invocation could therefore
  show the live chooser after installation.
- boot_ui.py also lacked a live-root check at its executable entry point.
- Installer finalization already removes the live session and writes installed
  SDDM configuration. A PC installed from an older image or an incomplete cleanup
  can differ from today's source; that is not proven without its report.
- The EFI installer already writes both BootOrder and BootNext. A one-time-only
  BootNext mistake is not established in the current code. Firmware can still
  fall back after a failed disk loader; diagnostics must distinguish that case.

## Hardening

Both automatic live-session entry points and boot_ui.main now require recognized
live kernel arguments AND a live-compatible root type (overlay, aufs, tmpfs or
squashfs). An installed ext4/btrfs/xfs/zfs root is refused even if it has a stale
boot=casper argument. Checks run before installer-session mutations. The manual
installer command is retained for deliberate installation on another disk.

Three live-root tests and seven existing installer-boot tests pass. Shell syntax
and Python compilation pass. A physical affected-PC reboot has not been tested.
This source change does not repair an already-installed PC's saved SDDM session
or firmware settings. It is not yet included in the previously built ISO.

## Evidence required from the PC

`tools/collect-signin-boot-report.sh` reads kernel arguments, actual root mount,
live-media mounts, disk types, firmware entries, current/previous SDDM logs,
saved session selections, installed session launchers, installer markers and
installed GRUB menu entries. It writes a private report in the user's home.
It changes no boot entries, partitions, credentials, login settings or services.
Use it on the affected boot when possible. It does not collect shadow files.

Repair should follow the evidence: stale SDDM/live session settings require a
different change from a wrong boot root or failed EFI loader. Do not reinstall
the OS or rewrite GRUB/NVRAM merely from the presence of a graphical chooser.

Primary references: [efibootmgr BootOrder and BootNext](https://manpages.ubuntu.com/manpages/noble/man8/efibootmgr.8.html),
[SDDM configuration](https://manpages.debian.org/testing/sddm/sddm.conf.5.en.html).
