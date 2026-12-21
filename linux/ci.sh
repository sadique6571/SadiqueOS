#!/bin/bash
set -euo pipefail
root=$(mktemp -d)
tar -xpf work/sadique-stage1.tar.gz -C "$root"
mv "$root/etc/resolv.conf" "$root/etc/resolv.conf.orig"
cp -L /etc/resolv.conf "$root/etc/resolv.conf"
install -m755 linux/session "$root/usr/local/bin/sadique-session"
install -m755 linux/shell.py "$root/usr/local/bin/sadique-shell"
cp design/linux/assets/*.svg "$root/usr/local/share/sadique/"
convert -background none design/linux/assets/logo.svg -resize 32x32 "$root/usr/local/share/sadique/note-icon.png"
mount --bind /dev "$root/dev"
trap 'umount "$root/proc" || true; umount "$root/dev"' EXIT
mount -t proc proc "$root/proc"
mount --bind /sys "$root/sys"
trap 'umount "$root/sys"; umount "$root/proc"; umount "$root/dev"' EXIT
printf '#!/bin/sh\nexit 101\n' > "$root/usr/sbin/policy-rc.d"
chmod +x "$root/usr/sbin/policy-rc.d"
mkdir -p "$root/tmp/test/design/linux"
cp linux/{test_editor,notepad}.py "$root/tmp/test/"
chroot "$root" /bin/bash -e <<'TARGET'
export DEBIAN_FRONTEND=noninteractive
apt-get -o Acquire::Retries=3 update
apt-get install -y --no-install-recommends python3-gi gir1.2-gtk-3.0 fonts-dejavu-core adwaita-icon-theme openbox xserver-xorg-core xserver-xorg-input-libinput xinit xauth dbus-x11 feh xvfb
apt-get install -y --no-install-recommends librsvg2-common pcmanfm xterm xinput lightdm lightdm-gtk-greeter libgl1-mesa-dri systemd-sysv dbus-user-session linux-image-generic casper initramfs-tools sudo
mkdir -p /etc/lightdm/lightdm.conf.d /usr/share/xsessions
printf '[Desktop Entry]\nName=SadiqueOS\nExec=/usr/local/bin/sadique-session\nType=Application\n' > /usr/share/xsessions/sadique.desktop
printf '[Seat:*]\nautologin-user=sadique\nautologin-session=sadique\nuser-session=sadique\n' > /etc/lightdm/lightdm.conf.d/99-sadique.conf
systemctl enable lightdm || test -e /etc/systemd/system/display-manager.service
update-initramfs -u -k all
cd /tmp/test
python3 -m py_compile /usr/local/bin/sadique-shell
GDK_BACKEND=x11 GDK_GL=disable xvfb-run -a python3 test_editor.py
apt-get purge -y xvfb
apt-get clean
TARGET
cp "$root/tmp/test/design/linux/notepad.png" work/notepad.png
chroot "$root" dpkg-query -W > work/packages.txt
rm "$root/usr/sbin/policy-rc.d"
mv -Tf "$root/etc/resolv.conf.orig" "$root/etc/resolv.conf"
umount "$root/sys"
umount "$root/proc"
umount "$root/dev"
trap - EXIT
bash linux/iso.sh "$root"


