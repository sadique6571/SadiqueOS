#!/bin/bash
set -eu -o pipefail
version=$(basename kernel/boot/vmlinuz-*)
version=${version#vmlinuz-}
if [[ ! -d kernel/lib/modules && -d kernel/usr/lib/modules ]]; then
  mkdir -p kernel/lib
  ln -s ../usr/lib/modules kernel/lib/modules
fi
depmod -b "$PWD/kernel" "$version"
mkdir -p modules
for driver in hid_generic usbhid atkbd i8042 ehci_pci xhci_pci i915; do
  modprobe --show-depends -d "$PWD/kernel" -S "$version" "$driver"
done | awk '$1=="insmod" && !seen[$2]++ { print $2 }' > module-paths
while read -r path; do
  name=$(basename "$path")
  dest=modules/${name%.ko*}.ko
  case "$path" in
    *.xz) xz -dc "$path" > "$dest";;
    *.zst) zstd -dc "$path" > "$dest";;
    *.gz) gzip -dc "$path" > "$dest";;
    *.ko) cp "$path" "$dest";;
    *) exit 1;;
  esac
  echo "/$dest" >> modules/order
done < module-paths
tar -cf parts/modules.tar modules
wc -l modules/order >> "$GITHUB_STEP_SUMMARY"
