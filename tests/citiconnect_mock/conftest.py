"""Pytest fixtures for the mock-CitiConnect end-to-end suite.

Two things to know:

1. The parent ``tests/conftest.py`` installs an autouse fixture
   (``mock_external_http``) that monkey-patches ``requests.post`` and
   ``requests.get`` so no real HTTP can leak out of the test suite. We
   intentionally override that fixture here with a no-op so the
   end-to-end test can talk to the in-process mock CitiConnect over
   real HTTPS / mTLS.

2. The production ``citibank_connector.py`` calls
   ``requests.post`` / ``requests.get`` directly without a ``cert=``
   kwarg, because client-cert plumbing belongs in deployment / network
   config, not in the connector. To exercise mTLS end-to-end without
   touching production code we install a *test-scoped* shim on
   ``requests.post`` / ``requests.get`` that injects ``cert=`` and
   ``verify=<our CA>`` for calls aimed at the mock server's base URL.
   The shim is removed at the end of the session.
"""

from __future__ import annotations

import os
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
def patched_requests_for_mock(
    monkeypatch: pytest.MonkeyPatch,
    mock_citiconnect_server: MockServerHandle,
) -> Iterator[MockServerHandle]:
    """Inject mTLS client-cert + custom CA on requests.post/get for the mock URL.

    The production connector calls ``requests.post`` / ``requests.get``
    directly; we wrap both at the ``korenet_infrastructure.banking_rails
    .citibank_connector`` import site so that calls aimed at the mock
    base URL get a client cert and the mock's CA, and calls to anything
    else fall through unchanged.
    """
    import requests as _requests

    base_url = mock_citiconnect_server.base_url
    bundle = mock_citiconnect_server.bundle
    client_cert = (str(bundle.client_cert), str(bundle.client_key))
    ca_path = str(bundle.ca_cert)

    real_post = _requests.post
    real_get = _requests.get

    def _is_mock_url(url: str) -> bool:
        return isinstance(url, str) and url.startswith(base_url)

    def post(url, *args, **kwargs):  # type: ignore[no-untyped-def]
        if _is_mock_url(url):
            kwargs.setdefault("cert", client_cert)
            kwargs["verify"] = ca_path
        return real_post(url, *args, **kwargs)

    def get(url, *args, **kwargs):  # type: ignore[no-untyped-def]
        if _is_mock_url(url):
            kwargs.setdefault("cert", client_cert)
            kwargs["verify"] = ca_path
        return real_get(url, *args, **kwargs)

    monkeypatch.setattr(_requests, "post", post)
    monkeypatch.setattr(_requests, "get", get)
    # Also patch the symbols the connector imports under ``_requests`` at
    # call-time. The connector does ``import requests as _requests``
    # inside each helper, so monkeypatching the module-level attribute
    # above is enough — both calls resolve to the same module.

    # Make REQUESTS_CA_BUNDLE explicit too, as a belt-and-braces hint
    # for any code that consults the env var rather than ``verify=``.
    monkeypatch.setenv("REQUESTS_CA_BUNDLE", ca_path)

    yield mock_citiconnect_server


@pytest.fixture
def configured_citibank_env(
    monkeypatch: pytest.MonkeyPatch,
    mock_citiconnect_server: MockServerHandle,
) -> MockServerHandle:
    """Point the CitibankConnector at the mock + provide the required env."""
    base = mock_citiconnect_server.base_url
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
    # Force the connector module to re-read env on next import — it caches
    # the URL at module load. We work around this at test-time by setting
    # the values on the connector instance directly (see the test).
    return mock_citiconnect_server
