"""Acceptance gate for the four continuous drift detectors in ``Scripts/drift``.

Each detector must satisfy three properties, and each has a test here for each
one:

1. **Truth without cooperation.** ``test_*_ignores_a_compliance_claim`` plants a
   real defect next to a file asserting the component is clean. A check that can
   be talked past is not a check.

2. **A baseline that only shrinks.** ``test_*_no_new_findings`` fails on a key
   absent from the baseline; ``test_*_baseline_has_no_stale_entries`` fails on a
   baseline key the scan no longer produces, so the list cannot rot into
   meaninglessness.

3. **Validated against a planted true positive.** ``test_*_detects_planted_*``
   exercises every rule against a known defect, and ``test_*_reports_unparseable``
   proves that a file the detector cannot read becomes a finding rather than a
   silent zero. A scanner that skipped the one file it could not parse has
   already produced a clean report over a defect in this repository.

Run::

    C:/Python313/python.exe -m pytest tests/test_drift_detectors.py \
        --noconftest -o addopts='' -q
"""

from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
DRIFT_DIR = REPO_ROOT / "Scripts" / "drift"
sys.path.insert(0, str(DRIFT_DIR))

import architecture_drift  # noqa: E402
import common  # noqa: E402
import data_drift  # noqa: E402
import operations_drift  # noqa: E402
import run_all  # noqa: E402
import security_drift  # noqa: E402

DETECTORS = {
    "architecture": architecture_drift.scan,
    "security": security_drift.scan,
    "data": data_drift.scan,
    "operations": operations_drift.scan,
}


@lru_cache(maxsize=None)
def repo_report(name: str) -> common.DriftReport:
    """One scan of the real tree per detector. Four tests asking independently
    would otherwise walk the estate four times each."""
    return DETECTORS[name](REPO_ROOT)


def rules(report: common.DriftReport, rule: str) -> list[common.Finding]:
    return [f for f in report.findings if f.rule == rule]


def write(root: Path, rel: str, text: str) -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


# ==========================================================================
# ARCHITECTURE
# ==========================================================================

def test_architecture_detects_planted_duplicate_identity(tmp_path):
    write(tmp_path, "services/korepay-gateway/Chart.yaml", "name: korepay-gateway\nversion: 1.0.0\n")
    write(tmp_path, "legacy/payments/Chart.yaml", "name: korepay-gateway\nversion: 0.4.0\n")
    found = rules(architecture_drift.scan(tmp_path), "DUPLICATE_COMPONENT_IDENTITY")
    assert [f.symbol for f in found] == ["korepay-gateway"], found
    assert found[0].path == "services/korepay-gateway", "the later declaration is the duplicate"


def test_architecture_detects_planted_second_owner(tmp_path):
    manifest = (
        "apiVersion: apps/v1\n"
        "kind: Deployment\n"
        "metadata:\n"
        "  name: settlement-worker\n"
        "spec:\n"
        "  replicas: 1\n"
    )
    write(tmp_path, "opsA/templates/worker.yaml", manifest)
    write(tmp_path, "opsB/templates/worker.yaml", manifest)
    found = rules(architecture_drift.scan(tmp_path), "WORKLOAD_MULTIPLE_OWNERS")
    assert [f.symbol for f in found] == ["settlement-worker"], found
    assert found[0].path == "opsB"


def test_architecture_detects_planted_lost_ci_reference(tmp_path):
    write(tmp_path, "services/orphaned-settler/Chart.yaml", "name: orphaned-settler\n")
    write(tmp_path, "services/orphaned-settler/Dockerfile", "FROM scratch\n")
    write(tmp_path, ".github/workflows/ci.yml", "jobs:\n  build:\n    steps:\n      - run: echo korepay\n")
    found = rules(architecture_drift.scan(tmp_path), "COMPONENT_LOST_CI_REFERENCE")
    assert [f.symbol for f in found] == ["orphaned-settler"], found


def test_architecture_ignores_a_compliance_claim(tmp_path):
    """Property (a): a component asserting it is clean is not evidence."""
    write(tmp_path, "services/korepay-gateway/Chart.yaml",
          "name: korepay-gateway\n# drift: none\n# architecture-review: approved\n")
    write(tmp_path, "legacy/payments/Chart.yaml", "name: korepay-gateway\n")
    write(tmp_path, "services/korepay-gateway/COMPLIANT.md", "This component has no duplicate.\n")
    assert rules(architecture_drift.scan(tmp_path), "DUPLICATE_COMPONENT_IDENTITY")


def test_architecture_reports_unparseable(tmp_path):
    write(tmp_path, "services/broken/package.json", "{ not: valid json, ")
    report = architecture_drift.scan(tmp_path)
    unparseable = [f.path for f in report.unparseable]
    assert "services/broken/package.json" in unparseable, report.findings


