#!/bin/bash
set -euo pipefail
sudo apt-get update -qq
sudo apt-get install -y debootstrap squashfs-tools debian-archive-keyring
mkdir -p bundle
bash ci/parts.sh kernel
sudo debootstrap --keyring=/usr/share/keyrings/debian-archive-keyring.gpg --variant=minbase --include=systemd-sysv,ca-certificates,udev,kmod,live-boot,initramfs-tools,busybox,plymouth,plymouth-themes,xserver-xorg-core,xserver-xorg-input-libinput,xserver-xorg-video-fbdev,xinit,xauth,xkb-data,qemu-system-x86,qemu-system-gui,libgl1-mesa-dri,fonts-dejavu-core,dbus-x11,adwaita-icon-theme,util-linux,zstd bookworm host https://deb.debian.org/debian
sudo mkdir -p host/lib/modules
sudo cp -aL kernel/lib/modules/. host/lib/modules/
sudo cp kernel/boot/config-* kernel/boot/vmlinuz-* host/boot/
version=$(basename kernel/boot/vmlinuz-*)
version=${version#vmlinuz-}
bash harmony/font.sh
sudo install -Dm644 NotoNastaliqUrdu.ttf host/usr/local/share/fonts/NotoNastaliqUrdu.ttf
sudo install -Dm644 OFL.txt host/usr/share/doc/sadique/OFL.txt
sudo install -Dm644 harmony/ai-language.txt host/etc/sadique/ai-language.txt
sudo install -Dm644 harmony/profile.xcu host/etc/skel/.config/libreoffice/4/user/registrymodifications.xcu
bash harmony/visual/render.sh
theme=host/usr/share/plymouth/themes/sadique
sudo install -d "$theme"
sudo install -m644 harmony/visual/sadique.* visual/splash.png visual/w*.png "$theme/"
sudo install -d host/opt/oniro
sudo install -Dm644 visual/desktop.png host/usr/share/sadique/desktop.png
sudo install -d host/usr/local/bin
sudo install -m755 harmony/{session,start,office,desktop} host/usr/local/bin/
sudo unshare --mount --propagation private bash -ec '
  mount -t proc proc host/proc
  mount --bind /sys host/sys
  mount --bind /dev host/dev
  chroot host /bin/bash -se -- "$1"
' _ "$version" <<'ROOT'
export DEBIAN_FRONTEND=noninteractive
printf '#!/bin/sh\nexit 101\n' >/usr/sbin/policy-rc.d
chmod 755 /usr/sbin/policy-rc.d
echo "deb https://deb.debian.org/debian bookworm main" >/etc/apt/sources.list
apt-get -o Acquire::Retries=3 update
apt-get -o Acquire::Retries=3 install -y --no-install-recommends locales tzdata openbox zenity x11-xkb-utils x11-xserver-utils libreoffice-writer libreoffice-calc libreoffice-gtk3 fontconfig python3-gi gir1.2-gtk-3.0 wmctrl xterm
rm /usr/sbin/policy-rc.d
echo 'en_US.UTF-8 UTF-8' > /etc/locale.gen
if grep -q '^en_PK.UTF-8 ' /usr/share/i18n/SUPPORTED; then
  echo 'en_PK.UTF-8 UTF-8' >> /etc/locale.gen
fi
locale-gen
ln -snf /usr/share/zoneinfo/Asia/Karachi /etc/localtime
echo Asia/Karachi > /etc/timezone
fc-cache -f
echo 'LANG=en_US.UTF-8' > /etc/default/locale
echo 'XKBLAYOUT="us"' > /etc/default/keyboard
echo 'KEYMAP=us' > /etc/vconsole.conf
mkdir -p /etc/network /etc/X11/xorg.conf.d
cat >/etc/X11/xorg.conf.d/00-keyboard.conf <<'XKB'
Section "InputClass"
 Identifier "SadiqueOS US"
 MatchIsKeyboard "on"
 Option "XkbLayout" "us"
EndSection
XKB
find /usr/share/locale -mindepth 1 -maxdepth 1 -type d ! -name en ! -name en_US ! -name en_PK -exec rm -rf -- {} +
groupadd -f kvm
useradd -m -U -G kvm,video,audio sadique
depmod "$1"
plymouth-set-default-theme sadique
echo 'COMPRESS=zstd' > /etc/initramfs-tools/conf.d/compression
printf '%s\n' bochs virtio_gpu i915 squashfs overlay loop isofs sr_mod usb_storage uas xhci_pci > /etc/initramfs-tools/modules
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
StandardOutput=journal
StandardError=journal
TTYPath=/dev/tty1
WorkingDirectory=/home/sadique
Environment=USER=sadique LOGNAME=sadique TZ=Asia/Karachi LANG=en_US.UTF-8
SuccessAction=poweroff
[Install]
WantedBy=multi-user.target
UNIT
sudo chroot host systemctl enable sadique.service
sudo mksquashfs host bundle/filesystem.squashfs -noappend -comp zstd -Xcompression-level 6 -no-progress -e boot var/lib/apt/lists
(cd bundle && sha256sum initrd.img vmlinuz filesystem.squashfs > host.sha256)
