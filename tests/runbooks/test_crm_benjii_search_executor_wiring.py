from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INDEX = ROOT / "Tools" / "runbook-executor" / "src" / "index.ts"
DOCKERFILE = ROOT / "Tools" / "runbook-executor" / "Dockerfile"
PAYLOAD_MANIFEST = ROOT / "Tools" / "runbook-executor" / "runtime-payload-manifest.txt"
SCRIPT = ROOT / "Scripts" / "rb_crm_benjii_search_rollout_001.py"
SPEC = ROOT / "config" / "runbooks" / "RB-CRM-BENJII-SEARCH-ROLLOUT-001.yaml"

APPROVED_DIGEST = "eca5cadbafb85ff341d460848e791291a49c6c1981b67c0d50696236f7d67b93"
STALE_DIGEST = "ea66673bb4809ced79c24b9a9a2828d7affeaebf2f773b9d861b5cb8bdcb9569"
SOURCE_COMMIT = "df659d754dd79dd61d61bef60951badca64a815f"
BUILD_RUN = (
    "https://github.com/Kore-Collective-Pty-Ltd/KoreNet/actions/runs/31657149880"
)


def test_executor_registers_and_dispatches_crm_rollout():
    text = INDEX.read_text(encoding="utf-8")
    runbook_id = "RB-CRM-BENJII-SEARCH-ROLLOUT-001"
    assert text.count(runbook_id) >= 3
    assert "RUNBOOK_DISABLE_CRM_BENJII_SEARCH_ROLLOUT" in text
    assert "Scripts/rb_crm_benjii_search_rollout_001.py" in text
    assert "pnrPreflightRequired: true" in text
    assert "approvalEnvelopeRequired: true" in text


def test_executor_image_contains_crm_rollout_inputs():
    # The executor image stages its runtime payload from a curated manifest
    # (one layer) instead of per-file Dockerfile COPY instructions.
    dockerfile = DOCKERFILE.read_text(encoding="utf-8")
    manifest = PAYLOAD_MANIFEST.read_text(encoding="utf-8").splitlines()
    assert "COPY Tools/runbook-executor/runtime-payload-manifest.txt" in dockerfile
    assert "COPY --from=payload-assembler /payload/ ./" in dockerfile
    assert (
        "Scripts/rb_crm_benjii_search_rollout_001.py"
        "|Scripts/rb_crm_benjii_search_rollout_001.py"
    ) in manifest
    assert (
        "config/runbooks/RB-CRM-BENJII-SEARCH-ROLLOUT-001.yaml"
        "|config/runbooks/RB-CRM-BENJII-SEARCH-ROLLOUT-001.yaml"
    ) in manifest


def test_crm_rollout_is_bound_to_approved_build_receipt():
    script = SCRIPT.read_text(encoding="utf-8")
    spec = SPEC.read_text(encoding="utf-8")

    assert APPROVED_DIGEST in script
    assert APPROVED_DIGEST in spec
    assert STALE_DIGEST not in script
    assert STALE_DIGEST not in spec
    assert SOURCE_COMMIT in spec
    assert BUILD_RUN in spec
