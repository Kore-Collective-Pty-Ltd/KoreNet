import copy
import importlib.util
import json
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "prepare_koretradex_gitops", ROOT / "Scripts/prepare_koretradex_gitops.py"
)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


@pytest.fixture
def snapshot():
    app_spec = {
        "source": {
            "repoURL": MODULE.REPOSITORY,
            "path": MODULE.CHART,
            "targetRevision": "a" * 40,
            "helm": {
                "parameters": [{"name": "other.image.tag", "value": "preserve"}],
                "valueFiles": ["values.yaml"],
            },
        },
        "destination": {
            "server": "https://kubernetes.default.svc",
            "namespace": "korenet",
        },
        "syncPolicy": {
            "automated": {"selfHeal": True, "prune": False},
            "syncOptions": ["ServerSideApply=true"],
        },
    }
    return {
        "application": {
            "metadata": {
                "name": MODULE.APPLICATION,
                "namespace": "argocd",
                "uid": "app-uid",
                "resourceVersion": "10",
                "ownerReferences": [
                    {
                        "name": MODULE.APPLICATION_SET,
                        "kind": "ApplicationSet",
                        "uid": "set-uid",
                    }
                ],
            },
            "spec": app_spec,
            "status": {"operationState": {"phase": "Failed"}},
        },
        "applicationSet": {
            "metadata": {
                "name": MODULE.APPLICATION_SET,
                "namespace": "argocd",
                "uid": "set-uid",
                "resourceVersion": "20",
            },
            "spec": {
                "generators": [
                    {
                        "list": {
                            "elements": [
                                {
                                    "cluster": "akskoreneet",
                                    "server": "https://kubernetes.default.svc",
                                }
                            ]
                        }
                    }
                ],
                "template": {
                    "metadata": {"name": "korenet-{{cluster}}"},
                    "spec": copy.deepcopy(app_spec),
                },
            },
        },
    }


def test_only_pause_and_one_parameter_change(snapshot):
    original = copy.deepcopy(snapshot)
    plan = MODULE.prepare_plan(snapshot)
    assert snapshot == original
    paused = plan["phaseOnePausePatch"][-1]["value"]
    desired = plan["phaseTwoDesiredStatePatch"][-1]["value"]
    expected_pause = copy.deepcopy(snapshot["applicationSet"]["spec"])
    del expected_pause["template"]["spec"]["syncPolicy"]["automated"]
    assert paused == expected_pause
    expected_desired = copy.deepcopy(expected_pause)
    expected_desired["template"]["spec"]["source"]["helm"]["parameters"].append(
        {"name": MODULE.PARAMETER, "value": "false"}
    )
    assert desired == expected_desired
    assert plan["expectedRevision"] == "a" * 40
    assert plan["executionAuthorized"] is False
    assert plan["deletesResources"] is False
    assert plan["changesRevision"] is False
    assert plan["enablesPrune"] is False


def test_phase_two_is_bound_to_paused_spec(snapshot):
    plan = MODULE.prepare_plan(snapshot)
    assert plan["phaseTwoDesiredStatePatch"][0] == {
        "op": "test",
        "path": "/metadata/uid",
        "value": "set-uid",
    }
    assert (
        plan["phaseTwoDesiredStatePatch"][1]["value"]
        == plan["phaseOnePausePatch"][-1]["value"]
    )
    assert plan["pauseVerification"]["activeOperationAllowed"] is False


def test_rollback_never_resumes_stale_automatic_sync(snapshot):
    plan = MODULE.prepare_plan(snapshot)
    rollback = plan["rollbackDesiredStatePatch"]
    assert rollback[1]["value"] == plan["phaseTwoDesiredStatePatch"][-1]["value"]
    assert rollback[-1]["value"] == plan["phaseOnePausePatch"][-1]["value"]
    assert plan["rollbackRestoresAutomaticSync"] is False


