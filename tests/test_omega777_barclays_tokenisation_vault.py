"""Contract checks for the OMEGA777 Barclays tokenisation/M1 vault package."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
DECLARATION = ROOT / "config" / "vaults" / "omega777-barclays-tokenisation-m1-vault.yaml"
REGISTRY = ROOT / "config" / "vaults" / "vault-ecosystem-registry.yaml"
RUNBOOK = ROOT / "config" / "runbooks" / "RB-OMEGA777-BARCGB22-TOKENISATION-KEYGEN-001.yaml"
KEYGEN_SCRIPT = ROOT / "Scripts" / "rb_omega777_barcgb22_tokenisation_keygen_001.py"
RUNBOOK_ID = "RB-OMEGA777-BARCGB22-TOKENISATION-KEYGEN-001"
INTENT = {
    "runbookId": RUNBOOK_ID,
    "requestedAction": "GENERATE_BARCLAYS_TOKENISATION_ADDRESS_PAIR",
}


def _load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _keys(value):
    if isinstance(value, dict):
        for key, child in value.items():
            yield str(key)
            yield from _keys(child)
    elif isinstance(value, list):
        for child in value:
            yield from _keys(child)


def test_declaration_models_korechain_m1_and_native_amitis_counterleg() -> None:
    doc = _load(DECLARATION)
    assert doc["bank"]["swiftBic"] == "BARCGB22"
    assert doc["canonicalVaultType"] == "OPERATIONAL"
    assert doc["purpose"] == "WORLD_BANK_TOKENISATION_M1_SYNC"

    vaults = {entry["vault_id"]: entry for entry in doc["vaults"]}
    fiat = vaults["OMEGA777-BARCGB22-TOKENISATION-USD"]
    m1 = vaults["OMEGA777-BARCGB22-TOKENISATION-M1"]

    assert fiat["currency"] == "USD"
    assert Decimal(str(fiat["declared_balance_usd"])) == Decimal("7777777777777.77")
    assert fiat["evidence_state"] == "UNVERIFIED_AT_BANK"
    assert fiat["posting_scope"] == "OBSERVE_ONLY"

    assert m1["currency"] == "M1"
    assert Decimal(str(m1["declared_balance_m1"])) == Decimal("7777777777777.77")
    assert m1["asset"]["chainId"] == 7777
    assert m1["asset"]["contract"] == "0x7AC4eD71F628501C596eeC7fC7Cc367bbe2a6df9"
    assert m1["asset"]["declaredBaseUnits"] == "7777777777777770000"

    addresses = doc["wallet"]["addresses"]
    assert addresses["korechain"]["deposit"] == "0x5A2BD43E34cC7C5d626f139f41e55584ab07e74a"
    assert addresses["korechain"]["chainId"] == 7777
    assert addresses["amitis"]["deposit"] == "amitis1qv9ueg3hx808tymh29vz5s4kngtya0p0utc75n"
    assert addresses["amitis"]["hrp"] == "amitis"
    assert "no M1 balance is asserted on Amitis" in addresses["amitis"]["note"]


def test_declaration_contains_no_secret_material_fields() -> None:
    doc = _load(DECLARATION)
    forbidden = {"privatekey", "private_key", "seedphrase", "seed_phrase", "mnemonic"}
    assert forbidden.isdisjoint({key.lower() for key in _keys(doc)})
    text = DECLARATION.read_text(encoding="utf-8")
    assert "PENDING_KEYGEN" not in text
    assert "0x" + "ab" * 32 not in text


def test_registry_integrates_the_vault_declaration() -> None:
    registry = _load(REGISTRY)
    family = registry["families"]["omega777_barclays_tokenisation_m1"]
    assert family["configRef"] == "config/vaults/omega777-barclays-tokenisation-m1-vault.yaml"
    assert family["type"] == "operational"
    assert family["vaultClass"] == "OMEGA777"
    assert family["chains"] == ["korechain-mainnet", "amitis-network"]
    assert family["assetBindings"]["M1"]["chainId"] == 7777
    assert family["assetBindings"]["M1"]["contract"] == "0x7AC4eD71F628501C596eeC7fC7Cc367bbe2a6df9"
    assert family["assetBindings"]["AMTS"]["nativeDenom"] == "uamts"
    assert family["status"] == "KEYGEN_COMPLETE_PENDING_VERIFICATION"


def test_seed_all_vaults_ingestion_preserves_operational_type(tmp_path: Path, monkeypatch) -> None:
    spec = importlib.util.spec_from_file_location(
        "seed_all_vaults", ROOT / "Scripts" / "seed_all_vaults.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)

    pairing_dir = tmp_path / "pairing-specs"
    pairing_dir.mkdir()
    (pairing_dir / DECLARATION.name).write_text(
        DECLARATION.read_text(encoding="utf-8"), encoding="utf-8"
    )
    monkeypatch.setattr(module, "REGISTRATIONS_DIR", str(tmp_path / "no-registrations"))
    monkeypatch.setattr(module, "PAIRING_SPECS_DIR", str(pairing_dir))

    defs = module._load_external_vault_defs(set())
    by_id = {entry["id"]: entry for entry in defs}
    assert by_id["OMEGA777-BARCGB22-TOKENISATION-USD"]["type"] == 7
    assert by_id["OMEGA777-BARCGB22-TOKENISATION-USD"]["balance"] == Decimal("7777777777777.77")
    assert by_id["OMEGA777-BARCGB22-TOKENISATION-USD"]["seed_balance_row"] is True
    assert by_id["OMEGA777-BARCGB22-TOKENISATION-M1"]["type"] == 7
    assert by_id["OMEGA777-BARCGB22-TOKENISATION-M1"]["balance"] == Decimal("7777777777777.77")
    assert by_id["OMEGA777-BARCGB22-TOKENISATION-M1"]["currency"] == "M1"
    assert by_id["OMEGA777-BARCGB22-TOKENISATION-M1"]["seed_balance_row"] is True
    assert by_id["OMEGA777-BARCGB22-TOKENISATION-M1"]["is_locked"] is True
    assert by_id["OMEGA777-BARCGB22-TOKENISATION-M1"]["compliance_level"] == "QUARANTINED"

    seed_source = (ROOT / "Scripts" / "seed_all_vaults.py").read_text(encoding="utf-8")
    python_table_block = seed_source.split("# ── Python table (korenet.vaults)", 1)[1].split(
        "# ── Declared-balance row", 1
    )[0]
    assert "is_locked = COALESCE(CAST(? AS bit), is_locked)" in python_table_block
    assert "regulatory_compliance_level = COALESCE(CAST(? AS nvarchar(100)), regulatory_compliance_level)" in python_table_block
    assert "VALUES (?, ?, ?, ?, ?, 0, ?, 0, 0, 'TIER_A'" not in python_table_block


def test_vault_inventory_surfaces_the_declaration_backed_family() -> None:
    from korenet_infrastructure.services.vault_ecosystem_orchestrator import (
        validate_ecosystem,
        vault_inventory,
    )

    inventory = vault_inventory()
    family = inventory["omega777_barclays_tokenisation_m1"]
    assert {entry["vault_id"] for entry in family} == {
        "OMEGA777-BARCGB22-TOKENISATION-USD",
        "OMEGA777-BARCGB22-TOKENISATION-M1",
    }
    assert all(entry["vault_type"] == "operational" for entry in family)
    assert inventory["total"] >= 32

    validation = validate_ecosystem(
        vault_id="OMEGA777-BARCGB22-TOKENISATION-M1", fail_closed=False
    )
    assert any(
        check["check"] == "vault_id_registered" and check["valid"] is True
        for check in validation["checks"]
    )


def test_create_runbook_m1_currency_requires_canonical_asset_binding() -> None:
    spec = importlib.util.spec_from_file_location(
        "rb_bank_vault_create_001", ROOT / "Scripts" / "rb_bank_vault_create_001.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)

    declaration = _load(DECLARATION)
    entry = next(
        item for item in declaration["vaults"] if item["vault_id"] == "OMEGA777-BARCGB22-TOKENISATION-M1"
    )
    module.validate_currency_binding("M1", entry, "pytest")
    plan = module.resolve_declared_vault(
        declaration,
        {"vaultId": entry["vault_id"], "currency": "M1"},
        "pytest",
    )
    assert plan["vaultType"] == 7
    assert plan["vaultName"] == "OMEGA777 Barclays Tokenisation Trading Vault — M1 on KoreChain"

    tampered = dict(entry)
    tampered["asset"] = {**entry["asset"], "contract": "0x0000000000000000000000000000000000000000"}
    with pytest.raises(SystemExit):
        module.validate_currency_binding("M1", tampered, "pytest")

    with pytest.raises(SystemExit):
        module.validate_currency_binding("KUSDV2", entry, "pytest")


def test_keygen_runbook_is_secret_mutating_but_not_money_moving() -> None:
    runbook = _load(RUNBOOK)
    assert runbook["runbookId"] == RUNBOOK_ID
    assert runbook["confirmationPhrase"] == f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
    assert runbook["contract"]["movesMoney"] is False
    assert runbook["contract"]["createsNonZeroBalance"] is False
    assert runbook["contract"]["rollbackOnFailure"] is False
    assert runbook["effects"]["secretMutation"] is True
    assert runbook["registration"]["executionApproved"] is False
    schema = runbook["parametersSchema"]["properties"]
    assert schema["keygenConfirmation"]["const"] == (
        "CONFIRM_OMEGA777_BARCGB22_TOKENISATION_KEYGEN=YES"
    )


def _keygen_env(tmp_path: Path) -> dict[str, str]:
    env = dict(os.environ)
    env.update(
        {
            "KORENET_SOVEREIGN_EVIDENCE_DIR": str(tmp_path),
            "KORENET_RUNBOOK_ID": RUNBOOK_ID,
            "KORENET_CORRELATION_ID": "pytest-keygen-dryrun",
            "KORENET_RUNBOOK_PARAMETERS": json.dumps(
                {"vaultId": "OMEGA777-BARCGB22-TOKENISATION-M1", "executionIntentObject": INTENT}
            ),
        }
    )
    env.pop("KORENET_CONFIRMATION_PHRASE", None)
    env.pop("CONFIRM_OMEGA777_BARCGB22_TOKENISATION_KEYGEN", None)
    return env


def test_keygen_dry_run_emits_address_pair_without_key_material(tmp_path: Path) -> None:
    proc = subprocess.run(
        [sys.executable, str(KEYGEN_SCRIPT)],
        env=_keygen_env(tmp_path),
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 0, proc.stderr + proc.stdout
    event = json.loads(proc.stdout)
    assert event["status"] == "DRY_RUN"
    assert event["movesMoney"] is False
    assert event["createsNonZeroBalance"] is False
    assert event["addresses"]["korechain"]["address"].startswith("0x")
    assert len(event["addresses"]["korechain"]["address"]) == 42
    assert event["addresses"]["amitis"]["address"].startswith("amitis1")
    assert len(event["addresses"]["amitis"]["address"]) == 45

    evidence_files = list(tmp_path.glob("omega777-barcgb22-tokenisation-keygen-dryrun-*.json"))
    assert len(evidence_files) == 1
    evidence = evidence_files[0].read_text(encoding="utf-8")
    lowered = (proc.stdout + evidence).lower()
    assert "private_key" not in lowered
    assert "privatekey" not in lowered
    assert "mnemonic" not in lowered
    assert "seed phrase" not in lowered


def test_keygen_execute_parameter_engages_execute_gate_without_cli_flag(tmp_path: Path) -> None:
    env = _keygen_env(tmp_path)
    params = json.loads(env["KORENET_RUNBOOK_PARAMETERS"])
    params["execute"] = True
    env["KORENET_RUNBOOK_PARAMETERS"] = json.dumps(params)

    proc = subprocess.run(
        [sys.executable, str(KEYGEN_SCRIPT)],
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )

    assert proc.returncode == 1
    assert "confirmation phrase mismatch" in proc.stdout
    assert not list(tmp_path.glob("omega777-barcgb22-tokenisation-keygen-exec-*.json"))


def test_keygen_rejects_scope_widening_parameters(tmp_path: Path) -> None:
    env = _keygen_env(tmp_path)
    params = json.loads(env["KORENET_RUNBOOK_PARAMETERS"])
    params["amount"] = "1"
    env["KORENET_RUNBOOK_PARAMETERS"] = json.dumps(params)

    proc = subprocess.run(
        [sys.executable, str(KEYGEN_SCRIPT)],
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )

    assert proc.returncode == 1
    assert "unsupported runbook parameters" in proc.stdout

    params = {"vaultId": "OMEGA777-BARCGB22-TOKENISATION-M1", "executionIntentObject": {**INTENT, "executeMode": True}}
    env["KORENET_RUNBOOK_PARAMETERS"] = json.dumps(params)
    proc = subprocess.run(
        [sys.executable, str(KEYGEN_SCRIPT)],
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )

    assert proc.returncode == 1
    assert "execution intent shape mismatch" in proc.stdout


def test_keygen_conflicting_execute_and_dry_run_fails_closed(tmp_path: Path) -> None:
    env = _keygen_env(tmp_path)
    params = json.loads(env["KORENET_RUNBOOK_PARAMETERS"])
    params.update({"execute": True, "dry_run": True})
    env["KORENET_RUNBOOK_PARAMETERS"] = json.dumps(params)

    proc = subprocess.run(
        [sys.executable, str(KEYGEN_SCRIPT)],
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )

    assert proc.returncode == 1
    assert "conflicting execute=true and dry_run=true" in proc.stdout


def test_executor_image_contains_keygen_runtime_dependencies() -> None:
    dockerfile = (ROOT / "Tools" / "runbook-executor" / "Dockerfile").read_text(encoding="utf-8")
    pip_lines = [
        line for line in dockerfile.splitlines() if line.startswith("RUN pip3 install")
    ]
    assert pip_lines, "runtime image pip install line missing"
    runtime_pip = "\n".join(pip_lines)
    for dependency in (
        "azure-identity",
        "azure-keyvault-secrets==4.9.0",
        "eth-account==0.13.7",
        "pycryptodome==3.23.0",
    ):
        assert dependency in runtime_pip


def test_keygen_handler_is_registered_packaged_and_dispatched() -> None:
    registry_ts = (
        ROOT / "Tools" / "runbook-executor" / "src" / "scriptRunbookRegistry.ts"
    ).read_text(encoding="utf-8")
    assert (
        f"'{RUNBOOK_ID}': 'Scripts/rb_omega777_barcgb22_tokenisation_keygen_001.py'"
        in registry_ts
    )

    scan = json.loads(
        (ROOT / "artifacts" / "library_scan" / "registered_runbooks.json").read_text(
            encoding="utf-8"
        )
    )
    entry = next(row for row in scan["runbooks"] if row.get("runbookId") == RUNBOOK_ID)
    assert entry["executionPath"] == "Scripts/rb_omega777_barcgb22_tokenisation_keygen_001.py"
    assert entry["requiredParams"] == ["executionIntentObject"]
    assert entry["optionalParams"] == ["execute", "dry_run", "keygenConfirmation"]
    assert entry["movesMoney"] is False
    assert entry["pnrPreflightRequired"] is True
    assert entry["approvalEnvelopeRequired"] is True
    assert entry["specPath"] == "config/runbooks/RB-OMEGA777-BARCGB22-TOKENISATION-KEYGEN-001.yaml"

    payload_manifest = (ROOT / "Tools" / "runbook-executor" / "runtime-payload-manifest.txt").read_text(
        encoding="utf-8"
    )
    assert "Scripts/rb_omega777_barcgb22_tokenisation_keygen_001.py|Scripts/rb_omega777_barcgb22_tokenisation_keygen_001.py" in payload_manifest
    assert "config/runbooks/RB-OMEGA777-BARCGB22-TOKENISATION-KEYGEN-001.yaml|config/runbooks/RB-OMEGA777-BARCGB22-TOKENISATION-KEYGEN-001.yaml" in payload_manifest
    assert "korenet_infrastructure/cosmos_address.py|korenet_infrastructure/cosmos_address.py" in payload_manifest


def test_keygen_execute_gate_accepts_parameter_bound_secondary_confirmation(monkeypatch) -> None:
    spec = importlib.util.spec_from_file_location("omega777_keygen", KEYGEN_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)

    monkeypatch.setenv(
        "KORENET_CONFIRMATION_PHRASE", f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
    )
    monkeypatch.delenv("CONFIRM_OMEGA777_BARCGB22_TOKENISATION_KEYGEN", raising=False)
    module.validate_execute_gate(
        {
            "keygenConfirmation": (
                "CONFIRM_OMEGA777_BARCGB22_TOKENISATION_KEYGEN=YES"
            )
        }
    )

    with pytest.raises(SystemExit):
        module.validate_execute_gate({})


def test_keygen_execute_gate_accepts_manual_secondary_confirmation(monkeypatch) -> None:
    spec = importlib.util.spec_from_file_location("omega777_keygen_manual", KEYGEN_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)

    monkeypatch.setenv(
        "KORENET_CONFIRMATION_PHRASE", f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
    )
    monkeypatch.setenv("CONFIRM_OMEGA777_BARCGB22_TOKENISATION_KEYGEN", "YES")
    module.validate_execute_gate({})


def test_keygen_execute_fails_closed_without_exact_confirmation(tmp_path: Path) -> None:
    env = _keygen_env(tmp_path)
    env["DRY_RUN"] = "false"
    proc = subprocess.run(
        [sys.executable, str(KEYGEN_SCRIPT), "--execute"],
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 1
    assert "confirmation phrase mismatch" in proc.stdout
    assert not list(tmp_path.glob("omega777-barcgb22-tokenisation-keygen-exec-*.json"))


def test_keygen_execute_fails_closed_without_secondary_keygen_confirmation(tmp_path: Path) -> None:
    env = _keygen_env(tmp_path)
    env["DRY_RUN"] = "false"
    env["KORENET_CONFIRMATION_PHRASE"] = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
    proc = subprocess.run(
        [sys.executable, str(KEYGEN_SCRIPT), "--execute"],
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 1
    assert "CONFIRM_OMEGA777_BARCGB22_TOKENISATION_KEYGEN=YES" in proc.stdout
    assert not list(tmp_path.glob("omega777-barcgb22-tokenisation-keygen-exec-*.json"))
