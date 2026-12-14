#!/bin/bash
# DevOS shared hybrid-boot ISO mastering engine.
# Produces a real-hardware-bootable ISO: Legacy BIOS, UEFI (x64 & IA32),
# Secure Boot on/off, from a dd-written USB stick or from a burned DVD.
# shellcheck shell=bash
set -euo pipefail

DEVOS_LIB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEVOS_ISO_LABEL="${DEVOS_ISO_LABEL:-DEVOS_2604}"

# Show a fatal error and stop the build.
_devos_die() { echo "FATAL: $*" >&2; exit 1; }

# Determine the grub tools/modules source for the given chroot (or host).
# Prints a path to a directory containing i386-pc/ and/or x86_64-efi/.
_devos_grub_dir() {
    local chroot="${1:-}"
    local host_dir host_ver chroot_ver
    host_dir=/usr/lib/grub
    host_ver="$(grub-mkimage --version 2>/dev/null | head -1 || true)"
    if [ -n "$chroot" ] && [ -x "${chroot}/usr/bin/grub-mkimage" ]; then
        chroot_ver="$(chroot "$chroot" grub-mkimage --version 2>/dev/null | head -1 || true)"
        if [ -n "$chroot_ver" ] && [ "$host_ver" = "$chroot_ver" ]; then
            echo "${chroot}/usr/lib/grub"
            return 0
        fi
    fi
    if [ -d "${host_dir}/i386-pc" ] || [ -d "${host_dir}/x86_64-efi" ]; then
        echo "$host_dir"
        return 0
    fi
    if [ -n "$chroot" ] && [ -d "${chroot}/usr/lib/grub/i386-pc" ]; then
        echo "${chroot}/usr/lib/grub"
        return 0
    fi
    return 1
}

# Resolve a tool. Callers expand the result unquoted and pass host paths
# (temp dirs, the ISO stage), which a chroot-wrapped tool cannot see, so use
# the host tool; the chroot is only a fallback when the host has none.
_devos_grub_tool() {
    local tool="$1" chroot="${2:-}"
    if command -v "$tool"; then
        return 0
    fi
    if [ -n "$chroot" ] && [ -x "${chroot}/usr/bin/${tool}" ]; then
        echo "chroot $chroot $tool"
        return 0
    fi
    _devos_die "grub tool '$tool' not found on host or in chroot"
}

# Copy Unicode + DejaVu fonts so the premium GRUB theme can render titles.
devos_grub_font() {
    local stage="$1" chroot="${2:-}"
    mkdir -p "${stage}/boot/grub/fonts"
    local candidates=(
        "${chroot}/usr/share/grub/unicode.pf2"
        "${chroot}/boot/grub/fonts/unicode.pf2"
        "/usr/share/grub/unicode.pf2"
        "/boot/grub/fonts/unicode.pf2"
    )
    for f in "${candidates[@]}"; do
        if [ -f "$f" ]; then
            cp -f "$f" "${stage}/boot/grub/font.pf2"
            cp -f "$f" "${stage}/boot/grub/fonts/unicode.pf2"
            break
        fi
    done
    local ttf=""
    for d in /usr/share/fonts/truetype/dejavu /usr/share/fonts/TTF "${chroot}/usr/share/fonts/truetype/dejavu"; do
        [ -f "${d}/DejaVuSans.ttf" ] && ttf="${d}/DejaVuSans.ttf" && break
    done
    if [ -n "$ttf" ] && command -v grub-mkfont >/dev/null 2>&1; then
        grub-mkfont -n "DejaVu Sans" -s 14 -o "${stage}/boot/grub/fonts/dejavu14.pf2" "$ttf" >/dev/null 2>&1 || true
        grub-mkfont -n "DejaVu Sans" -s 16 -o "${stage}/boot/grub/fonts/dejavu16.pf2" "$ttf" >/dev/null 2>&1 || true
        grub-mkfont -n "DejaVu Sans" -s 32 -o "${stage}/boot/grub/fonts/dejavu32.pf2" "$ttf" >/dev/null 2>&1 || true
        if [ ! -f "${stage}/boot/grub/font.pf2" ]; then
            cp -f "${stage}/boot/grub/fonts/dejavu16.pf2" "${stage}/boot/grub/font.pf2" 2>/dev/null || true
            cp -f "${stage}/boot/grub/fonts/dejavu16.pf2" "${stage}/boot/grub/fonts/unicode.pf2" 2>/dev/null || true
        fi
    fi
}

