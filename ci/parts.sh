#!/bin/bash
set -euo pipefail
mkdir -p parts
case "$1" in
 kernel)
    # Use the signed generic Ubuntu kernel for bring-up only.
    sudo apt-get update -qq
    pkg=$(apt-cache depends linux-image-virtual | awk '/Depends: linux-image-[0-9].*-generic$/ {print $2; exit}')
    test -n "$pkg"
    apt-get download "$pkg"
    dpkg-deb -x linux-image-*.deb kernel
    cp kernel/boot/vmlinuz-* parts/vmlinuz
    echo "$pkg" > parts/kernel.version
    ;;
 init)
    git clone -q https://gitcode.com/auroraos/OPHM.git port
    git -C port checkout -q --detach 35cebf991feedf9e37488219dd82ad2cf37a0689
    gcc -Os -static -s port/scripts/iso_init.c -o parts/oh-init
    sudo apt-get update -qq
    sudo apt-get install -y busybox-static
    cp /bin/busybox parts/busybox
    {
      echo '### Upstream image requirements'
      echo '~~~'
      grep -E 'img|vmlinuz|bzImage|initrd' port/scripts/make-iso.sh | head -45 || true
      grep -E 'img|/dev/|execv' port/scripts/iso_init.c | head -38 || true
      echo '~~~'
    } >> "$GITHUB_STEP_SUMMARY"
    ;;
 firmware)
    bash firmware/build.sh
    cp EFI/BOOT/BOOTX64.EFI parts/inventory.efi
    ;;
esac
(cd parts && sha256sum * > "$1.sha256")
