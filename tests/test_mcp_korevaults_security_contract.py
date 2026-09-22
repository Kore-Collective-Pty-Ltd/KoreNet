from pathlib import Path

ROOT = Path(__file__).parents[1]
SOURCE = (ROOT / "Tools/mcp-korevaults-server/src/index.ts").read_text(encoding="utf-8")


def test_korevaults_reads_use_workload_identity_and_cached_tokens():
    security = (ROOT / "Tools/mcp-korevaults-server/src/security.ts").read_text(
        encoding="utf-8"
    )
    assert "credential.getToken(scope)" in security
    assert "expiresOnTimestamp" in security
    assert "KORENET_PROD_TOKEN" not in SOURCE
    assert "KORENET_API_TOKEN" not in SOURCE
    assert "JWT_BEARER" not in SOURCE
    assert "STATIC_BEARER" not in SOURCE


def test_korevaults_reads_require_mtls_and_fleet_lick_headers():
    assert "KORENET_CLIENT_CERT_FILE and KORENET_CLIENT_KEY_FILE are required" in SOURCE
    assert "X-Kore-LICK-Signature" in SOURCE
    assert "X-Kore-LICK-Timestamp" in SOURCE
    assert "X-Kore-LICK-Nonce" in SOURCE
    assert "`${timestamp}\\n${nonce}\\n${payload}`" in SOURCE
    assert "x-lick-sig" not in SOURCE


def test_korevaults_readiness_fails_closed_without_security_material():
    assert "readTlsMaterial();" in SOURCE
    assert "const sourceAllowed = SOURCE_ALLOWLIST.has(SOURCE_ID);" in SOURCE
    assert (
        "ready: Boolean(LICK_HMAC_KEY && mtls && eventBus && sourceAllowed)" in SOURCE
    )
    assert "readiness.ready ? 200 : 503" in SOURCE
    assert "(process.env['KORENET_SOURCE_ALLOWLIST'] ?? SERVICE_NAME)" in SOURCE
    assert "if (!SOURCE_ALLOWLIST.has(SOURCE_ID)) throw new Error(" in SOURCE


def test_korevaults_error_routing_never_silently_falls_back():
    assert "if (!serviceBusClient) return" not in SOURCE
    assert "Error routing unavailable: SERVICE_BUS_NAMESPACE_FQDN is required" in SOURCE
    assert "throw new Error(`Error routing publish failed" in SOURCE