# Premium graphical GRUB theme (static image — GRUB cannot play video; Plymouth continues motion).
devos_grub_theme() {
    local stage="$1" chroot="${2:-}"
    local src=""
    local candidates=(
        "${DEVOS_LIB_DIR}/branding/grub"
        "${DEVOS_LIB_DIR}/../build/branding/grub"
        "${chroot}/usr/share/grub/themes/devos"
    )
    for d in "${candidates[@]}"; do
        if [ -f "${d}/theme.txt" ] && [ -f "${d}/background.png" ]; then
            src="$d"
            break
        fi
    done
    [ -n "$src" ] || return 0
    mkdir -p "${stage}/boot/grub/themes/devos"
    cp -a "${src}/." "${stage}/boot/grub/themes/devos/"
}

# Copy the module directories needed for BIOS and UEFI GRUB into the ISO.
# UEFI Secure Boot shim -> signed grub -> normal.mod must be on the ISO9660 FS.
devos_grub_modules() {
    local stage="$1" chroot="${2:-}"
    local grub_dir
    grub_dir="$(_devos_grub_dir "$chroot")" || _devos_die "Cannot find GRUB module directory (host or chroot)"

    mkdir -p "${stage}/boot/grub/i386-pc" "${stage}/boot/grub/x86_64-efi"

    if [ -d "${grub_dir}/i386-pc" ]; then
        rsync -aL "${grub_dir}/i386-pc/" "${stage}/boot/grub/i386-pc/" --include='*.mod' --include='*.lst' --include='*.o' --exclude='*' || true
        # eltorito.img is generated fresh later; make sure we don't ship an old one.
        rm -f "${stage}/boot/grub/i386-pc/eltorito.img"
    fi

    if [ -d "${grub_dir}/x86_64-efi" ]; then
        rsync -aL "${grub_dir}/x86_64-efi/" "${stage}/boot/grub/x86_64-efi/" --include='*.mod' --include='*.lst' --include='*.o' --exclude='*' || true
    fi
}

