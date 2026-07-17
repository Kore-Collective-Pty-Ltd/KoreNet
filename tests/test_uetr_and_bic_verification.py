"""Unit tests for the mandatory UETR + BIC verification gates.

Covers:
  * korenet_infrastructure.uetr.canonical_uetr / new_uetr / is_uuid_v4
  * korenet_infrastructure.bic.verify_bic (ABOR blocklist, ISO 9362)
  * SWIFT connector fail-closed gate on initiate_payment
  * MT103 Block 3 {121:UETR} placement (gpi Tracker indexing)
"""

from __future__ import annotations

import re
import sys
import uuid
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from korenet_infrastructure.bic import (
    BICVerificationError,
    is_valid_bic_format,
    verify_bic,
)
from korenet_infrastructure.uetr import (
    UETR_CANONICAL_RE,
    canonical_uetr,
    is_canonical_uetr,
    is_uuid_v4,
    new_uetr,
)

# ── UETR canonical-form tests ─────────────────────────────────────────────


class TestCanonicalUETR:
    def test_new_uetr_is_canonical(self):
        for _ in range(100):
            u = new_uetr()
            assert UETR_CANONICAL_RE.match(u), f"non-canonical UETR: {u}"
            assert is_canonical_uetr(u)
            assert is_uuid_v4(u)
            assert len(u) == 36
            assert u == u.lower()

    def test_round_trip(self):
        u = new_uetr()
        assert canonical_uetr(u) == u

    def test_uppercase_input_normalized_to_lowercase(self):
        u = new_uetr()
        assert canonical_uetr(u.upper()) == u

    def test_hex32_input_normalized_to_canonical(self):
        u = new_uetr()
        compact = u.replace("-", "")
        assert canonical_uetr(compact) == u
        assert canonical_uetr(compact.upper()) == u

    def test_empty_string_raises(self):
        with pytest.raises(ValueError, match="required"):
            canonical_uetr("")
        with pytest.raises(ValueError, match="required"):
            canonical_uetr(None)  # type: ignore[arg-type]

    def test_garbage_string_raises(self):
        with pytest.raises(ValueError, match="not a valid UUID"):
            canonical_uetr("not-a-uuid")
        with pytest.raises(ValueError, match="not a valid UUID"):
            canonical_uetr("550e8400-e29b-41d4-a716-zzzzzzzzzzzz")

    def test_non_v4_uuid_raises(self):
        v1 = str(uuid.uuid1())
        with pytest.raises(ValueError, match="must be UUID v4"):
            canonical_uetr(v1)
        assert not is_uuid_v4(v1)

    def test_uppercase_hex_with_hyphens(self):
        u = new_uetr()
        assert canonical_uetr(u.upper()) == u

    def test_old_payroll_format_rejected(self):
        # Old _new_payroll_uetr emitted 40 hex chars (uuid.uuid4().hex + 4)
        bad = uuid.uuid4().hex + uuid.uuid4().hex[:4]
        assert len(bad) == 36
        # Looks like 32-hex + 4 extra chars; falls outside both canonical
        # and 32-hex paths so it raises.
        with pytest.raises(ValueError):
            canonical_uetr(bad)


# ── BIC verification (ABOR blocklist) tests ───────────────────────────────


class TestBICVerification:
    @pytest.mark.parametrize(
        "good",
        [
            "CITIUS33",
            "CITIUS33XXX",
            "SBZAZAJJ",  # Standard Bank ZA Johannesburg
            "CABLZAJJ",  # Capitec
            "CCEICMCX",  # Afriland First Bank Cameroon (verified replacement)
            "SBNMNANX",  # Standard Bank Namibia (verified replacement)
            "DEUTDEFF",  # Deutsche Bank Frankfurt
            "HSBCGB2L",  # HSBC London
            "BNPAFRPP",  # BNP Paribas Paris
        ],
    )
    def test_valid_bics_pass(self, good):
        assert verify_bic(good) == good
        assert is_valid_bic_format(good)

    @pytest.mark.parametrize(
        "bad_abor",
        [
            "BABORUGK",
            "ABNGABORERX",
            "BGFIABORERX",
            "CCEIABORCM",
            "SBNAABORNX",
            "abnGABORerx",  # mixed case still rejected
        ],
    )
    def test_abor_pattern_rejected(self, bad_abor):
        with pytest.raises(BICVerificationError, match="ABOR"):
            verify_bic(bad_abor)

    def test_empty_bic_rejected(self):
        with pytest.raises(BICVerificationError, match="required"):
            verify_bic("")

    def test_short_bic_rejected(self):
        with pytest.raises(BICVerificationError, match="ISO 9362"):
            verify_bic("CITI")

    def test_invalid_chars_rejected(self):
        with pytest.raises(BICVerificationError, match="ISO 9362"):
            verify_bic("CITI@@33")

    def test_invalid_country_code_rejected(self):
        # "ZZ" is not a valid ISO 3166-1 alpha-2 country.
        with pytest.raises(BICVerificationError, match="country code"):
            verify_bic("CITIZZ33")

    def test_test_bic_rejected_by_default(self):
        # Position 8 == '0' → SWIFT test/training BIC
        with pytest.raises(BICVerificationError, match="test/training"):
            verify_bic("CITIUS30")

    def test_test_bic_allowed_with_flag(self):
        assert verify_bic("CITIUS30", allow_test=True) == "CITIUS30"

    def test_blocklisted_exact(self):
        with pytest.raises(BICVerificationError):
            verify_bic("BABORUGK")


