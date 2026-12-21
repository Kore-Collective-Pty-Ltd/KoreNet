from pathlib import Path
import json
import os
import subprocess
import time
import urllib.error
import urllib.request
import ssl
import threading
import hashlib
import tarfile
from email.parser import Parser
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
import yaml


ROOT = Path(__file__).resolve().parents[1]


def test_api_does_not_fabricate_readiness_or_empty_queues():
    recipe = (ROOT / "umbrella-services/api/Dockerfile").read_text()
    program = (ROOT / "umbrella-services/api/Program.cs").read_text()
    backend = (ROOT / "umbrella-services/api/ReadBackend.cs").read_text()
    assert 'COPY Program.cs ReadBackend.cs FailureAudit.cs ./' in recipe
    assert 'backend.ApprovalQueue(context)' in program
    assert 'ReadBackend.Failure(context, 503, "EVIDENCE_INDEX_NOT_IMPLEMENTED")' in program
    assert '"/api/v1/approvals/queue?limit=' in backend
    assert "correlationId = context.TraceIdentifier" in backend
    assert "USER 1654" in recipe
    assert "AddGrpc" not in recipe
    assert "pending = 0" not in recipe
    assert 'mode = "PRODUCTION"' not in recipe
    assert "10.0-noble-chiseled-extra@sha256:" in recipe
    assert "COPY --from=build /merged-status /var/lib/dpkg/status" in recipe
    assert "ENV DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=false" in recipe
    assert all("@sha256:" in line for line in recipe.splitlines() if line.startswith("FROM mcr.microsoft.com/"))


@pytest.mark.parametrize("service,routes", [
    ("dashboard", ("/dashboard", "/dashboard/stats")),
    ("evidence-worker", ("/evidence/ingest", "/evidence/bundles")),
    ("pdf-renderer", ("/pdf/queue", "/pdf/render")),
])
def test_unimplemented_routes_never_claim_success(service, routes):
    recipe = (ROOT / "umbrella-services" / service / "Dockerfile").read_text()
    for route in (*routes, "/health/ready", "/"):
        assert f'app.MapGet("{route}", Unavailable)' in recipe
    assert "statusCode: 503" in recipe
    assert "USER 1654" in recipe
    assert 'status = "NOT_IMPLEMENTED"' in recipe
    assert 'mode = "PRODUCTION"' not in recipe
    assert "pending = 0" not in recipe


def test_snapshotter_exits_without_fabricated_artifacts():
    recipe = (ROOT / "umbrella-services/snapshotter/Dockerfile").read_text()
    assert "Console.Error.WriteLine(System.Text.Json.JsonSerializer.Serialize" in recipe
    assert "return 1;" in recipe
    assert "executionPerformed = false, signed = false" in recipe
    assert "LOCAL_STDERR_ONLY" in recipe
    assert "USER 1654" in recipe
    assert "while (true)" not in recipe
    assert "Snapshot signed with LICK signature" not in recipe


def test_compose_ports_dependencies_and_executable_probes():
    compose = yaml.safe_load((ROOT / "umbrella-services/docker-compose.yaml").read_text())
    services = compose["services"]
    for name, component in (("korenet-api", "api"), ("dashboard", "dashboard"),
                            ("evidence-worker", "evidence-worker"), ("pdf-renderer", "pdf-renderer"),
                            ("snapshotter", "snapshotter")):
        assert services[name]["image"] == f"korenet-review/umbrella-{component}:local"
        assert services[name]["pull_policy"] == "build"
        assert services[name]["build"]["context"] == f"./{component}"
    for name, dll in (("korenet-api", "UmbrellaApi"), ("dashboard", "UmbrellaDashboard"),
                      ("evidence-worker", "UmbrellaEvidenceWorker"), ("pdf-renderer", "UmbrellaPdfRenderer")):
        assert name not in services[name].get("depends_on", {})
        assert services[name]["healthcheck"]["test"] == ["CMD", "dotnet", dll + ".dll", "--healthcheck"]
    assert services["korenet-api"]["ports"] == ["8080:8080"]
    assert services["dashboard"]["ports"] == ["3000:8080"]
    assert services["snapshotter"]["healthcheck"] == {"disable": True}
    assert services["snapshotter"]["restart"] == "no"


