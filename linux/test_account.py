#!/usr/bin/python3
"""Backend/PAM tests: account payload validation, target apply with a
stubbed chroot runner, and the pam_exec PIN helper.  No root, disk or
LightDM needed:  python3 linux/test_account.py
"""
import base64, hashlib, importlib.util, json, os, secrets, stat
import sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import account


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


pam_pin = _load('pam_pin', 'pam-pin.py')


def png_bytes(width=256, height=256):
    ihdr = (width.to_bytes(4, 'big') + height.to_bytes(4, 'big')
            + b'\x08\x06\0\0\0')
    return (b'\x89PNG\r\n\x1a\n' + len(ihdr).to_bytes(4, 'big')
            + b'IHDR' + ihdr + b'\0\0\0\0'
            + b'\0\0\0\0IEND\xaeB`\x82')


def pin_record(pin='1357'):
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(pin.encode(), salt=salt, n=32768, r=8, p=1,
                            dklen=32, maxmem=64 * 1024 * 1024)
    return {'kdf': 'scrypt', 'n': 32768, 'r': 8, 'p': 1,
            'salt': base64.b64encode(salt).decode(),
            'hash': base64.b64encode(digest).decode()}


def payload_obj(**overrides):
    obj = {'version': 1, 'username': 'ali_raza',
            'display_name': 'Ali Raza',
            'avatar_png_base64': base64.b64encode(png_bytes()).decode(),
            'pin': pin_record()}
    obj.update(overrides)
    return obj


class ValidationTest(unittest.TestCase):
    def test_valid_payload(self):
        payload = account.validate_payload(payload_obj())
        self.assertEqual(payload['username'], 'ali_raza')
        self.assertEqual(payload['pin']['username'], 'ali_raza')
        self.assertEqual(payload['pin']['version'], 1)

    def test_no_pin(self):
        self.assertIsNone(account.validate_payload(
            payload_obj(pin=None))['pin'])

    def test_username_injection_rejected(self):
        for bad in ('../root', 'a;rm -rf /', 'a b', 'Ali', '-ali',
                    'a/b', 'a:b', 'a\nb', '', 'x' * 33, 'root',
                    'lightdm', 'www-data', '$(id)', 'a`id`'):
            with self.assertRaises(account.AccountError, msg=bad):
                account.validate_payload(payload_obj(username=bad))

    def test_display_name_injection_rejected(self):
        for bad in ('Ali:root', 'Ali\nroot', 'Ali,admin', '', '<script>'):
            with self.assertRaises(account.AccountError, msg=bad):
                account.validate_payload(payload_obj(display_name=bad))

    def test_avatar_rejected(self):
        for bad in ('not-base64!!',
                    base64.b64encode(b'GIF89a' + b'\0' * 40).decode(),
                    base64.b64encode(png_bytes(4096, 4096)).decode(),
                    base64.b64encode(png_bytes()[:-12]).decode()):
            with self.assertRaises(account.AccountError):
                account.validate_payload(
                    payload_obj(avatar_png_base64=bad))

    def test_pin_record_bounds(self):
        for mutate in ({'n': 2 ** 30}, {'n': 1000}, {'r': 999},
                       {'p': 999}, {'kdf': 'md5'},
                       {'salt': base64.b64encode(b'x').decode()},
                       {'hash': base64.b64encode(b'x' * 16).decode()},
                       {'username': 'someone_else'}):
            record = pin_record()
            record.update(mutate)
            with self.assertRaises(account.AccountError, msg=str(mutate)):
                account.validate_payload(payload_obj(pin=record))

    def test_load_payload_permissions_and_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'sadique-account.json'
            path.write_text(json.dumps(payload_obj()))
            os.chmod(path, 0o644)
            with self.assertRaises(account.AccountError):
                account.load_payload(path)
            os.chmod(path, 0o600)
            self.assertEqual(account.load_payload(
                path, expect_uid=os.getuid())['username'], 'ali_raza')
            with self.assertRaises(account.AccountError):
                account.load_payload(path, expect_uid=os.getuid() + 9999)
            link = Path(tmp) / 'link.json'
            link.symlink_to(path)
            with self.assertRaises(OSError):
                account.load_payload(link)


class PamEditTest(unittest.TestCase):
    SAMPLE = ('#%PAM-1.0\n'
              'auth requisite pam_nologin.so\n'
              'auth required pam_succeed_if.so user != root quiet_success\n'
              '@include common-auth\n'
              'auth optional pam_gnome_keyring.so\n'
              '@include common-account\n')

    def test_inserted_before_common_auth_after_root_check(self):
        edited = account.edit_pam_lightdm(self.SAMPLE)
        lines = edited.splitlines()
        pin_at = lines.index(account.PAM_PIN_LINE)
        self.assertLess(lines.index(
            'auth required pam_succeed_if.so user != root quiet_success'),
            pin_at)
        self.assertLess(pin_at, lines.index('@include common-auth'))

    def test_idempotent(self):
        once = account.edit_pam_lightdm(self.SAMPLE)
        self.assertEqual(account.edit_pam_lightdm(once), once)


