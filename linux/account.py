#!/usr/bin/python3
"""SadiqueOS installer account backend.

The installer GUI hands the chosen account to the privileged deploy
helper as a 0600 JSON payload at $XDG_RUNTIME_DIR/sadique-account.json
(fallback /tmp): username, display name, avatar PNG (base64) and an
optional salted-scrypt PIN record.  The plain PIN and password are
never in the payload; the password still travels on stdin only.

This module is the root side of that handoff.  deploy.py uses it to
locate and validate the payload before any disk is touched, then
copy-system.sh runs ``account.py apply <target> <payload>`` (password
on stdin) once the target filesystem is mounted.  Apply creates the
chosen user in the target, installs the avatar (AccountsService icon
+ ~/.face), stores the PIN record at
/var/lib/sadique/pin/<username>.json (root:lightdm 0660, directory
0770) and inserts the pam_exec PIN helper into the target's
/etc/pam.d/lightdm ahead of common-auth, so a PIN is tried first and
the normal password remains the fallback.

Everything in the payload is treated as untrusted input to a root
process: strict username/display-name charsets, bounded avatar and
scrypt parameters, no shell anywhere (argv lists only), symlink-safe
file writes inside the target.
"""
import base64, binascii, json, os, re, stat, subprocess, sys
from pathlib import Path

PAYLOAD_NAME = 'sadique-account.json'
PAYLOAD_MAX_BYTES = 4 * 1024 * 1024
AVATAR_MAX_BYTES = 2 * 1024 * 1024
USERNAME_RE = re.compile(r'^[a-z_][a-z0-9_-]{0,31}$')
# Display names come from the username (capitalised words), so a tight
# charset is enough and keeps GECOS/passwd fields unbreakable.
DISPLAY_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._'’-]{0,63}$")
RESERVED_USERNAMES = {'root', 'daemon', 'bin', 'sys', 'sync', 'games',
    'man', 'lp', 'mail', 'news', 'uucp', 'proxy', 'www-data', 'backup',
    'list', 'irc', 'gnats', 'nobody', 'systemd-network',
    'systemd-resolve', 'systemd-timesync', 'messagebus', 'lightdm',
    'sshd', 'casper', 'ubuntu', 'admin', 'administrator'}
PAM_PIN_HELPER = '/usr/local/sbin/sadique-pam-pin'
PAM_PIN_LINE = ('auth sufficient pam_exec.so expose_authtok quiet '
                + PAM_PIN_HELPER)


class AccountError(ValueError):
    pass


def validate_username(name):
    if not isinstance(name, str) or not USERNAME_RE.match(name):
        raise AccountError('Invalid username')
    if name in RESERVED_USERNAMES:
        raise AccountError('Username is reserved: ' + name)
    return name


def validate_display_name(name):
    if not isinstance(name, str) or not DISPLAY_RE.match(name):
        raise AccountError('Invalid display name')
    return name


def _b64decode(value, what):
    if not isinstance(value, str):
        raise AccountError('Invalid ' + what)
    try:
        return base64.b64decode(value.encode('ascii'), validate=True)
    except (binascii.Error, UnicodeEncodeError, ValueError):
        raise AccountError('Invalid ' + what)


def validate_pin_record(record, username):
    """Return the canonical PIN record, or raise AccountError.

    Accepts the installer's record and the greeter's reset record
    (which adds version/username).  Parameter bounds keep a tampered
    record from turning the PAM helper into a CPU/memory DoS.
    """
    if not isinstance(record, dict):
        raise AccountError('Invalid PIN record')
    if record.get('kdf') != 'scrypt':
        raise AccountError('Invalid PIN record')
    if record.get('username', username) != username:
        raise AccountError('PIN record username mismatch')
    n, r, p = record.get('n'), record.get('r'), record.get('p')
    for value in (n, r, p):
        if not isinstance(value, int) or isinstance(value, bool):
            raise AccountError('Invalid PIN record parameters')
    if not (16384 <= n <= 262144 and n & (n - 1) == 0
            and 1 <= r <= 16 and 1 <= p <= 4 and n * r * p <= 2 ** 21):
        raise AccountError('PIN record parameters out of range')
    salt = _b64decode(record.get('salt'), 'PIN salt')
    digest = _b64decode(record.get('hash'), 'PIN hash')
    if not 16 <= len(salt) <= 32 or len(digest) != 32:
        raise AccountError('Invalid PIN record lengths')
    return {'version': 1, 'username': username, 'kdf': 'scrypt',
            'n': n, 'r': r, 'p': p,
            'salt': base64.b64encode(salt).decode(),
            'hash': base64.b64encode(digest).decode()}


