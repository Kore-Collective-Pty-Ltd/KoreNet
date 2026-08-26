from pathlib import Path


ROOT = Path(__file__).parents[1]
DOCKERIGNORE = ROOT / ".dockerignore"
HOST_PROJECT = (
    ROOT
    / "src"
    / "modules"
    / "KoreNet.Approvals"
    / "KoreNet.Approvals.Host"
    / "KoreNet.Approvals.Host.csproj"
)
PROOF_PATH = "artifacts/isin_registration_proof_20260424T121636Z.json"


def _rules() -> list[str]:
    return [
        line.strip()
        for line in DOCKERIGNORE.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]


def test_approvals_proof_is_the_only_final_artifact_reinclude():
    assert _rules()[-3:] == [
        "!artifacts/",
        "artifacts/*",
        f"!{PROOF_PATH}",
    ]


def test_approvals_host_dependency_exists_and_matches_allowlist():
    assert (ROOT / PROOF_PATH).is_file()
    assert PROOF_PATH.replace("/", "\\") in HOST_PROJECT.read_text(encoding="utf-8")