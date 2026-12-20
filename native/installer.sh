#!/bin/bash
set -euo pipefail
src=$(dirname "$(realpath "$0")")
k=6.18.27-amd64-desktop-rolling
if [[ ! -f deepin.deb ]]; then
  curl -fL --retry 3 "https://github.com/deepin-community/kernel/releases/download/v25.01.01.24-v6.18.27/linux-image-${k}_25.01.01.24_amd64.deb" -o deepin.deb
fi
echo 'cd6c567bfb14ad0560f764dc28cc92c0b033bad45f8c95ffc4e4e83d6b516f36  deepin.deb' | sha256sum -c -
tmp=$(mktemp -d ./.setup.XXXXXX)
trap 'rm -rf "$tmp"' EXIT
dpkg-deb -x deepin.deb "$tmp/deepin"
depmod -b "$tmp/deepin" "$k"
root=$tmp/root
mkdir -p "$root"/{dev,sys,proc,bin,lib,lib64,media} "$tmp/iso" "$tmp/EFI/BOOT"
install -m755 "$src/install-init" "$root/init"
cp "$(command -v busybox)" "$(command -v sgdisk)" "$root/bin/"
ldd "$root/bin/sgdisk" | awk '/=> \// {print $3}' | xargs -I{} cp -L '{}' "$root/lib/"
gcc -O2 -Wall -Wextra "$src/setup.c" -o "$root/bin/setup" $(pkg-config --cflags --libs cairo freetype2) -lz -lm
ldd "$root/bin/setup" | awk '/=> \// {print $3}' | xargs -I{} cp -L '{}' "$root/lib/"
cp /usr/share/fonts/truetype/dejavu/DejaVuSans.ttf "$root/regular.ttf"
cp /usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf "$root/bold.ttf"
python3 "$src/targets.py" >"$root/plan"
bash "$src/brand.sh" "$tmp"
cp "$tmp/brand.png" "$root/"
cp -L /lib64/ld-linux-x86-64.so.2 "$root/lib64/"
for driver in ahci sd_mod sr_mod isofs xhci_pci ehci_pci usbhid hid_generic uas usb_storage i915 psmouse; do
  modprobe -d "$(realpath "$tmp/deepin")" -S "$k" --show-depends "$driver"
done | awk '/^insmod/ && !seen[$2]++ {print $2}' | while read -r mod; do
  name=/lib/$(basename "$mod" .zst)
  zstd -dc "$mod" >"$root$name"
  echo "$name"
done >"$root/drivers"
(cd "$root"; find . | cpio -o -H newc -R 0:0 | gzip -1) >"$tmp/iso/setup.img"
cp "$tmp/deepin/boot/vmlinuz-$k" "$tmp/iso/linux"
cp "$tmp"/sadique.{png,pf2} "$tmp/iso/"
cat >"$tmp/config" <<'CFG'
search --file --set=root /setup.img
if loadfont /sadique.pf2; then
  set gfxmode=1280x720,1280x800,auto
  set gfxpayload=keep
  terminal_output gfxterm
  background_image /sadique.png
fi
linux /linux quiet fbcon=nodefer console=tty0
initrd /setup.img
boot
CFG
grub-mkimage -O x86_64-efi -d "${GRUB_DIR:-/usr/lib/grub/x86_64-efi}" -p /EFI/BOOT -c "$tmp/config" -o "$tmp/EFI/BOOT/BOOTX64.EFI" part_gpt fat iso9660 normal linux search search_fs_file boot efi_gop gfxterm gfxterm_background png font video_bochs video_cirrus
truncate -s 8M "$tmp/iso/efi.img"
mkfs.fat "$tmp/iso/efi.img"
mcopy -si "$tmp/iso/efi.img" "$tmp/EFI" ::/
gzip -t SadiqueOS.raw.gz
ln SadiqueOS.raw.gz "$tmp/iso/"
sha256sum SadiqueOS.raw.gz >"$tmp/iso/SHA256SUMS"
xorriso -as mkisofs -R -V SDQ_INSTALL -e efi.img -no-emul-boot -efi-boot-part --efi-boot-image -o SadiqueOS.iso "$tmp/iso"
sha256sum SadiqueOS.iso > SHA256SUMS
