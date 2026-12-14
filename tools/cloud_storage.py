#!/usr/bin/env python3
"""Cloudflare R2 as the lasting store of a cloud session: renders, project snapshots and private links.

A cloud container is thrown away when its session ends, and projects/, out/ and every MP4 are gitignored, so
whatever should outlive the session goes to R2. Credentials come from the environment (R2_ACCOUNT_ID,
R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_BUCKET_NAME; a .env is read too), never from arguments, and are
never printed. The bucket stays private: a file is shared through a presigned URL that stops working when it
expires (1 second to 7 days, the most S3 signatures allow).

    uv run tools/cloud_storage.py check                                      # write, sign, read back, delete
    uv run tools/cloud_storage.py deliver out/video.mp4 --project my-video   # renders/my-video/<stamp>/video.mp4 + link
    uv run tools/cloud_storage.py url renders/my-video/<stamp>/video.mp4 --expires 3d
    uv run tools/cloud_storage.py upload logo.png --key assets/my-brand/logo.png
    uv run tools/cloud_storage.py download renders/my-video/<stamp>/video.mp4 out/video.mp4
    uv run tools/cloud_storage.py ls renders/my-video/
    uv run tools/cloud_storage.py rm assets/old.png
    uv run tools/cloud_storage.py push-project projects/my-video             # snapshot, no node_modules or out/
    uv run tools/cloud_storage.py pull-project my-video                      # restore the latest snapshot
    uv run tools/cloud_storage.py projects                                   # every project with a snapshot

Bucket layout (docs/cloud.md):
    renders/<project>/<stamp>/<file>         finished videos, each with manifest.json beside it (kept)
    projects/<project>/snapshots/<stamp>.tar.gz and projects/<project>/latest.json   (kept)
    assets/...                               anything uploaded with --key (kept)
    cloud-render/<job>/...                   GitHub Actions render jobs (tools/cloud_render.py)
    <tool>/input/, <tool>/results/           cloud GPU transfers, deleted by the tools after use
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import mimetypes
import re
import subprocess
import sys
import tarfile
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

TOOLKIT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

MAX_EXPIRY = 7 * 24 * 3600          # SigV4 presigned URLs cannot outlive 7 days
DEFAULT_EXPIRY = 24 * 3600
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
# Rebuilt by npm ci / renders / caches: never part of a snapshot.
SNAPSHOT_EXCLUDE = {"node_modules", ".remotion", "out", "build", "dist", "__pycache__", ".venv",
                    ".text_cache", ".DS_Store", ".cache"}


class StorageError(RuntimeError):
    pass


# ── client ────────────────────────────────────────────────────────────────

def r2():
    """(client, bucket) for R2, with the keys passed explicitly so boto3 never falls back to AWS_* variables."""
    from config import get_r2_config
    cfg = get_r2_config()
    if not cfg:
        raise StorageError("R2 is not configured: set R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY "
                           "and R2_BUCKET_NAME (environment variables, or .env)")
    import boto3
    from botocore.config import Config
    client = boto3.client(
        "s3",
        endpoint_url=cfg["endpoint_url"],
        aws_access_key_id=cfg["access_key_id"],
        aws_secret_access_key=cfg["secret_access_key"],
        region_name="auto",
        config=Config(signature_version="s3v4", retries={"max_attempts": 5, "mode": "standard"}),
    )
    return client, cfg["bucket_name"]


# ── helpers ───────────────────────────────────────────────────────────────

def parse_expiry(text: str | int | None) -> int:
    """'90s', '15m', '24h', '7d' or plain seconds, within 1 second to 7 days."""
    if text is None:
        return DEFAULT_EXPIRY
    if isinstance(text, int):
        seconds = text
    else:
        m = re.fullmatch(r"\s*(\d+)\s*([smhd]?)\s*", str(text).lower())
        if not m:
            raise StorageError(f"can't read expiry {text!r}: use e.g. 90s, 15m, 24h or 7d")
        seconds = int(m.group(1)) * {"": 1, "s": 1, "m": 60, "h": 3600, "d": 86400}[m.group(2)]
    if not 1 <= seconds <= MAX_EXPIRY:
        raise StorageError(f"expiry must be between 1 second and 7 days (got {seconds} s)")
    return seconds


def check_name(name: str, what: str = "project") -> str:
    if not NAME_RE.match(name):
        raise StorageError(f"{what} name {name!r}: use lower-case letters, digits, '.', '_' or '-' (max 64)")
    return name


def stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def content_type(path: Path | str) -> str:
    return mimetypes.guess_type(str(path))[0] or "application/octet-stream"


def git_commit() -> str | None:
    try:
        return subprocess.run(["git", "-C", str(TOOLKIT_ROOT), "rev-parse", "--short", "HEAD"],
                              capture_output=True, text=True, timeout=10).stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def probe_media(path: Path) -> dict:
    """Duration and stream facts for a video or audio file (empty when ffprobe can't read it)."""
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries",
             "format=duration:stream=codec_type,codec_name,width,height,r_frame_rate,sample_rate,channels",
             "-of", "json", str(path)], capture_output=True, text=True, timeout=60)
        data = json.loads(out.stdout or "{}")
    except (OSError, subprocess.SubprocessError, ValueError):
        return {}
    info: dict = {}
    if "format" in data and "duration" in data["format"]:
        info["duration_s"] = round(float(data["format"]["duration"]), 3)
    for s in data.get("streams", []):
        if s.get("codec_type") == "video" and "video" not in info:
            info["video"] = {k: s.get(k) for k in ("codec_name", "width", "height", "r_frame_rate")}
        if s.get("codec_type") == "audio" and "audio" not in info:
            info["audio"] = {k: s.get(k) for k in ("codec_name", "sample_rate", "channels")}
    return info


