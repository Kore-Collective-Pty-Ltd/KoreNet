# KoreNet runbook-executor mTLS bootstrap (auto-imported at interpreter startup
# when this directory is on PYTHONPATH).
#
# When KORENET_CLIENT_CERT_FILE / KORENET_CLIENT_KEY_FILE point at a readable
# client certificate + key, patch the default TLS context factory so every
# stdlib HTTPS client (urllib, http.client) presents the SuperAdmin Universal
# client certificate during the handshake. This satisfies the zero-trust
# auth-tls-verify-client mTLS enforced by the KoreNet api.korenet.cloud ingress
# without baking key material into the image or touching each call site.
import os
import ssl

_CERT = os.getenv("KORENET_CLIENT_CERT_FILE") or os.getenv("KORENET_MTLS_CLIENT_CERT_FILE")
_KEY = os.getenv("KORENET_CLIENT_KEY_FILE") or os.getenv("KORENET_MTLS_CLIENT_KEY_FILE")

if _CERT and _KEY and os.path.exists(_CERT) and os.path.exists(_KEY):
    _orig_create_default_context = ssl.create_default_context

    def _mtls_create_default_context(*args, **kwargs):  # type: ignore[no-untyped-def]
        ctx = _orig_create_default_context(*args, **kwargs)
        try:
            ctx.load_cert_chain(certfile=_CERT, keyfile=_KEY)
        except Exception:
            # Never break TLS setup if the cert can't be loaded; calls that
            # require mTLS will surface the server-side 400 instead.
            pass
        return ctx

    ssl.create_default_context = _mtls_create_default_context  # type: ignore[assignment]
    # urllib/http.client use this when no explicit context is supplied.
    ssl._create_default_https_context = _mtls_create_default_context  # type: ignore[attr-defined]

    # The `requests` library (urllib3) does NOT use ssl.create_default_context for
    # client certs, so patch Session.request to default `cert` to the SuperAdmin
    # Universal client identity when the caller did not supply one. Covers every
    # requests-based caller (BankBridge api_post, rail dispatchers, etc.).
    try:
        import requests  # type: ignore

        _orig_session_request = requests.Session.request

        def _mtls_session_request(self, method, url, **kwargs):  # type: ignore[no-untyped-def]
            if kwargs.get("cert") is None and str(url).lower().startswith("https://"):
                kwargs["cert"] = (_CERT, _KEY)
            return _orig_session_request(self, method, url, **kwargs)

        requests.Session.request = _mtls_session_request  # type: ignore[assignment]
    except Exception:
        # requests not installed or patch failed — urllib path still covered above.
        pass

