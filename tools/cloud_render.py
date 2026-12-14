#!/usr/bin/env python3
"""Render a project on a GitHub Actions runner: the fallback when rendering in this container is not an option.

The project is packed into R2 and a repository_dispatch event starts .github/workflows/cloud-render.yml. The
runner checks out the toolkit at a pushed commit, renders the project with its own npm script and writes the
output back to R2, where this tool signs a private link to it. The repository is public, so the Actions log
must show nothing private: the event carries only a job id and a commit, the request, the render log and every
output stay in the bucket, and the worker prints step times and sizes only.

    uv run tools/cloud_render.py preflight                    # can this repository run a job now?
    uv run tools/cloud_render.py submit projects/my-video     # pack, upload, dispatch; prints the job id
    uv run tools/cloud_render.py status JOB --wait            # queued, running, done or failed
    uv run tools/cloud_render.py fetch JOB --keep --expires 3d   # signed links (--download DIR for the files)
    uv run tools/cloud_render.py jobs                         # every job in the bucket
    uv run tools/cloud_render.py clean JOB                    # delete the job's objects
    uv run tools/cloud_render.py run-job JOB                  # the worker: what the workflow runs

Once per repository (docs/cloud.md, "GitHub Actions fallback"): enable Actions, add R2_ACCOUNT_ID,
R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY and R2_BUCKET_NAME as repository secrets, and merge the workflow to the
default branch (repository_dispatch only starts workflows that are there).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

TOOLKIT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import cloud_storage as cs  # noqa: E402

WORKFLOW = ".github/workflows/cloud-render.yml"
EVENT = "cloud-render"
PING_EVENT = "cloud-render-ping"      # no workflow listens for it: proves a dispatch is accepted, runs nothing
PREFIX = "cloud-render"
JOB_RE = re.compile(r"^\d{8}-\d{6}-[0-9a-f]{6}$")
SCRIPT_RE = re.compile(r"^[A-Za-z0-9:_-]{1,40}$")
SHA_RE = re.compile(r"^[0-9a-f]{40}$")
OUTPUT_SUFFIXES = {".mp4", ".webm", ".mov", ".mkv", ".gif", ".png", ".jpg", ".jpeg", ".mp3", ".wav", ".m4a",
                   ".srt", ".vtt"}
# The toolkit folders a project imports while it renders: the runner takes them from the commit, not the bundle.
IMPORTED = ["lib", "brands"]
# Never handed to npm or the render: install scripts from the registry should not see keys or capability URLs.
SECRET_ENV = re.compile(r"^(R2_|AWS_|MODAL_|ACTIONS_)|SECRET|TOKEN|PASSWORD|API_KEY|ACCESS_KEY|CREDENTIAL", re.I)
WRAPPER = TOOLKIT_ROOT / "scripts" / "cloud" / "chrome-via-proxy.sh"


class RenderError(RuntimeError):
    pass


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def key(job: str, *parts: str) -> str:
    return "/".join([PREFIX, job, *parts])


def check_job(job: str) -> str:
    if not JOB_RE.match(job or ""):
        raise RenderError(f"{job!r} is not a job id (they look like 20261213-153000-a1b2c3)")
    return job


def git(*args: str, cwd: Path = TOOLKIT_ROOT) -> str:
    r = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, timeout=30)
    if r.returncode != 0:
        raise RenderError(f"git {' '.join(args)}: {r.stderr.strip()[:200]}")
    return r.stdout.strip()


# ── GitHub ────────────────────────────────────────────────────────────────

def gh_api(*args: str, stdin: str | None = None, timeout: int = 60) -> tuple[int, str]:
    if not shutil.which("gh"):
        raise RenderError("the gh CLI is not installed")
    r = subprocess.run(["gh", "api", *args], input=stdin, capture_output=True, text=True, timeout=timeout)
    return r.returncode, (r.stdout if r.returncode == 0 else (r.stderr or r.stdout)).strip()


def repo_slug(explicit: str | None = None) -> str:
    slug = explicit or os.environ.get("CLOUD_RENDER_REPO")
    if not slug:
        url = git("remote", "get-url", "origin")
        m = re.search(r"(?:github\.com[:/]|/git/)([\w.-]+)/([\w.-]+?)(?:\.git)?/?$", url)
        if not m:
            raise RenderError("can't tell the GitHub repository from the origin remote: pass --repo owner/name")
        slug = f"{m.group(1)}/{m.group(2)}"
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", slug):
        raise RenderError(f"{slug!r} is not owner/name")
    return slug


def preflight(repo: str) -> dict:
    """Whether a dispatch would start the workflow. Secrets can't be read back, so they aren't checked here."""
    code, out = gh_api(f"repos/{repo}/actions/workflows?per_page=100")
    if code != 0:
        return {"ok": False, "repo": repo, "reason": f"can't list the repository's workflows: {out[:200]}"}
    data = json.loads(out)
    if not data.get("total_count"):
        return {"ok": False, "repo": repo, "reason": "GitHub Actions is not enabled for this repository (no "
                "workflow is registered). Enable it in the repository's Actions tab, then add the four R2_* "
                "repository secrets"}
    wf = next((w for w in data.get("workflows", []) if w.get("path") == WORKFLOW), None)
    if not wf:
        return {"ok": False, "repo": repo, "reason": f"{WORKFLOW} is not on the default branch yet: merge it, "
                "since repository_dispatch only starts workflows that are there"}
    if wf.get("state") != "active":
        return {"ok": False, "repo": repo, "reason": f"the cloud-render workflow is {wf.get('state')}: enable it"}
    return {"ok": True, "repo": repo, "workflow_id": wf.get("id"), "reason": "ready (secrets are not checked)"}


def dispatch(repo: str, event: str, payload: dict) -> None:
    body = json.dumps({"event_type": event, "client_payload": payload})
    code, out = gh_api("-X", "POST", f"repos/{repo}/dispatches", "--input", "-", stdin=body)
    if code != 0:
        raise RenderError(f"GitHub refused the dispatch: {out[:300]}")


def commit_on_github(repo: str, sha: str) -> bool:
    code, out = gh_api(f"repos/{repo}/commits/{sha}", "--jq", ".sha")
    return code == 0 and out == sha


def github_run(job: str, repo: str | None = None) -> dict | None:
    """The Actions run for a job, matched on its run name; None when gh or the API can't say."""
    try:
        repo = repo_slug(repo)
        code, out = gh_api(f"repos/{repo}/actions/workflows/{Path(WORKFLOW).name}/runs?per_page=50")
    except (RenderError, OSError, subprocess.SubprocessError):
        return None
    if code != 0:
        return None
    for run in json.loads(out).get("workflow_runs", []):
        if run.get("display_title") == f"cloud-render {job}":
            return {k: run.get(k) for k in ("id", "status", "conclusion", "html_url", "created_at", "updated_at")}
    return None


