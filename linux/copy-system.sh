#!/bin/bash
# Root-only engine. The live frontend validates the disk twice before entering.
set -euo pipefail
umask 022
disk=${1:?}
src=/cdrom/casper
test -s "$src/filesystem.squashfs"
test -s "$src/vmlinuz"
test -s "$src/installed-initrd"
test -s "$src/initrd"
recovery_mode=${SADIQUE_RECOVERY_MODE:-install}
keep_files=${SADIQUE_KEEP_FILES:-1}
old_luks=${SADIQUE_OLD_LUKS:-0}
recovery_bytes=4294967296
image_bytes=$(( $(stat -c%s "$src/filesystem.squashfs") + $(stat -c%s "$src/vmlinuz") + $(stat -c%s "$src/initrd") ))
# Refuse before touching any disk if the live image cannot fit the
# fixed 4 GiB recovery partition with ext4 headroom.
test "$image_bytes" -le $((recovery_bytes-402653184))
encrypt=${SADIQUE_ENCRYPT:-0}
if [[ $encrypt == 1 ]]; then command -v cryptsetup >/dev/null; fi
echo 'STAGE 1 Checking disk and boot files'
test -b "$disk"
test -x /usr/sbin/grub-install
test "$(blockdev --getsize64 "$disk")" -ge 17179869184
for tool in grub-install sgdisk mkfs.vfat mkfs.ext4 unsquashfs chpasswd python3 resize2fs e2fsck partprobe lsblk; do command -v "$tool"; done
# Chosen account payload, located and validated by sadique-deploy
# before this engine starts; fail here, before any disk change, if
# it is not handed over.
test -n "${SADIQUE_ACCOUNT_PAYLOAD:-}"
test -f "$SADIQUE_ACCOUNT_PAYLOAD"
test -f /usr/local/bin/account.py
IFS= read -r password
test "${#password}" -ge 10
luks_pass=''
# Secrets arrive on stdin only, in deploy's fixed order.
if [[ $encrypt == 1 ]]; then IFS= read -r luks_pass; test "${#luks_pass}" -ge 12; fi
old_pass=''
if [[ $old_luks == 1 && $recovery_mode == recover && $keep_files == 1 ]]; then IFS= read -r old_pass; test -n "$old_pass"; fi
if lsblk -nrpo MOUNTPOINTS "$disk" | grep -q '[^[:space:]]'; then exit 1; fi
trap 'echo "Installer failed at line $LINENO" >&2' ERR
target=$(mktemp -d)
recovery_mount=$(mktemp -d)
old_mount=$(mktemp -d)
backup_dir=''
backup_img=''
cleanup() {
    # A failed run keeps the encrypted backup file; only close it.
    if [[ -n $backup_img && -e /dev/mapper/sadique-backup ]]; then
        umount "$backup_dir" || true
        cryptsetup close sadique-backup || true
    fi
    for point in run sys proc dev boot/efi boot ''; do
        if mountpoint -q "$target/$point"; then umount -R "$target/$point" || true; fi
    done
    if mountpoint -q "$old_mount"; then umount -R "$old_mount" || true; fi
    if mountpoint -q "$recovery_mount"; then umount -R "$recovery_mount" || true; fi
    if [[ -e /dev/mapper/sadique-root ]]; then cryptsetup close sadique-root || true; fi
    if [[ -e /dev/mapper/sadique-old-root ]]; then cryptsetup close sadique-old-root || true; fi
    rmdir "$target" "$recovery_mount" "$old_mount" || true
}
trap cleanup EXIT
# Every mkfs call goes through these helpers.  Build 147 died with
# "mkfs.ext4: invalid blocks '/dev/vda3' on device '4G'" -- a size
# string reached mkfs where the device belongs, and mke2fs read the
# real device as its blocks-count argument.  Validate label, device
# shape, block-device-ness, minimum size and mount state here, and
# pass exactly one positional argument after --, so a size or label
# can never again be mistaken for the device (or vice versa).
format_ext4() {
    local label=$1 dev=$2 min_bytes=${3:-0}
    [[ $label =~ ^[A-Za-z0-9_-]{1,16}$ ]] || return 1
    [[ $dev =~ ^/dev/[A-Za-z0-9._/-]+$ ]] || return 1
    test -b "$dev" || return 1
    test "$(blockdev --getsize64 "$dev")" -ge "$min_bytes" || return 1
    test -z "$(lsblk -nrpo MOUNTPOINTS "$dev" | tr -d '[:space:]')" || return 1
    mkfs.ext4 -F -L "$label" -- "$dev"
}
format_vfat() {
    local dev=$1 min_bytes=${2:-0}
    [[ $dev =~ ^/dev/[A-Za-z0-9._/-]+$ ]] || return 1
    test -b "$dev" || return 1
    test "$(blockdev --getsize64 "$dev")" -ge "$min_bytes" || return 1
    test -z "$(lsblk -nrpo MOUNTPOINTS "$dev" | tr -d '[:space:]')" || return 1
    mkfs.vfat -F32 "$dev"
}
root=$2
esp=$3
dual=$4
swap=$5
fmt=$6
mb=$7
boot_dev=''
recovery_dev=''
root_part=$root
echo 'STAGE 2 Preparing partitions'
blank=no
if [[ -z $root ]]; then
    # Do not replace existing partition maps or signatures.
    test -z "$(wipefs --noheadings --output TYPE "$disk")"
    test "$(lsblk -nrpo NAME "$disk" | wc -l)" -eq 1
    blank=yes
    ss=$(blockdev --getss "$disk")
    disk_bytes=$(blockdev --getsize64 "$disk")
    reserve=$((2*1048576 + 512*1048576 + 64*1048576 + recovery_bytes))
    if [[ $encrypt == 1 ]]; then reserve=$((reserve + 1073741824)); fi
    if (( mb > 0 )); then root_bytes=$((mb*1000000)); else root_bytes=$((disk_bytes-reserve)); fi
    test "$root_bytes" -ge 16000000000
    test $((root_bytes + reserve)) -le "$disk_bytes"
    root_sectors=$((root_bytes/ss))
    # Layout: BIOS | ESP | [/boot if encrypted] | root | recovery 4 GiB.
    # Recovery comes from the selected disk space; root stays partition
    # 3 in the plain layout (check-disk relies on it).
    recovery_sectors=$((recovery_bytes/ss))
    if [[ $encrypt == 1 ]]; then
        sgdisk -n 1:0:+2M -t 1:ef02 -n 2:0:+512M -t 2:ef00 \
               -n 3:0:+1G -t 3:8300 -c 3:SadiqueBoot \
               -n 4:0:+${root_sectors} -t 4:8309 -c 4:SadiqueOS \
               -n 5:0:+${recovery_sectors} -t 5:8300 -c 5:SadiqueRecovery "$disk"
    else
        sgdisk -n 1:0:+2M -t 1:ef02 -n 2:0:+512M -t 2:ef00 \
               -n 3:0:+${root_sectors} -t 3:8300 -c 3:SadiqueOS \
               -n 4:0:+${recovery_sectors} -t 4:8300 -c 4:SadiqueRecovery "$disk"
    fi
    partprobe "$disk"
    udevadm settle --timeout=30
    prefix=$disk
    if [[ $disk =~ [0-9]$ ]]; then prefix=${disk}p; fi
    esp=${prefix}2
    if [[ $encrypt == 1 ]]; then
        boot_dev=${prefix}3; root=${prefix}4; recovery_dev=${prefix}5
    else
        root=${prefix}3; recovery_dev=${prefix}4
    fi
    root_part=$root
