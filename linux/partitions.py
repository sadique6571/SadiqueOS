"""Partition-manager core for the SadiqueOS installer.

This module is deliberately split into two halves:

* Pure simulation (``segments``/``fingerprint``/``validate``/``describe``/
  ``destructive_ops``) which never touches a disk.  The installer GUI queues
  operations, calls :func:`validate` after every change, and only enables
  "Apply" when the error list is empty.
* Privileged execution (:func:`execute`) which re-validates the exact same
  queue and then runs real tools (parted/sgdisk/mkfs family) as list-args
  subprocesses.  It is meant to run as root inside the live ISO.

Disk dictionaries are lsblk style, as produced by ``disks.disks()``::

    {path, size, model, serial, pttype, 'log-sec',
     children: [{path, size, start (sectors), fstype, label, partlabel,
                 parttype, uuid, partuuid, mountpoints}]}

Sizes in operations and segments are always bytes.  ``start`` in a child is
in sectors (lsblk START), converted with ``log-sec`` (default 512).

Operation schema (see module task / installer GUI)::

    {'op': 'new_table'}
    {'op': 'create', 'id': 'new1', 'start': bytes, 'size': bytes,
     'fs': fs, 'label': str, 'mount': mount, 'flags': [..]}
    {'op': 'delete', 'id': segment_id}
    {'op': 'format', 'id': id, 'fs': fs, 'label': str}
    {'op': 'resize', 'id': id, 'size': new_bytes}          # start fixed
    {'op': 'move',   'id': id, 'start': new_bytes}         # size fixed
    {'op': 'label',  'id': id, 'label': str}
    {'op': 'flags',  'id': id, 'flags': [full desired list]}
    {'op': 'mount',  'id': id, 'mount': mount}             # assignment only

Safety model: 1 MiB alignment for anything created/resized/moved (existing
untouched partitions may be unaligned), usable range is
``1 MiB .. disk_size - 1 MiB``, no overlaps, creates only in free space on
GPT (or after a queued ``new_table``), per-filesystem minimum sizes, mount
rules (``/`` is ext4-only and >= 16 GB for this installer, ``/boot/efi`` is
fat32-only, ``swap`` mount is swap-only), one partition per mount point,
per-filesystem label limits, and flag/filesystem compatibility.
"""

import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import tempfile

FILESYSTEMS = ['ext4', 'btrfs', 'xfs', 'fat32', 'ntfs', 'swap', 'unformatted']
MOUNTS = ['/', '/home', '/boot/efi', 'swap', 'Do not use']
FLAGS = ['esp', 'boot', 'bios_grub', 'msftdata', 'swap', 'hidden']

MIB = 1024 ** 2
GIB = 1024 ** 3
ALIGN = MIB
ROOT_MIN = 16_000_000_000          # installer root: 16 GB (decimal)
ESP_MIN = 100 * MIB

MIN_SIZES = {
    'fat32': 32 * MIB,
    'ntfs': 64 * MIB,
    'swap': 128 * MIB,
    'ext4': 256 * MIB,
    'btrfs': 256 * MIB,
    'xfs': 256 * MIB,
    'unformatted': MIB,
}

# Label length limits in bytes (btrfs/unformatted are partition-name bound).
LABEL_LIMITS = {
    'fat32': 11,
    'ext4': 16,
    'xfs': 12,
    'ntfs': 32,
    'swap': 15,
    'btrfs': 256,
    'unformatted': 36,
}

# GPT type GUIDs.
GUID_ESP = 'c12a7328-f81f-11d2-ba4b-00a0c93ec93b'
GUID_BIOS_GRUB = '21686148-6449-6e6f-744e-656564454649'
GUID_LINUX = '0fc63daf-8483-4772-8e79-3d69d8477de4'
GUID_SWAP = '0657fd6d-a4ab-43c4-84e5-0933c84b4f4f'
GUID_MSFTDATA = 'ebd0a0a2-b9e5-4433-87c0-68b6b72699c7'

_FLAG_BY_GUID = {
    GUID_ESP: 'esp',
    GUID_BIOS_GRUB: 'bios_grub',
    GUID_SWAP: 'swap',
    GUID_MSFTDATA: 'msftdata',
}
# Flags that encode the GPT partition type: at most one may be set.
_TYPE_FLAGS = ('esp', 'bios_grub', 'swap', 'msftdata')
_GPT_ONLY_FLAGS = ('esp', 'bios_grub', 'msftdata', 'swap')

_DISK_RE = re.compile(r'/dev/(?:sd[a-z]+|vd[a-z]+|xvd[a-z]+|hd[a-z]+'
                      r'|nvme[0-9]+n[0-9]+|mmcblk[0-9]+)\Z')
_ID_RE = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]*\Z')
_FAT_LABEL_RE = re.compile(r'[A-Z0-9][A-Z0-9 _.\-]*\Z')


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------

def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _norm_fs(fstype):
    if not fstype:
        return 'unformatted'
    fstype = str(fstype).lower()
    if fstype == 'vfat':
        return 'fat32'
    if fstype in FILESYSTEMS:
        return fstype
    return fstype            # unknown existing fs: keep visible, ops reject it


def _part_number(path):
    """Partition number from /dev/sda2, /dev/nvme0n1p2, /dev/mmcblk0p1."""
    if not path:
        return None
    match = re.search(r'(?:p|[^0-9])([0-9]+)\Z', str(path))
    return int(match.group(1)) if match else None


