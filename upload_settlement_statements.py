#!/usr/bin/env python3
"""Upload statements_settlements_*/ PDFs to SharePoint Docs site -> Settlements/.

Auth: DefaultAzureCredential (az login). Resume-safe via receipt JSON.
"""

import json
import os
import sys
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from azure.identity import DefaultAzureCredential

REPO = Path(__file__).parent
SRC = sorted(REPO.glob("statements_settlements_*"))[-1]
GRAPH = "https://graph.microsoft.com/v1.0"
SITE_PATH = "4one7.sharepoint.com:/sites/Docs"
TARGET = "Settlements"
RECEIPT = REPO / "settlements_upload_receipt.json"
WORKERS = 8

_tok_lock = threading.Lock()
_cred = DefaultAzureCredential()
_token = {"v": None, "t": 0.0}
_local = threading.local()


def token():
    with _tok_lock:
        if not _token["v"] or time.time() - _token["t"] > 2400:
            _token["v"] = _cred.get_token("https://graph.microsoft.com/.default").token
            _token["t"] = time.time()
        return _token["v"]


def req(method, url, body=None, data=None, ctype="application/json", tries=6):
    for i in range(tries):
        r = urllib.request.Request(
            url, method=method, headers={"Authorization": f"Bearer {token()}"}
        )
        if data is not None:
            r.data = data
            r.add_header("Content-Type", ctype)
        elif body is not None:
            r.data = json.dumps(body).encode()
            r.add_header("Content-Type", "application/json")
        try:
            resp = urllib.request.urlopen(r)
            raw = resp.read()
            return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise FileNotFoundError(url)
            if e.code in (409, 429, 500, 502, 503, 504) and i < tries - 1:
                ra = e.headers.get("Retry-After")
                time.sleep(float(ra) if ra else min(2**i, 30))
                continue
            raise


def ensure_folder(drive, path):
    if path in getattr(_local, "dirs", set()):
        return
    enc = "/".join(urllib.parse.quote(p, safe="") for p in path.split("/"))
    try:
        req("GET", f"{GRAPH}/drives/{drive}/root:/{enc}")
    except FileNotFoundError:
        parent, _, name = path.rpartition("/")
        ensure_folder(drive, parent)
        penc = "/".join(urllib.parse.quote(p, safe="") for p in parent.split("/"))
        try:
            req(
                "POST",
                f"{GRAPH}/drives/{drive}/root:/{penc}:/children",
                body={
                    "name": name,
                    "folder": {},
                    "@microsoft.graph.conflictBehavior": "fail",
                },
            )
        except urllib.error.HTTPError as e:
            if e.code != 409:
                raise
    _local.dirs = getattr(_local, "dirs", set()) | {path}


def upload(drive, local_path, dest):
    folder = dest.rpartition("/")[0]
    ensure_folder(drive, folder)
    enc = "/".join(urllib.parse.quote(p, safe="") for p in dest.split("/"))
    with open(local_path, "rb") as f:
        data = f.read()
    if len(data) < 4 * 1024 * 1024:
        return req(
            "PUT",
            f"{GRAPH}/drives/{drive}/root:/{enc}:/content",
            data=data,
            ctype="application/octet-stream",
        )
    ses = req(
        "POST",
        f"{GRAPH}/drives/{drive}/root:/{enc}:/createUploadSession",
        body={"item": {"@microsoft.graph.conflictBehavior": "replace"}},
    )
    url = ses["uploadUrl"]
    CHUNK = 10 * 1024 * 1024
    for i in range(0, len(data), CHUNK):
        chunk = data[i : i + CHUNK]
        r = urllib.request.Request(
            url,
            method="PUT",
            data=chunk,
            headers={
                "Content-Length": str(len(chunk)),
                "Content-Range": f"bytes {i}-{i + len(chunk) - 1}/{len(data)}",
            },
        )
        resp = urllib.request.urlopen(r)
        raw = resp.read()
        out = json.loads(raw) if raw else {}
        if resp.status in (200, 201):
            return out
    return out


def main():
    files = sorted(p for p in SRC.rglob("*.pdf") if p.is_file())
    if not files:
        sys.exit(f"no PDFs under {SRC}")
    print(f"source: {SRC}  files: {len(files)}")

    site = req("GET", f"{GRAPH}/sites/{SITE_PATH}")
    drive = req("GET", f"{GRAPH}/sites/{site['id']}/drive")["id"]
    print(f"drive: {site['displayName']} ({drive})")

    receipt = {}
    if RECEIPT.exists():
        receipt = json.loads(RECEIPT.read_text(encoding="utf-8"))

    ok, fail = 0, []
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futs = {}
        for p in files:
            rel = p.relative_to(SRC).as_posix()
            key = f"{TARGET}/{rel}"
            if receipt.get(key, {}).get("ok"):
                ok += 1
                continue
            dest = key
            futs[ex.submit(upload, drive, str(p), dest)] = key
        for fut in as_completed(futs):
            key = futs[fut]
            try:
                fut.result()
                receipt[key] = {"ok": True, "ts": time.time()}
                ok += 1
            except Exception as e:
                receipt[key] = {"ok": False, "err": str(e), "ts": time.time()}
                fail.append((key, str(e)))
                print(f"FAIL {key}: {e}", flush=True)
            if (ok + len(fail)) % 25 == 0:
                RECEIPT.write_text(json.dumps(receipt, indent=1), encoding="utf-8")
                print(f"progress ok={ok} fail={len(fail)}", flush=True)

    RECEIPT.write_text(json.dumps(receipt, indent=1), encoding="utf-8")
    print(f"DONE ok={ok} fail={len(fail)} -> {SITE_PATH}/{TARGET}")
    for k, e in fail[:20]:
        print("  ", k, e)


if __name__ == "__main__":
    main()
