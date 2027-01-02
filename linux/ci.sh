#!/bin/bash
set -euo pipefail
# Build speed: rootfs cache.
# Packages unpack karna ISO ke liye lazmi hai, lekin har build mein dobara
# nahi. Pehli dafa packages install karke tayyar rootfs ka tar.zst cache
# mein rakh dete hain (workflow actions/cache). Agli builds mein sirf
# cache extract hota hai aur hamari app files oopar lagti hain - apt
# unpack wala sab se bara hissa skip ho jata hai.
# Cache key (workflow): packages.txt + ci.sh + stage.sh ka hash + haftah
# number. Package ya system config badle to key badal jati hai aur cache
# khud invalid ho jata hai; haftah badalne par security updates ke liye
# rootfs fresh banta hai. App files (shell.py waghera) key mein NAHI
# hain, is liye aam app fix par cache hit hota hai.
t0=$SECONDS
mark(){ echo "timing: $1 $((SECONDS-t0))s"; }
# Saari shell scripts ki syntax pehle hi check kar lo: copy-system.sh
# jaisi script ki ghalti warna ISO banne ke baad VM install mein
# nazar aati hai aur poora build zaya hota hai.
for script in linux/*.sh; do bash -n "$script"; done
# Chroot ke baad koi process pal bhar ke liye /dev pakray ho sakta hai
# (build 152: app tests pass, phir umount dev busy exit 32 aur ISO
# packing ruk gayi). Pehle retry karo, phir lazy umount; warning
# hamesha log mein aye taake asal masla chhupe nahi. Lazy bhi fail
# ho to set -e asal error ke saath rok dega.
umount_retry(){
  local m=$1 i
  mountpoint -q "$m" || return 0
  for i in 1 2 3 4 5; do
    if umount "$m" 2>/dev/null; then return 0; fi
    sleep 2
  done
  echo "ci: WARNING $m still busy after 5 retries, lazy umount" >&2
  umount -l "$m"
}
root=$(mktemp -d)
cache_tar=.cache/rootfs/rootfs.tar.zst
mkdir -p work .cache/rootfs .cache/chroot-apt
if [[ -s $cache_tar ]]; then
  echo "ci: rootfs cache HIT - packages unpack skip"
  tar --zstd -xpf "$cache_tar" -C "$root"
else
  echo "ci: rootfs cache MISS - packages install honge, phir cache banega"
  # Khaali cache bhi "hit" ban sakta hai: fail huwa build always() save
  # se khaali .cache/rootfs usi key par rakh deta hai, phir workflow
  # Assemble base (stage.sh) skip kar deta hai aur stage1 tar hota hi
  # nahi (build 228). Stage1 na ho to yahin khud bana lo, taake cache
  # ki haalat jo bhi ho build aage barhay.
  if [[ ! -s work/sadique-stage1.tar.gz ]]; then
    echo "ci: stage1 tar missing - stage.sh chala kar bana raha hoon"
    bash linux/stage.sh
  fi
  tar -xpf work/sadique-stage1.tar.gz -C "$root"
fi
chmod 755 "$root"
# Cache tar kuch directories ko bilkul exclude karta hai (tmp, proc, sys,
# dev, apt archives/lists aur app/theme dirs), is liye cache HIT par woh
# rootfs mein hoti hi nahi. Overlay ka pehla cp "$root/tmp/hunza.jpg" aur
# baad ke mounts in par depend karte hain, is liye extract ke foran baad
# saari excluded directories sahi mode ke saath dobara bana do. Cache MISS
# par yeh pehle se hoti hain; install -d sirf mode durust karta hai.
install -d -m755 "$root"/{proc,sys,dev,var/cache/apt/archives,var/lib/apt/lists,usr/local/bin,usr/local/sbin,usr/local/share/applications,usr/local/share/sadique,usr/share/themes/Midnight,usr/share/plymouth/themes/midnight}
install -d -m1777 "$root/tmp"
install -d -m700 "$root/var/cache/apt/archives/partial" "$root/var/lib/apt/lists/partial"
chown _apt:root "$root/var/cache/apt/archives/partial" "$root/var/lib/apt/lists/partial" 2>/dev/null || true
mark rootfs-ready
mv "$root/etc/resolv.conf" "$root/etc/resolv.conf.orig" 2>/dev/null || true
cp -L /etc/resolv.conf "$root/etc/resolv.conf"
install -m755 linux/office.py "$root/usr/local/bin/sadique-office"
install -m755 linux/video.py "$root/usr/local/bin/sadique-player"
install -m755 linux/viewer.py "$root/usr/local/bin/sadique-viewer"
install -m755 linux/files.py "$root/usr/local/bin/sadique-files"
install -m755 linux/browser.py "$root/usr/local/bin/sadique-browser"
install -m755 linux/terminal.py "$root/usr/local/bin/sadique-terminal"
install -m755 linux/notepad.py "$root/usr/local/bin/sadique-notepad"
install -Dm644 linux/notepad.desktop "$root/usr/local/share/applications/sadique-notepad.desktop"
install -m755 linux/ai.py "$root/usr/local/bin/sadique-ai"
install -Dm644 linux/ai.desktop "$root/usr/local/share/applications/sadique-ai.desktop"
install -Dm644 linux/terminal.desktop "$root/usr/local/share/applications/sadique-terminal.desktop"
install -m755 linux/session "$root/usr/local/bin/sadique-session"
install -m755 linux/effects.sh "$root/usr/local/bin/sadique-effects"
install -m755 linux/display-setup.sh "$root/usr/local/bin/sadique-display-setup"
install -Dm644 linux/picom.conf "$root/usr/local/share/sadique/picom.conf"
install -m755 linux/diag.sh "$root/usr/local/bin/sadique-diag"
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
install -m644 linux/{midnight,theme_window,disks,partitions,system_tools,localai,aibar}.py "$root/usr/local/bin/"
install -m755 linux/snapshot.py "$root/usr/local/bin/sadique-snapshot"
# Alag app update system: helper + sirf public key.  Private key
# repo/ISO mein kabhi nahi hoti; asal key lagne tak update band hai.
install -m755 linux/appfeed.py "$root/usr/local/bin/sadique-appupdate"
install -Dm644 linux/appfeed-pubkey.txt "$root/usr/local/share/sadique/appfeed-pubkey.txt"
install -Dm644 linux/version.txt "$root/usr/local/share/sadique/version.txt"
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

mark overlay-done
mount --bind /dev "$root/dev"
mount -t proc proc "$root/proc"
mount --bind /sys "$root/sys"
mkdir -p "$root/tmp/test/design/linux"
cp linux/{test_editor,notepad,app_test,test_appfeed,test_version,record,appfeed,test_system_tools,test_localai,test_ai_work,test_theme_window,snapshot,system_tools,partitions,aibar,ai,shell,midnight,office,theme_window,localai,browser,files,center,video,installer,disks,greeter}.py "$root/tmp/test/"
cp linux/{session,picom.conf,effects.sh,version.txt,theme.txt} "$root/tmp/test/"
cp linux/appfeed-sign.py "$root/tmp/test/"
cp linux/copy-system.sh "$root/tmp/test/"
mkdir -p "$root/tmp/test/.github/workflows"
cp .github/workflows/*.yml "$root/tmp/test/.github/workflows/"
cp RELEASE-NOTES.md linux/stage.sh linux/iso.sh "$root/tmp/test/"
trap 'cp "$root"/tmp/test/*-test.png work/ 2>/dev/null || :; mkdir -p .cache/chroot-apt; cp "$root"/var/cache/apt/archives/*.deb .cache/chroot-apt/ 2>/dev/null || :; umount "$root/sys" 2>/dev/null || :; umount "$root/proc" 2>/dev/null || :; umount "$root/dev" 2>/dev/null || :' EXIT
if [[ ! -s $cache_tar ]]; then
printf '#!/bin/sh\nexit 101\n' > "$root/usr/sbin/policy-rc.d"
chmod +x "$root/usr/sbin/policy-rc.d"
mkdir -p "$root/etc/dpkg/dpkg.cfg.d"
printf 'force-unsafe-io\n' > "$root/etc/dpkg/dpkg.cfg.d/90-sadique-ci"
mkdir -p "$root/var/cache/apt/archives/partial"
cp .cache/chroot-apt/*.deb "$root/var/cache/apt/archives/" 2>/dev/null || true
echo "ci: chroot apt cache seeded with $(ls .cache/chroot-apt/*.deb 2>/dev/null | wc -l) debs"
# initramfs generation apt triggers par baar baar hoti hai; asal generation
# overlay ke baad aik dafa hogi, is liye install ke dauran divert kar do.
chroot "$root" dpkg-divert --local --rename --add /usr/sbin/update-initramfs >/dev/null
ln -sf /bin/true "$root/usr/sbin/update-initramfs"
pkgs=$(grep -v '^#' linux/packages.txt | tr '\n' ' ')
chroot "$root" /bin/bash -e -c "
export DEBIAN_FRONTEND=noninteractive
apt-get -o Acquire::Retries=3 update
apt-get install -y --no-install-recommends $pkgs
if apt-cache show arandr >/dev/null 2>&1; then apt-get install -y --no-install-recommends arandr; fi
# Local AI engine chota hai, ISO mein; model (1.12 GB) ISO mein NAHI, baad mein user download karega.
if apt-cache show llama.cpp >/dev/null 2>&1; then apt-get install -y --no-install-recommends llama.cpp libgomp1; fi
"
rm "$root/usr/sbin/update-initramfs"
chroot "$root" dpkg-divert --local --rename --remove /usr/sbin/update-initramfs >/dev/null
mark packages-installed
# System config jo app files par depend nahi karti - cache mein jati hai.
chroot "$root" /bin/bash -e <<'SYS'
printf '[Desktop Entry]\nName=SadiqueOS\nExec=/usr/local/bin/sadique-greeter\nType=Application\n' > /usr/share/xgreeters/sadique-greeter.desktop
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
if [ -f /etc/cups/cups-pdf.conf ]; then
  sed -i 's|^#\?Out .*|Out ${HOME}/PDF|; s|^#\?AnonDirName .*|AnonDirName /var/spool/cups-pdf/ANONYMOUS|' /etc/cups/cups-pdf.conf
fi
systemctl enable cups cups-browsed avahi-daemon 2>/dev/null || true
mkdir -p /var/crash /etc/xdg/autostart /etc/systemd/network
chmod 1777 /var/crash
hooks=/usr/share/initramfs-tools/scripts/casper-bottom
for swap_hook in "$hooks"/*swap*; do
    if [ -f "$swap_hook" ]; then mv "$swap_hook" /var/tmp/; fi
done
for pair in 31disable_update_notifier:update-notifier-common 53disable_unattended_upgrades:unattended-upgrades 52gnome_initial_setup:gnome-initial-setup 59disable_mozc_autosetup:mozc-server; do
    if ! dpkg-query -W "${pair#*:}" >/dev/null 2>&1; then
        mv "$hooks/${pair%:*}" "/var/tmp/${pair%:*}.unused" 2>/dev/null || true
    fi
done
if [ ! -f /etc/default/apport ] && [ -f "$hooks/33enable_apport_crashes" ]; then
    mv "$hooks/33enable_apport_crashes" /var/tmp/33enable_apport_crashes.unused
fi
ln -sf /usr/share/zoneinfo/Asia/Karachi /etc/localtime
echo Asia/Karachi > /etc/timezone
# Ubuntu ka network-manager package wired (ethernet) ko unmanaged rakhta
# hai jab netplan config na ho. Isi naam ki khaali /etc file usay override
# karti hai, taake cable/VM network par internet chalay.
mkdir -p /etc/NetworkManager/conf.d
: > /etc/NetworkManager/conf.d/10-globally-managed-devices.conf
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
SYS
mark system-config-done
# Cache tar: app files, apt lists/debs, tmp aur test cheezain bahar.
# Overlay ki har file exclude honi chahiye: jo file cache mein chali
# gayi woh cache HIT par purani hi rahe gi, kyunke cache key mein
# app files nahi hain (greeter.conf isi tarah phans sakti thi).
# zstd -T0 saaray cores use karta hai.
mkdir -p .cache/rootfs
tar --zstd -cpf "$cache_tar.tmp" -C "$root" \
  --exclude=./proc --exclude=./sys --exclude=./dev \
  --exclude=./tmp --exclude=./var/cache/apt/archives \
  --exclude=./var/lib/apt/lists --exclude=./etc/resolv.conf \
  --exclude='./usr/local/bin/sadique-*' --exclude='./usr/local/bin/*.py' \
  --exclude='./usr/local/sbin/sadique-*' --exclude='./usr/local/share/applications/sadique-*' \
  --exclude=./etc/lightdm/lightdm-gtk-greeter.conf.d/90-midnight.conf \
  --exclude=./usr/local/share/sadique \
  --exclude=./usr/share/themes/Midnight --exclude=./usr/share/plymouth/themes/midnight \
  .
mv "$cache_tar.tmp" "$cache_tar"
echo "ci: rootfs cache bana $(du -h "$cache_tar" | cut -f1)"
mark rootfs-cache-saved
fi
# Overlay ke baad wali config: theme + initramfs aik dafa.
chroot "$root" /bin/bash -e <<'TARGET'
export DEBIAN_FRONTEND=noninteractive
python3 - <<'VERIFY'
import gi
gi.require_version('LightDM','1')
from gi.repository import LightDM
g=LightDM.Greeter
assert hasattr(g,'connect_to_daemon_sync') or hasattr(g,'connect_sync')
assert all(hasattr(g,f) for f in ('respond','authenticate','get_is_authenticated','start_session_sync'))
VERIFY
bash /usr/local/share/sadique/theme-setup.sh
command -v glib-compile-schemas
# Apt ke dauran update-initramfs divert tha, is liye cache MISS par
# /boot/initrd.img-* bana hi nahi hota aur cache HIT par bhi cache tar
# mein initrd nahi hota (tar generation se pehle banta hai).
# update-initramfs -u sirf mojooda initrd update karta hai, nayi nahi
# banata - yahi build #141 ki wajah thi (iso.sh ko initrd nahi mila).
# Har kernel ke liye: initrd hai to update, nahi hai to create, phir
# kernel + initrd dono ka hona lazmi check karo taake packing par
# ja kar fail na ho.
for kdir in /lib/modules/*/; do
    kver=$(basename "$kdir")
    test -s "/boot/vmlinuz-$kver" || { echo "ci: kernel missing /boot/vmlinuz-$kver" >&2; ls -la /boot >&2; exit 1; }
    if [[ -s /boot/initrd.img-$kver ]]; then
        update-initramfs -u -k "$kver"
    else
        update-initramfs -c -k "$kver"
    fi
    test -s "/boot/initrd.img-$kver" || { echo "ci: initrd missing /boot/initrd.img-$kver" >&2; ls -la /boot >&2; exit 1; }
