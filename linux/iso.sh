#!/bin/bash
set -euo pipefail
root=$1
iso=work/disc
mkdir -p "$iso"/{boot/grub,casper,.disk}
version=$(tr -d '[:space:]' < linux/version.txt)
echo "SadiqueOS $version amd64" > "$iso/.disk/info"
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
# Memory Test binary sirf tab ISO mein jaye jab package asal mein
# rootfs mein ho (abhi memtest86+ packages.txt mein nahi hai);
# grub.cfg ki entry bhi file honay par hi dikhti hai, warna menu
# mein aisi entry aati thi jo boot par "file not found" deti thi.
if [[ -s $root/boot/memtest86+.bin ]]; then
  cp "$root/boot/memtest86+.bin" "$iso/boot/memtest86+.bin"
fi
cat > "$iso/boot/grub/grub.cfg" <<'EOF'
set default=0
set timeout=10
set timeout_style=menu
# Sirf woh module insmod karo jis ki .mod file asal mein maujood
# hai. EFI par signed gcdx64.efi ke andar modules pehle se embedded
# hain aur /boot/grub/x86_64-efi/ mein koi .mod nahi hota — wahan
# seedha "insmod all_video" boot par "all_video.mod not found"
# error dikhata tha. BIOS par i386-pc/*.mod ISO mein hain, wahan
# file milti hai aur module load ho jata hai.
function sadique_insmod {
  if [ -f "$prefix/$grub_cpu-$grub_platform/$1.mod" ]; then
    insmod "$1"
  fi
}
sadique_insmod all_video
sadique_insmod gfxterm
sadique_insmod gfxmenu
sadique_insmod jpeg
sadique_insmod png
# gfxmode list pehli available mode jeet-ti hai, is liye bari se
# chhoti tartib: 2560x1440 screen ko native mode milega (pehle
# 1920x1080 pehla tha, 1440p/4K par bhi wahi chhoti mode lagti thi
# aur monitor upscale karta tha). 3840 jaan boojh kar nahi: 4K par
# 2560x1440 full-screen upscale hota hai aur 30px font parha jata
# hai. Aakhir mein auto: koi listed mode na mile to firmware ki
# native mode, 640x480 text window kabhi nahi.
set gfxmode=2560x1440,1920x1080,1680x1050,1280x1024,1440x900,1366x768,1280x720,1024x768,800x600,auto
set gfxpayload=keep
# Tartib (doubling ki asal wajah): pehle font load, phir gfxmode ke
# saath terminal_output gfxterm, aakhir mein theme. Pehle
# terminal_output loadfont se pehle tha — bina font gfxterm khul
# hi nahi sakta, GRUB console/text window par pehla paint kar ke
# phir theme par dobara draw karta aur faint duplicate reh jata.
# Ab pehla frame hi full-screen gfx mode hai, theme aik dafa banta
# hai, beech mein koi clear/paint nahi. Font na mile to saaf text
# menu (entries phir bhi aik hi dafa).
# unicode font na mile to bhi theme lazmi chale: pehle poora
# block loadfont unicode ke andar tha, woh fail ho to gfxterm aur
# theme dono reh jate thay aur plain kala menu ata tha (build 238).
loadfont unicode
if loadfont /boot/grub/sadique.pf2; then
  terminal_output gfxterm
  set theme=/boot/grub/theme.txt
  export theme
fi
function sadique_loading {
  if [ -n "$theme" ]; then
    sadique_insmod gfxterm_background
    sadique_insmod jpeg
    if background_image -m crop /boot/grub/loading.jpg; then
      clear
    else
      echo "Starting SadiqueOS..."
    fi
  else
    echo "Starting SadiqueOS..."
  fi
}
set menu_color_normal=white/black
set menu_color_highlight=yellow/black
menuentry "SadiqueOS __VERSION__  ·  Try Live Desktop" --hotkey=l {
 sadique_loading
 linux /casper/vmlinuz boot=casper noswap systemd.gpt_auto=no systemd.swap=no username=sadique hostname=sadiqueos noprompt ignore_uuid quiet splash loglevel=3 systemd.show_status=false ---
 initrd /casper/initrd
}
menuentry "SadiqueOS  ·  Install" --hotkey=i {
 sadique_loading
 linux /casper/vmlinuz boot=casper noswap systemd.gpt_auto=no systemd.swap=no username=sadique hostname=sadiqueos noprompt ignore_uuid quiet splash sadique.install=1 ---
 initrd /casper/initrd
}
menuentry "SadiqueOS  ·  Basic / Safe Graphics" --hotkey=b {
 sadique_loading
 linux /casper/vmlinuz boot=casper noswap systemd.gpt_auto=no systemd.swap=no username=sadique hostname=sadiqueos noprompt ignore_uuid nomodeset ---
 initrd /casper/initrd
}
if [ "$grub_platform" = pc ]; then
if [ -f /boot/memtest86+.bin ]; then
menuentry "SadiqueOS  ·  Memory Test" --hotkey=m {
  linux16 /boot/memtest86+.bin
}
fi
fi
menuentry "SadiqueOS  ·  Recovery Environment" --hotkey=r {
  sadique_loading
  linux /casper/vmlinuz boot=casper noswap systemd.gpt_auto=no systemd.swap=no username=sadique hostname=sadiqueos noprompt ignore_uuid sadique.recovery=1 quiet splash loglevel=3 systemd.show_status=false
  initrd /casper/initrd
}
if [ "$grub_platform" = efi ]; then
menuentry "UEFI  ·  Firmware Settings" --hotkey=f { fwsetup }
fi
menuentry "Restart Computer" --hotkey=x { reboot }
menuentry "Shutdown" --hotkey=s { halt }
EOF
# Version ek hi source (linux/version.txt) se, mehfooz sed se:
# heredoc quoted hai taake GRUB ke $ variables shell na khaye.
sed -i "s/__VERSION__/$version/g" "$iso/boot/grub/grub.cfg"
grub-script-check "$iso/boot/grub/grub.cfg"
# Entries aik hi dafa: koi title do dafa aye to ISO yahin ruk jaye,
# boot par duplicate menu na bane.
test -z "$(grep '^menuentry' "$iso/boot/grub/grub.cfg" | sort | uniq -d)" || {
  echo "iso: duplicate menuentry in grub.cfg" >&2
  grep '^menuentry' "$iso/boot/grub/grub.cfg" >&2
  exit 1
}
test "$(grep -c '^menuentry' "$iso/boot/grub/grub.cfg")" -eq 8
du -sb "$root" | cut -f1 > "$iso/casper/filesystem.size"
cp work/packages.txt "$iso/casper/filesystem.manifest"
# Parallel squashfs: saaray cores + zstd level 4. Default level 15 bohat
# sust hai; level 4 par ISO thori si bari hoti hai lekin packing kai guna
# tez aur boot par decompress bhi tez. Block 256K waisa hi.
echo "iso: mksquashfs $(nproc) cores, zstd level 4"
time mksquashfs "$root" "$iso/casper/filesystem.squashfs" -noappend -comp zstd -Xcompression-level 4 -b 256K -processors "$(nproc)" -no-progress -e tmp/test var/lib/apt/lists boot
bash linux/mkiso.sh "$root" "$iso" work/SadiqueOS.iso
cd work
sha256sum SadiqueOS.iso > SHA256SUMS
du -h SadiqueOS.iso
