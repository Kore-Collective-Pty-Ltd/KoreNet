"""An RBAC manifest that nothing applies is invisible until a runbook fails in
production with a permission error. RB-KOREBRIDGE-IMAGE-READINESS-001 shipped
registered and executable with no grant in the cluster; the manifest existed and
was simply never applied.

This ratchets the gap shut: no NEW unapplied manifest may be added. The six
pre-existing ones are recorded below rather than silently tolerated.
"""

from functools import lru_cache
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
RBAC_DIR = REPO_ROOT / "deploy" / "k8s" / "mcp-runbook-executor"
SEARCH_ROOTS = (
    REPO_ROOT / ".github",
    REPO_ROOT / "Scripts",
    REPO_ROOT / "Infrastructure",
)
SEARCH_SUFFIXES = {".yml", ".yaml", ".py", ".ps1", ".sh"}

# Manifests with no applier as of 2026-09-15. Each belongs to a workstream other
# than this one; the runbooks they grant cannot execute until applied. Shrink
# this list, never grow it.
KNOWN_UNAPPLIED = {
    "rbac-argo-reconciliation-control.yaml",
    "rbac-kcm2-cardportal-rollout.yaml",
    "rbac-koremesh-default.yaml",
    "rbac-koretradex-rollout.yaml",
    "rbac-kors-prerequisite-repair.yaml",
    "rbac-teams-bot-callback-ingress-repair.yaml",
}

# The stager copies manifests into the build context; that is packaging, not applying.
NOT_AN_APPLIER = "stage-runbook-executor-context"


def _manifests() -> set[str]:
    return {path.name for path in RBAC_DIR.glob("rbac-*.yaml")}


@lru_cache(maxsize=1)
def _corpus() -> tuple[tuple[str, str], ...]:
    # Read every candidate applier once; scanning per-manifest is ~44x slower.
    entries: list[tuple[str, str]] = []
    for root in SEARCH_ROOTS:
        if not root.exists():
            continue
        for path in root.rglob("*"):
            if not path.is_file() or path.suffix not in SEARCH_SUFFIXES:
                continue
            if NOT_AN_APPLIER in path.name:
                continue
            try:
                entries.append(
                    (path.name, path.read_text(encoding="utf-8", errors="ignore"))
                )
            except OSError:
                continue
    return tuple(entries)


def _appliers(name: str) -> list[str]:
    return [filename for filename, text in _corpus() if name in text]


def test_manifest_discovery_is_not_vacuous() -> None:
    assert len(_manifests()) > 20, (
        "manifest discovery broke; the ratchet would pass trivially"
    )


def test_corpus_is_not_vacuous() -> None:
    assert len(_corpus()) > 100, (
        "applier scan found almost nothing; the ratchet would pass trivially"
    )


def test_no_new_rbac_manifest_is_left_unapplied() -> None:
    unapplied = {name for name in _manifests() if not _appliers(name)}
    regressions = sorted(unapplied - KNOWN_UNAPPLIED)
    assert not regressions, (
        "RBAC manifests that nothing applies; the runbooks they grant will fail "
        "in the cluster with a permission error: " + ", ".join(regressions)
    )


def test_ratchet_list_has_no_stale_entries() -> None:
    fixed = sorted(name for name in KNOWN_UNAPPLIED if _appliers(name))
    assert not fixed, (
        "these now have an applier and must be removed from KNOWN_UNAPPLIED so the "
        "ratchet keeps tightening: " + ", ".join(fixed)
    )


def test_korebridge_grant_is_applied_by_the_bootstrap_workflow() -> None:
    name = "rbac-korebridge-image-readiness.yaml"
    appliers = _appliers(name)
    assert appliers, f"{name} has no applier"
    assert any(
        "runbook-executor-bootstrap-rollout" in filename for filename in appliers
    ), f"{name} must be applied by the bootstrap rollout workflow"