def _human(size):
    if not _is_int(size):
        return '?'
    if size >= GIB:
        return '%.1f GiB' % (size / GIB)
    if size >= MIB:
        return '%.0f MiB' % (size / MIB)
    return '%d bytes' % size


def _sector_size(disk):
    value = disk.get('log-sec') or disk.get('log_sec') or 512
    return value if _is_int(value) and value > 0 else 512


def _initial_parts(disk):
    """Internal partition dicts (public keys plus uuid/parttype/mountpoints)."""
    sector = _sector_size(disk)
    parts = []
    for child in disk.get('children') or []:
        if not isinstance(child, dict):
            continue
        path = child.get('path') or ''
        fs = _norm_fs(child.get('fstype'))
        parttype = (child.get('parttype') or '').lower()
        flags = []
        if parttype in _FLAG_BY_GUID:
            flags.append(_FLAG_BY_GUID[parttype])
        elif fs == 'swap':
            flags.append('swap')
        mountpoints = child.get('mountpoints') or []
        if isinstance(mountpoints, str):
            mountpoints = [mountpoints]
        mount = 'Do not use'
        for point in mountpoints:
            if point in MOUNTS and point != 'Do not use':
                mount = point
                break
            if point == '[SWAP]':
                mount = 'swap'
                break
        start = child.get('start')
        parts.append({
            'id': path or 'part%s' % (_part_number(path) or len(parts) + 1),
            'path': path,
            'start': start * sector if _is_int(start) else 0,
            'size': child.get('size') if _is_int(child.get('size')) else 0,
            'fs': fs,
            'label': child.get('label') or '',
            'partlabel': child.get('partlabel') or '',
            'flags': flags,
            'mount': mount,
            'kind': 'part',
            'number': _part_number(path),
            '_uuid': child.get('uuid') or '',
            '_partuuid': child.get('partuuid') or '',
            '_parttype': parttype,
            '_mountpoints': [p for p in mountpoints if p],
        })
    parts.sort(key=lambda p: (p['start'], p['path']))
    return parts


def _public(part):
    return {key: (list(part[key]) if key == 'flags' else part[key])
            for key in ('id', 'path', 'start', 'size', 'fs', 'label',
                        'partlabel', 'flags', 'mount', 'kind', 'number')}


def _with_free(parts, disk_size):
    """Public segments: partitions plus free-space segments, sorted."""
    usable_start = ALIGN
    usable_end = disk_size - ALIGN if _is_int(disk_size) else ALIGN
    result = []
    cursor = usable_start
    for part in sorted(parts, key=lambda p: (p['start'], p['path'])):
        if part['start'] > cursor:
            end = min(part['start'], usable_end)
            if end > cursor:
                result.append(_free(cursor, end - cursor))
        result.append(_public(part))
        cursor = max(cursor, part['start'] + part['size'])
    if usable_end > cursor:
        result.append(_free(cursor, usable_end - cursor))
    result.sort(key=lambda s: (s['start'], 0 if s['kind'] == 'part' else 1))
    return result


def _free(start, size):
    return {'id': 'free@%d' % start, 'path': '', 'start': start, 'size': size,
            'fs': 'unformatted', 'label': '', 'partlabel': '', 'flags': [],
            'mount': 'Do not use', 'kind': 'free', 'number': None}


# --------------------------------------------------------------------------
# Public pure API
# --------------------------------------------------------------------------

def segments(disk):
    """All segments (partitions + free space) sorted by start, bytes."""
    if not isinstance(disk, dict):
        return []
    return _with_free(_initial_parts(disk), disk.get('size'))


