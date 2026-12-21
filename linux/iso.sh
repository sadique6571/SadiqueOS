#!/bin/bash
set -euo pipefail
root=$1
iso=work/disc
mkdir -p "$iso"/{boot/grub,casper,.disk}
echo "SadiqueOS Desktop amd64" > "$iso/.disk/info"
touch "$iso/.disk/casper-uuid-generic"
rm "$iso/.disk/casper-uuid-generic"
cp "$root"/boot/vmlinuz-* "$iso/casper/vmlinuz"
cp "$root"/boot/initrd.img-* "$iso/casper/initrd"
cp design/linux/assets/wall.jpg "$iso/boot/grub/wall.jpg"
cat > "$iso/boot/grub/grub.cfg" <<'EOF'
set default=0
set timeout=4
insmod all_video
insmod gfxterm
insmod jpeg
set gfxmode=1920x1080,1280x720,1024x768,auto
if loadfont unicode; then
  terminal_output gfxterm
  background_image /boot/grub/wall.jpg
fi
set menu_color_normal=white/black
set menu_color_highlight=light-cyan/blue
menuentry "SadiqueOS   |   Live Desktop" {
 linux /casper/vmlinuz boot=casper username=sadique hostname=sadiqueos noprompt ignore_uuid quiet console=ttyS0,115200 console=tty0 ---
 initrd /casper/initrd
}
menuentry "SadiqueOS   |   Basic graphics" {
 linux /casper/vmlinuz boot=casper username=sadique hostname=sadiqueos noprompt ignore_uuid nomodeset ---
 initrd /casper/initrd
}
menuentry "Restart" { reboot }
EOF
du -sb "$root" | cut -f1 > "$iso/casper/filesystem.size"
cp work/packages.txt "$iso/casper/filesystem.manifest"
mksquashfs "$root" "$iso/casper/filesystem.squashfs" -noappend -comp zstd -no-progress -e tmp/test var/lib/apt/lists boot
grub-mkrescue -o work/SadiqueOS.iso -volid SADIQUEOS "$iso"
cd work
sha256sum SadiqueOS.iso > SHA256SUMS
du -h SadiqueOS.iso