fi
if [[ $encrypt == 1 && $blank == no ]]; then
    # Encrypted recovery: reuse our own separate /boot on the same disk.
    test "$recovery_mode" = recover
    test "$old_luks" = 1
    boot_dev=$(lsblk -nrpo PATH,PARTLABEL "$disk" | awk '$2=="SadiqueBoot"{print $1;exit}')
    test -n "$boot_dev"
    root_part=$root
    fmt=format
elif [[ $encrypt == 1 ]]; then test "$fmt" == format; fi
devs=("$esp" "$root")
if [[ -n $boot_dev ]]; then devs+=("$boot_dev"); fi
if [[ $blank == yes ]]; then devs+=("$recovery_dev"); fi
for dev in "${devs[@]}"; do
    test -b "$dev"
    test "$(lsblk -ndpo PKNAME "$dev")" = "$disk"
    test -z "$(lsblk -nrpo MOUNTPOINTS "$dev" | tr -d '[:space:]')"
done
test "$esp" != "$root"
if [[ $blank == yes ]]; then
    # Verify the recovery node the kernel actually created (number,
    # label and 4 GiB size) before formatting it, exactly like the
    # split path below; never format on trust from the layout math.
    test "$(lsblk -ndro PARTLABEL "$recovery_dev")" = SadiqueRecovery
    test "$(lsblk -ndbo SIZE "$recovery_dev")" -ge 3800000000
    format_vfat "$esp" 99614720
    format_ext4 SadiqueRecovery "$recovery_dev" 3800000000
