#!/bin/bash
set -euo pipefail
root=$(mktemp -d)
tar -xpf work/sadique-stage1.tar.gz -C "$root"
mv "$root/etc/resolv.conf" "$root/etc/resolv.conf.orig"
cp -L /etc/resolv.conf "$root/etc/resolv.conf"
mount --bind /dev "$root/dev"
trap 'umount "$root/proc" || true; umount "$root/dev"' EXIT
mount -t proc proc "$root/proc"
printf '#!/bin/sh\nexit 101\n' > "$root/usr/sbin/policy-rc.d"
chmod +x "$root/usr/sbin/policy-rc.d"
mkdir -p "$root/tmp/test/design/linux"
cp linux/{test_editor,notepad}.py "$root/tmp/test/"
chroot "$root" /bin/bash -e <<'TARGET'
export DEBIAN_FRONTEND=noninteractive
apt-get -o Acquire::Retries=3 update
apt-get install -y --no-install-recommends python3-gi gir1.2-gtk-3.0 fonts-dejavu-core adwaita-icon-theme openbox xserver-xorg-core xserver-xorg-input-libinput xinit xauth dbus-x11 feh xvfb
cd /tmp/test
GDK_BACKEND=x11 GDK_GL=disable xvfb-run -a python3 test_editor.py
apt-get purge -y xvfb
apt-get clean
TARGET
cp "$root/tmp/test/design/linux/notepad.png" work/notepad.png
chroot "$root" dpkg-query -W > work/packages.txt
rm "$root/usr/sbin/policy-rc.d"
mv -Tf "$root/etc/resolv.conf.orig" "$root/etc/resolv.conf"
umount "$root/proc"
umount "$root/dev"
trap - EXIT
tar -C "$root" --exclude='./tmp/test' --exclude='./var/lib/apt/lists/*' -cf - . | gzip -1 > work/SadiqueOS.tar.gz
cd work
sha256sum SadiqueOS.tar.gz > SHA256SUMS
du -h SadiqueOS.tar.gz
