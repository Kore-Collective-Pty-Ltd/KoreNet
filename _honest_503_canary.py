"""Replace the fake 200 health responder with an honest 503 on the Tier-2 canary set.

The existing container command runs a socket server that replies `200 {"status":"ok"}` to
every request without reading it. This swaps that payload for a 503 that states the service
has no implementation, so callers and monitoring stop being told everything is fine.

Nothing else changes: same port, same fallback chain (python3 -> perl -> nc), same image.
Full deployment JSON is written to _rollback/ before any patch is applied.

Usage:
  python _honest_503_canary.py            # dry run: show plan only
  python _honest_503_canary.py --apply    # capture rollback, then patch
  python _honest_503_canary.py --rollback # restore from _rollback/
"""
import argparse
import base64
import json
import os
import pathlib
import subprocess
import sys

NS = "default"
TARGETS = [
    "crypto", "gssc", "koreledger", "koremesh",
    "korenet-cardtokenvault", "korenet-globalmesh", "korenet-koreid",
]
PORT = 8080
ROLLBACK_DIR = pathlib.Path("_rollback")

BODY = (
    '{"status":"not_implemented",'
    '"error":"This service has no implementation deployed.",'
    '"detail":"Placeholder workload. Previous builds published an empty image; '
    'this endpoint never had business logic. Do not rely on it.",'
    '"service":"__SVC__"}'
)
STATUS_LINE = "HTTP/1.1 503 Service Unavailable"


def responses(svc):
    body = BODY.replace("__SVC__", svc)
    head = (f"{STATUS_LINE}\\r\\nContent-Type: application/json\\r\\n"
            f"Content-Length: {len(body)}\\r\\nConnection: close\\r\\n\\r\\n")
    return head, body


def b64(text):
    return base64.b64encode(text.encode()).decode()


def build_command(svc):
    head, body = responses(svc)
    py = (
        "import socket;s=socket.socket();"
        "s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1);"
        f"s.bind(('',{PORT}));s.listen(50);"
        f"r=b'{head}{body}';\n"
        "exec('\\nwhile True:\\n c,a=s.accept()\\n c.sendall(r)\\n c.close()')"
    )
    # perl interpolates " inside a double-quoted string, so the JSON body must be escaped
    pl_payload = (head + body).replace('"', '\\"')
    pl = (
        "use IO::Socket;\n"
        f"my $s=IO::Socket::INET->new(LocalPort=>{PORT},Type=>SOCK_STREAM,"
        "Reuse=>1,Listen=>50)||die $!;\n"
        f'my $r="{pl_payload}";\n'
        "while(1){my $c=$s->accept||next;print $c $r;close $c}\n"
    )
    raw = head + body
    return (
        f"echo {b64(py)}|base64 -d|python3 2>/dev/null"
        f"||(echo {b64(pl)}|base64 -d>/tmp/srv.pl;perl /tmp/srv.pl)"
        f"||(printf '{raw}' >/tmp/r;printf '#!/bin/sh\\ncat /tmp/r\\n' >/tmp/s;"
        f"chmod +x /tmp/s;nc -lk -p {PORT} -e /tmp/s 2>/dev/null)"
        # never silently spin: if nothing can serve, fail loudly so the pod cannot look healthy
        f"||(echo 'FATAL: no usable interpreter to serve the 503 responder' >&2;exit 1)"
    )


def get_deploy(name):
    r = subprocess.run(["kubectl", "get", "deploy", name, "-n", NS, "-o", "json",
                        "--request-timeout=30s"], capture_output=True, text=True)
    return json.loads(r.stdout) if r.returncode == 0 else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--rollback", action="store_true")
    args = ap.parse_args()

    if args.rollback:
        for f in sorted(ROLLBACK_DIR.glob("*.json")):
            r = subprocess.run(["kubectl", "replace", "-f", str(f), "--request-timeout=60s"],
                               capture_output=True, text=True)
            print(f"  restore {f.name}: {(r.stdout or r.stderr).strip()}")
        return 0

    ROLLBACK_DIR.mkdir(exist_ok=True)
    for name in TARGETS:
        d = get_deploy(name)
        if not d:
            print(f"  {name}: NOT FOUND - skipped")
            continue
        containers = d["spec"]["template"]["spec"]["containers"]
        if len(containers) != 1:
            print(f"  {name}: {len(containers)} containers - SKIPPED (not a pure spoof)")
            continue

        cmd = build_command(name)
        print(f"  {name}: replicas={d['spec'].get('replicas')} "
              f"cmdLen={len(cmd)} -> 503 not_implemented")

        if not args.apply:
            continue

        # write-once: never let a re-run overwrite the pristine pre-change manifest
        backup = ROLLBACK_DIR / f"{NS}__{name}.json"
        if backup.exists():
            print(f"      rollback manifest already captured - preserved")
        else:
            clean = {k: v for k, v in d.items() if k != "status"}
            clean["metadata"] = {k: v for k, v in d["metadata"].items()
                                 if k not in ("resourceVersion", "uid", "generation",
                                              "creationTimestamp", "managedFields")}
            backup.write_text(json.dumps(clean, indent=2), encoding="utf-8")

        patch = [{"op": "replace", "path": "/spec/template/spec/containers/0/args",
                  "value": [cmd]}]
        pf = pathlib.Path(f"_patch_{name}.json")
        pf.write_text(json.dumps(patch), encoding="utf-8")
        r = subprocess.run(["kubectl", "patch", "deploy", name, "-n", NS,
                            "--type=json", "--patch-file", str(pf),
                            "--request-timeout=40s"], capture_output=True, text=True)
        print(f"      {(r.stdout or r.stderr).strip()}")
        pf.unlink(missing_ok=True)

    print("\nDRY RUN - re-run with --apply" if not args.apply
          else f"\napplied; rollback manifests in {ROLLBACK_DIR}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