fi
mount -t vfat -o ro,nosuid,nodev,noexec "$esp" "$target"
if [[ $dual == 1 ]]; then
    test -d /sys/firmware/efi/efivars
    test -s "$target/EFI/Microsoft/Boot/bootmgfw.efi"
    test "$(head -c2 "$target/EFI/Microsoft/Boot/bootmgfw.efi")" = MZ
    windows_before=$(sha256sum "$target/EFI/Microsoft/Boot/bootmgfw.efi" | cut -d' ' -f1)
    test -w /sys/firmware/efi/efivars
fi
if [[ $blank == no && -d /sys/firmware/efi ]]; then
    # Apni hi installed system ki recovery/reinstall par EFI/SadiqueOS
    # pehle se maujood hota hai aur usi ko overwrite karna maqsad hai;
    # yeh rok sirf aam install ke liye hai, jahan doosri SadiqueOS
    # copy ka bootloader chup chaap badalna ghalat hota.  Pehle yeh
    # check recovery par bhi tha, is liye UEFI recovery har dafa
    # yahin ruk jati thi.
    if [[ $recovery_mode != recover ]]; then
        test ! -e "$target/EFI/SadiqueOS"
    fi
    test "$(df --output=avail -k "$target" | tail -1)" -gt 16384
    efibootmgr >/dev/null
fi
# Signed GRUB reads /EFI/ubuntu/grub.cfg. Never overwrite another system's.
if [[ -d /sys/firmware/efi && -e $target/EFI/ubuntu/grub.cfg ]]; then
    if ! grep -q '# SadiqueOS' "$target/EFI/ubuntu/grub.cfg"; then
        echo 'Another Ubuntu boot configuration is on this EFI partition; installation stopped before any change.' >&2
        exit 1
    fi
fi
umount "$target"