# ── session side ──────────────────────────────────────────────────────────

def submit(project_dir: Path, script: str = "render", ref: str | None = None, concurrency: int | None = None,
           send: bool = True, allow_dirty: bool = False, repo: str | None = None) -> dict:
    project_dir = Path(project_dir).resolve()
    if project_dir.parent.parent != TOOLKIT_ROOT:
        raise RenderError("the project must sit two folders below the toolkit root (projects/<name>), where its "
                          "../../../lib imports resolve the same way on the runner")
    pkg_path = project_dir / "package.json"
    if not pkg_path.is_file():
        raise RenderError(f"{project_dir} has no package.json: only Remotion projects render on the runner")
    scripts = json.loads(pkg_path.read_text()).get("scripts", {})
    if not SCRIPT_RE.match(script) or script not in scripts:
        raise RenderError(f"package.json has no script {script!r} (it has: {', '.join(scripts) or 'none'})")
    sha = git("rev-parse", f"{ref or 'HEAD'}^{{commit}}")
    if not allow_dirty:
        changed = git("status", "--porcelain", "--untracked-files=all", "--", *IMPORTED)
        if changed:
            raise RenderError("lib/ or brands/ has changes that are not committed, and the runner renders with the "
                              "commit, so it would not see them:\n" + changed[:800] +
                              "\nCommit and push them, or pass --allow-dirty")
    repo = repo_slug(repo) if send else None
    if send:
        pf = preflight(repo)
        if not pf["ok"]:
            raise RenderError(pf["reason"] + ". Nothing was uploaded (--no-dispatch uploads without starting it)")
        if not commit_on_github(repo, sha):
            raise RenderError(f"commit {sha[:12]} is not on GitHub: push the branch first (git push)")

    job = f"{cs.stamp()}-{secrets.token_hex(3)}"
    name, data, members = cs.pack_project(project_dir)
    client, bucket = cs.r2()
    digest = hashlib.sha256(data).hexdigest()
    client.put_object(Bucket=bucket, Key=key(job, "bundle.tar.gz"), Body=data, ContentType="application/gzip",
                      Metadata={"sha256": digest})
    request = {"job": job, "project": name, "script": script, "script_text": scripts[script], "ref": sha,
               "concurrency": concurrency, "bundle_key": key(job, "bundle.tar.gz"), "bundle_sha256": digest,
               "bundle_bytes": len(data), "files": len(members), "created_utc": now()}
    cs.put_json(key(job, "request.json"), request, client, bucket)
    cs.put_json(key(job, "status.json"), {"job": job, "state": "queued", "project": name, "updated_utc": now()},
                client, bucket)
    if send:
        try:
            dispatch(repo, EVENT, {"job": job, "ref": sha})
        except RenderError as e:
            cs.put_json(key(job, "status.json"), {"job": job, "state": "failed", "project": name,
                                                  "error": str(e), "updated_utc": now()}, client, bucket)
            raise
    return {**request, "dispatched": send, "repo": repo}


