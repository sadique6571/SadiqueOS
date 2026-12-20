#!/bin/bash
set -euo pipefail
sudo apt-get update -qq
sudo apt-get install -y debootstrap squashfs-tools debian-archive-keyring
mkdir -p bundle
bash ci/parts.sh kernel
sudo debootstrap --keyring=/usr/share/keyrings/debian-archive-keyring.gpg --variant=minbase --include=systemd-sysv,udev,kmod,live-boot,initramfs-tools,busybox,plymouth,plymouth-themes,xserver-xorg-core,xserver-xorg-input-libinput,xserver-xorg-video-fbdev,xinit,xauth,xkb-data,qemu-system-x86,qemu-system-gui,libgl1-mesa-dri,fonts-dejavu-core,dbus-x11,adwaita-icon-theme,util-linux,zstd bookworm host https://deb.debian.org/debian
sudo mkdir -p host/lib/modules
sudo cp -aL kernel/lib/modules/. host/lib/modules/
sudo cp kernel/boot/config-* kernel/boot/vmlinuz-* host/boot/
version=$(basename kernel/boot/vmlinuz-*)
version=${version#vmlinuz-}
bash harmony/visual/render.sh
theme=host/usr/share/plymouth/themes/sadique
sudo install -d "$theme"
sudo install -m644 harmony/visual/sadique.* visual/splash.png visual/w*.png "$theme/"
sudo install -d host/opt/oniro
sudo install -m755 harmony/{session,start} host/usr/local/bin/
sudo unshare --mount --propagation private bash -ec '
  mount -t proc proc host/proc
  mount --bind /sys host/sys
  mount --bind /dev host/dev
  chroot host /bin/bash -se -- "$1"
' _ "$version" <<'ROOT'
groupadd -f kvm
useradd -m -U -G kvm,video,audio sadique
depmod "$1"
plymouth-set-default-theme sadique
echo 'COMPRESS=zstd' > /etc/initramfs-tools/conf.d/compression
printf '%s\n' i915 squashfs overlay loop isofs sr_mod usb_storage uas xhci_pci > /etc/initramfs-tools/modules
mkinitramfs -o /boot/live-initrd "$1"
apt-get clean
: > /etc/machine-id
systemctl mask getty@tty1.service
ROOT
sudo cp host/boot/live-initrd bundle/initrd.img
sudo cp parts/vmlinuz bundle/vmlinuz
cat <<'UNIT' | sudo tee host/etc/systemd/system/sadique.service
[Unit]
Description=SadiqueOS OpenHarmony session
After=systemd-user-sessions.service systemd-udev-trigger.service
Conflicts=getty@tty1.service
[Service]
ExecStart=/usr/local/bin/start
StandardInput=tty-force
StandardOutput=journal+console
StandardError=journal+console
TTYPath=/dev/tty1
WorkingDirectory=/home/sadique
Environment=USER=sadique LOGNAME=sadique
[Install]
WantedBy=multi-user.target
UNIT
sudo chroot host systemctl enable sadique.service
sudo mksquashfs host bundle/filesystem.squashfs -noappend -comp zstd -no-progress -e boot var/lib/apt/lists
(cd bundle && sha256sum initrd.img vmlinuz filesystem.squashfs > host.sha256)
