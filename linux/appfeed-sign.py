#!/usr/bin/python3
"""SadiqueOS app feed banane/sign karne ka tool (sirf developer machine).

Private key kabhi repo/file/log/chat mein nahi: keygen repo ke
andar likhne se inkaar kar deta hai.  Asal private key GitHub
Actions secret SADIQEOS_FEED_PRIVATE_KEY mein rehti hai (saath ek
offline copy user ke paas), CI wahi secret environment se parh kar
sign karta hai, key kabhi print nahi hoti.  OS/ISO mein sirf
public key jati hai (linux/appfeed-pubkey.txt).  Secret na ho,
public key na lagi ho, ya signature verify fail ho to publish ruk
jata hai; unsigned feed kabhi publish nahi hoti.

Istemaal:
  appfeed-sign.py keygen ~/.sadique-appfeed/   (private+public key)
  appfeed-sign.py pack office 1.0.1 --src linux --out dist/
  appfeed-sign.py pack ai 1.0.1 --src linux --out dist/
  appfeed-sign.py feed dist/ --key ~/.sadique-appfeed/private.key \
      --notes office="Sheets fix"
  CI mein (GitHub secret se, file se nahi):
  SADIQEOS_FEED_PRIVATE_KEY=... appfeed-sign.py feed dist/ \
      --key-env SADIQEOS_FEED_PRIVATE_KEY \
      --pubkey linux/appfeed-pubkey.txt
  appfeed-sign.py verify dist/ --pubkey linux/appfeed-pubkey.txt
  -> dist/feed.json + dist/feed.json.sig + dist/<id>-<version>.zip
  Yeh files GitHub release 'appfeed' par upload hoti hain.
"""
import argparse, base64, io, json, os, sys, time, zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import appfeed


def _inside_repo(path):
    for parent in [path, *path.parents]:
        if (parent / ".git").exists():
            return True
    return False


