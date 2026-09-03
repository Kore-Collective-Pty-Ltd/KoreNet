"""Guards the CRM superadmin allowlist against repo/live drift.

AUTH_SUPERADMIN_EMAILS fully replaces _DEFAULT_SUPERADMIN_EMAILS at runtime, so the
k8s manifest is the authoritative list and must be asserted independently.
"""

import ast
import os
import re

_HERE = os.path.dirname(os.path.abspath(__file__))
_AUTH = os.path.join(_HERE, "korenet_auth.py")
_MANIFEST = os.path.join(_HERE, "k8s.yaml")

# Operators who must retain CRM superadmin access.
REQUIRED_SUPERADMINS = {
    "bryan@korenet.cloud",
    "corne@korenet.cloud",
    "shaun@korenet.cloud",
}


def _default_superadmin_emails() -> set:
    tree = ast.parse(open(_AUTH, encoding="utf-8").read())
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(
            getattr(t, "id", "") == "_DEFAULT_SUPERADMIN_EMAILS" for t in node.targets
        ):
            return {e.value for e in node.value.elts}
    raise AssertionError("_DEFAULT_SUPERADMIN_EMAILS not found")


def _manifest_emails(var_name: str) -> set:
    text = open(_MANIFEST, encoding="utf-8").read()
    match = re.search(
        r"- name:\s*" + re.escape(var_name) + r"\s*\n\s*value:\s*\"([^\"]*)\"", text
    )
    assert match, f"{var_name} not found in k8s.yaml"
    return {e.strip().lower() for e in match.group(1).split(",") if e.strip()}


def test_code_default_grants_required_superadmins():
    assert REQUIRED_SUPERADMINS <= _default_superadmin_emails()


def test_manifest_grants_required_superadmins():
    assert REQUIRED_SUPERADMINS <= _manifest_emails("AUTH_SUPERADMIN_EMAILS")


def test_admin_and_superadmin_manifest_lists_agree():
    assert _manifest_emails("AUTH_SUPERADMIN_EMAILS") == _manifest_emails(
        "CRM_ADMIN_EMAILS"
    )