# ── SWIFT connector fail-closed gate ──────────────────────────────────────


class TestSWIFTConnectorGate:
    @pytest.fixture
    def connector(self):
        from korenet_infrastructure.banking_rails.base import (
            BankingRailType,
            PaymentRequest,
        )
        from korenet_infrastructure.swift.swift_connector import SWIFTConnector

        return SWIFTConnector(), PaymentRequest, BankingRailType

    def _make_request(self, PaymentRequest, BankingRailType, **overrides):
        params = dict(
            kore_id="KORE-TEST-001",
            uetr=str(uuid.uuid4()),
            rail_type=BankingRailType.SWIFT_MT103,
            sender_bic="SBZAZAJJ",
            sender_account="051001-12345",
            sender_name="Standard Bank Treasury",
            sender_bank="Standard Bank ZA",
            beneficiary_bic="CABLZAJJ",
            beneficiary_account="1051305969",
            beneficiary_name="Capiteus Pty Ltd",
            beneficiary_bank="Capitec Bank",
            amount=100.0,
            currency="ZAR",
            payment_reference="UNIT-TEST",
        )
        params.update(overrides)
        return PaymentRequest(**params)

    def test_canonical_uetr_passes(self, connector):
        conn, PaymentRequest, BankingRailType = connector
        req = self._make_request(PaymentRequest, BankingRailType)
        resp = conn.initiate_payment(req)
        assert resp.status.value != "REJECTED" or resp.error_code != "VALIDATION_ERROR"

    def test_uppercase_uetr_normalized_not_rejected(self, connector):
        conn, PaymentRequest, BankingRailType = connector
        u = str(uuid.uuid4())
        req = self._make_request(PaymentRequest, BankingRailType, uetr=u.upper())
        resp = conn.initiate_payment(req)
        assert resp.uetr == u  # normalized to lowercase

    def test_malformed_uetr_rejected(self, connector):
        conn, PaymentRequest, BankingRailType = connector
        req = self._make_request(
            PaymentRequest, BankingRailType, uetr="not-a-valid-uetr"
        )
        resp = conn.initiate_payment(req)
        assert resp.status.value == "REJECTED"
        assert resp.error_code == "VALIDATION_ERROR"

    def test_abor_sender_bic_rejected(self, connector):
        conn, PaymentRequest, BankingRailType = connector
        req = self._make_request(PaymentRequest, BankingRailType, sender_bic="BABORUGK")
        resp = conn.initiate_payment(req)
        assert resp.status.value == "REJECTED"
        assert resp.error_code == "BIC_VERIFICATION_ERROR"
        assert "ABOR" in resp.error_message

    def test_abor_beneficiary_bic_rejected(self, connector):
        conn, PaymentRequest, BankingRailType = connector
        req = self._make_request(
            PaymentRequest, BankingRailType, beneficiary_bic="BGFIABORERX"
        )
        resp = conn.initiate_payment(req)
        assert resp.status.value == "REJECTED"
        assert resp.error_code == "BIC_VERIFICATION_ERROR"


# ── MT103 Block 3 {121:UETR} placement ────────────────────────────────────


class TestMT103Block3:
    def test_uetr_appears_in_block_3_not_block_4(self):
        from korenet_infrastructure.banking_rails.base import (
            BankingRailType,
            PaymentRequest,
        )
        from korenet_infrastructure.swift.swift_connector import SWIFTConnector

        conn = SWIFTConnector()
        u = str(uuid.uuid4())
        req = PaymentRequest(
            kore_id="KORE-TEST-001",
            uetr=u,
            rail_type=BankingRailType.SWIFT_MT103,
            sender_bic="SBZAZAJJ",
            sender_account="051001-12345",
            sender_name="Standard Bank Treasury",
            sender_bank="Standard Bank ZA",
            beneficiary_bic="CABLZAJJ",
            beneficiary_account="1051305969",
            beneficiary_name="Capiteus Pty Ltd",
            beneficiary_bank="Capitec Bank",
            amount=100.0,
            currency="ZAR",
            payment_reference="UNIT-TEST",
        )
        resp = conn.initiate_payment(req)
        # Pull the generated MT103.
        msgs = [m for m in conn._messages if m.uetr == u]
        assert msgs, "no MT103 generated"
        body = msgs[0].content
        # The {121:<uetr>} tag must appear inside Block 3 (between "{3:"
        # and "{4:"). gpi Tracker only indexes UETRs sourced from Block 3.
        block3_to_block4 = body.split("{4:", 1)[0]
        assert "{3:" in block3_to_block4, "Block 3 missing"
        block3 = block3_to_block4.split("{3:", 1)[1]
        assert ("{121:" + u + "}") in block3, (
            f"UETR {{121:{u}}} not found in Block 3. gpi Tracker would not "
            f"index this message. Block 3 content:\n{block3}"
        )
        # And :121: must NOT appear in Block 4 (where it would be a no-op).
        block4 = body.split("{4:", 1)[1] if "{4:" in body else ""
        assert ":121:" not in block4, (
            f":121: found in Block 4 (invalid gpi placement); should only be "
            f"in Block 3. Block 4:\n{block4}"
        )