done
echo "ci: live initramfs done, app tests starting"
export PYTHONPATH=/usr/local/bin
cd /tmp/test
python3 -m py_compile /usr/local/bin/localai.py /usr/local/bin/aibar.py /usr/local/bin/system_tools.py /usr/local/bin/midnight.py /usr/local/bin/theme_window.py /usr/local/bin/disks.py /usr/local/bin/partitions.py /usr/local/bin/sadique-snapshot /usr/local/bin/sadique-appupdate /usr/local/bin/sadique-installer /usr/local/bin/sadique-center /usr/local/bin/sadique-greeter /usr/local/bin/sadique-office /usr/local/bin/sadique-player /usr/local/bin/sadique-shell /usr/local/bin/sadique-files /usr/local/bin/sadique-browser /usr/local/bin/sadique-terminal /usr/local/bin/sadique-ai /usr/local/bin/account.py /usr/local/sbin/sadique-deploy /usr/local/sbin/sadique-pam-pin
python3 test_system_tools.py
python3 test_version.py
python3 test_appfeed.py
PYTHONPATH=/usr/local/bin python3 test_localai.py
PYTHONPATH=/usr/local/bin python3 test_ai_work.py
PYTHONPATH=/usr/local/bin python3 test_theme_window.py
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
for resolution in 2560x1440 2560x1080 3840x2160; do
  for app in shell files installer center writer sheets viewer player browser; do
    GDK_BACKEND=x11 GDK_GL=disable timeout 75 xvfb-run -a -s "-screen 0 ${resolution}x24" python3 app_test.py "$app"
  done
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
dpkg --purge xvfb 2>/dev/null || apt-get purge -y xvfb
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
echo "ci: chroot done"
TARGET
mark tests-done
mkdir -p .cache/chroot-apt
mv "$root"/var/cache/apt/archives/*.deb .cache/chroot-apt/ 2>/dev/null || true
rm -f "$root"/var/cache/apt/archives/*.deb
rm -rf "$root"/var/cache/apt/archives/partial
mkdir -p "$root/var/cache/apt/archives/partial"
cp "$root"/tmp/test/*-test.png work/
cp "$root/tmp/test/design/linux/notepad.png" work/notepad.png
chroot "$root" dpkg-query -W > work/packages.txt
rm -f "$root/usr/sbin/policy-rc.d" "$root/etc/dpkg/dpkg.cfg.d/90-sadique-ci"
mv -Tf "$root/etc/resolv.conf.orig" "$root/etc/resolv.conf" 2>/dev/null || ln -sfn /run/systemd/resolve/stub-resolv.conf "$root/etc/resolv.conf"
ln -sfn /run/systemd/resolve/stub-resolv.conf "$root/etc/resolv.conf"
umount_retry "$root/sys"; umount_retry "$root/proc"; umount_retry "$root/dev"
trap - EXIT
mark packing-iso
bash linux/iso.sh "$root"
mark iso-packed
echo "timing: total $((SECONDS-t0))s"
