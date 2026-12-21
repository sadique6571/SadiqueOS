#!/bin/bash
set -euo pipefail
root=$1
iso=work/disc
mkdir -p "$iso"/{boot/grub,casper,.disk}
echo "SadiqueOS Desktop amd64" > "$iso/.disk/info"
touch "$iso/.disk/casper-uuid-generic"
rm "$iso/.disk/casper-uuid-generic"
mv "$root"/tmp/installed-{kernel,initrd} "$iso/casper/"
cp "$root"/boot/vmlinuz-* "$iso/casper/vmlinuz"
cp "$root"/boot/initrd.img-* "$iso/casper/initrd"
cp "$root/usr/local/share/sadique/wall.jpg" "$iso/boot/grub/wall.jpg"
cp "$root/usr/local/share/sadique/mark.png" "$iso/boot/grub/"
convert -size 8x8 xc:'#0a1539' "$iso/boot/grub/panel_c.png"
convert -size 8x32 gradient:'#0bccea-#056db3' "$iso/boot/grub/active_c.png"
cp linux/theme.txt "$iso/boot/grub/"
cat > "$iso/boot/grub/grub.cfg" <<'EOF'
set default=0
set timeout=4
insmod all_video
insmod gfxterm
insmod jpeg
set gfxmode=1920x1080,1280x720,1024x768,auto
if loadfont unicode; then
  terminal_output gfxterm
  insmod png
  insmod gfxmenu
  background_image /boot/grub/wall.jpg
  set theme=/boot/grub/theme.txt
  export theme
fi
set menu_color_normal=white/black
set menu_color_highlight=light-cyan/blue
menuentry "SadiqueOS   |   Live Desktop" {
 linux /casper/vmlinuz boot=casper noswap systemd.gpt_auto=no systemd.swap=no username=sadique hostname=sadiqueos noprompt ignore_uuid quiet splash loglevel=3 systemd.show_status=false ---
 initrd /casper/initrd
}
menuentry "Install SadiqueOS" --hotkey=i {
 linux /casper/vmlinuz boot=casper noswap systemd.gpt_auto=no systemd.swap=no username=sadique hostname=sadiqueos noprompt ignore_uuid quiet splash sadique.install=1 ---
 initrd /casper/initrd
}
menuentry "SadiqueOS   |   Basic graphics" {
 linux /casper/vmlinuz boot=casper noswap systemd.gpt_auto=no systemd.swap=no username=sadique hostname=sadiqueos noprompt ignore_uuid nomodeset ---
 initrd /casper/initrd
}
menuentry "Restart" { reboot }
EOF
grub-script-check "$iso/boot/grub/grub.cfg"
du -sb "$root" | cut -f1 > "$iso/casper/filesystem.size"
cp work/packages.txt "$iso/casper/filesystem.manifest"
mksquashfs "$root" "$iso/casper/filesystem.squashfs" -noappend -comp zstd -no-progress -e tmp/test var/lib/apt/lists boot
grub-mkrescue -o work/SadiqueOS.iso -volid SADIQUEOS "$iso"
cd work
sha256sum SadiqueOS.iso > SHA256SUMS
du -h SadiqueOS.iso
