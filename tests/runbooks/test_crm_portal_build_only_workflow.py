"""Static governance tests for the CRM Portal build-only workflow."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/deploy-crm-portal.yml"


def _workflow():
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))


def test_workflow_is_manual_build_only_with_exact_confirmation():
    text = WORKFLOW.read_text(encoding="utf-8")
    workflow = _workflow()

    assert "workflow_dispatch" in workflow[True]
    assert "push" not in workflow[True]
    assert "pull_request" not in workflow[True]
    inputs = workflow[True]["workflow_dispatch"]["inputs"]
    assert set(inputs) == {"sourceSha", "confirmationPhrase"}
    assert "build-only" in workflow["jobs"]
    assert "CONFIRM BUILD ONLY: CRM-PORTAL" in text
    assert "uses: azure/login@v2" in text
    assert "id-token: write" in text


def test_receipt_resolution_refreshes_oidc_after_build():
    workflow = _workflow()
    steps = workflow["jobs"]["build-only"]["steps"]
    build = next(
        index
        for index, step in enumerate(steps)
        if "az acr build" in step.get("run", "")
    )
    resolve = next(
        index
        for index, step in enumerate(steps)
        if "az acr repository show" in step.get("run", "")
    )
    initial = next(
        step for step in steps[:build] if step.get("uses") == "azure/login@v2"
    )
    refreshes = [
        step
        for step in steps[build + 1 : resolve]
        if step.get("uses") == "azure/login@v2"
    ]
    assert (
        len(refreshes) == 1
    ), "A fresh OIDC assertion is required after the long ACR build"
    refresh = refreshes[0]
    assert refresh["with"] == initial["with"]
    assert "creds" not in refresh["with"]
    assert not refresh.get("continue-on-error", False)
    assert "if" not in refresh
    assert workflow["permissions"] == {"contents": "read", "id-token": "write"}


def test_source_binding_rules_are_declared():
    text = WORKFLOW.read_text(encoding="utf-8")

    assert "ref: ${{ inputs.sourceSha }}" in text
    assert "git fetch --no-tags origin main" in text
    assert 'CURRENT_MAIN_SHA="$(git rev-parse origin/main)"' in text
    assert 'CHECKED_OUT_SHA="$(git rev-parse HEAD)"' in text
    assert 'test "${CHECKED_OUT_SHA}" = "${SOURCE_SHA}"' in text
    assert 'git merge-base --is-ancestor "${SOURCE_SHA}" "${CURRENT_MAIN_SHA}"' in text
    # A lagging commit is only admissible when the image contents cannot differ.
    for path in (
        "services/crm-portal",
        "services/shared",
        "korenet_infrastructure",
        ".dockerignore",
    ):
        assert path in text
    assert "MAX_COMMITS_BEHIND_MAIN" in text
    assert '"sourceBinding": os.environ["SOURCE_BINDING"]' in text


def _validation_script():
    steps = _workflow()["jobs"]["build-only"]["steps"]
    step = next(
        item
        for item in steps
        if item.get("name")
        == "Validate confirmation and bind source to current origin/main"
    )
    return step["run"]


def _bash():
    candidates = [
        # The System32 "bash" on Windows is a WSL relay that cannot run these repos.
        r"C:\Program Files\Git\bin\bash.exe",
        r"C:\Program Files (x86)\Git\bin\bash.exe",
    ]
    discovered = shutil.which("bash")
    if discovered and "system32" not in discovered.lower():
        candidates.insert(0, discovered)
    for candidate in candidates:
        if Path(candidate).exists():
            return candidate
    pytest.skip("bash unavailable")


def _git(repo, *args):
    subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        env={
            **os.environ,
            "GIT_AUTHOR_NAME": "t",
            "GIT_AUTHOR_EMAIL": "t@t",
            "GIT_COMMITTER_NAME": "t",
            "GIT_COMMITTER_EMAIL": "t@t",
        },
    )


def _rev(repo, ref="HEAD"):
    return subprocess.run(
        ["git", "-C", str(repo), "rev-parse", ref],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _commit(repo, relative, body):
    target = repo / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(body, encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", f"change {relative}")
    return _rev(repo)


@pytest.fixture
def workspace(tmp_path):
    """Origin plus a clone, with a CRM commit, an unrelated commit and a side branch."""
    origin = tmp_path / "origin.git"
    seed = tmp_path / "seed"
    _git(tmp_path, "init", "--bare", "--initial-branch=main", str(origin))
    _git(tmp_path, "init", "--initial-branch=main", str(seed))

    base = _commit(seed, "services/crm-portal/app.py", "base\n")
    unrelated = _commit(seed, "KoreNet.API/Controllers/Thing.cs", "unrelated\n")
    _git(seed, "remote", "add", "origin", str(origin))
    _git(seed, "push", "origin", "main")

    _git(seed, "checkout", "-b", "side")
    unmerged = _commit(seed, "services/crm-portal/app.py", "unmerged\n")
    _git(seed, "checkout", "main")

    clone = tmp_path / "clone"
    _git(tmp_path, "clone", str(origin), str(clone))
    _git(clone, "fetch", str(seed), "side:refs/side")
    return {
        "origin": origin,
        "seed": seed,
        "clone": clone,
        "base": base,
        "unrelated": unrelated,
        "unmerged": unmerged,
    }


def _run_validation(
    workspace,
    source_sha,
    tmp_path,
    *,
    checkout=None,
    phrase="CONFIRM BUILD ONLY: CRM-PORTAL",
    max_behind="50",
):
    clone = workspace["clone"]
    _git(clone, "checkout", "--detach", checkout or source_sha)
    github_env = tmp_path / f"github_env_{source_sha[:8]}_{os.urandom(4).hex()}"
    github_env.write_text("", encoding="utf-8")
    completed = subprocess.run(
        [_bash(), "-c", _validation_script()],
        cwd=str(clone),
        capture_output=True,
        text=True,
        env={
            **os.environ,
            "SOURCE_SHA": source_sha,
            "CONFIRMATION_PHRASE": phrase,
            "EXPECTED_CONFIRMATION": "CONFIRM BUILD ONLY: CRM-PORTAL",
            "MAX_COMMITS_BEHIND_MAIN": max_behind,
            "GITHUB_ENV": str(github_env),
        },
    )
    return completed, github_env.read_text(encoding="utf-8")


def test_current_main_and_image_identical_sources_are_accepted(workspace, tmp_path):
    current_main = _rev(workspace["clone"], "origin/main")

    exact, exported = _run_validation(workspace, current_main, tmp_path)
    assert exact.returncode == 0, exact.stderr
    assert "SOURCE_BINDING=CURRENT_MAIN" in exported

    # Lags main by one unrelated commit, so the built image is identical.
    lagging, exported = _run_validation(workspace, workspace["base"], tmp_path)
    assert lagging.returncode == 0, lagging.stderr
    assert "SOURCE_BINDING=IMAGE_IDENTICAL_TO_MAIN" in exported
    assert f"SOURCE_SHA={workspace['base']}" in exported


def test_changed_build_inputs_and_ungoverned_sources_are_refused(workspace, tmp_path):
    clone = workspace["clone"]

    # Drift inside an image path must refuse the stale commit.
    _git(workspace["seed"], "checkout", "main")
    _commit(workspace["seed"], "services/crm-portal/app.py", "changed\n")
    _git(workspace["seed"], "push", "origin", "main")
    _git(clone, "fetch", "origin", "main")

    drifted, _ = _run_validation(workspace, workspace["base"], tmp_path)
    assert drifted.returncode != 0
    assert "services/crm-portal/app.py" in drifted.stdout + drifted.stderr

    wrong_phrase, _ = _run_validation(
        workspace,
        _rev(clone, "origin/main"),
        tmp_path,
        phrase="CONFIRM BUILD ONLY: crm-portal",
    )
    assert wrong_phrase.returncode != 0

    unmerged, _ = _run_validation(workspace, workspace["unmerged"], tmp_path)
    assert unmerged.returncode != 0

    mismatched, _ = _run_validation(
        workspace, workspace["base"], tmp_path, checkout=_rev(clone, "origin/main")
    )
    assert mismatched.returncode != 0

    stale, _ = _run_validation(workspace, workspace["base"], tmp_path, max_behind="0")
    assert stale.returncode != 0


def _declared_build_input_paths():
    """The path set the workflow diffs when admitting a lagging commit."""
    text = WORKFLOW.read_text(encoding="utf-8")
    body = text.split("BUILD_INPUT_PATHS=(", 1)[1].split(")", 1)[0]
    return {line.strip() for line in body.splitlines() if line.strip()}


def _dockerfile_source_paths():
    """Repo-relative paths COPYed into the image from the build context."""
    dockerfile = (ROOT / "services/crm-portal/Dockerfile").read_text(encoding="utf-8")
    sources = set()
    for line in dockerfile.splitlines():
        stripped = line.strip()
        if not stripped.upper().startswith("COPY "):
            continue
        parts = stripped.split()[1:]
        # "--from=<stage>" copies come from an earlier image, not the repo.
        if any(part.startswith("--from=") for part in parts):
            continue
        sources.update(part for part in parts[:-1] if not part.startswith("--"))
    return sources


def test_guard_covers_every_path_the_dockerfile_bakes_into_the_image():
    """A new COPY must not silently escape the drift check.

    The lagging-commit path claims the image "cannot differ". That holds only
    while every build-context source is diffed, so the guard is derived from the
    Dockerfile rather than trusted to stay in sync by hand.
    """
    declared = _declared_build_input_paths()
    uncovered = []
    for source in _dockerfile_source_paths():
        normalised = source.rstrip("/")
        if not any(
            normalised == path or normalised.startswith(f"{path}/") for path in declared
        ):
            uncovered.append(source)

    assert not uncovered, (
        f"Dockerfile COPYs {uncovered} into the image, but the workflow's "
        f"BUILD_INPUT_PATHS {sorted(declared)} does not diff them. A lagging "
        "commit could build a different image than main."
    )
    # The context filter changes what is shipped without any COPY line changing.
    assert ".dockerignore" in declared


def test_guard_excludes_the_inert_workflow_copy():
    """The executed definition is always main's, so diffing it only misfires."""
    assert (
        ".github/workflows/deploy-crm-portal.yml" not in _declared_build_input_paths()
    )
    assert "deploy-crm-portal.yml" not in _dockerfile_source_paths()


