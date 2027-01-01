#!/usr/bin/python3
"""Unit tests for system_tools + snapshot name safety (no root/disk)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import system_tools as tools

GIB = tools.GIB


class LayoutTests(unittest.TestCase):
    def test_manual_root_fits_24gb_disk(self):
        self.assertTrue(tools.root_size_ok(24 * GIB, 20000))
        self.assertFalse(tools.root_size_ok(24 * GIB, 24000))  # 4 GiB recovery reserved
        self.assertFalse(tools.root_size_ok(24 * GIB, 26000))

    def test_encryption_boot_partition_reserved(self):
        plain = tools.max_root_mb(64 * GIB, encrypt=False)
        enc = tools.max_root_mb(64 * GIB, encrypt=True)
        self.assertGreaterEqual(plain - enc, 1000)
        # Exact 24 GiB boundaries the installer app_test drives:
        # plain max 20868, encrypted (1 GiB /boot) max 19795.
        self.assertEqual(tools.max_root_mb(24 * GIB), 20868)
        self.assertEqual(tools.max_root_mb(24 * GIB, encrypt=True), 19795)
        self.assertTrue(tools.root_size_ok(24 * GIB, 20868))
        self.assertFalse(tools.root_size_ok(24 * GIB, 20869))
        self.assertTrue(tools.root_size_ok(24 * GIB, 19795, encrypt=True))
        self.assertFalse(tools.root_size_ok(24 * GIB, 19796, encrypt=True))
        self.assertFalse(tools.root_size_ok(24 * GIB, 20000, encrypt=True))
        # mb=0 is the internal use-all sentinel only; the installer
        # must not pass a typed "0" through as use-all (build 139).
        self.assertTrue(tools.root_size_ok(24 * GIB, 0))
        self.assertFalse(tools.root_size_ok(24 * GIB, -1))
        self.assertFalse(tools.root_size_ok(24 * GIB, 15999))


    def test_selected_partition_split_4gib_recovery(self):
        root, recovery = tools.selected_split(40 * GIB)
        self.assertEqual(recovery, 4 * GIB)
        self.assertEqual(root, 36 * GIB)
        self.assertTrue(tools.selected_size_ok(22 * GIB))
        self.assertFalse(tools.selected_size_ok(18 * GIB))
        self.assertTrue(tools.recovery_image_ok(1600 * 1024 ** 2))
        self.assertFalse(tools.recovery_image_ok(4 * GIB))
        self.assertEqual(tools.recovery_error('recover', True, False), '')
        self.assertIn('existing', tools.recovery_error('recover', True, True))


class EncryptionTests(unittest.TestCase):
    def test_blank_format_ok(self):
        self.assertEqual(tools.encryption_error(
            True, 'correct horse battery', 'correct horse battery',
            blank=True, fmt='format'), '')

    def test_dual_reuse_refused(self):
        self.assertIn('blank disk', tools.encryption_error(
            True, 'correct horse battery', 'correct horse battery',
            blank=False, fmt='format'))

    def test_short_and_mismatch_refused(self):
        self.assertIn('12', tools.encryption_error(
            True, 'short', 'short', blank=True, fmt='format'))
        self.assertIn('match', tools.encryption_error(
            True, 'correct horse battery', 'different passphrase!',
            blank=True, fmt='format'))

    def test_off_needs_nothing(self):
        self.assertEqual(tools.encryption_error(
            False, '', '', blank=False, fmt='reuse'), '')


class FirewallFirmwareTests(unittest.TestCase):
    def test_ufw_defaults_deny_incoming(self):
        files = tools.ufw_default_files()
        self.assertIn('DEFAULT_INPUT_POLICY="DROP"',
                      files['etc/default/ufw'])
        self.assertIn('DEFAULT_OUTPUT_POLICY="ACCEPT"',
                      files['etc/default/ufw'])
        self.assertIn('ENABLED=yes', files['etc/ufw/ufw.conf'])

    def test_firewall_status_text(self):
        self.assertIn('ON', tools.firewall_status_text('Status: active'))
        self.assertIn('OFF', tools.firewall_status_text('Status: inactive'))
        self.assertIn('unavailable', tools.firewall_status_text(''))

    def test_firmware_json(self):
        text = json.dumps({'Devices': [
            {'Name': 'UEFI', 'Releases': [{'Version': '2'}]},
            {'Name': 'SSD', 'Releases': []}]})
        self.assertEqual(tools.firmware_updates_from_json(text),
                         (1, ['UEFI']))
        self.assertEqual(tools.firmware_updates_from_json(''), (0, []))
        self.assertEqual(tools.firmware_updates_from_json('nope'), (0, []))


class SnapshotPerfTests(unittest.TestCase):
    def test_capability_honesty(self):
        self.assertTrue(tools.snapshot_capability(
            'btrfs', has_btrfs=True)['bootable'])
        self.assertFalse(tools.snapshot_capability('ext4')['bootable'])

    def test_cpu_percent_between(self):
        # No interval yet: seed only, never a since-boot average.
        self.assertIsNone(tools.cpu_percent_between(None, (1000, 900)))
        self.assertIsNone(tools.cpu_percent_between((1000, 900), (1000, 900)))
        # 100 ticks span, 90 idle -> 10% busy.
        self.assertAlmostEqual(tools.cpu_percent_between((1000, 900), (1100, 990)), 10.0)
        # Fully busy / fully idle, and counter-reset guard.
        self.assertEqual(tools.cpu_percent_between((0, 0), (100, 0)), 100.0)
        self.assertEqual(tools.cpu_percent_between((0, 0), (100, 100)), 0.0)
        self.assertIsNone(tools.cpu_percent_between((500, 400), (100, 90)))

    def test_idle_performance_shape(self):
        perf = tools.idle_performance(0.2)
        self.assertGreaterEqual(perf['cpu_busy_percent'], 0)
        self.assertLessEqual(perf['cpu_busy_percent'], 100)
        self.assertGreater(perf['mem_total'], 0)
        self.assertIn('Idle CPU', tools.idle_summary(perf))

    def test_snapshot_cli_archive_roundtrip(self):
        here = Path(__file__).parent
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / 'etc'
            src.mkdir()
            (src / 'sample.conf').write_text('x=1\n')
            env = dict(os.environ,
                       SADIQUE_SNAPSHOT_STORE=str(Path(tmp) / 'store'),
                       SADIQUE_SNAPSHOT_SOURCES=str(src))
            out = subprocess.run(
                [sys.executable, str(here / 'snapshot.py'), 'create',
                 'test'], capture_output=True, text=True, env=env)
            self.assertEqual(out.returncode, 0, out.stderr)
            name = out.stdout.strip()
            self.assertRegex(name, r'^sadique-\d{4}-')
            listed = subprocess.run(
                [sys.executable, str(here / 'snapshot.py'), 'list'],
                capture_output=True, text=True, env=env)
            self.assertIn(name, listed.stdout)
            bad = subprocess.run(
                [sys.executable, str(here / 'snapshot.py'), 'delete',
                 '../etc'], capture_output=True, text=True, env=env)
            self.assertNotEqual(bad.returncode, 0)


class MkfsAuditTests(unittest.TestCase):
    """Build 147: a size string ('4G') reached mkfs as the device and
    mke2fs read '/dev/vda3' as its blocks-count argument.  Every mkfs
    call must carry exactly one validated partition device, last."""

    def _capture(self):
        import partitions
        calls = []
        original = partitions._run
        partitions._run = lambda args, log, **kw: calls.append(list(args))
        self.addCleanup(setattr, partitions, '_run', original)
        return partitions, calls

    def test_ext4_device_is_last_after_dashdash(self):
        partitions, calls = self._capture()
        partitions._mkfs('/dev/vda3', 'ext4', 'SadiqueRecovery', print)
        self.assertEqual(calls, [['mkfs.ext4', '-F', '-L',
                                  'SadiqueRecovery', '--', '/dev/vda3']])

    def test_size_string_as_device_refused(self):
        partitions, calls = self._capture()
        for bad in ('4G', '4G /dev/vda3', '/dev/vda', '', '-F',
                    '/dev/vda3 4G'):
            with self.assertRaises(ValueError):
                partitions._mkfs(bad, 'ext4', 'SadiqueRecovery', print)
        self.assertEqual(calls, [])

    def test_other_filesystems_single_device(self):
        partitions, calls = self._capture()
        for fs, label in (('btrfs', 'Data'), ('xfs', 'Data'),
                          ('fat32', 'EFI'), ('ntfs', 'Windows'),
                          ('swap', 'swap')):
            partitions._mkfs('/dev/nvme0n1p3', fs, label, print)
        for args in calls:
            self.assertEqual(args[-1], '/dev/nvme0n1p3')
            self.assertNotIn('4G', args)

    def test_label_limits_refused_before_mkfs(self):
        partitions, calls = self._capture()
        with self.assertRaises(ValueError):
            partitions._mkfs('/dev/vda3', 'ext4', 'X' * 17, print)
        with self.assertRaises(ValueError):
            partitions._mkfs('/dev/vda3', 'xfs', 'X' * 13, print)
        self.assertEqual(calls, [])

    def test_copy_system_mkfs_only_in_helpers(self):
        here = Path(__file__).resolve().parent
        script = here / 'copy-system.sh'
        if not script.exists():
            self.skipTest('copy-system.sh not beside the test')
        lines = [line.strip() for line in script.read_text().splitlines()
                 if 'mkfs.' in line and not line.strip().startswith('#')]
        # Tool check + the two helper bodies; every format site must
        # go through format_ext4/format_vfat, never a bare mkfs call.
        bare = [line for line in lines
                if line.startswith(('mkfs.ext4', 'mkfs.vfat'))]
        self.assertEqual(len(bare), 2, bare)
        self.assertIn('mkfs.ext4 -F -L "$label" -- "$dev"', bare)
        self.assertIn('mkfs.vfat -F32 "$dev"', bare)


if __name__ == '__main__':
    unittest.main(verbosity=2)