# ── core operations ───────────────────────────────────────────────────────

def presign(key: str, expires: int = DEFAULT_EXPIRY, download_name: str | None = None,
            attachment: bool = False, client=None, bucket: str | None = None) -> dict:
    """A presigned GET URL for one object. `attachment` makes browsers save it instead of playing it."""
    if client is None:
        client, bucket = r2()
    client.head_object(Bucket=bucket, Key=key)          # a link to a missing object is no link
    params = {"Bucket": bucket, "Key": key}
    name = (download_name or Path(key).name).replace('"', "")
    params["ResponseContentDisposition"] = f'{"attachment" if attachment else "inline"}; filename="{name}"'
    url = client.generate_presigned_url("get_object", Params=params, ExpiresIn=expires)
    until = datetime.now(timezone.utc) + timedelta(seconds=expires)
    return {"key": key, "url": url, "expires_in_s": expires,
            "expires_at_utc": until.strftime("%Y-%m-%dT%H:%M:%SZ")}


def upload(path: Path, key: str, metadata: dict | None = None, client=None, bucket: str | None = None) -> dict:
    """Upload a file (multipart when large) with its type and sha256; returns what was stored."""
    if client is None:
        client, bucket = r2()
    path = Path(path)
    if not path.is_file():
        raise StorageError(f"no such file: {path}")
    digest = sha256_file(path)
    meta = {"sha256": digest, **{k: str(v) for k, v in (metadata or {}).items()}}
    client.upload_file(str(path), bucket, key,
                       ExtraArgs={"ContentType": content_type(path), "Metadata": meta})
    head = client.head_object(Bucket=bucket, Key=key)
    if head["ContentLength"] != path.stat().st_size:
        raise StorageError(f"size mismatch after upload of {key}")
    return {"key": key, "bytes": head["ContentLength"], "sha256": digest, "content_type": head.get("ContentType")}


def put_json(key: str, data: dict, client=None, bucket: str | None = None) -> None:
    if client is None:
        client, bucket = r2()
    client.put_object(Bucket=bucket, Key=key, Body=json.dumps(data, indent=2).encode(),
                      ContentType="application/json")


def get_json(key: str, client=None, bucket: str | None = None) -> dict:
    if client is None:
        client, bucket = r2()
    return json.loads(client.get_object(Bucket=bucket, Key=key)["Body"].read())


def download(key: str, dest: Path, client=None, bucket: str | None = None) -> Path:
    if client is None:
        client, bucket = r2()
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    client.download_file(bucket, key, str(dest))
    return dest