class FakeTarget:
    """Minimal target root plus a runner stubbing chroot commands."""

    def __init__(self, root):
        self.root = Path(root)
        self.uid = max(os.getuid(), 1000) if os.getuid() else 1000
        self.gid = os.getgid() or 1000
        self.lightdm_gid = self.gid
        self.calls = []
        self.chpasswd_input = None
        (self.root / 'etc/pam.d').mkdir(parents=True)
        (self.root / 'usr/local/sbin').mkdir(parents=True)
        (self.root / 'var/lib').mkdir(parents=True)
        (self.root / 'home').mkdir()
        helper = self.root / 'usr/local/sbin/sadique-pam-pin'
        helper.write_text('#!/bin/sh\n')
        os.chmod(helper, 0o755)
        (self.root / 'etc/passwd').write_text(
            'root:x:0:0:root:/root:/bin/bash\n'
            'lightdm:x:110:%d:LightDM:/var/lib/lightdm:/usr/sbin/nologin\n'
            % self.lightdm_gid)
        (self.root / 'etc/group').write_text(
            'root:x:0:\nsudo:x:27:\naudio:x:29:\nvideo:x:44:\n'
            'lightdm:x:%d:\n' % self.lightdm_gid)
        (self.root / 'etc/pam.d/lightdm').write_text(PamEditTest.SAMPLE)
        os.chmod(self.root / 'etc/pam.d/lightdm', 0o644)

    def runner(self, argv, input_bytes):
        self.calls.append(argv)
        command = argv[2]
        if command == 'useradd':
            username = argv[-1]
            with open(self.root / 'etc/passwd', 'a') as handle:
                handle.write('%s:x:%d:%d:%s:/home/%s:/bin/bash\n' % (
                    username, self.uid, self.gid, argv[4], username))
            with open(self.root / 'etc/group', 'a') as handle:
                handle.write('%s:x:%d:\n' % (username, self.gid))
            home = self.root / 'home' / username
            home.mkdir()
            if os.getuid() == 0:
                os.chown(home, self.uid, self.gid)
        elif command == 'chpasswd':
            self.chpasswd_input = input_bytes
        return type('Result', (), {'returncode': 0})()


