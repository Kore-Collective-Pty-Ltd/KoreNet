from pathlib import Path


ROOT = Path(__file__).parents[1]
SOURCE = (ROOT / "Tools/mcp-korevaults-server/src/index.ts").read_text(
    encoding="utf-8"
)


def test_korevaults_reads_use_workload_identity_and_cached_tokens():
    assert "credential.getToken(KORENET_API_SCOPE)" in SOURCE
    assert "expiresOnTimestamp" in SOURCE
    assert "KORENET_PROD_TOKEN" not in SOURCE


def test_korevaults_reads_require_mtls_and_fleet_lick_headers():
    assert "KORENET_CLIENT_CERT_FILE and KORENET_CLIENT_KEY_FILE are required" in SOURCE
    assert "X-Kore-LICK-Signature" in SOURCE
    assert "X-Kore-LICK-Timestamp" in SOURCE
    assert "X-Kore-LICK-Nonce" in SOURCE
    assert "`${timestamp}\\n${nonce}\\n${payload}`" in SOURCE
    assert "x-lick-sig" not in SOURCE


def test_korevaults_readiness_fails_closed_without_security_material():
    assert "ready: Boolean(LICK_HMAC_KEY && mtls)" in SOURCE
    assert "readiness.ready ? 200 : 503" in SOURCE
    assert "KORENET_SOURCE_ALLOWLIST" not in SOURCE