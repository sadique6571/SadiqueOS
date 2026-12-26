#!/bin/bash
set -euo pipefail
root=$(mktemp -d)
tar -xpf work/sadique-stage1.tar.gz -C "$root"
chmod 755 "$root"
mv "$root/etc/resolv.conf" "$root/etc/resolv.conf.orig"
cp -L /etc/resolv.conf "$root/etc/resolv.conf"
install -m755 linux/office.py "$root/usr/local/bin/sadique-office"
install -m755 linux/video.py "$root/usr/local/bin/sadique-player"
install -m755 linux/viewer.py "$root/usr/local/bin/sadique-viewer"
install -m755 linux/files.py "$root/usr/local/bin/sadique-files"
install -m755 linux/browser.py "$root/usr/local/bin/sadique-browser"
install -m755 linux/terminal.py "$root/usr/local/bin/sadique-terminal"
install -Dm644 linux/terminal.desktop "$root/usr/local/share/applications/sadique-terminal.desktop"
install -m755 linux/session "$root/usr/local/bin/sadique-session"
install -m755 linux/effects.sh "$root/usr/local/bin/sadique-effects"
install -m755 linux/display-setup.sh "$root/usr/local/bin/sadique-display-setup"
install -Dm644 linux/picom.conf "$root/usr/local/share/sadique/picom.conf"
install -m755 linux/shell.py "$root/usr/local/bin/sadique-shell"
cp -r design/linux/assets/nasa "$root/usr/local/share/sadique/"
# NASA HMI sun is stored base64 (text) in the repo; decode over the old frame.
base64 -d design/linux/assets/nasa/sun.jpg.b64 > "$root/usr/local/share/sadique/nasa/sun.jpg"
rm -f "$root/usr/local/share/sadique/nasa/sun.jpg.b64"
cp linux/*.svg "$root/usr/local/share/sadique/"
cp design/linux/assets/*.svg "$root/usr/local/share/sadique/"
cp design/linux/assets/COLLOID-*.txt design/linux/assets/PAPIRUS-*.txt "$root/usr/local/share/sadique/"
convert -background none design/linux/assets/logo.svg -resize 32x32 "$root/usr/local/share/sadique/note-icon.png"
share="$root/usr/local/share/sadique"
install -m644 linux/{midnight,disks,partitions,system_tools}.py "$root/usr/local/bin/"
install -m755 linux/snapshot.py "$root/usr/local/bin/sadique-snapshot"
install -m755 linux/center.py "$root/usr/local/bin/sadique-center"
install -m755 linux/greeter.py "$root/usr/local/bin/sadique-greeter"
install -m755 linux/installer.py "$root/usr/local/bin/sadique-installer"
install -Dm755 linux/deploy.py "$root/usr/local/sbin/sadique-deploy"
install -Dm700 linux/copy-system.sh "$root/usr/local/sbin/sadique-copy"
install -m644 linux/account.py "$root/usr/local/bin/account.py"
install -Dm755 linux/pam-pin.py "$root/usr/local/sbin/sadique-pam-pin"
install -Dm644 linux/greeter.conf "$root/etc/lightdm/lightdm-gtk-greeter.conf.d/90-midnight.conf"
install -Dm644 linux/gtk-theme.css "$root/usr/share/themes/Midnight/gtk-3.0/gtk.css"
install -Dm644 linux/gtk-theme.css "$share/gtk-theme.css"
install -Dm644 linux/openbox-theme/themerc "$root/usr/share/themes/Midnight/openbox-3/themerc"
install -Dm644 linux/openbox-theme/themerc "$share/openbox-themerc"
install -Dm644 linux/greeter.css "$share/greeter.css"
cp linux/{theme-setup.sh,splash.script} "$share/"
cmp design/linux/assets/logo.svg "$share/logo.svg"
cp linux/start.html "$share/"
cp linux/crystal.jpg linux/creative.jpg "$share/"
cp linux/hunza.jpg "$root/tmp/hunza.jpg"
ffmpeg -loglevel error -y -loop 1 -framerate 12 -i linux/hunza.jpg -vf 'scale=960:540:force_original_aspect_ratio=increase,crop=960:540' -t 20 -c:v libx264 -pix_fmt yuv420p -threads 2 "$root/tmp/sample.mp4" 
bash linux/surfaces.sh "$share"
convert "$share/wall.jpg" -fill "#570a97" -colorize 35% "$share/violet.jpg"
rsvg-convert -w 480 -h 480 "$share/logo.svg" -o "$share/mark.png"
bash linux/boot-art.sh "$share"
mount --bind /dev "$root/dev"
trap 'umount "$root/proc" || true; umount "$root/dev"' EXIT
mount -t proc proc "$root/proc"
mount --bind /sys "$root/sys"
trap 'umount "$root/sys"; umount "$root/proc"; umount "$root/dev"' EXIT
printf '#!/bin/sh\nexit 101\n' > "$root/usr/sbin/policy-rc.d"
chmod +x "$root/usr/sbin/policy-rc.d"
# The chroot is a throwaway build tree: skipping dpkg's per-file fsync
# (force-unsafe-io) cuts a large slice of package install time and
# changes nothing in the finished image. Removed again before the ISO
# is packed so the shipped system keeps dpkg's safe default.
mkdir -p "$root/etc/dpkg/dpkg.cfg.d"
printf 'force-unsafe-io\n' > "$root/etc/dpkg/dpkg.cfg.d/90-sadique-ci"
# Seed the chroot apt archive from the workflow cache when present, so
# unchanged packages are not downloaded again. apt still verifies every
# .deb hash against the fresh package lists; a stale cached version is
# simply ignored and the current one downloaded.
mkdir -p "$root/var/cache/apt/archives/partial" .cache/chroot-apt
cp .cache/chroot-apt/*.deb "$root/var/cache/apt/archives/" 2>/dev/null || true
echo "ci: chroot apt cache seeded with $(ls .cache/chroot-apt/*.deb 2>/dev/null | wc -l) debs at ${SECONDS}s"
mkdir -p "$root/tmp/test/design/linux"
cp linux/{test_editor,notepad,app_test,test_system_tools,snapshot,system_tools}.py "$root/tmp/test/"
# Preserve completed app captures for investigating a later failing test,
# and harvest downloaded .debs into the workflow cache even when a test
# fails, so the always() cache-save step still saves the new packages.
trap 'cp "$root"/tmp/test/*-test.png work/ 2>/dev/null || :; mkdir -p .cache/chroot-apt; cp "$root"/var/cache/apt/archives/*.deb .cache/chroot-apt/ 2>/dev/null || :; umount "$root/sys"; umount "$root/proc"; umount "$root/dev"' EXIT
chroot "$root" /bin/bash -e <<'TARGET'
export DEBIAN_FRONTEND=noninteractive
apt-get -o Acquire::Retries=3 update
# One install transaction instead of five: one dependency resolution and
# one download queue for the whole package set.
# NOTE: ONLYOFFICE DesktopEditors heavy hai (sainkadon MB), image mein nahi dala; AbiWord halka engine hai.
apt-get install -y --no-install-recommends python3-gi gir1.2-gtk-3.0 fonts-dejavu-core adwaita-icon-theme hicolor-icon-theme appstream openbox picom mesa-utils xserver-xorg-core xserver-xorg-input-libinput xinit xauth dbus-x11 feh xvfb librsvg2-common xterm xinput lightdm lightdm-gtk-greeter libgl1-mesa-dri systemd-sysv dbus-user-session linux-image-generic casper initramfs-tools sudo console-setup keyboard-configuration systemd-resolved ca-certificates tzdata x11-xserver-utils xsettingsd fonts-lato alsa-utils rfkill libglib2.0-bin python3-gi-cairo python3-pil fonts-liberation python3-docx python3-openpyxl mupdf gir1.2-webkit2-4.1 mpv abiword hunspell-en-us zstd grub2-common grub-pc-bin grub-efi-amd64-bin os-prober dosfstools gdisk parted squashfs-tools e2fsprogs util-linux plymouth plymouth-themes network-manager iproute2 procps x11-xkb-utils xkbset bluez accountsservice ntfs-3g efibootmgr exfatprogs btrfs-progs xfsprogs fatresize gir1.2-lightdm-1 gir1.2-poppler-0.18 ffmpeg cups cups-client cups-filters cups-browsed avahi-daemon printer-driver-cups-pdf printer-driver-gutenprint printer-driver-hpcups printer-driver-escpr printer-driver-brlaser printer-driver-foo2zjs printer-driver-splix fonts-noto-core cryptsetup cryptsetup-initramfs ufw fwupd onboard
echo "ci: packages installed"
python3 - <<'VERIFY'
import gi
gi.require_version('LightDM','1')
from gi.repository import LightDM
g=LightDM.Greeter
assert hasattr(g,'connect_to_daemon_sync') or hasattr(g,'connect_sync')
assert all(hasattr(g,f) for f in ('respond','authenticate','get_is_authenticated','start_session_sync'))
VERIFY
printf '[Desktop Entry]\nName=SadiqueOS\nExec=/usr/local/bin/sadique-greeter\nType=Application\n' > /usr/share/xgreeters/sadique-greeter.desktop
if apt-cache show arandr >/dev/null 2>&1; then apt-get install -y --no-install-recommends arandr; fi
bash /usr/local/share/sadique/theme-setup.sh
mkdir -p /etc/fonts/conf.d /etc/cups /var/spool/cups-pdf/ANONYMOUS
cat > /etc/fonts/conf.d/65-sadique-urdu.conf <<'FONTCONF'
<?xml version="1.0"?>
<!DOCTYPE fontconfig SYSTEM "fonts.dtd">
<fontconfig>
  <match target="pattern"><test name="lang" compare="contains"><string>ur</string></test>
    <edit name="family" mode="prepend" binding="strong"><string>Noto Nastaliq Urdu</string></edit></match>
  <alias><family>sans-serif</family><prefer><family>Lato</family><family>Noto Nastaliq Urdu</family></prefer></alias>
</fontconfig>
FONTCONF
# Print as PDF: cups-pdf backend, files land in ~/PDF (see cups-pdf.conf)
if [ -f /etc/cups/cups-pdf.conf ]; then
  sed -i 's|^#\?Out .*|Out ${HOME}/PDF|; s|^#\?AnonDirName .*|AnonDirName /var/spool/cups-pdf/ANONYMOUS|' /etc/cups/cups-pdf.conf
fi
systemctl enable cups cups-browsed avahi-daemon 2>/dev/null || true
mkdir -p /var/crash /etc/xdg/autostart /etc/systemd/network
chmod 1777 /var/crash
# Skip only live hooks for optional services absent in this image.
hooks=/usr/share/initramfs-tools/scripts/casper-bottom
# Only installed sessions may activate an explicitly chosen swap area.
# Keep the live source disk idle for the partitioner and installer.
for swap_hook in "$hooks"/*swap*; do
    if [ -f "$swap_hook" ]; then mv "$swap_hook" /var/tmp/; fi
done
grep -nE 'swap(on|off)|[[:space:]]swap[[:space:]]' "$hooks"/* || :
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
systemctl enable NetworkManager systemd-resolved
mkdir -p /etc/lightdm/lightdm.conf.d /usr/share/xsessions
printf '[Desktop Entry]\nName=SadiqueOS\nExec=/usr/local/bin/sadique-session\nType=Application\n' > /usr/share/xsessions/sadique.desktop
printf '[Seat:*]\nautologin-user=sadique\nautologin-session=sadique\nuser-session=sadique\ndisplay-setup-script=/usr/local/bin/sadique-display-setup\n' > /etc/lightdm/lightdm.conf.d/99-sadique.conf
systemctl enable lightdm || test -e /etc/systemd/system/display-manager.service
printf 'sadique ALL=(root) NOPASSWD: /usr/local/sbin/sadique-deploy ""\n' > /etc/sudoers.d/sadique-live
chmod 440 /etc/sudoers.d/sadique-live
visudo -cf /etc/sudoers.d/sadique-live
echo 'COMPRESS=zstd' > /etc/initramfs-tools/conf.d/sadique
echo 'COMPRESSLEVEL=2' >> /etc/initramfs-tools/conf.d/sadique
update-initramfs -u -k all
echo "ci: live initramfs done, app tests starting"
export PYTHONPATH=/usr/local/bin
cd /tmp/test
python3 -m py_compile /usr/local/bin/system_tools.py /usr/local/bin/sadique-snapshot /usr/local/bin/sadique-installer /usr/local/bin/sadique-center /usr/local/bin/sadique-greeter /usr/local/bin/sadique-office /usr/local/bin/sadique-player /usr/local/bin/sadique-shell /usr/local/bin/sadique-files /usr/local/bin/sadique-browser /usr/local/bin/sadique-terminal /usr/local/bin/account.py /usr/local/sbin/sadique-deploy /usr/local/sbin/sadique-pam-pin
python3 test_system_tools.py
GDK_BACKEND=x11 GDK_GL=disable xvfb-run -a python3 test_editor.py
for app in writer sheets shell files installer center viewer player browser; do
    GDK_BACKEND=x11 GDK_GL=disable timeout 75 xvfb-run -a -s '-screen 0 1920x1080x24' python3 app_test.py "$app"
done
for app in writer sheets shell files installer center viewer player; do
    GDK_BACKEND=x11 GDK_GL=disable timeout 75 xvfb-run -a -s '-screen 0 1366x768x24' python3 app_test.py "$app" compact
done
# Exact design-reference captures for the priority surfaces.
for app in writer sheets shell files installer center browser; do
    GDK_BACKEND=x11 GDK_GL=disable timeout 75 xvfb-run -a -s '-screen 0 1672x941x24' python3 app_test.py "$app"
done
# Larger-display captures catch capped scaling and raster-icon softness.
for app in writer sheets shell installer center; do
    GDK_BACKEND=x11 GDK_GL=disable timeout 75 xvfb-run -a -s '-screen 0 2560x1440x24' python3 app_test.py "$app"
done
# Every resolution offered by the user's Windows display panel, from the
# 800x600 fallback through 1680x1050.  Compact assertions run at and below
# 1366x768; larger modes use the normal functional assertions.
for resolution in 800x600 1024x768 1280x720 1280x1024; do
  for app in writer sheets shell files installer center viewer player; do
    GDK_BACKEND=x11 GDK_GL=disable timeout 75 xvfb-run -a -s "-screen 0 ${resolution}x24" python3 app_test.py "$app" compact
  done
done
for resolution in 1440x900 1680x1050; do
  for app in writer sheets shell files installer center viewer player; do
    GDK_BACKEND=x11 GDK_GL=disable timeout 75 xvfb-run -a -s "-screen 0 ${resolution}x24" python3 app_test.py "$app"
  done
done
rm -f /tmp/hunza.jpg /tmp/sample.mp4
echo "ci: app tests done"
apt-get purge -y xvfb
# Build the disk initrd once, with the same generic kernel and no live hooks.
kernel=$(ls /lib/modules | sort -V | tail -1)
mkdir -p /tmp/live-hooks
for component in hooks/casper scripts/casper; do
    if [[ -f /usr/share/initramfs-tools/$component ]]; then
        mv "/usr/share/initramfs-tools/$component" "/tmp/live-hooks/${component%/*}"
    fi
done
printf '%s\n' "$kernel" > /tmp/installed-kernel
mkinitramfs -o /tmp/installed-initrd "$kernel"
lsinitramfs /tmp/installed-initrd > /tmp/installed-files
! grep -qx 'scripts/casper' /tmp/installed-files || exit 1
for component in hooks/casper scripts/casper; do
    if [[ -f /tmp/live-hooks/${component%/*} ]]; then
        mv "/tmp/live-hooks/${component%/*}" "/usr/share/initramfs-tools/$component"
    fi
done
# No apt-get clean here: the downloaded .debs are harvested into the
# workflow cache below, then removed from the tree before packing.
echo "ci: chroot done"
TARGET
echo "ci: chroot finished at ${SECONDS}s, harvesting apt cache"
mkdir -p .cache/chroot-apt
mv "$root"/var/cache/apt/archives/*.deb .cache/chroot-apt/ 2>/dev/null || true
rm -f "$root"/var/cache/apt/archives/*.deb
rm -rf "$root"/var/cache/apt/archives/partial
mkdir -p "$root/var/cache/apt/archives/partial"
echo "ci: apt cache now holds $(ls .cache/chroot-apt/*.deb 2>/dev/null | wc -l) debs"
cp "$root"/tmp/test/*-test.png work/
cp "$root/tmp/test/design/linux/notepad.png" work/notepad.png
chroot "$root" dpkg-query -W > work/packages.txt
rm "$root/usr/sbin/policy-rc.d" "$root/etc/dpkg/dpkg.cfg.d/90-sadique-ci"
mv -Tf "$root/etc/resolv.conf.orig" "$root/etc/resolv.conf"
ln -sfn /run/systemd/resolve/stub-resolv.conf "$root/etc/resolv.conf"
umount "$root/sys"
umount "$root/proc"
umount "$root/dev"
trap - EXIT
echo "ci: packing ISO at ${SECONDS}s"
bash linux/iso.sh "$root"
echo "ci: ISO packed at ${SECONDS}s"
