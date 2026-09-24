"""Regression cover for the NCD pack custody-certificate gate.

The portal's save/create path returned HTTP 500 "unknown external CSD
'DEPOSITORY'" because ``build_final_ncd_pack_pdfs`` called the fail-closed
custody guard with a document label instead of a CSD system name. These tests
pin the guard's contract so the same class of mistake fails in CI rather than in
the portal.
"""

from __future__ import annotations

import ast
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(
    0,
    os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "..", "services", "shared"
    ),
)

from custody_registration_guard import (  # noqa: E402
    CustodyRegistrationUnverifiedError,
    is_custody_registration_verified,
    require_verified_custody_registration,
)

INSTRUMENT = "XS1234567890"


@pytest.fixture(autouse=True)
def _clear_confirmations(monkeypatch):
    monkeypatch.delenv("KORE_CUSTODY_CONFIRMATIONS", raising=False)
    monkeypatch.delenv("KORE_CUSTODY_CONFIRMATIONS_FILE", raising=False)


def _confirm(monkeypatch, system, instrument, reference="CS-REF-1", source="ops"):
    import json

    monkeypatch.setenv(
        "KORE_CUSTODY_CONFIRMATIONS",
        json.dumps(
            {f"{system}:{instrument}": {"reference": reference, "source": source}}
        ),
    )


def test_document_label_is_not_a_csd():
    """The original defect: 'DEPOSITORY' is a section title, not a CSD."""
    with pytest.raises(
        CustodyRegistrationUnverifiedError, match="unknown external CSD"
    ):
        require_verified_custody_registration("DEPOSITORY", INSTRUMENT)

    assert is_custody_registration_verified("DEPOSITORY", INSTRUMENT) is False


@pytest.mark.parametrize("system", ["EUROCLEAR", "CLEARSTREAM", "DTC", "DTCC"])
def test_real_csds_are_accepted_as_system_names(system):
    """Valid systems fail on the missing confirmation, not on the name."""
    with pytest.raises(CustodyRegistrationUnverifiedError) as excinfo:
        require_verified_custody_registration(system, INSTRUMENT)
    assert "unknown external CSD" not in str(excinfo.value)
    assert "NOT verified" in str(excinfo.value)


def test_unverified_is_false_not_raising():
    """The gating path uses the non-raising variant so a pack can still build."""
    assert is_custody_registration_verified("CLEARSTREAM", INSTRUMENT) is False
    assert is_custody_registration_verified("EUROCLEAR", INSTRUMENT) is False


def test_verified_confirmation_unlocks_only_its_own_system(monkeypatch):
    _confirm(monkeypatch, "CLEARSTREAM", INSTRUMENT)
    assert is_custody_registration_verified("CLEARSTREAM", INSTRUMENT) is True
    assert is_custody_registration_verified("EUROCLEAR", INSTRUMENT) is False


def test_verified_confirmation_is_instrument_scoped(monkeypatch):
    _confirm(monkeypatch, "CLEARSTREAM", INSTRUMENT)
    assert is_custody_registration_verified("CLEARSTREAM", "XS9999999999") is False


@pytest.mark.parametrize(
    "entry",
    [
        {"reference": "", "source": "ops"},
        {"reference": "CS-REF-1", "source": ""},
        {"reference": "CS-REF-1"},
        {"source": "ops"},
        "not-a-dict",
    ],
)
def test_incomplete_confirmations_are_rejected(monkeypatch, entry):
    """A confirmation needs BOTH a reference and who confirmed it."""
    import json

    monkeypatch.setenv(
        "KORE_CUSTODY_CONFIRMATIONS",
        json.dumps({f"CLEARSTREAM:{INSTRUMENT}": entry}),
    )
    assert is_custody_registration_verified("CLEARSTREAM", INSTRUMENT) is False


def test_malformed_config_fails_closed(monkeypatch):
    monkeypatch.setenv("KORE_CUSTODY_CONFIRMATIONS", "{not json")
    assert is_custody_registration_verified("CLEARSTREAM", INSTRUMENT) is False