def read_status(job: str, client=None, bucket: str | None = None) -> dict:
    if client is None:
        client, bucket = cs.r2()
    try:
        return cs.get_json(key(job, "status.json"), client, bucket)
    except client.exceptions.NoSuchKey:
        raise RenderError(f"no job {job} in the bucket") from None


def status(job: str, repo: str | None = None, wait: bool = False, timeout: int = 3600, interval: int = 20,
           on_change=None) -> dict:
    check_job(job)
    client, bucket = cs.r2()
    deadline = time.time() + timeout
    seen = None
    while True:
        st = read_status(job, client, bucket)
        run = github_run(job, repo)
        st["github_run"] = run
        if run and run.get("status") == "completed" and st.get("state") in ("queued", "running"):
            # The runner stopped before the worker could say why (setup failed, cancelled, out of time).
            st["state"] = "failed"
            st.setdefault("error", f"the Actions run ended ({run.get('conclusion')}) before the render finished: "
                                   "open the run for the setup steps")
        marker = (st.get("state"), st.get("step"))
        if on_change and marker != seen:
            on_change(st)
        seen = marker
        if not wait or st.get("state") in ("done", "failed") or time.time() > deadline:
            return st
        time.sleep(interval)


def fetch(job: str, download_dir: Path | None = None, expires: int = cs.DEFAULT_EXPIRY, keep: bool = False,
          attachment: bool = False) -> dict:
    check_job(job)
    client, bucket = cs.r2()
    st = read_status(job, client, bucket)
    if st.get("state") != "done":
        raise RenderError(f"job {job} is {st.get('state')}" + (f": {st['error']}" if st.get("error") else ""))
    files = []
    base = f"renders/{cs.check_name(st['project'])}/{job}"
    for o in st.get("outputs", []):
        k, rel = o["key"], o["path"]
        if keep:                                   # renders/ is what lasts; cloud-render/ is cleaned
            client.copy_object(Bucket=bucket, Key=f"{base}/{rel}", CopySource={"Bucket": bucket, "Key": k})
            k = f"{base}/{rel}"
        entry = {**o, "key": k}
        if download_dir:
            entry["local"] = str(cs.download(k, Path(download_dir) / rel, client, bucket))
        files.append(entry)
    if keep:
        cs.put_json(f"{base}/manifest.json", {"project": st["project"], "job": job, "toolkit_commit": st.get("commit"),
                                              "rendered_by": st.get("runner", {}).get("kind"),
                                              "files": files, "created_utc": now()}, client, bucket)
    for entry in files:
        entry.update(cs.presign(entry["key"], expires, Path(entry["path"]).name, attachment, client, bucket))
    return {"job": job, "project": st.get("project"), "files": files}