def validate_avatar(value):
    data = _b64decode(value, 'avatar')
    if not 33 <= len(data) <= AVATAR_MAX_BYTES:
        raise AccountError('Avatar size out of range')
    if data[:8] != b'\x89PNG\r\n\x1a\n' or data[12:16] != b'IHDR':
        raise AccountError('Avatar is not a PNG')
    width = int.from_bytes(data[16:20], 'big')
    height = int.from_bytes(data[20:24], 'big')
    if not (16 <= width <= 1024 and 16 <= height <= 1024):
        raise AccountError('Avatar dimensions out of range')
    if b'IEND' not in data[-16:]:
        raise AccountError('Avatar PNG is truncated')
    return data


def validate_payload(obj):
    if not isinstance(obj, dict) or obj.get('version') != 1:
        raise AccountError('Unsupported account payload')
    username = validate_username(obj.get('username'))
    display = validate_display_name(obj.get('display_name'))
    avatar = validate_avatar(obj.get('avatar_png_base64'))
    pin = obj.get('pin')
    pin = validate_pin_record(pin, username) if pin is not None else None
    return {'username': username, 'display_name': display,
            'avatar_png': avatar, 'pin': pin}


def load_payload(path, expect_uid=None):
    """Read and validate the payload file without following symlinks."""
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise AccountError('Account payload is not a regular file')
        if info.st_mode & 0o077:
            raise AccountError('Account payload permissions are too open')
        if expect_uid is not None and info.st_uid != expect_uid:
            raise AccountError('Account payload owner mismatch')
        if info.st_size > PAYLOAD_MAX_BYTES:
            raise AccountError('Account payload is too large')
        chunks = []
        while True:
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            chunks.append(chunk)
            if sum(len(c) for c in chunks) > PAYLOAD_MAX_BYTES:
                raise AccountError('Account payload is too large')
    finally:
        os.close(fd)
    try:
        obj = json.loads(b''.join(chunks).decode('utf-8'))
    except (UnicodeDecodeError, ValueError):
        raise AccountError('Account payload is not valid JSON')
    return validate_payload(obj)


def find_payload(env=None):
    """Locate the payload deploy.py should consume, or return None.

    deploy runs under sudo, so XDG_RUNTIME_DIR is not in its
    environment; the live user's runtime dir is derived from
    SUDO_UID.  Only the two paths the installer writes are accepted.
    """
    env = os.environ if env is None else env
    candidates = []
    sudo_uid = env.get('SUDO_UID', '')
    if sudo_uid.isdigit():
        candidates.append('/run/user/%s/%s' % (sudo_uid, PAYLOAD_NAME))
    candidates.append('/tmp/' + PAYLOAD_NAME)
    for path in candidates:
        try:
            info = os.lstat(path)
        except OSError:
            continue
        if stat.S_ISREG(info.st_mode):
            return path
    return None


def _parse_passwd(path):
    users = {}
    for line in Path(path).read_text(errors='replace').splitlines():
        fields = line.split(':')
        if len(fields) >= 7 and fields[2].isdigit() and fields[3].isdigit():
            users[fields[0]] = {'uid': int(fields[2]),
                                'gid': int(fields[3]),
                                'home': fields[5], 'shell': fields[6]}
    return users


