"""Invariant checks for rail adapter certification packs opened under
KORE-ZA-SAMOS-ISO20022-DLT-PROD-003.

Every pack in config/certification/adapters/ must stay fail-closed:
every check NOT_RUN or PENDING_EVIDENCE until real attested evidence is
filed, and an adapter may not be marked certified or enabled by
configuration alone.
"""

import glob
import json
import os

CERT_GLOB = os.path.join("config", "certification", "adapters", "*.certification.json")
MANIFEST_REL = os.path.join(
    "config", "payments", "manifests", "kore-za-samos-iso20022-dlt-prod-003.json"
)

_INFRA_KEY = {
    "eft-credit-za-v3": "eft",
    "samos-rtgs-za-v3": "samos",
    "sadc-rtgs-v3": "sadcRtgs",
    "payshap-za-v3": "payShap",
    "rtc-za-v3": "rtc",
}


def _root():
    d = os.path.dirname(os.path.abspath(__file__))
    while d != os.path.dirname(d):
        if os.path.isdir(os.path.join(d, "config")):
            return d
        d = os.path.dirname(d)
    return os.getcwd()


def _load(rel):
    with open(os.path.join(_root(), rel), encoding="utf-8") as fh:
        return json.load(fh)


def _cert_files():
    return sorted(
        os.path.relpath(p, _root()) for p in glob.glob(os.path.join(_root(), CERT_GLOB))
    )


def test_cert_packs_exist_for_manifest_adapters():
    files = {os.path.basename(p) for p in _cert_files()}
    manifest = _load(MANIFEST_REL)
    for key, cfg in manifest["southAfricaPaymentInfrastructure"].items():
        if "adapterId" in cfg:
            assert f"{cfg['adapterId']}.certification.json" in files, key


def test_cert_pack_identity_and_manifest_link():
    for rel in _cert_files():
        cert = _load(rel)
        manifest = _load(MANIFEST_REL)
        key = _INFRA_KEY.get(cert["adapterId"])
        if key is not None:
            assert (
                cert["adapterId"]
                == manifest["southAfricaPaymentInfrastructure"][key]["adapterId"]
            )
        elif cert["rail"] == "DLT":
            # DLT packs are gated by the manifest's dlt section, not
            # southAfricaPaymentInfrastructure.
            assert (
                cert["enablement"]["governingGate"]
                == "GATE-DLT-NETWORK-ALLOWLIST-FINALITY"
            ), rel
            entry = os.path.join(_root(), *cert["networkAllowlistEntry"].split("/"))
            assert os.path.isfile(entry), rel
        else:
            # Internal-system packs (e.g. KoreLedger) must reference a
            # system the manifest declares under paymentNetworks.internal.
            assert cert["rail"] == "INTERNAL", cert["adapterId"]
            assert (
                cert["internalSystem"] in manifest["paymentNetworks"]["internal"]
            ), rel
        assert cert["country"] == "ZA"
        assert cert["environment"] == "PRODUCTION"
        assert cert["governingManifest"] == MANIFEST_REL.replace(os.sep, "/")


def test_cert_pack_not_certified_and_disabled():
    for rel in _cert_files():
        cert = _load(rel)
        assert cert["certified"] is False, rel
        assert cert["certifiedBy"] is None, rel
        assert cert["enablement"]["adapterEnabled"] is False, rel
        assert cert["enablement"]["productionAuthorizationRequired"] is True, rel


def test_all_manifest_requirements_tracked_pending():
    manifest = _load(MANIFEST_REL)
    for rel in _cert_files():
        cert = _load(rel)
        key = _INFRA_KEY.get(cert["adapterId"])
        if key is not None:
            required = manifest["southAfricaPaymentInfrastructure"][key]["requirements"]
            assert set(cert["manifestRequirements"]) == set(required), rel
        for req, slot in cert["manifestRequirements"].items():
            assert slot["status"] in ("PENDING_EVIDENCE", "EVIDENCED"), (rel, req)
            if slot["status"] == "EVIDENCED":
                assert slot["evidence"], (rel, req)
                for ref in slot["evidence"]:
                    path = ref.split("#")[0].strip()
                    assert os.path.isfile(os.path.join(_root(), *path.split("/"))), (
                        rel,
                        req,
                        ref,
                    )


def test_referenced_applications_exist_not_submitted():
    for rel in _cert_files():
        cert = _load(rel)
        for req, slot in cert["manifestRequirements"].items():
            app = slot.get("application")
            if not app:
                continue
            doc = os.path.join(_root(), *app["document"].split("/"))
            assert os.path.isfile(doc), (rel, req)
            assert app["state"] == "PREPARED_NOT_SUBMITTED", (rel, req)
            assert app["submittedAt"] is None, (rel, req)


def test_no_check_run_without_evidence():
    for rel in _cert_files():
        for check, slot in _load(rel)["checks"].items():
            assert slot["status"] != "PASSED", (rel, check)
            if slot["status"] in ("EVIDENCED", "FAILED"):
                assert slot["evidence"], (rel, check)
                for ref in slot["evidence"]:
                    path = ref.split("#")[0].strip()
                    assert os.path.isfile(os.path.join(_root(), *path.split("/"))), (
                        rel,
                        check,
                        ref,
                    )


def test_iso20022_gate_pending():
    for rel in _cert_files():
        iso = _load(rel)["iso20022Certification"]
        assert iso["gateId"] in (
            "GATE-PER-RAIL-ISO20022-CERTIFICATION",
            "GATE-DLT-NETWORK-ALLOWLIST-FINALITY",
            "GATE-IDEMPOTENCY-DOUBLE-ENTRY",
        ), rel
        assert iso["status"] in ("PENDING_EVIDENCE", "PENDING_TEST"), rel


def test_dlt_allowlist_entry_covers_required_fields():
    required = _load(MANIFEST_REL)["dlt"]["requiredPerNetwork"]
    for rel in _cert_files():
        cert = _load(rel)
        if cert["rail"] != "DLT":
            continue
        entry_rel = os.path.join(*cert["networkAllowlistEntry"].split("/"))
        entry = _load(entry_rel)["allowlistEntry"]
        for field in required:
            assert field in entry, (rel, field)
        assert cert["safetyInvariants"]["writesEnabled"] is False, rel
        assert cert["safetyInvariants"]["silentCrossChainFallback"] is False, rel


def test_safety_invariants_zero_variance():
    for rel in _cert_files():
        inv = _load(rel)["safetyInvariants"]
        assert inv["unexplainedMonetaryVarianceTolerance"] == 0, rel
        assert inv["duplicateEconomicPaymentsTolerance"] == 0, rel
        assert inv["unknownOutcome"] == "RECONCILING_NO_BLIND_RETRY", rel
        assert inv["secretsInEvidencePackProhibited"] is True, rel


def test_no_secrets_in_cert_packs():
    for rel in _cert_files():
        raw = open(os.path.join(_root(), rel), encoding="utf-8").read().lower()
        for needle in (
            "privatekey",
            "private_key",
            "-----begin",
            'api_key":',
            'password":',
            'secret":',
        ):
            assert needle not in raw, (rel, needle)
