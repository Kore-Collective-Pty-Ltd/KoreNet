"""One Entra application backs 234 of the 301 ServiceAccounts in the cluster.

`806affba-91cf-427b-b5bd-2442e24b4961` ("KoreNet Email Service") holds Key Vault
Secrets Officer, Service Bus Data Sender and Receiver on the namespace carrying the
payment and settlement error topics, and the Microsoft Graph application permissions
Mail.Send, Mail.ReadWrite and User.ReadWrite.All. Any workload holding it holds all
of that. The next most-used identity covers six ServiceAccounts.

The concentration came from out-of-band annotation rather than committed source, so
this cannot undo it. What it can do is stop the repository contributing: no NEW
deployment artifact may hardcode that identity. The existing references are recorded
below rather than silently tolerated. Shrink this list, never grow it.
"""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SHARED_CLIENT_ID = "806affba-91cf-427b-b5bd-2442e24b4961"

SEARCH_ROOTS = (
    REPO_ROOT / "Infrastructure",
    REPO_ROOT / "deploy",
    REPO_ROOT / "k8s",
    REPO_ROOT / "charts",
)
SEARCH_SUFFIXES = {".yml", ".yaml", ".json"}

# Chart sources that would re-stamp the shared identity on the next deploy.
KNOWN_CHART_SOURCES = {
    "Infrastructure/helm/benjii-prime/values-production.yaml",
    "Infrastructure/helm/korenet-umbrella/charts/cryptohost/values.yaml",
    "Infrastructure/helm/korenet-umbrella/values-prod.yaml",
}

# Captured live state, not a source of truth. Present because the cluster is in this
# condition, so these will keep matching until the estate is remediated.
KNOWN_LIVE_EXPORTS = {
    "Infrastructure/k8s/live-export-korenet-api-default.yaml",
    "deploy/staging/prod-deploy.yaml",
    "deploy/staging/prod-statefulset.yaml",
    # Live-state export snapshot of the cluster (moved under rendered/ in #8749
    # so it no longer registers as a workload owner). Captures the estate as it
    # is; keeps matching until the live estate is remediated.
    "deploy/k8s/rendered/remediated-deployments.yaml",
}

KNOWN_REFERENCES = KNOWN_CHART_SOURCES | KNOWN_LIVE_EXPORTS


def _relative(path: Path) -> str:
    return path.relative_to(REPO_ROOT).as_posix()


def _referencing_files() -> set[str]:
    found: set[str] = set()
    for root in SEARCH_ROOTS:
        if not root.is_dir():
            continue
        for path in root.rglob("*"):
            if not path.is_file() or path.suffix.lower() not in SEARCH_SUFFIXES:
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            if SHARED_CLIENT_ID in text:
                found.add(_relative(path))
    return found


def test_no_new_deployment_artifact_hardcodes_the_shared_identity() -> None:
    unexpected = sorted(_referencing_files() - KNOWN_REFERENCES)
    assert not unexpected, (
        "These deployment artifacts hardcode the shared workload identity "
        f"{SHARED_CLIENT_ID}, which grants Key Vault secret write, Service Bus "
        "send/receive and tenant-wide Graph Mail.Send and User.ReadWrite.All:\n  "
        + "\n  ".join(unexpected)
        + "\nGive the workload its own identity with only the permissions it needs."
    )


def test_known_references_are_not_stale() -> None:
    present = _referencing_files()
    stale = sorted(entry for entry in KNOWN_REFERENCES if entry not in present)
    assert not stale, (
        "These entries no longer reference the shared identity. Remove them so the "
        "list keeps shrinking:\n  " + "\n  ".join(stale)
    )


def test_rendered_rollout_is_scanned_without_an_exception(tmp_path, monkeypatch):
    root = tmp_path / "Infrastructure"
    artifact = root / "helm/korenet-umbrella/rendered.yaml"
    artifact.parent.mkdir(parents=True)
    artifact.write_text(SHARED_CLIENT_ID, encoding="utf-8")
    monkeypatch.setattr(__name__ + ".REPO_ROOT", tmp_path)
    monkeypatch.setattr(__name__ + ".SEARCH_ROOTS", (root,))
    relative = artifact.relative_to(tmp_path).as_posix()
    assert relative in _referencing_files()
    assert relative not in KNOWN_REFERENCES