class ApplyTest(unittest.TestCase):
    def test_apply_creates_chosen_user_avatar_pin_and_pam(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeTarget(tmp)
            payload = account.validate_payload(payload_obj())
            username = account.apply_account(
                tmp, payload, 'correct horse battery',
                runner=fake.runner)
            self.assertEqual(username, 'ali_raza')
            self.assertEqual(fake.chpasswd_input,
                             b'ali_raza:correct horse battery\n')
            useradd = fake.calls[0]
            self.assertEqual(useradd[:3], ['chroot', tmp, 'useradd'])
            self.assertIn('sudo,audio,video', useradd)
            face = Path(tmp) / 'home/ali_raza/.face'
            self.assertEqual(face.read_bytes(), png_bytes())
            self.assertEqual(stat.S_IMODE(face.stat().st_mode), 0o644)
            icon = Path(tmp) / 'var/lib/AccountsService/icons/ali_raza'
            self.assertEqual(icon.read_bytes(), png_bytes())
            user_file = Path(tmp) / 'var/lib/AccountsService/users/ali_raza'
            self.assertIn('Icon=/var/lib/AccountsService/icons/ali_raza',
                          user_file.read_text())
            self.assertEqual(stat.S_IMODE(user_file.stat().st_mode), 0o600)
            pin_dir = Path(tmp) / 'var/lib/sadique/pin'
            self.assertEqual(stat.S_IMODE(pin_dir.stat().st_mode), 0o770)
            self.assertEqual(pin_dir.stat().st_gid, fake.lightdm_gid)
            pin_file = pin_dir / 'ali_raza.json'
            self.assertEqual(stat.S_IMODE(pin_file.stat().st_mode), 0o660)
            self.assertEqual(pin_file.stat().st_gid, fake.lightdm_gid)
            record = json.loads(pin_file.read_text())
            self.assertNotIn('1357', pin_file.read_text())
            self.assertEqual(record['username'], 'ali_raza')
            pam = (Path(tmp) / 'etc/pam.d/lightdm').read_text()
            self.assertIn(account.PAM_PIN_LINE, pam)

    def test_apply_without_pin_still_creates_pin_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeTarget(tmp)
            payload = account.validate_payload(payload_obj(pin=None))
            account.apply_account(tmp, payload, 'correct horse battery',
                                  runner=fake.runner)
            pin_dir = Path(tmp) / 'var/lib/sadique/pin'
            self.assertTrue(pin_dir.is_dir())
            self.assertFalse((pin_dir / 'ali_raza.json').exists())
            self.assertIn(account.PAM_PIN_LINE,
                          (Path(tmp) / 'etc/pam.d/lightdm').read_text())

    def test_apply_rejects_existing_and_bad_password(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeTarget(tmp)
            payload = account.validate_payload(
                payload_obj(username='lightdm2'))
            with open(Path(tmp) / 'etc/passwd', 'a') as handle:
                handle.write('lightdm2:x:1001:1001::/home/lightdm2:'
                             '/bin/bash\n')
            with self.assertRaises(account.AccountError):
                account.apply_account(tmp, payload, 'correct horse',
                                      runner=fake.runner)
            payload = account.validate_payload(payload_obj())
            with self.assertRaises(account.AccountError):
                account.apply_account(tmp, payload, 'short',
                                      runner=fake.runner)
            with self.assertRaises(account.AccountError):
                account.apply_account(tmp, payload, 'bad:password1',
                                      runner=fake.runner)


@unittest.skipUnless(os.getuid() == 0,
                     'PIN records must be root-owned; run as root')
class PamPinTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        record = account.validate_pin_record(pin_record('1357'), 'ali_raza')
        path = Path(self.tmp.name) / 'ali_raza.json'
        path.write_text(json.dumps(record))
        os.chmod(path, 0o660)
        # verify() looks the user up in the real passwd; point it at a
        # stub so the test does not need a real ali_raza account.
        self.real_getpwnam = pam_pin.pwd.getpwnam
        entry = type('Entry', (), {'pw_uid': 1000,
                                   'pw_shell': '/bin/bash'})()
        pam_pin.pwd.getpwnam = lambda name: entry
        self.addCleanup(setattr, pam_pin.pwd, 'getpwnam',
                        self.real_getpwnam)

    def test_correct_and_wrong_pin(self):
        self.assertTrue(pam_pin.verify('ali_raza', '1357', self.tmp.name))
        self.assertFalse(pam_pin.verify('ali_raza', '9999', self.tmp.name))

    def test_password_and_injection_fall_through(self):
        for token in ('correct horse battery', '135', '13579', 'abcd',
                      '', '13 7'):
            self.assertFalse(pam_pin.verify('ali_raza', token,
                                            self.tmp.name), msg=token)
        for username in ('../ali_raza', 'ali_raza;id', 'root', ''):
            self.assertFalse(pam_pin.verify(username, '1357',
                                            self.tmp.name), msg=username)

    def test_missing_record_and_system_user(self):
        self.assertFalse(pam_pin.verify('other_user', '1357',
                                        self.tmp.name))
        pam_pin.pwd.getpwnam = lambda name: type(
            'Entry', (), {'pw_uid': 110,
                          'pw_shell': '/usr/sbin/nologin'})()
        self.assertFalse(pam_pin.verify('ali_raza', '1357', self.tmp.name))

    def test_lightdm_owned_record_after_greeter_reset(self):
        # The greeter replaces the record as the lightdm user.
        try:
            import pwd as real_pwd
            lightdm_uid = real_pwd.getpwnam('lightdm').pw_uid
        except KeyError:
            self.skipTest('no lightdm user on this machine')
        path = Path(self.tmp.name) / 'ali_raza.json'
        os.chown(path, lightdm_uid, -1)
        self.assertTrue(pam_pin.verify('ali_raza', '1357', self.tmp.name))

    def test_lockout_after_five_wrong_pins(self):
        # Server-side lockout: greeter UI band/reset honay se counter
        # reset nahi hona chahiye.  5 ghalat PIN ke baad sahi PIN bhi
        # lock khatam honay tak reject ho.
        for _ in range(5):
            self.assertFalse(pam_pin.verify('ali_raza', '9999',
                                            self.tmp.name))
        self.assertFalse(pam_pin.verify('ali_raza', '1357',
                                        self.tmp.name))
        # Password-verified PIN reset record badal deta hai; naya
        # record lock saaf kar de taake naya PIN foran chale.
        path = Path(self.tmp.name) / 'ali_raza.json'
        record = account.validate_pin_record(pin_record('2468'),
                                             'ali_raza')
        path.write_text(json.dumps(record))
        os.chmod(path, 0o660)
        info = path.stat()
        os.utime(path, ns=(info.st_atime_ns,
                           info.st_mtime_ns + 1_000_000_000))
        self.assertTrue(pam_pin.verify('ali_raza', '2468',
                                       self.tmp.name))

    def test_tampered_record_rejected(self):
        path = Path(self.tmp.name) / 'ali_raza.json'
        record = json.loads(path.read_text())
        record['n'] = 2 ** 30
        path.write_text(json.dumps(record))
        os.chmod(path, 0o660)
        self.assertFalse(pam_pin.verify('ali_raza', '1357', self.tmp.name))


if __name__ == '__main__':
    unittest.main(verbosity=2)
