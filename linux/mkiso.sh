#!/bin/bash
# Hybrid BIOS + UEFI ISO using Ubuntu's signed shim and GRUB (Secure Boot).
set -euo pipefail
root=$1 iso=$2 out=$3
shim=$root/usr/lib/shim/shimx64.efi.signed.latest
[[ -f $shim ]] || shim=$root/usr/lib/shim/shimx64.efi.signed
grub=$root/usr/lib/grub/x86_64-efi-signed/gcdx64.efi.signed
mm=$root/usr/lib/shim/mmx64.efi
for f in "$shim" "$grub" "$mm"; do test -s "$f" || { echo "mkiso: missing $f" >&2; exit 1; }; done
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
mkdir -p "$iso/EFI/BOOT" "$iso/boot/grub/i386-pc" "$iso/boot/grub/fonts"
cp "$shim" "$iso/EFI/BOOT/BOOTX64.EFI"
cp "$grub" "$iso/EFI/BOOT/grubx64.efi"
cp "$mm" "$iso/EFI/BOOT/mmx64.efi"
cp /usr/share/grub/unicode.pf2 "$iso/boot/grub/fonts/"
mkfs.vfat -C "$tmp/efi.img" 10240 >/dev/null
mmd -i "$tmp/efi.img" ::/EFI ::/EFI/BOOT
mcopy -i "$tmp/efi.img" "$iso"/EFI/BOOT/* ::/EFI/BOOT/
cp /usr/lib/grub/i386-pc/*.mod /usr/lib/grub/i386-pc/*.lst "$iso/boot/grub/i386-pc/"
grub-mkimage -O i386-pc-eltorito -p /boot/grub -o "$iso/boot/grub/i386-pc/eltorito.img" biosdisk iso9660
xorriso -as mkisofs -r -J -joliet-long -l -iso-level 3 -V SADIQUEOS -o "$out" \
  --grub2-mbr /usr/lib/grub/i386-pc/boot_hybrid.img -partition_offset 16 --mbr-force-bootable \
  -append_partition 2 0xef "$tmp/efi.img" -appended_part_as_gpt \
  -c boot.catalog -b boot/grub/i386-pc/eltorito.img -no-emul-boot -boot-load-size 4 -boot-info-table --grub2-boot-info \
  -eltorito-alt-boot -e '--interval:appended_partition_2:::' -no-emul-boot \
  "$iso"
