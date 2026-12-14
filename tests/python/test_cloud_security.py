"""Cloud credentials stay where they belong, and R2 snapshots restore safely (no network needed).

- cloud_gpu._call_modal no longer forwards MODAL_TOKEN_ID/SECRET to an endpoint unless asked to.
- file_transfer.upload_to_storage does not fall back to public hosts when R2 is configured.
- cloud_storage's expiry, names, snapshot filter and restore, against an in-memory S3 stand-in.
"""
from __future__ import annotations

import io
import json
import os
import sys
import tarfile
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import cloud_gpu  # noqa: E402
import cloud_storage  # noqa: E402
import file_transfer  # noqa: E402

FAKE_R2 = {"R2_ACCOUNT_ID": "a" * 32, "R2_ACCESS_KEY_ID": "b" * 32,
           "R2_SECRET_ACCESS_KEY": "c" * 64, "R2_BUCKET_NAME": "test-bucket"}


class _Recorder(BaseHTTPRequestHandler):
    seen: list[dict] = []

    def do_POST(self):  # noqa: N802
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        _Recorder.seen.append(dict(self.headers))
        body = json.dumps({"ok": True}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class ModalTokenIsNotForwarded(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), _Recorder)
        cls.url = f"http://127.0.0.1:{cls.server.server_port}/"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def call(self, **env):
        _Recorder.seen.clear()
        with mock.patch.dict(os.environ, {"NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1", **env}):
            result, _ = cloud_gpu._call_modal({"x": 1}, self.url, "tok-id", "tok-secret", timeout=10)
        self.assertEqual(result, {"ok": True})
        return _Recorder.seen[-1]

    def test_the_account_token_stays_home_by_default(self):
        headers = {k.lower(): v for k, v in self.call(MODAL_ENDPOINT_SEND_TOKEN="").items()}
        self.assertNotIn("authorization", headers)

    def test_an_app_that_checks_the_header_can_ask_for_it(self):
        headers = {k.lower(): v for k, v in self.call(MODAL_ENDPOINT_SEND_TOKEN="1").items()}
        self.assertEqual(headers["authorization"], "Bearer tok-id:tok-secret")


class PublicHostsAreALastResort(unittest.TestCase):
    def env(self, r2: bool, flag: str | None):
        env = {k: "" for k in FAKE_R2}
        if r2:
            env.update(FAKE_R2)
        env["FILE_TRANSFER_PUBLIC_FALLBACK"] = flag if flag is not None else ""
        return mock.patch.dict(os.environ, env)

    def test_the_default_follows_whether_r2_is_configured(self):
        with mock.patch("dotenv.load_dotenv"):
            with self.env(r2=True, flag=None):
                self.assertFalse(file_transfer.public_fallback_allowed())
            with self.env(r2=False, flag=None):
                self.assertTrue(file_transfer.public_fallback_allowed())

    def test_the_flag_wins_either_way(self):
        with mock.patch("dotenv.load_dotenv"):
            with self.env(r2=True, flag="1"):
                self.assertTrue(file_transfer.public_fallback_allowed())
            with self.env(r2=False, flag="0"):
                self.assertFalse(file_transfer.public_fallback_allowed())

    def test_a_failed_r2_upload_does_not_go_public(self):
        with tempfile.NamedTemporaryFile(suffix=".wav") as f, mock.patch("dotenv.load_dotenv"), \
                self.env(r2=True, flag=None), \
                mock.patch.object(file_transfer, "upload_to_r2", return_value=(None, None)), \
                mock.patch.object(file_transfer, "_upload_to_litterbox") as litterbox, \
                mock.patch.object(file_transfer, "_upload_to_0x0") as zero:
            self.assertEqual(file_transfer.upload_to_storage(f.name, "test/input"), (None, None))
            litterbox.assert_not_called()
            zero.assert_not_called()


def _has_grpclib() -> bool:
    try:
        import grpclib.client  # noqa: F401
        return True
    except ImportError:
        return False


