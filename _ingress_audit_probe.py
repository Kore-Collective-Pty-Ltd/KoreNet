"""KoreNet ingress audit — probe + report (READ-ONLY).

Merges the structural cluster snapshot (ingress/svc/deploy/endpoints) with a
concurrent live HTTPS + TLS probe of every ingress host, then emits a CSV and a
markdown report with the requested columns:

  domain url | http | error | blank | site has content | site is json |
  site has error | m365 login | m365 SSO | m365 login working (page reachable) |
  which SPA | front-end | back-end | redis cache | postgres (azure/in-mem) |
  split-brain | tls

No mutation. Only outbound GETs + a TLS handshake per host.
"""

from __future__ import annotations

import csv
import json
import os
import re
import socket
import ssl
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests
import urllib3

urllib3.disable_warnings()

D = os.path.join(os.environ.get("TEMP", "/tmp"), "korenet_audit")
OUT_CSV = os.path.join("docs", "audits", "ingress-audit-20260726.csv")
OUT_MD = os.path.join("docs", "audits", "ingress-audit-20260726.md")
TIMEOUT = 8
WORKERS = 32


def load(name):
    with open(os.path.join(D, name), "r", encoding="utf-8") as fh:
        return json.load(fh)


ingress = load("ingress.json")["items"]
svc = load("svc.json")["items"]
deploy = load("deploy.json")["items"]
endpoints = load("endpoints.json")["items"]

svc_idx = {(s["metadata"]["namespace"], s["metadata"]["name"]): s for s in svc}
ep_count = {}
for e in endpoints:
    m = e["metadata"]
    ep_count[(m["namespace"], m["name"])] = sum(
        len(ss.get("addresses") or []) for ss in (e.get("subsets") or [])
    )


def deploy_for_service(ns, s):
    sel = (s.get("spec") or {}).get("selector") or {}
    if not sel:
        return None
    for dp in deploy:
        if dp["metadata"]["namespace"] != ns:
            continue
        labels = ((dp["spec"].get("template") or {}).get("metadata") or {}).get(
            "labels"
        ) or {}
        if all(labels.get(k) == v for k, v in sel.items()):
            return dp
    return None


def analyze_backend(ns, name):
    s = svc_idx.get((ns, name))
    if not s:
        return {
            "svcExists": False,
            "image": "",
            "redis": False,
            "postgres": "no",
            "role": "unknown",
            "externalName": None,
            "endpoints": 0,
        }
    sp = s.get("spec") or {}
    ext = sp.get("externalName")
    dp = deploy_for_service(ns, s)
    image = ""
    blob = ""
    if dp:
        spec = (dp["spec"].get("template") or {}).get("spec") or {}
        containers = spec.get("containers") or []
        imgs = [c.get("image", "") for c in containers]
        image = imgs[0] if imgs else ""
        parts = []
        for c in containers:
            for ev in c.get("env") or []:
                parts.append(f"{ev.get('name','')}={ev.get('value','')}")
            for ef in c.get("envFrom") or []:
                ref = ef.get("configMapRef") or ef.get("secretRef") or {}
                parts.append("envFrom:" + str(ref.get("name", "")))
        blob = (" ".join(parts) + " " + " ".join(imgs)).lower()
    redis = "redis" in blob
    has_pg = any(
        k in blob
        for k in [
            "postgres",
            "postgresql",
            "npgsql",
            "pg_host",
            "pgconnection",
            "pg_connection",
            "database_url",
            "pguser",
        ]
    )
    # An Azure-hosted Postgres hostname always contains both "postgres" and
    # "azure", so this single predicate covers it without naming the host.
    pg_azure = "azure" in blob and has_pg
    inmem = any(
        k in blob for k in ["in-memory", "inmemory", "memory_store", "use_memory"]
    )
    if has_pg and pg_azure:
        pg = "azure"
    elif has_pg:
        pg = "postgres"
    elif inmem:
        pg = "in-memory"
    else:
        pg = "unknown"
    low = image.lower()
    if any(
        k in low
        for k in [
            "nginx",
            "spa",
            "frontend",
            "front-end",
            "portal",
            "dashboard",
            "-ui",
            "webapp",
            "static",
        ]
    ):
        role = "front-end"
    elif any(
        k in low
        for k in [
            "api",
            "server",
            "backend",
            "back-end",
            "svc",
            "engine",
            "worker",
            "mcp",
        ]
    ):
        role = "back-end"
    else:
        role = "unknown"
    return {
        "svcExists": True,
        "image": image,
        "redis": redis,
        "postgres": pg,
        "role": role,
        "externalName": ext,
        "endpoints": ep_count.get((ns, name), 0),
    }