def test_snapshot_hash_changes_with_baseline(snapshot):
    baseline = MODULE.prepare_plan(snapshot)["snapshotSha256"]
    snapshot["applicationSet"]["metadata"]["resourceVersion"] = "21"
    assert MODULE.prepare_plan(snapshot)["snapshotSha256"] != baseline


@pytest.mark.parametrize("phase", ["Running", "Terminating"])
def test_active_operation_rejected(snapshot, phase):
    snapshot["application"]["status"]["operationState"]["phase"] = phase
    with pytest.raises(ValueError, match="still active"):
        MODULE.prepare_plan(snapshot)


def test_pending_operation_rejected(snapshot):
    snapshot["application"]["operation"] = {"sync": {}}
    with pytest.raises(ValueError, match="active operation"):
        MODULE.prepare_plan(snapshot)


def test_extra_destination_rejected(snapshot):
    snapshot["applicationSet"]["spec"]["generators"][0]["list"]["elements"].append(
        {"cluster": "other"}
    )
    with pytest.raises(ValueError, match="only akskoreneet"):
        MODULE.prepare_plan(snapshot)


def test_owner_mismatch_rejected(snapshot):
    snapshot["application"]["metadata"]["ownerReferences"][0]["uid"] = "other"
    with pytest.raises(ValueError, match="owner mismatch"):
        MODULE.prepare_plan(snapshot)


def test_revision_drift_rejected(snapshot):
    snapshot["applicationSet"]["spec"]["template"]["spec"]["source"][
        "targetRevision"
    ] = ("b" * 40)
    with pytest.raises(ValueError, match="revision mismatch"):
        MODULE.prepare_plan(snapshot)


def test_existing_override_rejected(snapshot):
    for spec in (
        snapshot["application"]["spec"],
        snapshot["applicationSet"]["spec"]["template"]["spec"],
    ):
        spec["source"]["helm"]["parameters"].append(
            {"name": MODULE.PARAMETER, "value": "false"}
        )
    with pytest.raises(ValueError, match="already exists"):
        MODULE.prepare_plan(snapshot)


def test_existing_template_patch_rejected(snapshot):
    snapshot["applicationSet"]["spec"]["templatePatch"] = "spec: {}"
    with pytest.raises(ValueError, match="templatePatch"):
        MODULE.prepare_plan(snapshot)


def test_preexisting_pause_rejected(snapshot):
    del snapshot["application"]["spec"]["syncPolicy"]["automated"]
    with pytest.raises(ValueError, match="already absent"):
        MODULE.prepare_plan(snapshot)


def test_wrong_template_destination_rejected(snapshot):
    snapshot["applicationSet"]["spec"]["template"]["spec"]["destination"][
        "namespace"
    ] = "other"
    with pytest.raises(ValueError, match="template destination"):
        MODULE.prepare_plan(snapshot)


def test_live_inspection_only_issues_two_get_requests(snapshot, monkeypatch):
    commands = []

    def read_only(arguments, **kwargs):
        commands.append(arguments)
        assert arguments[:6] == [
            "kubectl",
            "--context",
            "akskoreneet",
            "--request-timeout=45s",
            "-n",
            "argocd",
        ]
        assert arguments[6] == "get"
        key = "application" if arguments[7] == "application" else "applicationSet"
        return subprocess.CompletedProcess(arguments, 0, json.dumps(snapshot[key]), "")

    monkeypatch.setattr(MODULE.subprocess, "run", read_only)
    assert MODULE.inspect_live() == snapshot
    assert len(commands) == 2


def test_output_is_created_once_and_not_overwritten(snapshot, monkeypatch, tmp_path):
    source = tmp_path / "snapshot.json"
    source.write_text(json.dumps(snapshot), encoding="utf-8")
    output = tmp_path / "plan.json"
    monkeypatch.setattr(
        "sys.argv", ["prepare", "--snapshot", str(source), "--output", str(output)]
    )
    assert MODULE.main() == 0
    original = output.read_bytes()
    with pytest.raises(FileExistsError):
        MODULE.main()
    assert output.read_bytes() == original
