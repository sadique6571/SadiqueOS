#!/bin/bash
set -euo pipefail
mkdir -p parts
case "$1" in
 kernel)
    tag=v25.01.01.24-v6.18.27
    curl -fsSL --retry 3 "https://api.github.com/repos/deepin-community/kernel/releases/tags/$tag" -o release.json
    jq -r '.assets[].name' release.json | tee -a "$GITHUB_STEP_SUMMARY"
    asset=$(jq -er '[.assets[] | select(.name|test("^linux-image-.*amd64[.]deb$")) | select(.name|contains("dbg")|not)][0].browser_download_url' release.json)
    curl -fsSL --retry 3 "$asset" -o kernel.deb
    digest=$(jq -r --arg url "$asset" '.assets[]|select(.browser_download_url==$url)|.digest // ""' release.json)
    if [[ "$digest" = sha256:* ]]; then
      echo "${digest#sha256:}  kernel.deb" | sha256sum -c -
    fi
    dpkg-deb -x kernel.deb kernel
    cp kernel/boot/vmlinuz-* parts/vmlinuz
    dpkg-deb -f kernel.deb Package Version Architecture | tee parts/kernel.version
    cat parts/kernel.version >> "$GITHUB_STEP_SUMMARY"
    cp kernel/boot/config-* parts/kernel.config
    bash ci/modules.sh
    grep -E '^CONFIG_(DRM_I915|USB_XHCI_PCI|SATA_AHCI|BLK_DEV_NVME|ANDROID_BINDER_IPC|HDF|HID_GENERIC|USB_HID)=' parts/kernel.config >> "$GITHUB_STEP_SUMMARY" || true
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
