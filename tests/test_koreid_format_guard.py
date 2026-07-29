<<<<<<< HEAD
"""
KoreID canonical-format guard (fail-closed enforcement).

The KoreID Display Number specification defines the SINGLE non-negotiable form:

    <S1>/<S2>-<S3>-<S4>-<S5>-<S6>
    DDMMYYTT/PPTNNNNN-CCCK-AAAA-BBBB-PPPPTCCCCRRR

Every official generation path MUST emit an id that is not only structurally
valid but also passes the S3 XOR checksum (i.e. round-trips through
``verify_display_number``). Historically the class-based "single point"
services emitted checksum-invalid random-hex ids, which is how off-spec
KoreIDs leaked into the platform. This guard locks that door: if any official
generator regresses to random/opaque segments, these tests fail.

Scope: this guard exercises the *generators*. It deliberately does NOT scan
historical output artifacts (audit records are immutable and out of scope).
"""

import asyncio
import importlib.util
from pathlib import Path

# Load the canonical generator module directly by path. The ``symbolic``
# package __init__ pulls optional blockchain deps (base58, BLAKE3, …) that may
# be absent; the generator module itself is pure stdlib. This mirrors how
# korenet_infrastructure.sovereign.koreid_service loads it in production.
_GEN_PATH = (
    Path(__file__).resolve().parents[1]
    / "symbolic"
    / "core"
    / "koreid_display_service.py"
)
_spec = importlib.util.spec_from_file_location(
    "korenet_koreid_display_canonical_test", _GEN_PATH
)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)

KoreIdDisplayFormatService = _mod.KoreIdDisplayFormatService
build_display_number = _mod.build_display_number
generate_transaction_kore_id = _mod.generate_transaction_kore_id
generate_vault_kore_id = _mod.generate_vault_kore_id
parse_display_number = _mod.parse_display_number
verify_display_number = _mod.verify_display_number


def _run(coro):
    return asyncio.run(coro)


def test_pdf_reference_example_matches_structure():
    """The canonical example from the spec matches the required structure.

    Note the spec's illustrative example uses ``061925`` whose middle pair (19)
    is not a real calendar month, so it is structurally valid but not a live
    date — we assert the segment layout only, not date validity.
    """
    example = "061925a1/b231f4e5-3487-0a1b-03e8-001540009abc"
    svc = KoreIdDisplayFormatService()
    assert svc.DISPLAY_REGEX.match(
        example
    ), "spec example must match the display structure"
    # S1..S6 segment definitions are authoritative: 8+8+4+4+4+12 = 40 hex.
    assert len(example.replace("/", "").replace("-", "")) == 40


def test_canonical_generator_roundtrips_and_checksum_holds():
    display = build_display_number(
        current_id_type="05",
        parent_id_type="05",
        parent_treasury="5",
        parent_network="40001",
        currency_iso_numeric=840,
        current_network="0a1b03e8",
        current_treasury="5",
        parent_monthly_seq=1,
        current_monthly_seq=1,
        nonce="abc",
    )
    assert verify_display_number(display) is True
    # Deterministic when nonce is pinned.
    again = build_display_number(
        current_id_type="05",
        parent_id_type="05",
        parent_treasury="5",
        parent_network="40001",
        currency_iso_numeric=840,
        current_network="0a1b03e8",
        current_treasury="5",
        parent_monthly_seq=1,
        current_monthly_seq=1,
        nonce="abc",
    )
    assert display == again


def test_tamper_breaks_checksum():
    display = build_display_number(
        current_id_type="05",
        parent_id_type="05",
        parent_treasury="5",
        parent_network="40001",
        currency_iso_numeric=840,
        current_network="0a1b03e8",
        current_treasury="5",
        parent_monthly_seq=1,
        current_monthly_seq=1,
        nonce="abc",
    )
    # Flip a nibble in S2 -> checksum must no longer verify.
    head, rest = display.split("/", 1)
    s2, tail = rest.split("-", 1)
    flipped = ("0" if s2[0] != "0" else "1") + s2[1:]
    assert verify_display_number(f"{head}/{flipped}-{tail}") is False


def test_official_class_generator_is_checksum_valid():
    """The legacy 'single point' generator must now be spec-compliant (not random hex)."""
    svc = KoreIdDisplayFormatService()
    for component in ("vault", "transaction", "identity", "system", None):
        pair = _run(svc.generate_kore_id_async(context="guard", component=component))
        assert pair.is_valid is True, f"{component}: pair reported invalid"
        assert verify_display_number(
            pair.display_format
        ), f"{component}: {pair.display_format} fails XOR checksum"
        # It must be lineage-bearing, not opaque: parseable into components.
        parsed = parse_display_number(pair.display_format)
        assert parsed["current_network"] == "0a1b03e8"
        assert parsed["current_treasury"] == "5"


def test_convenience_wrappers_are_checksum_valid():
    for gen in (generate_vault_kore_id, generate_transaction_kore_id):
        kore_id = _run(gen())
        assert verify_display_number(
            kore_id
        ), f"{gen.__name__} emitted off-spec id {kore_id}"


def test_legacy_kore_txn_form_is_rejected():
    """The old 'KORE-TXN-...' variant must NOT validate as a KoreID."""
    for bad in (
        "KORE-TXN-20251129-6206E034",
        "KORE-TXN-ABCDEFGH-ABCD",
        "KORE-20251226-5F8AB417ABCD",
    ):
        assert verify_display_number(bad) is False