def fingerprint(disk):
    """Stable sha256 of the disk identity + partition layout.

    Covers path, size, serial, pttype and each child's
    path/start/size/parttype/fstype/uuid.  The GUI can re-check this right
    before applying a queue so a changed disk is never written blindly.
    """
    if not isinstance(disk, dict):
        disk = {}
    children = []
    for child in disk.get('children') or []:
        if not isinstance(child, dict):
            continue
        children.append({
            'path': child.get('path') or '',
            'start': child.get('start'),
            'size': child.get('size'),
            'parttype': (child.get('parttype') or '').lower(),
            'fstype': child.get('fstype') or '',
            'uuid': child.get('uuid') or '',
        })
    children.sort(key=lambda c: (c['start'] if _is_int(c['start']) else -1,
                                 c['path']))
    payload = {
        'path': disk.get('path') or '',
        'size': disk.get('size'),
        'serial': disk.get('serial') or '',
        'pttype': disk.get('pttype') or '',
        'children': children,
    }
    text = json.dumps(payload, sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def describe(op):
    """One human-readable line for a queued operation.  Never raises."""
    if not isinstance(op, dict):
        return 'Unknown operation: %r' % (op,)
    kind = op.get('op')
    ident = op.get('id') or '?'
    try:
        if kind == 'new_table':
            return 'Create new GPT partition table (erases all partitions)'
        if kind == 'create':
            text = 'Create %s partition (%s)' % (op.get('fs') or '?',
                                                 _human(op.get('size')))
            if op.get('label'):
                text += ' labelled "%s"' % op['label']
            if op.get('mount') and op['mount'] != 'Do not use':
                text += ', mount %s' % op['mount']
            if op.get('flags'):
                text += ', flags %s' % ', '.join(op['flags'])
            return text
        if kind == 'delete':
            return 'Delete partition %s (data will be erased)' % ident
        if kind == 'format':
            text = 'Format %s as %s (data will be erased)' % (
                ident, op.get('fs') or '?')
            if op.get('label'):
                text += ' labelled "%s"' % op['label']
            return text
        if kind == 'resize':
            return 'Resize %s to %s' % (ident, _human(op.get('size')))
        if kind == 'move':
            return 'Move %s to offset %s' % (ident, _human(op.get('start')))
        if kind == 'label':
            return 'Set label of %s to "%s"' % (ident, op.get('label') or '')
        if kind == 'flags':
            flags = op.get('flags') or []
            return 'Set flags of %s to %s' % (
                ident, ', '.join(flags) if flags else '(none)')
        if kind == 'mount':
            return 'Use %s as %s' % (ident, op.get('mount') or '?')
    except Exception:
        pass
    return 'Unknown operation: %r' % (op,)


def destructive_ops(ops):
    """Queued ops that erase existing data: delete, format, new_table.

    Create (in free space), resize (including shrink), move, label, flags
    and mount assignment are not listed.
    """
    if not isinstance(ops, (list, tuple)):
        return []
    return [op for op in ops
            if isinstance(op, dict)
            and op.get('op') in ('delete', 'format', 'new_table')]


# --------------------------------------------------------------------------
# Validation / simulation
# --------------------------------------------------------------------------

def _check_label(fs, label):
    """Error string or None."""
    if not isinstance(label, str):
        return 'label must be text'
    if not label:
        return None
    limit = LABEL_LIMITS.get(fs)
    if limit is not None and len(label.encode('utf-8')) > limit:
        return '%s label "%s" is too long (maximum %d characters)' % (
            fs, label, limit)
    if fs == 'fat32':
        if not _FAT_LABEL_RE.match(label):
            return ('fat32 label "%s" must be uppercase letters, digits, '
                    'space, _ . or - only' % label)
        return None
    if (label != label.strip() or label.startswith('-') or '/' in label
            or any(ord(c) < 32 or ord(c) == 127 for c in label)):
        return 'label "%s" contains characters that are not allowed' % label
    return None


def _check_flags(fs, flags):
    """Error string or None for a flag list against a filesystem."""
    if not isinstance(flags, (list, tuple)):
        return 'flags must be a list'
    for flag in flags:
        if flag not in FLAGS:
            return 'unknown flag "%s"' % (flag,)
    if len(set(flags)) != len(flags):
        return 'duplicate flags: %s' % ', '.join(flags)
    type_flags = [f for f in flags if f in _TYPE_FLAGS]
    if len(type_flags) > 1:
        return 'flags %s conflict (only one partition type is possible)' % (
            ', '.join(type_flags))
    if 'esp' in flags and fs != 'fat32':
        return 'esp flag requires a fat32 filesystem'
    if 'swap' in flags and fs != 'swap':
        return 'swap flag requires a swap filesystem'
    if 'bios_grub' in flags and fs != 'unformatted':
        return 'bios_grub flag requires an unformatted partition'
    if 'msftdata' in flags and fs not in ('ntfs', 'fat32'):
        return 'msftdata flag requires an ntfs or fat32 filesystem'
    return None


def _check_mount(fs, size, mount):
    """Error string or None for mount point vs filesystem/size."""
    if mount not in MOUNTS:
        return 'unknown mount point "%s"' % (mount,)
    if mount != 'Do not use' and fs not in FILESYSTEMS:
        return 'cannot assign mount point %s to unknown filesystem "%s"' % (mount, fs)
    if mount == '/':
        if fs != 'ext4':
            return ('mount point / requires an ext4 filesystem '
                    '(installer root is ext4 only, not %s)' % fs)
        if _is_int(size) and size < ROOT_MIN:
            return 'mount point / requires at least 16 GB (got %s)' % _human(size)
    elif mount == '/boot/efi':
        if fs != 'fat32':
            return 'mount point /boot/efi requires a fat32 filesystem'
    elif mount == 'swap':
        if fs != 'swap':
            return 'mount point swap requires a swap filesystem'
    elif mount == '/home':
        if fs in ('swap', 'unformatted'):
            return 'mount point /home requires a real filesystem, not %s' % fs
    return None


def _check_min_size(fs, size, flags):
    if fs not in MIN_SIZES:
        return 'unknown filesystem "%s"' % (fs,)
    minimum = MIN_SIZES[fs]
    if 'esp' in (flags or []):
        minimum = max(minimum, ESP_MIN)
    if size < minimum:
        if 'esp' in (flags or []) and size >= MIN_SIZES[fs]:
            return 'an esp partition must be at least 100 MiB (got %s)' % _human(size)
        return '%s partition must be at least %s (got %s)' % (
            fs, _human(minimum), _human(size))
    return None


def _adjusted_type_flags(fs, flags):
    """Flags after create/format: drop type flags the new fs cannot carry,
    add the type flag the new fs implies (swap/msftdata) when none is set.
    boot/hidden are preserved."""
    kept = [f for f in flags
            if f not in _TYPE_FLAGS
            or (f == 'esp' and fs == 'fat32')
            or (f == 'swap' and fs == 'swap')
            or (f == 'bios_grub' and fs == 'unformatted')
            or (f == 'msftdata' and fs in ('ntfs', 'fat32'))]
    if not any(f in _TYPE_FLAGS for f in kept):
        if fs == 'swap':
            kept.append('swap')
        elif fs in ('ntfs', 'fat32'):
            kept.append('msftdata')
    return [f for f in FLAGS if f in kept]


def _simulate(disk, ops):
    """Returns (parts, errors, pttype).  Never raises on a bad op."""
    errors = []
    if not isinstance(disk, dict):
        return [], ['disk must be a dictionary'], None
    disk_size = disk.get('size')
    if not _is_int(disk_size) or disk_size <= 2 * ALIGN:
        return [], ['disk size is missing or too small'], disk.get('pttype')
    if not isinstance(ops, (list, tuple)):
        return _initial_parts(disk), ['operations must be a list'], disk.get('pttype')

    parts = _initial_parts(disk)
    pttype = (disk.get('pttype') or '').lower() or None
    usable_start, usable_end = ALIGN, disk_size - ALIGN

    def find(ident):
        for part in parts:
            if part['id'] == ident:
                return part
        return None

    def overlaps(start, size, ignore=None):
        for part in parts:
            if part is ignore:
                continue
            if start < part['start'] + part['size'] and part['start'] < start + size:
                return part
        return None

    def mount_taken(mount, ignore=None):
        if mount == 'Do not use':
            return None
        for part in parts:
            if part is not ignore and part['mount'] == mount:
                return part
        return None

    for index, op in enumerate(ops):
        prefix = 'Operation %d' % (index + 1)
        try:
            if not isinstance(op, dict):
                errors.append('%s: operation must be a dictionary' % prefix)
                continue
            kind = op.get('op')

            if kind == 'new_table':
                parts = []
                pttype = 'gpt'
                continue

            if kind == 'create':
                ident, start, size = op.get('id'), op.get('start'), op.get('size')
                fs = op.get('fs')
                label = op.get('label') or ''
                mount = op.get('mount') or 'Do not use'
                flags = op.get('flags') or []
                if not isinstance(ident, str) or not _ID_RE.match(ident) \
                        or ident.startswith('free@'):
                    errors.append('%s: create needs a valid id' % prefix)
                    continue
                if find(ident) is not None:
                    errors.append('%s: id "%s" is already in use' % (prefix, ident))
                    continue
                if pttype != 'gpt':
                    errors.append('%s: creating a partition requires a GPT '
                                  'partition table (queue new_table first)' % prefix)
                    continue
                if fs not in FILESYSTEMS:
                    errors.append('%s: unknown filesystem "%s"' % (prefix, fs))
                    continue
                if not _is_int(start) or not _is_int(size) or size <= 0:
                    errors.append('%s: create start and size must be positive '
                                  'byte counts' % prefix)
                    continue
                problem = (_check_flags(fs, flags) or _check_label(fs, label)
                           or _check_mount(fs, size, mount)
                           or _check_min_size(fs, size, flags))
                if problem:
                    errors.append('%s: %s' % (prefix, problem))
                    continue
                if start % ALIGN or size % ALIGN:
                    errors.append('%s: create start and size must be aligned '
                                  'to 1 MiB' % prefix)
                    continue
                if start < usable_start or start + size > usable_end:
                    errors.append('%s: partition must fit within %s..%s '
                                  '(1 MiB reserved at each end of the disk)'
                                  % (prefix, _human(usable_start),
                                     _human(usable_end)))
                    continue
                clash = overlaps(start, size)
                if clash is not None:
                    errors.append('%s: create overlaps existing partition %s; '
                                  'new partitions can only be created in '
                                  'free space' % (prefix, clash['id']))
                    continue
                taken = mount_taken(mount)
                if taken is not None:
                    errors.append('%s: mount point %s is already used by %s'
                                  % (prefix, mount, taken['id']))
                    continue
                parts.append({
                    'id': ident, 'path': '', 'start': start, 'size': size,
                    'fs': fs, 'label': label, 'partlabel': label,
                    'flags': _adjusted_type_flags(fs, list(flags)),
                    'mount': mount, 'kind': 'part', 'number': None,
                    '_uuid': '', '_partuuid': '', '_parttype': '',
                    '_mountpoints': [],
                })
                parts.sort(key=lambda p: (p['start'], p['path']))
                continue

            # Every remaining op addresses an existing simulated partition.
            if kind not in ('delete', 'format', 'resize', 'move',
                            'label', 'flags', 'mount'):
                errors.append('%s: unknown operation "%s"' % (prefix, kind))
                continue
            part = find(op.get('id')) if isinstance(op.get('id'), str) else None
            if part is None:
                errors.append('%s: partition "%s" does not exist'
                              % (prefix, op.get('id')))
                continue

            if kind == 'delete':
                parts.remove(part)

            elif kind == 'format':
                fs = op.get('fs')
                label = op.get('label') or ''
                if fs not in FILESYSTEMS:
                    errors.append('%s: unknown filesystem "%s"' % (prefix, fs))
                    continue
                flags = _adjusted_type_flags(fs, part['flags'])
                problem = (_check_label(fs, label)
                           or _check_mount(fs, part['size'], part['mount'])
                           or _check_min_size(fs, part['size'], flags))
                if problem:
                    errors.append('%s: %s' % (prefix, problem))
                    continue
                part['fs'], part['label'], part['partlabel'] = fs, label, label
                part['flags'] = flags
                part['_uuid'] = ''

            elif kind == 'resize':
                size = op.get('size')
                if not _is_int(size) or size <= 0:
                    errors.append('%s: resize size must be a positive byte '
                                  'count' % prefix)
                    continue
                if size % ALIGN:
                    errors.append('%s: resize size must be aligned to 1 MiB'
                                  % prefix)
                    continue
                if part['fs'] not in FILESYSTEMS:
                    errors.append('%s: cannot resize a partition with '
                                  'unknown filesystem "%s"' % (prefix, part['fs']))
                    continue
                if size < part['size'] and part['fs'] == 'xfs':
                    errors.append('%s: xfs filesystem cannot be shrunk '
                                  '(xfs only grows)' % prefix)
                    continue
                problem = (_check_min_size(part['fs'], size, part['flags'])
                           if part['fs'] in MIN_SIZES else None) \
                    or _check_mount(part['fs'], size, part['mount'])
                if problem:
                    errors.append('%s: %s' % (prefix, problem))
                    continue
                if part['start'] + size > usable_end:
                    errors.append('%s: resized partition would pass the end '
                                  'of the usable disk area' % prefix)
                    continue
                if size > part['size']:
                    clash = overlaps(part['start'], size, ignore=part)
                    if clash is not None:
                        errors.append('%s: %s can only grow into adjacent '
                                      'free space; %s is in the way'
                                      % (prefix, part['id'], clash['id']))
                        continue
                part['size'] = size

            elif kind == 'move':
                start = op.get('start')
                if pttype != 'gpt':
                    errors.append('%s: moving a partition requires a GPT '
                                  'partition table' % prefix)
                    continue
                if not _is_int(start):
                    errors.append('%s: move start must be a byte offset' % prefix)
                    continue
                if start % ALIGN:
                    errors.append('%s: move start must be aligned to 1 MiB'
                                  % prefix)
                    continue
                if start < usable_start or start + part['size'] > usable_end:
                    errors.append('%s: moved partition must fit within the '
                                  'usable disk area' % prefix)
                    continue
                # ignore=part: chhota move apni purani jagah se
                # overlap karta hai, woh takrao nahi hai.  GUI
                # jo move offer karta hai validate wahi qabool kare.
                clash = overlaps(start, part['size'], ignore=part)
                if clash is not None:
                    errors.append('%s: move destination overlaps %s; the '
                                  'destination must be non-overlapping free '
                                  'space' % (prefix, clash['id']))
                    continue
                part['start'] = start
                parts.sort(key=lambda p: (p['start'], p['path']))

            elif kind == 'label':
                label = op.get('label')
                if not isinstance(label, str):
                    errors.append('%s: label must be text' % prefix)
                    continue
                problem = _check_label(part['fs'], label)
                if problem:
                    errors.append('%s: %s' % (prefix, problem))
                    continue
                part['label'] = part['partlabel'] = label

            elif kind == 'flags':
                flags = op.get('flags')
                problem = _check_flags(part['fs'], flags)
                if problem:
                    errors.append('%s: %s' % (prefix, problem))
                    continue
                if pttype != 'gpt' and any(f in _GPT_ONLY_FLAGS for f in flags):
                    errors.append('%s: esp/bios_grub/msftdata/swap flags '
                                  'require a GPT partition table' % prefix)
                    continue
                problem = _check_min_size(part['fs'], part['size'], flags) \
                    if part['fs'] in MIN_SIZES else None
                if problem:
                    errors.append('%s: %s' % (prefix, problem))
                    continue
                part['flags'] = [f for f in FLAGS if f in flags]

            elif kind == 'mount':
                mount = op.get('mount')
                problem = _check_mount(part['fs'], part['size'], mount)
                if problem:
                    errors.append('%s: %s' % (prefix, problem))
                    continue
                taken = mount_taken(mount, ignore=part)
                if taken is not None:
                    errors.append('%s: mount point %s is already used by %s'
                                  % (prefix, mount, taken['id']))
                    continue
                part['mount'] = mount

        except Exception as exc:            # validate must never raise
            errors.append('%s: invalid operation (%s)' % (prefix, exc))

    return parts, errors, pttype


def validate(disk, ops):
    """Simulate ``ops`` sequentially.

    Returns ``(sim_segments, errors)``.  Invalid ops are reported and
    skipped, so later ops are simulated against the last good state.
    Never raises on a bad op.
    """
    parts, errors, _pttype = _simulate(disk, ops)
    disk_size = disk.get('size') if isinstance(disk, dict) else None
    return _with_free(parts, disk_size), errors


# --------------------------------------------------------------------------
# Privileged execution
# --------------------------------------------------------------------------

def _run(args, log, allow=(0,), input_text=None):
    """Run one list-args command; RuntimeError (with output tail) on failure."""
    log('$ ' + ' '.join(shlex.quote(str(a)) for a in args))
    env = dict(os.environ, LC_ALL='C')
    proc = subprocess.run([str(a) for a in args], input=input_text,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True, env=env)
    if proc.returncode not in allow:
        tail = (proc.stdout or '').strip()[-2000:]
        raise RuntimeError('command failed (%d): %s\n%s' % (
            proc.returncode,
            ' '.join(shlex.quote(str(a)) for a in args), tail))
    return proc


def _settle(disk_path, log):
    _run(['partprobe', disk_path], log)
    _run(['udevadm', 'settle'], log)


def _sfdisk(disk_path, log):
    proc = _run(['sfdisk', '-J', disk_path], log)
    try:
        table = json.loads(proc.stdout)['partitiontable']
    except Exception as exc:
        raise RuntimeError('could not parse sfdisk output for %s: %s'
                           % (disk_path, exc))
    return table


def _blkid_type(path, log):
    proc = _run(['blkid', '-o', 'value', '-s', 'TYPE', path], log,
                allow=(0, 2))
    return (proc.stdout or '').strip()


def _guid_for(fs, flags):
    if 'esp' in flags:
        return GUID_ESP
    if 'bios_grub' in flags:
        return GUID_BIOS_GRUB
    if 'swap' in flags or fs == 'swap':
        return GUID_SWAP
    if 'msftdata' in flags or fs in ('ntfs', 'fat32'):
        return GUID_MSFTDATA
    return GUID_LINUX


_PART_RE = re.compile(
    r'/dev/(?:(?:sd|vd|xvd|hd)[a-z]+[0-9]+'
    r'|nvme[0-9]+n[0-9]+p[0-9]+|mmcblk[0-9]+p[0-9]+)\Z')


def _check_mkfs_args(path, fs, label):
    """Refuse anything that is not exactly one partition device.

    Build 147 died with "mkfs.ext4: invalid blocks '/dev/vda3' on
    device '4G'": a size string in the device position makes mke2fs
    read the real device as its blocks-count argument.  The queue
    validation already checks labels; re-check here, at the last
    moment before a destructive command, so no caller can hand mkfs
    a size, a label or a whole disk as the device.
    """
    if not isinstance(path, str) or not _PART_RE.match(path):
        raise ValueError('refusing to format unexpected device %r' % (path,))
    problem = _check_label(fs, label or '')
    if problem:
        raise ValueError(problem)


def _mkfs(path, fs, label, log):
    if fs == 'unformatted':
        return
    _check_mkfs_args(path, fs, label)
    commands = {
        'ext4': ['mkfs.ext4', '-F'] + (['-L', label] if label else [])
                + ['--'],
        'btrfs': ['mkfs.btrfs', '-f'] + (['-L', label] if label else []),
        'xfs': ['mkfs.xfs', '-f'] + (['-L', label] if label else []),
        'fat32': ['mkfs.vfat', '-F32'] + (['-n', label] if label else []),
        'ntfs': ['mkfs.ntfs', '-Q'] + (['-L', label] if label else []),
        'swap': ['mkswap'] + (['-L', label] if label else []),
    }
    _run(commands[fs] + [path], log)


def _set_flags(disk_path, number, desired, log, only_on=False, available=None):
    """parted set/unset.  Offs first so a type-flag change (msftdata -> esp)
    is not undone by a later unset.  ``available`` limits the flags touched
    (MBR tables only understand boot/hidden)."""
    available = FLAGS if available is None else available
    if not only_on:
        for flag in available:
            if flag not in desired:
                _run(['parted', '-s', disk_path, 'set', str(number),
                      flag, 'off'], log)
    for flag in available:
        if flag in desired:
            _run(['parted', '-s', disk_path, 'set', str(number),
                  flag, 'on'], log)


class _TempMount:
    def __init__(self, path, log):
        self.path, self.log, self.point = path, log, None

    def __enter__(self):
        self.point = tempfile.mkdtemp(prefix='sadiqueos-part-')
        try:
            _run(['mount', self.path, self.point], self.log)
        except Exception:
            shutil.rmtree(self.point, ignore_errors=True)
            raise
        return self.point

    def __exit__(self, *exc):
        try:
            _run(['umount', self.point], self.log)
        finally:
            shutil.rmtree(self.point, ignore_errors=True)
        return False


def _fs_shrink(part, new_size, log):
    path, fs = part['path'], part['fs']
    if fs == 'ext4':
        _run(['e2fsck', '-f', '-y', path], log, allow=(0, 1))
        _run(['resize2fs', path, '%dK' % (new_size // 1024)], log)
    elif fs == 'ntfs':
        _run(['ntfsresize', '-f', '-s', str(new_size), path], log)
    elif fs == 'btrfs':
        with _TempMount(path, log) as point:
            _run(['btrfs', 'filesystem', 'resize', str(new_size), point], log)
    elif fs == 'fat32':
        _run(['fatresize', '-s', str(new_size), path], log)
    # swap/unformatted: nothing to shrink; swap is re-made after resizepart.


def _fs_grow(part, new_size, log):
    path, fs = part['path'], part['fs']
    if fs == 'ext4':
        _run(['resize2fs', path], log)
    elif fs == 'ntfs':
        _run(['ntfsresize', '-f', path], log)
    elif fs == 'btrfs':
        with _TempMount(path, log) as point:
            _run(['btrfs', 'filesystem', 'resize', 'max', point], log)
    elif fs == 'xfs':
        with _TempMount(path, log) as point:
            _run(['xfs_growfs', point], log)
    elif fs == 'fat32':
        _run(['fatresize', '-s', str(new_size), path], log)


def _remake_swap(part, log):
    _check_mkfs_args(part['path'], 'swap', part.get('label') or '')
    args = ['mkswap']
    if part.get('_uuid'):
        args += ['-U', part['_uuid']]
    if part.get('label'):
        args += ['-L', part['label']]
    _run(args + [part['path']], log)


_MKFS_TOOLS = {'ext4': 'mkfs.ext4', 'btrfs': 'mkfs.btrfs',
               'xfs': 'mkfs.xfs', 'fat32': 'mkfs.vfat',
               'ntfs': 'mkfs.ntfs', 'swap': 'mkswap'}
_LABEL_TOOLS = {'ext4': 'e2label', 'btrfs': 'btrfs', 'xfs': 'xfs_admin',
                'fat32': 'fatlabel', 'ntfs': 'ntfslabel',
                'swap': 'swaplabel'}


def _required_tools(ops, parts, pttype):
    """Har queued op ke tools, pehle op se pehle check karne ke liye.

    Queue aadhi apply honay ke baad missing tool (masalan fatresize)
    par rukna sab se bura natija hai: pehle ops lag chuke hotay
    hain, baqi nahi.  Is liye execute() shuru mein hi saaray tools
    ki maujoodgi verify karta hai aur kuch bhi likhne se pehle
    saaf error deta hai.
    """
    by_id = {part['id']: part for part in parts}
    tools = set()
    for op in ops:
        kind = op.get('op')
        part = by_id.get(op.get('id'))
        if kind == 'new_table':
            tools.update(('sgdisk', 'parted', 'partprobe', 'udevadm'))
        elif kind == 'create':
            tools.update(('parted', 'sfdisk', 'sgdisk',
                          'partprobe', 'udevadm'))
            if op.get('fs') in _MKFS_TOOLS:
                tools.add(_MKFS_TOOLS[op['fs']])
        elif kind == 'delete':
            tools.update(('parted', 'partprobe', 'udevadm'))
        elif kind == 'format':
            tools.add('wipefs')
            if pttype == 'gpt':
                tools.update(('sgdisk', 'parted',
                              'partprobe', 'udevadm'))
            if op.get('fs') in _MKFS_TOOLS:
                tools.add(_MKFS_TOOLS[op['fs']])
        elif kind == 'resize' and part is not None:
            tools.update(('parted', 'partprobe', 'udevadm'))
            fs = part['fs']
            if fs == 'swap':
                tools.add('mkswap')
            elif fs == 'ext4':
                tools.update(('e2fsck', 'resize2fs'))
            elif fs == 'ntfs':
                tools.add('ntfsresize')
            elif fs == 'btrfs':
                tools.update(('btrfs', 'mount', 'umount'))
            elif fs == 'fat32':
                tools.add('fatresize')
            elif fs == 'xfs':
                tools.update(('xfs_growfs', 'mount', 'umount'))
        elif kind == 'move':
            tools.update(('dd', 'sgdisk', 'sfdisk', 'blkid',
                          'partprobe', 'udevadm'))
        elif kind == 'label' and part is not None:
            if part['fs'] in _LABEL_TOOLS:
                tools.add(_LABEL_TOOLS[part['fs']])
            if pttype == 'gpt':
                tools.add('sgdisk')
        elif kind == 'flags':
            tools.update(('parted', 'partprobe', 'udevadm'))
    return tools


def execute(disk, ops, log=print):
    """Apply a validated queue to the real disk (root, live ISO).

    Re-validates first and raises ValueError if there are errors.  Any
    failing command raises RuntimeError with the command and output tail;
    operations already applied before the failure stay applied (there is
    no rollback for partition tables).  Returns
    ``{'mounts': {partition_path: mount_point}}`` for every partition
    assigned a mount point other than 'Do not use'.
    """
    _parts, errors, _pttype = _simulate(disk, ops)
    if errors:
        raise ValueError('invalid partition operations: ' + '; '.join(errors))
    disk_path = disk.get('path') or ''
    if not _DISK_RE.match(disk_path):
        raise ValueError('refusing to operate on unexpected disk path %r'
                         % disk_path)
    sector = _sector_size(disk)
    parts = _initial_parts(disk)
    pttype = (disk.get('pttype') or '').lower() or None
    missing = sorted(tool for tool in _required_tools(ops, parts, pttype)
                     if shutil.which(tool) is None)
    if missing:
        raise ValueError('missing tools for this queue: '
                         + ', '.join(missing)
                         + '; nothing was applied')

    # Never rewrite a partition that is mounted (or active swap) right now.
    touched = {op.get('id') for op in ops if isinstance(op, dict)}
    for part in parts:
        if part['_mountpoints'] and (
                part['id'] in touched
                and any(op.get('op') in ('delete', 'format', 'resize',
                                         'move', 'new_table')
                        for op in ops if isinstance(op, dict)
                        and op.get('id') == part['id'])
                or any(op.get('op') == 'new_table' for op in ops
                       if isinstance(op, dict))):
            raise ValueError(
                '%s is currently mounted (%s); unmount it before applying '
                'partition changes' % (part['path'],
                                       ', '.join(part['_mountpoints'])))

    def find(ident):
        for part in parts:
            if part['id'] == ident:
                return part
        raise RuntimeError('partition %s vanished during execution' % ident)

    for op in ops:
        kind = op['op']
        log(describe(op))

        if kind == 'new_table':
            _run(['sgdisk', '--zap-all', disk_path], log)
            _run(['parted', '-s', disk_path, 'mklabel', 'gpt'], log)
            _settle(disk_path, log)
            parts, pttype = [], 'gpt'

        elif kind == 'create':
            start, size, fs = op['start'], op['size'], op['fs']
            label = op.get('label') or ''
            flags = _adjusted_type_flags(fs, list(op.get('flags') or []))
            parted_fs = {'swap': 'linux-swap'}.get(fs, fs)
            args = ['parted', '-s', disk_path, 'unit', 'B', 'mkpart',
                    'primary']
            if fs != 'unformatted':
                args.append(parted_fs)
            args += [str(start), str(start + size - 1)]
            _run(args, log)
            _settle(disk_path, log)
            # Map the new partition by its start offset (robust vs numbering).
            table = _sfdisk(disk_path, log)
            table_sector = table.get('sectorsize') or sector
            node = None
            for entry in table.get('partitions') or []:
                if entry.get('start', -1) * table_sector == start:
                    node = entry.get('node')
                    break
            if not node or _part_number(node) is None:
                raise RuntimeError(
                    'created partition at offset %d not found in sfdisk '
                    'output for %s' % (start, disk_path))
            number = _part_number(node)
            _run(['sgdisk', '-t', '%d:%s' % (number, _guid_for(fs, flags)),
                  '-c', '%d:%s' % (number, label), disk_path], log)
            _set_flags(disk_path, number, flags, log, only_on=True)
            _settle(disk_path, log)
            _mkfs(node, fs, label, log)
            parts.append({
                'id': op['id'], 'path': node, 'start': start, 'size': size,
                'fs': fs, 'label': label, 'partlabel': label, 'flags': flags,
                'mount': op.get('mount') or 'Do not use', 'kind': 'part',
                'number': number, '_uuid': '', '_partuuid': '',
                '_parttype': _guid_for(fs, flags), '_mountpoints': [],
            })
            parts.sort(key=lambda p: p['start'])

        elif kind == 'delete':
            part = find(op['id'])
            _run(['parted', '-s', disk_path, 'rm', str(part['number'])], log)
            _settle(disk_path, log)
            parts.remove(part)

        elif kind == 'format':
            part = find(op['id'])
            fs, label = op['fs'], op.get('label') or ''
            flags = _adjusted_type_flags(fs, part['flags'])
            _run(['wipefs', '-a', part['path']], log)
            if pttype == 'gpt':
                _run(['sgdisk', '-t',
                      '%d:%s' % (part['number'], _guid_for(fs, flags)),
                      '-c', '%d:%s' % (part['number'], label), disk_path],
                     log)
                _set_flags(disk_path, part['number'], flags, log)
                _settle(disk_path, log)
            _mkfs(part['path'], fs, label, log)
            part.update(fs=fs, label=label, partlabel=label, flags=flags,
                        _uuid='')

        elif kind == 'resize':
            part = find(op['id'])
            new_size = op['size']
            if new_size < part['size']:
                _fs_shrink(part, new_size, log)
                _run(['parted', '-s', disk_path, 'unit', 'B', 'resizepart',
                      str(part['number']),
                      str(part['start'] + new_size - 1)], log)
                _settle(disk_path, log)
                if part['fs'] == 'swap':
                    _remake_swap(part, log)
            elif new_size > part['size']:
                _run(['parted', '-s', disk_path, 'unit', 'B', 'resizepart',
                      str(part['number']),
                      str(part['start'] + new_size - 1)], log)
                _settle(disk_path, log)
                if part['fs'] == 'swap':
                    _remake_swap(part, log)
                else:
                    _fs_grow(part, new_size, log)
            part['size'] = new_size

        elif kind == 'move':
            part = find(op['id'])
            new_start = op['start']
            table = _sfdisk(disk_path, log)
            table_sector = table.get('sectorsize') or sector
            entry = next((e for e in table.get('partitions') or []
                          if e.get('node') == part['path']), {})
            type_guid = entry.get('type') or part['_parttype'] \
                or _guid_for(part['fs'], part['flags'])
            uuid = entry.get('uuid') or part['_partuuid']
            name = entry.get('name')
            if name is None:
                name = part['partlabel']
            before_type = _blkid_type(part['path'], log)
            # Destination is validated non-overlapping, so a plain copy is
            # safe.  seek/count are bytes via seek_bytes/count_bytes.
            _run(['dd', 'if=%s' % part['path'], 'of=%s' % disk_path,
                  'bs=4M', 'seek=%d' % new_start, 'count=%d' % part['size'],
                  'iflag=count_bytes', 'oflag=seek_bytes',
                  'conv=fsync,notrunc', 'status=none'], log)
            number = part['number']
            first = new_start // table_sector
            last = (new_start + part['size']) // table_sector - 1
            args = ['sgdisk', '-d', str(number),
                    '-n', '%d:%d:%d' % (number, first, last),
                    '-t', '%d:%s' % (number, type_guid)]
            if uuid:
                args += ['-u', '%d:%s' % (number, uuid)]
            args += ['-c', '%d:%s' % (number, name), disk_path]
            _run(args, log)
            _settle(disk_path, log)
            after_type = _blkid_type(part['path'], log)
            if after_type != before_type:
                raise RuntimeError(
                    'move of %s changed filesystem type (%r -> %r); '
                    'partition table entry was rewritten at offset %d'
                    % (part['path'], before_type, after_type, new_start))
            part['start'] = new_start
            parts.sort(key=lambda p: p['start'])

        elif kind == 'label':
            part = find(op['id'])
            label, path, fs = op['label'], part['path'], part['fs']
            if fs == 'ext4':
                _run(['e2label', path, label], log)
            elif fs == 'btrfs':
                _run(['btrfs', 'filesystem', 'label', path, label], log)
            elif fs == 'xfs':
                _run(['xfs_admin', '-L', label, path], log)
            elif fs == 'fat32':
                _run(['fatlabel', path, label], log)
            elif fs == 'ntfs':
                _run(['ntfslabel', path, label], log)
            elif fs == 'swap':
                _run(['swaplabel', '-L', label, path], log)
            if pttype == 'gpt':
                _run(['sgdisk', '-c', '%d:%s' % (part['number'], label),
                      disk_path], log)
            part['label'] = part['partlabel'] = label

        elif kind == 'flags':
            part = find(op['id'])
            _set_flags(disk_path, part['number'], list(op['flags']), log,
                       available=FLAGS if pttype == 'gpt'
                       else ['boot', 'hidden'])
            _settle(disk_path, log)
            part['flags'] = [f for f in FLAGS if f in op['flags']]

        elif kind == 'mount':
            find(op['id'])['mount'] = op['mount']

    return {'mounts': {p['path']: p['mount'] for p in parts
                       if p['path'] and p['mount'] != 'Do not use'}}
