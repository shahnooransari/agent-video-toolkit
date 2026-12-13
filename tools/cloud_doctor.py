#!/usr/bin/env python3
"""What works in this cloud session, checked rather than assumed. Run it at the start of a session.

    uv run tools/cloud_doctor.py             # tools, keys (names only), R2, ElevenLabs, Modal, GitHub Actions
    uv run tools/cloud_doctor.py --offline   # no network: tools and which keys are set
    uv run tools/cloud_doctor.py --json

It spends nothing: no GPU call, no speech, no render. Key values are never printed, only whether a variable
is set. Exit 1 when something a render needs (Node, ffmpeg, the Python environment) is missing.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

KEY_GROUPS = {
    "R2 storage": ["R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET_NAME"],
    "Modal CLI (deploys)": ["MODAL_TOKEN_ID", "MODAL_TOKEN_SECRET"],
    "ElevenLabs API (toolkit scripts)": ["ELEVENLABS_API_KEY"],
    "Ideogram (thumbnails, text in images)": ["IDEOGRAM_API_KEY"],
    "RunPod (alternative GPU)": ["RUNPOD_API_KEY"],
    "YouTube upload": ["YOUTUBE_CLIENT_SECRETS_FILE"],
}
MODAL_ENDPOINTS = ["QWEN3_TTS", "FLUX2", "IMAGE_EDIT", "UPSCALE", "MUSIC_GEN", "SADTALKER", "SOULX",
                   "DEWATERMARK", "LTX2"]


def versions() -> dict:
    out = {}
    for line in (ROOT / "scripts" / "cloud" / "versions.env").read_text().splitlines():
        m = re.match(r'^([A-Z_]+)="?([^"#]*)"?', line.strip())
        if m:
            out[m.group(1)] = m.group(2).strip()
    return out


def run(cmd: list[str], timeout: int = 30) -> tuple[int, str]:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout or r.stderr).strip()
    except (OSError, subprocess.SubprocessError) as e:
        return 1, str(e)


def check_tools(v: dict) -> list[dict]:
    rows = []

    def row(name, ok, detail, required=True):
        rows.append({"check": name, "ok": bool(ok), "detail": detail, "required": required})

    code, out = run(["node", "--version"])
    major = out.lstrip("v").split(".")[0] if code == 0 else None
    row("Node.js", code == 0, f"{out} (versions.env: {v.get('NODE_MAJOR')}.x)" if code == 0 else "missing")
    code, out = run(["uv", "--version"])
    row("uv", code == 0, out if code == 0 else "missing")
    py = ROOT / ".venv" / "bin" / "python"
    code, out = run([str(py), "--version"]) if py.exists() else (1, "no .venv: bash scripts/cloud/setup.sh")
    row("Python env (.venv)", code == 0, out)
    code, out = run(["ffmpeg", "-version"])
    row("FFmpeg", code == 0, out.splitlines()[0] if code == 0 else "missing")
    wrapper = ROOT / "scripts" / "cloud" / "chrome-via-proxy.sh"
    shell = Path("/opt/pw-browsers/chromium_headless_shell")
    row("Chrome wrapper for Remotion", wrapper.exists() and os.access(wrapper, os.X_OK),
        f"{wrapper.relative_to(ROOT)}" + ("" if shell.exists() else " (no session headless shell; "
                                                                     "it will use the project's pinned one)"))
    warm = []
    for project in v.get("WARM_PROJECTS", "").split():
        has = list((ROOT / project / "node_modules" / ".remotion").glob("chrome-headless-shell/*"))
        warm.append(f"{project}: {'ready' if has else 'not installed'}")
    row("Remotion projects installed", True, "; ".join(warm) or "none listed", required=False)
    if major and v.get("NODE_MAJOR") and major != v["NODE_MAJOR"]:
        rows.append({"check": "Node major", "ok": False, "required": False,
                     "detail": f"Node {major}, set up and tested on {v['NODE_MAJOR']}"})
    return rows


def check_keys() -> list[dict]:
    rows = []
    for group, names in KEY_GROUPS.items():
        have = [n for n in names if os.environ.get(n, "").strip()]
        rows.append({"group": group, "set": have, "missing": [n for n in names if n not in have],
                     "ok": len(have) == len(names)})
    endpoints = [e for e in MODAL_ENDPOINTS if os.environ.get(f"MODAL_{e}_ENDPOINT_URL", "").startswith("https://")]
    rows.append({"group": "Modal GPU endpoints", "set": [f"MODAL_{e}_ENDPOINT_URL" for e in endpoints],
                 "missing": [f"MODAL_{e}_ENDPOINT_URL" for e in MODAL_ENDPOINTS if e not in endpoints],
                 "ok": len(endpoints) == len(MODAL_ENDPOINTS)})
    return rows


def check_r2() -> dict:
    try:
        import cloud_storage
        res = cloud_storage.check()
        failed = [s["step"] for s in res["steps"] if not s["ok"]]
        return {"ok": res["ok"], "detail": "write, signed read, private bucket, delete" if res["ok"]
                else f"failed: {', '.join(failed)}"}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "detail": f"{type(e).__name__}: {e}"}


def check_elevenlabs() -> dict:
    key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if not key:
        return {"ok": False, "detail": "ELEVENLABS_API_KEY not set (the ElevenLabs connector still works)"}
    import requests
    try:
        r = requests.get("https://api.elevenlabs.io/v1/user/subscription", headers={"xi-api-key": key}, timeout=20)
    except requests.RequestException as e:
        return {"ok": False, "detail": f"{type(e).__name__}"}
    if r.status_code != 200:
        return {"ok": False, "detail": f"HTTP {r.status_code}: key refused"}
    d = r.json()
    left = (d.get("character_limit") or 0) - (d.get("character_count") or 0)
    return {"ok": True, "tier": d.get("tier"), "detail": f"tier {d.get('tier')}, {left} characters left this period"}


def check_modal() -> dict:
    if not (os.environ.get("MODAL_TOKEN_ID") and os.environ.get("MODAL_TOKEN_SECRET")):
        return {"ok": None, "detail": "no MODAL_TOKEN_ID/SECRET: deployed endpoints can be called, apps can't be "
                                      "deployed or listed"}
    code, out = run([sys.executable, str(ROOT / "tools" / "modal_cloud.py"), "app", "list", "--json"], timeout=90)
    if code != 0:
        return {"ok": False, "detail": out.splitlines()[-1][:200] if out else "modal app list failed"}
    try:
        apps = json.loads(out)
        names = [a.get("description") or a.get("Description") for a in apps]
        toolkit = [n for n in names if n and n.startswith("video-toolkit-")]
        return {"ok": True, "detail": f"{len(toolkit)} toolkit apps deployed"}
    except ValueError:
        return {"ok": True, "detail": "modal app list answered"}


def check_github() -> dict:
    if not shutil.which("gh"):
        return {"ok": None, "detail": "gh not installed"}
    code, remote = run(["git", "-C", str(ROOT), "remote", "get-url", "origin"])
    m = re.search(r"github\.com[:/]([^/]+)/([^/.]+)", remote or "")
    if code != 0 or not m:
        return {"ok": None, "detail": "no GitHub origin"}
    repo = f"{m.group(1)}/{m.group(2)}"
    code, out = run(["gh", "api", f"repos/{repo}/actions/workflows", "--jq",
                     "[.total_count, ([.workflows[].path] | index(\".github/workflows/cloud-render.yml\"))] | @json"])
    if code != 0:
        return {"ok": False, "repo": repo, "detail": out[:200]}
    total, idx = json.loads(out)
    if total == 0:
        return {"ok": False, "repo": repo, "detail": "GitHub Actions is off for this repository (0 workflows "
                                                    "registered): enable it in the repository's Actions tab"}
    if idx is None:
        return {"ok": False, "repo": repo, "detail": f"{total} workflows, but cloud-render.yml is not on the "
                                                    "default branch yet"}
    return {"ok": True, "repo": repo, "detail": f"cloud-render.yml registered ({total} workflows)"}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--offline", action="store_true", help="skip the network checks")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    v = versions()
    report = {"tools": check_tools(v), "keys": check_keys()}
    if not a.offline:
        report["network"] = {"R2": check_r2(), "ElevenLabs API": check_elevenlabs(),
                             "Modal control plane": check_modal(), "GitHub Actions": check_github()}
    blocking = [r["check"] for r in report["tools"] if r["required"] and not r["ok"]]
    report["ready_to_render"] = not blocking

    if a.json:
        print(json.dumps(report, indent=2))
        return 0 if not blocking else 1

    mark = {True: "x", False: " ", None: "-"}
    print("Tools:")
    for r in report["tools"]:
        print(f"  [{mark[r['ok']]}] {r['check']}: {r['detail']}")
    print("Keys (names only):")
    for r in report["keys"]:
        state = "all set" if r["ok"] else ("not set" if not r["set"] else f"missing {', '.join(r['missing'])}")
        print(f"  [{mark[r['ok']]}] {r['group']}: {state}")
    if "network" in report:
        print("Checked over the network (nothing spent):")
        for name, r in report["network"].items():
            print(f"  [{mark[r['ok']]}] {name}: {r['detail']}")
    print("\nReady to render." if not blocking else f"\nNot ready: {', '.join(blocking)}. Run bash scripts/cloud/setup.sh")
    return 0 if not blocking else 1


if __name__ == "__main__":
    sys.exit(main())
