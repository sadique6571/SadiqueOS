#!/bin/bash
set -euo pipefail
test -s disc/desktop.qcow2
test ! -e host
# Trixie needs the current Debian archive keyring. Ubuntu 24.04 may ship an older one.
key=/usr/share/keyrings/debian-archive-keyring.gpg
sudo debootstrap --keyring="$key" --variant=minbase --include=ca-certificates,systemd-sysv,udev,kmod trixie host https://deb.debian.org/debian /usr/share/debootstrap/scripts/sid
sudo install -Dm755 compat/start host/usr/local/bin/compat-start
sudo install -Dm755 compat/session host/usr/local/bin/compat-session
sudo install -Dm755 compat/panel.py host/usr/local/bin/compat-panel
sudo install -Dm755 compat/guest host/usr/local/bin/compat-guest
sudo install -Dm644 compat/desktop.service host/etc/systemd/system/sadique.service
bash harmony/visual/render.sh
sudo install -Dm644 visual/desktop.png host/usr/share/sadique/desktop.png
mkdir -p disc/live disc/boot/grub proof
sudo unshare --mount --propagation private bash -ec '
  mount -t proc proc host/proc
  mount --bind /sys host/sys
  mount --bind /dev host/dev
  chroot host /bin/bash -se
' <<'ROOT'
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
printf '#!/bin/sh\nexit 101\n' >/usr/sbin/policy-rc.d
chmod 755 /usr/sbin/policy-rc.d
echo 'deb https://deb.debian.org/debian trixie main non-free-firmware' >/etc/apt/sources.list
echo 'deb https://deb.debian.org/debian-security trixie-security main non-free-firmware' >>/etc/apt/sources.list
apt-get -o Acquire::Retries=4 update
apt-get -o Acquire::Retries=4 install -y --no-install-recommends \
 linux-image-amd64 live-boot initramfs-tools busybox zstd firmware-linux-free \
 firmware-iwlwifi firmware-realtek firmware-atheros firmware-brcm80211 firmware-mediatek \
 firmware-amd-graphics firmware-intel-graphics firmware-misc-nonfree firmware-sof-signed \
 xserver-xorg-core xserver-xorg-input-libinput xserver-xorg-video-fbdev xserver-xorg-video-vesa \
 xinit xauth x11-utils x11-xserver-utils xkb-data openbox dbus-x11 fonts-dejavu-core libgl1-mesa-dri \
 qemu-system-x86 qemu-system-gui ovmf pulseaudio pulseaudio-module-bluetooth alsa-utils pavucontrol \
 network-manager wpasupplicant bluez blueman pciutils usbutils rfkill xterm \
 python3-gi gir1.2-gtk-3.0 adwaita-icon-theme polkitd tzdata
rm /usr/sbin/policy-rc.d
echo sadique-live >/etc/hostname
echo "127.0.1.1 sadique-live" >>/etc/hosts
ln -snf /usr/share/zoneinfo/Asia/Karachi /etc/localtime
echo Asia/Karachi >/etc/timezone
for g in kvm bluetooth netdev; do groupadd -f "$g"; done
useradd -m -U -G kvm,video,audio,bluetooth,netdev sadique
mkdir -p /etc/polkit-1/rules.d
cat >/etc/polkit-1/rules.d/50-sadique-live.rules <<'RULE'
polkit.addRule(function(action, subject) {
  if (subject.user === "sadique" && ["org.freedesktop.NetworkManager.network-control",
      "org.freedesktop.NetworkManager.enable-disable-wifi",
      "org.freedesktop.NetworkManager.settings.modify.system"].indexOf(action.id) !== -1)
    return polkit.Result.YES;
});
RULE
systemctl enable sadique.service NetworkManager.service bluetooth.service
systemctl mask getty@tty1.service
version=$(basename /lib/modules/*)
for driver in i915 amdgpu nouveau e1000e r8169 iwlwifi ath9k btusb snd_hda_intel xhci_pci nvme ahci virtio_gpu; do
  modinfo -k "$version" -F filename "$driver"
done
test -s /usr/share/OVMF/OVMF_CODE_4M.fd
test -s /usr/share/OVMF/OVMF_VARS_4M.fd
echo MODULES=most >/etc/initramfs-tools/conf.d/sadique
echo COMPRESS=zstd >>/etc/initramfs-tools/conf.d/sadique
printf '%s\n' squashfs overlay loop isofs sr_mod usb_storage uas xhci_pci ehci_pci > /etc/initramfs-tools/modules
update-initramfs -u -k "$version"
apt-get clean
: >/etc/machine-id
ROOT
sudo cp host/boot/vmlinuz-* disc/live/vmlinuz
sudo cp host/boot/initrd.img-* disc/live/initrd.img
sudo chroot host dpkg-query -W > disc/packages.txt
cp disc/packages.txt proof/
cp compat/README.md disc/
sudo mksquashfs host disc/live/filesystem.squashfs -noappend -comp zstd -Xcompression-level 5 -no-progress -e boot var/lib/apt/lists
cp compat/grub.cfg disc/boot/grub/
grub-mkrescue --locales="" -o SadiqueOS-Compatibility.iso disc
sha256sum SadiqueOS-Compatibility.iso > SHA256SUMS
