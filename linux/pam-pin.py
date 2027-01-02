#!/usr/bin/python3 -I
"""SadiqueOS PIN verification helper for pam_exec.

Installed as /usr/local/sbin/sadique-pam-pin and wired into the
installed system's /etc/pam.d/lightdm by the installer backend:

    auth sufficient pam_exec.so expose_authtok quiet /usr/local/sbin/sadique-pam-pin
    @include common-auth

pam_exec passes the entered secret on stdin and the account name in
PAM_USER.  Only an exact 4-digit token is treated as a PIN attempt;
anything else (the real password, which is at least 10 characters)
fails here immediately so pam_unix verifies it as before.  A wrong
PIN also falls through to pam_unix, which rejects it like a wrong
password.  Brute-force lockout lives HERE, not only in the greeter
UI: 5 wrong PINs lock PIN sign-in, doubling from 5 minutes (cap
60), persisted in a root-owned state file beside the record, so
restarting LightDM or using another greeter cannot reset the
counter for a 4-digit secret.  The password path is never locked
by this helper.  A password-verified PIN reset replaces the
record, and a changed record clears the lock.  The record itself
is the salted scrypt file at /var/lib/sadique/pin/<username>.json
(root:lightdm 0660, directory 0770).

Exit 0 = PIN correct, exit 1 = anything else.  Nothing is printed,
so no PIN, hash or username detail can leak into logs.
"""
import base64, binascii, fcntl, hashlib, hmac, json, os, pwd, re, stat, sys, time

PIN_DIR = '/var/lib/sadique/pin'
RECORD_MAX_BYTES = 4096
USERNAME_RE = re.compile(r'^[a-z_][a-z0-9_-]{0,31}$')
NOLOGIN_SHELLS = {'/usr/sbin/nologin', '/sbin/nologin', '/bin/false',
                  '/usr/bin/false'}


def _scrypt(pin, salt, n, r, p):
    maxmem = 128 * n * r * p + 1024 * 1024
    return hashlib.scrypt(pin.encode(), salt=salt, n=n, r=r, p=p,
                          dklen=32, maxmem=maxmem)


def _dummy(pin):
    """Burn the same scrypt work as a real check (timing oracle)."""
    try:
        _scrypt(pin, b'\0' * 16, 32768, 8, 1)
    except (ValueError, MemoryError):
        pass


def _record_owners():
    # Installer backend writes the record as root; the greeter's
    # password-verified PIN reset replaces it as the lightdm user.
    owners = {0}
    try:
        owners.add(pwd.getpwnam('lightdm').pw_uid)
    except KeyError:
        pass
    return owners


def _load_record(path, username):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) \
                or info.st_uid not in _record_owners() \
                or info.st_mode & 0o007 or info.st_size > RECORD_MAX_BYTES:
            return None
        data = os.read(fd, RECORD_MAX_BYTES + 1)
    finally:
        os.close(fd)
    record = json.loads(data.decode('utf-8'))
    if not isinstance(record, dict) or record.get('kdf') != 'scrypt':
        return None
    if record.get('username', username) != username:
        return None
    n, r, p = record.get('n'), record.get('r'), record.get('p')
    for value in (n, r, p):
        if not isinstance(value, int) or isinstance(value, bool):
            return None
    # Same bounds the installer backend enforces, so a tampered record
    # cannot make this root helper burn unbounded CPU or memory.
    if not (16384 <= n <= 262144 and n & (n - 1) == 0
            and 1 <= r <= 16 and 1 <= p <= 4 and n * r * p <= 2 ** 21):
        return None
    salt = base64.b64decode(record['salt'].encode('ascii'), validate=True)
    digest = base64.b64decode(record['hash'].encode('ascii'), validate=True)
    if not 16 <= len(salt) <= 32 or len(digest) != 32:
        return None
    return salt, digest, n, r, p, info.st_mtime_ns


MAX_FAILS = 5
LOCK_BASE_SECONDS = 300
LOCK_CAP_SECONDS = 3600


