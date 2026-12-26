#!/bin/bash
set -euo pipefail
root=$1
iso=work/disc
mkdir -p "$iso"/{boot/grub,casper,.disk}
echo "SadiqueOS Desktop amd64" > "$iso/.disk/info"
touch "$iso/.disk/casper-uuid-generic"
rm "$iso/.disk/casper-uuid-generic"
mv "$root"/tmp/installed-{kernel,initrd} "$iso/casper/"
# Glob ki bajaye installed-kernel wali exact version lo: cache/rootfs
# mein kabhi do kernel hon to glob cp ghalat ya multiple file utha
# sakta hai. Missing ho to saaf error do, packing aadhi na rukay.
kernel=$(cat "$iso/casper/installed-kernel")
for boot_file in "vmlinuz-$kernel" "initrd.img-$kernel"; do
  if [[ ! -s $root/boot/$boot_file ]]; then
    echo "iso: missing $root/boot/$boot_file" >&2
    ls -la "$root/boot" >&2 || true
    exit 1
  fi
done
test -s "$iso/casper/installed-initrd" || { echo "iso: missing installed-initrd" >&2; exit 1; }
cp "$root/boot/vmlinuz-$kernel" "$iso/casper/vmlinuz"
cp "$root/boot/initrd.img-$kernel" "$iso/casper/initrd"
cp -r "$root/usr/local/share/sadique/grub/." "$iso/boot/grub/"
cat > "$iso/boot/grub/grub.cfg" <<'EOF'
set default=0
set timeout=5
insmod all_video
insmod gfxterm
insmod jpeg
set gfxmode=1920x1080,1280x720,1024x768,auto
if loadfont unicode; then
  terminal_output gfxterm
  insmod png
  loadfont /boot/grub/sadique.pf2
  insmod gfxmenu
  set gfxpayload=keep
  set theme=/boot/grub/theme.txt
  export theme
fi
function sadique_loading {
  if [ -n "$theme" ]; then
    insmod gfxterm_background
    insmod jpeg
    if background_image -m stretch /boot/grub/loading.jpg; then
      clear
    else
      echo "Starting SadiqueOS..."
    fi
  else
    echo "Starting SadiqueOS..."
  fi
}
set menu_color_normal=white/black
set menu_color_highlight=light-cyan/blue
menuentry "SadiqueOS Live Desktop" {
 sadique_loading
 linux /casper/vmlinuz boot=casper noswap systemd.gpt_auto=no systemd.swap=no username=sadique hostname=sadiqueos noprompt ignore_uuid quiet splash loglevel=3 systemd.show_status=false ---
 initrd /casper/initrd
}
menuentry "Install SadiqueOS" --hotkey=i {
 sadique_loading
 linux /casper/vmlinuz boot=casper noswap systemd.gpt_auto=no systemd.swap=no username=sadique hostname=sadiqueos noprompt ignore_uuid quiet splash sadique.install=1 ---
 initrd /casper/initrd
}
menuentry "SadiqueOS Basic Graphics" {
 sadique_loading
 linux /casper/vmlinuz boot=casper noswap systemd.gpt_auto=no systemd.swap=no username=sadique hostname=sadiqueos noprompt ignore_uuid nomodeset ---
 initrd /casper/initrd
}
if [ "$grub_platform" = efi ]; then
menuentry "UEFI Firmware Settings" { fwsetup }
fi
menuentry "Restart" { reboot }
EOF
grub-script-check "$iso/boot/grub/grub.cfg"
du -sb "$root" | cut -f1 > "$iso/casper/filesystem.size"
cp work/packages.txt "$iso/casper/filesystem.manifest"
# Parallel squashfs: saaray cores + zstd level 4. Default level 15 bohat
# sust hai; level 4 par ISO thori si bari hoti hai lekin packing kai guna
# tez aur boot par decompress bhi tez. Block 256K waisa hi.
echo "iso: mksquashfs $(nproc) cores, zstd level 4"
time mksquashfs "$root" "$iso/casper/filesystem.squashfs" -noappend -comp zstd -Xcompression-level 4 -b 256K -processors "$(nproc)" -no-progress -e tmp/test var/lib/apt/lists boot
grub-mkrescue -o work/SadiqueOS.iso -volid SADIQUEOS "$iso"
cd work
sha256sum SadiqueOS.iso > SHA256SUMS
du -h SadiqueOS.iso
