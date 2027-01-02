#!/usr/bin/python3
"""SadiqueOS alag app update system (signed feed).

Har software (Sheets/Writer, Browser, Player, Files, Terminal,
Notepad, Settings/Store, Sadique AI, shell, theme) ka apna package
aur apna version hai, taake update bina poori OS/ISO ke alag se ho
sakay.  Software ko baad mein alag karna ho to sirf usi component ka
package banana parega, system yahi rahega.

Hifazat ka silsila:
  1. feed.json par Ed25519 signature (OS mein sirf public key hai,
     private key repo mein kabhi nahi hoti).
  2. Feed mein har package ka size aur SHA-256 hai; download ke baad
     dono milne lazmi hain, warna package reject.
  3. Package ke andar manifest mein har file ka SHA-256 hai.
  4. Package sirf wohi files la sakta hai jo us component ki
     allowlist mein hain.  Koi app apna rang/theme nahi la sakta:
     midnight.py/theme_window.py sirf 'theme' component mein hain,
     is liye central transparency/color/visual system update ke
     baad bhi waisa hi laagu rehta hai.
  5. Sadique AI ka package sirf ai.py/aibar.py/localai.py la sakta
     hai.  Model (GGUF) package mein aa hi nahi sakta, model
     download/update user ki marzi se alag rehta hai, aur AI ki
     yaad/password/approval wali files update chhoota hi nahi.
  6. Purana version backup mein rehta hai; naya kharab nikle to
     rollback se wapas.  Downgrade feed se nahi hota, sirf rollback.
  7. Update chup chaap nahi hota: pehle naam, naya version aur size
     dikhta hai, user haan kare to hi download/install hota hai.

Feed design: GitHub release se
  https://github.com/sadique6571/SadiqueOS/releases/download/appfeed/feed.json
  .../feed.json.sig   (base64 Ed25519 signature, feed.json ke exact bytes par)
  .../<component>-<version>.zip
Public key linux/appfeed-pubkey.txt mein lagi hui hai; private
key sirf GitHub Actions secret mein hai.  Feed TUF-lite hai:
signed sequence (monotonic), expiry, har package ka hash+size;
purani feed replay ya rollback feed se kabhi nahi hota.
"""
import argparse, base64, hashlib, io, json, os, re, shutil, sys, tempfile, time
import urllib.parse, urllib.request, zipfile
from pathlib import Path

FEED_URL = ("https://github.com/sadique6571/SadiqueOS/releases/"
            "download/appfeed/feed.json")
PUBKEY_REL = "usr/local/share/sadique/appfeed-pubkey.txt"
STATE_REL = "var/lib/sadique/appfeed"
MAX_PACKAGE = 200 * 1024 * 1024
# Zip-bomb hifazat: decompressed size ki hadd har file, manifest
# aur kul package par — chhota zip khul kar disk/RAM na bhare.
MAX_FILE = 32 * 1024 * 1024
MAX_TOTAL = 64 * 1024 * 1024
MAX_MANIFEST = 64 * 1024
_VERSION_RE = re.compile(r"^\d+(\.\d+){1,3}$")

# component id -> (display name, base version, [(installed path, source name, mode)])
# Installed path root ke nisbat hai.  Source name repo linux/ mein file hai,
# package banane wala tool isi se uthata hai.
COMPONENTS = {
    "office": ("Writer + Sheets", "1.0.0", [
        ("usr/local/bin/sadique-office", "office.py", 0o755)]),
    "browser": ("Browser", "1.0.0", [
        ("usr/local/bin/sadique-browser", "browser.py", 0o755)]),
    "player": ("Player", "1.0.0", [
        ("usr/local/bin/sadique-player", "video.py", 0o755)]),
    "viewer": ("Image Viewer", "1.0.0", [
        ("usr/local/bin/sadique-viewer", "viewer.py", 0o755)]),
    "files": ("Files", "1.0.0", [
        ("usr/local/bin/sadique-files", "files.py", 0o755)]),
    "terminal": ("Terminal", "1.0.0", [
        ("usr/local/bin/sadique-terminal", "terminal.py", 0o755)]),
    "notepad": ("Notepad", "1.0.0", [
        ("usr/local/bin/sadique-notepad", "notepad.py", 0o755)]),
    # Sadique AI: app + pill + algorithm.  Model is mein nahi hai aur
    # aa bhi nahi sakta (allowlist), woh user ke Download button se
    # alag aata hai.  Rules/algorithm (localai) signed package se
    # update hotay hain, password/approval ka nizam code mein hai,
    # is liye update ke baad bhi waisa hi rehta hai.
    "ai": ("Sadique AI", "1.0.0", [
        ("usr/local/bin/sadique-ai", "ai.py", 0o755),
        ("usr/local/bin/aibar.py", "aibar.py", 0o644),
        ("usr/local/bin/localai.py", "localai.py", 0o644)]),
    "center": ("Settings + Store", "1.0.0", [
        ("usr/local/bin/sadique-center", "center.py", 0o755)]),
    "shell": ("Desktop shell", "1.0.0", [
        ("usr/local/bin/sadique-shell", "shell.py", 0o755)]),
    # Central transparency/color/visual system.  Sirf yahi component
    # theme files la sakta hai; baqi apps apna rang nahi la sakteen.
    "theme": ("Theme (central visuals)", "1.0.0", [
        ("usr/local/bin/midnight.py", "midnight.py", 0o644),
        ("usr/local/bin/theme_window.py", "theme_window.py", 0o644)]),
}


