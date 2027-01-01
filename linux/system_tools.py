#!/usr/bin/python3
"""Pure, testable helpers for SadiqueOS system-safety features.

No function here touches a disk, firewall or firmware by itself.  The
installer/deploy/copy backend and the Settings UI call these helpers to
validate choices first, so the dangerous operations stay in one audited
place and the arithmetic can be unit-tested without root or hardware.
"""
import json
import os
import time
from pathlib import Path

GIB = 1024 ** 3
# Blank-disk layout reserves (bytes).
ESP_BYTES = 512 * 1024 ** 2
BIOS_BYTES = 2 * 1024 ** 2
BOOT_BYTES = 1 * GIB            # unencrypted /boot, encrypted installs only
RECOVERY_BYTES = 4 * GIB        # carved from the selected OS partition
RECOVERY_LABEL = 'SadiqueRecovery'
ROOT_LABEL = 'SadiqueOS'
LUKS_NAME = 'sadique-root'
MIN_ROOT_MB = 16000
# GPT headers/alignment slack kept out of every size calculation.
LAYOUT_SLACK = 64 * 1024 ** 2


def layout_reserve_bytes(encrypt=False):
    total = ESP_BYTES + BIOS_BYTES + LAYOUT_SLACK + RECOVERY_BYTES
    if encrypt:
        total += BOOT_BYTES
    return total


