#!/usr/bin/env python3
"""Upload bank_edge_docs_all/ to SharePoint Docs site -> 06-Kore-Corpus/.

Uses Microsoft Graph drive API. Auth: DefaultAzureCredential (az login).
Resume-safe: completed files recorded in kore_corpus_upload_receipt.json.
"""

import json
import os
import re
import sys
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

from azure.identity import DefaultAzureCredential

REPO = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(REPO, "bank_edge_docs_all")
GRAPH = "https://graph.microsoft.com/v1.0"
SITE_PATH = "4one7.sharepoint.com:/sites/Docs"
TARGET = "06-Kore-Corpus/bank_edge_docs_all"
RECEIPT = os.path.join(REPO, "kore_corpus_upload_receipt.json")
WORKERS = 10

_tok_lock = threading.Lock()
_cred = DefaultAzureCredential()
_token = {"v": None, "t": 0.0}
_local = threading.local()


def token():
    with _tok_lock:
        if not _token["v"] or time.time() - _token["t"] > 2400:
            _token["v"] = _cred.get_token(
                "https://graph.microsoft.com/.default").token
            _token["t"] = time.time()
        return _token["v"]


def req(method, url, body=None, data=None, ctype="application/json",
        tries=6):
    for i in range(tries):
        r = urllib.request.Request(url, method=method,
                                   headers={"Authorization": f"Bearer {token()}"})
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
                time.sleep(float(ra) if ra else min(2 ** i, 30))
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
        penc = "/".join(urllib.parse.quote(p, safe="")
                        for p in parent.split("/"))
        try:
            req("POST", f"{GRAPH}/drives/{drive}/root:/{penc}:/children",
                body={"name": name, "folder": {},
                      "@microsoft.graph.conflictBehavior": "fail"})
        except urllib.error.HTTPError as e:
            if e.code != 409:
                raise
    _local.dirs = getattr(_local, "dirs", set()) | {path}


def shorten_dest(dest, maxlen=360):
    """Abbreviate over-long SharePoint paths: bank dir -> 'name… (BIC)',
    filename -> truncated stem + ext."""
    if len(dest) <= maxlen:
        return dest
    segs = dest.split("/")
    out = []
    for i, s in enumerate(segs):
        if len(s) > 60:
            m = re.match(r"^(.*)\s\(([A-Z0-9]{8,11})\)$", s)
            if m:  # 'Bank Name (BIC)' -> 'Bank Na… (BIC)'
                s = f"{m.group(1)[:45].rstrip()} ({m.group(2)})"
            elif i == len(segs) - 1:  # filename
                stem, _, ext = s.rpartition(".")
                s = f"{stem[:90].rstrip('_ ')}.{ext}"
            else:
                s = s[:60].rstrip("_ ")
        out.append(s)
    return "/".join(out)


def upload(drive, local_path, rel):
    dest = shorten_dest(f"{TARGET}/{rel}")
    folder = dest.rpartition("/")[0]
    ensure_folder(drive, folder)
    enc = "/".join(urllib.parse.quote(p, safe="") for p in dest.split("/"))
    with open(local_path, "rb") as f:
        data = f.read()
    if len(data) < 4 * 1024 * 1024:
        return req("PUT", f"{GRAPH}/drives/{drive}/root:/{enc}:/content",
                   data=data, ctype="application/octet-stream")
    ses = req("POST",
              f"{GRAPH}/drives/{drive}/root:/{enc}:/createUploadSession",
              body={"item": {"@microsoft.graph.conflictBehavior": "replace"}})
    u = ses["uploadUrl"]
    for off in range(0, len(data), 5 * 1024 * 1024):
        chunk = data[off:off + 5 * 1024 * 1024]
        rr = urllib.request.Request(
            u, method="PUT", data=chunk,
            headers={"Content-Range":
                     f"bytes {off}-{off+len(chunk)-1}/{len(data)}"})
        urllib.request.urlopen(rr)
    return {}


def main():
    site = req("GET", f"{GRAPH}/sites/{SITE_PATH}")
    drive = req("GET", f"{GRAPH}/sites/{site['id']}/drive")["id"]
    print("drive:", drive)

    done = set()
    if os.path.exists(RECEIPT):
        done = set(json.load(open(RECEIPT)).get("uploaded", []))

    files = []
    for root, _, names in os.walk(SRC):
        for n in names:
            rel = os.path.relpath(os.path.join(root, n), SRC).replace("\\", "/")
            if rel not in done:
                files.append((os.path.join(root, n), rel))
    print(f"{len(files)} files to upload ({len(done)} already done)")

    limit = int(sys.argv[1]) if len(sys.argv) > 1 else None
    if limit:
        files = files[:limit]

    uploaded, failed = list(done), []
    with ThreadPoolExecutor(WORKERS) as ex:
        futs = {ex.submit(upload, drive, lp, rel): rel for lp, rel in files}
        for i, fut in enumerate(as_completed(futs), 1):
            rel = futs[fut]
            try:
                fut.result()
                uploaded.append(rel)
            except Exception as e:
                failed.append({"file": rel, "error": str(e)[:200]})
            if i % 50 == 0:
                print(f"{i}/{len(files)} ({len(failed)} failed)", flush=True)
                json.dump({"uploaded": uploaded, "failed": failed},
                          open(RECEIPT, "w"))

    json.dump({"uploaded": uploaded, "failed": failed},
              open(RECEIPT, "w"))
    print(f"DONE: {len(uploaded)} uploaded, {len(failed)} failed")


if __name__ == "__main__":
    main()
