"""Synthetic offline fixtures, not evidence of a deployed chain or bridge."""

import copy
import json

import pytest

from korenet_infrastructure.bridges.checkpoint_preparation import (
    _unique_object,
    main,
    prepare_amadeus_call,
    prepare_checkpoint,
    prepare_rpc_bundle,
)


@pytest.fixture
def evidence():
    observation = {
        "sourceId": "source-a",
        "chainId": "0x1e61",
        "genesisHash": "0x" + "a" * 64,
        "syncing": False,
        "headNumber": "0x78",
        "block": {
            "number": "0x64",
            "hash": "0x" + "b" * 64,
            "parentHash": "0x" + "c" * 64,
            "stateRoot": "0x" + "d" * 64,
        },
    }
    second = copy.deepcopy(observation)
    second["sourceId"] = "source-b"
    return {
        "correlationId": "b1860556-6b76-496f-9a62-fc9c51077af6",
        "causationId": "333eaaed-c1be-4613-9f27-b68e40775288",
        "timestampUtc": "2026-09-14T12:00:00Z",
        "expectedChainId": 7777,
        "expectedGenesisHash": observation["genesisHash"],
        "blockNumber": 100,
        "minimumDescendants": 20,
        "observations": [observation, second],
    }


def test_deterministic_preparation_without_claiming_verification(evidence):
    original = copy.deepcopy(evidence)
    result = prepare_checkpoint(evidence)
    assert result == prepare_checkpoint(evidence)
    assert evidence == original
    assert result["status"] == "UNSIGNED_UNPUBLISHED"
    assert result["verification"]["suppliedObservationsAgree"] is True
    assert all(
        value is False
        for name, value in result["verification"].items()
        if name != "suppliedObservationsAgree"
    )
    assert result["correlationId"] == evidence["correlationId"]


def test_checkpoint_identity_does_not_depend_on_capture_order(evidence):
    first = prepare_checkpoint(evidence)
    evidence["observations"].reverse()
    second = prepare_checkpoint(evidence)
    assert first["checkpointId"] == second["checkpointId"]
    assert first["sources"] == second["sources"]
    assert first["evidenceSha256"] != second["evidenceSha256"]


@pytest.mark.parametrize(
    "field,value",
    [
        ("chainId", "0x1"),
        ("genesisHash", "0x" + "e" * 64),
        ("syncing", True),
        ("syncing", {}),
        ("syncing", 0),
        ("headNumber", "0x77"),
        ("headNumber", "0x63"),
        ("headNumber", "0x078"),
        ("headNumber", 120),
        ("sourceId", "source-a"),
        ("sourceId", "https://user:secret@example.test"),
    ],
)
def test_rejects_bad_source_evidence(evidence, field, value):
    evidence["observations"][1][field] = value
    with pytest.raises(ValueError):
        prepare_checkpoint(evidence)


@pytest.mark.parametrize(
    "field,value",
    [
        ("number", "0x65"),
        ("hash", "0x" + "e" * 64),
        ("parentHash", "0x" + "e" * 64),
        ("stateRoot", "0x" + "e" * 64),
        ("hash", None),
        ("hash", "0x123"),
    ],
)
def test_rejects_conflicting_or_malformed_blocks(evidence, field, value):
    evidence["observations"][1]["block"][field] = value
    with pytest.raises(ValueError):
        prepare_checkpoint(evidence)


@pytest.mark.parametrize(
    "field,value",
    [
        ("expectedChainId", True),
        ("minimumDescendants", 0),
        ("minimumDescendants", 1.5),
        ("blockNumber", -1),
        ("timestampUtc", "2026-09-14T12:00:00"),
        ("timestampUtc", "2026-09-14T12:00:00+02:00"),
        ("correlationId", "invalid"),
        ("causationId", "invalid"),
    ],
)
def test_rejects_invalid_pins_and_metadata(evidence, field, value):
    evidence[field] = value
    with pytest.raises(ValueError):
        prepare_checkpoint(evidence)


def test_requires_multiple_observations(evidence):
    evidence["observations"].pop()
    with pytest.raises(ValueError, match="At least two"):
        prepare_checkpoint(evidence)


def test_missing_fields_fail_closed(evidence):
    del evidence["observations"][1]["genesisHash"]
    with pytest.raises(KeyError):
        prepare_checkpoint(evidence)


def test_duplicate_json_fields_fail_closed():
    with pytest.raises(ValueError, match="Duplicate JSON field"):
        json.loads('{"chainId":1,"chainId":7777}', object_pairs_hook=_unique_object)


def test_cli_uses_only_local_input(evidence, tmp_path, monkeypatch, capsys):
    path = tmp_path / "observations.json"
    path.write_text(json.dumps(evidence), encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["checkpoint_preparation", str(path)])
    main()
    result = json.loads(capsys.readouterr().out)
    assert result == prepare_checkpoint(evidence)


@pytest.fixture
def rpc_bundle(evidence):
    bundle = {key: value for key, value in evidence.items() if key != "observations"}
    bundle["captures"] = []
    for observation in evidence["observations"]:
        definitions = [
            ("chainId", "eth_chainId", [], observation["chainId"]),
            (
                "genesis",
                "eth_getBlockByNumber",
                ["0x0", False],
                {"number": "0x0", "hash": observation["genesisHash"]},
            ),
            ("syncing", "eth_syncing", [], False),
            ("head", "eth_blockNumber", [], observation["headNumber"]),
            ("block", "eth_getBlockByNumber", ["0x64", False], observation["block"]),
        ]
        exchanges = {}
        for request_id, (label, method, parameters, result) in enumerate(
            definitions, 1
        ):
            exchanges[label] = {
                "request": {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "method": method,
                    "params": parameters,
                },
                "response": {"jsonrpc": "2.0", "id": request_id, "result": result},
            }
        bundle["captures"].append(
            {"sourceId": observation["sourceId"], "exchanges": exchanges}
        )
    return bundle


