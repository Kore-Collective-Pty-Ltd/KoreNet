"""Tests for the SAS RAW-file / SFTP runbooks. No network, no real transmission."""

from __future__ import annotations

import copy
import hashlib
import importlib.util
import io
import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]


def _load(name: str, relative: str):
    spec = importlib.util.spec_from_file_location(name, REPO_ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


sas = _load("sas_runbooks", "korenet_infrastructure/services/sas_runbooks.py")
idem = _load("payment_idempotency", "services/shared/payment_idempotency.py")
produce_script = _load(
    "rb_sas_raw_file_produce_001", "Scripts/rb_sas_raw_file_produce_001.py"
)
submit_script = _load("rb_sas_sftp_submit_001", "Scripts/rb_sas_sftp_submit_001.py")
reconcile_script = _load(
    "rb_sas_sftp_reconcile_001", "Scripts/rb_sas_sftp_reconcile_001.py"
)
status_script = _load("rb_sas_status_check_001", "Scripts/rb_sas_status_check_001.py")

CID = "3f2b8a52-1c7e-4c1a-9a55-6b8e3a1d2c40"
HOST_KEY = b"fake-ed25519-host-key-bytes"
PIN = sas.host_key_fingerprint(HOST_KEY)


@pytest.fixture
def layout():
    return sas.load_layout()


@pytest.fixture
def confirmed_layout(layout):
    value = copy.deepcopy(layout)
    value.update(
        status="CONFIRMED",
        providerConfirmed=True,
        providerConfirmationRef="SAS-SPEC-TEST",
    )
    return value


HEADER = {
    "senderId": "KORENET",
    "batchReference": "BATCH0001",
    "valueDate": "2026-11-20",
}


def instruction(**overrides):
    base = {
        "txid": "TX-0001",
        "debtorAccount": "6301847290",
        "beneficiaryAccount": "9876543210",
        "beneficiaryBranchCode": "250655",
        "beneficiaryName": "BENEFICIARY PTY LTD",
        "amount": "10001.00",
        "reference": "INV 42",
    }
    base.update(overrides)
    return base


class FakeHandle(io.BytesIO):
    def __init__(self, sftp, path, mode, data=b""):
        super().__init__(data)
        self._sftp, self._path, self._mode = sftp, path, mode

    def write(self, data):
        if self._sftp.fail_write:
            raise OSError("connection reset")
        return super().write(data)

    def close(self):
        if "x" in self._mode or "w" in self._mode:
            self._sftp.files[self._path] = self.getvalue()
        super().close()


class FakeSftp:
    def __init__(self, files=None, fail_write=False):
        self.files = dict(files or {})
        self.fail_write = fail_write
        self.writes = 0

    def stat(self, path):
        if path not in self.files:
            raise FileNotFoundError(path)
        return type("S", (), {"st_size": len(self.files[path])})()

    def open(self, path, mode):
        if "x" in mode:
            if path in self.files:
                raise FileExistsError(path)
            self.writes += 1
            return FakeHandle(self, path, mode)
        if path not in self.files:
            raise FileNotFoundError(path)
        return FakeHandle(self, path, mode, self.files[path])

    def listdir(self, directory):
        prefix = directory.rstrip("/") + "/"
        return [p[len(prefix) :] for p in self.files if p.startswith(prefix)]

    def close(self):
        pass


CONFIG = sas.SasSftpConfig(
    host="sftp.example.test",
    port=22,
    username="korenet",
    host_key_sha256=PIN,
    outbound_dir="/out",
    inbound_dir="/in",
    ack_dir="/in",
    private_key_present=True,
    password_present=False,
)


@pytest.fixture
def guard(tmp_path):
    return idem.PaymentGuard(store_path=str(tmp_path / "idem.json"))


# --------------------------------------------------------------------------- #
# RAW production
# --------------------------------------------------------------------------- #


def test_raw_file_is_deterministic_fixed_width_and_balanced(layout):
    items = [instruction(), instruction(txid="TX-0002", amount="0.50")]
    first = sas.produce_raw_file(
        header=HEADER, instructions=items, layout=layout, correlation_id=CID, live=False
    )
    second = sas.produce_raw_file(
        header=HEADER, instructions=items, layout=layout, correlation_id=CID, live=False
    )

    assert first.content == second.content and first.sha256 == second.sha256
    lines = first.content.decode("ascii").split("\r\n")[:-1]
    assert [line[0] for line in lines] == ["H", "D", "D", "T"]
    assert all(len(line) == layout["recordLength"] for line in lines)
    assert first.manifest["controlSumMinor"] == 1000150
    assert lines[-1][1:7] == "000002" and lines[-1][7:25] == "000000000001000150"
    assert first.file_name == "KORENET_SAS_BATCH0001_20261120.RAW"
    assert first.manifest["synthetic"] is True
    assert "6301847290" not in json.dumps(first.manifest)
    assert first.manifest["transactions"][0]["debtorAccountMasked"] == "******7290"


def test_live_output_refused_while_layout_unconfirmed(layout, confirmed_layout):
    with pytest.raises(sas.SasLayoutError, match="LAYOUT_NOT_PROVIDER_CONFIRMED"):
        sas.produce_raw_file(
            header=HEADER,
            instructions=[instruction()],
            layout=layout,
            correlation_id=CID,
            live=True,
        )
    raw = sas.produce_raw_file(
        header=HEADER,
        instructions=[instruction()],
        layout=confirmed_layout,
        correlation_id=CID,
        live=True,
    )
    assert raw.manifest["synthetic"] is False


@pytest.mark.parametrize(
    "overrides, match",
    [
        ({"amount": 10001.0}, "not a float"),
        ({"amount": "10001.005"}, "refusing to round"),
        ({"amount": "0"}, "greater than zero"),
        ({"amount": "-5"}, "greater than zero"),
        ({"beneficiaryName": "X" * 36}, "not truncated"),
        ({"beneficiaryName": "Zoë"}, "printable ASCII"),
        ({"reference": ""}, "missing"),
    ],
)
def test_invalid_instructions_refused_without_output(layout, overrides, match):
    with pytest.raises(sas.SasInstructionError, match=match):
        sas.produce_raw_file(
            header=HEADER,
            instructions=[instruction(**overrides)],
            layout=layout,
            correlation_id=CID,
            live=False,
        )


def test_duplicate_txid_and_amount_overflow_refused(layout):
    with pytest.raises(sas.SasInstructionError, match="duplicate txid"):
        sas.produce_raw_file(
            header=HEADER,
            instructions=[instruction(), instruction()],
            layout=layout,
            correlation_id=CID,
            live=False,
        )
    with pytest.raises(sas.SasInstructionError, match="exceed width"):
        sas.produce_raw_file(
            header=HEADER,
            instructions=[instruction(amount="1" + "0" * 17)],
            layout=layout,
            correlation_id=CID,
            live=False,
        )


def test_layout_width_drift_is_rejected(layout):
    broken = copy.deepcopy(layout)
    broken["records"]["detail"][-1]["length"] += 1
    with pytest.raises(sas.SasLayoutError, match="widths sum"):
        sas.validate_layout(broken)


# --------------------------------------------------------------------------- #
# Gates
# --------------------------------------------------------------------------- #


def _approved(tmp_path, confirmed_layout):
    raw = sas.produce_raw_file(
        header=HEADER,
        instructions=[instruction()],
        layout=confirmed_layout,
        correlation_id=CID,
        live=True,
    )
    statement = tmp_path / "statement.pdf"
    statement.write_bytes(b"statement")
    beneficiary = tmp_path / "beneficiary.pdf"
    beneficiary.write_bytes(b"avs")
    mandate = tmp_path / "mandate.pdf"
    mandate.write_bytes(b"mandate")
    env = {
        "SAS_TRANSMISSION_ENABLED": "true",
        "SAS_STATEMENT_EVIDENCE_PATH": str(statement),
        "SAS_BENEFICIARY_VERIFICATION_PATH": str(beneficiary),
        "SAS_PROVIDER_MANDATE_PATH": str(mandate),
        "SAS_PUBKEY_REGISTRATION_REF": "SAS-KEYREG-1",
        "SAS_SFTP_HOST": CONFIG.host,
        "SAS_SFTP_USERNAME": CONFIG.username,
        "SAS_SFTP_HOST_KEY_SHA256": PIN,
        "SAS_SFTP_OUTBOUND_DIR": "/out",
        "SAS_SFTP_INBOUND_DIR": "/in",
        "SAS_SFTP_PRIVATE_KEY": "-----BEGIN KEY-----",
    }
    fingerprint = raw.manifest["instructionFingerprint"]
    params = {
        "correlationId": CID,
        "rawFileSha256": raw.sha256,
        "instructionFingerprint": fingerprint,
        "statementEvidenceSha256": hashlib.sha256(b"statement").hexdigest(),
        "beneficiaryVerificationRef": "AVS-123",
        "executionIntentObject": {
            "runbookId": sas.RUNBOOK_SUBMIT,
            "instructionFingerprint": fingerprint,
            "approvedBy": "treasury.signatory@korenet.cloud",
        },
    }
    return raw, env, params


ARMED = {"ok": True, "state": "Armed", "killSwitchArmed": False, "reason": None}


def test_all_gates_pass_only_with_full_evidence(tmp_path, confirmed_layout):
    raw, env, params = _approved(tmp_path, confirmed_layout)
    report = sas.evaluate_submit_gates(
        params=params,
        raw_content=raw.content,
        manifest=raw.manifest,
        layout=confirmed_layout,
        confirmation_phrase=sas.SUBMIT_CONFIRMATION_PHRASE,
        pnr_result=ARMED,
        env=env,
    )
    assert report.passed, report.failures


@pytest.mark.parametrize(
    "mutate, gate",
    [
        (
            lambda e, p, ph, pnr: ph.update(v="CONFIRM RUNBOOK EXECUTION: RB-OTHER"),
            "CONFIRMATION_PHRASE",
        ),
        (
            lambda e, p, ph, pnr: e.update({sas.SUBMIT_KILL_SWITCH_ENV: "1"}),
            "KILL_SWITCH",
        ),
        (
            lambda e, p, ph, pnr: pnr.update(
                ok=True, reason="preflight-explicitly-disabled"
            ),
            "PNR_PREFLIGHT",
        ),
        (
            lambda e, p, ph, pnr: pnr.update(ok=False, reason="killswitch-armed"),
            "PNR_PREFLIGHT",
        ),
        (
            lambda e, p, ph, pnr: e.pop("SAS_TRANSMISSION_ENABLED"),
            "TRANSMISSION_ENABLED",
        ),
        (lambda e, p, ph, pnr: p.update(rawFileSha256="0" * 64), "ARTIFACT_INTEGRITY"),
        (
            lambda e, p, ph, pnr: p["executionIntentObject"].update(approvedBy=""),
            "APPROVAL_ENVELOPE",
        ),
        (
            lambda e, p, ph, pnr: p.update(statementEvidenceSha256="f" * 64),
            "FUNDS_EVIDENCED_BY_STATEMENT",
        ),
        (
            lambda e, p, ph, pnr: e.pop("SAS_SFTP_HOST_KEY_SHA256"),
            "SAS_ENDPOINT_CONFIGURED",
        ),
        (
            lambda e, p, ph, pnr: e.pop("SAS_PUBKEY_REGISTRATION_REF"),
            "SAS_PUBKEY_REGISTERED",
        ),
    ],
)
def test_each_gate_fails_closed(tmp_path, confirmed_layout, mutate, gate):
    raw, env, params = _approved(tmp_path, confirmed_layout)
    phrase = {"v": sas.SUBMIT_CONFIRMATION_PHRASE}
    pnr = dict(ARMED)
    mutate(env, params, phrase, pnr)
    report = sas.evaluate_submit_gates(
        params=params,
        raw_content=raw.content,
        manifest=raw.manifest,
        layout=confirmed_layout,
        confirmation_phrase=phrase["v"],
        pnr_result=pnr,
        env=env,
    )
    assert [f["gate"] for f in report.failures] == [gate]


def test_unconfirmed_layout_and_synthetic_manifest_block_submit(
    tmp_path, layout, confirmed_layout
):
    raw, env, params = _approved(tmp_path, confirmed_layout)
    synthetic = dict(raw.manifest, synthetic=True)
    report = sas.evaluate_submit_gates(
        params=params,
        raw_content=raw.content,
        manifest=synthetic,
        layout=layout,
        confirmation_phrase=sas.SUBMIT_CONFIRMATION_PHRASE,
        pnr_result=ARMED,
        env=env,
    )
    assert {f["gate"] for f in report.failures} == {
        "RAW_LAYOUT_PROVIDER_CONFIRMED",
        "MANIFEST_NOT_SYNTHETIC",
    }


# --------------------------------------------------------------------------- #
# Transport
# --------------------------------------------------------------------------- #


def test_host_key_pin_enforced():
    assert sas.verify_host_key(f"SHA256:{PIN}=", HOST_KEY) == PIN
    with pytest.raises(sas.SasHostKeyMismatch):
        sas.verify_host_key(PIN, b"attacker-key")
    with pytest.raises(sas.SasConfigurationError, match="unpinned"):
        sas.verify_host_key("", HOST_KEY)


def _submit(sftp, guard, raw):
    return sas.submit_raw_file(
        sftp=sftp,
        config=CONFIG,
        file_name=raw.file_name,
        content=raw.content,
        expected_sha256=raw.sha256,
        guard=guard,
        payment_id=f"SAS:{raw.manifest['batchReference']}",
        instruction={"sha256": raw.sha256},
    )


def test_submit_delivers_once_then_refuses_duplicate(layout, guard):
    raw = sas.produce_raw_file(
        header=HEADER,
        instructions=[instruction()],
        layout=layout,
        correlation_id=CID,
        live=False,
    )
    sftp = FakeSftp()
    first = _submit(sftp, guard, raw)
    assert first.status == "DELIVERED" and first.remote_sha256 == raw.sha256
    second = _submit(FakeSftp(), guard, raw)
    assert second.status == "DUPLICATE"
    assert sftp.writes == 1


def test_ambiguous_upload_is_unknown_and_never_resent(layout, guard):
    raw = sas.produce_raw_file(
        header=HEADER,
        instructions=[instruction()],
        layout=layout,
        correlation_id=CID,
        live=False,
    )
    failing = FakeSftp(fail_write=True)
    assert _submit(failing, guard, raw).status == "UNKNOWN"
    healthy = FakeSftp()
    assert _submit(healthy, guard, raw).status == "UNKNOWN"
    assert healthy.writes == 0


def test_existing_remote_file_is_never_overwritten(layout, guard):
    raw = sas.produce_raw_file(
        header=HEADER,
        instructions=[instruction()],
        layout=layout,
        correlation_id=CID,
        live=False,
    )
    sftp = FakeSftp({f"/out/{raw.file_name}": b"someone else's file"})
    result = _submit(sftp, guard, raw)
    assert result.status == "REMOTE_EXISTS" and result.terminal_unknown
    assert sftp.files[f"/out/{raw.file_name}"] == b"someone else's file"


def test_degraded_idempotency_and_tampered_content_refused(layout, guard):
    raw = sas.produce_raw_file(
        header=HEADER,
        instructions=[instruction()],
        layout=layout,
        correlation_id=CID,
        live=False,
    )
    degraded = type("G", (), {"degraded": True})()
    with pytest.raises(sas.SasTransportError, match="idempotency"):
        _submit(FakeSftp(), degraded, raw)
    tampered = sas.RawFile(
        raw.file_name, raw.content + b"X", raw.sha256, raw.size, raw.manifest
    )
    with pytest.raises(sas.SasTransportError, match="approved SHA-256"):
        _submit(FakeSftp(), guard, tampered)


def test_processing_receipt_leaves_unconfirmed_acks_uninterpreted(layout):
    raw = sas.produce_raw_file(
        header=HEADER,
        instructions=[instruction()],
        layout=layout,
        correlation_id=CID,
        live=False,
    )
    stem = raw.file_name.rsplit(".", 1)[0]
    sftp = FakeSftp({f"/out/{raw.file_name}": raw.content, f"/in/{stem}.ACK": b"OK"})
    result = sas.verify_processing(
        sftp=sftp,
        config=CONFIG,
        file_name=raw.file_name,
        expected_sha256=raw.sha256,
        layout=layout,
    )
    assert result["outbound"]["integrity"] == "MATCH"
    assert [a["name"] for a in result["acknowledgements"]] == [f"{stem}.ACK"]
    assert result["acknowledgementInterpretation"] == "UNINTERPRETED"
    assert set(result["stages"].values()) == {None}


def test_reconcile_classifies_without_clearing_unknown(layout):
    raw = sas.produce_raw_file(
        header=HEADER,
        instructions=[instruction()],
        layout=layout,
        correlation_id=CID,
        live=False,
    )
    sftp = FakeSftp({f"/out/{raw.file_name}": raw.content})
    records = [
        {
            "batchReference": "A",
            "fileName": raw.file_name,
            "rawFileSha256": raw.sha256,
            "status": "DELIVERED",
        },
        {
            "batchReference": "B",
            "fileName": raw.file_name,
            "rawFileSha256": raw.sha256,
            "status": "UNKNOWN",
        },
        {
            "batchReference": "C",
            "fileName": "MISSING.RAW",
            "rawFileSha256": raw.sha256,
            "status": "DELIVERED",
        },
        {
            "batchReference": "D",
            "fileName": raw.file_name,
            "rawFileSha256": "0" * 64,
            "status": "DELIVERED",
        },
    ]
    report = sas.reconcile_submissions(
        sftp=sftp, config=CONFIG, records=records, layout=layout
    )
    assert [e["verdict"] for e in report["entries"]] == [
        "CONSISTENT",
        "NEEDS_MANUAL_RECONCILIATION",
        "NO_REMOTE_EVIDENCE",
        "REMOTE_MISMATCH",
    ]


# --------------------------------------------------------------------------- #
# Scripts end to end (injected PNR / guard / transport)
# --------------------------------------------------------------------------- #


def _produce(tmp_path, layout_path=None, extra=()):
    params = {"correlationId": CID, "header": HEADER, "instructions": [instruction()]}
    argv = [
        "--params-json",
        json.dumps(params),
        "--evidence-dir",
        str(tmp_path / "raw"),
        *extra,
    ]
    if layout_path:
        argv += ["--layout", str(layout_path)]
    return produce_script.main(argv)


def test_produce_script_writes_artifacts_and_refuses_live(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.delenv("KORENET_RUNBOOK_PARAMETERS", raising=False)
    assert _produce(tmp_path) == sas.EXIT_OK
    out = tmp_path / "raw" / "BATCH0001"
    manifest = json.loads((out / "manifest.json").read_text())
    assert (out / manifest["fileName"]).read_bytes()
    assert len(json.loads((out / "receipt-candidates.json").read_text())) == 4
    assert _produce(tmp_path, extra=["--live"]) == sas.EXIT_GATE_REFUSED
    assert "korenet-payment-errors" in capsys.readouterr().out


def test_submit_script_refuses_by_default_and_delivers_when_fully_gated(
    tmp_path, monkeypatch, confirmed_layout
):
    monkeypatch.delenv("KORENET_RUNBOOK_PARAMETERS", raising=False)
    layout_path = tmp_path / "layout.json"
    layout_path.write_text(json.dumps(confirmed_layout))
    assert _produce(tmp_path, layout_path, ["--live"]) == sas.EXIT_OK
    out = tmp_path / "raw" / "BATCH0001"
    manifest = json.loads((out / "manifest.json").read_text())

    _, env, params = _approved(tmp_path, confirmed_layout)
    params.update(
        rawFilePath=str(out / manifest["fileName"]),
        manifestPath=str(out / "manifest.json"),
    )
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    sftp = FakeSftp()
    store = tmp_path / "submit-idem.json"
    base = [
        "--params-json",
        json.dumps(params),
        "--layout",
        str(layout_path),
        "--evidence-dir",
        str(tmp_path / "submit"),
    ]
    run = lambda argv, pnr: submit_script.main(  # noqa: E731
        argv,
        pnr=lambda: pnr,
        guard_factory=lambda: idem.PaymentGuard(store_path=str(store)),
        sftp_opener=lambda config, need_outbound: (sftp, None),
    )

    assert run(base, ARMED) == sas.EXIT_GATE_REFUSED
    assert sftp.writes == 0
    phrase = ["--confirmation-phrase", sas.SUBMIT_CONFIRMATION_PHRASE]
    disabled = {"ok": True, "state": None, "reason": "preflight-explicitly-disabled"}
    assert run(base + phrase, disabled) == sas.EXIT_GATE_REFUSED
    assert sftp.writes == 0

    assert run(base + phrase, ARMED) == sas.EXIT_OK
    assert sftp.writes == 1
    assert run(base + phrase, ARMED) == sas.EXIT_GATE_REFUSED
    assert sftp.writes == 1

    register = tmp_path / "submit" / "submissions.jsonl"
    assert (
        reconcile_script.main(
            [
                "--correlation-id",
                CID,
                "--layout",
                str(layout_path),
                "--register",
                str(register),
                "--evidence-dir",
                str(tmp_path / "recon"),
            ],
            sftp_opener=lambda config, need_outbound: (sftp, None),
        )
        == sas.EXIT_OK
    )


# --------------------------------------------------------------------------- #
# JSON transaction-file format (SSH/SFTP channel unchanged)
# --------------------------------------------------------------------------- #

ONCHAIN = {
    "network": "ethereum-mainnet",
    "contractAddress": "0x" + "ab" * 20,
    "txHash": "0x" + "cd" * 32,
}


@pytest.fixture
def json_layout():
    return sas.load_layout(sas.default_layout_path("json"))


@pytest.fixture
def confirmed_json_layout(json_layout):
    value = copy.deepcopy(json_layout)
    value.update(
        status="CONFIRMED",
        providerConfirmed=True,
        providerConfirmationRef="SAS-JSON-TEST",
    )
    return value


def test_json_file_is_deterministic_with_exact_decimal_amounts(json_layout):
    items = [
        instruction(onchain=ONCHAIN),
        instruction(txid="TX-0002", amount="0.5", onchain=ONCHAIN),
    ]
    first = sas.produce_transfer_file(
        header=HEADER,
        instructions=items,
        layout=json_layout,
        correlation_id=CID,
        live=False,
    )
    second = sas.produce_json_file(
        header=HEADER,
        instructions=items,
        layout=json_layout,
        correlation_id=CID,
        live=False,
    )

    assert first.content == second.content and first.content.endswith(b"\n")
    document = json.loads(first.content)
    assert [t["amount"] for t in document["transactions"]] == ["10001.00", "0.50"]
    assert [t["amountMinor"] for t in document["transactions"]] == [1000100, 50]
    assert document["batch"]["controlSumMinor"] == 1000150
    assert first.file_name == "KORENET_SAS_BATCH0001_20261120.json"
    assert first.manifest["format"] == "json" and first.manifest["synthetic"] is True
    assert first.manifest["onchainIndependentlyVerified"] is False
    assert "6301847290" not in json.dumps(first.manifest)


@pytest.mark.parametrize(
    "onchain, match",
    [
        (None, "requires onchain"),
        (dict(ONCHAIN, contractAddress="0x1234"), "contractAddress"),
        (dict(ONCHAIN, txHash="0x" + "zz" * 32), "txHash"),
        (dict(ONCHAIN, network="bad network!"), "network"),
    ],
)
def test_json_onchain_evidence_validated(json_layout, onchain, match):
    with pytest.raises(sas.SasInstructionError, match=match):
        sas.produce_json_file(
            header=HEADER,
            instructions=[instruction(onchain=onchain)],
            layout=json_layout,
            correlation_id=CID,
            live=False,
        )


def test_json_layout_validation_and_live_refusal(json_layout):
    broken = copy.deepcopy(json_layout)
    broken["fileNamePattern"] = "KORENET_{batchReference}.txt"
    with pytest.raises(sas.SasLayoutError):
        sas.validate_layout(broken)
    with pytest.raises(sas.SasLayoutError, match="LAYOUT_NOT_PROVIDER_CONFIRMED"):
        sas.produce_json_file(
            header=HEADER,
            instructions=[instruction(onchain=ONCHAIN)],
            layout=json_layout,
            correlation_id=CID,
            live=True,
        )
    with pytest.raises(sas.SasLayoutError):
        sas.default_layout_path("xml")


def _json_gate_inputs(tmp_path, confirmed_json_layout, confirmed_layout):
    _, env, params = _approved(tmp_path, confirmed_layout)
    produced = sas.produce_json_file(
        header=HEADER,
        instructions=[instruction(onchain=ONCHAIN)],
        layout=confirmed_json_layout,
        correlation_id=CID,
        live=True,
    )
    fingerprint = produced.manifest["instructionFingerprint"]
    params.update(rawFileSha256=produced.sha256, instructionFingerprint=fingerprint)
    params["executionIntentObject"]["instructionFingerprint"] = fingerprint
    verification = tmp_path / "onchain.json"
    verification.write_bytes(b'{"verified": true}')
    env["SAS_ONCHAIN_VERIFICATION_PATH"] = str(verification)
    params["onchainVerificationSha256"] = hashlib.sha256(
        b'{"verified": true}'
    ).hexdigest()
    return produced, env, params


def _gates(produced, layout, env, params):
    return sas.evaluate_submit_gates(
        params=params,
        raw_content=produced.content,
        manifest=produced.manifest,
        layout=layout,
        confirmation_phrase=sas.SUBMIT_CONFIRMATION_PHRASE,
        pnr_result=ARMED,
        env=env,
    )


def test_json_submit_gates_require_onchain_verification_and_layout_match(
    tmp_path, confirmed_json_layout, confirmed_layout
):
    produced, env, params = _json_gate_inputs(
        tmp_path, confirmed_json_layout, confirmed_layout
    )
    assert _gates(produced, confirmed_json_layout, env, params).passed

    tampered = dict(params, onchainVerificationSha256="0" * 64)
    assert [
        f["gate"]
        for f in _gates(produced, confirmed_json_layout, env, tampered).failures
    ] == ["ONCHAIN_EVIDENCE_VERIFIED"]
    missing = {k: v for k, v in env.items() if k != "SAS_ONCHAIN_VERIFICATION_PATH"}
    assert [
        f["gate"]
        for f in _gates(produced, confirmed_json_layout, missing, params).failures
    ] == ["ONCHAIN_EVIDENCE_VERIFIED"]
    assert "LAYOUT_MANIFEST_MATCH" in [
        f["gate"] for f in _gates(produced, confirmed_layout, env, params).failures
    ]


def test_produce_script_json_format(tmp_path, monkeypatch):
    monkeypatch.delenv("KORENET_RUNBOOK_PARAMETERS", raising=False)
    params = {
        "correlationId": CID,
        "header": HEADER,
        "instructions": [instruction(onchain=ONCHAIN)],
    }
    argv = [
        "--params-json",
        json.dumps(params),
        "--evidence-dir",
        str(tmp_path / "raw"),
        "--format",
        "json",
    ]
    assert produce_script.main(argv) == sas.EXIT_OK
    manifest = json.loads(
        (tmp_path / "raw" / "BATCH0001" / "manifest.json").read_text()
    )
    assert manifest["format"] == "json" and manifest["fileName"].endswith(".json")


# --------------------------------------------------------------------------- #
# Read-only HTTPS status check (never `curl -sk`)
# --------------------------------------------------------------------------- #

CERT_DER = b"fake-der-certificate"
CERT_PIN = hashlib.sha256(CERT_DER).hexdigest()


class FakeResponse:
    def __init__(self, status, body):
        self.status, self._body = status, body

    def read(self, limit):
        return self._body[:limit]


class FakeConnection:
    def __init__(self, status=200, body=b'{"status": "PENDING"}', der=CERT_DER):
        self.requests, self.closed = [], False
        self._status, self._body, self._der = status, body, der
        self.sock = None

    def connect(self):
        self.sock = type(
            "Sock", (), {"getpeercert": lambda _s, binary_form=False: self._der}
        )()

    def request(self, method, path, headers=None):
        self.requests.append((method, path))

    def getresponse(self):
        return FakeResponse(self._status, self._body)

    def close(self):
        self.closed = True


def _factory(conn, seen=None):
    def factory(host, port, context, timeout):
        if seen is not None:
            seen.update(host=host, port=port, context=context)
        return conn

    return factory


@pytest.mark.parametrize(
    "base_url, txid",
    [
        ("http://172.237.38.157", "SAS-7DD8714F4D"),
        ("https://user:pw@172.237.38.157", "SAS-7DD8714F4D"),
        ("https://172.237.38.157?x=1", "SAS-7DD8714F4D"),
        ("https://172.237.38.157", "../etc/passwd"),
    ],
)
def test_status_check_refuses_unsafe_inputs(base_url, txid):
    conn = FakeConnection()
    with pytest.raises(sas.SasConfigurationError):
        sas.fetch_sas_status(
            txid,
            base_url=base_url,
            cert_sha256=CERT_PIN,
            connection_factory=_factory(conn),
        )
    assert conn.requests == []


def test_status_check_pin_mismatch_aborts_before_request():
    conn = FakeConnection(der=b"attacker-cert")
    with pytest.raises(sas.SasTlsPinMismatch):
        sas.fetch_sas_status(
            "SAS-7DD8714F4D",
            base_url="https://172.237.38.157",
            cert_sha256=CERT_PIN,
            connection_factory=_factory(conn),
        )
    assert conn.requests == [] and conn.closed


def test_status_check_pinned_read_is_self_reported_only():
    import ssl

    seen = {}
    conn = FakeConnection()
    result = sas.fetch_sas_status(
        "SAS-7DD8714F4D",
        base_url="https://172.237.38.157",
        cert_sha256=CERT_PIN.upper(),
        connection_factory=_factory(conn, seen),
    )
    assert conn.requests == [("GET", "/payment/SAS-7DD8714F4D")]
    assert seen["context"].minimum_version == ssl.TLSVersion.TLSv1_2
    assert result["tlsMode"] == "PINNED" and result["peerCertSha256"] == CERT_PIN
    assert result["body"] == {"status": "PENDING"} and result["httpStatus"] == 200
    assert (
        result["attestation"] == "PROVIDER_SELF_REPORTED"
        and result["settlementEvidence"] is False
    )


def test_status_check_ca_mode_verifies_hostname():
    import ssl

    seen = {}
    result = sas.fetch_sas_status(
        "SAS-7DD8714F4D",
        base_url="https://sasapi.online",
        connection_factory=_factory(FakeConnection(), seen),
    )
    assert result["tlsMode"] == "CA_VERIFIED"
    assert (
        seen["context"].check_hostname is True
        and seen["context"].verify_mode == ssl.CERT_REQUIRED
    )


def test_status_script_records_evidence_and_refuses_without_config(
    tmp_path, monkeypatch
):
    monkeypatch.delenv("KORENET_RUNBOOK_PARAMETERS", raising=False)
    argv = [
        "--correlation-id",
        CID,
        "--transaction-id",
        "SAS-7DD8714F4D",
        "--evidence-dir",
        str(tmp_path),
    ]
    monkeypatch.delenv("SAS_STATUS_BASE_URL", raising=False)
    assert (
        status_script.main(argv, connection_factory=_factory(FakeConnection()))
        == sas.EXIT_GATE_REFUSED
    )

    monkeypatch.setenv("SAS_STATUS_BASE_URL", "https://172.237.38.157")
    monkeypatch.setenv("SAS_STATUS_TLS_CERT_SHA256", CERT_PIN)
    assert (
        status_script.main(argv, connection_factory=_factory(FakeConnection()))
        == sas.EXIT_OK
    )
    records = list((tmp_path / "SAS-7DD8714F4D").glob("status-*.json"))
    assert (
        len(records) == 1
        and json.loads(records[0].read_text())["attestation"]
        == "PROVIDER_SELF_REPORTED"
    )

    assert (
        status_script.main(argv, connection_factory=_factory(FakeConnection(der=b"x")))
        == sas.EXIT_GATE_REFUSED
    )
    assert (
        status_script.main(
            argv, connection_factory=_factory(FakeConnection(status=404))
        )
        == sas.EXIT_UNKNOWN
    )