def list_keys(prefix: str = "", client=None, bucket: str | None = None) -> list[dict]:
    if client is None:
        client, bucket = r2()
    out, token = [], None
    while True:
        kw = {"Bucket": bucket, "Prefix": prefix, "MaxKeys": 1000}
        if token:
            kw["ContinuationToken"] = token
        page = client.list_objects_v2(**kw)
        for o in page.get("Contents", []):
            out.append({"key": o["Key"], "bytes": o["Size"],
                        "modified_utc": o["LastModified"].strftime("%Y-%m-%dT%H:%M:%SZ")})
        if not page.get("IsTruncated"):
            return out
        token = page.get("NextContinuationToken")


def deliver(path: Path, project: str, expires: int = DEFAULT_EXPIRY, attachment: bool = False,
            label: str | None = None) -> dict:
    """Keep a finished render under renders/<project>/<stamp>/ with a manifest, and sign a link to it."""
    client, bucket = r2()
    path = Path(path)
    check_name(project)
    base = f"renders/{project}/{label or stamp()}"
    key = f"{base}/{path.name}"
    info = probe_media(path)
    stored = upload(path, key, {"project": project}, client, bucket)
    manifest = {"project": project, "file": path.name, **stored, **info,
                "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "toolkit_commit": git_commit()}
    put_json(f"{base}/manifest.json", manifest, client, bucket)
    link = presign(key, expires, path.name, attachment, client, bucket)
    return {**manifest, "manifest_key": f"{base}/manifest.json", **link}


# ── project snapshots ─────────────────────────────────────────────────────

def _snapshot_filter(include_out: bool):
    skip = SNAPSHOT_EXCLUDE - ({"out"} if include_out else set())

    def keep(info: tarfile.TarInfo):
        parts = Path(info.name).parts
        if any(p in skip for p in parts[1:]):          # parts[0] is the project folder itself
            return None
        if info.issym() or info.islnk():               # links can point anywhere: leave them out
            return None
        return info
    return keep


def pack_project(project_dir: Path, include_out: bool = False) -> tuple[str, bytes, list[tarfile.TarInfo]]:
    """(name, tar.gz bytes, file members) of a project folder, without what npm ci and renders rebuild."""
    project_dir = Path(project_dir).resolve()
    if not project_dir.is_dir():
        raise StorageError(f"no such project folder: {project_dir}")
    name = check_name(project_dir.name)
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        tar.add(project_dir, arcname=name, filter=_snapshot_filter(include_out))
    data = buf.getvalue()
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
        members = [m for m in tar.getmembers() if m.isfile()]
    return name, data, members


def unpack_project(body: bytes, name: str, dest: Path) -> int:
    """Extract a pack_project archive into dest; returns the number of files. Refuses anything outside it."""
    restored = 0
    with tarfile.open(fileobj=io.BytesIO(body), mode="r:gz") as tar:
        for m in tar.getmembers():
            parts = Path(m.name).parts
            if not parts or parts[0] != name:
                raise StorageError(f"unexpected path in snapshot: {m.name}")
            m.name = str(Path(*parts[1:])) if len(parts) > 1 else "."
            if m.isfile():
                restored += 1
        dest.mkdir(parents=True, exist_ok=True)
        tar.extractall(dest, filter="data")             # refuses absolute paths, '..' and links outside
    return restored


def push_project(project_dir: Path, include_out: bool = False) -> dict:
    name, data, members = pack_project(project_dir, include_out)
    client, bucket = r2()
    snap = stamp()
    key = f"projects/{name}/snapshots/{snap}.tar.gz"
    digest = hashlib.sha256(data).hexdigest()
    client.put_object(Bucket=bucket, Key=key, Body=data, ContentType="application/gzip",
                      Metadata={"sha256": digest, "project": name})
    latest = {"project": name, "snapshot": snap, "key": key, "bytes": len(data), "sha256": digest,
              "files": len(members), "unpacked_bytes": sum(m.size for m in members),
              "include_out": include_out, "toolkit_commit": git_commit(),
              "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    put_json(f"projects/{name}/latest.json", latest, client, bucket)
    return latest


def pull_project(name: str, snapshot: str | None = None, dest: Path | None = None, force: bool = False) -> dict:
    check_name(name)
    client, bucket = r2()
    if snapshot:
        key = f"projects/{name}/snapshots/{snapshot}.tar.gz"
    else:
        key = get_json(f"projects/{name}/latest.json", client, bucket)["key"]
    dest = Path(dest) if dest else TOOLKIT_ROOT / "projects" / name
    if dest.exists() and any(dest.iterdir()) and not force:
        raise StorageError(f"{dest} exists and is not empty: pass --force to overwrite files in it")
    body = client.get_object(Bucket=bucket, Key=key)["Body"].read()
    restored = unpack_project(body, name, dest)
    return {"project": name, "key": key, "dest": str(dest), "files": restored}


def list_projects() -> list[dict]:
    client, bucket = r2()
    page = client.list_objects_v2(Bucket=bucket, Prefix="projects/", Delimiter="/")
    out = []
    for p in page.get("CommonPrefixes", []):
        name = p["Prefix"].split("/")[1]
        try:
            latest = get_json(f"projects/{name}/latest.json", client, bucket)
            out.append({"project": name, "snapshot": latest.get("snapshot"), "files": latest.get("files"),
                        "bytes": latest.get("bytes")})
        except Exception:
            out.append({"project": name, "snapshot": None})
    return out


# ── health check ──────────────────────────────────────────────────────────

def check() -> dict:
    """Write an object, read it through a presigned URL, confirm a tampered or unsigned read is refused,
    then delete it. Reports each step; ok is True only when every step passed."""
    import requests
    steps: list[dict] = []

    def step(name, ok, detail=""):
        steps.append({"step": name, "ok": bool(ok), "detail": detail})
        return ok

    try:
        client, bucket = r2()
    except StorageError as e:
        step("configured", False, str(e))
        return {"ok": False, "steps": steps}
    step("configured", True, f"bucket {bucket}")
    key = f"_healthcheck/{stamp()}-{uuid.uuid4().hex[:8]}.txt"
    body = b"cloud_storage check\n"
    try:
        client.put_object(Bucket=bucket, Key=key, Body=body, ContentType="text/plain")
        step("write", True)
        link = presign(key, 120, client=client, bucket=bucket)
        r = requests.get(link["url"], timeout=30)
        step("signed read", r.status_code == 200 and r.content == body, f"HTTP {r.status_code}")
        step("inline disposition", "inline" in r.headers.get("Content-Disposition", ""),
             r.headers.get("Content-Disposition", "header missing"))
        bad = re.sub(r"(X-Amz-Signature=)([0-9a-f])", lambda m: m.group(1) + ("0" if m.group(2) != "0" else "1"),
                     link["url"])
        r = requests.get(bad, timeout=30)
        step("tampered link refused", r.status_code in (400, 403), f"HTTP {r.status_code}")
        endpoint = client.meta.endpoint_url.rstrip("/")
        r = requests.get(f"{endpoint}/{bucket}/{key}", timeout=30)
        step("unsigned read refused (bucket private)", r.status_code in (400, 401, 403), f"HTTP {r.status_code}")
    except Exception as e:  # noqa: BLE001 - report, don't raise, from a health check
        step("round trip", False, f"{type(e).__name__}: {e}")
    finally:
        try:
            client.delete_object(Bucket=bucket, Key=key)
            step("delete", True)
        except Exception as e:  # noqa: BLE001
            step("delete", False, f"{type(e).__name__}: {e}")
    return {"ok": all(s["ok"] for s in steps), "steps": steps}


# ── CLI ───────────────────────────────────────────────────────────────────

def _human(n: int | None) -> str:
    if n is None:
        return "?"
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return str(n)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check", help="round trip through R2 and a signed link; exit 1 on any failure")
    p = sub.add_parser("deliver", help="keep a render under renders/<project>/<stamp>/ and sign a link")
    p.add_argument("file", type=Path)
    p.add_argument("--project", required=True)
    p.add_argument("--expires", default="24h", help="link lifetime, up to 7d (default 24h)")
    p.add_argument("--label", help="folder name instead of the UTC time stamp")
    p.add_argument("--download", action="store_true", help="browsers save the file instead of playing it")
    p = sub.add_parser("url", help="sign a link to an existing object")
    p.add_argument("key")
    p.add_argument("--expires", default="24h")
    p.add_argument("--download", action="store_true")
    p = sub.add_parser("upload", help="upload a file to an exact key")
    p.add_argument("file", type=Path)
    p.add_argument("--key", required=True)
    p.add_argument("--expires", default=None, help="also sign a link with this lifetime")
    p = sub.add_parser("download", help="download an object")
    p.add_argument("key")
    p.add_argument("dest", type=Path, nargs="?")
    p = sub.add_parser("ls", help="list objects under a prefix")
    p.add_argument("prefix", nargs="?", default="")
    p = sub.add_parser("rm", help="delete one object")
    p.add_argument("key")
    p = sub.add_parser("push-project", help="snapshot a project folder to R2")
    p.add_argument("project_dir", type=Path)
    p.add_argument("--include-out", action="store_true", help="keep out/ (renders) in the snapshot")
    p = sub.add_parser("pull-project", help="restore a project snapshot into projects/<name>")
    p.add_argument("name")
    p.add_argument("--snapshot", help="a snapshot stamp (default: the latest)")
    p.add_argument("--dest", type=Path)
    p.add_argument("--force", action="store_true")
    sub.add_parser("projects", help="list projects with a snapshot")
    a = ap.parse_args(argv)

    try:
        if a.cmd == "check":
            res = check()
        elif a.cmd == "deliver":
            res = deliver(a.file, a.project, parse_expiry(a.expires), a.download, a.label)
        elif a.cmd == "url":
            res = presign(a.key, parse_expiry(a.expires), attachment=a.download)
        elif a.cmd == "upload":
            client, bucket = r2()
            res = upload(a.file, a.key, client=client, bucket=bucket)
            if a.expires:
                res.update(presign(a.key, parse_expiry(a.expires), client=client, bucket=bucket))
        elif a.cmd == "download":
            dest = a.dest or Path(Path(a.key).name)
            res = {"key": a.key, "dest": str(download(a.key, dest))}
        elif a.cmd == "ls":
            res = {"prefix": a.prefix, "objects": list_keys(a.prefix)}
        elif a.cmd == "rm":
            client, bucket = r2()
            client.delete_object(Bucket=bucket, Key=a.key)
            res = {"deleted": a.key}
        elif a.cmd == "push-project":
            res = push_project(a.project_dir, a.include_out)
        elif a.cmd == "pull-project":
            res = pull_project(a.name, a.snapshot, a.dest, a.force)
        elif a.cmd == "projects":
            res = {"projects": list_projects()}
    except StorageError as e:
        print(json.dumps({"ok": False, "error": str(e)}) if a.json else f"error: {e}", file=sys.stderr)
        return 1
    except Exception as e:  # botocore errors carry the R2 code; never the credentials
        msg = getattr(e, "response", {}).get("Error", {}).get("Code") if hasattr(e, "response") else None
        print(f"error: {msg or type(e).__name__}: {e}", file=sys.stderr)
        return 1

    if a.json:
        print(json.dumps(res, indent=2))
    elif a.cmd == "check":
        for s in res["steps"]:
            print(f"  [{'x' if s['ok'] else ' '}] {s['step']}" + (f" ({s['detail']})" if s["detail"] else ""))
        print("R2 ready" if res["ok"] else "R2 check FAILED")
    elif a.cmd == "ls":
        for o in res["objects"]:
            print(f"{o['modified_utc']}  {_human(o['bytes']):>9}  {o['key']}")
        print(f"{len(res['objects'])} objects")
    elif a.cmd == "projects":
        for p in res["projects"]:
            print(f"{p['project']:32s} {p.get('snapshot') or '-':16s} {p.get('files') or '-'} files  "
                  f"{_human(p.get('bytes'))}")
    else:
        for k, v in res.items():
            if k != "url":
                print(f"{k}: {v}")
        if "url" in res:
            print(f"\nurl (expires {res['expires_at_utc']}):\n{res['url']}")
    return 0 if res.get("ok", True) else 1


if __name__ == "__main__":
    sys.exit(main())
