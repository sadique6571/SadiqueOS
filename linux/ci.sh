#!/bin/bash
set -euo pipefail
root=$(mktemp -d)
tar -xpf work/sadique-stage1.tar.gz -C "$root"
mv "$root/etc/resolv.conf" "$root/etc/resolv.conf.orig"
cp -L /etc/resolv.conf "$root/etc/resolv.conf"
install -m755 linux/office.py "$root/usr/local/bin/sadique-office"
install -m755 linux/video.py "$root/usr/local/bin/sadique-video"
install -m755 linux/files.py "$root/usr/local/bin/sadique-files"
install -m755 linux/session "$root/usr/local/bin/sadique-session"
install -m755 linux/shell.py "$root/usr/local/bin/sadique-shell"
cp -r design/linux/assets/nasa "$root/usr/local/share/sadique/"
cp linux/*.svg "$root/usr/local/share/sadique/"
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
cp linux/{test_editor,notepad,app_test}.py "$root/tmp/test/"
chroot "$root" /bin/bash -e <<'TARGET'
export DEBIAN_FRONTEND=noninteractive
apt-get -o Acquire::Retries=3 update
apt-get install -y --no-install-recommends python3-gi gir1.2-gtk-3.0 fonts-dejavu-core adwaita-icon-theme openbox xserver-xorg-core xserver-xorg-input-libinput xinit xauth dbus-x11 feh xvfb
apt-get install -y --no-install-recommends librsvg2-common xterm xinput lightdm lightdm-gtk-greeter libgl1-mesa-dri systemd-sysv dbus-user-session linux-image-generic casper initramfs-tools sudo
apt-get install -y --no-install-recommends console-setup keyboard-configuration systemd-resolved ca-certificates tzdata x11-xserver-utils fonts-lato alsa-utils rfkill libglib2.0-bin python3-gi-cairo python3-pil fonts-liberation python3-docx python3-openpyxl mupdf netsurf-gtk mpv
mkdir -p /var/crash /etc/xdg/autostart /etc/systemd/network
chmod 1777 /var/crash
# Skip only live hooks for optional services absent in this image.
hooks=/usr/share/initramfs-tools/scripts/casper-bottom
for pair in 31disable_update_notifier:update-notifier-common 53disable_unattended_upgrades:unattended-upgrades 52gnome_initial_setup:gnome-initial-setup 59disable_mozc_autosetup:mozc-server; do
    if ! dpkg-query -W "${pair#*:}" >/dev/null 2>&1; then
        mv "$hooks/${pair%:*}" "/var/tmp/${pair%:*}.unused"
    fi
done
if [ ! -f /etc/default/apport ] && [ -f "$hooks/33enable_apport_crashes" ]; then
    mv "$hooks/33enable_apport_crashes" /var/tmp/33enable_apport_crashes.unused
fi
command -v glib-compile-schemas
ln -sf /usr/share/zoneinfo/Asia/Karachi /etc/localtime
echo Asia/Karachi > /etc/timezone
printf '[Match]\nName=en* eth*\n[Network]\nDHCP=yes\n' > /etc/systemd/network/20-wired.network
systemctl enable systemd-networkd systemd-resolved
mkdir -p /etc/lightdm/lightdm.conf.d /usr/share/xsessions
printf '[Desktop Entry]\nName=SadiqueOS\nExec=/usr/local/bin/sadique-session\nType=Application\n' > /usr/share/xsessions/sadique.desktop
printf '[Seat:*]\nautologin-user=sadique\nautologin-session=sadique\nuser-session=sadique\n' > /etc/lightdm/lightdm.conf.d/99-sadique.conf
systemctl enable lightdm || test -e /etc/systemd/system/display-manager.service
update-initramfs -u -k all
cd /tmp/test
python3 -m py_compile /usr/local/bin/sadique-office /usr/local/bin/sadique-video /usr/local/bin/sadique-shell /usr/local/bin/sadique-files
GDK_BACKEND=x11 GDK_GL=disable xvfb-run -a python3 test_editor.py
for app in shell writer sheets video files; do
    GDK_BACKEND=x11 GDK_GL=disable xvfb-run -a -s '-screen 0 1920x1080x24' python3 app_test.py "$app"
done
apt-get purge -y xvfb
apt-get clean
TARGET
cp "$root"/tmp/test/*-test.png work/
cp "$root/tmp/test/design/linux/notepad.png" work/notepad.png
chroot "$root" dpkg-query -W > work/packages.txt
rm "$root/usr/sbin/policy-rc.d"
mv -Tf "$root/etc/resolv.conf.orig" "$root/etc/resolv.conf"
ln -sfn /run/systemd/resolve/stub-resolv.conf "$root/etc/resolv.conf"
umount "$root/sys"
umount "$root/proc"
umount "$root/dev"
trap - EXIT
bash linux/iso.sh "$root"