# --- Recovery partition: 4 GiB from the selected OS partition only ---
find_recovery() {
    # Adjacent labelled partition immediately after selected root.
    # Pairs output lazmi hai: nayi recovery partition ka filesystem
    # LABEL khaali hota hai, aur plain columns mein khaali field
    # ghayb hokar START/SIZE/LOG-SEC aik column peechay shift ho
    # jatay thay (build 142 dual install line 185 par yahin ruka:
    # size ki jagah LOG-SEC 512 parha gaya, recovery kabhi mili hi
    # nahi).  -P har field ko naam ke saath deta hai, khaali bhi.
    local root_start root_size ss root_end
    root_start=$(lsblk -ndbo START "$root"); root_size=$(lsblk -ndbo SIZE "$root")
    ss=$(lsblk -ndbo LOG-SEC "$root"); root_end=$((root_start*ss+root_size))
    lsblk -Pnrpo PATH,PARTLABEL,LABEL,START,SIZE,LOG-SEC "$disk" \
        | ROOT="$root" ROOT_END="$root_end" python3 -c '
import os,shlex,sys
root=os.environ["ROOT"]; root_end=int(os.environ["ROOT_END"])
for line in sys.stdin:
    row=dict(part.split("=",1) for part in shlex.split(line))
    path=row.get("PATH","")
    if not path or path==root: continue
    if row.get("PARTLABEL")!="SadiqueRecovery" and \
       row.get("LABEL")!="SadiqueRecovery": continue
    try:
        start=int(row["START"])*int(row["LOG-SEC"]); size=int(row["SIZE"])
    except (KeyError,ValueError):
        continue
    if size>=3800000000 and abs(start-root_end)<=2097152:
        print(path); sys.exit(0)
sys.exit(1)'
}
if [[ $blank == no ]]; then
    recovery_dev=$(find_recovery || true)
    if [[ $recovery_mode == recover && -z $recovery_dev ]]; then
        echo 'Recovery partition not found beside the selected OS partition.' >&2; exit 1
    fi
    if [[ -z $recovery_dev ]]; then
        # Split ONLY the selected partition's tail.  Root start stays
        # identical and recovery ends inside the old selected extent,
        # so Windows and every neighbouring partition are untouched.
        root_start=$(lsblk -ndbo START "$root")
        root_size=$(lsblk -ndbo SIZE "$root")
        ss=$(lsblk -ndbo LOG-SEC "$root")
        root_type=$(lsblk -ndbo PARTTYPE "$root")
        test "$root_size" -ge $((16000000000+recovery_bytes))
        new_root_bytes=$(( (root_size-recovery_bytes)/1048576*1048576 ))
        test "$new_root_bytes" -ge 16000000000
        root_sectors=$((new_root_bytes/ss))
        recovery_start=$((root_start+root_sectors))
        recovery_sectors=$((recovery_bytes/ss))
        root_end=$((recovery_start-1))
        recovery_end=$((recovery_start+recovery_sectors-1))
        original_end=$((root_start+root_size/ss-1))
        test "$recovery_end" -le "$original_end"
        part_num=${root##*[^0-9]}
        test -n "$part_num"
        rec_num=$(lsblk -nrpo PARTN "$disk" | python3 -c 'import sys;used={int(x) for x in sys.stdin if x.strip().isdigit()};print(next(i for i in range(1,129) if i not in used))')
        test -n "$rec_num"
        if [[ $fmt == reuse ]]; then
            test "$(blkid -s TYPE -o value "$root")" = ext4
            e2fsck -f -y "$root" || test $? -le 1
            resize2fs "$root" $(((new_root_bytes-16777216)/1024))K
        fi
        sgdisk --delete="$part_num" \
               --new="$part_num:$root_start:$root_end" \
               --typecode="$part_num:$root_type" \
               --change-name="$part_num:SadiqueOS" \
               --new="$rec_num:$recovery_start:$recovery_end" \
               --typecode="$rec_num:8300" --change-name="$rec_num:SadiqueRecovery" "$disk"
        partprobe "$disk"; udevadm settle --timeout=30
        test "$(lsblk -ndbo START "$root")" = "$root_start"
        # Recovery partition hum ne abhi khud banayi hai, us ka number
        # maloom hai: device seedha wahi hai.  Node anay tak thora
        # intezaar karo, phir naam/start/size verify karo; sirf tab
        # scan par jao jab seedha device na mile.
        prefix=$disk
        if [[ $disk =~ [0-9]$ ]]; then prefix=${disk}p; fi
        recovery_dev=${prefix}${rec_num}
        for _try in $(seq 1 50); do
            [[ -b $recovery_dev ]] && break
            sleep 0.2; udevadm settle --timeout=5 || true
        done
        if [[ ! -b $recovery_dev ]] || \
           [[ $(lsblk -ndro PARTLABEL "$recovery_dev" 2>/dev/null) != SadiqueRecovery ]]; then
            recovery_dev=$(find_recovery)
        fi
        test -b "$recovery_dev"
        test "$(lsblk -ndbo START "$recovery_dev")" = "$recovery_start"
        test "$(lsblk -ndbo SIZE "$recovery_dev")" -ge 3800000000
        if [[ $fmt == reuse ]]; then resize2fs "$root"; fi
        format_ext4 SadiqueRecovery "$recovery_dev" 3800000000
    fi
fi
test -b "$recovery_dev"
test "$(lsblk -ndpo PKNAME "$recovery_dev")" = "$disk"
# Keep-my-files backup happens before the OS partition is formatted.
# If /home does not fit in recovery free space, stop with root intact.
if [[ $recovery_mode == recover && $keep_files == 1 ]]; then
    mount -t ext4 "$recovery_dev" "$recovery_mount"
    old_dev=$root
    if [[ $old_luks == 1 ]]; then
        printf '%s' "$old_pass" | cryptsetup open --key-file - "$root" sadique-old-root
        unset old_pass; old_dev=/dev/mapper/sadique-old-root
    fi
    mount -t ext4 -o ro,noload,nosuid,nodev,noexec "$old_dev" "$old_mount"
    home_bytes=0
    if [[ -d $old_mount/home ]]; then home_bytes=$(du -sb "$old_mount/home" | cut -f1); fi
    avail_bytes=$(df -B1 --output=avail "$recovery_mount" | tail -1)
    if (( home_bytes + 268435456 > avail_bytes )); then
        echo 'Your files do not fit in the recovery partition free space. Nothing was erased; use an external backup or factory reset.' >&2
        exit 1
    fi
    stamp=$(date +%Y%m%d-%H%M%S)
    if [[ $old_luks == 1 ]]; then
        # Encrypted system: the backup must never reach the disk as plain
        # text, so it goes into its own LUKS container file.
        test -n "$luks_pass"
        backup_img="$recovery_mount/backups/$stamp.luks"
        backup_size=$((home_bytes + home_bytes/10 + 134217728))
        test "$backup_size" -le "$avail_bytes"
        mkdir -p "$recovery_mount/backups"
        (umask 077; truncate -s "$backup_size" "$backup_img")
        printf '%s' "$luks_pass" | cryptsetup luksFormat --type luks2 --batch-mode --key-file - "$backup_img"
        printf '%s' "$luks_pass" | cryptsetup open --key-file - "$backup_img" sadique-backup
        format_ext4 SadiqueBackup /dev/mapper/sadique-backup
        backup_dir=$(mktemp -d)
        mount -t ext4 /dev/mapper/sadique-backup "$backup_dir"
    else
        backup_dir="$recovery_mount/backups/$stamp"
    fi
    mkdir -p "$backup_dir/home"
    if [[ -d $old_mount/home ]]; then cp -a "$old_mount/home/." "$backup_dir/home/"; fi
    sync
    umount "$old_mount"
    if [[ $old_luks == 1 ]]; then cryptsetup close sadique-old-root; fi
    fmt=format
elif [[ $recovery_mode == recover ]]; then
    fmt=format
fi
# --- Format boot / root ----------------------------------
if [[ -n $boot_dev ]]; then format_ext4 SadiqueBoot "$boot_dev" 536870912; fi
luks_uuid=''
if [[ $fmt == format ]]; then
    if [[ $encrypt == 1 ]]; then
        printf '%s' "$luks_pass" | cryptsetup luksFormat --type luks2 \
            --cipher aes-xts-plain64 --key-size 512 --pbkdf argon2id \
            --batch-mode --key-file - "$root_part"
        printf '%s' "$luks_pass" | cryptsetup open --key-file - \
            "$root_part" sadique-root
        unset luks_pass
        luks_uuid=$(cryptsetup luksUUID "$root_part")
        root=/dev/mapper/sadique-root
    fi
    format_ext4 SadiqueOS "$root" 15000000000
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
if [[ -n $boot_dev ]]; then
    # Separate unencrypted /boot: kernel, initrd and GRUB live here so
    # the encrypted root can be unlocked by the initramfs.
    mount -t ext4 "$boot_dev" "$target/boot"
    mkdir -p "$target/boot/efi" "$target/boot/grub"
fi
mount "$esp" "$target/boot/efi"
uuid=$(blkid -s UUID -o value "$root")
efi=$(blkid -s UUID -o value "$esp")
recovery_uuid=$(blkid -s UUID -o value "$recovery_dev")
mkdir -p "$target/recovery"
test -n "$uuid" && test -n "$efi"
if [[ $encrypt == 1 ]]; then
    boot_uuid=$(blkid -s UUID -o value "$boot_dev")
    printf '/dev/mapper/sadique-root / ext4 defaults 0 1\nUUID=%s /boot ext4 defaults 0 2\nUUID=%s /boot/efi vfat umask=0077 0 2\nUUID=%s /recovery ext4 ro,nosuid,nodev,noexec,nofail 0 2\n' \
        "$boot_uuid" "$efi" "$recovery_uuid" > "$target/etc/fstab"
    printf 'sadique-root UUID=%s none luks\n' "$luks_uuid" > "$target/etc/crypttab"
    chmod 600 "$target/etc/crypttab"
else
    printf 'UUID=%s / ext4 defaults 0 1\nUUID=%s /boot/efi vfat umask=0077 0 2\nUUID=%s /recovery ext4 ro,nosuid,nodev,noexec,nofail 0 2\n' "$uuid" "$efi" "$recovery_uuid" > "$target/etc/fstab"
fi

# Populate/refresh recovery with the exact live system.  When booted
# from recovery itself, never copy onto itself; backups/ is preserved.
if [[ $recovery_mode == install ]]; then
    mount -t ext4 "$recovery_dev" "$recovery_mount"
    mkdir -p "$recovery_mount/casper" "$recovery_mount/backups"
    for file in filesystem.squashfs vmlinuz initrd filesystem.size filesystem.manifest; do
        if [[ -f $src/$file ]]; then cp "$src/$file" "$recovery_mount/casper/$file.tmp"; mv "$recovery_mount/casper/$file.tmp" "$recovery_mount/casper/$file"; fi
    done
    python3 - "$recovery_mount" <<'PYEOF'
import hashlib,json,sys
from pathlib import Path
root=Path(sys.argv[1]); squash=root/'casper/filesystem.squashfs'
digest=hashlib.sha256()
with squash.open('rb') as stream:
    for chunk in iter(lambda:stream.read(1024*1024),b''):digest.update(chunk)
(root/'sadique-recovery.json').write_text(json.dumps(
    {'version':1,'label':'SadiqueRecovery','size_gib':4,
     'squashfs_sha256':digest.hexdigest()},indent=2)+'\n')
PYEOF
    sync; umount "$recovery_mount"
fi
echo 'STAGE 4 Configuring account and storage'
case "$swap" in
    0) ;;
    2|4|8)
        test "$(df --output=avail -k "$target" | tail -1)" -gt $(((swap+3)*1048576))
        (umask 077; fallocate -l "${swap}G" "$target/swapfile")
        test -f "$target/swapfile"
        test "$(stat -c%s "$target/swapfile")" -ge $((swap*1000000000))
        mkswap -- "$target/swapfile"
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
if [[ -n $backup_dir && -d $backup_dir/home ]]; then
    mkdir -p "$target/home"
    cp -a "$backup_dir/home/." "$target/home/"
    chosen_user=$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["username"])' "$SADIQUE_ACCOUNT_PAYLOAD")
    if [[ -d $target/home/$chosen_user ]]; then chroot "$target" chown -R "$chosen_user:$chosen_user" "/home/$chosen_user" || true; fi
    sync
    # Files are restored: do not leave a second copy behind.
    if [[ -n $backup_img ]]; then
        umount "$backup_dir"; rmdir "$backup_dir"
        cryptsetup close sadique-backup
        rm -f -- "$backup_img"
    else
        rm -rf -- "$backup_dir"
    fi
    backup_dir=''