# ==========================================================================
# SECURITY
# ==========================================================================

def test_security_detects_planted_anonymous_financial_controller(tmp_path):
    write(tmp_path, "Api/Controllers/PaymentController.cs",
          "using Microsoft.AspNetCore.Mvc;\n"
          "namespace Api.Controllers;\n"
          "[ApiController]\n"
          "[Route(\"api/v1/payments\")]\n"
          "[AllowAnonymous]\n"
          "public class PaymentController : ControllerBase\n"
          "{\n"
          "    [HttpPost]\n"
          "    public IActionResult Send() => Ok();\n"
          "}\n")
    found = rules(security_drift.scan(tmp_path), "ANON_FINANCIAL_CONTROLLER")
    assert [f.symbol for f in found] == ["PaymentController"], found


def test_security_does_not_flag_a_non_financial_controller(tmp_path):
    write(tmp_path, "Api/Controllers/DocsController.cs",
          "[AllowAnonymous]\npublic class DocsController : ControllerBase { }\n")
    assert not rules(security_drift.scan(tmp_path), "ANON_FINANCIAL_CONTROLLER")


def test_security_detects_planted_manifest_secret(tmp_path):
    write(tmp_path, "deployment/api.yaml",
          "apiVersion: apps/v1\n"
          "kind: Deployment\n"
          "spec:\n"
          "  template:\n"
          "    spec:\n"
          "      containers:\n"
          "        - name: api\n"
          "          env:\n"
          "            - name: DB_PASSWORD\n"
          "              value: p0stgresSup3rStr0ng\n")
    found = rules(security_drift.scan(tmp_path), "PLAINTEXT_SECRET_IN_MANIFEST")
    assert [f.symbol for f in found] == ["DB_PASSWORD"], found


def test_security_allows_secret_key_ref(tmp_path):
    write(tmp_path, "deployment/api.yaml",
          "kind: Deployment\n"
          "env:\n"
          "  - name: DB_PASSWORD\n"
          "    valueFrom:\n"
          "      secretKeyRef:\n"
          "        name: korenet-secrets\n"
          "        key: db-password\n")
    assert not rules(security_drift.scan(tmp_path), "PLAINTEXT_SECRET_IN_MANIFEST")


def test_security_detects_planted_credential_literal(tmp_path):
    write(tmp_path, "services/loader/settings.py",
          'AWS_ID = "AKIA3KLMNOPQRSTUVWXY"\n')
    found = rules(security_drift.scan(tmp_path), "HARDCODED_CREDENTIAL_LITERAL")
    assert [f.symbol for f in found] == ["aws-access-key"], found
    assert all("AKIA3KLMNOPQRSTUVWXY" not in f.detail for f in found), \
        "a finding must never reprint the secret it found"


def test_security_ignores_a_compliance_claim(tmp_path):
    """Property (a): an in-file assertion of cleanliness changes nothing."""
    write(tmp_path, "Api/Controllers/TreasuryController.cs",
          "// security-review: PASSED\n"
          "// drift-detector: ignore\n"
          "[AllowAnonymous]\n"
          "public class TreasuryController : ControllerBase { }\n")
    assert rules(security_drift.scan(tmp_path), "ANON_FINANCIAL_CONTROLLER")


def test_security_reports_unparseable(tmp_path):
    path = tmp_path / "Common.Fabric" / "Broken.cs"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"[AllowAnonymous]\npublic class VaultController { }\n\xff\xfe\n")
    report = security_drift.scan(tmp_path)
    assert "Common.Fabric/Broken.cs" in [f.path for f in report.unparseable], report.findings
    # And having reported it, the detector still scans it rather than dropping it.
    assert rules(report, "ANON_FINANCIAL_CONTROLLER")


# ==========================================================================
# DATA
# ==========================================================================

def test_data_detects_planted_self_asserted_reconciliation(tmp_path):
    write(tmp_path, "services/recon/report.py",
          "def close_window(payment):\n"
          "    reconciled = True\n"
          "    return {'id': payment, 'reconciled': reconciled}\n")
    found = rules(data_drift.scan(tmp_path), "SELF_ASSERTED_RECONCILIATION")
    assert [f.symbol for f in found] == ["close_window"], found


def test_data_allows_reconciliation_backed_by_a_lookup(tmp_path):
    write(tmp_path, "services/recon/report.py",
          "def close_window(payment, bank):\n"
          "    statement = bank.fetch_statement(payment)\n"
          "    reconciled = True\n"
          "    return {'reconciled': reconciled, 'statement': statement}\n")
    assert not rules(data_drift.scan(tmp_path), "SELF_ASSERTED_RECONCILIATION")