# host -> claiming ingresses
host_ingresses = defaultdict(list)
for ing in ingress:
    m = ing["metadata"]
    spec = ing["spec"]
    tls_hosts = {h for t in (spec.get("tls") or []) for h in (t.get("hosts") or [])}
    for r in spec.get("rules") or []:
        host = r.get("host")
        if not host:
            continue
        backends = []
        for p in (r.get("http") or {}).get("paths") or []:
            b = p.get("backend", {}).get("service", {})
            if b.get("name"):
                backends.append((m["namespace"], b["name"]))
        host_ingresses[host].append(
            {
                "ns": m["namespace"],
                "name": m["name"],
                "created": m.get("creationTimestamp"),
                "tls": host in tls_hosts,
                "backends": backends,
            }
        )


def best_backend(host):
    """Pick the backend from the OLDEST ingress (nginx oldest-wins), analyze it."""
    ings = sorted(host_ingresses[host], key=lambda x: x["created"] or "")
    for i in ings:
        for ns, name in i["backends"]:
            det = analyze_backend(ns, name)
            det["backendRef"] = f"{ns}/{name}"
            return det
    return {
        "svcExists": False,
        "image": "",
        "redis": False,
        "postgres": "unknown",
        "role": "unknown",
        "externalName": None,
        "endpoints": 0,
        "backendRef": "",
    }


SPA_MARKERS = [
    (r'id="root"', "React"),
    (r'id="app"', "Vue/generic-SPA"),
    (r"<app-root", "Angular"),
    (r"ng-version", "Angular"),
    (r"__NEXT_DATA__|/_next/", "Next.js"),
    (r"window\.__NUXT__", "Nuxt"),
    (r"/assets/index-[A-Za-z0-9]+\.js", "Vite"),
    (r"window\.__INITIAL_STATE__", "SPA(state-hydrated)"),
    (r"data-reactroot", "React"),
]
M365_MARKERS = re.compile(
    r"login\.microsoftonline\.com|msal|MicrosoftOnline|Sign in to your account|"
    r"AzureAD|oauth2/v2\.0/authorize|b2clogin\.com|Microsoft 365|MSAL\.js",
    re.I,
)


def tls_check(host):
    ctx = ssl.create_default_context()
    try:
        with socket.create_connection((host, 443), timeout=TIMEOUT) as sock:
            with ctx.wrap_socket(sock, server_hostname=host) as ss:
                ss.getpeercert()
        return "valid"
    except ssl.SSLCertVerificationError as e:
        return f"invalid:{getattr(e,'verify_message',None) or 'cert-mismatch'}"
    except Exception as e:  # noqa: BLE001
        return f"error:{e.__class__.__name__}"


