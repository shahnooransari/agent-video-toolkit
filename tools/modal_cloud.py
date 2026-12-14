#!/usr/bin/env python3
"""Run the Modal CLI where HTTPS goes through a proxy that re-signs TLS (a Claude Code cloud session).

Modal's client talks gRPC through grpclib, and grpclib trusts only certifi's bundle: it ignores SSL_CERT_FILE,
so behind a TLS-intercepting proxy every call fails with "certificate verify failed" and the CLI reports
"Could not connect to the Modal server". This makes grpclib also trust the bundle SSL_CERT_FILE names (in a
cloud session, the proxy's), then runs `modal` with the same arguments. Verification stays on. Without
SSL_CERT_FILE nothing changes, so it is safe on a laptop.

    uv run tools/modal_cloud.py app list                       # same as `modal app list`
    uv run tools/modal_cloud.py deploy docker/modal-flux2/app.py
    uv run tools/modal_cloud.py token info
    uv run tools/modal_cloud.py modal app list                 # a leading `modal` is allowed, and ignored

Auth: set MODAL_TOKEN_ID and MODAL_TOKEN_SECRET as environment variables (modal.com, Settings, API Tokens);
`modal setup` is a browser login, which a cloud session cannot finish. tools/modal_setup.py and
tools/verify_setup.py run Modal through this file, so they work in the cloud too.
"""
from __future__ import annotations

import os
import sys


def trust_ssl_cert_file() -> bool:
    """Make grpclib's default TLS context also load SSL_CERT_FILE. Idempotent; False when there is nothing
    to add (no SSL_CERT_FILE, or grpclib not installed)."""
    extra = os.environ.get("SSL_CERT_FILE", "")
    if not extra or not os.path.isfile(extra):
        return False
    try:
        import grpclib.client as gc
    except ImportError:
        return False
    channel = gc.Channel
    if getattr(channel, "_toolkit_trusts_ssl_cert_file", False):
        return True
    original = channel._get_default_ssl_context

    def default_ssl_context(self, *, verify_paths=None):
        ctx = original(self, verify_paths=verify_paths)
        path = os.environ.get("SSL_CERT_FILE", "")
        if path and os.path.isfile(path):
            ctx.load_verify_locations(cafile=path)
        return ctx

    channel._get_default_ssl_context = default_ssl_context
    channel._toolkit_trusts_ssl_cert_file = True
    return True


def main() -> None:
    trust_ssl_cert_file()
    # Behave like `python -m modal`: the working directory, not tools/, leads the import path, so an app
    # file never picks up a tools/ module by name.
    sys.path[0] = os.getcwd()
    from modal.__main__ import main as modal_main
    args = sys.argv[1:]
    # `modal_cloud.py modal deploy ...` reads like the command it runs, and keeps the subcommand at the same
    # index as in `python -m modal deploy ...`, which modal_setup.py's messages rely on.
    if args[:1] == ["modal"]:
        args = args[1:]
    sys.argv = ["modal", *args]
    modal_main()


if __name__ == "__main__":
    main()