def jobs() -> list[dict]:
    client, bucket = cs.r2()
    out, token = [], None
    while True:
        kw = {"Bucket": bucket, "Prefix": PREFIX + "/", "Delimiter": "/"}
        if token:
            kw["ContinuationToken"] = token
        page = client.list_objects_v2(**kw)
        for p in page.get("CommonPrefixes", []):
            job = p["Prefix"].split("/")[1]
            try:
                st = read_status(job, client, bucket)
            except RenderError:
                st = {"state": "unknown"}
            out.append({"job": job, "state": st.get("state"), "project": st.get("project"),
                        "updated_utc": st.get("updated_utc"), "outputs": len(st.get("outputs", []))})
        if not page.get("IsTruncated"):
            return out
        token = page.get("NextContinuationToken")


def clean(job: str) -> int:
    check_job(job)
    client, bucket = cs.r2()
    keys = [o["key"] for o in cs.list_keys(key(job) + "/", client, bucket)]
    for k in keys:
        client.delete_object(Bucket=bucket, Key=k)
    return len(keys)


# ── worker (runs on the Actions runner, or here to test it) ───────────────

def child_env() -> dict:
    env = {k: v for k, v in os.environ.items() if not SECRET_ENV.search(k)}
    env.setdefault("CI", "1")
    return env


def runner_info() -> dict:
    if os.environ.get("GITHUB_ACTIONS") == "true":
        return {"kind": "github-actions", "run_url": f"{os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/"
                f"{os.environ.get('GITHUB_REPOSITORY')}/actions/runs/{os.environ.get('GITHUB_RUN_ID')}",
                "runner_os": os.environ.get("RUNNER_OS"), "cpus": os.cpu_count()}
    return {"kind": "local", "cpus": os.cpu_count()}


def render_args(request: dict) -> list[str]:
    """Flags added after `npm run <script> --`, only when the script is one `remotion render` command."""
    text = request.get("script_text") or ""
    single = text.count("remotion render") == 1 and not re.search(r"&&|\|\||;|\|", text)
    extra = []
    if single and request.get("concurrency"):
        extra.append(f"--concurrency={int(request['concurrency'])}")
    # In a cloud session Remotion's Chrome must go through the proxy (scripts/cloud/chrome-via-proxy.sh).
    if single and os.environ.get("HTTPS_PROXY") and WRAPPER.is_file():
        extra.append(f"--browser-executable={WRAPPER}")
    return extra


