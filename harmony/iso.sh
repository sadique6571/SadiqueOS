#!/bin/bash
set -euo pipefail
sudo apt-get update -qq
sudo apt-get install -y --no-install-recommends grub-pc-bin grub-efi-amd64-bin grub-common mtools xorriso dosfstools
(cd bundle && sha256sum -c host.sha256 && sha256sum -c guest.sha256)
mkdir -p disc/boot/grub disc/live output
mv bundle/oniro.sfs disc/
mv bundle/{filesystem.squashfs,vmlinuz,initrd.img} disc/live/
cp harmony/NOTES.md disc/
bash harmony/visual/render.sh
theme=disc/boot/grub/sadique
mkdir -p "$theme/icons"
cp visual/{normal,office,debug}.png "$theme/icons/"
cp visual/menu.png harmony/visual/theme.txt "$theme/"
cp visual/active.png "$theme/active_c.png"
cp visual/idle.png "$theme/idle_c.png"
grub-mkfont -s 20 -n Sadique -o "$theme/sadique.pf2" /usr/share/fonts/truetype/dejavu/DejaVuSans.ttf
cp harmony/visual/grub.cfg disc/boot/grub/grub.cfg
grub-mkrescue --locales="" -o SadiqueOS-Live.iso disc
sha256sum SadiqueOS-Live.iso > output/SHA256SUMS
size=$(stat -c %s SadiqueOS-Live.iso)
echo "SadiqueOS-Live.iso $size bytes" >> "$GITHUB_STEP_SUMMARY"
if (( size >= 2000000000 )); then
  split -b 1800M -d SadiqueOS-Live.iso output/SadiqueOS-Live.iso.part-
else
  mv SadiqueOS-Live.iso output/
fi