def max_root_mb(disk_bytes, encrypt=False):
    """Largest exact root size (MB, decimal like the installer) that
    still leaves room for ESP/BIOS and optional /boot."""
    room = int(disk_bytes) - layout_reserve_bytes(encrypt)
    return max(0, room // 1000000)


def root_size_ok(disk_bytes, mb, encrypt=False):
    if mb == 0:
        # "Use all space" means all space left after the reserves.
        return max_root_mb(disk_bytes, encrypt) >= MIN_ROOT_MB
    return MIN_ROOT_MB <= mb <= max_root_mb(disk_bytes, encrypt)


def encryption_error(enabled, passphrase, repeat, blank, fmt):
    """Return '' when the encryption choice is safe to proceed with.

    Encryption is only offered for a blank disk that will be formatted:
    that is the only layout where the installer creates the separate
    unencrypted /boot partition LUKS root needs.  Reusing an existing
    (dual-boot/manual) root has no /boot partition, so encrypting it
    would leave GRUB/initramfs unable to unlock reliably -- refused
    here, in deploy, and again in the copy backend.
    """
    if not enabled:
        return ''
    if not blank or fmt != 'format':
        return ('Encryption needs a blank disk install (separate /boot '
                'partition). Existing/dual-boot layouts are not encrypted.')
    if len(passphrase) < 12:
        return 'Encryption passphrase must be at least 12 characters.'
    if passphrase != repeat:
        return 'Encryption passphrases do not match.'
    if any(c in passphrase for c in '\r\n\0'):
        return 'Encryption passphrase cannot contain line breaks.'
    return ''


def ufw_default_files():
    """File contents that make UFW default-on with safe defaults.

    Written into the target during install instead of running ufw in a
    chroot (which would try to program the live kernel's netfilter).
    Deny incoming / allow outgoing / deny routed is the standard
    desktop baseline; SSH is NOT opened by default on a desktop.
    """
    return {
        'etc/default/ufw': (
            '# SadiqueOS firewall defaults\n'
            'IPV6=yes\n'
            'DEFAULT_INPUT_POLICY="DROP"\n'
            'DEFAULT_OUTPUT_POLICY="ACCEPT"\n'
            'DEFAULT_FORWARD_POLICY="DROP"\n'
            'DEFAULT_APPLICATION_POLICY="SKIP"\n'
            'MANAGE_BUILTINS=no\n'
            'IPT_SYSCTL=/etc/ufw/sysctl.conf\n'
            'IPT_MODULES=""\n'
        ),
        'etc/ufw/ufw.conf': (
            '# SadiqueOS: firewall on by default\n'
            'ENABLED=yes\n'
            'LOGLEVEL=low\n'
        ),
    }


def firewall_status_text(status_output):
    """One-line human status from `ufw status` output (may be '')."""
    text = (status_output or '').strip()
    if not text:
        return 'Firewall: status unavailable (ufw not installed yet)'
    first = text.splitlines()[0].strip().lower()
    if 'inactive' in first:
        return 'Firewall: OFF — turn it on to block incoming connections'
    if 'active' in first:
        return 'Firewall: ON — incoming blocked by default, outgoing allowed'
    return 'Firewall: ' + text.splitlines()[0].strip()


# ---------------------------------------------------------------- firmware
def firmware_updates_from_json(text):
    """Parse `fwupdmgr get-updates --json` into a short summary.

    Returns (count, [device names]).  Tolerant of fwupd versions that
    print nothing or an error object when no updates exist.
    """
    try:
        data = json.loads(text or '{}')
    except ValueError:
        return 0, []
    devices = data.get('Devices') or []
    names = []
    for dev in devices:
        releases = dev.get('Releases') or []
        if releases:
            names.append(dev.get('Name') or dev.get('DeviceId') or 'Device')
    return len(names), names


# ---------------------------------------------------------------- snapshots
def snapshot_capability(root_fstype, has_timeshift=False, has_btrfs=False):
    """What snapshot/rollback can honestly do on this root filesystem.

    Btrfs root: real subvolume snapshots.  Ext4 root (the installer
    default): a restore-point archive of system configuration and the
    package list -- useful before updates, but NOT a bootable system
    rollback; full recovery is a live-USB reinstall's job.  The UI
    must say which one it is offering.
    """
    if (root_fstype or '').lower() == 'btrfs' and has_btrfs:
        return {'kind': 'btrfs', 'bootable': True,
                'label': 'Btrfs system snapshots (bootable rollback)'}
    if has_timeshift:
        return {'kind': 'timeshift', 'bootable': False,
                'label': 'Timeshift restore points'}
    return {'kind': 'archive', 'bootable': False,
            'label': 'Restore points (settings + package list; '
                     'full recovery uses the live USB)'}


def snapshot_name(now=None):
    stamp = time.strftime('%Y-%m-%d_%H-%M-%S', time.localtime(now))
    return 'sadique-' + stamp


# ------------------------------------------------------------- performance
def _cpu_times(stat_text):
    fields = [int(v) for v in stat_text.split()[1:]]
    idle = fields[3] + (fields[4] if len(fields) > 4 else 0)
    return sum(fields), idle


def cpu_percent_between(previous, current):
    """Busy % between two (total, idle) /proc/stat samples.

    Returns None when there is no usable interval (first sample,
    counter reset, zero span) — callers must seed and wait for the
    next sample instead of falling back to the since-boot average.
    That fallback was run 223's Task Manager defect: the first
    sample measured busy-since-boot (~50% right after boot) and,
    with the refresh timer dying while the window was hidden
    during its open transition, the meter stayed at 50% forever
    while the per-process interval list summed to ~2%.
    """
    if previous is None or current is None:
        return None
    total0, idle0 = previous
    total1, idle1 = current
    span = total1 - total0
    if span <= 0:
        return None
    busy = 100.0 * (1.0 - (idle1 - idle0) / span)
    return max(0.0, min(100.0, busy))


def idle_performance(seconds=2.0, proc='/proc'):
    """Measure idle CPU/RAM/load over a short window from /proc.

    Returns a dict of plain numbers; the caller formats them.  This
    measures the machine it runs on -- in a preview VM that is the VM,
    not the user's PC, and the UI/report must label it as such.
    """
    proc = Path(proc)
    start_total, start_idle = _cpu_times((proc / 'stat').read_text()
                                         .splitlines()[0])
    time.sleep(max(0.1, min(float(seconds), 10.0)))
    end_total, end_idle = _cpu_times((proc / 'stat').read_text()
                                     .splitlines()[0])
    span = max(1, end_total - start_total)
    cpu_busy = 100.0 * (1.0 - (end_idle - start_idle) / span)
    mem = {}
    for line in (proc / 'meminfo').read_text().splitlines():
        key, _, rest = line.partition(':')
        parts = rest.split()
        if parts and parts[0].isdigit():
            mem[key] = int(parts[0]) * 1024
    load = (proc / 'loadavg').read_text().split()
    processes = sum(1 for p in proc.iterdir() if p.name.isdigit())
    return {
        'cpu_busy_percent': round(max(0.0, min(100.0, cpu_busy)), 1),
        'mem_total': mem.get('MemTotal', 0),
        'mem_available': mem.get('MemAvailable', 0),
        'load1': float(load[0]) if load else 0.0,
        'processes': processes,
        'seconds': round(max(0.1, min(float(seconds), 10.0)), 1),
    }


def format_bytes(n):
    n = float(n or 0)
    for unit in ('B', 'KB', 'MB', 'GB', 'TB'):
        if n < 1024 or unit == 'TB':
            return ('%.0f %s' % (n, unit)) if unit in ('B', 'KB') \
                else ('%.1f %s' % (n, unit))
        n /= 1024
    return '%.1f TB' % n


def idle_summary(perf):
    used = perf['mem_total'] - perf['mem_available']
    return ('Idle CPU %.1f%% over %.0fs · RAM %s of %s used · '
            'load %.2f · %d processes' % (
                perf['cpu_busy_percent'], perf['seconds'],
                format_bytes(used), format_bytes(perf['mem_total']),
                perf['load1'], perf['processes']))


def selected_split(selected_bytes):
    """Split a selected existing OS partition into root + recovery.

    The 4 GiB recovery partition comes only from the tail of the
    partition the user selected for SadiqueOS.  Neighbouring partitions
    (Windows included) are never shrunk or moved.  Root keeps at least
    the normal 16 GB minimum, so the selected partition must be at
    least 16 GB + 4 GiB.
    """
    selected = int(selected_bytes)
    root = selected - RECOVERY_BYTES
    # Align root down to MiB; the small remainder stays as free slack
    # after recovery rather than enlarging either partition.
    root -= root % (1024 ** 2)
    return root, RECOVERY_BYTES


def selected_size_ok(selected_bytes):
    root, _recovery = selected_split(selected_bytes)
    return root >= MIN_ROOT_MB * 1000000


def recovery_image_ok(image_bytes):
    """Live image must fit 4 GiB ext4 with journal/metadata headroom."""
    return 0 < int(image_bytes) <= RECOVERY_BYTES - 384 * 1024 ** 2


def recovery_error(mode, keep_files, blank):
    if mode not in ('install', 'recover'):
        return 'Invalid recovery mode.'
    if mode == 'recover' and blank:
        return 'Recovery needs the existing SadiqueOS partition.'
    if not isinstance(keep_files, bool):
        return 'Invalid recovery file choice.'
    return ''
