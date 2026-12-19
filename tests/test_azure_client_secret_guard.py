"""AZURE_CLIENT_SECRET must not reach a workload-identity pod.

DefaultAzureCredential tries EnvironmentCredential before WorkloadIdentityCredential
and activates as soon as AZURE_CLIENT_ID + AZURE_TENANT_ID + AZURE_CLIENT_SECRET are
all present and non-empty. A chart that binds AZURE_CLIENT_SECRET unconditionally
therefore takes the pod off workload identity and authenticates it as whatever app
owns that secret.

That is not hypothetical: korenet-akskoreneet-koreorchestrator restarted 883 times
after its binding moved from an empty key to a populated one, because
PerpetualAccountSyncWorker then got a 401 from Fabric. The container exits 0 - an
unhandled BackgroundService exception stops the .NET host - so it never appears in
a CrashLoopBackOff count.

charts/monetary-v2-evidence already models the correct pattern: the binding lives in the
{{- else }} arm of {{- if .Values.workloadIdentity.enabled }}, so it renders only
when workload identity is off.

This is a ratchet over a pre-existing population, not an approval of it.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CHARTS = "Infrastructure/helm/korenet-umbrella/charts"
BASELINE = REPO / "config" / "provenance" / "azure-client-secret-baseline.txt"

BINDING = re.compile(r"-\s*name:\s*AZURE_CLIENT_SECRET\b")
# Accepts both `.Values.workloadIdentity.enabled` and the nil-safe form
# `(.Values.workloadIdentity | default dict).enabled`; both gate the same flag.
GUARD_OPEN = re.compile(
    r"\{\{-?\s*if\s+(?:\(\s*\.Values\.workloadIdentity\s*\|\s*default\s+dict\s*\)|\.Values\.workloadIdentity)\.enabled\s*-?\}\}"
)
GUARD_ELSE = re.compile(r"\{\{-?\s*else\s*-?\}\}")
GUARD_END = re.compile(r"\{\{-?\s*end\s*-?\}\}")
# An entry with no value (or value: "") clears an envFrom-supplied secret, which
# keeps the pod on workload identity rather than taking it off.
SETS_VALUE = re.compile(r"[ \t]*\n[ \t]+(?:valueFrom:|value:[ \t]*(?!\"\"|''|$)\S)")


def _tracked_chart_files() -> list[str]:
    out = subprocess.run(
        ["git", "grep", "-l", "AZURE_CLIENT_SECRET", "HEAD", "--", f"{CHARTS}/*"],
        cwd=REPO,
        capture_output=True,
        text=True,
    ).stdout
    return [line.split(":", 1)[1] for line in out.splitlines() if ":" in line]


def _blob(path: str) -> str:
    return subprocess.run(
        ["git", "show", f"HEAD:{path}"], cwd=REPO, capture_output=True, text=True
    ).stdout


def _subchart(path: str) -> str:
    parts = path.split("/")
    return parts[4] if len(parts) > 4 else path


def _is_guarded(blob: str, index: int) -> bool:
    """True when the binding sits in the else-arm of a workloadIdentity.enabled if."""
    before = blob[:index]
    opens = [m.start() for m in GUARD_OPEN.finditer(before)]
    if not opens:
        return False
    last_open = opens[-1]
    if GUARD_END.search(before, last_open):
        return False
    return bool(GUARD_ELSE.search(before, last_open))


def unguarded_subcharts() -> dict[str, int]:
    found: dict[str, int] = {}
    for path in _tracked_chart_files():
        blob = _blob(path)
        for match in BINDING.finditer(blob):
            if not SETS_VALUE.match(blob, match.end()):
                continue
            if not _is_guarded(blob, match.start()):
                found[_subchart(path)] = found.get(_subchart(path), 0) + 1
    return found


def _baseline() -> set[str]:
    lines = BASELINE.read_text(encoding="utf-8").splitlines()
    return {l.strip() for l in lines if l.strip() and not l.startswith("#")}


def test_scanner_still_finds_bindings():
    """A scan that matches nothing would pass every other assertion vacuously."""
    files = _tracked_chart_files()
    assert (
        len(files) > 50
    ), f"only {len(files)} charts mention AZURE_CLIENT_SECRET; the scan has probably broken"


<<<<<<< origin/main
def test_monetary_v2_evidence_models_the_guarded_pattern():
    """The positive fixture. If this regresses, the guard itself is meaningless."""
    path = f"{CHARTS}/monetary-v2-evidence/templates/deployment.yaml"
    blob = _blob(path)
    assert blob, f"missing {path}"
    matches = list(BINDING.finditer(blob))
    assert (
        matches
    ), "monetary-v2-evidence no longer binds AZURE_CLIENT_SECRET; re-point this fixture"
    assert all(
        _is_guarded(blob, m.start()) for m in matches
    ), "monetary-v2-evidence's AZURE_CLIENT_SECRET left the workloadIdentity.enabled else-arm"
    assert (
        "monetary-v2-evidence" not in unguarded_subcharts()
    ), "monetary-v2-evidence must stay the worked example of the guarded pattern"
=======
def test_korenet_api_models_the_guarded_pattern():
    """The positive fixture. If this regresses, the guard itself is meaningless."""
    path = f"{CHARTS}/omega-engine/templates/deployment.yaml"
    blob = _blob(path)
    assert blob, f"missing {path}"
    matches = list(BINDING.finditer(blob))
    assert (
        matches
    ), "omega-engine no longer binds AZURE_CLIENT_SECRET; re-point this fixture"
    assert all(
        _is_guarded(blob, m.start()) for m in matches
    ), "omega-engine's AZURE_CLIENT_SECRET left the workloadIdentity.enabled else-arm"
    assert (
        "omega-engine" not in unguarded_subcharts()
    ), "omega-engine must stay the worked example of the guarded pattern"
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f


def test_clearing_entry_is_not_a_binding():
    blob = (
        "env:\n  - name: AZURE_CLIENT_SECRET\n  - name: AZURE_CLIENT_ID\n"
        '  - name: AZURE_CLIENT_SECRET\n    value: ""\n'
        "  - name: AZURE_CLIENT_SECRET\n    valueFrom:\n      secretKeyRef: {}\n"
        "  - name: AZURE_CLIENT_SECRET\n    value: s3cr3t\n"
    )
    setting = [m for m in BINDING.finditer(blob) if SETS_VALUE.match(blob, m.end())]
    assert len(setting) == 2


def test_no_new_unguarded_azure_client_secret():
    found = unguarded_subcharts()
    baseline = _baseline()
    offenders = sorted(set(found) - baseline)

    assert not offenders, (
        "these charts bind AZURE_CLIENT_SECRET outside a workloadIdentity.enabled "
        "guard, which takes the pod off workload identity:\n  "
        + "\n  ".join(offenders)
        + "\n\nWrap it as charts/monetary-v2-evidence/templates/deployment.yaml does:\n"
        "  {{- if .Values.workloadIdentity.enabled }} ... {{- else }} "
        "AZURE_CLIENT_SECRET ... {{- end }}\n"
        "Do not add to the baseline to silence this."
    )


def test_baseline_has_no_stale_entries():
    """A chart that has been fixed must leave the baseline, so it cannot regress unseen."""
    stale = sorted(_baseline() - set(unguarded_subcharts()))
    assert not stale, (
        "these charts no longer bind AZURE_CLIENT_SECRET unguarded; remove them from "
        + f"{BASELINE.name}:\n  "
        + "\n  ".join(stale)
    )