=======
"""
KoreID canonical-format guard (fail-closed enforcement).

The KoreID Display Number specification defines the SINGLE non-negotiable form:

    <S1>/<S2>-<S3>-<S4>-<S5>-<S6>
    DDMMYYTT/PPTNNNNN-CCCK-AAAA-BBBB-PPPPTCCCCRRR

Every official generation path MUST emit an id that is not only structurally
valid but also passes the S3 XOR checksum (i.e. round-trips through
``verify_display_number``). Historically the class-based "single point"
services emitted checksum-invalid random-hex ids, which is how off-spec
KoreIDs leaked into the platform. This guard locks that door: if any official
generator regresses to random/opaque segments, these tests fail.

Scope: this guard exercises the *generators*. It deliberately does NOT scan
historical output artifacts (audit records are immutable and out of scope).
"""

import asyncio
import importlib.util
from pathlib import Path

# Load the canonical generator module directly by path. The ``symbolic``
# package __init__ pulls optional blockchain deps (base58, BLAKE3, …) that may
# be absent; the generator module itself is pure stdlib. This mirrors how
# korenet_infrastructure.sovereign.koreid_service loads it in production.
_GEN_PATH = (
    Path(__file__).resolve().parents[1]
    / "symbolic"
    / "core"
    / "koreid_display_service.py"
)
_spec = importlib.util.spec_from_file_location(
    "korenet_koreid_display_canonical_test", _GEN_PATH
)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)

KoreIdDisplayFormatService = _mod.KoreIdDisplayFormatService
build_display_number = _mod.build_display_number
generate_transaction_kore_id = _mod.generate_transaction_kore_id
generate_vault_kore_id = _mod.generate_vault_kore_id
parse_display_number = _mod.parse_display_number
verify_display_number = _mod.verify_display_number


def _run(coro):
    return asyncio.run(coro)


def test_pdf_reference_example_matches_structure():
    """The canonical example from the spec matches the required structure.

    Note the spec's illustrative example uses ``061925`` whose middle pair (19)
    is not a real calendar month, so it is structurally valid but not a live
    date — we assert the segment layout only, not date validity.
    """
    example = "061925a1/b231f4e5-3487-0a1b-03e8-001540009abc"
    svc = KoreIdDisplayFormatService()
    assert svc.DISPLAY_REGEX.match(
        example
    ), "spec example must match the display structure"
    # S1..S6 segment definitions are authoritative: 8+8+4+4+4+12 = 40 hex.
    assert len(example.replace("/", "").replace("-", "")) == 40


def test_canonical_generator_roundtrips_and_checksum_holds():
    display = build_display_number(
        current_id_type="05",
        parent_id_type="05",
        parent_treasury="5",
        parent_network="40001",
        currency_iso_numeric=840,
        current_network="0a1b03e8",
        current_treasury="5",
        parent_monthly_seq=1,
        current_monthly_seq=1,
        nonce="abc",
    )
    assert verify_display_number(display) is True
    # Deterministic when nonce is pinned.
    again = build_display_number(
        current_id_type="05",
        parent_id_type="05",
        parent_treasury="5",
        parent_network="40001",
        currency_iso_numeric=840,
        current_network="0a1b03e8",
        current_treasury="5",
        parent_monthly_seq=1,
        current_monthly_seq=1,
        nonce="abc",
    )
    assert display == again


def test_tamper_breaks_checksum():
    display = build_display_number(
        current_id_type="05",
        parent_id_type="05",
        parent_treasury="5",
        parent_network="40001",
        currency_iso_numeric=840,
        current_network="0a1b03e8",
        current_treasury="5",
        parent_monthly_seq=1,
        current_monthly_seq=1,
        nonce="abc",
    )
    # Flip a nibble in S2 -> checksum must no longer verify.
    head, rest = display.split("/", 1)
    s2, tail = rest.split("-", 1)
    flipped = ("0" if s2[0] != "0" else "1") + s2[1:]
    assert verify_display_number(f"{head}/{flipped}-{tail}") is False


def test_official_class_generator_is_checksum_valid():
    """The legacy 'single point' generator must now be spec-compliant (not random hex)."""
    svc = KoreIdDisplayFormatService()
    for component in ("vault", "transaction", "identity", "system", None):
        pair = _run(svc.generate_kore_id_async(context="guard", component=component))
        assert pair.is_valid is True, f"{component}: pair reported invalid"
        assert verify_display_number(
            pair.display_format
        ), f"{component}: {pair.display_format} fails XOR checksum"
        # It must be lineage-bearing, not opaque: parseable into components.
        parsed = parse_display_number(pair.display_format)
        assert parsed["current_network"] == "0a1b03e8"
        assert parsed["current_treasury"] == "5"


def test_convenience_wrappers_are_checksum_valid():
    for gen in (generate_vault_kore_id, generate_transaction_kore_id):
        kore_id = _run(gen())
        assert verify_display_number(
            kore_id
        ), f"{gen.__name__} emitted off-spec id {kore_id}"


def test_legacy_kore_txn_form_is_rejected():
    """The old 'KORE-TXN-...' variant must NOT validate as a KoreID."""
    for bad in (
        "KORE-TXN-20251129-6206E034",
        "KORE-TXN-ABCDEFGH-ABCD",
        "KORE-20251226-5F8AB417ABCD",
    ):
        assert verify_display_number(bad) is False
>>>>>>> origin/main