def test_portal_mounts_custody_confirmation_file_read_only():
    import yaml

    manifest = Path(__file__).resolve().parents[1] / "services/ncd-portal/k8s.yaml"
    resources = list(yaml.safe_load_all(manifest.read_text(encoding="utf-8")))
    workload = next(item for item in resources if item.get("kind") == "StatefulSet")
    pod = workload["spec"]["template"]["spec"]
    portal = next(item for item in pod["containers"] if item["name"] == "ncd-portal")
    environment = {item["name"]: item for item in portal["env"]}
    mount = next(
        item
        for item in portal["volumeMounts"]
        if item["name"] == "custody-confirmations"
    )
    volume = next(item for item in pod["volumes"] if item["name"] == mount["name"])
    assert mount["readOnly"] is True
    assert "subPath" not in mount
    assert volume["secret"]["secretName"] == "ncd-custody-confirmations"
    assert volume["secret"]["optional"] is True
    assert volume["secret"]["defaultMode"] == 0o440
    assert volume["secret"]["items"] == [
        {"key": "confirmations.json", "path": "confirmations.json"}
    ]
    assert (
        environment["KORE_CUSTODY_CONFIRMATIONS_FILE"]["value"]
        == mount["mountPath"] + "/confirmations.json"
    )
    assert all(
        mount["name"]
        not in {item["name"] for item in container.get("volumeMounts", [])}
        for container in pod["containers"]
        if container["name"] != "ncd-portal"
    )


@pytest.mark.parametrize(
    "feed_state", ["matching", "missing", "malformed", "wrong_isin", "wrong_reference"]
)
def test_creation_uses_confirmation_file(monkeypatch, tmp_path, feed_state):
    monkeypatch.syspath_prepend(
        str(Path(__file__).resolve().parents[1] / "services/ncd-portal")
    )
    from ncd_update_guard import (
        ProtectedAssetBoundaryViolation,
        validate_instrument_registration,
    )

    record = {
        "isin": "US5949181045",
        "cusip": "594918104",
        "cins": "",
        "include_euroclear": True,
        "amount": "1.00",
        "currency": "USD",
        "pof_euroclear_ref": "TEST-ONLY-REFERENCE",
        "pof_custody_ref": "TEST-CUSTODY",
        "pof_account_ref": "TEST-ACCOUNT",
        "deposit_ref": "TEST-DEPOSIT",
        "deposit_amount": "1.00",
        "deposit_currency": "USD",
        "deposit_status": "CONFIRMED",
    }
    path = tmp_path / "confirmations.json"
    monkeypatch.setenv("KORE_CUSTODY_CONFIRMATIONS_FILE", str(path))
    instrument = "OTHER-INSTRUMENT" if feed_state == "wrong_isin" else record["isin"]
    reference = (
        "TEST-WRONG-REFERENCE"
        if feed_state == "wrong_reference"
        else record["pof_euroclear_ref"]
    )
    contents = json.dumps(
        {f"EUROCLEAR:{instrument}": {"reference": reference, "source": "offline-test"}}
    )
    if feed_state != "missing":
        path.write_text(
            "{not json" if feed_state == "malformed" else contents, encoding="utf-8"
        )
    if feed_state == "matching":
        result = validate_instrument_registration(
            record, euroclear_verifier=require_verified_custody_registration
        )
        assert result["outcome"] == "ALLOW"
        path.write_text("{}", encoding="utf-8")
        assert is_custody_registration_verified("EUROCLEAR", record["isin"]) is False
    else:
        with pytest.raises(ProtectedAssetBoundaryViolation) as caught:
            validate_instrument_registration(
                record, euroclear_verifier=require_verified_custody_registration
            )
        assert (
            "euroclearReferenceMatches"
            in caught.value.validation_results["failedChecks"]
        )
        assert caught.value.validation_results["fundsEvidenceLinked"] is True


