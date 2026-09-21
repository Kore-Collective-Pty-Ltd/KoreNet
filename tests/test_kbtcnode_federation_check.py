from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "Infrastructure" / "docker" / "kbtcnode" / "federation-check.py"
SPEC = importlib.util.spec_from_file_location("kbtcnode_federation_check", SCRIPT)
assert SPEC and SPEC.loader
federation_check = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(federation_check)


def compressed_key(prefix: str, fill: str) -> str:
    return prefix + fill * 64


@pytest.mark.parametrize("delimiter", [",", ";", "\n", " "])
def test_federation_accepts_supported_key_delimiters(
    monkeypatch, tmp_path, capsys, delimiter
):
    keys = [
        compressed_key("02", "1"),
        compressed_key("03", "2"),
        compressed_key("02", "3"),
    ]
    monkeypatch.setenv("KOREBTC_FEDERATION_PUBKEYS", delimiter.join(keys))
    monkeypatch.setenv("KOREBTC_FEDERATION_THRESHOLD", "2")
    monkeypatch.setenv("KOREBTC_FEDERATION_SKIP_CHALLENGE", "true")
    monkeypatch.setenv("BITCOIN_DATA", str(tmp_path))

    with pytest.raises(SystemExit) as exit_info:
        federation_check.main()

    assert exit_info.value.code == 0
    assert "Federation 2-of-3 pubkeys validated OK" in capsys.readouterr().out
    assert (tmp_path / ".federation_state.json").is_file()


def test_federation_rejects_invalid_compressed_key(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv(
        "KOREBTC_FEDERATION_PUBKEYS",
        ",".join([compressed_key("02", "1"), "invalid"]),
    )
    monkeypatch.setenv("KOREBTC_FEDERATION_THRESHOLD", "2")
    monkeypatch.setenv("BITCOIN_DATA", str(tmp_path))

    with pytest.raises(SystemExit) as exit_info:
        federation_check.main()

    assert exit_info.value.code == 1
    assert "Invalid pubkey format" in capsys.readouterr().err