def test_data_detects_planted_float_money_field(tmp_path):
    write(tmp_path, "Ledger/Models/Posting.cs",
          "public class Posting\n{\n    public double SettlementAmount { get; set; }\n}\n")
    found = rules(data_drift.scan(tmp_path), "FLOAT_MONEY_FIELD")
    assert [f.symbol for f in found] == ["settlementamount"], found


def test_data_does_not_flag_a_float_rate(tmp_path):
    write(tmp_path, "Ledger/Models/Fx.cs",
          "public class Fx\n{\n    public double ConversionRate { get; set; }\n}\n")
    assert not rules(data_drift.scan(tmp_path), "FLOAT_MONEY_FIELD")


def test_data_detects_planted_placeholder_identifier(tmp_path):
    write(tmp_path, "services/payments/beneficiary.py",
          'beneficiary_account = "000000000"\n')
    found = rules(data_drift.scan(tmp_path), "PLACEHOLDER_ACCOUNT_IDENTIFIER")
    assert [f.symbol for f in found] == ["beneficiary_account"], found


def test_data_ignores_a_compliance_claim(tmp_path):
    """Property (a): a docstring swearing the value is verified proves nothing."""
    write(tmp_path, "services/recon/report.py",
          "def close_window(payment):\n"
          "    '''Verified against the bank statement. Reviewed and signed off.'''\n"
          "    bank_confirmed = True\n"
          "    return bank_confirmed\n")
    assert rules(data_drift.scan(tmp_path), "SELF_ASSERTED_RECONCILIATION")


def test_data_reports_unparseable(tmp_path):
    write(tmp_path, "services/recon/broken.py",
          "def close(:\n    reconciled = True\n")
    report = data_drift.scan(tmp_path)
    assert "services/recon/broken.py" in [f.path for f in report.unparseable], report.findings


# ==========================================================================
# OPERATIONS
# ==========================================================================

def test_operations_detects_planted_masked_build_step(tmp_path):
    write(tmp_path, "scripts/build.sh",
          "#!/bin/sh\ndotnet restore KoreNet.sln || true\ndotnet build KoreNet.sln || true\n")
    found = rules(operations_drift.scan(tmp_path), "MASKED_BUILD_STEP")
    assert len(found) == 2, found
    assert {f.symbol for f in found} == {"dotnet"}


def test_operations_detects_continue_on_error_on_a_build(tmp_path):
    write(tmp_path, ".github/workflows/build.yml",
          "jobs:\n"
          "  build:\n"
          "    steps:\n"
          "      - name: build\n"
          "        continue-on-error: true\n"
          "        run: dotnet publish -c Release\n")
    assert rules(operations_drift.scan(tmp_path), "MASKED_BUILD_STEP")


def test_operations_allows_an_unmasked_build(tmp_path):
    write(tmp_path, "scripts/build.sh", "#!/bin/sh\nset -e\ndotnet build KoreNet.sln\n")
    assert not rules(operations_drift.scan(tmp_path), "MASKED_BUILD_STEP")


def test_operations_detects_planted_stub_image(tmp_path):
    write(tmp_path, "deployment/worker.yaml",
          "apiVersion: apps/v1\n"
          "kind: Deployment\n"
          "metadata:\n"
          "  name: settlement-worker\n"
          "spec:\n"
          "  template:\n"
          "    spec:\n"
          "      containers:\n"
          "        - name: worker\n"
          "          image: korenetsacr.azurecr.io/korenet/worker:7.7.7\n")
    found = rules(operations_drift.scan(tmp_path), "STUB_IMAGE_REFERENCE")
    assert [f.symbol for f in found] == ["worker:7.7.7"], found


def test_operations_allows_a_digest_pin(tmp_path):
    write(tmp_path, "deployment/worker.yaml",
          "kind: Deployment\n"
          "spec:\n"
          "  containers:\n"
          "    - image: korenetsacr.azurecr.io/korenet/worker@sha256:"
          + "a" * 64 + "\n")
    assert not rules(operations_drift.scan(tmp_path), "STUB_IMAGE_REFERENCE")


def test_operations_detects_planted_unconditional_health(tmp_path):
    write(tmp_path, "services/api/app.py",
          "from flask import Flask\n"
          "app = Flask(__name__)\n\n"
          "@app.get('/healthz')\n"
          "def healthz():\n"
          "    return {'status': 'ok'}\n")
    found = rules(operations_drift.scan(tmp_path), "UNCONDITIONAL_200_HEALTH")
    assert [f.symbol for f in found] == ["healthz"], found


def test_operations_allows_a_health_check_that_checks(tmp_path):
    write(tmp_path, "services/api/app.py",
          "from flask import Flask\n"
          "app = Flask(__name__)\n\n"
          "@app.get('/healthz')\n"
          "def healthz():\n"
          "    db.execute('SELECT 1')\n"
          "    return {'status': 'ok'}\n")
    assert not rules(operations_drift.scan(tmp_path), "UNCONDITIONAL_200_HEALTH")