def run_job(job: str, say=print) -> dict:
    check_job(job)
    client, bucket = cs.r2()
    request = cs.get_json(key(job, "request.json"), client, bucket)
    name = cs.check_name(request.get("project", ""))
    script = request.get("script", "")
    if not SCRIPT_RE.match(script):
        raise RenderError("the request names no valid npm script")
    commit = git("rev-parse", "HEAD")
    st = {"job": job, "project": name, "state": "running", "step": "download", "started_utc": now(),
          "updated_utc": now(), "runner": runner_info(), "commit": commit, "requested_ref": request.get("ref")}
    if request.get("ref") and request["ref"] != commit:
        st["warning"] = f"rendered with {commit[:12]}, not the requested {request['ref'][:12]}"

    def save(**changes):
        st.update(changes, updated_utc=now())
        cs.put_json(key(job, "status.json"), st, client, bucket)

    save()
    dest = TOOLKIT_ROOT / "projects" / name
    log_path = TOOLKIT_ROOT / "projects" / f".cloud-render-{job}.log"
    t0 = time.time()
    timings: dict[str, float] = {}
    try:
        if dest.exists() and any(dest.iterdir()):
            raise RenderError(f"projects/{name} already exists in this checkout: run the worker in a fresh one")
        body = client.get_object(Bucket=bucket, Key=request["bundle_key"])["Body"].read()
        if hashlib.sha256(body).hexdigest() != request.get("bundle_sha256"):
            raise RenderError("the bundle does not match the checksum in the request")
        cs.unpack_project(body, name, dest)
        timings["download"] = round(time.time() - t0, 1)
        say(f"job {job}: bundle unpacked ({len(body) / 1e6:.1f} MB) in {timings['download']}s")

        install = ["npm", "ci"] if (dest / "package-lock.json").is_file() else ["npm", "install"]
        extra = render_args(request)
        steps = [("install", install + ["--no-audit", "--no-fund"], 1200),
                 ("browser", ["npx", "--no-install", "remotion", "browser", "ensure"], 600),
                 ("render", ["npm", "run", script] + (["--", *extra] if extra else []), None)]
        with open(log_path, "w") as log:
            for step, cmd, limit in steps:
                limit = limit or max(600, 3300 - int(time.time() - t0))     # what is left of the hour
                save(step=step)
                log.write(f"\n$ {' '.join(cmd)}\n")
                log.flush()
                t = time.time()
                try:
                    r = subprocess.run(cmd, cwd=dest, stdout=log, stderr=subprocess.STDOUT, timeout=limit,
                                       env=child_env())
                except subprocess.TimeoutExpired:
                    raise RenderError(f"{step} took longer than {limit}s") from None
                timings[step] = round(time.time() - t, 1)
                if r.returncode != 0:
                    raise RenderError(f"{step} failed (exit {r.returncode}): the log is {key(job, 'render.log')}")
                say(f"job {job}: {step} {timings[step]}s")

        save(step="upload")
        outputs = []
        out_dir = dest / "out"
        made = sorted(f for f in out_dir.rglob("*") if f.is_file() and f.suffix.lower() in OUTPUT_SUFFIXES) \
            if out_dir.is_dir() else []
        for f in made:
            rel = f.relative_to(out_dir).as_posix()
            info = cs.probe_media(f)
            if f.suffix.lower() in {".mp4", ".webm", ".mov", ".mkv"} and not (info.get("video")
                                                                              and info.get("duration_s")):
                raise RenderError(f"out/{rel} has no readable video stream")
            stored = cs.upload(f, key(job, "out", rel), {"job": job}, client, bucket)
            outputs.append({"path": rel, **stored, **info})
        if not outputs:
            raise RenderError(f"npm run {script} wrote nothing to out/")
        timings["total"] = round(time.time() - t0, 1)
        save(state="done", step=None, outputs=outputs, timings=timings, finished_utc=now())
        say(f"job {job}: done, {len(outputs)} file(s), {sum(o['bytes'] for o in outputs) / 1e6:.1f} MB, "
            f"{timings['total']}s")
        return st
    except Exception as e:
        timings["total"] = round(time.time() - t0, 1)
        err = str(e) if isinstance(e, (RenderError, cs.StorageError)) else f"{type(e).__name__}: {e}"
        save(state="failed", error=err, timings=timings, finished_utc=now())
        raise RenderError(err) from None
    finally:
        if log_path.is_file():
            try:
                cs.upload(log_path, key(job, "render.log"), {"job": job}, client, bucket)
            except Exception:  # noqa: BLE001 - the status already says what happened
                pass


