"""Apply the honest 503 responder to workloads with no real implementation.

Target set is derived, not hand-written: a service qualifies only if it has neither a
.NET project nor non-.NET source (React/Python/etc). Services whose only "source" is a
charts/<name>/Dockerfile do NOT qualify as implemented - those Dockerfiles are the
stub factory (every build step was `|| true`, publishing an empty image).

  python _apply_503_nosource.py            # dry run
  python _apply_503_nosource.py --apply
  python _apply_503_nosource.py --rollback
"""
import argparse
import base64
import json
import pathlib
import subprocess
import sys

PORT = 8080
ROLLBACK = pathlib.Path("_rollback")

# only a fake charts/<name>/Dockerfile -> no real implementation
CHART_DOCKERFILE_ONLY = [
    "autoheal-monitoring", "bridge-bsc-polygon", "bridge-tron-eth", "carbon-credits",
    "community-projects-tax", "diamond-certification", "ethereum-node", "gfv-tokens",
    "grafana-dashboard", "green-bonds", "iot-rfid-tracking",
]
NO_SOURCE_AT_ALL = [
    "blockchain-monitor-grpc", "bonds", "certifications", "digitalbridge",
    "koredex", "korefleet", "korehq",
]
TARGETS = [("default", n) for n in CHART_DOCKERFILE_ONLY + NO_SOURCE_AT_ALL]

BODY_T = ('{"status":"not_implemented",'
          '"error":"This service has no implementation deployed.",'
          '"detail":"No source exists for this service. Earlier builds used a Dockerfile '
          'whose steps all ended in || true, publishing an empty image; the resulting '
          'failures were masked by a responder that returned 200 to everything. '
          'This endpoint has never had business logic - do not rely on it.",'
          '"service":"%s"}')


def build_command(svc):
    body = BODY_T % svc
    head = ("HTTP/1.1 503 Service Unavailable\\r\\nContent-Type: application/json\\r\\n"
            f"Content-Length: {len(body)}\\r\\nConnection: close\\r\\n\\r\\n")
    py = ("import socket;s=socket.socket();"
          "s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1);"
          f"s.bind(('',{PORT}));s.listen(50);r=b'{head}{body}';\n"
          "exec('\\nwhile True:\\n c,a=s.accept()\\n c.sendall(r)\\n c.close()')")
    # perl interpolates " inside double quotes, so the JSON body must be escaped
    pl_payload = (head + body).replace('"', '\\"')
    pl = ("use IO::Socket;\n"
          f"my $s=IO::Socket::INET->new(LocalPort=>{PORT},Type=>SOCK_STREAM,"
          "Reuse=>1,Listen=>50)||die $!;\n"
          f'my $r="{pl_payload}";\n'
          "while(1){my $c=$s->accept||next;print $c $r;close $c}\n")
    b = lambda t: base64.b64encode(t.encode()).decode()
    return (f"echo {b(py)}|base64 -d|python3 2>/dev/null"
            f"||(echo {b(pl)}|base64 -d>/tmp/srv.pl;perl /tmp/srv.pl)"
            # never silently spin: a total failure must crashloop, not fake health
            f"||(echo 'FATAL: no interpreter available to serve 503' >&2;exit 1)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--rollback", action="store_true")
    a = ap.parse_args()
    ROLLBACK.mkdir(exist_ok=True)

    if a.rollback:
        for ns, name in TARGETS:
            f = ROLLBACK / f"{ns}__{name}.json"
            if f.exists():
                r = subprocess.run(["kubectl", "replace", "-f", str(f),
                                    "--request-timeout=60s"], capture_output=True, text=True)
                print(f"  {name}: {(r.stdout or r.stderr).strip()}")
        return 0

    for ns, name in TARGETS:
        g = subprocess.run(["kubectl", "get", "deploy", name, "-n", ns, "-o", "json",
                            "--request-timeout=30s"], capture_output=True, text=True)
        if g.returncode != 0:
            print(f"  {ns}/{name}: NOT FOUND - skipped")
            continue
        d = json.loads(g.stdout)
        cs = d["spec"]["template"]["spec"]["containers"]
        if len(cs) != 1:
            print(f"  {ns}/{name}: {len(cs)} containers - SKIPPED (not a pure spoof)")
            continue
        print(f"  {ns}/{name}: replicas={d['spec'].get('replicas')} -> 503")
        if not a.apply:
            continue
        bk = ROLLBACK / f"{ns}__{name}.json"
        if not bk.exists():
            clean = {k: v for k, v in d.items() if k != "status"}
            clean["metadata"] = {k: v for k, v in d["metadata"].items()
                                 if k not in ("resourceVersion", "uid", "generation",
                                              "creationTimestamp", "managedFields")}
            bk.write_text(json.dumps(clean, indent=2), encoding="utf-8")
        pf = pathlib.Path(f"_p_{name}.json")
        pf.write_text(json.dumps([{"op": "replace",
                                   "path": "/spec/template/spec/containers/0/args",
                                   "value": [build_command(name)]}]), encoding="utf-8")
        r = subprocess.run(["kubectl", "patch", "deploy", name, "-n", ns, "--type=json",
                            "--patch-file", str(pf), "--request-timeout=40s"],
                           capture_output=True, text=True)
        print(f"      {(r.stdout or r.stderr).strip()}")
        pf.unlink(missing_ok=True)

    print("\nDRY RUN - re-run with --apply" if not a.apply else "\napplied")
    return 0


if __name__ == "__main__":
    sys.exit(main())