# Write the single canonical GRUB config used by both BIOS and UEFI boot paths.
# Adds serial output so automated USB-boot tests / headless hardware can observe GRUB.
devos_grub_cfg() {
    local stage="$1"
    local out="${stage}/boot/grub/grub.cfg"
    mkdir -p "$(dirname "$out")"
    cat > "$out" << 'GRUBEOF'
# DevOS premium boot menu — graphical theme when the GPU allows it.
set default="0"
set timeout_style=menu
set timeout=8

serial --unit=0 --speed=115200 --word=8 --parity=no --stop=1
terminal_input console serial

insmod all_video
insmod gfxterm
insmod png
insmod jpeg
insmod part_gpt
insmod part_msdos
insmod iso9660
insmod fat
insmod ext2
insmod ntfs

set menu_color_normal=light-cyan/black
set menu_color_highlight=black/light-cyan
set color_normal=light-gray/black
set color_highlight=black/white

# Prefer the premium theme; fall back to console+serial on broken GPUs.
if loadfont $prefix/fonts/dejavu16.pf2 ; then
    loadfont $prefix/fonts/dejavu14.pf2
    loadfont $prefix/fonts/dejavu32.pf2
fi
if loadfont $prefix/fonts/unicode.pf2 ; then
    true
elif loadfont $prefix/font.pf2 ; then
    true
fi
set gfxmode=auto
if [ "$grub_platform" = pc ]; then
    # Keep the BIOS path on the firmware text console through kernel loading.
    # Switching away from gfxterm on entry can corrupt GRUB on legacy VGA.
    set gfxpayload=text
    terminal_output console serial
elif terminal_output gfxterm ; then
    set gfxpayload=keep
    if [ -f $prefix/themes/devos/theme.txt ]; then
        set theme=$prefix/themes/devos/theme.txt
        export theme
    fi
    terminal_output --append serial
else
    terminal_output console serial
fi

function devos_root {
    if [ -f /casper/vmlinuz ]; then
        if [ -f /casper/initrd ]; then
            return
        fi
    fi
    search --no-floppy --set=root --file /casper/vmlinuz
    if [ -f /casper/vmlinuz ]; then
        return
    fi
    search --no-floppy --set=root --label DEVOS_2604
}

set bootargs="boot=casper username=devos hostname=devos ignore_uuid nopersistent fsck.mode=skip"

menuentry "Try DevOS / Install" {
    clear
    echo "Welcome to DevOS"
    echo "Loading the live system from USB..."
    devos_root
    linux /casper/vmlinuz ${bootargs} quiet splash plymouth.theme=devos plymouth.use-simpledrm ---
    initrd /casper/initrd
}

menuentry "DevOS · Safe Graphics" {
    set gfxpayload=text
    devos_root
    linux /casper/vmlinuz ${bootargs} nomodeset quiet plymouth.enable=0 ---
    initrd /casper/initrd
}

menuentry "DevOS · Safe Graphics (no splash)" {
    set gfxpayload=text
    devos_root
    linux /casper/vmlinuz ${bootargs} nomodeset plymouth.enable=0 ---
    initrd /casper/initrd
}

menuentry "DevOS · Serial debug" {
    set gfxpayload=text
    devos_root
    linux /casper/vmlinuz ${bootargs} nomodeset plymouth.enable=0 console=ttyS0,115200n8 ---
    initrd /casper/initrd
}

menuentry "Check disc for defects" {
    devos_root
    linux /casper/vmlinuz ${bootargs} integrity-check quiet splash plymouth.theme=devos ---
    initrd /casper/initrd
}
GRUBEOF

    # UEFI signed GRUB often starts with prefix on the small FAT ESP, where the
    # full menu (fonts/theme/casper paths) is wrong. Put a stub that finds the
    # ISO root and chains to /boot/grub/grub.cfg — same pattern as installed
    # systems (devos-install-efi-fallback). Avoids laptop drop to grub>.
    mkdir -p "${stage}/EFI/BOOT" "${stage}/EFI/ubuntu" "${stage}/boot/grub"
    cat > "${stage}/EFI/BOOT/grub.cfg" << 'EOF'
insmod part_gpt
insmod part_msdos
insmod fat
insmod iso9660
insmod ntfs
insmod search
insmod search_fs_file
insmod search_label
insmod configfile
search --no-floppy --set=root --file /casper/vmlinuz
if [ ! -f /casper/vmlinuz ]; then
    search --no-floppy --set=root --label DEVOS_2604
fi
set prefix=($root)/boot/grub
if [ -f /casper/vmlinuz ]; then
    if [ -f /casper/initrd ]; then
        if [ -f $prefix/grub.cfg ]; then
            configfile $prefix/grub.cfg
        fi
    fi
fi
echo "DevOS: boot menu not found. Reflash USB (Rufus DD / Etcher)."
sleep 8
EOF
    cp -f "${stage}/EFI/BOOT/grub.cfg" "${stage}/EFI/ubuntu/grub.cfg"
    # Ubuntu-style loopback helper for firmware that sources this name.
    cp -f "${stage}/EFI/BOOT/grub.cfg" "${stage}/boot/grub/loopback.cfg"
}

# Build the BIOS El Torito boot image.
devos_eltorito_img() {
    local stage="$1" chroot="${2:-}"
    local tmp="$3"
    local grub_dir tool cdboot
    grub_dir="$(_devos_grub_dir "$chroot")" || _devos_die "No GRUB i386-pc directory"
    [ -f "${grub_dir}/i386-pc/cdboot.img" ] || _devos_die "Missing cdboot.img"
    cdboot="${grub_dir}/i386-pc/cdboot.img"

    tool="$(_devos_grub_tool grub-mkstandalone "$chroot")"

    mkdir -p "${stage}/boot/grub/i386-pc"
    rm -f "${stage}/boot/grub/i386-pc/eltorito.img"

    # Embedded config for the standalone image: chain to the canonical grub.cfg.
    # File search first; label fallback covers odd USB/firmware layouts that
    # otherwise drop users into the GRUB rescue shell (grub>).
    cat > "${tmp}/early_grub.cfg" << 'EOF'
insmod search
insmod search_fs_file
insmod search_label
insmod iso9660
insmod part_gpt
insmod part_msdos
search --no-floppy --set=root --file /casper/vmlinuz
if [ ! -f /casper/vmlinuz ]; then
    search --no-floppy --set=root --label DEVOS_2604
fi
if [ ! -f /casper/vmlinuz ]; then
    echo "DevOS: cannot find /casper/vmlinuz — reflash USB in DD/Etcher mode."
    sleep 5
fi
set prefix=($root)/boot/grub
configfile $prefix/grub.cfg
EOF

    # --modules = linked into core.img; --install-modules = available in memdisk.
    $tool \
        --format=i386-pc \
        --output="${tmp}/core.img" \
        --locales="" \
        --fonts="" \
        --install-modules="linux linux16 normal iso9660 biosdisk memdisk search search_fs_file search_fs_uuid search_label part_msdos part_gpt fat ext2 ntfs chain configfile test sleep echo font gfxterm all_video" \
        --modules="linux normal iso9660 biosdisk search" \
        "boot/grub/grub.cfg=${tmp}/early_grub.cfg"

    cat "$cdboot" "${tmp}/core.img" > "${stage}/boot/grub/i386-pc/eltorito.img"
}