def _parse_group(path):
    groups = {}
    for line in Path(path).read_text(errors='replace').splitlines():
        fields = line.split(':')
        if len(fields) >= 3 and fields[2].isdigit():
            groups[fields[0]] = int(fields[2])
    return groups


def check_username_available(username, passwd_path='/etc/passwd',
                             group_path='/etc/group'):
    """Pre-flight against the live system (same image as the target).

    A normal user in the live passwd is the casper live account, so
    choosing that name for the installed system is fine; system
    accounts/groups (uid/gid < 1000) are not.
    """
    validate_username(username)
    users = _parse_passwd(passwd_path)
    if username in users and users[username]['uid'] < 1000:
        raise AccountError('Username is a system account: ' + username)
    groups = _parse_group(group_path)
    if username in groups and groups[username] < 1000:
        raise AccountError('Username is a system group: ' + username)


def _ensure_dir(path, mode, uid, gid):
    path = Path(path)
    try:
        info = os.lstat(path)
    except FileNotFoundError:
        os.mkdir(path, 0o700)
        info = os.lstat(path)
    if not stat.S_ISDIR(info.st_mode):
        raise AccountError('Not a directory: ' + str(path))
    # Ownership needs privilege.  The apply backend normally runs as root
    # (via sudo/copy-system), where this always succeeds; a non-root run
    # (tests, dry environments) must not abort setup over an EPERM chown
    # -- the directory still gets its mode, and root-owned layouts are
    # only ever produced when the caller actually is root.
    try:
        os.chown(path, uid, gid)
    except PermissionError:
        pass
    os.chmod(path, mode)


def _write_file(path, data, mode, uid, gid):
    """Atomic, symlink-safe write inside the target."""
    path = Path(path)
    tmp = path.parent / ('.' + path.name + '.tmp')
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL
                 | os.O_NOFOLLOW, 0o600)
    try:
        # See _ensure_dir: ownership needs privilege; skip EPERM on an
        # unprivileged run instead of failing the whole apply.
        try:
            os.fchown(fd, uid, gid)
        except PermissionError:
            pass
        os.fchmod(fd, mode)
        view = memoryview(data)
        while view:
            view = view[os.write(fd, view):]
        os.fsync(fd)
    finally:
        os.close(fd)
    os.replace(tmp, path)
    dir_fd = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(dir_fd)
    finally:
        os.close(dir_fd)


def edit_pam_lightdm(text):
    """Insert the PIN helper ahead of common-auth (idempotent).

    It must stay after pam_nologin / the root check that precede the
    include in Ubuntu's lightdm stack, and before pam_unix so a PIN
    is verified first; `sufficient` plus a failing helper leaves the
    password path untouched.
    """
    if 'sadique-pam-pin' in text:
        return text
    lines = text.splitlines()
    insert_at = None
    for index, line in enumerate(lines):
        stripped = line.strip()
        if (re.match(r'@include\s+common-auth\b', stripped)
                or re.match(r'auth\s+include\s+common-auth\b', stripped)):
            insert_at = index
            break
    if insert_at is None:
        for index, line in enumerate(lines):
            if re.match(r'auth\s+\S+\s+pam_unix\.so\b', line.strip()):
                insert_at = index
                break
    if insert_at is None:
        insert_at = 1 if lines and lines[0].startswith('#%PAM') else 0
    lines.insert(insert_at, PAM_PIN_LINE)
    return '\n'.join(lines) + '\n'


def _run(runner, argv, input_bytes=None):
    result = runner(argv, input_bytes)
    if result.returncode != 0:
        raise AccountError('Command failed: ' + ' '.join(argv[2:3] or argv))
    return result


def _default_runner(argv, input_bytes):
    return subprocess.run(argv, input=input_bytes,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT)