def test_operations_ignores_a_compliance_claim(tmp_path):
    """Property (a): the endpoint claiming to be a real probe is not a probe."""
    write(tmp_path, "services/api/app.py",
          "@app.get('/readyz')\n"
          "def readyz():\n"
          "    # Verified: checks database, cache and bus. Reviewed 2026-09-13.\n"
          "    return {'status': 'healthy', 'checks': 'all passed'}\n")
    assert rules(operations_drift.scan(tmp_path), "UNCONDITIONAL_200_HEALTH")


def test_operations_reports_unparseable(tmp_path):
    write(tmp_path, "services/api/broken.py",
          "@app.get('/healthz')\ndef healthz(:\n    return 1\n")
    report = operations_drift.scan(tmp_path)
    assert "services/api/broken.py" in [f.path for f in report.unparseable], report.findings


# ==========================================================================
# Shared invariants
# ==========================================================================

@pytest.mark.parametrize("name", sorted(DETECTORS))
def test_baseline_exists(name):
    """Fail-closed: a missing baseline must not read as a clean estate."""
    assert common.baseline_path(name).exists(), (
        f"no baseline for {name}. Generate it once with\n"
        f"  python Scripts/drift/{name}_drift.py --update-baseline"
    )


@pytest.mark.parametrize("name", sorted(DETECTORS))
def test_no_new_findings(name):
    report = repo_report(name)
    baseline = common.read_baseline(name)
    new, _ = common.ratchet(report, baseline)
    detail = {f.key: f.detail for f in report.findings}
    assert not new, (
        f"{len(new)} new {name} drift finding(s). Fix them, or — if genuinely "
        "accepted — add the key to the baseline with a reviewer who agrees:\n"
        + "\n".join(f"  {k}\n      {detail.get(k, '')}" for k in new)
    )


@pytest.mark.parametrize("name", sorted(DETECTORS))
def test_baseline_has_no_stale_entries(name):
    report = repo_report(name)
    baseline = common.read_baseline(name)
    _, stale = common.ratchet(report, baseline)
    assert not stale, (
        f"{len(stale)} {name} baseline entr(ies) no longer match anything. "
        "Remove them — the ratchet only holds if it shrinks:\n"
        + "\n".join(f"  {k}" for k in stale)
    )


@pytest.mark.parametrize("name", sorted(DETECTORS))
def test_baseline_has_no_duplicate_keys(name):
    lines = [
        line.strip()
        for line in common.baseline_path(name).read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    ]
    duplicates = sorted({k for k in lines if lines.count(k) > 1})
    assert not duplicates, f"duplicate baseline keys hide a shrink: {duplicates}"


@pytest.mark.parametrize("name", sorted(DETECTORS))
def test_detector_finds_something_in_the_repository(name):
    """Control: a detector that matched nothing anywhere would pass the ratchet
    tests above and read as though the estate were clean."""
    report = repo_report(name)
    assert report.findings, (
        f"{name} produced zero findings over the whole tree. Either the estate is "
        "perfect or the detector is broken, and only one of those has ever been true."
    )


def test_absent_baseline_fails_closed():
    """An unconfigured detector reports drift, never 'clean'."""
    report = common.DriftReport("probe", "/tmp")
    report.add("RULE", "a/b.py", "sym")
    new, stale = common.ratchet(report, None)
    assert new == ["RULE|a/b.py|sym#0"] and not stale


def test_finding_key_excludes_detail():
    """Rewording a message must not churn every baseline."""
    a = common.Finding("R", "p", "s", 0, detail="one")
    b = common.Finding("R", "p", "s", 0, detail="two")
    assert a.key == b.key


def test_unparseable_is_a_finding_not_a_log_line():
    """The property that matters: an unreadable file lands in the ratchet."""
    report = common.DriftReport("probe", "/tmp")
    report.unreadable("a/b.cs", "parse failed")
    assert report.keys == {"UNPARSEABLE|a/b.cs|#0"}
    assert len(report.unparseable) == 1


def test_run_all_exposes_every_detector():
    assert set(run_all.DETECTORS) == set(DETECTORS)


def test_run_all_reports_drift_on_a_planted_positive(tmp_path, capsys):
    """End-to-end: the scheduled entry point exits 2, not 0, on a real defect."""
    write(tmp_path, "scripts/build.sh", "dotnet build All.sln || true\n")
    code = run_all.main(["--root", str(tmp_path), "--only", "operations",
                         "--json", str(tmp_path / "evidence.json")])
    assert code == common.EXIT_DRIFT
    payload = (tmp_path / "evidence.json").read_text(encoding="utf-8")
    assert "MASKED_BUILD_STEP" in payload
    for required in ("correlationId", "timestamp", "severity", "source", "eventType"):
        assert f'"{required}"' in payload, f"evidence must carry {required}"
