#!/usr/bin/env bash
# Set up agent-video-toolkit in a Claude Code cloud session (or any fresh Ubuntu container).
#
# Idempotent and non-interactive: the environment's setup script runs it as root for every new container,
# and running it again in a session only fills in what is missing. It never reads or writes credentials:
# keys stay in the environment's variables, which a setup script cannot see anyway.
#
#   bash scripts/cloud/setup.sh            # tools, Python deps (uv.lock), Node deps of WARM_PROJECTS and playwright/
#   bash scripts/cloud/setup.sh --no-warm  # skip the Node projects (fastest)
#   bash scripts/cloud/setup.sh --smoke    # also render one still to prove the render path
#
# Versions come from scripts/cloud/versions.env. Exit status is 1 when a required step failed.
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
# shellcheck source=/dev/null
. "$ROOT/scripts/cloud/versions.env"

WARM=1
SMOKE=0
for arg in "$@"; do
    case "$arg" in
        --no-warm) WARM=0 ;;
        --smoke) SMOKE=1 ;;
        -h | --help) sed -n '2,13p' "$0"; exit 0 ;;
        *) echo "unknown option: $arg" >&2; exit 2 ;;
    esac
done

failed=0
log() { printf '[cloud-setup] %s\n' "$*"; }
warn() { printf '[cloud-setup] WARNING: %s\n' "$*" >&2; }
fail() { printf '[cloud-setup] FAILED: %s\n' "$*" >&2; failed=1; }
as_root() { if [ "$(id -u)" -eq 0 ]; then "$@"; elif command -v sudo >/dev/null; then sudo "$@"; else return 1; fi; }

# ── system tools ─────────────────────────────────────────────────────────
if ! command -v ffmpeg >/dev/null || ! command -v ffprobe >/dev/null; then
    log "installing ffmpeg"
    if ! { as_root apt-get update -q >/dev/null && as_root apt-get install -y -q --no-install-recommends ffmpeg >/dev/null; }; then
        fail "ffmpeg could not be installed (apt-get)"
    fi
fi
if command -v ffmpeg >/dev/null; then
    ff_major=$(ffmpeg -version | sed -n 's/^ffmpeg version \([0-9]*\).*/\1/p' | head -1)
    [ "${ff_major:-0}" -ge "$FFMPEG_MIN_MAJOR" ] 2>/dev/null || warn "ffmpeg ${ff_major:-?} is older than $FFMPEG_MIN_MAJOR"
fi

if command -v node >/dev/null; then
    node_major=$(node -p 'process.versions.node.split(".")[0]')
    # shellcheck disable=SC2153  # NODE_MAJOR comes from versions.env
    [ "$node_major" = "$NODE_MAJOR" ] || warn "Node $node_major found, the toolkit is set up and tested on Node $NODE_MAJOR"
else
    fail "Node.js is missing: install Node $NODE_MAJOR (https://nodejs.org) and run this again"
fi

if ! command -v uv >/dev/null; then
    log "installing uv $UV_VERSION"
    curl -LsSf "https://astral.sh/uv/$UV_VERSION/install.sh" | env UV_INSTALL_DIR=/usr/local/bin INSTALLER_NO_MODIFY_PATH=1 sh >/dev/null \
        || fail "uv could not be installed"
fi
if command -v uv >/dev/null; then
    uv_have=$(uv --version | awk '{print $2}')
    [ "$uv_have" = "$UV_VERSION" ] || warn "uv $uv_have found, versions.env pins $UV_VERSION (uv.lock still applies)"
fi

# ── Python: the locked environment, plus the extras a cloud session uses ──
if command -v uv >/dev/null; then
    extras=()
    for e in $UV_EXTRAS; do extras+=(--extra "$e"); done
    log "uv sync --locked ${extras[*]}"
    (cd "$ROOT" && uv sync --locked "${extras[@]}" -q) || fail "uv sync"
fi

# ── Node: install the warm projects (fills the npm cache and fetches Remotion's pinned browser) ──
if [ "$WARM" = 1 ] && command -v npm >/dev/null; then
    for project in $WARM_PROJECTS; do
        dir="$ROOT/$project"
        [ -f "$dir/package-lock.json" ] || { warn "$project has no package-lock.json, skipped"; continue; }
        if [ -d "$dir/node_modules/remotion" ]; then
            log "$project: node_modules present"
        else
            log "npm ci in $project"
            (cd "$dir" && npm ci --no-audit --no-fund --loglevel=error >/dev/null) || { fail "npm ci in $project"; continue; }
        fi
        (cd "$dir" && npx --no-install remotion browser ensure >/dev/null 2>&1) || warn "remotion browser ensure in $project"
    done
fi

# ── Playwright scripts: qc.py --layout and /record-demo (they fall back to the container's Chrome) ──
if [ "$WARM" = 1 ] && command -v npm >/dev/null && [ -f "$ROOT/playwright/package-lock.json" ]; then
    if [ -d "$ROOT/playwright/node_modules/playwright" ]; then
        log "playwright: node_modules present"
    else
        log "npm ci in playwright"
        (cd "$ROOT/playwright" && npm ci --no-audit --no-fund --loglevel=error >/dev/null) \
            || warn "npm ci in playwright (qc.py --layout and recordings need it)"
    fi
fi

# ── optional proof that a render works ───────────────────────────────────
if [ "$SMOKE" = 1 ]; then
    out="${TMPDIR:-/tmp}/cloud-setup-smoke.png"
    log "smoke: one still of $SMOKE_COMPOSITION from $SMOKE_PROJECT"
    if (cd "$ROOT/$SMOKE_PROJECT" && npx --no-install remotion still src/index.ts "$SMOKE_COMPOSITION" "$out" \
            --frame=15 --log=error --browser-executable="$ROOT/scripts/cloud/chrome-via-proxy.sh" >/dev/null); then
        log "smoke: rendered $out"
    else
        fail "smoke render in $SMOKE_PROJECT"
    fi
fi

# ── summary ──────────────────────────────────────────────────────────────
log "node $(node --version 2>/dev/null || echo missing), npm $(npm --version 2>/dev/null || echo missing), uv $(uv --version 2>/dev/null | awk '{print $2}')"
log "python $("$ROOT/.venv/bin/python" --version 2>/dev/null | awk '{print $2}' || echo missing) (.venv), $(ffmpeg -version 2>/dev/null | head -1 | awk '{print "ffmpeg", $3}')"
log "remotion $REMOTION_VERSION pinned by every template; render in a cloud session with"
log "  --browser-executable=$ROOT/scripts/cloud/chrome-via-proxy.sh   (docs/cloud.md)"
if [ "$failed" = 0 ]; then log "done"; else log "done, with failures above"; fi
exit "$failed"