def apply_account(target, payload, password, runner=None):
    """Create the chosen account inside the mounted target root."""
    runner = runner or _default_runner
    target = Path(target)
    if not target.is_dir() or target.is_symlink():
        raise AccountError('Invalid target directory')
    username = payload['username']
    if (not isinstance(password, str) or len(password) < 10
            or any(c in password for c in '\r\n:\0')):
        raise AccountError('Invalid password')
    helper = target / PAM_PIN_HELPER.lstrip('/')
    if not helper.is_file() or helper.is_symlink() \
            or not os.access(helper, os.X_OK):
        raise AccountError('PIN helper missing from target image')
    users = _parse_passwd(target / 'etc/passwd')
    groups = _parse_group(target / 'etc/group')
    if username in users or username in groups:
        raise AccountError('Username already exists in target: ' + username)
    for group in ('sudo', 'audio', 'video', 'lightdm'):
        if group not in groups:
            raise AccountError('Required group missing in target: ' + group)

    _run(runner, ['chroot', str(target), 'useradd', '-c',
                  payload['display_name'], '-m', '-s', '/bin/bash',
                  '-G', 'sudo,audio,video', username])
    _run(runner, ['chroot', str(target), 'chpasswd'],
         ('%s:%s\n' % (username, password)).encode())

    entry = _parse_passwd(target / 'etc/passwd').get(username)
    if entry is None or entry['uid'] < 1000 \
            or entry['home'] != '/home/' + username:
        raise AccountError('Created account looks wrong: ' + username)
    uid, gid = entry['uid'], entry['gid']
    home = target / 'home' / username
    info = os.lstat(home)
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != uid:
        raise AccountError('Home directory looks wrong: ' + username)

    avatar = payload['avatar_png']
    _write_file(home / '.face', avatar, 0o644, uid, gid)
    accounts = target / 'var/lib/AccountsService'
    _ensure_dir(target / 'var/lib', 0o755, 0, 0)
    _ensure_dir(accounts, 0o755, 0, 0)
    _ensure_dir(accounts / 'users', 0o755, 0, 0)
    _ensure_dir(accounts / 'icons', 0o755, 0, 0)
    icon_path = '/var/lib/AccountsService/icons/' + username
    _write_file(accounts / 'icons' / username, avatar, 0o644, 0, 0)
    _write_file(accounts / 'users' / username,
                ('[User]\nSession=sadique\nXSession=sadique\n'
                 'SystemAccount=false\nIcon=%s\n' % icon_path).encode(),
                0o600, 0, 0)

    # PIN record directory exists even without a PIN, so the greeter's
    # password-verified PIN reset can create the record later.
    _ensure_dir(target / 'var/lib/sadique', 0o755, 0, 0)
    pin_dir = target / 'var/lib/sadique/pin'
    _ensure_dir(pin_dir, 0o770, 0, groups['lightdm'])
    pin_file = pin_dir / (username + '.json')
    if payload['pin'] is not None:
        _write_file(pin_file, json.dumps(payload['pin']).encode(),
                    0o660, 0, groups['lightdm'])
    elif os.path.lexists(pin_file):
        os.unlink(pin_file)

    pam_path = target / 'etc/pam.d/lightdm'
    if not pam_path.is_file() or pam_path.is_symlink():
        raise AccountError('Target has no /etc/pam.d/lightdm')
    pam_info = os.lstat(pam_path)
    _write_file(pam_path,
                edit_pam_lightdm(pam_path.read_text()).encode(),
                stat.S_IMODE(pam_info.st_mode), 0, 0)

    _run(runner, ['chroot', str(target), 'runuser', '-u', username,
                  '--', 'test', '-x', '/usr/local/bin/sadique-session'])
    return username


def main(argv):
    if len(argv) != 4 or argv[1] != 'apply':
        print('usage: account.py apply <target> <payload>', file=sys.stderr)
        return 2
    password = sys.stdin.readline().rstrip('\n').rstrip('\r')
    sudo_uid = os.environ.get('SUDO_UID', '')
    try:
        payload = load_payload(
            argv[3],
            expect_uid=int(sudo_uid) if sudo_uid.isdigit() else None)
        username = apply_account(argv[2], payload, password)
    except (AccountError, OSError) as exc:
        print('Account setup failed: %s' % exc, file=sys.stderr)
        return 1
    print('Account %s created' % username)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
