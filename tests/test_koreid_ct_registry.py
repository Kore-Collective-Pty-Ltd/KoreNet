<<<<<<< HEAD
"""
KoreID CT id-type registry integrity guard.

config/koreid/id-type-registry.json is the SINGLE SOURCE OF TRUTH for the
canonical CT (current id-type) byte of the KoreID Display Number. This test
keeps it internally consistent so the .NET Common.Fabric KoreIdService
(GetIdTypeHex / CtHexToType / OperationPrefixMap) and the Python
symbolic/core/koreid_display_service.TYPE_CODES stay anchored to it.
"""

import json
import re
import pathlib

_REPO = pathlib.Path(__file__).resolve().parents[1]
_REGISTRY = _REPO / "config" / "koreid" / "id-type-registry.json"
_CURRENT_RECORDS = _REPO / "config" / "koreid" / "current-koreid-records.json"

_HEX2 = re.compile(r"^[0-9a-f]{2}$")
_DISPLAY = re.compile(
    r"^(\d{6})([0-9a-f]{2})/([0-9a-f]{8})-([0-9a-f]{4})-"
    r"([0-9a-f]{4})-([0-9a-f]{4})-([0-9a-f]{12})$"
)
_LEGACY_PAYMENT = re.compile(r"\bKORE-([A-Z0-9]+)-[A-F0-9]{12,32}\b")


def _load():
    return json.loads(_REGISTRY.read_text(encoding="utf-8"))


def test_registry_codes_are_unique_2hex_with_unique_names():
    reg = _load()
    all_codes = {}
    for section in ("entityTypes", "operationTypes"):
        for code, name in reg[section].items():
            if code.startswith("_"):
                continue
            assert _HEX2.match(code), f"CT code {code!r} is not 2 lowercase hex digits"
            assert code not in all_codes, f"code {code!r} defined twice"
            all_codes[code] = name
    names = list(all_codes.values())
    assert len(names) == len(
        set(names)
    ), "duplicate id-type/operation names in registry"


def test_entity_and_operation_ranges_do_not_collide():
    reg = _load()
    entity = {c for c in reg["entityTypes"] if not c.startswith("_")}
    ops = {c for c in reg["operationTypes"] if not c.startswith("_")}
    # Entity 0x00-0x0c, operations reserved 0x20-0x2f — never collide.
    assert all(
        0x00 <= int(c, 16) <= 0x0C for c in entity
    ), "entity code out of 0x00-0x0c"
    assert all(
        0x20 <= int(c, 16) <= 0x2F for c in ops
    ), "operation code out of 0x20-0x2f"
    assert not (entity & ops), "entity/operation code collision"


def test_operation_prefix_map_targets_are_defined_operations():
    reg = _load()
    ops = {c for c in reg["operationTypes"] if not c.startswith("_")}
    prefix_map = {
        k: v for k, v in reg["operationPrefixMap"].items() if not k.startswith("_")
    }
    for prefix, code in prefix_map.items():
        assert (
            code in ops
        ), f"operationPrefixMap[{prefix!r}] -> {code!r} not an operation"