def probe(host):
    url = f"https://{host}/"
    row = {
        "domain_url": url,
        "http": "",
        "error": "no",
        "blank": "no",
        "site_has_content": "no",
        "site_is_json": "no",
        "site_has_error": "no",
        "m365_login": "no",
        "m365_sso": "no",
        "m365_login_page_reachable": "n/a",
        "spa": "",
        "front_end": "no",
        "back_end": "no",
        "tls": "",
    }
    row["tls"] = tls_check(host)
    try:
        r = requests.get(
            url,
            timeout=TIMEOUT,
            verify=False,
            allow_redirects=True,
            headers={"User-Agent": "KoreNet-IngressAudit/1.0"},
        )
        code = r.status_code
        row["http"] = str(code)
        ctype = (r.headers.get("Content-Type") or "").lower()
        body = r.text or ""
        low = body.lower()
        chain = " ".join(h.headers.get("Location", "") for h in r.history) + " " + r.url
        if code >= 500:
            row["error"] = f"5xx:{code}"
            row["site_has_error"] = "yes"
        elif code >= 400:
            row["error"] = f"4xx:{code}"
            row["site_has_error"] = "yes"
        stripped = re.sub(r"\s+", "", body)
        if code < 400 and len(stripped) < 20:
            row["blank"] = "yes"
        if "json" in ctype or body.strip()[:1] in ("{", "["):
            row["site_is_json"] = "yes"
            row["back_end"] = "yes"
        if (
            code < 400
            and len(stripped) >= 40
            and ("<" in body or row["site_is_json"] == "yes")
        ):
            row["site_has_content"] = "yes"
        # M365
        if M365_MARKERS.search(chain) or M365_MARKERS.search(low):
            row["m365_login"] = "yes"
        if (
            "login.microsoftonline.com" in chain.lower()
            or "b2clogin.com" in chain.lower()
            or "oauth2/v2.0/authorize" in chain.lower()
        ):
            row["m365_sso"] = "yes"
            row["m365_login_page_reachable"] = "yes" if code < 400 else f"no:{code}"
        # SPA
        for pat, name in SPA_MARKERS:
            if re.search(pat, body):
                row["spa"] = name
                break
        # front/back
        if "text/html" in ctype and code < 400:
            row["front_end"] = "yes"
        if row["site_is_json"] == "yes" or "/health" in chain.lower():
            row["back_end"] = "yes"
    except requests.exceptions.SSLError:
        row["http"] = "TLS_ERR"
        row["error"] = "tls"
        row["site_has_error"] = "yes"
    except requests.exceptions.Timeout:
        row["http"] = "TIMEOUT"
        row["error"] = "timeout"
        row["site_has_error"] = "yes"
    except Exception as e:  # noqa: BLE001
        row["http"] = "ERR"
        row["error"] = e.__class__.__name__
        row["site_has_error"] = "yes"
    return host, row


