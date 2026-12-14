# Cloud sessions: the toolkit in Claude Code on the web

Everything here runs in a Claude Code cloud session (claude.ai/code, or the Claude app), with no local machine:
Remotion renders in the session's container, Modal runs the GPU models, Cloudflare R2 keeps renders and projects
between sessions, and GitHub Actions is a second place to render. Each claim below was tested in a session on
2026-12-14 unless it says otherwise.

The container: Ubuntu 24.04, 4 vCPU, 15 GiB RAM, about 54 GB of disk, Node 22, uv 0.11, FFmpeg 6.1, Chrome for
Testing 158, no Docker daemon, no Blender, no Manim. It is built fresh for a session and thrown away after a
while idle. `projects/`, `out/`, `.env` and every MP4 are gitignored, so whatever should outlive the session goes
to git or to R2.

## How it fits together

| Job | Where it runs | Tool |
| --- | --- | --- |
| Set up the container | the environment's setup script, then the session | `scripts/cloud/setup.sh`, `tools/cloud_doctor.py` |
| Narration with word timings | the ElevenLabs API, or the ElevenLabs connector in the Claude app | `tools/voiceover.py --words`, or `creative_generate_speech` |
| Music, images, clips, talking heads | Modal (your deployed endpoints) | `music_gen.py`, `flux2.py`, `ltx2.py`, ... with `--cloud modal` |
| Render | the container (Remotion and Chrome) | `npm run render` in the project |
| Render elsewhere | GitHub Actions, through R2 | `tools/cloud_render.py` |
| Check | the container | `qc.py`, `contact_sheet.py`, `qc.py --layout` |
| Deliver and keep | Cloudflare R2, private bucket, signed links | `tools/cloud_storage.py` |

## Starting a session

```bash
bash scripts/cloud/setup.sh        # fills in what is missing; safe to run again
uv run tools/cloud_doctor.py       # ready or not: tools, keys (names only), R2, ElevenLabs, Modal, Actions
```

`setup.sh` checks FFmpeg, Node and uv against `scripts/cloud/versions.env`, runs `uv sync --locked` with the
`modal` and `youtube` extras, runs `npm ci` in the projects in `WARM_PROJECTS` and fetches Remotion's pinned
browser for them, and installs `playwright/`. `--smoke` also renders one still; `--no-warm` skips the Node
projects. It never reads or writes a credential. From a fresh clone it took 22 s (with `--no-warm`, a few).
The environment's setup script (the cloud environment menu in the session's title bar, then Edit, then Setup
script) runs it when a container is built, so a new session usually starts ready; it cannot read the
environment's variables, which it doesn't need.

`cloud_doctor.py` only reads: `--offline` skips the network checks, `--json` is for scripts. Exit 0 means a
render can start.

uv prints `UV_NATIVE_TLS is deprecated` on every call in these sessions. It is harmless; `export
UV_SYSTEM_CERTS=true; unset UV_NATIVE_TLS` in your shell silences it and keeps the same trust.

## Credentials

They live in the environment's settings (the cloud environment menu in the session's title bar, then Edit),
never in the repo, never in the chat. A new session picks up a change. `cloud_doctor.py` lists which are set by
name; no tool prints a value.

| Variable | For | Notes |
| --- | --- | --- |
| `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET_NAME` | renders, project snapshots, file transfer for Modal | A token scoped to the bucket's objects is enough. It cannot set the bucket's lifecycle rules or CORS: do that in the Cloudflare dashboard. |
| `MODAL_*_ENDPOINT_URL` (nine) | calling your deployed Modal apps | Anyone holding one of these URLs can run that endpoint on your account: keep them out of the repo, issues and public logs. |
| `MODAL_TOKEN_ID`, `MODAL_TOKEN_SECRET` | deploying or listing Modal apps (`modal_setup.py`, `modal_cloud.py`) | Not needed to call endpoints that are already deployed. Not sent to endpoints (below). |
| `ELEVENLABS_API_KEY` | `voiceover.py`, `sfx.py`, `music.py` with ElevenLabs | Its account and plan can differ from the connector's. Use a paid account's key: library voices need a paid plan through the API, and a free account's key was refused from a cloud session (below). |
| `IDEOGRAM_API_KEY`, `RUNPOD_API_KEY`, YouTube OAuth | Ideogram 4, RunPod, uploads | Optional; see Limits. |
| `FILE_TRANSFER_PUBLIC_FALLBACK` | `1` lets file transfer use public hosts, `0` never | Unset, public hosts are used only when R2 is not configured. |
| `MODAL_ENDPOINT_SEND_TOKEN` | `1` sends the Modal token to endpoints as a bearer header | Off by default: the endpoints don't check it, so the token would only be exposed. |
| `CLOUD_RENDER_REPO` | the repository `cloud_render.py` dispatches to | Defaults to the `origin` remote. |

