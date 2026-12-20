#!/bin/bash
set -euo pipefail
src=$(dirname "$(realpath "$0")")
out=${1:-SadiqueOS.raw}
[[ ! -e "$out" && ! -L "$out" ]] || { echo "Use a new image filename"; exit 1; }
python3 "$src/layout.py"
if [[ ${SDQ_FULL:-0} != 1 ]]; then python3 "$src/lite.py"; fi
tmp=$(mktemp -d ./.sdq.XXXXXXXX)
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/pc" "$tmp/esp/EFI/BOOT"
install -m755 "$(command -v busybox)" "$tmp/pc/busybox"
gcc -static -Os -s -Wall -Wextra "$src/map.c" -o "$tmp/pc/map"
install -m755 "$src/pc-init" "$tmp/pc-init"
cat images/ramdisk.img > "$tmp/esp/pc.img"
(cd "$tmp"; printf '%s\n' pc pc/busybox pc/map pc-init | cpio -o -H newc -R 0:0 | gzip -1) >>"$tmp/esp/pc.img"
cp "${PC_KERNEL:-images/bzImage}" "$tmp/esp/linux"
bash "$src/brand.sh" "$tmp"
cp "$tmp"/sadique.{png,pf2} "$tmp/esp/"
mkdir -p "$tmp/esp/theme/icons"
cp "$tmp"/{normal,tools}.png "$tmp/esp/theme/icons/"
cp "$tmp"/{menu,active_c,idle_c}.png "$src/../harmony/visual/theme.txt" "$tmp/esp/theme/"
grub-mkfont -s 20 -n Sadique -o "$tmp/esp/theme/sadique.pf2" /usr/share/fonts/truetype/dejavu/DejaVuSans.ttf
cat > "$tmp/early" <<'CFG'
search --file --set=root /EFI/BOOT/sadique.cfg
configfile /EFI/BOOT/sadique.cfg
CFG
cat > "$tmp/esp/EFI/BOOT/sadique.cfg" <<'CFG'
if loadfont /sadique.pf2; then
  set gfxmode=1280x720,1280x800,auto
  set gfxpayload=keep
  terminal_output gfxterm
  loadfont /theme/sadique.pf2
  set theme=($root)/theme/theme.txt
  export theme
fi
set timeout_style=menu
set timeout=3
set default=0
menuentry "Start SadiqueOS   /   x64" --class normal {
 background_image /sadique.png
 linux /linux rdinit=/pc-init loglevel=5 console=tty0 console=ttyS0,115200 panic=10 root=/dev/ram0 rw video=Virtual-1:1280x720 ohos.boot.hardware=emulator ohos.boot.timeout_ratio=20 ohos.boot.appfreeze_ratio=20000 vivid.node_types=0x1 vivid.num_inputs=1 ohos.required_mount.system=/dev/block/dm-1@/usr@ext4@ro,barrier=1@wait,required ohos.required_mount.vendor=/dev/block/dm-2@/vendor@ext4@ro,barrier=1@wait,required ohos.required_mount.misc=/dev/block/dm-0@/misc@none@none=@wait,required
 initrd /pc.img
}
if search --no-floppy --file --set=win /EFI/Microsoft/Boot/bootmgfw.efi; then
 menuentry "Windows Boot Manager" --class tools {
    search --no-floppy --file --set=root /EFI/Microsoft/Boot/bootmgfw.efi
    chainloader /EFI/Microsoft/Boot/bootmgfw.efi
 }
else
 menuentry "Restart computer" --class tools {
    reboot
 }
fi
menuentry "UEFI firmware settings" --class tools {
 fwsetup
}
CFG
grub-mkimage -O x86_64-efi -d "${GRUB_DIR:-/usr/lib/grub/x86_64-efi}" -p /EFI/BOOT -c "$tmp/early" -o "$tmp/esp/EFI/BOOT/BOOTX64.EFI" part_gpt fat normal linux configfile search search_fs_file efi_gop gfxmenu chain efifwsetup gfxterm gfxterm_background png font video_bochs video_cirrus echo test reboot
truncate -s 96M "$tmp/efi"
mkfs.fat -F32 -n SDQ_BOOT "$tmp/efi"
mcopy -i "$tmp/efi" -s "$tmp"/esp/* ::/
disk=$tmp/disk
truncate -s 8G "$disk"
pos=1
args=()
labels=(unused SDQ_ESP sdqmisc sdqsystem sdqvendor sdqdata)
i=0
for part in ESP MISC SYSTEM VENDOR DATA; do
  i=$((i+1))
  case "$part" in
    ESP) file=$tmp/efi; type=ef00;;
    MISC) file=images/updater.img; type=8300;;
    *) file=images/${part,,}.img; type=8300;;
  esac
  [ "$part" != DATA ] || file=images/userdata.img
  size=$(( ($(stat -Lc%s "$file")+1048575)/1048576 ))
  args+=(-n "$i:$((pos*2048)):$(((pos+size)*2048-1))" -c "$i:${labels[i]}" -t "$i:$type")
  dd if="$file" of="$disk" bs=1M seek="$pos" conv=notrunc,sparse status=none
  pos=$((pos+size))
done
(( pos < 8192 ))
sgdisk "${args[@]}" "$disk"
sgdisk -v "$disk"
ln "$disk" "$out"
