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

_HEX2 = re.compile(r"^[0-9a-f]{2}$")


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