A key that travels in a request header (ElevenLabs's `xi-api-key`, for one) can instead be saved under Network
secrets for its host, with a placeholder in the variable: the session's proxy adds the real key, so no command
sees it. R2's keys can't go there, because they sign requests rather than travel in them. (Not tested here.)

## The session's proxy

Every HTTPS request leaves through the session's proxy and has to trust its certificate. Three places needed a
change, all made:

- **Remotion's Chrome.** Remotion starts Chrome with `--no-proxy-server`, so a page that fetches Google Fonts or
  a remote image fails with `ERR_CERT_AUTHORITY_INVALID` (seen in `templates/lecture` and
  `templates/sprint-review-v2`). `scripts/cloud/chrome-via-proxy.sh` drops those switches and starts the
  project's pinned headless shell. From a project two levels down:
  `npx remotion render src/index.ts Comp out/video.mp4 --browser-executable=../../scripts/cloud/chrome-via-proxy.sh`.
  A template with bundled fonts (`blocky-motion`, `howto`) fetches nothing and renders either way.
- **Modal.** Its client (grpclib) trusts only certifi's certificates, so every call failed the TLS check.
  `uv run tools/modal_cloud.py <modal arguments>` runs the Modal CLI trusting the session's certificate too;
  `modal_setup.py` and `verify_setup.py` go through it.
- **Playwright.** `playwright/` pins a Playwright whose own Chromium isn't in the container. `qc.py --layout`
  already tried the installed Chrome first; the recording scripts now fall back to it
  (`playwright/scripts/launch.ts`).

## Render, check, deliver

```bash
cd projects/my-video
npm run render -- --concurrency=4 --browser-executable=../../scripts/cloud/chrome-via-proxy.sh
cd ../..
uv run tools/qc.py --project projects/my-video --render projects/my-video/out/video.mp4 --fix
uv run tools/contact_sheet.py projects/my-video/out/video.loudnorm.mp4
uv run tools/cloud_storage.py deliver projects/my-video/out/video.loudnorm.mp4 --project my-video --expires 7d
```

Render times here, at `--concurrency=4`:

| Project | Video | Wall time |
| --- | --- | --- |
| `templates/blocky-motion`, 1920x1080 | 10 s | 10 to 14 s |
| `examples/hello-world` (in the Actions worker, run in a container) | 25 s | 30 s |
| `templates/lecture` | 67.5 s | 38 s |
| `templates/sprint-review-v2` | 137 s | 110 s |

Remotion Studio (`npm run studio`) serves on the container's localhost, which your browser can't reach. Look at
the work through stills (`npx remotion still`), contact sheets and `qc.py --layout` (text off the canvas,
clipped, too small for a phone, or under WCAG AA contrast), which run in the container. The Claude app shows an
image or a video the session sends you.

`deliver` keeps the file at `renders/<project>/<stamp>/` (`--label` names the folder) with a manifest (size,
sha256, streams, the toolkit commit) and prints a signed link. The bucket stays private: a request without a
signature is refused. A link plays in the browser (`--download` makes browsers save it instead), supports range
requests, so a player can seek, and lasts at most 7 days, the limit of S3 signatures. For a new link to the same
file later: `uv run tools/cloud_storage.py url renders/my-video/<stamp>/video.mp4 --expires 3d`.

## Keeping a project between sessions

```bash
uv run tools/cloud_storage.py push-project projects/my-video     # snapshot: no node_modules, no out/ (--include-out keeps it)
uv run tools/cloud_storage.py projects                           # what is stored
uv run tools/cloud_storage.py pull-project my-video              # next session: into projects/my-video, then npm ci there
```

A snapshot is a tar.gz under `projects/<name>/snapshots/<stamp>.tar.gz`; `pull-project` takes the latest
(`--snapshot` for another), won't write into a folder that has files in it unless given `--force`, and refuses
archive paths that leave the project. Toolkit changes (templates, brands, tools) go to git, not to R2.

## Modal

Deployed endpoints are called through their URLs, so a session needs only the variables:

```bash
uv run tools/music_gen.py --prompt "upbeat playful chiptune intro, instrumental" --duration 12 --bpm 128 \
  --cloud modal --output projects/my-video/public/music/bed.mp3
```

That run took 25.5 s for 12 s of music, with the files moving through R2. Deploying or redeploying an app needs
`MODAL_TOKEN_ID` and `MODAL_TOKEN_SECRET` in the environment, then `uv run tools/modal_setup.py <app>` or `uv run
tools/modal_cloud.py deploy docker/modal-<app>/app.py`; not tested here, as this environment has no Modal token.
Building an image happens on Modal, so the container's lack of Docker doesn't matter for it.

## Voice

Two routes, which can be two ElevenLabs accounts:

- **`tools/voiceover.py`** with `ELEVENLABS_API_KEY`, as in `docs/voiceover.md`. `--words FILE` writes the take's
  word timings beside it, which `templates/blocky-motion` cues on, and a brand's `voice.json` sets the voice,
  model and settings: `--brand block-frame-studio` is Luke on `eleven_v4`. A 22-word take cost 57 credits.
  `cloud_doctor.py` shows the key's plan and the characters left.
- **The ElevenLabs connector** in the Claude app (`creative_generate_speech`). Each take comes back with its
  word timings and lands on a flow, where `creative_get_flow_run_status` gives its file. Generations spend the
  connector account's credits; a take of a 22-word line cost about 65 credits.

Use a paid account's key. On 2026-12-14 ElevenLabs refused generation with a free account's key from a cloud
session: a 401 `detected_unusual_activity` that names proxies and VPNs as a cause, and the session's traffic goes
out through a proxy. Reading the account (plan, voices) still worked, and nothing was charged. Library voices such
as Luke need a paid plan through the API in any case.

## GitHub Actions as a second renderer

`tools/cloud_render.py` and `.github/workflows/cloud-render.yml`, for when a render in the container is too slow,
or the container is busy or gone:

```bash
uv run tools/cloud_render.py preflight                   # Actions on and the workflow registered (secrets can't be read back)
uv run tools/cloud_render.py submit projects/my-video --wait
uv run tools/cloud_render.py fetch <job> --keep --expires 24h   # signed links; --keep also files it under renders/
uv run tools/cloud_render.py clean <job>
```

`submit` bundles the project (no `node_modules`, no `out/`) with a sha256, puts it in R2 under
`cloud-render/<job>/`, and sends a `repository_dispatch` with the job id and the commit. It refuses a project that
isn't two levels down, an unknown or unsafe npm script, uncommitted changes in `lib/` or `brands/` (the runner
checks out the commit, so they would be missing), and a commit GitHub doesn't have. The runner checks out that
commit, installs Node 22, uv and the project's pinned Remotion and Chrome, runs the project's npm script with the
R2 keys removed from its environment, and puts `out/` back in R2 with each file's streams checked. Its log on
GitHub holds only the job id, step times and sizes; the full log goes to R2, since the logs of a public repository
are public.