def main():
    hosts = sorted(host_ingresses)
    print(f"probing {len(hosts)} hosts (workers={WORKERS}, timeout={TIMEOUT}s)...")
    results = {}
    done = 0
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futs = {ex.submit(probe, h): h for h in hosts}
        for fut in as_completed(futs):
            host, row = fut.result()
            results[host] = row
            done += 1
            if done % 50 == 0:
                print(f"  {done}/{len(hosts)}")

    os.makedirs(os.path.dirname(OUT_CSV), exist_ok=True)
    cols = [
        "domain_url",
        "http",
        "error",
        "blank",
        "site_has_content",
        "site_is_json",
        "site_has_error",
        "m365_login",
        "m365_sso",
        "m365_login_page_reachable",
        "spa",
        "front_end",
        "back_end",
        "redis_cache",
        "postgres",
        "role",
        "backend_image",
        "backend_ref",
        "endpoints",
        "split_brain",
        "ingress_count",
        "tls",
    ]
    rows = []
    for h in hosts:
        row = results[h]
        bb = best_backend(h)
        ings = host_ingresses[h]
        row["redis_cache"] = "yes" if bb["redis"] else "no"
        row["postgres"] = bb["postgres"]
        row["role"] = bb["role"]
        row["backend_image"] = bb["image"]
        row["backend_ref"] = bb["backendRef"]
        row["endpoints"] = bb["endpoints"]
        row["split_brain"] = "yes" if len(ings) > 1 else "no"
        row["ingress_count"] = len(ings)
        if bb["externalName"]:
            row["backend_ref"] += f" (ExternalName->{bb['externalName']})"
        rows.append(row)

    with open(OUT_CSV, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        for row in rows:
            w.writerow({c: row.get(c, "") for c in cols})

    # summary
    def cnt(pred):
        return sum(1 for r in rows if pred(r))

    total = len(rows)
    summary = {
        "total_hosts": total,
        "http_200": cnt(lambda r: r["http"] == "200"),
        "errors_5xx": cnt(lambda r: r["error"].startswith("5xx")),
        "errors_4xx": cnt(lambda r: r["error"].startswith("4xx")),
        "timeouts": cnt(lambda r: r["error"] == "timeout"),
        "tls_errors": cnt(lambda r: not r["tls"].startswith("valid")),
        "blank": cnt(lambda r: r["blank"] == "yes"),
        "json_api": cnt(lambda r: r["site_is_json"] == "yes"),
        "has_content": cnt(lambda r: r["site_has_content"] == "yes"),
        "m365_login": cnt(lambda r: r["m365_login"] == "yes"),
        "m365_sso": cnt(lambda r: r["m365_sso"] == "yes"),
        "spa": cnt(lambda r: r["spa"]),
        "front_end": cnt(lambda r: r["front_end"] == "yes"),
        "back_end": cnt(lambda r: r["back_end"] == "yes"),
        "redis": cnt(lambda r: r["redis_cache"] == "yes"),
        "pg_azure": cnt(lambda r: r["postgres"] == "azure"),
        "pg_inmem": cnt(lambda r: r["postgres"] == "in-memory"),
        "split_brain": cnt(lambda r: r["split_brain"] == "yes"),
    }
    print("\n=== SUMMARY ===")
    for k, v in summary.items():
        print(f"  {k:16} {v}")

    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("# KoreNet Ingress Audit — 2026-07-26\n\n")
        fh.write(
            "Read-only live HTTPS + TLS probe of every ingress host merged with "
            "the cluster ingress/service/deployment snapshot.\n\n"
        )
        fh.write("## Summary\n\n")
        fh.write(f"- Total ingress hosts: **{total}**\n")
        for k, v in summary.items():
            if k == "total_hosts":
                continue
            fh.write(f"- {k.replace('_',' ')}: **{v}**\n")
        fh.write(f"\nFull per-host table (all columns): `{OUT_CSV}`\n\n")
        # problem hosts first
        problem = [
            r
            for r in rows
            if r["site_has_error"] == "yes"
            or r["blank"] == "yes"
            or not r["tls"].startswith("valid")
        ]
        fh.write(f"## Problem hosts ({len(problem)})\n\n")
        fh.write("| domain | http | error | blank | tls | split-brain | backend |\n")
        fh.write("|---|---|---|---|---|---|---|\n")
        for r in sorted(problem, key=lambda x: x["domain_url"]):
            fh.write(
                f"| {r['domain_url']} | {r['http']} | {r['error']} | {r['blank']} "
                f"| {r['tls']} | {r['split_brain']} | {r['backend_ref']} |\n"
            )
        # full by-domain table with the exact requested columns
        fh.write("\n## Full audit by domain\n\n")
        fh.write(
            "| domain url | http | error | blank | site has content | site is json "
            "| site has error | m365 login | m365 SSO | m365 login working | "
            "which SPA | front-end | back-end | redis cache | postgres |\n"
        )
        fh.write("|" + "---|" * 15 + "\n")
        for r in sorted(rows, key=lambda x: x["domain_url"]):
            host = r["domain_url"].replace("https://", "").rstrip("/")
            fh.write(
                f"| {host} | {r['http']} | {r['error']} | {r['blank']} "
                f"| {r['site_has_content']} | {r['site_is_json']} | {r['site_has_error']} "
                f"| {r['m365_login']} | {r['m365_sso']} | {r['m365_login_page_reachable']} "
                f"| {r['spa'] or '-'} | {r['front_end']} | {r['back_end']} "
                f"| {r['redis_cache']} | {r['postgres']} |\n"
            )
    print(f"\nCSV : {OUT_CSV}")
    print(f"MD  : {OUT_MD}")


if __name__ == "__main__":
    main()
