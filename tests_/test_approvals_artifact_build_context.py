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
HOST_DOCKERFILE = HOST_PROJECT.with_name("Dockerfile")
PROOF_PATH = "artifacts/isin_registration_proof_20260424T121636Z.json"


def _rules() -> list[str]:
    return [
        line.strip()
        for line in DOCKERIGNORE.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]


def test_approvals_proof_is_the_only_final_artifact_reinclude():
    rules = _rules()
    artifact_rules = [rule for rule in rules if rule.lstrip("!").startswith("artifacts/")]
    assert artifact_rules[-3:] == [
        "!artifacts/",
        "artifacts/*",
        f"!{PROOF_PATH}",
    ]
    reset = max(index for index, rule in enumerate(rules) if rule == "artifacts/*")
    assert [rule for rule in rules[reset + 1:] if rule.startswith("!artifacts/")] == [f"!{PROOF_PATH}"]


def test_approvals_host_dependency_exists_and_matches_allowlist():
    assert (ROOT / PROOF_PATH).is_file()
    assert PROOF_PATH.replace("/", "\\") in HOST_PROJECT.read_text(encoding="utf-8")


def test_approvals_host_runs_as_non_root_runtime_user():
    dockerfile = HOST_DOCKERFILE.read_text(encoding="utf-8")

    assert "FROM base AS final" in dockerfile
    assert "\nUSER app\n" in dockerfile