fi
# Firewall on by default: deny incoming, allow outgoing, deny routed.
# Config files are seeded directly (running ufw in a chroot would try
# to program the live kernel); the service applies them at boot.
if [[ -x $target/usr/sbin/ufw ]]; then
    mkdir -p "$target/etc/ufw"
    cat > "$target/etc/default/ufw" <<'UFW'
IPV6=yes
DEFAULT_INPUT_POLICY="DROP"
DEFAULT_OUTPUT_POLICY="ACCEPT"
DEFAULT_FORWARD_POLICY="DROP"
DEFAULT_APPLICATION_POLICY="SKIP"
MANAGE_BUILTINS=no
IPT_SYSCTL=/etc/ufw/sysctl.conf
IPT_MODULES=""
UFW
    printf 'ENABLED=yes\nLOGLEVEL=low\n' > "$target/etc/ufw/ufw.conf"
    if [[ -f $target/usr/lib/systemd/system/ufw.service ]]; then
        mkdir -p "$target/etc/systemd/system/multi-user.target.wants"
        ln -sfn /usr/lib/systemd/system/ufw.service \
            "$target/etc/systemd/system/multi-user.target.wants/ufw.service"
    fi
fi
test -x "$target/usr/sbin/lightdm-gtk-greeter" || test -x "$target/usr/bin/lightdm-gtk-greeter"
kernel=$(ls "$target/lib/modules" | sort -V | tail -1)
test -n "$kernel"
cp "$src/vmlinuz" "$target/boot/vmlinuz-$kernel"
echo 'STAGE 5 Installing the boot loader'
test "$(cat "$src/installed-kernel")" = "$kernel"
install -m600 "$src/installed-initrd" "$target/boot/initrd.img-$kernel"
if [[ $encrypt == 1 ]]; then
    # The prebuilt initrd knows nothing about this LUKS root: rebuild
    # it in the target so cryptsetup + crypttab unlock at boot.
    chroot "$target" update-initramfs -u -k "$kernel"
    chroot "$target" lsinitramfs "/boot/initrd.img-$kernel" | grep -q cryptsetup
