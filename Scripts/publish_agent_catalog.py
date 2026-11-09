"""Publish KoreNet agent manifest ZIPs to the M365/Teams org app catalog.

Uses the dedicated app-only publisher registration
(KORENET-AGENT-CATALOG-PUBLISHER-APP-ID / -CLIENT-SECRET in Key Vault
``koreconfigsa``) which holds Graph AppCatalog.ReadWrite.All.

For each ZIP it reads manifest.json -> externalId, looks up the matching org
catalog app, removes any non-published appDefinition that would conflict, and
POSTs the package as a new appDefinition (or creates the app entry when absent).

Env required:
    KORENET_CATALOG_APP_ID, KORENET_CATALOG_APP_SECRET, KORENET_TENANT_ID
"""
import json
import os
import sys
import time
import urllib.parse
import urllib.request
import zipfile
from glob import glob

GRAPH = "https://graph.microsoft.com/v1.0"
PKG_DIR = sys.argv[1] if len(sys.argv) > 1 else "MSTeamsNotification.Module/TeamsAgentManifests/production_zips"
GLOB = sys.argv[2] if len(sys.argv) > 2 else "*-copilot-manifest-v77777.7.8.zip"


def _req(method, url, token, body=None, ctype=None):
    r = urllib.request.Request(
        url,
        data=body,
        method=method,
        headers={
            "Authorization": f"Bearer {token}",
            **({"Content-Type": ctype} if ctype else {}),
        },
    )
    try:
        resp = urllib.request.urlopen(r, timeout=120)
        return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def main() -> int:
    token = os.environ.get("KORENET_CATALOG_TOKEN")
    if token:
        print("using pre-minted token", flush=True)
    else:
        app_id = os.environ["KORENET_CATALOG_APP_ID"]
        secret = os.environ["KORENET_CATALOG_APP_SECRET"]
        tenant = os.environ["KORENET_TENANT_ID"]

        tok_body = urllib.parse.urlencode(
            {
                "grant_type": "client_credentials",
                "client_id": app_id,
                "client_secret": secret,
                "scope": "https://graph.microsoft.com/.default",
            }
        ).encode()
        token = json.loads(
            urllib.request.urlopen(
                urllib.request.Request(
                    f"https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token",
                    data=tok_body,
                )
            ).read()
        )["access_token"]
        print("token acquired", flush=True)

    list_url = GRAPH + "/appCatalogs/teamsApps?" + urllib.parse.urlencode(
        {
            "$filter": "distributionMethod eq 'organization'",
            "$expand": "appDefinitions",
            "$select": "id,displayName,externalId",
        }
    )
    code, raw = _req("GET", list_url, token)
    if code != 200:
        print(f"catalog list failed {code}: {raw[:300]!r}")
        return 1
    apps = json.loads(raw)["value"]
    by_ext = {}
    for a in apps:
        by_ext.setdefault(a["externalId"].lower(), []).append(a)
    print(f"catalog apps: {len(apps)}", flush=True)

    zips = sorted(glob(os.path.join(PKG_DIR, GLOB)))
    print(f"packages to publish: {len(zips)}", flush=True)

    updated = new = failed = 0
    results = []
    for zp in zips:
        name = os.path.basename(zp)
        with zipfile.ZipFile(zp) as z:
            manifest = json.loads(z.read("manifest.json"))
        ext = manifest["id"].lower()
        disp = manifest.get("name", {}).get("short", name)
        ver = manifest.get("version", "?")
        data = open(zp, "rb").read()
        cands = by_ext.get(ext, [])
        try:
            if cands:
                app = cands[0]  # canonical entry; duplicates flagged at the end
                for d in app.get("appDefinitions") or []:
                    if d.get("publishingState") != "published":
                        _req(
                            "DELETE",
                            f"{GRAPH}/appCatalogs/teamsApps/{app['id']}/appDefinitions/{d['id']}",
                            token,
                        )
                code, raw = _req(
                    "POST",
                    f"{GRAPH}/appCatalogs/teamsApps/{app['id']}/appDefinitions",
                    token,
                    body=data,
                    ctype="application/zip",
                )
                if code in (200, 201):
                    print(f"UPDATED  {disp} -> {ver}", flush=True)
                    updated += 1
                    results.append({"name": disp, "result": "updated", "version": ver})
                else:
                    print(f"FAILED   {disp} -> {ver} : {code} {raw[:160]!r}", flush=True)
                    failed += 1
                    results.append({"name": disp, "result": "failed", "status": code})
            else:
                code, raw = _req(
                    "POST",
                    f"{GRAPH}/appCatalogs/teamsApps",
                    token,
                    body=data,
                    ctype="application/zip",
                )
                if code in (200, 201):
                    print(f"NEW      {disp} -> {ver}", flush=True)
                    new += 1
                    results.append({"name": disp, "result": "new", "version": ver})
                else:
                    print(f"FAILED   {disp} -> {ver} : {code} {raw[:160]!r}", flush=True)
                    failed += 1
                    results.append({"name": disp, "result": "failed", "status": code})
        except Exception as exc:  # noqa: BLE001
            print(f"FAILED   {disp} -> {ver} : {exc}", flush=True)
            failed += 1
            results.append({"name": disp, "result": "failed", "error": str(exc)[:200]})
        time.sleep(0.4)

    # duplicates in catalog (stale entries sharing displayName) — report only
    seen_names = {}
    for a in apps:
        seen_names.setdefault(a["displayName"], []).append(a["id"])
    dupes = {k: v for k, v in seen_names.items() if len(v) > 1}
    if dupes:
        print("WARN duplicate catalog entries:", dupes)

    print(f"=== updated={updated} new={new} failed={failed} ===")
    out = {"updated": updated, "new": new, "failed": failed, "results": results}
    print(json.dumps(out))
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