def keygen(dest):
    dest = Path(dest).expanduser().resolve()
    if _inside_repo(dest):
        raise SystemExit(
            "Rok diya: private key repo ke andar nahi rakhi ja sakti. "
            "Repo se bahir mehfooz jagah chuno.")
    dest.mkdir(parents=True, exist_ok=True)
    priv = dest / "private.key"
    if priv.exists():
        raise SystemExit(f"Rok diya: {priv} pehle se hai, overwrite nahi.")
    seed = os.urandom(32)
    # Pehle lamhe se 0600: write_text+chmod ke beech umask wali
    # khirki mein private key doosra local user parh sakta tha.
    fd = os.open(priv, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(base64.b64encode(seed).decode() + "\n")
    pub = base64.b64encode(appfeed.ed25519_publickey(seed)).decode()
    (dest / "public.key").write_text(pub + "\n", encoding="utf-8")
    print(f"Private key: {priv} (600, repo se bahir, mehfooz rakho)")
    print(f"Public key : {pub}")
    print("Public key linux/appfeed-pubkey.txt mein lagao, tabhi OS "
          "signed update qabool karegi.")


SECRET_NAME = "SADIQEOS_FEED_PRIVATE_KEY"


def _seed_from_text(text, source):
    try:
        seed = base64.b64decode((text or "").strip(), validate=True)
    except ValueError:
        seed = b""
    if len(seed) != 32:
        # Key ki value kabhi error mein nahi likhte.
        raise SystemExit(
            f"Rok diya: {source} mein sahi private key nahi hai "
            "(base64, 32 byte). Unsigned feed publish nahi hogi.")
    return seed


def seed_from_env(name):
    value = os.environ.get(name, "")
    if not value.strip():
        raise SystemExit(
            f"Rok diya: GitHub secret {name} khaali ya maujood nahi. "
            "Repo Settings > Secrets and variables > Actions mein "
            f"{name} naam ka secret dalo. Unsigned feed publish "
            "nahi hogi.")
    return _seed_from_text(value, f"secret {name}")


def read_pubkey(path):
    """OS wali public key parho; na lagi ho to publish rok do."""
    try:
        text = Path(path).expanduser().read_text(encoding="utf-8")
    except OSError:
        raise SystemExit(f"Rok diya: public key file nahi mili: {path}")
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
    raise SystemExit(
        "Rok diya: linux/appfeed-pubkey.txt mein asal public key "
        "abhi lagi nahi. Pehle public key lagao, phir publish karo; "
        "unsigned/unverified feed publish nahi hogi.")


def pack(cid, version, src, out):
    if cid not in appfeed.COMPONENTS:
        raise SystemExit(f"unknown software: {cid} "
                         f"({', '.join(sorted(appfeed.COMPONENTS))})")
    appfeed.version_key(version)
    src, out = Path(src), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    blobs, hashes = {}, {}
    for installed, source, _mode in appfeed.COMPONENTS[cid][2]:
        blob = (src / source).read_bytes()
        blobs[installed] = blob
        hashes[installed] = appfeed.sha256_hex(blob)
    manifest = {"id": cid, "version": version, "files": hashes}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("manifest.json",
                         json.dumps(manifest, indent=1, sort_keys=True))
        for installed, blob in blobs.items():
            archive.writestr(installed, blob)
    data = buf.getvalue()
    # Apna hi package apne hi verifier se check kar ke do.
    appfeed.AppFeed(root="/tmp").verify_package(cid, version, data)
    target = out / f"{cid}-{version}.zip"
    target.write_bytes(data)
    print(f"{target} ({appfeed.human_size(len(data))}, "
          f"sha256 {appfeed.sha256_hex(data)[:16]}…)")
    return target


FEED_TTL = 90 * 24 * 3600  # TUF-lite expiry: 90 din


def _load_existing(path, sig_path, pubkey_path):
    """Maujooda signed feed parho taake subset publish puranay
    updates na uraye.  Signature verify na ho to merge nahi."""
    if not path:
        return None
    raw = Path(path).read_bytes()
    if pubkey_path:
        pub = read_pubkey(pubkey_path)
        try:
            sig = base64.b64decode(
                Path(sig_path).read_text(encoding="utf-8").strip(),
                validate=True)
        except (OSError, ValueError):
            raise SystemExit(
                "Rok diya: maujooda feed ka signature nahi mila, "
                "merge nahi hoga. Publish nahi huwa.")
        if not appfeed.ed25519_verify(pub, raw, sig):
            raise SystemExit(
                "Rok diya: maujooda feed ka signature verify fail, "
                "merge nahi hoga. Publish nahi huwa.")
    try:
        data = json.loads(raw.decode("utf-8"))
    except ValueError:
        raise SystemExit("Rok diya: maujooda feed parhi nahi gayi.")
    if data.get("format") != 1 or not isinstance(
            data.get("components"), dict):
        raise SystemExit("Rok diya: maujooda feed ka format ghalat hai.")
    return data


def feed(dist, key_path, notes, key_env=None, pubkey_path=None,
         existing=None, existing_sig=None):
    dist = Path(dist)
    if key_env:
        seed = seed_from_env(key_env)
    else:
        seed = _seed_from_text(
            Path(key_path).expanduser().read_text(encoding="utf-8"),
            "private key file")
    if pubkey_path:
        # Secret wali key OS wali public key ki jodi honi chahiye,
        # warna OS har update reject karegi; publish yahin rok do.
        if appfeed.ed25519_publickey(seed) != read_pubkey(pubkey_path):
            raise SystemExit(
                "Rok diya: secret wali private key OS wali public "
                "key se match nahi karti. Publish nahi huwa.")
    components = {}
    for package in sorted(dist.glob("*.zip")):
        with zipfile.ZipFile(package) as archive:
            manifest = json.loads(
                archive.read("manifest.json").decode("utf-8"))
        cid, version = manifest["id"], manifest["version"]
        data = package.read_bytes()
        appfeed.AppFeed(root="/tmp").verify_package(cid, version, data)
        components[cid] = {
            "version": version,
            "file": package.name,
            "size": len(data),
            "sha256": appfeed.sha256_hex(data),
            "notes": notes.get(cid, ""),
        }
    if not components:
        raise SystemExit("dist mein koi package nahi mila")
    # Subset publish puranay updates na uraye: maujooda feed ke
    # components merge karo, naya version puranay se bara lazmi,
    # sequence aik barha kar (monotonic), expiry nayi.
    old = _load_existing(existing, existing_sig, pubkey_path)
    sequence = 1
    if old is not None:
        for cid, entry in components.items():
            previous = old["components"].get(cid)
            if previous and appfeed.version_key(entry["version"]) <= \
                    appfeed.version_key(previous["version"]):
                raise SystemExit(
                    f"Rok diya: {cid} ka naya version "
                    f"{entry['version']} maujooda "
                    f"{previous['version']} se bara nahi hai. "
                    "Publish nahi huwa.")
        merged = dict(old["components"])
        merged.update(components)
        components = merged
        sequence = int(old.get("sequence") or 0) + 1
    now = int(time.time())
    raw = json.dumps(
        {"format": 1, "sequence": sequence, "issued_at": now,
         "expires_at": now + FEED_TTL, "components": components},
        indent=1, sort_keys=True).encode("utf-8")
    sig_bytes = appfeed.ed25519_sign(seed, raw)
    # Likhne se pehle apna signature khud verify karo; fail ho to
    # aadhi feed disk par bhi nahi rehni chahiye.
    if not appfeed.ed25519_verify(
            appfeed.ed25519_publickey(seed), raw, sig_bytes):
        raise SystemExit("Rok diya: signature verify fail, "
                         "feed nahi likhi gayi.")
    (dist / "feed.json").write_bytes(raw)
    sig = base64.b64encode(sig_bytes).decode()
    (dist / "feed.json.sig").write_text(sig + "\n", encoding="utf-8")
    print(f"{dist}/feed.json sign ho gayi "
          f"({', '.join(sorted(components))})")
    print("Yeh files GitHub release 'appfeed' par upload karo.")


def verify(dist, pubkey_path, extra_dir=None):
    """Publish se pehle ka gate: OS wali public key se signature,
    har package ka size/hash aur manifest, sab check.  Kuch bhi
    fail ho to SystemExit, publish ruk jata hai."""
    dist = Path(dist)
    pub = read_pubkey(pubkey_path)
    try:
        raw = (dist / "feed.json").read_bytes()
        sig = base64.b64decode(
            (dist / "feed.json.sig").read_text(
                encoding="utf-8").strip(), validate=True)
    except (OSError, ValueError):
        raise SystemExit("Rok diya: feed.json/feed.json.sig nahi "
                         "mili ya parhi nahi gayi. Publish nahi huwa.")
    if not appfeed.ed25519_verify(pub, raw, sig):
        raise SystemExit("Rok diya: feed signature OS wali public "
                         "key se verify fail. Publish nahi huwa.")
    try:
        feed_data = json.loads(raw.decode("utf-8"))
        components = feed_data["components"]
    except (ValueError, KeyError, TypeError):
        raise SystemExit("Rok diya: feed.json ka format ghalat hai.")
    if feed_data.get("format") != 1 or not components:
        raise SystemExit("Rok diya: feed khaali ya format ghalat hai.")
    if not isinstance(feed_data.get("sequence"), int) or \
            feed_data["sequence"] < 1 or \
            not isinstance(feed_data.get("expires_at"), (int, float)):
        raise SystemExit(
            "Rok diya: feed mein sequence/expiry nahi hai.")
    if feed_data["expires_at"] < time.time():
        raise SystemExit("Rok diya: feed expire ho chuki hai.")
    for cid, entry in sorted(components.items()):
        if cid not in appfeed.COMPONENTS:
            raise SystemExit(f"Rok diya: ajnabee software {cid}.")
        package = dist / entry["file"]
        if not package.exists() and extra_dir:
            # Merge shuda purana package maujooda release par hai,
            # dist mein sirf naye hain; verify wahan se parhe.
            package = Path(extra_dir) / entry["file"]
        try:
            data = package.read_bytes()
        except OSError:
            raise SystemExit(f"Rok diya: package nahi mila: {package}")
        if len(data) != entry["size"] or \
                appfeed.sha256_hex(data) != entry["sha256"]:
            raise SystemExit(
                f"Rok diya: {cid} package ka size/hash feed se "
                "match nahi karta. Publish nahi huwa.")
        appfeed.AppFeed(root="/tmp").verify_package(
            cid, entry["version"], data)
    print(f"Verify OK: {', '.join(sorted(components))} "
          "(signature + hash + manifest sab sahi)")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="appfeed-sign")
    sub = parser.add_subparsers(dest="cmd", required=True)
    kg = sub.add_parser("keygen"); kg.add_argument("dest")
    pk = sub.add_parser("pack")
    pk.add_argument("component"); pk.add_argument("version")
    pk.add_argument("--src", default="linux"); pk.add_argument("--out", default="dist")
    fd = sub.add_parser("feed")
    fd.add_argument("dist")
    key_group = fd.add_mutually_exclusive_group(required=True)
    key_group.add_argument("--key", help="private key file (local)")
    key_group.add_argument(
        "--key-env", metavar="VAR",
        help="private key is environment variable se parho "
             "(GitHub secret SADIQEOS_FEED_PRIVATE_KEY)")
    fd.add_argument("--pubkey",
                    help="OS wali public key file; secret wali key "
                         "is ki jodi honi chahiye, warna rok do")
    vf = sub.add_parser("verify")
    vf.add_argument("dist")
    vf.add_argument("--pubkey", required=True)
    vf.add_argument("--extra-dir",
                    help="merge shuda puranay packages ki jagah")
    fd.add_argument("--notes", action="append", default=[],
                    help="component=note, dohra sakte ho")
    fd.add_argument("--existing",
                    help="maujooda signed feed.json (subset publish "
                         "puranay updates merge karega)")
    fd.add_argument("--existing-sig",
                    help="maujooda feed.json.sig")
    args = parser.parse_args(argv)
    if args.cmd == "keygen":
        keygen(args.dest)
    elif args.cmd == "pack":
        pack(args.component, args.version, args.src, args.out)
    elif args.cmd == "feed":
        notes = dict(item.split("=", 1) for item in args.notes)
        feed(args.dist, args.key, notes, key_env=args.key_env,
             pubkey_path=args.pubkey, existing=args.existing,
             existing_sig=args.existing_sig)
    elif args.cmd == "verify":
        verify(args.dist, args.pubkey, extra_dir=args.extra_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
