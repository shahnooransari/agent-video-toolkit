#!/bin/sh
# Chrome for Remotion renders in a Claude Code cloud session.
#
# Remotion starts Chrome with --no-proxy-server --proxy-server='direct://' --proxy-bypass-list=*, so the page
# fetches fonts and images straight from the internet. In a cloud session every HTTPS request has to go
# through the session's proxy (HTTPS_PROXY) and trust its certificate, or Chrome fails with
# ERR_CERT_AUTHORITY_INVALID (seen on Google Fonts in templates/lecture and templates/sprint-review-v2).
# This drops those three switches, so Chrome takes the proxy from the environment (localhost, where Remotion
# serves the bundle, stays direct through NO_PROXY). TLS checks stay on: both browsers below trust the
# proxy's certificate once their requests go through it.
#
# The browser: REMOTION_CLOUD_CHROME if set, else the project's own pinned Remotion headless shell (the one
# `npx remotion browser ensure` put in node_modules/.remotion, the same build GitHub Actions renders with),
# else the session's headless shell.
#
#   npx remotion render src/index.ts Comp out/video.mp4 --browser-executable=../../scripts/cloud/chrome-via-proxy.sh
target="${REMOTION_CLOUD_CHROME:-}"
if [ -z "$target" ]; then
    for candidate in "$PWD"/node_modules/.remotion/chrome-headless-shell/*/linux64/chrome-headless-shell-linux64/chrome-headless-shell; do
        [ -x "$candidate" ] && target="$candidate"
    done
fi
[ -n "$target" ] || target=/opt/pw-browsers/chromium_headless_shell
[ -z "${CHROME_VIA_PROXY_LOG:-}" ] || echo "$target" >> "$CHROME_VIA_PROXY_LOG"
for arg do
    shift
    case "$arg" in
        --no-proxy-server | --proxy-bypass-list=* | --proxy-server=*) ;;
        *) set -- "$@" "$arg" ;;
    esac
done
exec "$target" "$@"