class _LockState:
    """Persisted wrong-PIN counter beside the record.

    Held under an exclusive flock for the whole check so parallel
    PAM attempts cannot race the counter (and are serialised
    through the scrypt work).  If the state file cannot be opened
    (read-only filesystem), verification proceeds without lockout
    rather than locking the user out of PIN sign-in entirely.
    """

    def __init__(self, pin_dir, username, record_mtime_ns):
        self.fd = None
        self.state = {'fails': 0, 'locks': 0, 'locked_until': 0,
                      'record_mtime_ns': record_mtime_ns}
        path = os.path.join(pin_dir, '.pin-lock-' + username + '.json')
        try:
            self.fd = os.open(path, os.O_RDWR | os.O_CREAT
                              | os.O_NOFOLLOW, 0o600)
            fcntl.flock(self.fd, fcntl.LOCK_EX)
            raw = os.read(self.fd, 4096)
            saved = json.loads(raw.decode('utf-8')) if raw else None
            if isinstance(saved, dict) \
                    and saved.get('record_mtime_ns') == record_mtime_ns:
                for key in ('fails', 'locks'):
                    value = saved.get(key)
                    if isinstance(value, int) and not isinstance(value, bool) \
                            and 0 <= value <= 1000:
                        self.state[key] = value
                until = saved.get('locked_until')
                if isinstance(until, (int, float)) \
                        and not isinstance(until, bool):
                    self.state['locked_until'] = float(until)
            # A replaced record (password-verified PIN reset) starts
            # with a clean counter: the state above stays default.
        except (OSError, ValueError, UnicodeDecodeError):
            if self.fd is not None:
                try:
                    os.close(self.fd)
                except OSError:
                    pass
                self.fd = None

    def locked(self):
        return time.time() < self.state['locked_until']

    def record_result(self, ok):
        if ok:
            self.state.update(fails=0, locks=0, locked_until=0)
        else:
            self.state['fails'] += 1
            if self.state['fails'] >= MAX_FAILS:
                wait = min(LOCK_CAP_SECONDS,
                           LOCK_BASE_SECONDS * (2 ** self.state['locks']))
                self.state['locked_until'] = time.time() + wait
                self.state['locks'] += 1
                self.state['fails'] = 0
        self._save()

    def _save(self):
        if self.fd is None:
            return
        try:
            os.lseek(self.fd, 0, os.SEEK_SET)
            os.ftruncate(self.fd, 0)
            data = json.dumps(self.state).encode()
            while data:
                data = data[os.write(self.fd, data):]
            os.fsync(self.fd)
        except OSError:
            pass

    def close(self):
        if self.fd is not None:
            try:
                os.close(self.fd)   # closing releases the flock
            except OSError:
                pass
            self.fd = None


def verify(username, token, pin_dir=PIN_DIR):
    if not isinstance(username, str) or not USERNAME_RE.match(username):
        return False
    if not (isinstance(token, str) and len(token) == 4
            and token.isascii() and token.isdigit()):
        return False
    try:
        entry = pwd.getpwnam(username)
    except KeyError:
        _dummy(token)
        return False
    if entry.pw_uid < 1000 or entry.pw_shell in NOLOGIN_SHELLS:
        _dummy(token)
        return False
    try:
        loaded = _load_record(os.path.join(pin_dir, username + '.json'),
                              username)
    except (OSError, ValueError, KeyError, binascii.Error,
            UnicodeDecodeError, AttributeError):
        loaded = None
    if loaded is None:
        _dummy(token)
        return False
    salt, digest, n, r, p, record_mtime_ns = loaded
    lock = _LockState(pin_dir, username, record_mtime_ns)
    try:
        if lock.locked():
            _dummy(token)
            return False
        try:
            candidate = _scrypt(token, salt, n, r, p)
        except (ValueError, MemoryError):
            return False
        ok = hmac.compare_digest(candidate, digest)
        lock.record_result(ok)
        return ok
    finally:
        lock.close()


def main():
    # Only ever answer for the LightDM service this was wired into.
    if os.environ.get('PAM_SERVICE', 'lightdm') != 'lightdm':
        return 1
    # pam_exec expose_authtok writes the secret plus a trailing NUL.
    token = sys.stdin.buffer.read(512).rstrip(b'\0\r\n')
    try:
        token = token.decode('ascii')
    except UnicodeDecodeError:
        return 1
    return 0 if verify(os.environ.get('PAM_USER', ''), token) else 1


if __name__ == '__main__':
    sys.exit(main())
