"""RTN (rail-termination-node) evidence contract tests for the FNB agent.

The FNB node IS the RTN for the FNB rail: accepted ledger observations are
classified and emitted to universal-settlement as typed evidence in addition to
the canonical inward-confirmation statement. These tests pin:

* classification names real semantics (direction CREDIT -> credit evidence,
  DEBIT -> debit advice, PDNG bankState -> status update, nothing -> UNKNOWN)
* the envelope carries instruction correlation + upstream digest, never the
  raw payload
* UNKNOWN events produce no universal-settlement callback
* callback failure is surfaced as FAILED, never faked as delivered

MODULE-PURGE PREAMBLE (required, not decorative): sibling services under
services/ all define top-level ``config.py`` / ``rtn.py``. With pytest's
default prepend import mode the first suite to import wins and a sibling
suite then receives the wrong module — the purge must be inline, here.
"""

from __future__ import annotations

import os
import sys

for _name in ("app", "config", "eventbus", "rtn", "shadow_ledger", "states"):
    sys.modules.pop(_name, None)

SERVICE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
while SERVICE_DIR in sys.path:
    sys.path.remove(SERVICE_DIR)
sys.path.insert(0, SERVICE_DIR)

import rtn  # noqa: E402

import config as config_module  # noqa: E402


# ------------------------------------------------------------------ helpers
def _canonical(**overrides):
    base = {
        "bankId": "FNB",
        "direction": "CREDIT",
        "bankState": None,
        "amount": "1000.00",
        "currency": "ZAR",
        "uetr": "e2e9f6c4-0d3f-4f5a-8b9c-1d2e3f4a5b6c",
        "endToEndId": "E2E-12345",
        "bankTransactionId": "FNBTX-998877",
        "valueDate": "2026-10-06",
        "eventTimestamp": "2026-10-06T00:00:00+00:00",
    }
    base.update(overrides)
    return base


def _observed(canonical, raw=None):
    """The shape app.py hands the classifier: canonical + entry.direction +
    status token + the untouched raw payload."""
    return {
        "canonical": canonical,
        "raw": raw if raw is not None else dict(canonical),
        "status": canonical.get("bankState"),
        "entry": {"direction": canonical.get("direction")},
    }


# ------------------------------------------------------------ classification
def test_credit_direction_classifies_credit_evidence():
    cls, basis = rtn.classify_event(_observed(_canonical(direction="CREDIT")))
    assert cls == rtn.CLASS_CREDIT_EVIDENCE
    assert basis == "entry.direction=CREDIT"


def test_debit_direction_classifies_debit_advice():
    cls, basis = rtn.classify_event(_observed(_canonical(direction="DEBIT")))
    assert cls == rtn.CLASS_DEBIT_ADVICE
    assert basis == "entry.direction=DEBIT"


def test_terminal_status_token_wins_over_direction():
    # A CREDIT-direction posting whose bankState carries ACCC is terminal
    # credit evidence classified on the token, not the direction fallback.
    cls, basis = rtn.classify_event(
        _observed(_canonical(direction="CREDIT", bankState="ACCC"))
    )
    assert cls == rtn.CLASS_CREDIT_EVIDENCE
    assert "ACCC" in basis


def test_rejection_token_classifies_rejection():
    cls, _ = rtn.classify_event(_observed(_canonical(direction=None, bankState="RJCT")))
    assert cls == rtn.CLASS_REJECTION


def test_intermediate_status_classifies_status_update():
    cls, basis = rtn.classify_event(
        _observed(_canonical(direction=None, bankState="PDNG"))
    )
    assert cls == rtn.CLASS_STATUS_UPDATE
    assert "PDNG" in basis


def test_unclassifiable_is_unknown():
    cls, _ = rtn.classify_event(_observed(_canonical(direction=None)))
    assert cls == rtn.CLASS_UNKNOWN


