import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Scripts"))
import secret_last_applied_sweep as sweep  # noqa: E402


def _secret(ns, name, applied=None, labels=None, annotations=None, data=None):
    meta_annotations = dict(annotations or {})
    if applied is not None:
        meta_annotations[sweep.ANNOTATION] = applied if isinstance(applied, str) else json.dumps(applied)
    return {"metadata": {"namespace": ns, "name": name, "labels": labels or {}, "annotations": meta_annotations},
            "type": "Opaque", "data": data or {"k": "dg=="}}


def test_only_annotations_carrying_values_are_reported():
    secrets = [
        _secret("default", "exposed", {"data": {"k": "dg=="}}),
        _secret("default", "string-data", {"stringData": {"k": "v"}}),
        _secret("default", "metadata-only", {"metadata": {"name": "x"}}),
        _secret("default", "no-annotation"),
        _secret("default", "unparseable", "{not json"),
    ]
    assert [row["name"] for row in sweep.inventory(secrets)] == ["exposed", "string-data", "unparseable"]


def test_inventory_flags_ownership_without_values():
    rows = sweep.inventory([
        _secret("kube-system", "sys", {"data": {"k": "dg=="}}),
        _secret("apps", "helm", {"data": {"k": "dg=="}}, labels={"app.kubernetes.io/managed-by": "Helm"}),
        _secret("apps", "argo", {"data": {"k": "dg=="}}, annotations={"argocd.argoproj.io/tracking-id": "a"}),
    ])
    flags = {row["name"]: (row["protectedNamespace"], row["helmManaged"], row["argoTracked"]) for row in rows}
    assert flags == {"sys": (True, False, False), "helm": (False, True, False), "argo": (False, False, True)}
    assert "dg==" not in json.dumps(rows)


def test_execute_requires_explicit_non_system_namespace(monkeypatch):
    monkeypatch.setattr(sweep, "_kubectl", lambda *args: (_ for _ in ()).throw(AssertionError("no cluster calls")))
    with pytest.raises(SystemExit):
        sweep.main(["--execute"])
    with pytest.raises(SystemExit):
        sweep.main(["--namespace", "kube-system", "--execute"])


def test_execute_strips_and_verifies_data_unchanged(monkeypatch, capsys):
    state = {"secret": _secret("default", "s", {"data": {"k": "dg=="}})}
    calls = []

    def fake(*args):
        calls.append(args)
        if args[:2] == ("get", "secret") and "-A" in args:
            return json.dumps({"items": [state["secret"]]})
        if args[0] == "annotate":
            state["secret"]["metadata"]["annotations"].pop(sweep.ANNOTATION)
            return ""
        return json.dumps(state["secret"])

    monkeypatch.setattr(sweep, "_kubectl", fake)
    assert sweep.main(["--namespace", "default", "--execute"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "PASS" and report["results"] == [
        {"namespace": "default", "name": "s", "dataUnchanged": True, "annotationRemoved": True}]
    assert any(call[0] == "annotate" and call[-1] == f"{sweep.ANNOTATION}-" for call in calls)
