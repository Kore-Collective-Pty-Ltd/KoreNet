"""
executor-deploy-guard — ValidatingAdmissionWebhook for deployment/mcp-runbook-executor.

Single-writer enforcement at the API-server layer. The cooperative guard in
Scripts/deploy/deploy_runbook_executor.py holds a coordination.k8s.io/v1 Lease
(runbook-executor-deploy-lock) and stamps the holder onto the deployment as
annotation `deploy.korenet/lock-holder`. This webhook denies every CREATE/UPDATE
of the target deployment unless BOTH:

  1. every container image is pinned to a complete sha256 digest
     (name@sha256:<64-hex>) — defence in depth alongside the
     runbook-executor-digest-pin ValidatingAdmissionPolicy;
  2. object.metadata.annotations['deploy.korenet/lock-holder'] equals the
     live Lease's spec.holderIdentity and the lease is unexpired.

Anything else — racing pipelines, raw kubectl, CI jobs — is rejected with a
message pointing at the guarded deployer.

No third-party deps: stdlib http.server + urllib, in-cluster auth via the
mounted service-account token.
"""

import datetime
import json
import logging
import os
import re
import ssl
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

logging.basicConfig(
    level=logging.INFO,
    format='{"ts":"%(asctime)s","level":"%(levelname)s","msg":%(message)s}',
    datefmt="%Y-%m-%dT%H:%M:%SZ",
)
log = logging.getLogger("deploy-guard")

TARGET_NAME = os.environ.get("GUARD_DEPLOYMENT", "mcp-runbook-executor")
TARGET_NS = os.environ.get("GUARD_NAMESPACE", "korenet-copilot")
LEASE_NAME = os.environ.get("GUARD_LEASE", "runbook-executor-deploy-lock")
LOCK_ANNOTATION = "deploy.korenet/lock-holder"
DIGEST_RE = re.compile(r"^[a-z0-9]+([._-][a-z0-9]+)*([./][a-z0-9._-]+)*@sha256:[0-9a-f]{64}$")

SA_TOKEN_PATH = "/var/run/secrets/kubernetes.io/serviceaccount/token"
SA_CA_PATH = "/var/run/secrets/kubernetes.io/serviceaccount/ca.crt"
APISERVER = "https://kubernetes.default.svc"

CERT_FILE = os.environ.get("TLS_CERT", "/tls/tls.crt")
KEY_FILE = os.environ.get("TLS_KEY", "/tls/tls.key")
PORT = int(os.environ.get("PORT", "8443"))


def _sa_token():
    with open(SA_TOKEN_PATH) as fh:
        return fh.read().strip()


def _lease_holder():
    """Return (holder, error) for the deploy-lock Lease, straight from the API."""
    ctx = ssl.create_default_context(cafile=SA_CA_PATH)
    req = urllib.request.Request(
        f"{APISERVER}/apis/coordination.k8s.io/v1/namespaces/{TARGET_NS}/leases/{LEASE_NAME}",
        headers={"Authorization": f"Bearer {_sa_token()}", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, context=ctx, timeout=5) as resp:
            lease = json.load(resp)
    except Exception as exc:  # missing lease, API unreachable, RBAC — all deny
        return None, f"lease lookup failed: {exc}"
    spec = lease.get("spec") or {}
    holder = spec.get("holderIdentity")
    if not holder:
        return None, "lease has no holderIdentity"
    duration = spec.get("leaseDurationSeconds") or 15
    renew = spec.get("renewTime") or spec.get("acquireTime")
    if renew:
        try:
            renewed = datetime.datetime.fromisoformat(renew.replace("Z", "+00:00"))
            if datetime.datetime.now(datetime.timezone.utc) > renewed + datetime.timedelta(
                seconds=duration
            ):
                return None, f"lease held by {holder!r} but expired (renewTime {renew})"
        except ValueError:
            return None, f"lease renewTime unparseable: {renew!r}"
    return holder, None


def _validate(obj):
    """Return (allowed, message) for an apps/v1 Deployment object."""
    meta = obj.get("metadata") or {}
    if meta.get("name") != TARGET_NAME or meta.get("namespace", "default") != TARGET_NS:
        return True, "not the guarded deployment"
    containers = (((obj.get("spec") or {}).get("template") or {}).get("spec") or {}).get(
        "containers"
    ) or []
    bad = [c.get("image", "") for c in containers if not DIGEST_RE.match(c.get("image") or "")]
    if bad:
        return False, (
            f"deployment/{TARGET_NAME}: image(s) {bad} not pinned to a complete "
            "sha256 digest (name@sha256:<64-hex>)"
        )
    holder, err = _lease_holder()
    if err:
        return False, (
            f"deployment/{TARGET_NAME}: write denied — {err}. Deploy via "
            "Scripts/deploy/deploy_runbook_executor.py (holds "
            f"{LEASE_NAME})."
        )
    claimed = meta.get("annotations", {}).get(LOCK_ANNOTATION)
    if claimed != holder:
        return False, (
            f"deployment/{TARGET_NAME}: write denied — {LOCK_ANNOTATION} "
            f"{claimed!r} != live lease holder {holder!r}. Deploy via "
            "Scripts/deploy/deploy_runbook_executor.py."
        )
    return True, "digest-pinned and lease-holder verified"


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        uid = None
        try:
            body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            review = json.loads(body)
            req = review.get("request") or {}
            uid = req.get("uid")
            obj = req.get("object") or {}
            allowed, msg = _validate(obj)
            name = (obj.get("metadata") or {}).get("name")
            user = (req.get("userInfo") or {}).get("username")
            log.info(
                json.dumps(
                    {
                        "event": "admission.reviewed",
                        "deployment": name,
                        "user": user,
                        "allowed": allowed,
                        "reason": msg,
                    }
                )
            )
            response = {"uid": uid, "allowed": allowed}
            if not allowed:
                response["status"] = {"code": 403, "message": msg}
        except Exception as exc:  # fail closed
            log.error(json.dumps({"event": "admission.error", "error": str(exc)}))
            response = {
                "uid": uid,
                "allowed": False,
                "status": {"code": 500, "message": f"deploy-guard internal error: {exc}"},
            }
        payload = json.dumps(
            {
                "apiVersion": "admission.k8s.io/v1",
                "kind": "AdmissionReview",
                "response": response,
            }
        ).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):  # readiness
        self.send_response(200)
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, fmt, *args):  # keep stdout structured-only
        return


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    ctx.load_cert_chain(CERT_FILE, KEY_FILE)
    server.socket = ctx.wrap_socket(server.socket, server_side=True)
    log.info(
        json.dumps(
            {
                "event": "guard.listening",
                "port": PORT,
                "deployment": TARGET_NAME,
                "namespace": TARGET_NS,
                "lease": LEASE_NAME,
            }
        )
    )
    server.serve_forever()
