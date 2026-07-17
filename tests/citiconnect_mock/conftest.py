"""Pytest fixtures for the mock-CitiConnect end-to-end suite.

The parent ``tests/conftest.py`` installs an autouse fixture
(``mock_external_http``) that monkey-patches ``requests.post`` /
``requests.get`` so no real HTTP can leak out of the test suite. We
intentionally override that fixture here with a no-op so the end-to-end
test can talk to the in-process mock CitiConnect over real HTTPS / mTLS.

Client-cert presentation and CA trust are handled natively by
``CitibankConnector`` via the ``CITIBANK_MTLS_CLIENT_CERT_PATH`` /
``CITIBANK_MTLS_CLIENT_KEY_PATH`` / ``CITIBANK_TLS_CA_BUNDLE`` env vars
(see ``connect()`` and ``_tls_request_kwargs()``). No shim on
``requests`` is needed.
"""

from __future__ import annotations

from typing import Iterator

import pytest

from tests.mocks.citiconnect.certs import MockCertBundle, generate_mock_mtls_bundle
from tests.mocks.citiconnect.server import MockServerHandle, start_mock_server


@pytest.fixture(autouse=True)
def mock_external_http() -> Iterator[None]:
    """Override the parent autouse mock so real HTTPS to the mock works."""
    yield


@pytest.fixture(scope="session")
def mock_citiconnect_bundle(tmp_path_factory: pytest.TempPathFactory) -> MockCertBundle:
    out_dir = tmp_path_factory.mktemp("mock-citiconnect-certs")
    return generate_mock_mtls_bundle(out_dir)


@pytest.fixture(scope="session")
def mock_citiconnect_server(
    mock_citiconnect_bundle: MockCertBundle,
) -> Iterator[MockServerHandle]:
    handle = start_mock_server(mock_citiconnect_bundle)
    try:
        yield handle
    finally:
        handle.stop()


@pytest.fixture
def configured_citibank_env(
    monkeypatch: pytest.MonkeyPatch,
    mock_citiconnect_server: MockServerHandle,
) -> MockServerHandle:
    """Point the CitibankConnector at the mock + provide the required env.

    Includes the native mTLS material via the new
    ``CITIBANK_MTLS_CLIENT_CERT_PATH`` / ``CITIBANK_MTLS_CLIENT_KEY_PATH``
    / ``CITIBANK_TLS_CA_BUNDLE`` env vars so the connector presents the
    test client cert directly through ``requests`` without any test-side
    monkey-patching.
    """
    base = mock_citiconnect_server.base_url
    bundle = mock_citiconnect_server.bundle
    monkeypatch.setenv("CITIBANK_API_BASE_URL", f"{base}/api/v2")
    monkeypatch.setenv("CITIBANK_AUTH_URL", f"{base}/oauth2/token")
    monkeypatch.setenv("CITIBANK_CLIENT_ID", "mock-client-id")
    monkeypatch.setenv("CITIBANK_CLIENT_SECRET", "mock-client-secret")
    monkeypatch.setenv("CITIBANK_API_KEY", "mock-api-key")
    monkeypatch.setenv("CITIBANK_OPERATOR_APPROVAL_SECRET", "mock-approval-secret")
    monkeypatch.setenv(
        "CITIBANK_OPERATOR_APPROVAL_REQUIRED_SCOPE", "MOCK_CITICONNECT_E2E"
    )
    monkeypatch.setenv("KORE_LICK_HMAC_KEY", "mock-lick-hmac-key")
    monkeypatch.setenv("CITIBANK_MTLS_CLIENT_CERT_PATH", str(bundle.client_cert))
    monkeypatch.setenv("CITIBANK_MTLS_CLIENT_KEY_PATH", str(bundle.client_key))
    monkeypatch.setenv("CITIBANK_TLS_CA_BUNDLE", str(bundle.ca_cert))
    return mock_citiconnect_server