def test_rpc_projection_matches_observations(evidence, rpc_bundle):
    original = copy.deepcopy(rpc_bundle)
    result = prepare_rpc_bundle(rpc_bundle)
    assert result["checkpointId"] == prepare_checkpoint(evidence)["checkpointId"]
    assert result["status"] == "UNSIGNED_UNPUBLISHED"
    assert result["verification"]["transportProvenanceVerified"] is False
    assert result["verification"]["consensusVerified"] is False
    assert result["verification"]["rpcExchangeStructureValidated"] is True
    assert rpc_bundle == original


@pytest.mark.parametrize(
    "side,field,value",
    [
        ("request", "method", "eth_sendRawTransaction"),
        ("request", "params", ["latest", False]),
        ("request", "params", ["0x64", 0]),
        ("request", "params", ["0x64", True]),
        ("request", "id", None),
        ("request", "id", True),
        ("request", "id", ""),
        ("response", "id", "5"),
        ("response", "id", 4),
        ("response", "jsonrpc", "1.0"),
        ("request", "jsonrpc", "1.0"),
        ("response", "result", None),
        ("response", "result", []),
        ("response", "error", {"code": -32000, "message": "unavailable"}),
        ("response", "error", None),
    ],
)
def test_rejects_invalid_rpc_exchanges(rpc_bundle, side, field, value):
    rpc_bundle["captures"][0]["exchanges"]["block"][side][field] = value
    with pytest.raises(ValueError):
        prepare_rpc_bundle(rpc_bundle)


def test_rpc_rejects_duplicate_request_ids(rpc_bundle):
    exchange = rpc_bundle["captures"][0]["exchanges"]["block"]
    exchange["request"]["id"] = exchange["response"]["id"] = 1
    with pytest.raises(ValueError, match="Duplicate RPC"):
        prepare_rpc_bundle(rpc_bundle)


def test_rpc_rejects_wrong_genesis_height(rpc_bundle):
    rpc_bundle["captures"][0]["exchanges"]["genesis"]["response"]["result"][
        "number"
    ] = "0x1"
    with pytest.raises(ValueError, match="Genesis response"):
        prepare_rpc_bundle(rpc_bundle)


@pytest.mark.parametrize("extra", [False, True])
def test_rpc_rejects_missing_or_extra_exchanges(rpc_bundle, extra):
    exchanges = rpc_bundle["captures"][0]["exchanges"]
    if extra:
        exchanges["unrequested"] = exchanges["head"]
    else:
        del exchanges["head"]
    with pytest.raises(ValueError, match="exactly"):
        prepare_rpc_bundle(rpc_bundle)


def test_rpc_requires_multiple_captures(rpc_bundle):
    rpc_bundle["captures"].pop()
    with pytest.raises(ValueError, match="At least two"):
        prepare_rpc_bundle(rpc_bundle)


def test_rpc_cli(rpc_bundle, tmp_path, monkeypatch, capsys):
    path = tmp_path / "rpc.json"
    path.write_text(json.dumps(rpc_bundle), encoding="utf-8")
    monkeypatch.setattr(
        "sys.argv", ["checkpoint_preparation", str(path), "--rpc-bundle"]
    )
    main()
    assert json.loads(capsys.readouterr().out) == prepare_rpc_bundle(rpc_bundle)


def test_amadeus_template_is_not_a_transaction(evidence, rpc_bundle):
    prepared = prepare_amadeus_call(evidence)
    template = prepared["amadeusCallTemplate"]
    assert template["transactionBuilt"] is False
    assert template["function"] == "submit"
    assert template["args"][0].split("|") == [
        "7777",
        "0x" + "a" * 64,
        "100",
        "0x" + "b" * 64,
        "0x" + "c" * 64,
        "0x" + "d" * 64,
        evidence["correlationId"],
        evidence["causationId"],
    ]
    assert prepared["status"] == "UNSIGNED_UNPUBLISHED"
    assert (
        prepare_amadeus_call(rpc_bundle, rpc_bundle=True)["amadeusCallTemplate"]
        == template
    )


def test_amadeus_encoding_revalidates_evidence(evidence):
    evidence["observations"][1]["block"]["hash"] = "0x" + "f" * 64
    with pytest.raises(ValueError, match="Conflicting"):
        prepare_amadeus_call(evidence)


@pytest.mark.parametrize("field", ["expectedChainId", "blockNumber"])
def test_amadeus_rejects_integer_overflow(evidence, field):
    evidence[field] = 2**64
    for observation in evidence["observations"]:
        if field == "expectedChainId":
            observation["chainId"] = hex(2**64)
        else:
            observation["block"]["number"] = hex(2**64)
            observation["headNumber"] = hex(2**64 + 20)
    with pytest.raises(ValueError, match="uint64"):
        prepare_amadeus_call(evidence)


def test_amadeus_cli(rpc_bundle, tmp_path, monkeypatch, capsys):
    path = tmp_path / "rpc.json"
    path.write_text(json.dumps(rpc_bundle), encoding="utf-8")
    monkeypatch.setattr(
        "sys.argv",
        ["checkpoint_preparation", str(path), "--rpc-bundle", "--amadeus-call"],
    )
    main()
    assert json.loads(capsys.readouterr().out) == prepare_amadeus_call(
        rpc_bundle, rpc_bundle=True
    )
