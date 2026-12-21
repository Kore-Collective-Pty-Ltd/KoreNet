from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "Scripts" / "rb_crm_benjii_search_rollout_001.py"
SPEC = importlib.util.spec_from_file_location(
    "rb_crm_benjii_search_rollout_001", SCRIPT
)
assert SPEC and SPEC.loader
runbook = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runbook)


def parameters(*, execute: bool = False):
    return {
        "image": runbook.APPROVED_IMAGE,
        "execute": execute,
        "executionIntentObject": {
            "runbookId": runbook.RUNBOOK_ID,
            "requestedAction": runbook.REQUESTED_ACTION,
        },
    }


def deployment(image: str = "crm-portal:old", revision: str = "543"):
    return {
        "metadata": {"annotations": {"deployment.kubernetes.io/revision": revision}},
        "spec": {
            "template": {
                "spec": {
                    "containers": [
                        {"name": runbook.CONTAINER, "image": image},
                    ]
                }
            }
        },
    }


def test_parameters_are_bound_to_approved_digest_and_intent():
    runbook.validate_parameters(parameters())

    with pytest.raises(RuntimeError, match="approved immutable CRM digest"):
        runbook.validate_parameters({**parameters(), "image": "crm-portal:latest"})
    with pytest.raises(RuntimeError, match="requestedAction"):
        invalid = parameters()
        invalid["executionIntentObject"] = {
            "runbookId": runbook.RUNBOOK_ID,
            "requestedAction": "DEPLOY_ANYTHING",
        }
        runbook.validate_parameters(invalid)


def test_dry_run_does_not_mutate(monkeypatch, capsys):
    monkeypatch.setattr(runbook, "current_deployment", deployment)
    monkeypatch.setattr(
        runbook,
        "set_image",
        lambda _image: (_ for _ in ()).throw(AssertionError("must not mutate")),
    )

    assert runbook.execute(parameters(), "corr-dry") == 0
    output = capsys.readouterr().out
    assert '"mode": "DRY_RUN"' in output
    assert runbook.APPROVED_IMAGE in output


def test_failure_rolls_back_exact_previous_revision(monkeypatch):
    calls: list[tuple[str, object]] = []
    monkeypatch.setattr(runbook, "current_deployment", deployment)
    monkeypatch.setattr(
        runbook, "server_dry_run", lambda image: calls.append(("dry-run", image))
    )
    monkeypatch.setattr(
        runbook, "set_image", lambda image: calls.append(("set-image", image))
    )
    monkeypatch.setattr(
        runbook,
        "rollout_status",
        lambda: (_ for _ in ()).throw(RuntimeError("readiness failed")),
    )
    monkeypatch.setattr(
        runbook,
        "rollback",
        lambda revision: calls.append(("rollback", revision))
        or [{"action": "undo", "exitCode": 0, "error": ""}],
    )

    with pytest.raises(RuntimeError, match="rollback="):
        runbook.execute(parameters(execute=True), "corr-fail")

    assert calls == [
        ("dry-run", runbook.APPROVED_IMAGE),
        ("set-image", runbook.APPROVED_IMAGE),
        ("rollback", "543"),
    ]


def test_already_converged_verifies_without_mutating(monkeypatch, capsys):
    monkeypatch.setattr(
        runbook,
        "current_deployment",
        lambda: deployment(runbook.APPROVED_IMAGE, "544"),
    )
    monkeypatch.setattr(
        runbook,
        "verify_runtime",
        lambda: {"health": {"httpCode": 200}},
    )
    monkeypatch.setattr(
        runbook,
        "set_image",
        lambda _image: (_ for _ in ()).throw(AssertionError("must not mutate")),
    )

    assert runbook.execute(parameters(execute=True), "corr-converged") == 0
    assert '"mode": "VERIFY_ONLY"' in capsys.readouterr().out


def test_runtime_checks_require_real_css_and_javascript_assets():
    checks = {
        "health": (200, None, "application/json", b'{"status":"ok"}'),
        "searchCss": (200, None, "text/css; charset=utf-8", b".kux-search{}"),
        "searchJs": (
            200,
            None,
            "application/javascript; charset=utf-8",
            b"(function(){})();",
        ),
        "searchQuery": (
            302,
            "/auth/login?next=/benjii-search/api/query",
            "text/html; charset=utf-8",
            b"redirect",
        ),
    }

    result = runbook.validate_runtime_checks(checks)

    assert result["searchCss"]["contentType"] == "text/css; charset=utf-8"
    assert result["searchJs"]["contentType"] == (
        "application/javascript; charset=utf-8"
    )


def test_runtime_checks_reject_html_fallback_for_static_assets():
    checks = {
        "health": (200, None, "application/json", b'{"status":"ok"}'),
        "searchCss": (200, None, "text/html; charset=utf-8", b"<!DOCTYPE html>"),
        "searchJs": (200, None, "text/html; charset=utf-8", b"<!DOCTYPE html>"),
        "searchQuery": (
            302,
            "/auth/login?next=/benjii-search/api/query",
            "text/html; charset=utf-8",
            b"redirect",
        ),
    }

    with pytest.raises(RuntimeError, match="searchCss returned Content-Type"):
        runbook.validate_runtime_checks(checks)