def test_nginx_upstreams_match_container_listeners():
    config = (ROOT / "umbrella-services/nginx/nginx.conf").read_text()
    assert "server korenet-api:8080;" in config
    assert "server korenet-dashboard:8080;" in config
    assert "server korenet-api:80;" not in config
    assert "server korenet-dashboard:3000;" not in config


def docker(*args, check=True):
    return subprocess.run(["docker", *args], capture_output=True, text=True, timeout=60, check=check)


def built_image(service):
    if service == "api":
        return json.loads((ROOT / "docs/omega-gap-matrix/UMBRELLA_READ_API_BUILD_V5.json").read_text())["imageId"]
    receipt = json.loads((ROOT / "docs/omega-gap-matrix/REPAIRED_IMAGE_BUILD_REVIEW_V2.json").read_text())
    return next(item["imageId"] for item in receipt["builds"] if item["service"] == service)


@pytest.mark.skipif(os.environ.get("UMBRELLA_IMAGE_TESTS") != "1", reason="Explicit local container integration run required")
@pytest.mark.parametrize("service,routes", [
    ("api", ("/api/approvals", "/api/evidence")),
    ("dashboard", ("/dashboard", "/dashboard/stats")),
    ("evidence-worker", ("/evidence/ingest", "/evidence/bundles")),
    ("pdf-renderer", ("/pdf/queue", "/pdf/render")),
])
def test_built_http_service_has_honest_readiness(service, routes):
    container = docker("run", "--detach", "--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
        "--publish", "127.0.0.1::8080", built_image(service)).stdout.strip()
    try:
        mapping = json.loads(docker("inspect", container).stdout)[0]["NetworkSettings"]["Ports"]["8080/tcp"][0]
        base = "http://127.0.0.1:" + mapping["HostPort"]
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        deadline = time.monotonic() + 25
        while True:
            try:
                with opener.open(base + "/health/live", timeout=2) as response:
                    assert response.status == 200
                break
            except (urllib.error.URLError, TimeoutError, ConnectionError):
                if time.monotonic() >= deadline:
                    raise
        for route in ("/", "/health/ready", *routes):
            with pytest.raises(urllib.error.HTTPError) as caught:
                opener.open(base + route, timeout=5)
            response = caught.value
            assert response.code == (401 if service == "api" and route == "/api/approvals" else 503)
            body = json.loads(response.read())
            if service == "api":
                assert body["status"] in {"BEARER_REQUIRED", "EVIDENCE_INDEX_NOT_IMPLEMENTED", "PARTIAL_IMPLEMENTATION"}
            else:
                assert body["status"] == "NOT_IMPLEMENTED"
            assert body["executionPerformed"] is False
            assert body["correlationId"]
            assert "PRODUCTION" not in json.dumps(body)
        if service == "api":
            for route in ("/api/approvals", "/api/evidence/jobs/job-123"):
                message = urllib.request.Request(base + route, headers={"Authorization": "Bearer test-only-not-valid"})
                with pytest.raises(urllib.error.HTTPError) as caught:
                    opener.open(message, timeout=5)
                assert caught.value.code == 503
                assert json.loads(caught.value.read())["status"] == "READ_BACKEND_NOT_CONFIGURED"
        with pytest.raises(urllib.error.HTTPError) as caught:
            opener.open(urllib.request.Request(base + routes[0], method="POST"), timeout=5)
        assert caught.value.code == 405
        probe = docker("run", "--rm", "--network", "container:" + container, "--read-only", "--cap-drop", "ALL",
                   "--security-opt", "no-new-privileges", built_image(service), "--healthcheck", check=False)
        assert probe.returncode == 0
        offline = docker("run", "--rm", "--network", "none", "--read-only", "--cap-drop", "ALL",
                 "--security-opt", "no-new-privileges", built_image(service), "--healthcheck", check=False)
        assert offline.returncode == 1
        changes = docker("diff", container).stdout.strip()
        assert not changes
    finally:
        docker("rm", "--force", container)