# ── CLI ───────────────────────────────────────────────────────────────────

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__.split("\n\n", 1)[1])
    ap.add_argument("--json", action="store_true", help="print JSON")
    ap.add_argument("--repo", help="owner/name (default: the origin remote, or CLOUD_RENDER_REPO)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("preflight", help="can this repository run a job now?")
    p.add_argument("--dispatch-test", action="store_true",
                   help=f"also send a '{PING_EVENT}' event, which no workflow listens for, to prove dispatch works")
    p = sub.add_parser("submit", help="pack the project, upload it and start the workflow")
    p.add_argument("project", type=Path)
    p.add_argument("--script", default="render", help="npm script to run (default: render)")
    p.add_argument("--ref", help="commit or branch to render with (default: HEAD; must be pushed)")
    p.add_argument("--concurrency", type=int, help="Remotion --concurrency on the runner (4 CPUs)")
    p.add_argument("--no-dispatch", action="store_true", help="upload only; start it later or run run-job yourself")
    p.add_argument("--allow-dirty", action="store_true", help="submit even if lib/ or brands/ has local changes")
    p.add_argument("--wait", action="store_true", help="wait for the result")
    p = sub.add_parser("status", help="state of a job")
    p.add_argument("job")
    p.add_argument("--wait", action="store_true", help="poll until done or failed")
    p.add_argument("--timeout", type=int, default=3600)
    p = sub.add_parser("fetch", help="signed links to (or copies of) a job's output")
    p.add_argument("job")
    p.add_argument("--download", type=Path, metavar="DIR", help="also download the files here")
    p.add_argument("--keep", action="store_true", help="copy the output to renders/<project>/<job>/ first, so it "
                                                       "outlives clean")
    p.add_argument("--expires", default="24h", help="link lifetime, up to 7d (default 24h)")
    p.add_argument("--download-link", action="store_true", help="links that save the file instead of playing it")
    sub.add_parser("jobs", help="every job in the bucket")
    p = sub.add_parser("clean", help="delete a job's bundle, log and output")
    p.add_argument("job")
    p = sub.add_parser("run-job", help="render a submitted job in this checkout (the workflow runs this)")
    p.add_argument("job")
    a = ap.parse_args(argv)

    def show(data, text):
        print(json.dumps(data, indent=2) if a.json else text)

    def progress(st):
        if not a.json:
            print(f"  {now()} {st.get('state')}" + (f" ({st['step']})" if st.get("step") else ""), flush=True)

    try:
        if a.cmd == "preflight":
            repo = repo_slug(a.repo)
            pf = preflight(repo)
            if a.dispatch_test:
                dispatch(repo, PING_EVENT, {"note": "cloud_render.py preflight"})
                pf["dispatch_test"] = "accepted"
            show(pf, f"{repo}: {'ready' if pf['ok'] else 'not ready'}: {pf['reason']}" +
                 (f"\ndispatch test: {pf['dispatch_test']}" if a.dispatch_test else ""))
            return 0 if pf["ok"] else 1
        if a.cmd == "submit":
            res = submit(a.project, a.script, a.ref, a.concurrency, not a.no_dispatch, a.allow_dirty, a.repo)
            if not a.json:
                print(f"job {res['job']}: {res['project']} ({res['files']} files, {res['bundle_bytes'] / 1e6:.1f} MB) "
                      f"at {res['ref'][:12]}, " + ("dispatched" if res["dispatched"] else "uploaded, not dispatched"))
            if a.wait and res["dispatched"]:
                st = status(res["job"], a.repo, wait=True, on_change=progress)
                show(st, f"{st['state']}" + (f": {st.get('error')}" if st.get("error") else ""))
                return 0 if st["state"] == "done" else 1
            if a.json:
                print(json.dumps(res, indent=2))
            return 0
        if a.cmd == "status":
            st = status(a.job, a.repo, a.wait, a.timeout, on_change=progress if a.wait else None)
            run = st.get("github_run") or {}
            show(st, f"{a.job}: {st.get('state')}" + (f" ({st['step']})" if st.get("step") else "") +
                 (f"\n  error: {st['error']}" if st.get("error") else "") +
                 (f"\n  run: {run.get('html_url')} ({run.get('status')}, {run.get('conclusion')})" if run else "") +
                 "".join(f"\n  out/{o['path']}: {o['bytes'] / 1e6:.1f} MB, {o.get('duration_s', '-')} s"
                         for o in st.get("outputs", [])))
            return 0 if st.get("state") in ("done", "queued", "running") else 1
        if a.cmd == "fetch":
            res = fetch(a.job, a.download, cs.parse_expiry(a.expires), a.keep, a.download_link)
            show(res, "\n".join(f"{f['path']} ({f['bytes'] / 1e6:.1f} MB, until {f['expires_at_utc']})"
                                f"{' -> ' + f['local'] if f.get('local') else ''}\n  {f['url']}"
                                for f in res["files"]))
            return 0
        if a.cmd == "jobs":
            rows = jobs()
            show(rows, "\n".join(f"{r['job']}  {r['state']:<8} {r['project'] or '-':<28} {r['updated_utc'] or ''}"
                                 for r in rows) or "no jobs")
            return 0
        if a.cmd == "clean":
            n = clean(a.job)
            show({"job": a.job, "deleted": n}, f"deleted {n} object(s) of {a.job}")
            return 0
        if a.cmd == "run-job":
            run_job(a.job)
            return 0
    except Exception as e:  # noqa: BLE001
        if a.cmd == "run-job":
            # The Actions log is public: the reason goes to the job's status.json, never here.
            print(f"job {a.job}: failed ({type(e).__name__}); the reason is in the job's status.json",
                  file=sys.stderr)
            return 1
        if not isinstance(e, (RenderError, cs.StorageError)):
            raise
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 2


if __name__ == "__main__":
    sys.exit(main())
