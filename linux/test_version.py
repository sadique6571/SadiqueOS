#!/usr/bin/python3
"""Beta 0.0.1 tayyari tests: version ek source, partition move,
tour tick, workflow hifazat.  Koi Gtk/display nahi chahiye."""
import sys, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))


def read(rel):
    # Repo mein ROOT/rel, CI chroot copy mein flat HERE/basename.
    for candidate in (ROOT / rel, HERE / Path(rel).name, HERE / rel):
        if candidate.exists():
            return candidate.read_text(encoding='utf-8')
    raise FileNotFoundError(rel)


class VersionSource(unittest.TestCase):
    def test_single_source_beta(self):
        version = (HERE / 'version.txt').read_text().strip()
        self.assertEqual(version, '0.0.1-beta')
        stage = read('linux/stage.sh')
        self.assertIn('linux/version.txt', stage)
        self.assertIn('VERSION_ID=', stage)
        self.assertIn('PRETTY_NAME="SadiqueOS %s"', stage)
        iso = read('linux/iso.sh')
        self.assertIn('.disk/info', iso)
        self.assertIn('__VERSION__', iso)
        self.assertIn('SadiqueOS $version amd64', iso)
        center = read('linux/center.py')
        self.assertNotIn('SadiqueOS 1.0', center)
        self.assertIn('ui.os_version()', center)
        installer = read('linux/installer.py')
        self.assertIn('Installer '+chr(39)+'+ui.os_version()', installer)
        theme = read('linux/theme.txt')
        self.assertIn('__VERSION__', theme)
        self.assertIn('top = 100%-79', theme)
        self.assertIn('top = 100%-40', theme)
        # Decimal percent GRUB parser reject karta hai.
        self.assertNotRegex(theme, r'\d+\.\d+%')

    def test_workflows_beta_hifazat(self):
        release = read('.github/workflows/version-release.yml')
        self.assertIn('--prerelease', release)
        self.assertNotIn('--latest', release)
        self.assertIn('.github/workflows/desktop.yml', release)
        self.assertIn('"main"', release)
        self.assertIn('linux/version.txt', release)
        desktop = read('.github/workflows/desktop.yml')
        self.assertIn('sadiqueos-v2-', desktop)
        self.assertIn("hashFiles('linux/stage.sh', 'linux/version.txt')",
                      desktop)
        ai_test = read('.github/workflows/ai-test.yml')
        self.assertEqual(ai_test.count("'linux/shell.py'"), 2)
        notes = read('RELEASE-NOTES.md')
        for phrase in ('0.0.1-beta', 'virtual machine', 'backup',
                       'BitLocker', 'Secure Boot', 'eMMC',
                       'Chrome extensions beta mein nahi',
                       'ad blocker', 'Issues'):
            self.assertIn(phrase, notes)


class BetaSafety(unittest.TestCase):
    def test_partition_small_move_earlier_valid(self):
        import partitions
        mib = 1024 * 1024
        disk = {'path': '/dev/vda', 'size': 64 * 1024 ** 3,
                'pttype': 'gpt', 'children': [
                    {'path': '/dev/vda1', 'start': 2048,
                     'size': 512 * mib, 'fstype': 'vfat'},
                    {'path': '/dev/vda2',
                     'start': 1024 * mib // 512,
                     'size': 20 * 1024 * mib,
                     'fstype': 'ext4'}]}
        # 64 MiB peeche move: purani jagah se overlap hai magar
        # apni hi jagah hai, validate qabool kare (GUI offer karta hai).
        ops = [{'op': 'move', 'id': '/dev/vda2',
                'start': 1024 * mib - 64 * mib}]
        _segments, errors = partitions.validate(disk, ops)
        self.assertEqual(errors, [])

    def test_use_all_tick_format_tick_se_pass_nahi(self):
        import ast
        from PIL import Image
        # record.py import par QMP se judta hai; sirf tick function
        # nikaal kar chalao.
        tree = ast.parse(read('linux/record.py'))
        funcs = [n for n in tree.body if isinstance(n, ast.FunctionDef)
                 and n.name in ('use_all_bright', 'use_all_ticked')]
        namespace = {}
        exec(compile(ast.Module(body=funcs, type_ignores=[]),
                     'record-tick', 'exec'), namespace)
        record = type('R', (), namespace)
        frame = Image.new('RGB', (1920, 1080), (10, 20, 60))
        # Format tick: left/neeche (x .25, y .72) — pass nahi.
        for x in range(int(1920 * .25), int(1920 * .25) + 24):
            for y in range(int(1080 * .72), int(1080 * .72) + 24):
                frame.putpixel((x, y), (0, 220, 255))
        self.assertFalse(record.use_all_ticked(frame))
        # Use-all tick sahi jagah (x .40, y .52): pass.
        for x in range(int(1920 * .40), int(1920 * .40) + 24):
            for y in range(int(1080 * .52), int(1080 * .52) + 24):
                frame.putpixel((x, y), (0, 220, 255))
        self.assertTrue(record.use_all_ticked(frame))

    def test_wifi_ocr_term_lazmi_source(self):
        record = read('linux/record.py')
        self.assertIn("name=='wifi'", record)
        self.assertIn('OCR term nahi mila', record)

    def test_installer_erase_preselect_nahi(self):
        installer = read('linux/installer.py')
        self.assertIn('check.set_active(False)', installer)
        self.assertIn('backup_check.set_active(False)', installer)
        self.assertIn('default=Gtk.ResponseType.CANCEL', installer)
        self.assertIn('get_primary_monitor()', installer)


