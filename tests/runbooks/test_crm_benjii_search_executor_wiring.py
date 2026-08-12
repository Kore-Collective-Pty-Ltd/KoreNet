from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INDEX = ROOT / "Tools" / "runbook-executor" / "src" / "index.ts"
DOCKERFILE = ROOT / "Tools" / "runbook-executor" / "Dockerfile"
SCRIPT = ROOT / "Scripts" / "rb_crm_benjii_search_rollout_001.py"
SPEC = ROOT / "config" / "runbooks" / "RB-CRM-BENJII-SEARCH-ROLLOUT-001.yaml"

APPROVED_DIGEST = "ea66673bb4809ced79c24b9a9a2828d7affeaebf2f773b9d861b5cb8bdcb9569"
STALE_DIGEST = "eed799187e867cdc08dbc002e31a97e58e20cdabbe2d0ebcae260821df61eba0"
SOURCE_COMMIT = "2c4f52cb17d1b660274efea90958b94824bad2a9"
BUILD_RUN = "https://github.com/Kore-Collective-Pty-Ltd/KoreNet/actions/runs/31622418554"


def test_executor_registers_and_dispatches_crm_rollout():
    text = INDEX.read_text(encoding="utf-8")
    runbook_id = "RB-CRM-BENJII-SEARCH-ROLLOUT-001"
    assert text.count(runbook_id) >= 3
    assert "RUNBOOK_DISABLE_CRM_BENJII_SEARCH_ROLLOUT" in text
    assert "Scripts/rb_crm_benjii_search_rollout_001.py" in text
    assert "pnrPreflightRequired: true" in text
    assert "approvalEnvelopeRequired: true" in text


def test_executor_image_contains_crm_rollout_inputs():
    text = DOCKERFILE.read_text(encoding="utf-8")
    assert "COPY Scripts/rb_crm_benjii_search_rollout_001.py" in text
    assert "COPY config/runbooks/RB-CRM-BENJII-SEARCH-ROLLOUT-001.yaml" in text


def test_crm_rollout_is_bound_to_approved_build_receipt():
    script = SCRIPT.read_text(encoding="utf-8")
    spec = SPEC.read_text(encoding="utf-8")

    assert APPROVED_DIGEST in script
    assert APPROVED_DIGEST in spec
    assert STALE_DIGEST not in script
    assert STALE_DIGEST not in spec
    assert SOURCE_COMMIT in spec
    assert BUILD_RUN in spec