@pytest.mark.skipif(os.environ.get("UMBRELLA_IMAGE_TESTS") != "1", reason="Explicit local container integration run required")
def test_built_snapshotter_reports_failure_and_writes_no_artifacts():
    container = docker("create", "--network", "none", "--read-only", "--cap-drop", "ALL", "--security-opt",
        "no-new-privileges", built_image("snapshotter")).stdout.strip()
    try:
        result = docker("start", "--attach", container, check=False)
        state = json.loads(docker("inspect", container).stdout)[0]["State"]
        assert state["ExitCode"] == 1 and not state["Running"]
        assert result.stdout == ""
        body = json.loads(result.stderr)
        assert body["status"] == "NOT_IMPLEMENTED"
        assert body["executionPerformed"] is body["signed"] is False
        assert body["correlationId"] == body["causationId"]
        assert body["auditDelivery"] == "LOCAL_STDERR_ONLY"
        assert not docker("diff", container).stdout.strip()
    finally:
        docker("rm", "--force", container)


@pytest.mark.skipif(os.environ.get("UMBRELLA_IMAGE_TESTS") != "1", reason="Explicit local container integration run required")
def test_hardened_api_preserves_application_and_package_inventory(tmp_path):
    previous = json.loads((ROOT / "docs/omega-gap-matrix/UMBRELLA_READ_API_BUILD_V3.json").read_text())["imageId"]

    def snapshot(image, name):
        container = docker("create", "--network", "none", image).stdout.strip()
        archive = tmp_path / (name + ".tar")
        try:
            docker("export", "--output", str(archive), container)
        finally:
            docker("rm", "--force", container)
        with tarfile.open(archive) as filesystem:
            members = {member.name.removeprefix("./"): member for member in filesystem.getmembers()}
            application = {}
            for path, member in members.items():
                if path == "app" or path.startswith("app/"):
                    digest = hashlib.sha256(filesystem.extractfile(member).read()).hexdigest() if member.isfile() else None
                    application[path] = (member.type, member.mode, member.uid, member.gid, member.linkname, digest)
            status = filesystem.extractfile(members["var/lib/dpkg/status"]).read().decode()
            records = [Parser().parsestr(record) for record in status.strip().split("\n\n")]
            packages = {record["Package"]: record["Version"] for record in records}
            assert len(records) == len(packages)
            assert application
            return application, packages, members.keys()

    original_app, original_packages, _ = snapshot(previous, "v3")
    hardened_app, hardened_packages, files = snapshot(built_image("api"), "hardened")
    assert hardened_app == original_app
    for package in ("libc6", "zlib1g", "libicu74"):
        assert hardened_packages[package] == original_packages[package]
    assert {"tar", "perl-base", "login", "passwd", "libsystemd0", "libudev1"}.isdisjoint(hardened_packages)
    assert {"bin/sh", "usr/bin/sh", "bin/bash", "usr/bin/bash", "usr/bin/tar", "usr/bin/perl", "usr/bin/passwd"}.isdisjoint(files)