fi
if [[ $blank == yes || ! -d /sys/firmware/efi ]]; then
    chroot "$target" grub-install --target=i386-pc --no-floppy "$disk"
fi
if [[ $blank == yes ]]; then
chroot "$target" grub-install --target=x86_64-efi --uefi-secure-boot --efi-directory=/boot/efi --removable --no-nvram
    test -s "$target/boot/efi/EFI/BOOT/BOOTX64.EFI"
    # Sirf removable fallback kaafi nahi: NVRAM entry na ho to
    # firmware agli boot par phir live USB utha leta hai aur GRUB
    # mein "Install" dobara dikhta hai, halanke OS install ho chuka
    # hota hai.  UEFI par asal SadiqueOS entry bhi banao (grub-install
    # usay BootOrder mein aage rakhta hai); efivars band/read-only
    # hon to removable fallback phir bhi maujood hai.
    if [[ -d /sys/firmware/efi/efivars && -w /sys/firmware/efi/efivars ]]; then
        # NVRAM entry na ban sakay (firmware mana kar de) to install
        # fail mat karo: disk pehle hi likhi ja chuki hai aur
        # removable fallback (EFI/BOOT) maujood hai, jis se system
        # boot ho sakta hai.  Sirf warning do.
        if ! chroot "$target" grub-install --target=x86_64-efi --uefi-secure-boot --efi-directory=/boot/efi --bootloader-id=SadiqueOS; then
            echo 'WARNING: could not create the UEFI NVRAM boot entry; the removable EFI/BOOT fallback will be used.' >&2
        fi
        # Fallback (EFI/BOOT/BOOTX64.EFI) oopar verify ho chuka
        # hai: SadiqueOS entry file na ho to warning, install
        # fail nahi (disk likhi ja chuki hai).
        test -s "$target/boot/efi/EFI/SadiqueOS/grubx64.efi" || \
            echo 'WARNING: SadiqueOS EFI entry file missing; removable EFI/BOOT fallback will be used.' >&2
        efibootmgr | grep -q 'SadiqueOS' || \
            echo 'WARNING: no SadiqueOS entry in UEFI boot order yet.' >&2
    fi
