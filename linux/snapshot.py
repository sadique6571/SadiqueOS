#!/usr/bin/python3
"""SadiqueOS restore-point helper (root for create/delete).

Btrfs root  -> read-only subvolume snapshot under /.snapshots.
Ext4 root   -> restore-point archive (system config + package list)
               under /var/lib/sadique/snapshots, root-only.  That is
               deliberately NOT sold as a bootable rollback: rolling
               the whole OS back is a live-USB reinstall's job, and
               `rollback` here prints that plan instead of pretending.

Nothing here ever deletes outside its own snapshot store, and names
are strictly validated so a crafted name cannot escape the store.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import time
from pathlib import Path

sys.path.insert(0, '/usr/local/bin')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import system_tools as tools

NAME_RE = re.compile(r'^sadique-\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2}$')
ARCHIVE_STORE = Path(os.environ.get('SADIQUE_SNAPSHOT_STORE',
                                    '/var/lib/sadique/snapshots'))
BTRFS_STORE = Path('/.snapshots')


def root_fstype():
    try:
        out = subprocess.run(['findmnt', '-no', 'FSTYPE', '/'],
                             capture_output=True, text=True, timeout=5)
        return out.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ''


def capability():
    return tools.snapshot_capability(
        root_fstype(), has_timeshift=bool(shutil.which('timeshift')),
        has_btrfs=bool(shutil.which('btrfs')))


def store():
    return BTRFS_STORE if capability()['kind'] == 'btrfs' else ARCHIVE_STORE


def list_snapshots():
    base = store()
    items = []
    if base.is_dir():
        for child in sorted(base.iterdir(), reverse=True):
            if NAME_RE.match(child.name) and not child.is_symlink():
                items.append({'name': child.name,
                              'created': time.strftime(
                                  '%Y-%m-%d %H:%M',
                                  time.localtime(child.stat().st_mtime)),
                              'kind': capability()['kind']})
    return items


def _require_root(action):
    if os.getuid() != 0 and not os.environ.get('SADIQUE_SNAPSHOT_STORE'):
        raise SystemExit('Restore point %s needs administrator rights '
                         '(run with sudo).' % action)


def create(comment=''):
    _require_root('creation')
    name = tools.snapshot_name()
    cap = capability()
    if cap['kind'] == 'btrfs':
        BTRFS_STORE.mkdir(parents=True, exist_ok=True)
        subprocess.run(['btrfs', 'subvolume', 'snapshot', '-r', '/',
                        str(BTRFS_STORE / name)], check=True)
    else:
        ARCHIVE_STORE.mkdir(parents=True, exist_ok=True)
        os.chmod(ARCHIVE_STORE, 0o700)
        target = ARCHIVE_STORE / name
        target.mkdir(mode=0o700)
        sources = [p for p in os.environ.get(
            'SADIQUE_SNAPSHOT_SOURCES',
            '/etc:/usr/local/share/sadique').split(':') if Path(p).exists()]
        with tarfile.open(target / 'system-config.tar.gz', 'w:gz') as tar:
            for source in sources:
                tar.add(source, arcname=source.lstrip('/'),
                        recursive=True)
        os.chmod(target / 'system-config.tar.gz', 0o600)
        try:
            packages = subprocess.run(['dpkg-query', '-W'],
                                      capture_output=True, text=True,
                                      timeout=30).stdout
        except (OSError, subprocess.SubprocessError):
            packages = ''
        (target / 'packages.txt').write_text(packages)
        (target / 'manifest.json').write_text(json.dumps({
            'name': name, 'kind': cap['kind'], 'comment': comment[:200],
            'bootable': cap['bootable'],
            'created': time.strftime('%Y-%m-%dT%H:%M:%S%z')}, indent=2))
    print(name)
    return name


def delete(name):
    _require_root('deletion')
    if not NAME_RE.match(name or ''):
        raise SystemExit('Invalid restore point name.')
    target = store() / name
    if target.is_symlink() or not target.exists():
        raise SystemExit('Restore point not found.')
    if capability()['kind'] == 'btrfs':
        subprocess.run(['btrfs', 'subvolume', 'delete', str(target)],
                       check=True)
    else:
        shutil.rmtree(target)
    print('deleted', name)


def rollback_plan(name):
    if not NAME_RE.match(name or ''):
        raise SystemExit('Invalid restore point name.')
    cap = capability()
    if cap['kind'] == 'btrfs':
        print('Btrfs rollback for %s:\n'
              '1. Boot the SadiqueOS live USB.\n'
              '2. In the live system, mount the root partition and '
              'replace the @ subvolume with /.snapshots/%s.\n'
              '3. Restart into SadiqueOS. Your /home is not touched.'
              % (name, name))
    else:
        print('Restore point %s holds system settings and the package '
              'list. Rolling the whole OS back is done from the '
              'live USB:\n'
              '1. Boot the SadiqueOS live USB.\n'
              '2. Choose "Keep my files" (backs up /home first) or '
              '"Erase everything".\n'
              '3. After reinstall, this restore point can re-apply '
              'settings from %s/%s/system-config.tar.gz.'
              % (name, ARCHIVE_STORE, name))


def main(argv):
    if not argv or argv[0] == 'list':
        print(json.dumps({'capability': capability(),
                          'snapshots': list_snapshots()}, indent=2))
    elif argv[0] == 'create':
        create(' '.join(argv[1:]))
    elif argv[0] == 'delete' and len(argv) == 2:
        delete(argv[1])
    elif argv[0] == 'rollback' and len(argv) == 2:
        rollback_plan(argv[1])
    elif argv[0] == 'capability':
        print(json.dumps(capability(), indent=2))
    else:
        raise SystemExit('usage: sadique-snapshot '
                         '[list|create [comment]|delete NAME|'
                         'rollback NAME|capability]')


if __name__ == '__main__':
    main(sys.argv[1:])
