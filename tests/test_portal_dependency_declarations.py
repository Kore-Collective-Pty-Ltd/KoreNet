"""Third-party imports in portal services must be declared as dependencies.

crm-portal imported azure.servicebus at three call sites while its
requirements.txt never declared azure-servicebus, so the package was absent from
the image and every EventBus publish failed at import with
"No module named 'azure'" — logged at WARNING and otherwise silent. ncd-portal
pinned it correctly, which is why the same code worked there.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

# Imported by portal code and satisfied by a distribution whose name differs
# from the module name.
MODULE_TO_DISTRIBUTION = {
    "azure.servicebus": "azure-servicebus",
    "azure.identity": "azure-identity",
}

PORTALS = ("crm-portal", "ncd-portal")


def _requirements(service: str) -> set[str]:
    path = ROOT / "services" / service / "requirements.txt"
    declared: set[str] = set()
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        entry = line.strip()
        if not entry or entry.startswith("#"):
            continue
        name = re.split(r"[<>=!\[;]", entry, maxsplit=1)[0].strip().lower()
        if name:
            declared.add(name)
    return declared


def _imported_modules(service: str) -> set[str]:
    found: set[str] = set()
    for source in (ROOT / "services" / service).rglob("*.py"):
        text = source.read_text(encoding="utf-8", errors="ignore")
        for module in MODULE_TO_DISTRIBUTION:
            if re.search(rf"^\s*from {re.escape(module)} import", text, re.M) or re.search(
                rf"^\s*import {re.escape(module)}\b", text, re.M
            ):
                found.add(module)
    return found


@pytest.mark.parametrize("service", PORTALS)
def test_imported_azure_modules_are_declared(service: str) -> None:
    declared = _requirements(service)
    missing = [
        f"{module} (needs '{MODULE_TO_DISTRIBUTION[module]}')"
        for module in sorted(_imported_modules(service))
        if MODULE_TO_DISTRIBUTION[module] not in declared
    ]
    assert not missing, (
        f"{service} imports modules with no matching requirement: {missing}. "
        "The import fails at runtime and the failure is only logged."
    )


def test_crm_portal_declares_service_bus() -> None:
    """crm-portal publishes to Service Bus, so the SDK must ship in its image."""
    assert "azure-servicebus" in _requirements("crm-portal")