# Populate the UEFI ESP structure.
devos_efi_files() {
    local stage="$1" chroot="${2:-}"
    mkdir -p "${stage}/EFI/BOOT"

    local shim= grub= mm= fallback= boot_csv= ia32=

    # Prefer Microsoft-signed shim + Canonical signed GRUB when available.
    if [ -n "$chroot" ]; then
        for f in shimx64.efi.signed.latest shimx64.efi.signed; do
            [ -f "${chroot}/usr/lib/shim/$f" ] && shim="${chroot}/usr/lib/shim/$f" && break
        done
        for f in grubx64.efi.signed gcdx64.efi.signed; do
            [ -f "${chroot}/usr/lib/grub/x86_64-efi-signed/$f" ] && grub="${chroot}/usr/lib/grub/x86_64-efi-signed/$f" && break
        done
        for f in mmx64.efi.signed mmx64.efi; do
            [ -f "${chroot}/usr/lib/shim/$f" ] && mm="${chroot}/usr/lib/shim/$f" && break
        done
        for f in fallback.efi.signed fallback.efi; do
            [ -f "${chroot}/usr/lib/shim/$f" ] && fallback="${chroot}/usr/lib/shim/$f" && break
        done
        [ -f "${chroot}/usr/lib/shim/BOOTX64.CSV" ] && boot_csv="${chroot}/usr/lib/shim/BOOTX64.CSV"

        # Some Bay Trail/Atom tablets and old mini-PCs ship with IA32 UEFI on x86_64 CPUs.
        if [ -f "${chroot}/usr/lib/grub/i386-efi/monolithic/grubia32.efi" ]; then
            ia32="${chroot}/usr/lib/grub/i386-efi/monolithic/grubia32.efi"
        elif [ -d "${chroot}/usr/lib/grub/i386-efi" ] && command -v grub-mkstandalone >/dev/null 2>&1; then
            chroot "$chroot" grub-mkstandalone --format=i386-efi --output=/tmp/grubia32.efi \
                --modules="iso9660 fat part_msdos part_gpt normal boot linux search configfile" \
                "boot/grub/grub.cfg=/boot/grub/grub.cfg" >/dev/null 2>&1 && ia32="${chroot}/tmp/grubia32.efi" || true
        fi
    fi

    # Fall back to the stage (remaster/resume scenario).
    if [ -z "$shim" ] && [ -f "${stage}/EFI/BOOT/BOOTX64.EFI" ]; then
        shim="${stage}/EFI/BOOT/BOOTX64.EFI"
    fi
    if [ -z "$grub" ] && [ -f "${stage}/EFI/BOOT/grubx64.efi" ]; then
        grub="${stage}/EFI/BOOT/grubx64.efi"
    fi

    if [ -n "$shim" ] && [ -n "$grub" ]; then
        echo "  Using signed shim + GRUB for Secure Boot (x64)"
        [ "$shim" != "${stage}/EFI/BOOT/BOOTX64.EFI" ] && cp -fL "$shim" "${stage}/EFI/BOOT/BOOTX64.EFI"
        [ "$grub" != "${stage}/EFI/BOOT/grubx64.efi" ] && cp -fL "$grub" "${stage}/EFI/BOOT/grubx64.efi"
        [ -n "$mm" ] && [ "$mm" != "${stage}/EFI/BOOT/mmx64.efi" ] && cp -fL "$mm" "${stage}/EFI/BOOT/mmx64.efi"
        [ -n "$fallback" ] && cp -fL "$fallback" "${stage}/EFI/BOOT/fallback.efi"
        [ -n "$boot_csv" ] && cp -fL "$boot_csv" "${stage}/EFI/BOOT/BOOTX64.CSV"
    else
        echo "  WARNING: signed shim/GRUB missing; building unsigned x64 standalone fallback"
        local tool
        tool="$(_devos_grub_tool grub-mkstandalone "$chroot")"
        $tool --format=x86_64-efi --output="${stage}/EFI/BOOT/BOOTX64.EFI" \
            --locales="" --fonts="" \
            --modules="iso9660 fat ntfs ext2 part_msdos part_gpt normal boot linux search search_fs_file search_fs_uuid search_label configfile font test sleep echo" \
            "boot/grub/grub.cfg=${stage}/boot/grub/grub.cfg" || true
    fi

    if [ -n "$ia32" ]; then
        echo "  Adding IA32 UEFI fallback for 32-bit-EFI machines"
        cp -fL "$ia32" "${stage}/EFI/BOOT/BOOTIA32.EFI"
    fi

    # Keep EFI/BOOT/grub.cfg as the search+configfile stub written by
    # devos_grub_cfg. Copying the full menu here made Secure Boot GRUB load a
    # menu whose $prefix pointed at the tiny FAT ESP → laptop grub> shell.
    if [ ! -f "${stage}/EFI/BOOT/grub.cfg" ] || grep -q 'menuentry' "${stage}/EFI/BOOT/grub.cfg" 2>/dev/null; then
        cat > "${stage}/EFI/BOOT/grub.cfg" << 'EOF'
insmod part_gpt
insmod part_msdos
insmod fat
insmod iso9660
insmod ntfs
insmod search
insmod search_fs_file
insmod search_label
insmod configfile
search --no-floppy --set=root --file /casper/vmlinuz
if [ ! -f /casper/vmlinuz ]; then
    search --no-floppy --set=root --label DEVOS_2604
fi
set prefix=($root)/boot/grub
if [ -f /casper/vmlinuz ]; then
    if [ -f /casper/initrd ]; then
        if [ -f $prefix/grub.cfg ]; then
            configfile $prefix/grub.cfg
        fi
    fi
fi
echo "DevOS: boot menu not found. Reflash USB (Rufus DD / Etcher)."
sleep 8
EOF
    fi
    mkdir -p "${stage}/EFI/ubuntu"
    cp -f "${stage}/EFI/BOOT/grub.cfg" "${stage}/EFI/ubuntu/grub.cfg"
}