def test_python_type_codes_are_wellformed_hex():
    """The Python entity TYPE_CODES must at least be valid 2-hex CT bytes.

    NOTE (known divergence, out of scope for the operation-class registry): the
    Python entity taxonomy (e.g. 04=certificate, 05=identity, 06=ledger) differs
    from the .NET GetIdTypeHex taxonomy mirrored in the registry (04=voucher,
    05=krpt, 07=entity). Reconciling the *entity* id-type codes across the two
    stacks is a separate governance decision (koreid_service issues sovereign
    identities as CT 05) and must not be force-resolved here. The registry is
    authoritative for the .NET path and for the NEW operation classes (13+)
    introduced by the money-path minter migration.
    """
    import importlib.util

    gen_path = _REPO / "symbolic" / "core" / "koreid_display_service.py"
    spec = importlib.util.spec_from_file_location("_koreid_gen_reg_test", gen_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    for name, code in mod.KoreIdDisplayFormatService.TYPE_CODES.items():
        assert _HEX2.match(code), f"TYPE_CODES[{name!r}]={code!r} is not 2 hex digits"


def test_current_legacy_records_have_valid_canonical_display_ids():
    registry = _load()
    records = json.loads(_CURRENT_RECORDS.read_text(encoding="utf-8"))["records"]
    valid_codes = {
        code
        for section in ("entityTypes", "operationTypes")
        for code in registry[section]
        if not code.startswith("_")
    }

    for legacy_id, record in records.items():
        match = _DISPLAY.fullmatch(record["canonicalDisplayId"])
        assert match, f"{legacy_id} has invalid canonical display ID"
        assert match.group(2) == record["canonicalTypeCode"]
        assert match.group(2) in valid_codes

        # The stored checksum is the last nibble of the S3 group.
        checksum_payload = (
            match.group(1)
            + match.group(2)
            + match.group(3)
            + match.group(4)[:3]
            + match.group(5)
            + match.group(6)
            + match.group(7)
        )
        expected = 0
        for nibble in checksum_payload:
            expected ^= int(nibble, 16)
        assert int(match.group(4)[3], 16) == expected


def test_current_treasury_transfer_legacy_prefixes_are_registered():
    registry = _load()
    prefix_map = {
        key
        for key in registry["operationPrefixMap"]
        if not key.startswith("_")
    }
    docs_root = _REPO / "docs" / "treasury_transfers"
    observed = set()
    for path in docs_root.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in {".json", ".txt", ".xml"}:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        observed.update(_LEGACY_PAYMENT.findall(text))

    assert observed, "no current treasury legacy KoreIDs found"
    assert observed <= prefix_map, (
        "unmapped current treasury KoreID prefixes: "
        + ", ".join(sorted(observed - prefix_map))
    )
=======
"""
KoreID CT id-type registry integrity guard.

config/koreid/id-type-registry.json is the SINGLE SOURCE OF TRUTH for the
canonical CT (current id-type) byte of the KoreID Display Number. This test
keeps it internally consistent so the .NET Common.Fabric KoreIdService
(GetIdTypeHex / CtHexToType / OperationPrefixMap) and the Python
symbolic/core/koreid_display_service.TYPE_CODES stay anchored to it.
"""

import json
import re
import pathlib

_REPO = pathlib.Path(__file__).resolve().parents[1]
_REGISTRY = _REPO / "config" / "koreid" / "id-type-registry.json"
_CURRENT_RECORDS = _REPO / "config" / "koreid" / "current-koreid-records.json"

_HEX2 = re.compile(r"^[0-9a-f]{2}$")
_DISPLAY = re.compile(
    r"^(\d{6})([0-9a-f]{2})/([0-9a-f]{8})-([0-9a-f]{4})-"
    r"([0-9a-f]{4})-([0-9a-f]{4})-([0-9a-f]{12})$"
)
_LEGACY_PAYMENT = re.compile(r"\bKORE-([A-Z0-9]+)-[A-F0-9]{12,32}\b")


def _load():
    return json.loads(_REGISTRY.read_text(encoding="utf-8"))


def test_registry_codes_are_unique_2hex_with_unique_names():
    reg = _load()
    all_codes = {}
    for section in ("entityTypes", "operationTypes"):
        for code, name in reg[section].items():
            if code.startswith("_"):
                continue
            assert _HEX2.match(code), f"CT code {code!r} is not 2 lowercase hex digits"
            assert code not in all_codes, f"code {code!r} defined twice"
            all_codes[code] = name
    names = list(all_codes.values())
    assert len(names) == len(
        set(names)
    ), "duplicate id-type/operation names in registry"


def test_entity_and_operation_ranges_do_not_collide():
    reg = _load()
    entity = {c for c in reg["entityTypes"] if not c.startswith("_")}
    ops = {c for c in reg["operationTypes"] if not c.startswith("_")}
    # Entity 0x00-0x0c, operations reserved 0x20-0x2f — never collide.
    assert all(
        0x00 <= int(c, 16) <= 0x0C for c in entity
    ), "entity code out of 0x00-0x0c"
    assert all(
        0x20 <= int(c, 16) <= 0x2F for c in ops
    ), "operation code out of 0x20-0x2f"
    assert not (entity & ops), "entity/operation code collision"


def test_operation_prefix_map_targets_are_defined_operations():
    reg = _load()
    ops = {c for c in reg["operationTypes"] if not c.startswith("_")}
    prefix_map = {
        k: v for k, v in reg["operationPrefixMap"].items() if not k.startswith("_")
    }
    for prefix, code in prefix_map.items():
        assert (
            code in ops
        ), f"operationPrefixMap[{prefix!r}] -> {code!r} not an operation"


def test_python_type_codes_are_wellformed_hex():
    """The Python entity TYPE_CODES must at least be valid 2-hex CT bytes.

    NOTE (known divergence, out of scope for the operation-class registry): the
    Python entity taxonomy (e.g. 04=certificate, 05=identity, 06=ledger) differs
    from the .NET GetIdTypeHex taxonomy mirrored in the registry (04=voucher,
    05=krpt, 07=entity). Reconciling the *entity* id-type codes across the two
    stacks is a separate governance decision (koreid_service issues sovereign
    identities as CT 05) and must not be force-resolved here. The registry is
    authoritative for the .NET path and for the NEW operation classes (13+)
    introduced by the money-path minter migration.
    """
    import importlib.util

    gen_path = _REPO / "symbolic" / "core" / "koreid_display_service.py"
    spec = importlib.util.spec_from_file_location("_koreid_gen_reg_test", gen_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    for name, code in mod.KoreIdDisplayFormatService.TYPE_CODES.items():
        assert _HEX2.match(code), f"TYPE_CODES[{name!r}]={code!r} is not 2 hex digits"


def test_current_legacy_records_have_valid_canonical_display_ids():
    registry = _load()
    records = json.loads(_CURRENT_RECORDS.read_text(encoding="utf-8"))["records"]
    valid_codes = {
        code
        for section in ("entityTypes", "operationTypes")
        for code in registry[section]
        if not code.startswith("_")
    }

    for legacy_id, record in records.items():
        match = _DISPLAY.fullmatch(record["canonicalDisplayId"])
        assert match, f"{legacy_id} has invalid canonical display ID"
        assert match.group(2) == record["canonicalTypeCode"]
        assert match.group(2) in valid_codes

        # The stored checksum is the last nibble of the S3 group.
        checksum_payload = (
            match.group(1)
            + match.group(2)
            + match.group(3)
            + match.group(4)[:3]
            + match.group(5)
            + match.group(6)
            + match.group(7)
        )
        expected = 0
        for nibble in checksum_payload:
            expected ^= int(nibble, 16)
        assert int(match.group(4)[3], 16) == expected


def test_current_treasury_transfer_legacy_prefixes_are_registered():
    registry = _load()
    prefix_map = {
        key
        for key in registry["operationPrefixMap"]
        if not key.startswith("_")
    }
    docs_root = _REPO / "docs" / "treasury_transfers"
    observed = set()
    for path in docs_root.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in {".json", ".txt", ".xml"}:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        observed.update(_LEGACY_PAYMENT.findall(text))

    assert observed, "no current treasury legacy KoreIDs found"
    assert observed <= prefix_map, (
        "unmapped current treasury KoreID prefixes: "
        + ", ".join(sorted(observed - prefix_map))
    )
>>>>>>> origin/main