def test_build_uses_only_sha_tag_and_emits_immutable_digest_receipt():
    text = WORKFLOW.read_text(encoding="utf-8")

    assert '--image "${IMAGE}:${SOURCE_SHA}"' in text
    assert ":latest" not in text
    assert text.count("az acr repository show") == 1
    assert "sha256:[a-f0-9]{64}" in text
    assert '"sourceSha": source_sha' in text
    assert "crm-portal@{digest}" in text
    assert '"deploymentPerformed": False' in text
    assert "actions/upload-artifact@v4" in text
    assert "retention-days: 90" in text


def test_workflow_has_no_cluster_or_deployment_surface():
    text = WORKFLOW.read_text(encoding="utf-8").lower()

    assert "kubectl" not in text
    assert "az aks" not in text
    assert "helm " not in text
    assert "argocd" not in text
    assert "flux reconcile" not in text
    assert "set image" not in text
    assert "rollout status" not in text


def test_embedded_receipt_python_compiles_after_yaml_parsing():
    steps = _workflow()["jobs"]["build-only"]["steps"]
    resolve_step = next(
        step
        for step in steps
        if step.get("name") == "Resolve immutable digest and emit receipt"
    )
    run = resolve_step["run"]
    _, after_marker = run.split("python - <<'PY'\n", 1)
    embedded_python, _ = after_marker.split("\nPY\n", 1)

    compile(embedded_python, "crm-portal-build-receipt", "exec")