# Build a FAT ESP image from the ESP files placed under $stage/EFI.
devos_efi_img() {
    local stage="$1" tmp="$2"
    local efi_structure="${tmp}/efi_structure"

    mkdir -p "${efi_structure}/EFI" "${efi_structure}/boot/grub"
    cp -a "${stage}/EFI/BOOT" "${stage}/EFI/ubuntu" "${efi_structure}/EFI/"
    # GRUB can resolve its prefix against the FAT ESP itself. Place the same
    # chainloader stub there as well so it can still find the actual live files.
    cp "${stage}/EFI/BOOT/grub.cfg" "${efi_structure}/boot/grub/grub.cfg"

    # Fixed 16 MB ESP: large enough for signed shim + GRUB + MokManager + IA32
    # fallback, and universally accepted by UEFI firmware.
    rm -f "${stage}/boot/grub/efi.img"
    dd if=/dev/zero of="${stage}/boot/grub/efi.img" bs=1M count=16 status=none
    mkfs.vfat -F 16 "${stage}/boot/grub/efi.img" >/dev/null
    mcopy -s -i "${stage}/boot/grub/efi.img" "${efi_structure}/EFI" "${efi_structure}/boot" ::
}

# Write .disk metadata that casper and the signed GRUB expect.
devos_disk_meta() {
    local stage="$1" initrd="${2:-}"
    mkdir -p "${stage}/.disk"
    echo 'DevOS 26.04 LTS "Resolute" - amd64' > "${stage}/.disk/info"
    echo 'full_cd/single' > "${stage}/.disk/cd_type"
    echo 'DevOS 26.04 LTS' > "${stage}/.disk/base_installable"
    if [ -n "$initrd" ] && [ -f "$initrd" ]; then
        local uuid
        uuid="$(devos_initrd_casper_uuid "$initrd" || true)"
        if [ -n "$uuid" ]; then
            echo "$uuid" > "${stage}/.disk/casper-uuid-generic"
        fi
    fi
}