To turn it on, once, as the repository's owner:

1. Enable Actions on the repository (the Actions tab).
2. Add the repository secrets `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET_NAME`.
3. Merge the workflow into the default branch: `repository_dispatch` runs workflows from the default branch only.
   On a fork, enabling Actions also turns on the toolkit's other workflows.
4. `uv run tools/cloud_render.py preflight` then reports ready.

Tested: the worker end to end in a fresh clone in the container (unpack 0.5 s, install 4.5 s, browser 3.2 s,
render 29.6 s), a failing render (status `failed`, the reason in the log in R2, nothing to fetch), the dispatch
API (accepted), and `submit` refusing while Actions is off. Not tested: a run on a GitHub runner, as Actions is
off on this repository.

## R2 housekeeping

Set lifecycle rules in the Cloudflare dashboard (R2, the bucket, Settings, Object lifecycle rules), since the
toolkit's token can't: `cloud-render/` after 7 days, and the files sent to and from Modal (`<tool>/input/`, such as
`sadtalker/input/`, and `<tool>/results/`, such as `acestep/results/`) after a day. Keep `renders/` and
`projects/`, or expire old renders once they are published.

## Limits, and what to do instead

| What | In a cloud session | Instead |
| --- | --- | --- |
| Remotion Studio, any localhost preview | not reachable from your browser | stills, contact sheets, `qc.py --layout` |
| `/record-demo` interactive mode | no display | headless recording works (tested on a public page) |
| Recording a voice to clone | no microphone | record elsewhere, bring the file in (R2 or the repo), then follow `docs/voiceover.md` |
| `/publish` to YouTube | the first sign-in opens a browser on the same machine (a localhost redirect) | sign in on a machine with a browser; not tested here |
| Blender, Manim | not installed | the routes that need them stay off; `doctor` says so |
| Docker images for RunPod | no Docker daemon | Modal builds its images itself; RunPod images build in the Docker images workflow (to ghcr.io) or on a machine with Docker |
| Ideogram 4, RunPod | need their keys | add them to the environment |
| `templates/howto`, `templates/product-demo` as they are | missing media (`public/buys/clip.mp4` is gitignored; `background-music.mp3` is not in the repo) | add the media, or start from another template |
| Python tests | 3 fail on FFmpeg 6.1 (two MP3 padding checks in `test_howto_timing`, one float comparison in `test_lecture`) | known; unrelated to the cloud setup |
| A session's files | gone when the container is reclaimed | push code to git, renders and projects to R2 |