@pytest.mark.parametrize(
    "context, expected",
    [
        (
            {"callable": True, "puttable": True},
            "Immediately callable and puttable by Holder",
        ),
        ({"callable": True, "puttable": False}, "Immediately callable by Holder"),
        ({"callable": False, "puttable": True}, "Immediately puttable by Holder"),
        ({"immediate_put": True}, "Immediately puttable by Holder"),
        (
            {"puttable": False, "immediate_put": True},
            "No immediate holder call or put right recorded",
        ),
        ({}, "No immediate holder call or put right recorded"),
        (
            {"callable": "false", "puttable": "true"},
            "No immediate holder call or put right recorded",
        ),
    ],
)
def test_holder_option_terms_preserve_each_recorded_right(
    monkeypatch, context, expected
):
    monkeypatch.syspath_prepend(
        os.path.join(os.path.dirname(__file__), "..", "services", "ncd-portal")
    )
    from ncd_final_pack_pdf import _holder_option_terms

    assert _holder_option_terms(context) == expected


def test_pdf_context_passes_both_recorded_holder_rights():
    app_path = Path(__file__).resolve().parents[1] / "services/ncd-portal/app.py"
    tree = ast.parse(app_path.read_text(encoding="utf-8-sig"))
    context = next(
        node.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == "_pack_ctx"
            for target in node.targets
        )
    )
    fields = dict(zip((key.value for key in context.keys), context.values))
    assert fields["callable"].id == "callable_by_holder"
    assert fields["puttable"].id == "puttable_by_holder"


@pytest.mark.parametrize(
    "callable_right, puttable_right, expected",
    [
        (True, True, "Immediately callable and puttable by Holder"),
        (True, False, "Immediately callable by Holder"),
        (False, True, "Immediately puttable by Holder"),
        (False, False, "No immediate holder call or put right recorded"),
    ],
)
def test_long_form_pdf_preserves_holder_rights(
    monkeypatch, tmp_path, callable_right, puttable_right, expected
):
    monkeypatch.syspath_prepend(
        os.path.join(os.path.dirname(__file__), "..", "services", "ncd-portal")
    )
    import ncd_final_pack_pdf as pack
    from pypdf import PdfReader

    class LongFormRendered(Exception):
        pass

    rendered = tmp_path / "test-only-long-form.pdf"
    writer = pack._write_pdf

    def write_long_form_only(path, elements):
        writer(str(rendered), elements)
        raise LongFormRendered

    monkeypatch.setattr(pack, "_write_pdf", write_long_form_only)
    monkeypatch.setattr(pack, "_issuer_page_header", lambda *args: [])
    monkeypatch.setattr(pack, "_signatories", lambda *args: [])
    monkeypatch.setattr(pack, "_korenation_footer", lambda *args: [])
    context = dict.fromkeys(
        (
            "ts",
            "bank_name",
            "swift_code",
            "ncd_id",
            "isin",
            "cusip",
            "uetr",
            "kore_id_ref",
            "instrument_kore_id",
            "issue_date",
            "maturity_date",
            "escrow_id",
        ),
        "TEST-ONLY",
    )
    context.update(
        output_dir=str(tmp_path),
        now=datetime(2026, 1, 1, tzinfo=timezone.utc),
        manifest={"documents": []},
        currency="ZAR",
        amount="1.00",
        coupon_rate="0",
        period_years=1,
        instrument_type="NCD",
        instrument_short_label="NCD",
        instrument_type_label="Test NCD",
        instrument_display_label="Test NCD",
        instrument_id_label="Test ID",
        callable=callable_right,
        puttable=puttable_right,
        immediate_put=not puttable_right,
    )
    with pytest.raises(LongFormRendered):
        pack.build_final_ncd_pack_pdfs(context)
    text = " ".join(
        " ".join(page.extract_text().split()) for page in PdfReader(rendered).pages
    )
    assert expected in text
    if not (callable_right and puttable_right):
        assert "Immediately callable and puttable" not in text