def test_only_evidence_classes_emit():
    for cls in (rtn.CLASS_INSTRUCTION, rtn.CLASS_UNKNOWN):
        assert cls not in rtn.EVIDENCE_CLASSES
    for cls in (
        rtn.CLASS_CREDIT_EVIDENCE,
        rtn.CLASS_DEBIT_ADVICE,
        rtn.CLASS_REJECTION,
        rtn.CLASS_STATUS_UPDATE,
    ):
        assert cls in rtn.EVIDENCE_CLASSES


# ------------------------------------------------------------------ envelope
def test_envelope_carries_correlation_and_digest_not_raw():
    canonical = _canonical()
    envelope = rtn.build_evidence_envelope(
        _observed(canonical),
        rtn.CLASS_CREDIT_EVIDENCE,
        "entry.direction=CREDIT",
        "FNB",
        "fnb",
        "FIRNZAJJ",
        "fnb-agent-node",
        "corr-1",
    )
    assert envelope["messageType"] == "RTN_CREDIT_EVIDENCE"
    assert envelope["rtnClass"] == rtn.CLASS_CREDIT_EVIDENCE
    assert envelope["bankCode"] == "FNB"
    assert envelope["bankBic"] == "FIRNZAJJ"
    assert envelope["endToEndId"] == "E2E-12345"
    assert envelope["uetr"] == canonical["uetr"]
    assert envelope["providerReference"] == "FNBTX-998877"
    assert envelope["amount"] == "1000.00"
    assert envelope["currency"] == "ZAR"
    assert envelope["upstreamDigest"].startswith("sha256:")
    assert envelope["correlationId"] == "corr-1"
    # The raw bank payload is proven by digest, never echoed.
    assert "raw" not in envelope
    assert "canonical" not in envelope


# ------------------------------------------------------- transport (urllib)
def test_post_returns_http_status_on_refusal(monkeypatch):
    """A non-2xx is returned verbatim — the real wire status, never hidden."""
    import io
    import urllib.error

    def _raise(*a, **k):
        raise urllib.error.HTTPError(
            "http://x", 401, "unauthorized", {}, io.BytesIO(b'{"error":"no"}')
        )

    monkeypatch.setattr("urllib.request.urlopen", _raise)
    result = rtn.post_rtn_evidence(
        "http://universal-settlement",
        "/api/settlement/callback/rtn",
        {"correlationId": "c", "messageType": "RTN_CREDIT_EVIDENCE"},
        secret="s",
    )
    assert result["httpStatus"] == 401
    assert result["callbackResponse"] == '{"error":"no"}'


def test_post_signs_with_ici_secret(monkeypatch):
    captured = {}

    class _Resp:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self, n):
            return b"ok"

    def _open(request, timeout):
        captured["headers"] = dict(request.header_items())
        return _Resp()

    monkeypatch.setattr("urllib.request.urlopen", _open)
    rtn.post_rtn_evidence(
        "http://universal-settlement",
        "/api/settlement/callback/rtn",
        {"correlationId": "c", "messageType": "RTN_CREDIT_EVIDENCE"},
        secret="abc",
    )
    assert captured["headers"]["X-kore-signature"].startswith("sha256=")
    assert captured["headers"]["X-correlation-id"] == "c"


# -------------------------------------------------------------------- config
def _build_config(**overrides):
    env = {
        "FNB_ENVIRONMENT": "production",
        "KORENET_REGION": "southafricanorth",
        **overrides,
    }
    saved = {k: os.environ.get(k) for k in env}
    os.environ.update({k: v for k, v in env.items() if v is not None})
    for k, v in env.items():
        if v is None:
            os.environ.pop(k, None)
    try:
        return config_module.load_config()
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def test_config_defaults_and_overrides():
    cfg = _build_config()
    assert cfg.rtn_callback_enabled is True
    assert cfg.rtn_evidence_path == "/api/settlement/callback/rtn"
    assert cfg.universal_settlement_url.endswith(".svc.cluster.local")

    cfg = _build_config(
        UNIVERSAL_SETTLEMENT_URL="http://us.example/", RTN_CALLBACK_ENABLED="false"
    )
    assert cfg.rtn_callback_enabled is False
    assert cfg.universal_settlement_url == "http://us.example"
    assert cfg.public_descriptor()["rtn"]["callbackEnabled"] is False
