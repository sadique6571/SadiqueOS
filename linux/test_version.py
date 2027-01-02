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


if __name__ == '__main__':
    unittest.main(verbosity=2)
