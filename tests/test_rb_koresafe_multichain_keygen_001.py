import importlib.util
import json
from pathlib import Path

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "rb_koresafe_multichain_keygen_001",
    Path(__file__).resolve().parents[1]
    / "Scripts"
    / "rb_koresafe_multichain_keygen_001.py",
)
kg = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(kg)

KEY_ONE = (1).to_bytes(32, "big")


def test_derives_published_vectors_for_private_key_one():
    addrs = kg.derive({"evm": KEY_ONE, "tron": KEY_ONE, "btc": KEY_ONE})
    assert addrs["ethereum"]["deposit"] == "0x7E5F4552091A69125d5DfCb7b8C2659029395Bdf"
    assert addrs["tron"]["deposit"] == "TMVQGm1qAQYVdetCeGRRkTWYYrLXuHK2HC"
    assert addrs["bitcoin"]["deposit"] == "bc1qw508d6qejxtdg4y5r3zarvary0c5xw7kv8f3t4"
    assert addrs["bitcoin"]["depositLegacy"] == "1BgGZ9tcN4rm9KBzDn7KprQz87SZ26SAMH"


def test_defaults_to_dry_run():
    assert kg.resolve_mode({}) is False
    assert (
        kg.resolve_mode(
            {
                "KORENET_RUNBOOK_PARAMETERS": json.dumps(
                    {"execute": True, "dryRun": True}
                ),
                "KORENET_CONFIRMATION_PHRASE": kg.CONFIRMATION_PHRASE,
            }
        )
        is False
    )


@pytest.mark.parametrize(
    "phrase",
    [
        None,
        "",
        "CONFIRM RUNBOOK EXECUTION: RB-ALLOC170-KEYGEN-001",
        "confirm runbook execution: RB-KORESAFE-MULTICHAIN-KEYGEN-001",
    ],
)
def test_execute_refused_without_exact_phrase(phrase):
    env = {"KORENET_RUNBOOK_PARAMETERS": json.dumps({"execute": True})}
    if phrase is not None:
        env["KORENET_CONFIRMATION_PHRASE"] = phrase
    with pytest.raises(kg.GateRefused):
        kg.resolve_mode(env)


def test_malformed_parameters_fail_closed():
    with pytest.raises(kg.GateRefused):
        kg.resolve_mode({"KORENET_RUNBOOK_PARAMETERS": "{not json"})


def test_execute_with_exact_phrase():
    assert (
        kg.resolve_mode(
            {
                "KORENET_RUNBOOK_PARAMETERS": json.dumps({"execute": True}),
                "KORENET_CONFIRMATION_PHRASE": kg.CONFIRMATION_PHRASE,
            }
        )
        is True
    )


def test_dry_run_receipt_carries_no_key_material(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("KORENET_SOVEREIGN_EVIDENCE_DIR", str(tmp_path))
    monkeypatch.delenv("KORENET_RUNBOOK_PARAMETERS", raising=False)
    seen = []
    real_urandom = kg.os.urandom
    monkeypatch.setattr(
        kg.os, "urandom", lambda n: seen.append(real_urandom(n)) or seen[-1]
    )
    assert kg.main() == 0
    out = capsys.readouterr().out + "".join(p.read_text() for p in tmp_path.iterdir())
    receipt = json.loads(next(tmp_path.iterdir()).read_text())
    assert receipt["mode"] == "DRY_RUN" and receipt["movesMoney"] is False
    assert receipt["pairingProposal"]["vaultId"] == "KORE-VLT-INFINITY-F41C8DB1"
    for key in seen:
        assert key.hex() not in out
