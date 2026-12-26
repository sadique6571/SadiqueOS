#!/bin/bash
# Root-only engine. The live frontend validates the disk twice before entering.
set -euo pipefail
umask 022
disk=${1:?}
src=/cdrom/casper
test -s "$src/filesystem.squashfs"
test -s "$src/vmlinuz"
test -s "$src/installed-initrd"
echo 'STAGE 1 Checking disk and boot files'
test -b "$disk"
test -x /usr/sbin/grub-install
test "$(blockdev --getsize64 "$disk")" -ge 17179869184
for tool in grub-install sgdisk mkfs.vfat mkfs.ext4 unsquashfs chpasswd python3; do command -v "$tool"; done
# Chosen account payload, located and validated by sadique-deploy
# before this engine starts; fail here, before any disk change, if
# it is not handed over.
test -n "${SADIQUE_ACCOUNT_PAYLOAD:-}"
test -f "$SADIQUE_ACCOUNT_PAYLOAD"
test -f /usr/local/bin/account.py
IFS= read -r password
test "${#password}" -ge 10
if lsblk -nrpo MOUNTPOINTS "$disk" | grep -q '[^[:space:]]'; then exit 1; fi
trap 'echo "Installer failed at line $LINENO" >&2' ERR
target=$(mktemp -d)
cleanup() {
    for point in run sys proc dev boot/efi ''; do
        if mountpoint -q "$target/$point"; then umount -R "$target/$point" || true; fi
    done
    rmdir "$target" || true
}
trap cleanup EXIT
root=$2
esp=$3
dual=$4
swap=$5
fmt=$6
mb=$7
echo 'STAGE 2 Preparing partitions'
blank=no
if [[ -z $root ]]; then
    # Do not replace existing partition maps or signatures.
    test -z "$(wipefs --noheadings --output TYPE "$disk")"
    test "$(lsblk -nrpo NAME "$disk" | wc -l)" -eq 1
    blank=yes
    end=0
    if (( mb > 0 )); then end=+$((mb*1000000/$(blockdev --getss "$disk"))); fi
    sgdisk -n 1:0:+2M -t 1:ef02 -n 2:0:+512M -t 2:ef00 -n 3:0:"$end" -t 3:8300 "$disk"
    partprobe "$disk"
    udevadm settle --timeout=30
    prefix=$disk
    if [[ $disk =~ [0-9]$ ]]; then prefix=${disk}p; fi
    esp=${prefix}2
    root=${prefix}3
fi
for dev in "$esp" "$root"; do
    test -b "$dev"
    test "$(lsblk -ndpo PKNAME "$dev")" = "$disk"
    test -z "$(lsblk -nrpo MOUNTPOINTS "$dev" | tr -d '[:space:]')"
done
test "$esp" != "$root"
if [[ $blank == yes ]]; then mkfs.vfat -F32 "$esp"; fi
mount -t vfat -o ro,nosuid,nodev,noexec "$esp" "$target"
if [[ $dual == 1 ]]; then
    test -d /sys/firmware/efi/efivars
    test -s "$target/EFI/Microsoft/Boot/bootmgfw.efi"
    test "$(head -c2 "$target/EFI/Microsoft/Boot/bootmgfw.efi")" = MZ
    windows_before=$(sha256sum "$target/EFI/Microsoft/Boot/bootmgfw.efi" | cut -d' ' -f1)
    test -w /sys/firmware/efi/efivars
fi
if [[ $blank == no && -d /sys/firmware/efi ]]; then
    test ! -e "$target/EFI/SadiqueOS"
    test "$(df --output=avail -k "$target" | tail -1)" -gt 16384
    efibootmgr >/dev/null
fi
umount "$target"
if [[ $fmt == format ]]; then
    mkfs.ext4 -F -L SadiqueOS "$root"
else
    test "$(blkid -s TYPE -o value "$root")" = ext4
    mount -t ext4 -o ro,noload,nosuid,nodev,noexec "$root" "$target"
    test -z "$(find "$target" -mindepth 1 -maxdepth 1 ! -name lost+found -print -quit)"
    test ! -L "$target/lost+found"
    umount "$target"
