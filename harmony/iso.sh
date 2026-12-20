#!/bin/bash
set -euo pipefail
sudo apt-get update -qq
sudo apt-get install -y --no-install-recommends grub-pc-bin grub-efi-amd64-bin grub-common mtools xorriso dosfstools
(cd bundle && sha256sum -c host.sha256 && sha256sum -c guest.sha256)
mkdir -p disc/boot/grub disc/live output
mv bundle/oniro.sfs disc/
mv bundle/{filesystem.squashfs,vmlinuz,initrd.img} disc/live/
cp harmony/NOTES.md disc/
cat > disc/boot/grub/grub.cfg <<'GRUB'
set timeout=5
menuentry "SadiqueOS | OpenHarmony Live (virtual session)" {
 linux /live/vmlinuz boot=live components nopersistence quiet
 initrd /live/initrd.img
}
menuentry "SadiqueOS | Live session with boot messages" {
 linux /live/vmlinuz boot=live nopersistence
 initrd /live/initrd.img
}
GRUB
grub-mkrescue -o SadiqueOS-Live.iso disc
sha256sum SadiqueOS-Live.iso > output/SHA256SUMS
size=$(stat -c %s SadiqueOS-Live.iso)
echo "SadiqueOS-Live.iso $size bytes" >> "$GITHUB_STEP_SUMMARY"
if (( size >= 2000000000 )); then
  split -b 1800M -d SadiqueOS-Live.iso output/SadiqueOS-Live.iso.part-
else
  mv SadiqueOS-Live.iso output/
fi