# Try to read the casper UUID baked into the live initrd.
devos_initrd_casper_uuid() {
    local initrd="$1"
    # lsinitramfs in 26.04 calls 3cpio which can spin on multi-segment microcode initrds; guard with timeout
    if command -v timeout >/dev/null 2>&1 && command -v lsinitramfs >/dev/null 2>&1; then
        timeout 3s lsinitramfs "$initrd" 2>/dev/null | sed -n 's#^conf/conf\.d/casper-uuid-generic:\s*##p' | head -1 || true
    fi
}

# Generate md5sum.txt for the integrity-check menu entry.
# Exclude files that xorriso patches during mastering.
devos_md5sum_txt() {
    local stage="$1"
    rm -f "${stage}/md5sum.txt"
    (cd "$stage" && find . -type f \
        ! -path './boot/grub/i386-pc/eltorito.img' \
        ! -path './boot.catalog' \
        ! -path './md5sum.txt' \
        -print0 | xargs -0 md5sum > md5sum.txt) || true
}

# Prepare the full boot tree: GRUB config, modules, font, BIOS El Torito image,
# UEFI ESP structure + efi.img, .disk metadata, md5sum.txt.
devos_prepare_boot_tree() {
    local stage="$1" chroot="${2:-}"
    local tmp="${3:-$(mktemp -d)}"

    # Make sure /casper is present before we build paths around it.
    [ -f "${stage}/casper/vmlinuz" ] || _devos_die "Stage missing casper/vmlinuz"

    devos_grub_cfg "$stage"
    devos_grub_font "$stage" "$chroot"
    devos_grub_theme "$stage" "$chroot"
    devos_grub_modules "$stage" "$chroot"
    devos_eltorito_img "$stage" "$chroot" "$tmp"
    devos_efi_files "$stage" "$chroot"
    devos_efi_img "$stage" "$tmp"
    devos_disk_meta "$stage" "${stage}/casper/initrd"
    devos_md5sum_txt "$stage"

    rm -rf "$tmp"
}

# Master the final hybrid ISO. stage/ must already contain casper/* and a prepared
# boot tree from devos_prepare_boot_tree.
devos_master_iso() {
    local stage="$1" out_iso="$2"
    local staged_iso

    [ -f "${stage}/boot/grub/i386-pc/eltorito.img" ] || _devos_die "Missing El Torito image"
    [ -f "${stage}/boot/grub/efi.img" ] || _devos_die "Missing EFI boot image"
    [ -f "${stage}/casper/filesystem.squashfs" ] || _devos_die "Missing casper/filesystem.squashfs"

    GRUB_PC_DIR=/usr/lib/grub/i386-pc
    if [ ! -f "${GRUB_PC_DIR}/boot_hybrid.img" ]; then
        # Try chroot as fallback (should match the tools used for eltorito.img).
        GRUB_PC_DIR="${stage}/../../usr/lib/grub/i386-pc"
    fi
    [ -f "${GRUB_PC_DIR}/boot_hybrid.img" ] || _devos_die "GRUB boot_hybrid.img not found at ${GRUB_PC_DIR}"

    mkdir -p "$(dirname "$out_iso")"
    local candidate
    candidate="$(mktemp -d "$(dirname "$out_iso")/.devos-master.XXXXXXXX")"
    staged_iso="$candidate/$(basename "$out_iso")"

    xorriso -as mkisofs \
        -iso-level 3 \
        -r -V "${DEVOS_ISO_LABEL}" \
        -J -joliet-long \
        -partition_offset 16 \
        --mbr-force-bootable \
        --grub2-mbr "${GRUB_PC_DIR}/boot_hybrid.img" \
        -c /boot.catalog \
        -b /boot/grub/i386-pc/eltorito.img \
        -no-emul-boot -boot-load-size 4 -boot-info-table --grub2-boot-info \
        -eltorito-alt-boot \
        -append_partition 2 0xef "${stage}/boot/grub/efi.img" \
        -appended_part_as_gpt \
        -e '--interval:appended_partition_2:all::' \
        -no-emul-boot \
        -output "$staged_iso" \
        "$stage" || { rm -f "$staged_iso"; rmdir "$candidate"; return 1; }
    if ! python3 -B "$DEVOS_LIB_DIR/verify-image.py" iso "$staged_iso" ||
       ! bash "$DEVOS_LIB_DIR/../tests/boot/verify-iso-bootability.sh" "$staged_iso"; then
        rm -f "$staged_iso"
        rmdir "$candidate"
        _devos_die "Rejected candidate. Previous ISO retained."
    fi
    mv -f "$staged_iso" "$out_iso"
    rmdir "$candidate"
}
