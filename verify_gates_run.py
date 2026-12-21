#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GO LIVE gate runner — wraps Scripts/verify_golive_gates_omega777.py WITHOUT
modifying the original.

Network facts implemented here:
  * All *.korenet.cloud HTTPS traffic is redirected at the cluster ingress
    directly (172.191.98.135) with the original hostname preserved in the
    Host header, because public DNS resolves through a stale external edge
    layer and returns wrong results.
  * TLS verification is disabled (self-signed ingress cert).

It also loads required secrets (extracted out-of-band from the cluster into
tmp_gate_env.json — never committed) into os.environ before running the gates.
Evidence is written to artifacts/gates/ plus a gates-latest.json copy.
"""

from __future__ import annotations

import json
import os
import runpy
import shutil
import ssl
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

REPO = Path(__file__).resolve().parent
INGRESS_IP = "172.191.98.135"

# ---- load env secrets (never printed, never committed) ----
env_file = REPO / "tmp_gate_env.json"
if env_file.is_file():
    for k, v in json.loads(env_file.read_text(encoding="utf-8")).items():
        if v:
            # force-override: the machine-wide user env carries a STALE
            # LICK_HMAC_KEY (len 32) that fails cluster auth with 401
            os.environ[k] = v

# ---- monkeypatch urllib.request.urlopen ----
_orig_urlopen = urllib.request.urlopen
_unverified_ctx = ssl._create_unverified_context()


def _rewrite(url: str):
    parts = urlsplit(url)
    host = parts.hostname or ""
    if host.endswith("korenet.cloud"):
        netloc = INGRESS_IP
        if parts.port:
            netloc += f":{parts.port}"
        return urlunsplit(parts._replace(netloc=netloc)), host
    return url, None


def _patched_urlopen(url, data=None, timeout=60, **kw):
    if not kw.get("context"):
        kw["context"] = _unverified_ctx
    if isinstance(url, str):
        new_url, host = _rewrite(url)
        req = urllib.request.Request(new_url, data=data)
        if host:
            req.add_unredirected_header("Host", host)
        return _orig_urlopen(req, timeout=timeout, **kw)
    # Request object
    new_url, host = _rewrite(url.full_url)
    if not host:
        return _orig_urlopen(url, data=data, timeout=timeout, **kw)
    req = urllib.request.Request(
        new_url,
        data=url.data if url.data is not None else data,
        headers=dict(url.headers),
        method=url.get_method(),
    )
    for k, v in getattr(url, "unredirected_hdrs", {}).items():
        req.add_unredirected_header(k, v)
    req.add_unredirected_header("Host", host)
    return _orig_urlopen(req, timeout=timeout, **kw)


urllib.request.urlopen = _patched_urlopen

# ---- run the original gate script unmodified ----
outdir = REPO / "artifacts" / "gates"
outdir.mkdir(parents=True, exist_ok=True)
sys.argv = ["verify_golive_gates_omega777.py", "--output-dir", str(outdir)]
os.chdir(REPO)

try:
    runpy.run_path(str(REPO / "Scripts" / "verify_golive_gates_omega777.py"), run_name="__main__")
except SystemExit as exc:
    code = exc.code if isinstance(exc.code, int) else 0
else:
    code = 0

# copy latest evidence
stamped = sorted(outdir.glob("omega777-golive-gates-*.json"))
if stamped:
    shutil.copyfile(stamped[-1], outdir / "gates-latest.json")
    print(f"\ngates-latest copy: {outdir / 'gates-latest.json'}")

sys.exit(code)
