"""The RBAC grant and the handler's TARGETS are maintained in different files, so
they drift silently -- and a missing grant fails at runtime with an opaque exit 10.
"""

import re
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
HANDLER = REPO_ROOT / "Scripts" / "rb_korebridge_image_readiness_001.py"
RBAC = (
    REPO_ROOT
    / "deploy"
    / "k8s"
    / "mcp-runbook-executor"
    / "rbac-korebridge-image-readiness.yaml"
)
SERVICE_ACCOUNT = "mcp-runbook-executor-sa"
EXECUTOR_NAMESPACE = "korenet-copilot"


def _handler_targets() -> set[tuple[str, str]]:
    text = HANDLER.read_text(encoding="utf-8")
    block = re.search(r"TARGETS = \{(.*?)\}", text, re.DOTALL)
    assert block, "TARGETS literal not found; the parser has drifted"
    return set(re.findall(r'\("([^"]+)",\s*"([^"]+)"\)', block.group(1)))


def _documents() -> list[dict]:
    return [doc for doc in yaml.safe_load_all(RBAC.read_text(encoding="utf-8")) if doc]


def _roles() -> list[dict]:
    return [doc for doc in _documents() if doc["kind"] == "Role"]


def test_parser_still_finds_targets() -> None:
    assert len(_handler_targets()) >= 4, "TARGETS parsing broke; the guard is vacuous"


def test_every_handler_target_is_granted() -> None:
    granted: set[tuple[str, str]] = set()
    for role in _roles():
        namespace = role["metadata"]["namespace"]
        for rule in role["rules"]:
            if "deployments" not in rule["resources"]:
                continue
            if "patch" not in rule["verbs"]:
                continue
            for name in rule.get("resourceNames", []):
                granted.add((namespace, name))
    missing = sorted(_handler_targets() - granted)
    assert not missing, (
        "handler targets without a patch grant; the runbook will fail at dispatch "
        "with an opaque error: " + ", ".join(f"{ns}/{name}" for ns, name in missing)
    )


def test_no_target_is_granted_that_the_handler_cannot_reach() -> None:
    targets = _handler_targets()
    for role in _roles():
        namespace = role["metadata"]["namespace"]
        for rule in role["rules"]:
            for name in rule.get("resourceNames", []):
                assert (namespace, name) in targets, (
                    f"{namespace}/{name} is granted but absent from TARGETS; "
                    "the grant is wider than the runbook"
                )


def test_grant_excludes_credential_and_destructive_verbs() -> None:
    for role in _roles():
        for rule in role["rules"]:
            resources = set(rule["resources"])
            forbidden = resources & {"secrets", "configmaps", "pods/exec", "ingresses"}
            assert not forbidden, f"grant must not reach {sorted(forbidden)}"
            verbs = set(rule["verbs"])
            assert not verbs & {"delete", "deletecollection", "create", "*"}, (
                f"grant must not include destructive verbs on {sorted(resources)}"
            )


def test_bindings_target_the_executor_service_account() -> None:
    bindings = [doc for doc in _documents() if doc["kind"] == "RoleBinding"]
    assert bindings, "no RoleBinding found"
    for binding in bindings:
        subjects = binding["subjects"]
        assert len(subjects) == 1, "exactly one subject expected"
        subject = subjects[0]
        assert subject["kind"] == "ServiceAccount"
        assert subject["name"] == SERVICE_ACCOUNT
        assert subject["namespace"] == EXECUTOR_NAMESPACE
        assert binding["roleRef"]["kind"] == "Role", "must not bind a ClusterRole"


def test_every_role_has_a_binding_in_its_namespace() -> None:
    bindings = {
        (doc["metadata"]["namespace"], doc["roleRef"]["name"])
        for doc in _documents()
        if doc["kind"] == "RoleBinding"
    }
    for role in _roles():
        key = (role["metadata"]["namespace"], role["metadata"]["name"])
        assert key in bindings, f"Role {key} has no RoleBinding"