elif [[ -d /sys/firmware/efi ]]; then
    # Yahan bhi wahi usool: bootloader files ESP par aa jayen to
    # NVRAM entry ki nakami par poora install fail karna ghalat hai
    # (disk likhi ja chuki hoti hai); firmware boot menu se
    # EFI/SadiqueOS/grubx64.efi chuna ja sakta hai.
    if ! chroot "$target" grub-install --target=x86_64-efi --uefi-secure-boot --efi-directory=/boot/efi --bootloader-id=SadiqueOS; then
        echo 'WARNING: could not create the UEFI NVRAM boot entry; pick EFI/SadiqueOS from the firmware boot menu.' >&2
    fi
    # Koi bootable EFI file hi na ho to fail; SadiqueOS entry na
    # ho magar fallback maujood ho to sirf warning.
    if [[ ! -s "$target/boot/efi/EFI/SadiqueOS/grubx64.efi" ]]; then
        if [[ -s "$target/boot/efi/EFI/BOOT/BOOTX64.EFI" ]]; then
            echo 'WARNING: SadiqueOS EFI entry file missing; removable EFI/BOOT fallback will be used.' >&2
        else
            echo 'ERROR: no bootable EFI bootloader file on the ESP.' >&2
            exit 1
        fi
    fi
fi
if [[ $blank == yes || -d /sys/firmware/efi ]]; then
    stub_uuid=$(blkid -s UUID -o value "${boot_dev:-$root}")
    stub_path=/boot/grub
    if [[ -n $boot_dev ]]; then stub_path=/grub; fi
    mkdir -p "$target/boot/efi/EFI/ubuntu"
    printf "# SadiqueOS\nsearch.fs_uuid %s root\nset prefix=(\$root)'%s'\nconfigfile \$prefix/grub.cfg\n" \
        "$stub_uuid" "$stub_path" > "$target/boot/efi/EFI/ubuntu/grub.cfg"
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
# 05_debian_theme theme ke baad cyan/blue rang likhta hai; theme
# kabhi reject ho jaye to solid neela fallback aata tha (build 238).
if [ -e "$target/etc/grub.d/05_debian_theme" ]; then
    chmod -x "$target/etc/grub.d/05_debian_theme"
fi
cat >> "$target/etc/grub.d/40_custom" <<'EOF'
if [ "$grub_platform" = efi ]; then
menuentry 'UEFI Firmware Settings' {
    fwsetup
}
fi
menuentry 'Shutdown' --hotkey=s {
    halt
}
EOF
boot_prefix=/boot
rescue_root="root=UUID=$uuid"
search_uuid=$uuid
if [[ $encrypt == 1 ]]; then
    boot_prefix=''
    search_uuid=$boot_uuid
    rescue_root="root=/dev/mapper/sadique-root cryptopts=target=sadique-root,source=UUID=$luks_uuid"
fi
cat >> "$target/etc/grub.d/40_custom" <<EOF
menuentry 'SadiqueOS Rescue (single user)' {
    insmod part_gpt
    insmod ext2
    search --no-floppy --fs-uuid --set=root $search_uuid
    linux $boot_prefix/vmlinuz-$kernel $rescue_root ro single systemd.unit=rescue.target nomodeset
    initrd $boot_prefix/initrd.img-$kernel
}
EOF
cat >> "$target/etc/grub.d/40_custom" <<'EOF'
menuentry 'SadiqueOS Recovery' --hotkey=r {
    insmod part_gpt
    insmod ext2
    search --no-floppy --label --set=root SadiqueRecovery
    linux /casper/vmlinuz boot=casper noswap systemd.gpt_auto=no systemd.swap=no username=sadique hostname=sadiqueos noprompt ignore_uuid live-media=/dev/disk/by-label/SadiqueRecovery quiet splash sadique.recovery=1
    initrd /casper/initrd
}
EOF
mkdir -p "$target/etc/default/grub.d"
theme="$target/boot/grub/themes/midnight"
mkdir -p "$theme"
cp -r "$target/usr/local/share/sadique/grub/." "$theme/"
extra_cmdline=''
if [[ $encrypt == 1 ]]; then
    extra_cmdline="cryptopts=target=sadique-root,source=UUID=$luks_uuid root=/dev/mapper/sadique-root"
