"""RB-CRONJOB-SUSPEND-UNGATED-WRITER-001 handler: gates, pinning, fingerprint, verify."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "Scripts" / "rb_cronjob_suspend_ungated_writer_001.py"
RUNBOOK_ID = "RB-CRONJOB-SUSPEND-UNGATED-WRITER-001"
PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
TARGETS = ("korenet/lick-autofix", "korenet/korenet-akskoreneet-lick-autofix")


def _load():
    sys.path.insert(0, str(SCRIPT.parent))
    spec = importlib.util.spec_from_file_location("rb_ungated_writer", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _cronjob(name: str, *, suspend: bool = False, image: str | None = None) -> dict:
    return {
        "metadata": {
            "name": name,
            "namespace": "korenet",
            "labels": {"component": "auto-recovery"},
            "annotations": {},
        },
        "spec": {
            "suspend": suspend,
            "schedule": "*/15 * * * *",
            "jobTemplate": {
                "spec": {
                    "template": {
                        "spec": {
                            "containers": [
                                {
                                    "name": "autofix",
                                    "image": image
                                    or "korenetsacr.azurecr.io/lick-autofix:7.7.7",
                                    "command": ["/bin/bash", "/scripts/run_all.sh"],
                                }
                            ]
                        }
                    }
                }
            },
        },
        "status": {"lastScheduleTime": "2026-12-06T08:00:00Z"},
    }


class FakeKubectl:
    """In-memory kubectl for get/patch on CronJobs; records every call."""

    def __init__(self, objects: dict[str, dict]):
        self.objects = objects
        self.calls: list[list[str]] = []
        self.fail_patch: set[str] = set()
        self.revert_after_patch: set[str] = set()
        self._reads_after_patch: dict[str, int] = {}

    def __call__(self, args: list[str]) -> subprocess.CompletedProcess[str]:
        self.calls.append(args)
        namespace, verb, _, name = args[1], args[2], args[3], args[4]
        key = f"{namespace}/{name}"
        if verb == "get":
            obj = self.objects.get(key)
            if obj is None:
                return subprocess.CompletedProcess(args, 1, "", "NotFound")
            if key in self._reads_after_patch:
                self._reads_after_patch[key] += 1
                # First read-back sees the patch; later reads see a controller revert.
                if key in self.revert_after_patch and self._reads_after_patch[key] > 1:
                    obj["spec"]["suspend"] = False
            return subprocess.CompletedProcess(args, 0, json.dumps(obj), "")
        if verb == "patch":
            if key in self.fail_patch:
                return subprocess.CompletedProcess(args, 1, "", "forbidden")
            self.objects[key]["spec"]["suspend"] = True
            self._reads_after_patch[key] = 0
            return subprocess.CompletedProcess(args, 0, "patched", "")
        raise AssertionError(f"unexpected kubectl verb {verb}")

    @property
    def patches(self) -> list[str]:
        return [f"{c[1]}/{c[4]}" for c in self.calls if c[2] == "patch"]


@pytest.fixture
def harness(monkeypatch, tmp_path):
    module = _load()
    gate = sys.modules["scale_instruction_gate"]
    monkeypatch.setattr(gate, "INSTRUCTIONS_DIR", tmp_path)
    monkeypatch.setattr(module.time, "sleep", lambda _s: None)
    fake = FakeKubectl({t: _cronjob(t.split("/", 1)[1]) for t in TARGETS})
    monkeypatch.setattr(module, "run", fake)
    monkeypatch.setenv("KORENET_RUNBOOK_ID", RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", PHRASE)
    monkeypatch.setenv("KORENET_CORRELATION_ID", "0f2b6c1e-8a51-4b8e-9b0e-1d2c3a4b5c6d")

    def invoke(params: dict) -> int:
        monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(params))
        return module.main()

    return module, fake, tmp_path, invoke


def _instruction(directory: Path, *, action: str = "suspend", targets=TARGETS) -> str:
    now = datetime.now(timezone.utc)
    instruction_id = "SCALE-LICK-AUTOFIX-SUSPEND-001"
    payload = {
        "schemaVersion": 1,
        "instructionId": instruction_id,
        "issuedBy": {"upn": "owner@example.test"},
        "issuedAtUtc": (now - timedelta(minutes=1)).isoformat(),
        "expiresAtUtc": (now + timedelta(hours=1)).isoformat(),
        "action": action,
        "targets": [
            {"kind": "cronjob", "namespace": t.split("/")[0], "name": t.split("/")[1]}
            for t in targets
        ],
        "approval": {"method": "test", "reference": "test"},
    }
    (directory / f"{instruction_id}.json").write_text(
        json.dumps(payload), encoding="utf-8"
    )
    return instruction_id


def _last_event(capsys) -> dict:
    out = capsys.readouterr().out
    return json.loads(out[out.index("{") :])


def test_rejects_wrong_phrase_without_touching_cluster(harness, monkeypatch, capsys):
    module, fake, _, invoke = harness
    monkeypatch.setenv(
        "KORENET_CONFIRMATION_PHRASE", "CONFIRM RUNBOOK EXECUTION: OTHER"
    )
    code = invoke({"execute": True})
    assert code == 3
    assert fake.calls == []
    assert _last_event(capsys)["status"] == "REJECTED"


def test_dry_run_is_default_and_never_patches(harness, capsys):
    _, fake, _, invoke = harness
    code = invoke({})
    event = _last_event(capsys)
    assert code == 0
    assert event["mode"] == "DRY_RUN"
    assert [p["cronJob"] for p in event["plan"]] == list(TARGETS)
    assert fake.patches == []


@pytest.mark.parametrize(
    "requested",
    [
        ["korenet/pay-recon-reconciliation"],
        ["default/lick-autofix"],
        ["lick-autofix"],
        [],
    ],
)
def test_refuses_targets_outside_the_pin(harness, capsys, requested):
    _, fake, _, invoke = harness
    code = invoke({"cronJobs": requested})
    assert code == 6
    assert fake.calls == []


def test_refuses_whole_run_when_a_target_drifted(harness, capsys):
    _, fake, tmp_path, invoke = harness
    fake.objects[TARGETS[1]] = _cronjob(
        "korenet-akskoreneet-lick-autofix", image="korenetsacr.azurecr.io/other:1"
    )
    code = invoke({"execute": True, "instructionId": _instruction(tmp_path)})
    assert code == 8
    assert fake.patches == []


def test_execute_requires_instruction(harness, capsys):
    _, fake, _, invoke = harness
    code = invoke({"execute": True})
    assert code == 5
    assert fake.calls == []


def test_instruction_must_authorise_suspend_for_every_target(harness, capsys):
    _, fake, tmp_path, invoke = harness
    wrong_action = _instruction(tmp_path, action="scale-down")
    assert invoke({"execute": True, "instructionId": wrong_action}) == 5
    narrow = _instruction(tmp_path, targets=TARGETS[:1])
    assert invoke({"execute": True, "instructionId": narrow}) == 5
    assert fake.calls == []


def test_execute_suspends_pinned_targets_and_verifies(harness, capsys):
    _, fake, tmp_path, invoke = harness
    fake.objects[TARGETS[0]]["spec"]["suspend"] = True
    code = invoke({"execute": True, "instructionId": _instruction(tmp_path)})
    event = _last_event(capsys)
    assert code == 0
    assert event["status"] == "COMPLETED"
    assert fake.patches == [TARGETS[1]]
    assert event["suspended"] == [TARGETS[1]]
    assert event["alreadySuspended"] == [TARGETS[0]]
    assert all(fake.objects[t]["spec"]["suspend"] for t in TARGETS)
    assert 'suspend":false' in event["rollback"]


def test_detects_controller_revert_after_settle(harness, capsys):
    _, fake, tmp_path, invoke = harness
    fake.revert_after_patch.add(TARGETS[1])
    code = invoke({"execute": True, "instructionId": _instruction(tmp_path)})
    event = _last_event(capsys)
    assert code == 11
    assert event["reverted"] == [TARGETS[1]]


def test_patch_failure_reports_progress_and_rollback(harness, capsys):
    _, fake, tmp_path, invoke = harness
    fake.fail_patch.add(TARGETS[1])
    code = invoke({"execute": True, "instructionId": _instruction(tmp_path)})
    event = _last_event(capsys)
    assert code == 9
    assert event["suspendedSoFar"] == [TARGETS[0]]
    assert "rollback" in event


@pytest.mark.parametrize("settle", [-1, 301, "30", True])
def test_settle_seconds_bounds(harness, capsys, settle):
    _, fake, _, invoke = harness
    assert invoke({"settleSeconds": settle}) == 6
    assert fake.calls == []


@pytest.mark.parametrize(
    ("image", "expected"),
    [
        (
            "korenetsacr.azurecr.io/lick-autofix:7.7.7",
            "korenetsacr.azurecr.io/lick-autofix",
        ),
        (
            "korenetsacr.azurecr.io/lick-autofix@sha256:abc",
            "korenetsacr.azurecr.io/lick-autofix",
        ),
        (
            "korenetsacr.azurecr.io/lick-autofix:1@sha256:abc",
            "korenetsacr.azurecr.io/lick-autofix",
        ),
        ("localhost:5000/lick-autofix:2", "localhost:5000/lick-autofix"),
    ],
)
def test_image_repository(image, expected):
    assert _load().image_repository(image) == expected


def test_spec_pins_the_same_targets_and_contract():
    spec = (ROOT / "config" / "runbooks" / f"{RUNBOOK_ID}.yaml").read_text(
        encoding="utf-8"
    )
    module = _load()
    assert f'confirmationPhrase: "{PHRASE}"' in spec
    assert "movesMoney: false" in spec
    assert "dryRunByDefault: true" in spec
    assert "status: DRAFT" in spec
    for namespace, name in module.PINNED_TARGETS:
        assert f"- {namespace}/{name}" in spec
    assert module.FINGERPRINT_COMMAND == ["/bin/bash", "/scripts/run_all.sh"]


def test_owner_instruction_authorises_exactly_the_pinned_targets(monkeypatch):
    """The committed instruction passes the real gate and covers every pinned target."""
    module = _load()
    gate = sys.modules["scale_instruction_gate"]
    monkeypatch.setattr(
        gate, "INSTRUCTIONS_DIR", ROOT / "config" / "scale-control" / "instructions"
    )
    monkeypatch.setattr(
        gate,
        "datetime",
        type(
            "_Clock",
            (),
            {
                "now": staticmethod(
                    lambda tz=None: datetime(2026, 12, 6, 11, 0, tzinfo=timezone.utc)
                ),
                "fromisoformat": staticmethod(datetime.fromisoformat),
            },
        ),
    )
    instruction = gate.load_instruction("SCALE-LICK-AUTOFIX-SUSPEND-001")
    assert instruction["action"] == "suspend"
    covered = {(t["namespace"], t["name"]) for t in instruction["targets"]}
    assert covered == set(module.PINNED_TARGETS)
    for namespace, name in module.PINNED_TARGETS:
        gate.assert_target_allowed(
            instruction, kind="cronjob", namespace=namespace, name=name
        )