class FeedError(Exception):
    pass


# ---------------------------------------------------------------- Ed25519
# Pure-Python Ed25519 (RFC 8032).  OS mein koi crypto package lazmi
# nahi; signature sirf choti feed file par hai, raftaar masla nahi.
_Q = 2 ** 255 - 19
_L = 2 ** 252 + 27742317777372353535851937790883648493
_D = (-121665 * pow(121666, _Q - 2, _Q)) % _Q
_I = pow(2, (_Q - 1) // 4, _Q)


def _sha512(data):
    return hashlib.sha512(data).digest()


def _decodeint(data):
    return int.from_bytes(data, "little")


def _decodepoint(data):
    if len(data) != 32:
        raise FeedError("signature/key ki lambai ghalat hai")
    y = _decodeint(data) & ((1 << 255) - 1)
    sign = (_decodeint(data) >> 255) & 1
    if y >= _Q:
        raise FeedError("signature/key ghalat hai")
    xx = (y * y - 1) * pow(_D * y * y + 1, _Q - 2, _Q) % _Q
    x = pow(xx, (_Q + 3) // 8, _Q)
    if (x * x - xx) % _Q != 0:
        x = x * _I % _Q
    if (x * x - xx) % _Q != 0:
        raise FeedError("signature/key ghalat hai")
    if x & 1 != sign:
        x = _Q - x
    return (x, y)


def _edwards(p, q):
    x1, y1 = p
    x2, y2 = q
    denom = pow(1 + _D * x1 * x2 * y1 * y2, _Q - 2, _Q)
    x3 = (x1 * y2 + x2 * y1) * denom % _Q
    denom = pow(1 - _D * x1 * x2 * y1 * y2, _Q - 2, _Q)
    y3 = (y1 * y2 + x1 * x2) * denom % _Q
    return (x3, y3)


def _scalarmult(p, e):
    if e == 0:
        return (0, 1)
    q = _scalarmult(p, e // 2)
    q = _edwards(q, q)
    if e & 1:
        q = _edwards(q, p)
    return q


_BY = 4 * pow(5, _Q - 2, _Q) % _Q
_BX = pow((_BY * _BY - 1) * pow(_D * _BY * _BY + 1, _Q - 2, _Q),
          (_Q + 3) // 8, _Q)
if _BX & 1:
    _BX = _Q - _BX
_B = (_BX, _BY)


def _encodepoint(p):
    x, y = p
    bits = y | ((x & 1) << 255)
    return bits.to_bytes(32, "little")


def ed25519_publickey(seed):
    h = _sha512(seed)
    a = 2 ** 254 + sum(2 ** i * ((h[i // 8] >> (i % 8)) & 1)
                       for i in range(3, 254))
    return _encodepoint(_scalarmult(_B, a))


def ed25519_sign(seed, msg):
    h = _sha512(seed)
    a = 2 ** 254 + sum(2 ** i * ((h[i // 8] >> (i % 8)) & 1)
                       for i in range(3, 254))
    prefix = h[32:]
    pub = _encodepoint(_scalarmult(_B, a))
    r = _decodeint(_sha512(prefix + msg)) % _L
    rpoint = _encodepoint(_scalarmult(_B, r))
    k = _decodeint(_sha512(rpoint + pub + msg)) % _L
    s = (r + k * a) % _L
    return rpoint + s.to_bytes(32, "little")


def ed25519_verify(pub, msg, sig):
    if len(pub) != 32 or len(sig) != 64:
        return False
    try:
        rpoint = _decodepoint(sig[:32])
        apoint = _decodepoint(pub)
    except FeedError:
        return False
    s = _decodeint(sig[32:])
    if s >= _L:
        return False
    k = _decodeint(_sha512(sig[:32] + pub + msg)) % _L
    return _scalarmult(_B, s) == _edwards(rpoint, _scalarmult(apoint, k))


# ---------------------------------------------------------------- helpers
def version_key(v):
    parts = []
    for piece in str(v).split("."):
        if not piece.isdigit():
            raise FeedError(f"version samajh nahi aya: {v!r}")
        parts.append(int(piece))
    return tuple(parts)


def sha256_hex(data):
    return hashlib.sha256(data).hexdigest()


def human_size(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024.0


class AppFeed:
    def __init__(self, root="/", feed_url=FEED_URL, pubkey_path=None):
        self.root = Path(root)
        self.test_root = str(self.root) != "/"
        self.feed_url = feed_url
        self.state_dir = self.root / STATE_REL
        if pubkey_path and not self.test_root:
            # Asal OS mein key ki jagah tay hai; bahir se key badalna
            # signature ka matlab hi khatam kar deta hai.
            raise FeedError("public key ki jagah tay hai, badli nahi ja sakti")
        self.pubkey_path = (Path(pubkey_path) if pubkey_path
                            else self.root / PUBKEY_REL)

    # -- state ------------------------------------------------------
    def _state(self):
        """State file par bharosa nahi: sirf known component,
        saaf version (path traversal wala version kabhi nahi),
        aur feed sequence/hash hi wapas milta hai.  Kharab entry
        khamoshi se gir jati hai, base version chalti rehti hai."""
        try:
            raw = json.loads((self.state_dir / "state.json")
                             .read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        if not isinstance(raw, dict):
            return {}
        clean = {}
        for cid, entry in raw.items():
            if cid == "_feed" and isinstance(entry, dict):
                seq = entry.get("sequence")
                digest = entry.get("sha256")
                if isinstance(seq, int) and seq >= 1 and \
                        isinstance(digest, str) and \
                        re.fullmatch(r"[0-9a-f]{64}", digest):
                    clean[cid] = {"sequence": seq, "sha256": digest}
                continue
            if cid not in COMPONENTS or not isinstance(entry, dict):
                continue
            version = entry.get("version")
            previous = entry.get("previous")
            if not (isinstance(version, str) and
                    _VERSION_RE.match(version)):
                continue
            if previous is not None and not (
                    isinstance(previous, str) and
                    _VERSION_RE.match(previous)):
                previous = None
            clean[cid] = {"version": version, "previous": previous}
        return clean

    def _save_state(self, state):
        self.state_dir.mkdir(parents=True, exist_ok=True)
        tmp = self.state_dir / "state.json.tmp"
        tmp.write_text(json.dumps(state, indent=1, sort_keys=True),
                       encoding="utf-8")
        os.replace(tmp, self.state_dir / "state.json")

    def installed_version(self, cid):
        return self._state().get(cid, {}).get(
            "version", COMPONENTS[cid][1])

    def status(self):
        state = self._state()
        out = []
        for cid, (name, base, _files) in sorted(COMPONENTS.items()):
            entry = state.get(cid, {})
            out.append({
                "id": cid, "name": name,
                "version": entry.get("version", base),
                "previous": entry.get("previous"),
                "can_rollback": bool(entry.get("previous")),
            })
        return out

    # -- feed -------------------------------------------------------
    def public_key(self):
        try:
            text = self.pubkey_path.read_text(encoding="utf-8")
        except OSError:
            raise FeedError(
                "app update band hai: public key file nahi mili "
                f"({self.pubkey_path})")
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            try:
                key = base64.b64decode(line, validate=True)
            except ValueError:
                break
            if len(key) == 32:
                return key
            break
        raise FeedError(
            "app update band hai: public key file kharab hai "
            "(signed update sirf sahi key se chalega)")

    def _fetch(self, url, limit):
        scheme = urllib.parse.urlparse(url).scheme
        if scheme == "file":
            if not self.test_root:
                raise FeedError("file feed sirf local test mein chalti hai")
        elif scheme != "https":
            raise FeedError(f"feed sirf https se aayegi, yeh nahi: {url}")
        req = urllib.request.Request(
            url, headers={"User-Agent": "SadiqueOS-appfeed/1"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = resp.read(limit + 1)
        if len(data) > limit:
            raise FeedError("download hadd se bara hai, rok diya")
        return data

    def fetch_feed(self):
        """Signed feed lao aur signature verify karo.  Ghalat signature
        par poori feed reject, koi update nazar bhi nahi aayega."""
        key = self.public_key()
        raw = self._fetch(self.feed_url, 1024 * 1024)
        sig_raw = self._fetch(self.feed_url + ".sig", 4096)
        try:
            sig = base64.b64decode(sig_raw.strip(), validate=True)
        except ValueError:
            raise FeedError("feed signature parhi nahi gayi, reject")
        if not ed25519_verify(key, raw, sig):
            raise FeedError(
                "feed signature ghalat hai, poori feed reject kar di. "
                "Purana software waisa hi chal raha hai.")
        try:
            feed = json.loads(raw.decode("utf-8"))
        except ValueError:
            raise FeedError("feed parhi nahi gayi, reject")
        if feed.get("format") != 1 or not isinstance(
                feed.get("components"), dict):
            raise FeedError("feed ka format samajh nahi aya, reject")
        # TUF-lite: signed sequence + expiry lazmi.  Purani feed
        # dobara chala kar (replay) purana software wapas nahi
        # lag sakta: sab se bari sequence yaad rehti hai, us se
        # chhoti reject; barabar sequence par content bhi wahi
        # hona chahiye jo pehle dekha tha.
        sequence = feed.get("sequence")
        expires = feed.get("expires_at")
        if not isinstance(sequence, int) or sequence < 1 or \
                not isinstance(expires, (int, float)):
            raise FeedError(
                "feed mein sequence/expiry nahi hai, reject. "
                "Purana software waisa hi chal raha hai.")
        if expires < time.time() - 300:
            raise FeedError(
                "feed expire ho chuki hai, reject. Purana "
                "software waisa hi chal raha hai.")
        digest = sha256_hex(raw)
        state = self._state()
        seen = state.get("_feed") or {}
        if sequence < seen.get("sequence", 0):
            raise FeedError(
                "purani feed replay reject kar di (sequence %d, "
                "dekhi hui %d). Purana software chal raha hai."
                % (sequence, seen.get("sequence", 0)))
        if sequence == seen.get("sequence") and \
                seen.get("sha256") not in (None, digest):
            raise FeedError(
                "wahi sequence, badla huwa feed content — reject.")
        if sequence > seen.get("sequence", 0):
            state["_feed"] = {"sequence": sequence,
                              "sha256": digest}
            try:
                self._save_state(state)
            except OSError:
                pass  # state na likhi jaye to bhi feed signed hai
        return feed

    def available(self, feed=None):
        """User ko dikhane wali list: naam, purana/naya version, size.
        Sirf wohi jinka naya version asal mein bara ho."""
        feed = feed if feed is not None else self.fetch_feed()
        out = []
        for cid, entry in sorted(feed["components"].items()):
            if cid not in COMPONENTS:
                continue
            try:
                new = entry["version"]
                if version_key(new) <= version_key(
                        self.installed_version(cid)):
                    continue
                size = int(entry["size"])
            except (KeyError, TypeError, ValueError, FeedError):
                continue
            out.append({
                "id": cid, "name": COMPONENTS[cid][0],
                "installed": self.installed_version(cid),
                "version": new, "size": size,
                "size_text": human_size(size),
                "notes": str(entry.get("notes", "")),
            })
        return out

    # -- package ----------------------------------------------------
    def _package_url(self, entry):
        url = entry.get("url")
        if url:
            return url
        name = entry.get("file", "")
        if not name or "/" in name or "\\" in name:
            raise FeedError("package ka naam ghalat hai, reject")
        return self.feed_url.rsplit("/", 1)[0] + "/" + name

    def download_package(self, cid, entry):
        size = int(entry.get("size", 0))
        if size <= 0 or size > MAX_PACKAGE:
            raise FeedError("package size ghalat hai, reject")
        data = self._fetch(self._package_url(entry), MAX_PACKAGE)
        if len(data) != size:
            raise FeedError(
                f"package adhoora aya ({len(data)} / {size} bytes), "
                "reject. Purana version chal raha hai.")
        if sha256_hex(data) != str(entry.get("sha256", "")).lower():
            raise FeedError(
                "package hash nahi mila (badla huwa ya kharab), "
                "reject. Purana version chal raha hai.")
        return data

    def verify_package(self, cid, version, data):
        """Package kholo, manifest aur har file ka hash check karo,
        allowlist se bahir koi file ho to reject.  {path: bytes} wapas."""
        if cid not in COMPONENTS:
            raise FeedError(f"unknown software: {cid}")
        allowed = {path: mode for path, _src, mode in COMPONENTS[cid][2]}
        try:
            archive = zipfile.ZipFile(io.BytesIO(data))
        except zipfile.BadZipFile:
            raise FeedError("package khula nahi, reject")
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise FeedError("package mein dohri file hai, reject")
        if "manifest.json" not in names:
            raise FeedError("package mein manifest nahi, reject")
        # Zip-bomb: decompressed hadd pehle header se, phir
        # streaming read par bhi — jhoota header bhi nahi chalega.
        infos = {info.filename: info for info in archive.infolist()}
        if infos["manifest.json"].file_size > MAX_MANIFEST:
            raise FeedError("package manifest hadd se bara hai, reject")
        if sum(info.file_size for info in infos.values()) > MAX_TOTAL:
            raise FeedError(
                "package khul kar hadd se bara hai (zip-bomb?), reject")
        for info in infos.values():
            if info.filename != "manifest.json" and \
                    info.file_size > MAX_FILE:
                raise FeedError(
                    "package file hadd se bari hai: %s, reject"
                    % info.filename)

        def read_capped(name, cap):
            chunks, total = [], 0
            with archive.open(name) as fh:
                while True:
                    chunk = fh.read(256 * 1024)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > cap:
                        raise FeedError(
                            "package file hadd se bari hai: %s, "
                            "reject" % name)
                    chunks.append(chunk)
            return b"".join(chunks)

        try:
            manifest = json.loads(
                read_capped("manifest.json", MAX_MANIFEST)
                .decode("utf-8"))
        except (ValueError, KeyError, zipfile.BadZipFile):
            raise FeedError("package manifest parha nahi gaya, reject")
        if manifest.get("id") != cid or manifest.get("version") != version:
            raise FeedError(
                "package manifest feed se nahi milta, reject")
        files = manifest.get("files")
        if not isinstance(files, dict) or set(files) != set(allowed):
            raise FeedError(
                "package ki files is software ki allowlist se nahi "
                "milteen (theme/model/ajnabee file nahi aa sakti), reject")
        if set(names) != set(allowed) | {"manifest.json"}:
            raise FeedError("package mein ajnabee file hai, reject")
        out = {}
        for path in allowed:
            blob = read_capped(path, MAX_FILE)
            if sha256_hex(blob) != str(files[path]).lower():
                raise FeedError(
                    f"file hash nahi mila: {path}, reject. "
                    "Purana version chal raha hai.")
            out[path] = blob
        return out

    # -- install / rollback -----------------------------------------
    def _backup(self, cid, version):
        dest = self.state_dir / "backups" / cid / version
        if dest.exists():
            shutil.rmtree(dest)
        dest.mkdir(parents=True)
        hashes = {}
        for path, _src, mode in COMPONENTS[cid][2]:
            current = self.root / path
            blob = current.read_bytes() if current.exists() else b""
            target = dest / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(blob)
            hashes[path] = sha256_hex(blob)
        (dest / "backup.json").write_text(json.dumps(
            {"id": cid, "version": version, "files": hashes},
            indent=1, sort_keys=True), encoding="utf-8")
        return dest

    def _apply(self, cid, blobs):
        # Har file pehle usi directory mein temp likh kar os.replace:
        # aadhi likhi file kabhi asal jagah nahi jati.
        modes = {path: mode for path, _src, mode in COMPONENTS[cid][2]}
        for path, blob in blobs.items():
            target = self.root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=str(target.parent),
                                       prefix=".appfeed-")
            try:
                with os.fdopen(fd, "wb") as fh:
                    fh.write(blob)
                os.chmod(tmp, modes[path])
                os.replace(tmp, target)
            except BaseException:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
                raise

    def install(self, cid, feed=None):
        if cid not in COMPONENTS:
            raise FeedError(f"unknown software: {cid}")
        feed = feed if feed is not None else self.fetch_feed()
        entry = feed["components"].get(cid)
        if not entry:
            raise FeedError(f"feed mein {cid} ka update nahi hai")
        new = entry["version"]
        old = self.installed_version(cid)
        if version_key(new) <= version_key(old):
            raise FeedError(
                f"{COMPONENTS[cid][0]} pehle hi {old} par hai, "
                f"feed wala {new} naya nahi. Downgrade feed se nahi hota.")
        data = self.download_package(cid, entry)
        blobs = self.verify_package(cid, new, data)
        # Sab verify honay ke baad hi disk chhoona hai.
        self._backup(cid, old)
        try:
            self._apply(cid, blobs)
        except BaseException:
            self.rollback(cid, force=True)
            raise FeedError(
                "install beech mein ruk gaya, purana version "
                "wapas laga diya hai")
        state = self._state()
        state[cid] = {"version": new, "previous": old}
        self._save_state(state)
        return {"id": cid, "name": COMPONENTS[cid][0],
                "from": old, "version": new}

    def rollback(self, cid, force=False):
        if cid not in COMPONENTS:
            raise FeedError(f"unknown software: {cid}")
        state = self._state()
        entry = state.get(cid, {})
        previous = entry.get("previous")
        if not previous and not force:
            raise FeedError(
                f"{COMPONENTS[cid][0]} ka purana version backup "
                "mein nahi hai")
        if not previous:
            previous = COMPONENTS[cid][1]
        backup = self.state_dir / "backups" / cid / previous
        try:
            meta = json.loads((backup / "backup.json")
                              .read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raise FeedError("backup parha nahi gaya, rollback nahi huwa")
        blobs = {}
        for path, _src, _mode in COMPONENTS[cid][2]:
            blob = (backup / path).read_bytes()
            if sha256_hex(blob) != meta["files"].get(path):
                raise FeedError(
                    f"backup file kharab hai: {path}, rollback nahi huwa")
            blobs[path] = blob
        self._apply(cid, blobs)
        state[cid] = {"version": previous, "previous": None}
        self._save_state(state)
        return {"id": cid, "name": COMPONENTS[cid][0],
                "version": previous}


def main(argv=None):
    parser = argparse.ArgumentParser(prog="sadique-appupdate")
    parser.add_argument("--root", default="/",
                        help="sirf local test ke liye")
    parser.add_argument("--feed", default=FEED_URL)
    parser.add_argument("--pubkey", default=None,
                        help="sirf local test root ke saath")
    parser.add_argument("--json", action="store_true")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    sub.add_parser("check")
    inst = sub.add_parser("install")
    inst.add_argument("component")
    inst.add_argument("--yes", action="store_true",
                      help="user ne UI mein haan kar di hai")
    roll = sub.add_parser("rollback")
    roll.add_argument("component")
    args = parser.parse_args(argv)
    feed = AppFeed(root=args.root, feed_url=args.feed,
                   pubkey_path=args.pubkey)
    try:
        if args.cmd == "status":
            rows = feed.status()
            if args.json:
                print(json.dumps(rows))
            else:
                for row in rows:
                    print(f"{row['name']}: {row['version']}"
                          + (f" (rollback: {row['previous']})"
                             if row["previous"] else ""))
        elif args.cmd == "check":
            rows = feed.available()
            if args.json:
                print(json.dumps(rows))
            elif not rows:
                print("Saaray software up to date hain.")
            else:
                for row in rows:
                    print(f"{row['name']}: {row['installed']} -> "
                          f"{row['version']} ({row['size_text']})"
                          + (f" — {row['notes']}" if row["notes"] else ""))
        elif args.cmd == "install":
            rows = [r for r in feed.available()
                    if r["id"] == args.component]
            if not rows:
                raise FeedError("is software ka naya update nahi hai")
            row = rows[0]
            if not args.yes:
                # Chup chaap zabardasti update nahi: pehle dikhao,
                # haan ho to hi aage barho.
                print(f"{row['name']} {row['installed']} -> "
                      f"{row['version']} ({row['size_text']})")
                answer = input("Update karun? [haan/nahi] ").strip().lower()
                if answer not in ("haan", "han", "yes", "y"):
                    print("Update nahi kiya.")
                    return 0
            result = feed.install(args.component)
            print(f"{result['name']} {result['version']} lag gaya. "
                  f"Purana {result['from']} rollback ke liye rakha hai.")
        elif args.cmd == "rollback":
            result = feed.rollback(args.component)
            print(f"{result['name']} wapas {result['version']} par hai.")
    except FeedError as exc:
        print(f"Rok diya: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