@unittest.skipUnless(_has_grpclib(), "needs the modal extra (uv sync --extra modal)")
class ModalTrustsTheSessionProxy(unittest.TestCase):
    def test_grpclib_loads_the_bundle_ssl_cert_file_names(self):
        import ssl
        import grpclib.client as gc
        import modal_cloud
        bundle = os.environ.get("SSL_CERT_FILE") or ssl.get_default_verify_paths().cafile
        if not bundle or not os.path.isfile(bundle):
            self.skipTest("no CA bundle on this machine to load")
        channel = gc.Channel.__new__(gc.Channel)
        with mock.patch.dict(os.environ, {"SSL_CERT_FILE": ""}):
            before = channel._get_default_ssl_context().cert_store_stats()["x509_ca"]
        with mock.patch.dict(os.environ, {"SSL_CERT_FILE": bundle}):
            self.assertTrue(modal_cloud.trust_ssl_cert_file())
            self.assertTrue(modal_cloud.trust_ssl_cert_file())      # idempotent
            after = channel._get_default_ssl_context().cert_store_stats()["x509_ca"]
        self.assertGreaterEqual(after, before)
        self.assertTrue(getattr(gc.Channel, "_toolkit_trusts_ssl_cert_file", False))
        self.assertTrue(channel._get_default_ssl_context().check_hostname)   # verification stays on


class FakeS3:
    """Just enough of boto3's S3 client for cloud_storage's snapshot code."""

    def __init__(self):
        self.objects: dict[str, bytes] = {}

    def put_object(self, Bucket, Key, Body, **_):  # noqa: N803
        self.objects[Key] = Body if isinstance(Body, bytes) else Body.read()

    def get_object(self, Bucket, Key):  # noqa: N803
        return {"Body": io.BytesIO(self.objects[Key])}


class Storage(unittest.TestCase):
    def test_expiry_reads_units_and_stays_within_seven_days(self):
        self.assertEqual(cloud_storage.parse_expiry("90s"), 90)
        self.assertEqual(cloud_storage.parse_expiry("15m"), 900)
        self.assertEqual(cloud_storage.parse_expiry("24h"), 86400)
        self.assertEqual(cloud_storage.parse_expiry("7d"), 604800)
        for bad in ("8d", "0", "soon", "-5m"):
            with self.assertRaises(cloud_storage.StorageError):
                cloud_storage.parse_expiry(bad)

    def test_names_are_safe_path_parts(self):
        self.assertEqual(cloud_storage.check_name("block-frame-intro"), "block-frame-intro")
        for bad in ("../etc", "Has Caps", "", "a/b", "-lead"):
            with self.assertRaises(cloud_storage.StorageError):
                cloud_storage.check_name(bad)

    def test_a_snapshot_leaves_out_what_npm_and_renders_rebuild_and_restores_the_rest(self):
        fake = FakeS3()
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(cloud_storage, "r2", return_value=(fake, "bucket")):
            proj = Path(tmp) / "demo-video"
            for rel, data in {"src/index.ts": "x", "public/audio/vo.mp3": "vo", "project.json": "{}",
                              "node_modules/pkg/i.js": "skip", "out/video.mp4": "skip",
                              ".remotion/cache": "skip"}.items():
                (proj / rel).parent.mkdir(parents=True, exist_ok=True)
                (proj / rel).write_text(data)
            os.symlink("/etc/hostname", proj / "src" / "outside")
            latest = cloud_storage.push_project(proj)
            self.assertEqual(latest["files"], 3)
            dest = Path(tmp) / "restored"
            res = cloud_storage.pull_project("demo-video", dest=dest)
            got = sorted(str(p.relative_to(dest)) for p in dest.rglob("*") if p.is_file() or p.is_symlink())
            self.assertEqual(got, ["project.json", "public/audio/vo.mp3", "src/index.ts"])
            self.assertEqual(res["files"], 3)
            with self.assertRaises(cloud_storage.StorageError):      # never overwrite silently
                cloud_storage.pull_project("demo-video", dest=dest)

    def test_a_snapshot_with_paths_outside_its_folder_is_refused(self):
        fake = FakeS3()
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as tar:
            info = tarfile.TarInfo("demo-video/../../escape.txt")
            info.size = 1
            tar.addfile(info, io.BytesIO(b"x"))
        fake.objects["projects/demo-video/latest.json"] = json.dumps(
            {"key": "projects/demo-video/snapshots/s.tar.gz"}).encode()
        fake.objects["projects/demo-video/snapshots/s.tar.gz"] = buf.getvalue()
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(cloud_storage, "r2", return_value=(fake, "bucket")):
            with self.assertRaises(Exception):
                cloud_storage.pull_project("demo-video", dest=Path(tmp) / "out")
            self.assertFalse((Path(tmp).parent / "escape.txt").exists())


if __name__ == "__main__":
    unittest.main()