@pytest.mark.skipif(os.environ.get("UMBRELLA_IMAGE_TESTS") != "1", reason="Explicit local container integration run required")
def test_api_delegated_reads_over_verified_tls(tmp_path):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Umbrella isolated test CA")])
    now = datetime.now(timezone.utc)
    ca = (x509.CertificateBuilder().subject_name(subject).issuer_name(subject).public_key(key.public_key())
          .serial_number(x509.random_serial_number()).not_valid_before(now - timedelta(minutes=1))
          .not_valid_after(now + timedelta(hours=1)).add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
          .sign(key, hashes.SHA256()))
    server_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    certificate = (x509.CertificateBuilder()
        .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "host.docker.internal")]))
        .issuer_name(subject).public_key(server_key.public_key()).serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=1)).not_valid_after(now + timedelta(hours=1))
        .add_extension(x509.SubjectAlternativeName([x509.DNSName("host.docker.internal")]), critical=False)
        .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False).sign(key, hashes.SHA256()))
    ca_path = tmp_path / "ca.pem"
    certificate_path = tmp_path / "server.pem"
    key_path = tmp_path / "server.key"
    ca_path.write_bytes(ca.public_bytes(serialization.Encoding.PEM))
    certificate_path.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
    key_path.write_bytes(server_key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    observed = []

    class Upstream(BaseHTTPRequestHandler):
        def do_GET(self):
            observed.append((self.path, dict(self.headers)))
            if self.headers.get("Authorization") != "Bearer isolated-fixture":
                status, payload = 403, b'{"error":"denied"}'
            elif self.path == "/api/v1/approvals/queue?limit=2":
                status, payload = 200, b'[{"amount":"10.5000","status":"Pending"}]'
            elif self.path == "/api/v1/ops/evidence/jobs/job-123":
                status, payload = 200, b'{"status":"pending","signed":false}'
            else:
                status, payload = 404, b'{"error":"unknown path"}'
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("0.0.0.0", 0), Upstream)
    server.daemon_threads = True
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.load_cert_chain(certificate_path, key_path)
    server.socket = tls.wrap_socket(server.socket, server_side=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        for trusted in (True, False):
            arguments = ["run", "--detach", "--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
                         "--publish", "127.0.0.1::8080", "--add-host", "host.docker.internal:host-gateway",
                         "--env", f"UMBRELLA_READ_API_URL=https://host.docker.internal:{server.server_port}"]
            if trusted:
                arguments.extend(["--mount", f"type=bind,source={ca_path},target=/test-ca.pem,readonly",
                                  "--env", "SSL_CERT_FILE=/test-ca.pem"])
            container = docker(*arguments, built_image("api")).stdout.strip()
            try:
                mapping = json.loads(docker("inspect", container).stdout)[0]["NetworkSettings"]["Ports"]["8080/tcp"][0]
                base = "http://127.0.0.1:" + mapping["HostPort"]
                deadline = time.monotonic() + 25
                while True:
                    try:
                        with opener.open(base + "/health/live", timeout=2) as response:
                            assert response.status == 200
                        break
                    except (urllib.error.URLError, TimeoutError, ConnectionError):
                        if time.monotonic() >= deadline:
                            raise
                headers = {"Authorization": "Bearer isolated-fixture", "X-Tenant-Id": "fixture-tenant",
                           "Cookie": "never-forward", "X-Internal-Token": "never-forward"}
                if trusted:
                    for route, expected in (("/api/approvals?limit=2", b'[{"amount":"10.5000","status":"Pending"}]'),
                                            ("/api/evidence/jobs/job-123", b'{"status":"pending","signed":false}')):
                        with opener.open(urllib.request.Request(base + route, headers=headers), timeout=20) as response:
                            assert response.status == 200 and response.read() == expected
                            assert response.headers["Cache-Control"] == "no-store"
                            assert response.headers["X-Correlation-ID"]
                    with pytest.raises(urllib.error.HTTPError) as caught:
                        opener.open(urllib.request.Request(base + "/api/approvals?limit=2", headers={"Authorization": "Bearer rejected-fixture"}), timeout=20)
                    assert caught.value.code == 403
                    for _, forwarded in observed:
                        assert "Cookie" not in forwarded and "X-Internal-Token" not in forwarded
                    assert observed[0][1]["X-Tenant-Id"] == "fixture-tenant"
                else:
                    before = len(observed)
                    with pytest.raises(urllib.error.HTTPError) as caught:
                        opener.open(urllib.request.Request(base + "/api/approvals?limit=2", headers=headers), timeout=20)
                    assert caught.value.code == 502
                    assert caught.value.headers["X-Audit-Delivery"] == "NOT_CONFIGURED"
                    assert len(observed) == before
            finally:
                docker("rm", "--force", container)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)