fi
mount -t ext4 "$root" "$target"
echo 'STAGE 3 Copying SadiqueOS'
unsquashfs -no-progress -f -d "$target" "$src/filesystem.squashfs"
chmod 755 "$target"
mkdir -p "$target"/{boot/efi,dev,sys,proc,run}
chmod 1777 "$target/tmp" "$target/var/tmp"
mount "$esp" "$target/boot/efi"
uuid=$(blkid -s UUID -o value "$root")
efi=$(blkid -s UUID -o value "$esp")
test -n "$uuid" && test -n "$efi"
printf 'UUID=%s / ext4 defaults 0 1\nUUID=%s /boot/efi vfat umask=0077 0 2\n' "$uuid" "$efi" > "$target/etc/fstab"
echo 'STAGE 4 Configuring account and storage'
case "$swap" in
    0) ;;
    2|4|8)
        test "$(df --output=avail -k "$target" | tail -1)" -gt $(((swap+3)*1048576))
        (umask 077; fallocate -l "${swap}G" "$target/swapfile")
        mkswap "$target/swapfile"
        echo '/swapfile none swap sw 0 0' >> "$target/etc/fstab" ;;
    /dev/*)
        test "$(blkid -s TYPE -o value "$swap")" = swap
        swapid=$(blkid -s UUID -o value "$swap")
        test -n "$swapid"
        echo "UUID=$swapid none swap sw 0 0" >> "$target/etc/fstab" ;;
    *) exit 1 ;;
esac
for dir in dev proc sys; do
    mount --rbind "/$dir" "$target/$dir"
    mount --make-rslave "$target/$dir"
done
mount -t tmpfs tmpfs "$target/run"
rm -f "$target/etc/lightdm/lightdm.conf.d/99-sadique.conf" "$target/etc/sudoers.d/sadique-live"
mkdir -p "$target/etc/X11" "$target/etc/systemd/system"
printf '/usr/sbin/lightdm\n' > "$target/etc/X11/default-display-manager"
ln -sfn /usr/lib/systemd/system/graphical.target "$target/etc/systemd/system/default.target"
ln -sfn /usr/lib/systemd/system/lightdm.service "$target/etc/systemd/system/display-manager.service"
test -f "$target/usr/lib/systemd/system/lightdm.service"
test -f "$target/usr/share/xgreeters/lightdm-gtk-greeter.desktop"
printf '[Seat:*]\ngreeter-hide-users=false\ngreeter-show-manual-login=false\nuser-session=sadique\ngreeter-session=sadique-greeter\ndisplay-setup-script=/usr/local/bin/sadique-display-setup\n' > "$target/etc/lightdm/lightdm.conf.d/90-installed.conf"
printf '127.0.0.1 localhost\n127.0.1.1 sadiqueos\n::1 localhost\n' > "$target/etc/hosts"
: > "$target/etc/machine-id"
rm -f "$target/usr/share/initramfs-tools/hooks/casper"
rm -f "$target/usr/share/initramfs-tools/scripts/casper"
mkdir -p "$target/boot/grub"
# Create the account chosen in the installer (username, display
# name, avatar, optional PIN record) instead of a hardcoded user.
# The password goes on stdin only; the payload carries no plain PIN
# or password.  account.py also wires the pam_exec PIN helper into
# the target's /etc/pam.d/lightdm ahead of common-auth.
printf '%s\n' "$password" | python3 /usr/local/bin/account.py apply "$target" "$SADIQUE_ACCOUNT_PAYLOAD"
unset password
test -x "$target/usr/sbin/lightdm-gtk-greeter" || test -x "$target/usr/bin/lightdm-gtk-greeter"
kernel=$(ls "$target/lib/modules" | sort -V | tail -1)
test -n "$kernel"
cp "$src/vmlinuz" "$target/boot/vmlinuz-$kernel"
echo 'STAGE 5 Installing the boot loader'
test "$(cat "$src/installed-kernel")" = "$kernel"
install -m600 "$src/installed-initrd" "$target/boot/initrd.img-$kernel"
if [[ $blank == yes || ! -d /sys/firmware/efi ]]; then
    chroot "$target" grub-install --target=i386-pc --no-floppy "$disk"
fi
if [[ $blank == yes ]]; then
chroot "$target" grub-install --target=x86_64-efi --efi-directory=/boot/efi --removable --no-nvram 
    test -s "$target/boot/efi/EFI/BOOT/BOOTX64.EFI"
elif [[ -d /sys/firmware/efi ]]; then
    chroot "$target" grub-install --target=x86_64-efi --efi-directory=/boot/efi --bootloader-id=SadiqueOS 
    test -s "$target/boot/efi/EFI/SadiqueOS/grubx64.efi"
fi
# Dual boot: let os-prober find Windows first (Ubuntu way).  Only when it
# cannot see the Windows install do we write the manual chainloader entry,
# and then os-prober stays disabled so later update-grub runs cannot add a
# duplicate Windows entry beside the manual one.
os_prober=false
if [[ $dual == 1 ]]; then
    if chroot "$target" os-prober 2>/dev/null | grep -qi 'windows'; then
        os_prober=true
        echo 'os-prober found Windows; GRUB entry comes from 30_os-prober'
    else
        echo 'os-prober did not find Windows; writing manual chainloader entry'
        cat >> "$target/etc/grub.d/40_custom" <<EOF
menuentry 'Windows Boot Manager' --hotkey=w {
    insmod part_gpt
    insmod fat
    insmod chain
    search --no-floppy --fs-uuid --set=root $efi
    chainloader /EFI/Microsoft/Boot/bootmgfw.efi
}
EOF
    fi
fi
# Demo 18 entry, shown only on UEFI; Ubuntu's 30_uefi-firmware would
# duplicate it (or miss it when installed from BIOS), so replace it.
if [ -e "$target/etc/grub.d/30_uefi-firmware" ]; then
    chmod -x "$target/etc/grub.d/30_uefi-firmware"
fi
cat >> "$target/etc/grub.d/40_custom" <<'EOF'
if [ "$grub_platform" = efi ]; then
menuentry 'UEFI Firmware Settings' {
    fwsetup
}
fi
EOF
mkdir -p "$target/etc/default/grub.d"
theme="$target/boot/grub/themes/midnight"
mkdir -p "$theme"
cp -r "$target/usr/local/share/sadique/grub/." "$theme/"
cat > "$target/etc/default/grub.d/sadique.cfg" <<GRUB
GRUB_DISTRIBUTOR=SadiqueOS
GRUB_TIMEOUT_STYLE=menu
GRUB_TIMEOUT=5
GRUB_CMDLINE_LINUX_DEFAULT="quiet splash loglevel=3 systemd.show_status=false systemd.gpt_auto=no"
GRUB_DISABLE_OS_PROBER=$([[ $os_prober == true ]] && echo false || echo true)
GRUB_GFXMODE=1920x1080,1280x720,1024x768,auto
GRUB_GFXPAYLOAD_LINUX=keep
GRUB_THEME=/boot/grub/themes/midnight/theme.txt
GRUB
echo 'STAGE 6 Verifying boot entries and saving changes'
# Only the user-facing title changes. Keep GRUB identifiers and recovery entries.
sed -i 's/[$]{GRUB_DISTRIBUTOR} GNU\/Linux/${GRUB_DISTRIBUTOR}/g' "$target/etc/grub.d/10_linux"
chroot "$target" update-grub
if [[ $dual == 1 ]]; then
    grep -q bootmgfw.efi "$target/boot/grub/grub.cfg"
    test "$(grep -c "menuentry 'Windows" "$target/boot/grub/grub.cfg")" -eq 1
    test "$(sha256sum "$target/boot/efi/EFI/Microsoft/Boot/bootmgfw.efi" | cut -d' ' -f1)" = "$windows_before"
fi
grep -q "$uuid" "$target/boot/grub/grub.cfg"
sync
