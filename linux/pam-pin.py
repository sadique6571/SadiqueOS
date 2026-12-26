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
password.  Brute-force lockout is the greeter's job (5 wrong PINs,
doubling from 5 minutes); this helper only answers yes/no against
the salted scrypt record at /var/lib/sadique/pin/<username>.json
(root:lightdm 0660, directory 0770).

Exit 0 = PIN correct, exit 1 = anything else.  Nothing is printed,
so no PIN, hash or username detail can leak into logs.
"""
import base64, binascii, hashlib, hmac, json, os, pwd, re, stat, sys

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
    return salt, digest, n, r, p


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
    salt, digest, n, r, p = loaded
    try:
        candidate = _scrypt(token, salt, n, r, p)
    except (ValueError, MemoryError):
        return False
    return hmac.compare_digest(candidate, digest)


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