fi
# GRUB_GFXMODE iso.sh wali hi tartib hai (bari se chhoti, auto
# aakhir mein) taake ISO aur installed dono pehle frame se native
# full-screen mode par aayein. GRUB_FONT jaan boojh kar NAHI hai:
# woh set ho to 00_header unicode font load hi nahi karta, theme ka
# terminal-font "Unifont Regular 16" ghayb rehta tha. Bina us ke
# unicode load hota hai aur 00_header theme dir ki sadique.pf2
# khud load kar deta hai — dono font maujood, aik hi paint.
cat > "$target/etc/default/grub.d/sadique.cfg" <<GRUB
GRUB_DISTRIBUTOR=SadiqueOS
GRUB_TIMEOUT_STYLE=menu
GRUB_TIMEOUT=10
GRUB_CMDLINE_LINUX="$extra_cmdline"
GRUB_CMDLINE_LINUX_DEFAULT="quiet splash loglevel=3 systemd.show_status=false systemd.gpt_auto=no"
GRUB_DISABLE_OS_PROBER=$([[ $os_prober == true ]] && echo false || echo true)
GRUB_GFXMODE=2560x1440,1920x1080,1680x1050,1280x1024,1440x900,1366x768,1280x720,1024x768,800x600,auto
GRUB_GFXPAYLOAD_LINUX=keep
GRUB_TERMINAL_OUTPUT=gfxterm
GRUB_THEME=/boot/grub/themes/midnight/theme.txt
GRUB_COLOR_NORMAL="white/black"
GRUB_COLOR_HIGHLIGHT="yellow/black"
GRUB
echo 'STAGE 6 Verifying boot entries and saving changes'
# Only the user-facing title changes. Keep GRUB identifiers and rescue entry.
sed -i 's/[$]{GRUB_DISTRIBUTOR} GNU\/Linux/${GRUB_DISTRIBUTOR}/g' "$target/etc/grub.d/10_linux"
chroot "$target" update-grub
if [[ $dual == 1 ]]; then
    grep -q bootmgfw.efi "$target/boot/grub/grub.cfg"
    test "$(grep -c "menuentry 'Windows" "$target/boot/grub/grub.cfg")" -eq 1
    test "$(sha256sum "$target/boot/efi/EFI/Microsoft/Boot/bootmgfw.efi" | cut -d' ' -f1)" = "$windows_before"
fi
grep -q "$uuid" "$target/boot/grub/grub.cfg" || grep -q 'sadique-root' "$target/boot/grub/grub.cfg"
# Entries aik hi dafa aur theme/gfxmode asal grub.cfg mein hon:
# duplicate entry ya purani chhoti mode yahin pakri jaye, boot par
# doubling ban kar na aye.
test "$(grep -c "menuentry 'SadiqueOS Rescue" "$target/boot/grub/grub.cfg")" -eq 1
test "$(grep -c "menuentry 'SadiqueOS Recovery'" "$target/boot/grub/grub.cfg")" -eq 1
# Installed GRUB mein live ISO wali entries kabhi na hon: install ke
# baad "Install"/"Try Live" dikhay to woh ya to purana live USB boot
# huwa hai ya installed config ghalat bani hai — yahin pakro.
if grep -Eq "menuentry '[^']*(Install|Try Live)|sadique\.install=1" "$target/boot/grub/grub.cfg"; then
    echo 'Installed GRUB still contains a live Install entry' >&2
    grep -E "menuentry|sadique\.install" "$target/boot/grub/grub.cfg" >&2
    exit 1
fi
grep -q 'gfxmode=2560x1440,' "$target/boot/grub/grub.cfg"
grep -q 'set theme=.*boot/grub/themes/midnight/theme.txt' "$target/boot/grub/grub.cfg"
grep -q "SadiqueOS Rescue" "$target/boot/grub/grub.cfg"
grep -q "SadiqueOS Recovery" "$target/boot/grub/grub.cfg"
grep -q "sadique.recovery=1" "$target/boot/grub/grub.cfg"
grep -q "/recovery ext4 ro" "$target/etc/fstab"
if [[ $encrypt == 1 ]]; then grep -q "cryptopts=target=sadique-root" "$target/boot/grub/grub.cfg"; fi
sync
