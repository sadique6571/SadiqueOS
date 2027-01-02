#!/usr/bin/python3
"""App feed tests: signature, hash, allowlist, install, rollback."""
import base64, importlib.util, io, json, os, sys, tempfile, time
import unittest, zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import appfeed

# Sign tool ka naam hyphen wala hai, is liye file se load karo.
# CI copy list mein appfeed-sign.py shamil hai (linux/ci.sh).
_spec = importlib.util.spec_from_file_location(
    "appfeed_sign", Path(__file__).resolve().parent / "appfeed-sign.py")
sign_tool = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sign_tool)


def make_package(cid, version, blobs):
    manifest = {"id": cid, "version": version,
                "files": {p: appfeed.sha256_hex(b) for p, b in blobs.items()}}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        archive.writestr("manifest.json", json.dumps(manifest))
        for path, blob in blobs.items():
            archive.writestr(path, blob)
    return buf.getvalue()


class AppFeedTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "root"
        self.feed_dir = Path(self.tmp.name) / "feed"
        self.feed_dir.mkdir(parents=True)
        # Nakli purana software laga do.
        for cid, (_name, _base, files) in appfeed.COMPONENTS.items():
            for path, _src, _mode in files:
                target = self.root / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(f"purana {cid} {path}\n".encode())
        self.seed = bytes(range(32))  # sirf test key, asal nahi
        self.pub = self.root / appfeed.PUBKEY_REL
        self.pub.parent.mkdir(parents=True, exist_ok=True)
        self.pub.write_text(base64.b64encode(
            appfeed.ed25519_publickey(self.seed)).decode() + "\n")

    def tearDown(self):
        self.tmp.cleanup()

    def client(self, seed=None):
        return appfeed.AppFeed(
            root=str(self.root),
            feed_url=(self.feed_dir / "feed.json").as_uri())

    def publish(self, cid, version, blobs, seed=None, notes="test",
                sequence=1, expires_at=None):
        data = make_package(cid, version, blobs)
        name = f"{cid}-{version}.zip"
        (self.feed_dir / name).write_bytes(data)
        feed = {"format": 1, "sequence": sequence,
                "issued_at": int(time.time()),
                "expires_at": expires_at or int(time.time()) + 86400,
                "components": {cid: {
            "version": version, "file": name, "size": len(data),
            "sha256": appfeed.sha256_hex(data), "notes": notes}}}
        raw = json.dumps(feed, sort_keys=True).encode()
        (self.feed_dir / "feed.json").write_bytes(raw)
        sig = appfeed.ed25519_sign(seed or self.seed, raw)
        (self.feed_dir / "feed.json.sig").write_text(
            base64.b64encode(sig).decode() + "\n")
        return data

    def office_blobs(self, text=b"naya sheets writer\n"):
        return {"usr/local/bin/sadique-office": text}

    def ai_blobs(self, tag=b"naya"):
        return {"usr/local/bin/sadique-ai": tag + b" ai app\n",
                "usr/local/bin/aibar.py": tag + b" pill\n",
                "usr/local/bin/localai.py": tag + b" algorithm\n"}

    def test_ed25519_rfc8032_vector(self):
        seed = bytes.fromhex(
            "9d61b19deffd5a60ba844af492ec2cc4"
            "4449c5697b326919703bac031cae7f60")
        pub = appfeed.ed25519_publickey(seed)
        self.assertEqual(pub.hex(),
                         "d75a980182b10ab7d54bfed3c964073a"
                         "0ee172f3daa62325af021a68f707511a")
        sig = appfeed.ed25519_sign(seed, b"")
        self.assertTrue(appfeed.ed25519_verify(pub, b"", sig))
        self.assertFalse(appfeed.ed25519_verify(pub, b"x", sig))

    def test_signed_update_installs_and_rolls_back(self):
        self.publish("office", "1.0.1", self.office_blobs())
        client = self.client()
        rows = client.available()
        self.assertEqual([(r["id"], r["version"]) for r in rows],
                         [("office", "1.0.1")])
        self.assertGreater(rows[0]["size"], 0)
        result = client.install("office")
        self.assertEqual(result["version"], "1.0.1")
        self.assertEqual(
            (self.root / "usr/local/bin/sadique-office").read_bytes(),
            b"naya sheets writer\n")
        self.assertEqual(client.installed_version("office"), "1.0.1")
        # Dobara wahi update nahi lagta (downgrade/same rok).
        with self.assertRaises(appfeed.FeedError):
            client.install("office")
        client.rollback("office")
        self.assertIn(b"purana office",
                      (self.root / "usr/local/bin/sadique-office")
                      .read_bytes())
        self.assertEqual(client.installed_version("office"), "1.0.0")

    def test_ai_update_without_model(self):
        # Model file kahin rakhi hai; update usay chhoona hi nahi.
        model = self.root / "home/user/.local/share/sadique/model.gguf"
        model.parent.mkdir(parents=True)
        model.write_bytes(b"model-bytes")
        self.publish("ai", "1.0.1", self.ai_blobs())
        client = self.client()
        client.install("ai")
        self.assertEqual(model.read_bytes(), b"model-bytes")
        self.assertIn(b"naya algorithm",
                      (self.root / "usr/local/bin/localai.py").read_bytes())
        client.rollback("ai")
        self.assertIn(b"purana ai",
                      (self.root / "usr/local/bin/localai.py").read_bytes())
        self.assertEqual(model.read_bytes(), b"model-bytes")

    def test_ai_package_cannot_carry_model_or_theme(self):
        blobs = self.ai_blobs()
        blobs["usr/local/share/sadique/model.gguf"] = b"model"
        data = make_package("ai", "1.0.1", blobs)
        with self.assertRaises(appfeed.FeedError):
            self.client().verify_package("ai", "1.0.1", data)
        blobs = self.office_blobs()
        blobs["usr/local/bin/midnight.py"] = b"apna rang"
        data = make_package("office", "1.0.1", blobs)
        with self.assertRaises(appfeed.FeedError):
            self.client().verify_package("office", "1.0.1", data)

    def test_bad_signature_rejects_whole_feed(self):
        self.publish("office", "1.0.1", self.office_blobs(),
                     seed=bytes(range(32, 64)))  # ajnabee key
        with self.assertRaises(appfeed.FeedError):
            self.client().available()
        self.assertIn(b"purana office",
                      (self.root / "usr/local/bin/sadique-office")
                      .read_bytes())

    def test_tampered_package_rejected_old_keeps_running(self):
        data = self.publish("office", "1.0.1", self.office_blobs())
        # Feed sign honay ke baad package badal do: hash nahi milega.
        (self.feed_dir / "office-1.0.1.zip").write_bytes(
            data[:-8] + b"BADBAD!!")
        with self.assertRaises(appfeed.FeedError):
            self.client().install("office")
        self.assertIn(b"purana office",
                      (self.root / "usr/local/bin/sadique-office")
                      .read_bytes())

    def test_no_public_key_means_updates_off(self):
        self.pub.write_text("# abhi key nahi lagi\n")
        self.publish("office", "1.0.1", self.office_blobs())
        with self.assertRaises(appfeed.FeedError):
            self.client().available()

    # -- GitHub secret signing -------------------------------------
    # Test key sirf test hai, asal private key nahi.  Asal key
    # GitHub secret SADIQEOS_FEED_PRIVATE_KEY mein hogi.
    def _dist_with_office(self):
        dist = Path(self.tmp.name) / "dist"
        sign_tool.pack("office", "1.0.1",
                       str(Path(__file__).resolve().parent), str(dist))
        return dist

    def test_secret_env_signs_and_verifies(self):
        dist = self._dist_with_office()
        secret = base64.b64encode(self.seed).decode()
        with mock.patch.dict(os.environ,
                             {"SADIQEOS_FEED_PRIVATE_KEY": secret}):
            sign_tool.feed(str(dist), None, {},
                           key_env="SADIQEOS_FEED_PRIVATE_KEY",
                           pubkey_path=str(self.pub))
        sign_tool.verify(str(dist), str(self.pub))
        # OS client bhi wahi feed qabool kare.
        for name in ("feed.json", "feed.json.sig", "office-1.0.1.zip"):
            (self.feed_dir / name).write_bytes((dist / name).read_bytes())
        rows = self.client().available()
        self.assertEqual([(r["id"], r["version"]) for r in rows],
                         [("office", "1.0.1")])

    def test_missing_secret_refuses_unsigned_feed(self):
        dist = self._dist_with_office()
        with mock.patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(SystemExit):
                sign_tool.feed(str(dist), None, {},
                               key_env="SADIQEOS_FEED_PRIVATE_KEY",
                               pubkey_path=str(self.pub))
        self.assertFalse((dist / "feed.json").exists())
        self.assertFalse((dist / "feed.json.sig").exists())

    def test_wrong_secret_key_rejected_against_pubkey(self):
        dist = self._dist_with_office()
        wrong = base64.b64encode(bytes(range(32, 64))).decode()
        with mock.patch.dict(os.environ,
                             {"SADIQEOS_FEED_PRIVATE_KEY": wrong}):
            with self.assertRaises(SystemExit):
                sign_tool.feed(str(dist), None, {},
                               key_env="SADIQEOS_FEED_PRIVATE_KEY",
                               pubkey_path=str(self.pub))
        self.assertFalse((dist / "feed.json").exists())

    def test_placeholder_pubkey_blocks_publish(self):
        dist = self._dist_with_office()
        self.pub.write_text("# abhi key nahi lagi\n")
        secret = base64.b64encode(self.seed).decode()
        with mock.patch.dict(os.environ,
                             {"SADIQEOS_FEED_PRIVATE_KEY": secret}):
            with self.assertRaises(SystemExit):
                sign_tool.feed(str(dist), None, {},
                               key_env="SADIQEOS_FEED_PRIVATE_KEY",
                               pubkey_path=str(self.pub))
        with self.assertRaises(SystemExit):
            sign_tool.verify(str(dist), str(self.pub))

    def test_old_feed_replay_rejected(self):
        client = self.client()
        self.publish("office", "1.0.1", self.office_blobs(),
                     sequence=5)
        self.assertTrue(client.available())
        # Purani sequence wali feed replay: reject.
        self.publish("office", "1.0.1", self.office_blobs(),
                     sequence=4)
        with self.assertRaises(appfeed.FeedError):
            client.available()
        # Wahi sequence, badla content: reject.
        self.publish("office", "1.0.2", self.office_blobs(b"badla\n"),
                     sequence=5)
        with self.assertRaises(appfeed.FeedError):
            client.available()

    def test_expired_feed_rejected(self):
        self.publish("office", "1.0.1", self.office_blobs(),
                     expires_at=int(time.time()) - 3600)
        with self.assertRaises(appfeed.FeedError):
            self.client().available()

    def test_zip_bomb_rejected(self):
        # Chhota zip, khul kar hadd se bara (zeros compress ho jate).
        big = b"\0" * (appfeed.MAX_FILE + 1)
        data = make_package(
            "office", "1.0.1",
            {"usr/local/bin/sadique-office": big})
        with self.assertRaises(appfeed.FeedError):
            self.client().verify_package("office", "1.0.1", data)
        # Manifest bomb bhi.
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("manifest.json",
                       b" " * (appfeed.MAX_MANIFEST + 1))
            z.writestr("usr/local/bin/sadique-office", b"x")
        with self.assertRaises(appfeed.FeedError):
            self.client().verify_package("office", "1.0.1", buf.getvalue())

    def test_state_path_traversal_ignored(self):
        client = self.client()
        state_dir = self.root / appfeed.STATE_REL
        state_dir.mkdir(parents=True, exist_ok=True)
        (state_dir / "state.json").write_text(json.dumps(
            {"office": {"version": "../../etc/passwd",
                        "previous": "../secret"},
             "shell": {"version": "1.0.1",
                       "previous": "../../etc"}}))
        self.assertEqual(client.installed_version("office"),
                         appfeed.COMPONENTS["office"][1])
        self.assertEqual(client._state()["shell"]["previous"], None)
        with self.assertRaises(appfeed.FeedError):
            client.rollback("../../etc")

    def test_subset_publish_merges_and_version_must_grow(self):
        dist = Path(self.tmp.name) / "dist"
        dist.mkdir()
        # Pehli publish: office 1.0.1.
        self.publish("office", "1.0.1", self.office_blobs(),
                     sequence=3)
        existing = self.feed_dir / "feed.json"
        existing_sig = self.feed_dir / "feed.json.sig"
        # Subset: sirf ai package dist mein, office merge rahe.
        data = make_package("ai", "1.0.1", self.ai_blobs())
        (dist / "ai-1.0.1.zip").write_bytes(data)
        key = Path(self.tmp.name) / "key.txt"
        key.write_text(base64.b64encode(self.seed).decode() + "\n")
        sign_tool.feed(str(dist), str(key), {},
                       pubkey_path=str(self.pub),
                       existing=str(existing),
                       existing_sig=str(existing_sig))
        merged = json.loads((dist / "feed.json").read_text())
        self.assertEqual(merged["sequence"], 4)
        self.assertIn("office", merged["components"])
        self.assertIn("ai", merged["components"])
        self.assertGreater(merged["expires_at"], time.time())
        # Version bara na ho to publish ruk jaye.
        dist2 = Path(self.tmp.name) / "dist2"
        dist2.mkdir()
        data = make_package("office", "1.0.1", self.office_blobs())
        (dist2 / "office-1.0.1.zip").write_bytes(data)
        with self.assertRaises(SystemExit):
            sign_tool.feed(str(dist2), str(key), {},
                           pubkey_path=str(self.pub),
                           existing=str(existing),
                           existing_sig=str(existing_sig))

    def test_keygen_private_key_0600(self):
        # Asal key test mein bhi nahi banani: source parho ke
        # private key pehle lamhe se os.open 0600 se banti hai.
        source = (Path(__file__).resolve().parent
                  / "appfeed-sign.py").read_text()
        self.assertIn("os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600",
                      source)

    def test_status_lists_every_component(self):
        rows = self.client().status()
        ids = {r["id"] for r in rows}
        self.assertTrue({"office", "browser", "player", "files",
                         "terminal", "notepad", "ai", "center",
                         "shell", "theme"} <= ids)


if __name__ == "__main__":
    unittest.main(verbosity=2)
