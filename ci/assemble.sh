#!/bin/bash
set -euo pipefail
sudo apt-get update -qq
sudo apt-get install -y --no-install-recommends grub-pc-bin grub-efi-amd64-bin grub-common mtools xorriso dosfstools cpio
(cd parts && for f in *.sha256; do sha256sum -c "$f"; done)
mkdir -p root/{bin,dev,proc,sys} disc/boot/grub
tar -xf parts/modules.tar -C root
install -m755 parts/busybox root/bin/
install -m755 ci/init root/init
install -m755 parts/oh-init root/bin/oh-init
cp parts/{vmlinuz,inventory.efi,kernel.version,kernel.config} disc/boot/
(cd root && find . -print0 | cpio --null -o --format=newc --owner=0:0) | gzip -1 > disc/boot/initrd.gz
cat > disc/boot/grub/grub.cfg <<'GRUB'
set timeout=6
set default=0
menuentry "SadiqueOS - hardware preview (RAM only)" {
 linux /boot/vmlinuz rdinit=/init console=tty0 quiet
 initrd /boot/initrd.gz
}
if [ "$grub_platform" = efi ]; then
 menuentry "SadiqueOS - UEFI PCI inventory" {
  chainloader /boot/inventory.efi
 }
fi
GRUB
grub-mkrescue -o SadiqueOS-Deepin-preview.iso disc
sha256sum SadiqueOS-Deepin-preview.iso > SHA256SUMS
stat -c '%n %s bytes' SadiqueOS-Deepin-preview.iso >> "$GITHUB_STEP_SUMMARY"