class SlimIso(unittest.TestCase):
    """Halki ISO: language sirf Urdu/English/Roman Urdu (2027-01-02)."""

    def test_bhari_packages_bahir(self):
        pkgs = [l.strip() for l in read('linux/packages.txt').splitlines()
                if l.strip() and not l.startswith('#')]
        for gone in ('fonts-noto-core', 'fonts-dejavu-core', 'mupdf'):
            self.assertNotIn(gone, pkgs)
        for kept in ('fonts-lato', 'fonts-liberation',
                     'gir1.2-poppler-0.18'):
            self.assertIn(kept, pkgs)

    def test_wifi_gpu_firmware_lazmi(self):
        # User 2027-01-02: "Wifi gpu chahiye laazmi". Asal PC par
        # Wi-Fi/GPU firmware ke baghair nahi chalte, yeh hisse kabhi
        # slimming mein na hatein. Poora meta/minimal bhi na aaye:
        # meta server/ARM hisse lata hai, minimal sirf Recommends hai
        # aur --no-install-recommends mein kuch nahi lata.
        pkgs = [l.strip() for l in read('linux/packages.txt').splitlines()
                if l.strip() and not l.startswith('#')]
        for kept in ('linux-firmware-intel-wireless',
                     'linux-firmware-intel-graphics',
                     'linux-firmware-amd-graphics',
                     'linux-firmware-nvidia-graphics',
                     'linux-firmware-broadcom-wireless',
                     'linux-firmware-realtek',
                     'linux-firmware-mediatek',
                     'linux-firmware-qualcomm-wireless',
                     'linux-firmware-marvell-wireless',
                     # Intel sound DSP (user 2027-01-02: "Lagao").
                     'firmware-sof-signed',
                     'linux-firmware-intel-misc'):
            self.assertIn(kept, pkgs)
        self.assertNotIn('linux-firmware', pkgs)
        self.assertNotIn('linux-firmware-minimal', pkgs)

    def test_lazmi_7_cheezen(self):
        # User 2027-01-02: "Lazmi 7 cheezen laga do" - sound server,
        # USB automount, browser codecs, microcode, emoji, archive,
        # laptop power. Sirf package nahi, service/config bhi lazmi.
        pkgs = [l.strip() for l in read('linux/packages.txt').splitlines()
                if l.strip() and not l.startswith('#')]
        for kept in ('pipewire', 'wireplumber', 'pipewire-pulse',
                     'pipewire-alsa', 'libspa-0.2-bluetooth',
                     'gvfs', 'udisks2', 'polkitd',
                     'gstreamer1.0-plugins-good', 'gstreamer1.0-libav',
                     'intel-microcode', 'amd64-microcode',
                     'fonts-noto-color-emoji',
                     'unzip', 'zip', 'p7zip-full',
                     'upower', 'power-profiles-daemon', 'thermald'):
            self.assertIn(kept, pkgs)
        ci = read('linux/ci.sh')
        self.assertIn('systemctl --global enable pipewire.socket', ci)
        self.assertIn('wireplumber.service', ci)
        self.assertIn('systemctl enable bluetooth udisks2 polkit', ci)
        self.assertIn('49-sadique-udisks.rules', ci)
        self.assertIn('org.freedesktop.udisks2.filesystem-mount', ci)
        self.assertIn('HandleLidSwitch=suspend', ci)
        self.assertIn('CriticalPowerAction=Suspend', ci)
        self.assertIn('Noto Color Emoji', ci)
        session = read('linux/session')
        self.assertIn('gvfs-udisks2-volume-monitor', session)

    def test_pc_wali_3_cheezen(self):
        # User 2027-01-02: "Lgao" - desktop i5 4th gen Haswell,
        # HD 4600, 8GB RAM, SSD. VAAPI + zram/swap + OOM + fstrim.
        pkgs = [l.strip() for l in read('linux/packages.txt').splitlines()
                if l.strip() and not l.startswith('#')]
        for kept in ('i965-va-driver', 'mesa-va-drivers', 'vainfo',
                     'gstreamer1.0-vaapi', 'systemd-zram-generator',
                     'earlyoom'):
            self.assertIn(kept, pkgs)
        # intel-media-va-driver Haswell par nahi chalta (Broadwell+).
        self.assertNotIn('intel-media-va-driver', pkgs)
        self.assertIn('--hwdec=auto-safe', read('linux/video.py'))
        self.assertIn('HardwareAccelerationPolicy.ALWAYS',
                      read('linux/browser.py'))
        self.assertIn("swap.set_active_id('4')", read('linux/installer.py'))
        ci = read('linux/ci.sh')
        self.assertIn('zram-generator.conf', ci)
        self.assertIn('swap-priority = 100', ci)
        self.assertIn('systemctl enable earlyoom', ci)
        self.assertIn('systemctl enable fstrim.timer', ci)
        self.assertIn('/swapfile none swap', read('linux/check-disk.sh'))

    def test_sab_storage_support(self):
        # User 2027-01-02: "Nvme m2sata aur sb storage supports b
        # add karo" - NVMe, M.2 SATA, SATA, USB, eMMC, SD card.
        pkgs = [l.strip() for l in read('linux/packages.txt').splitlines()
                if l.strip() and not l.startswith('#')]
        for kept in ('nvme-cli', 'smartmontools', 'hdparm', 'f2fs-tools',
                     'dosfstools', 'e2fsprogs', 'btrfs-progs', 'xfsprogs',
                     'exfatprogs', 'ntfs-3g', 'parted', 'gdisk'):
            self.assertIn(kept, pkgs)
        disks = read('linux/disks.py')
        self.assertIn('mmcblk[0-9]+', disks)
        self.assertIn('live_disk()', disks)
        ci = read('linux/ci.sh')
        for module in ('nvme', 'ahci', 'usb_storage', 'uas',
                       'mmc_block', 'sdhci_pci'):
            self.assertIn('\n' + module + '\n', ci)

    def test_system_sounds_original(self):
        # User 2027-01-02: login/logout/device/notification/error
        # sounds. OpenKylin files copy nahi, original generator se.
        # Wav binary repo mein nahi hain, build mein generator se
        # banti hain.  check.py runner par repo se chalta hai, is
        # liye test khud generator chala kar temp mein check kare.
        import subprocess, tempfile, wave
        generator_path = next(
            (p for p in (ROOT / 'linux' / 'sounds' / 'make_sounds.py',
                         HERE / 'sounds' / 'make_sounds.py')
             if p.is_file()), None)
        self.assertIsNotNone(generator_path, 'make_sounds.py')
        self.assertIn('original',
                      generator_path.read_text(encoding='utf-8'))
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([sys.executable, str(generator_path), tmp],
                           check=True, capture_output=True)
            for name in ('login', 'logout', 'device-connected',
                         'device-disconnected', 'notification', 'error',
                         'screenshot'):
                path = Path(tmp) / (name + '.wav')
                self.assertTrue(path.is_file(), name)
                with wave.open(str(path)) as wav:
                    self.assertEqual(wav.getframerate(), 44100)
                    self.assertGreater(wav.getnframes(), 4000)
        midnight = read('linux/midnight.py')
        self.assertIn('def play_sound(name):', midnight)
        self.assertIn('system_sounds=True', midnight)
        self.assertIn('system_sound_volume=70', midnight)
        shell = read('linux/shell.py')
        for event in ('login', 'notification', 'error',
                      'device-connected', 'device-disconnected'):
            self.assertIn("play_sound('%s')" % event, shell)
        center = read('linux/center.py')
        self.assertIn("play_sound('logout')", center)
        self.assertIn("'system_sounds'", center)
        self.assertIn("'system_sound_volume'", center)
        self.assertIn('make_sounds.py "$root/usr/local/share/sadique/sounds"', read('linux/ci.sh'))

    def test_locale_safai_ur_en_copyright_mehfooz(self):
        ci = read('linux/ci.sh')
        self.assertIn('ur|ur_*|en|en_*', ci)
        self.assertIn('path-include=/usr/share/locale/ur/*', ci)
        self.assertIn('path-include=/usr/share/locale/en/*', ci)
        # Licence/copyright kabhi delete nahi.
        self.assertNotIn("name 'copyright'", ci)
        self.assertNotIn('arandr', ci)
        # Urdu font: poora noto-core install nahi, sirf Nastaliq
        # regular+bold package se nikaal kar, OFL licence ke saath.
        self.assertIn('apt-get download fonts-noto-core', ci)
        self.assertIn('NotoNastaliqUrdu-Regular.ttf', ci)
        self.assertIn('linux/fonts/OFL.txt', ci)


if __name__ == '__main__':
    unittest.main(verbosity=2)