# ── CINS auto-generation and validation (ncd-portal) ──────────────────────


class TestCINSGeneration:
    @pytest.fixture
    def ncd_module(self, monkeypatch, tmp_path):
        # Redirect /data writes to tmp_path so the test doesn't need a PVC.
        ncd_dir = REPO / "services" / "ncd-portal"
        sys.path.insert(0, str(ncd_dir))
        monkeypatch.setenv("NCD_DATA_DIR", str(tmp_path))
        monkeypatch.setenv("NCD_PACKS_DIR", str(tmp_path / "packs"))
        monkeypatch.setenv("NCD_REGISTRY_FILE", str(tmp_path / "ncd_registry.json"))
        if "app" in sys.modules:
            del sys.modules["app"]
        import app as ncd_app  # type: ignore

        monkeypatch.setattr(ncd_app, "_load_registry", lambda: [])
        yield ncd_app
        sys.path.remove(str(ncd_dir))
        if "app" in sys.modules:
            del sys.modules["app"]

    def test_generate_cins_for_south_africa(self, ncd_module):
        c = ncd_module.generate_cins("ZA")
        assert len(c) == 9
        assert c[0] == "S"  # South Africa CINS letter
        assert ncd_module.validate_cins(c)

    def test_generate_cins_for_gb(self, ncd_module):
        c = ncd_module.generate_cins("GB")
        assert c[0] == "G"

    def test_generate_cins_accepts_letter_directly(self, ncd_module):
        c = ncd_module.generate_cins("S")
        assert c[0] == "S"

    def test_unknown_country_raises(self, ncd_module):
        with pytest.raises(ValueError, match="CINS country letter"):
            ncd_module.generate_cins("ZZ")

    def test_validate_cins_rejects_digit_first_char(self, ncd_module):
        assert not ncd_module.validate_cins("12345678" "9")  # leading digit
        assert not ncd_module.validate_cins("")
        assert not ncd_module.validate_cins("TOOSHORT")

    def test_validate_cusip_round_trip(self, ncd_module):
        c = ncd_module.generate_cusip("AAPL")
        assert len(c) == 9
        assert ncd_module.validate_cusip(c)


# ── Topology verification ABOR-pattern rejection ─────────────────────────


class TestTopologyVerificationABORGate:
    """Regression tests for the pattern-based BIC gate in
    `korenet_infrastructure.sovereign.topology_verification`.

    Earlier the engine used an explicit-list blocklist that drifted out of
    sync with `korenet_infrastructure.bic._ABOR_PATTERN`; this test class
    pins the contract that any ABOR-containing BIC FAILs compliance.
    """

    @pytest.fixture
    def engine(self):
        from korenet_infrastructure.sovereign.topology_verification import (
            TopologyVerificationEngine,
        )

        return TopologyVerificationEngine()

    @pytest.mark.parametrize(
        "bad_bic",
        [
            "ABNGABORERX",  # previously synthetic Access Bank Eritrea
            "BGFIABORERX",  # previously synthetic BGFIBank Eritrea
            "BABORUGK",
            "CCEIABORCM",
            "SBNAABORNX",
            "ABORERMMXXX",
        ],
    )
    def test_abor_pattern_bics_fail_compliance(self, engine, bad_bic):
        result = engine.verify_bank_compliance("test-bank", "test-region", bad_bic)
        assert result.status == "FAIL", (
            f"BIC {bad_bic} contains 'ABOR' and must FAIL compliance, "
            f"got status={result.status} details={result.details}"
        )
        assert "ABOR" in result.details

    @pytest.mark.parametrize(
        "bad_bic",
        [
            "MERCBORERZJ",  # non-ABOR placeholder caught by explicit blocklist
            "TESTXX00",
            "TESTXX01",
            "XXXXXX0X",
        ],
    )
    def test_non_abor_placeholders_fail_compliance(self, engine, bad_bic):
        """Non-ABOR placeholder BICs must FAIL via the explicit blocklist
        imported from korenet_infrastructure.bic._BLOCKLISTED_BICS."""
        result = engine.verify_bank_compliance("test-bank", "test-region", bad_bic)
        assert result.status == "FAIL", (
            f"BIC {bad_bic} is a known placeholder and must FAIL compliance, "
            f"got status={result.status} details={result.details}"
        )
        assert "placeholder" in result.details.lower()

    def test_valid_bic_passes_compliance(self, engine):
        result = engine.verify_bank_compliance("test-bank", "test-region", "CITIUS33")
        assert result.status == "PASS"
        assert "valid=YES" in result.details

    def test_abor_pattern_is_case_insensitive(self, engine):
        result = engine.verify_bank_compliance(
            "test-bank", "test-region", "abnGABORerx"
        )
        assert result.status == "FAIL"
