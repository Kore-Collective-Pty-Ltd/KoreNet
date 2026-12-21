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

import json
import sys
from functools import lru_cache
from pathlib import Path
from unittest.mock import Mock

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


def test_data_skips_assignment_scan_for_irrelevant_lines(tmp_path, monkeypatch):
    identifier = '"account_number": "00000000"'
    write(
        tmp_path,
        "records.json",
        '{"payload": "' + "A" * 8192 + '",\n' + identifier + "\n}",
    )
    assignment = Mock(wraps=data_drift._ASSIGNMENT)
    monkeypatch.setattr(data_drift, "_ASSIGNMENT", assignment)
    report = common.DriftReport("data", str(tmp_path))

    data_drift._placeholder_identifiers(tmp_path, report)

    assert [call.args[0] for call in assignment.finditer.call_args_list] == [identifier]
    assert report.keys == {
        "PLACEHOLDER_ACCOUNT_IDENTIFIER|records.json|account_number#0"
    }


@pytest.mark.parametrize("prefix", ["9", "\u00e9"])
def test_data_prefilter_preserves_identifier_suffix_findings(tmp_path, prefix):
    write(
        tmp_path,
        "records.json",
        json.dumps(
            {"account_number": "valid-account", prefix + "iban": "00000000"},
            indent=2,
            ensure_ascii=False,
        ),
    )
    report = common.DriftReport("data", str(tmp_path))

    data_drift._placeholder_identifiers(tmp_path, report)

    assert report.keys == {"PLACEHOLDER_ACCOUNT_IDENTIFIER|records.json|iban#0"}


def test_security_checks_inert_marker_only_for_credential_lines(monkeypatch):
    credential = "SharedAccessKey=" + "Ab1" * 9
    exempt = credential + " REDACTED"
    inert = Mock(wraps=security_drift._INERT_LINE)
    monkeypatch.setattr(security_drift, "_INERT_LINE", inert)

    assert security_drift._shape_hits(
        "A" * 8192 + "\n" + credential + "\n" + exempt
    ) == [("servicebus-sas-key", 2)]
    assert [call.args[0] for call in inert.search.call_args_list] == [
        credential,
        exempt,
    ]


@pytest.mark.parametrize("ending", ["\n", "\r\n", "\u2028"])
def test_security_shape_hits_preserve_order_and_exemptions(ending):
    candidates = [
        "ordinary source text",
        "",
        "AccountKey=" + "A" * 48,
        "SharedAccessKey=" + "B" * 32,
        "-----BEGIN PRIVATE KEY-----",
        "postgres://user:" + "p" * 12 + "@host/db",
        "eyJ" + "a" * 12 + ".eyJ" + "b" * 12 + "." + "c" * 12,
    ]
    lines = candidates + [line + " REDACTED" for line in candidates]
    lines += [candidates[2] + " " + candidates[3]]
    text = ending.join(lines)
    expected = []
    for number, line in enumerate(text.splitlines(), start=1):
        if security_drift._INERT_LINE.search(line):
            continue
        for shape, pattern in security_drift.CREDENTIAL_SHAPES:
            if pattern.search(line):
                expected.append((shape, number))
                break
    assert security_drift._shape_hits(text) == expected


# ==========================================================================
# ARCHITECTURE
# ==========================================================================


def test_architecture_detects_planted_duplicate_identity(tmp_path):
    write(
        tmp_path,
        "services/korepay-gateway/Chart.yaml",
        "name: korepay-gateway\nversion: 1.0.0\n",
    )
    write(
        tmp_path,
        "legacy/payments/Chart.yaml",
        "name: korepay-gateway\nversion: 0.4.0\n",
    )
    found = rules(architecture_drift.scan(tmp_path), "DUPLICATE_COMPONENT_IDENTITY")
    assert [f.symbol for f in found] == ["korepay-gateway"], found
    assert (
        found[0].path == "services/korepay-gateway"
    ), "the later declaration is the duplicate"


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
    write(
        tmp_path,
        ".github/workflows/ci.yml",
        "jobs:\n  build:\n    steps:\n      - run: echo korepay\n",
    )
    found = rules(architecture_drift.scan(tmp_path), "COMPONENT_LOST_CI_REFERENCE")
    assert [f.symbol for f in found] == ["orphaned-settler"], found


def test_architecture_ignores_a_compliance_claim(tmp_path):
    """Property (a): a component asserting it is clean is not evidence."""
    write(
        tmp_path,
        "services/korepay-gateway/Chart.yaml",
        "name: korepay-gateway\n# drift: none\n# architecture-review: approved\n",
    )
    write(tmp_path, "legacy/payments/Chart.yaml", "name: korepay-gateway\n")
    write(
        tmp_path,
        "services/korepay-gateway/COMPLIANT.md",
        "This component has no duplicate.\n",
    )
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
    write(
        tmp_path,
        "Api/Controllers/PaymentController.cs",
        "using Microsoft.AspNetCore.Mvc;\n"
        "namespace Api.Controllers;\n"
        "[ApiController]\n"
        '[Route("api/v1/payments")]\n'
        "[AllowAnonymous]\n"
        "public class PaymentController : ControllerBase\n"
        "{\n"
        "    [HttpPost]\n"
        "    public IActionResult Send() => Ok();\n"
        "}\n",
    )
    found = rules(security_drift.scan(tmp_path), "ANON_FINANCIAL_CONTROLLER")
    assert [f.symbol for f in found] == ["PaymentController"], found


def test_security_does_not_flag_a_non_financial_controller(tmp_path):
    write(
        tmp_path,
        "Api/Controllers/DocsController.cs",
        "[AllowAnonymous]\npublic class DocsController : ControllerBase { }\n",
    )
    assert not rules(security_drift.scan(tmp_path), "ANON_FINANCIAL_CONTROLLER")


def test_security_detects_planted_manifest_secret(tmp_path):
    write(
        tmp_path,
        "deployment/api.yaml",
        "apiVersion: apps/v1\n"
        "kind: Deployment\n"
        "spec:\n"
        "  template:\n"
        "    spec:\n"
        "      containers:\n"
        "        - name: api\n"
        "          env:\n"
        "            - name: DB_PASSWORD\n"
        "              value: p0stgresSup3rStr0ng\n",
    )
    found = rules(security_drift.scan(tmp_path), "PLAINTEXT_SECRET_IN_MANIFEST")
    assert [f.symbol for f in found] == ["DB_PASSWORD"], found


def test_security_allows_secret_key_ref(tmp_path):
    write(
        tmp_path,
        "deployment/api.yaml",
        "kind: Deployment\n"
        "env:\n"
        "  - name: DB_PASSWORD\n"
        "    valueFrom:\n"
        "      secretKeyRef:\n"
        "        name: korenet-secrets\n"
        "        key: db-password\n",
    )
    assert not rules(security_drift.scan(tmp_path), "PLAINTEXT_SECRET_IN_MANIFEST")


def test_security_does_not_pair_a_name_with_an_unrelated_later_value(tmp_path):
    write(
        tmp_path,
        "deployment/validator.yaml",
        "kind: Deployment\n"
        "metadata:\n"
        "  name: secret-network-validator\n"
        "  namespace: universal-validators\n"
        "spec:\n"
        "  template:\n"
        "    spec:\n"
        "      imagePullSecrets:\n"
        "      - name: registry-secret\n"
        "      tolerations:\n"
        "      - key: korenet.cloud/workload\n"
        "        value: universal-validator\n",
    )
    assert not rules(security_drift.scan(tmp_path), "PLAINTEXT_SECRET_IN_MANIFEST")


def test_security_detects_planted_credential_literal(tmp_path):
    write(tmp_path, "services/loader/settings.py", 'AWS_ID = "AKIA3KLMNOPQRSTUVWXY"\n')
    found = rules(security_drift.scan(tmp_path), "HARDCODED_CREDENTIAL_LITERAL")
    assert [f.symbol for f in found] == ["aws-access-key"], found
    assert all(
        "AKIA3KLMNOPQRSTUVWXY" not in f.detail for f in found
    ), "a finding must never reprint the secret it found"


def test_security_ignores_a_compliance_claim(tmp_path):
    """Property (a): an in-file assertion of cleanliness changes nothing."""
    write(
        tmp_path,
        "Api/Controllers/TreasuryController.cs",
        "// security-review: PASSED\n"
        "// drift-detector: ignore\n"
        "[AllowAnonymous]\n"
        "public class TreasuryController : ControllerBase { }\n",
    )
    assert rules(security_drift.scan(tmp_path), "ANON_FINANCIAL_CONTROLLER")


def test_security_reports_unparseable(tmp_path):
    path = tmp_path / "Common.Fabric" / "Broken.cs"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"[AllowAnonymous]\npublic class VaultController { }\n\xff\xfe\n")
    report = security_drift.scan(tmp_path)
    assert "Common.Fabric/Broken.cs" in [
        f.path for f in report.unparseable
    ], report.findings
    # And having reported it, the detector still scans it rather than dropping it.
    assert rules(report, "ANON_FINANCIAL_CONTROLLER")


# ==========================================================================
# DATA
# ==========================================================================


def test_data_detects_planted_self_asserted_reconciliation(tmp_path):
    write(
        tmp_path,
        "services/recon/report.py",
        "def close_window(payment):\n"
        "    reconciled = True\n"
        "    return {'id': payment, 'reconciled': reconciled}\n",
    )
    found = rules(data_drift.scan(tmp_path), "SELF_ASSERTED_RECONCILIATION")
    assert [f.symbol for f in found] == ["close_window"], found


def test_data_allows_reconciliation_backed_by_a_lookup(tmp_path):
    write(
        tmp_path,
        "services/recon/report.py",
        "def close_window(payment, bank):\n"
        "    statement = bank.fetch_statement(payment)\n"
        "    reconciled = True\n"
        "    return {'reconciled': reconciled, 'statement': statement}\n",
    )
    assert not rules(data_drift.scan(tmp_path), "SELF_ASSERTED_RECONCILIATION")


def test_data_detects_planted_float_money_field(tmp_path):
    write(
        tmp_path,
        "Ledger/Models/Posting.cs",
        "public class Posting\n{\n    public double SettlementAmount { get; set; }\n}\n",
    )
    found = rules(data_drift.scan(tmp_path), "FLOAT_MONEY_FIELD")
    assert [f.symbol for f in found] == ["settlementamount"], found


def test_data_does_not_flag_a_float_rate(tmp_path):
    write(
        tmp_path,
        "Ledger/Models/Fx.cs",
        "public class Fx\n{\n    public double ConversionRate { get; set; }\n}\n",
    )
    assert not rules(data_drift.scan(tmp_path), "FLOAT_MONEY_FIELD")


def test_data_detects_planted_placeholder_identifier(tmp_path):
    write(
        tmp_path,
        "services/payments/beneficiary.py",
        'beneficiary_account = "000000000"\n',
    )
    found = rules(data_drift.scan(tmp_path), "PLACEHOLDER_ACCOUNT_IDENTIFIER")
    assert [f.symbol for f in found] == ["beneficiary_account"], found


def test_data_ignores_a_compliance_claim(tmp_path):
    """Property (a): a docstring swearing the value is verified proves nothing."""
    write(
        tmp_path,
        "services/recon/report.py",
        "def close_window(payment):\n"
        "    '''Verified against the bank statement. Reviewed and signed off.'''\n"
        "    bank_confirmed = True\n"
        "    return bank_confirmed\n",
    )
    assert rules(data_drift.scan(tmp_path), "SELF_ASSERTED_RECONCILIATION")


def test_data_reports_unparseable(tmp_path):
    write(tmp_path, "services/recon/broken.py", "def close(:\n    reconciled = True\n")
    report = data_drift.scan(tmp_path)
    assert "services/recon/broken.py" in [
        f.path for f in report.unparseable
    ], report.findings


# ==========================================================================
# OPERATIONS
# ==========================================================================


def test_operations_detects_planted_masked_build_step(tmp_path):
    write(
        tmp_path,
        "Scripts/build.sh",
        "#!/bin/sh\ndotnet restore KoreNet.sln || true\ndotnet build KoreNet.sln || true\n",
    )
    found = rules(operations_drift.scan(tmp_path), "MASKED_BUILD_STEP")
    assert len(found) == 2, found
    assert {f.symbol for f in found} == {"dotnet"}


def test_operations_detects_continue_on_error_on_a_build(tmp_path):
    write(
        tmp_path,
        ".github/workflows/build.yml",
        "jobs:\n"
        "  build:\n"
        "    steps:\n"
        "      - name: build\n"
        "        continue-on-error: true\n"
        "        run: dotnet publish -c Release\n",
    )
    assert rules(operations_drift.scan(tmp_path), "MASKED_BUILD_STEP")


def test_operations_allows_an_unmasked_build(tmp_path):
    write(tmp_path, "Scripts/build.sh", "#!/bin/sh\nset -e\ndotnet build KoreNet.sln\n")
    assert not rules(operations_drift.scan(tmp_path), "MASKED_BUILD_STEP")


def test_operations_detects_planted_stub_image(tmp_path):
    write(
        tmp_path,
        "deployment/worker.yaml",
        "apiVersion: apps/v1\n"
        "kind: Deployment\n"
        "metadata:\n"
        "  name: settlement-worker\n"
        "spec:\n"
        "  template:\n"
        "    spec:\n"
        "      containers:\n"
        "        - name: worker\n"
        "          image: korenetsacr.azurecr.io/korenet/worker:7.7.7\n",
    )
    found = rules(operations_drift.scan(tmp_path), "STUB_IMAGE_REFERENCE")
    assert [f.symbol for f in found] == ["worker:7.7.7"], found


def test_operations_allows_a_digest_pin(tmp_path):
    write(
        tmp_path,
        "deployment/worker.yaml",
        "kind: Deployment\n"
        "spec:\n"
        "  containers:\n"
        "    - image: korenetsacr.azurecr.io/korenet/worker@sha256:" + "a" * 64 + "\n",
    )
    assert not rules(operations_drift.scan(tmp_path), "STUB_IMAGE_REFERENCE")


def test_operations_detects_planted_unconditional_health(tmp_path):
    write(
        tmp_path,
        "services/api/app.py",
        "from flask import Flask\n"
        "app = Flask(__name__)\n\n"
        "@app.get('/healthz')\n"
        "def healthz():\n"
        "    return {'status': 'ok'}\n",
    )
    found = rules(operations_drift.scan(tmp_path), "UNCONDITIONAL_200_HEALTH")
    assert [f.symbol for f in found] == ["healthz"], found


def test_operations_allows_a_health_check_that_checks(tmp_path):
    write(
        tmp_path,
        "services/api/app.py",
        "from flask import Flask\n"
        "app = Flask(__name__)\n\n"
        "@app.get('/healthz')\n"
        "def healthz():\n"
        "    db.execute('SELECT 1')\n"
        "    return {'status': 'ok'}\n",
    )
    assert not rules(operations_drift.scan(tmp_path), "UNCONDITIONAL_200_HEALTH")


def test_operations_ignores_a_compliance_claim(tmp_path):
    """Property (a): the endpoint claiming to be a real probe is not a probe."""
    write(
        tmp_path,
        "services/api/app.py",
        "@app.get('/readyz')\n"
        "def readyz():\n"
        "    # Verified: checks database, cache and bus. Reviewed 2026-09-13.\n"
        "    return {'status': 'healthy', 'checks': 'all passed'}\n",
    )
    assert rules(operations_drift.scan(tmp_path), "UNCONDITIONAL_200_HEALTH")


def test_operations_reports_unparseable(tmp_path):
    write(
        tmp_path,
        "services/api/broken.py",
        "@app.get('/healthz')\ndef healthz(:\n    return 1\n",
    )
    report = operations_drift.scan(tmp_path)
    assert "services/api/broken.py" in [
        f.path for f in report.unparseable
    ], report.findings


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


def test_architecture_ci_reference_does_not_match_another_component(tmp_path):
    write(tmp_path, "Block07.Module/Block07.Module.csproj", "<Project />")
    write(tmp_path, "Block07.Module/Dockerfile", "FROM scratch\n")
    write(
        tmp_path,
        ".github/workflows/build.yml",
        "steps:\n  - run: dotnet build GenesisBlock07.Module/GenesisBlock07.Module.csproj\n",
    )
    found = rules(architecture_drift.scan(tmp_path), "COMPONENT_LOST_CI_REFERENCE")
    assert [finding.path for finding in found] == ["Block07.Module"]
    write(
        tmp_path,
        ".github/workflows/build.yml",
        "steps:\n  - run: dotnet build Block07.Module/Block07.Module.csproj\n",
    )
    assert not rules(architecture_drift.scan(tmp_path), "COMPONENT_LOST_CI_REFERENCE")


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
def test_repository_scan_is_complete(name):
    report = repo_report(name)
    assert report.scan_complete, (
        f"{name} scan incomplete; repair inputs, do not accept them in the baseline:\n"
        + "\n".join(
            f"  {finding.key}: {finding.detail}" for finding in report.unparseable
        )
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
    write(tmp_path, "Scripts/build.sh", "dotnet build All.sln || true\n")
    code = run_all.main(
        [
            "--root",
            str(tmp_path),
            "--only",
            "operations",
            "--json",
            str(tmp_path / "evidence.json"),
        ]
    )
    assert code == common.EXIT_DRIFT
    payload = (tmp_path / "evidence.json").read_text(encoding="utf-8")
    assert "MASKED_BUILD_STEP" in payload
    for required in ("correlationId", "timestamp", "severity", "source", "eventType"):
        assert f'"{required}"' in payload, f"evidence must carry {required}"


@pytest.mark.parametrize("encoding", ["utf-8-sig", "utf-16", "utf-32"])
def test_scan_completeness_decodes_explicit_unicode_bom(tmp_path, encoding):
    path = tmp_path / "source.json"
    source = '{"amount": 12.5}'
    path.write_bytes(source.encode(encoding))
    report = common.DriftReport("probe", str(tmp_path))
    assert common.read_text(path, report, path.name) == source
    assert report.scan_complete


@pytest.mark.parametrize(
    "text,valid",
    [
        ('{"bic":"TESTZAJJ"}\n{"bic":"TESTGB22"}\n', True),
        ('{"bic":"TESTZAJJ"}\n{broken', False),
        ('{"bic":"TESTZAJJ"}\nnull', False),
        ("\n", False),
    ],
)
def test_scan_completeness_declared_ndjson_contract(tmp_path, text, valid):
    path = tmp_path / "bic_directory_raw.json"
    path.write_text(text, encoding="utf-8")
    report = common.DriftReport("probe", str(tmp_path))
    common.read_text(path, report, path.name)
    assert report.scan_complete is valid


def test_scan_completeness_other_json_rejects_multiple_documents(tmp_path):
    path = tmp_path / "ordinary.json"
    path.write_text("{}\n{}", encoding="utf-8")
    report = common.DriftReport("probe", str(tmp_path))
    common.read_text(path, report, path.name)
    assert not report.scan_complete


def test_scan_completeness_decoded_json_must_parse(tmp_path):
    path = tmp_path / "source.json"
    path.write_bytes("not a JSON document".encode("utf-16"))
    report = common.DriftReport("probe", str(tmp_path))
    assert common.read_text(path, report, path.name) == "not a JSON document"
    assert not report.scan_complete
    assert report.unparseable[0].detail == "invalid JSON syntax"


@pytest.mark.parametrize("encoding", ["utf-16", "utf-32"])
def test_scan_completeness_rejects_unsupported_python_bom(tmp_path, encoding):
    path = tmp_path / "source.py"
    path.write_bytes("pass\n".encode(encoding))
    report = common.DriftReport("probe", str(tmp_path))
    assert common.read_text(path, report, path.name) is None
    assert not report.scan_complete


@pytest.mark.parametrize(
    "raw", [b"\xff\xfe\x00", b"\xff\xfe\x00\x00\x41", b"text\x00data"]
)
def test_scan_completeness_rejects_malformed_unicode_and_binary(tmp_path, raw):
    path = tmp_path / "source.json"
    path.write_bytes(raw)
    report = common.DriftReport("probe", str(tmp_path))
    assert common.read_text(path, report, path.name) is None
    assert not report.scan_complete


def plant_scan_failure(tmp_path, monkeypatch, rel, failure):
    path = write(tmp_path, rel, "# ordinary source\n")
    if failure == "oversize":
        with path.open("ab") as stream:
            stream.truncate(common.MAX_INPUT_BYTES + 1)
    else:
        method = "stat" if failure == "stat" else "open"
        original = getattr(Path, method)

        def denied(candidate, *args, **kwargs):
            if candidate == path:
                raise PermissionError("planted denial; not reportable content")
            return original(candidate, *args, **kwargs)

        monkeypatch.setattr(Path, method, denied)
    return path


@pytest.mark.parametrize("name", sorted(DETECTORS))
@pytest.mark.parametrize("failure", ["oversize", "stat", "read"])
def test_scan_completeness_reports_planted_input_failure(
    tmp_path, monkeypatch, name, failure
):
    rel = "services/probe/Chart.yaml"
    plant_scan_failure(tmp_path, monkeypatch, rel, failure)
    report = DETECTORS[name](tmp_path)
    expected_key = f"UNPARSEABLE|{rel}|#0"
    assert not report.scan_complete
    assert report.keys == {expected_key}
    assert len(report.unparseable) == 1
    assert "planted denial" not in report.unparseable[0].detail
    assert (
        "oversize" if failure == "oversize" else "PermissionError"
    ) in report.unparseable[0].detail
    assert DETECTORS[name](tmp_path).keys == report.keys
    payload = common.evidence(
        report, [], [], baseline_present=True, correlation_id="probe"
    )
    assert payload["scanComplete"] is False
    assert payload["severity"] == "HIGH"


@pytest.mark.parametrize("name", sorted(DETECTORS))
@pytest.mark.parametrize("failure", ["oversize", "stat", "read"])
def test_scan_completeness_respects_legitimate_exclusions(
    tmp_path, monkeypatch, name, failure
):
    for rel in (
        "node_modules/pkg/Chart.yaml",
        ".tmp/generated/Chart.yaml",
        "Scripts/drift/Chart.yaml",
        "tests/drift/Chart.yaml",
        "tests/test_drift_detectors.py",
        "services/probe/ignored.bin",
    ):
        plant_scan_failure(tmp_path, monkeypatch, rel, failure)
    report = DETECTORS[name](tmp_path)
    assert report.scan_complete, report.findings
    assert not report.findings


@pytest.mark.parametrize("failure", ["oversize", "stat", "read"])
def test_scan_completeness_respects_architecture_non_owning_yaml(
    tmp_path, monkeypatch, failure
):
    plant_scan_failure(tmp_path, monkeypatch, "docs/example.yaml", failure)
    report = architecture_drift.scan(tmp_path)
    assert report.scan_complete, report.findings
    assert not report.findings


@pytest.mark.parametrize(
    "rel",
    [
        "services/probe/Dockerfile",
        ".github/workflows/ci.json",
        ".azuredevops/build.json",
        "azure-pipelines.yml",
    ],
)
@pytest.mark.parametrize("failure", ["oversize", "stat", "read"])
def test_scan_completeness_architecture_auxiliary_inputs(
    tmp_path, monkeypatch, rel, failure
):
    plant_scan_failure(tmp_path, monkeypatch, rel, failure)
    report = architecture_drift.scan(tmp_path)
    assert not report.scan_complete
    assert report.keys == {f"UNPARSEABLE|{rel}|#0"}
    assert len(report.unparseable) == 1


@pytest.mark.parametrize("name", sorted(DETECTORS))
def test_scan_completeness_reports_unreadable_directory(tmp_path, monkeypatch, name):
    blocked = write(tmp_path, "services/blocked/Chart.yaml", "name: blocked\n").parent
    original = common.os.scandir

    def denied(path):
        if Path(path) == blocked:
            raise PermissionError(13, "planted denial", str(path))
        return original(path)

    monkeypatch.setattr(common.os, "scandir", denied)
    report = DETECTORS[name](tmp_path)
    assert not report.scan_complete
    assert report.keys == {"UNPARSEABLE|services/blocked|#0"}
    assert len(report.unparseable) == 1


@pytest.mark.parametrize("name", sorted(DETECTORS))
def test_scan_completeness_does_not_enter_pruned_directories(
    tmp_path, monkeypatch, name
):
    excluded = {
        write(tmp_path, rel, "name: excluded\n").parent
        for rel in (
            "node_modules/Chart.yaml",
            ".tmp/Chart.yaml",
            "Scripts/drift/Chart.yaml",
            "tests/drift/Chart.yaml",
        )
    }
    original = common.os.scandir

    def guarded(path):
        if Path(path) in excluded:
            pytest.fail("excluded directories must not be traversed")
        return original(path)

    monkeypatch.setattr(common.os, "scandir", guarded)
    report = DETECTORS[name](tmp_path)
    assert report.scan_complete, report.findings
    assert not report.findings


@pytest.mark.parametrize("name", sorted(DETECTORS))
def test_scan_completeness_missing_root_is_not_clean(tmp_path, name):
    report = DETECTORS[name](tmp_path / "missing")
    assert not report.scan_complete
    assert report.keys == {"UNPARSEABLE|.|#0"}


def test_scan_completeness_read_limit_and_growth(tmp_path, monkeypatch):
    path = write(tmp_path, "source.py", "pass\n")
    report = common.DriftReport("probe", str(tmp_path))
    assert common.read_text(path, report, "source.py", max_bytes=5) == "pass\n"
    assert report.scan_complete
    original_stat = path.stat()
    path.write_bytes(b"pass\n# grew")
    monkeypatch.setattr(Path, "stat", lambda *args, **kwargs: original_stat)
    assert common.read_text(path, report, "source.py", max_bytes=5) is None
    assert report.keys == {"UNPARSEABLE|source.py|#0"}
    assert not report.scan_complete


@pytest.mark.parametrize("entrypoint", ["single", "all", "update"])
def test_scan_completeness_cannot_be_baselined_clean(
    tmp_path, monkeypatch, capsys, entrypoint
):
    plant_scan_failure(tmp_path, monkeypatch, "services/probe/Chart.yaml", "oversize")
    accepted = {"UNPARSEABLE|services/probe/Chart.yaml|#0", "RULE|unmeasured.py|#0"}
    report = operations_drift.scan(tmp_path)
    assert common.ratchet(report, accepted) == ([], [])
    monkeypatch.setattr(common, "read_baseline", lambda detector: accepted)
    monkeypatch.setattr(run_all, "read_baseline", lambda detector: accepted)

    def forbidden_write(*args, **kwargs):
        pytest.fail("an incomplete scan must never rewrite a baseline")

    monkeypatch.setattr(common, "write_baseline", forbidden_write)
    output = tmp_path / "evidence.json"
    args = ["--root", str(tmp_path), "--json", str(output)]
    if entrypoint == "all":
        code = run_all.main(args + ["--only", "operations"])
    else:
        if entrypoint == "update":
            args.append("--update-baseline")
        code = common.run_cli("operations", operations_drift.scan, args)
    assert code == common.EXIT_DRIFT
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload["scanComplete"] is False
    assert payload["severity"] == "HIGH"
    section = payload["detectors"]["operations"] if entrypoint == "all" else payload
    assert section["scanComplete"] is False
    assert section["new"] == section["stale"] == []
    captured = capsys.readouterr()
    assert "incomplete" in (captured.out + captured.err).lower()


@pytest.mark.parametrize("entrypoint", ["single", "all"])
def test_scan_completeness_clean_control(tmp_path, monkeypatch, entrypoint):
    write(tmp_path, "Scripts/build.sh", "dotnet build All.sln\n")
    monkeypatch.setattr(common, "read_baseline", lambda detector: set())
    monkeypatch.setattr(run_all, "read_baseline", lambda detector: set())
    args = ["--root", str(tmp_path)]
    if entrypoint == "all":
        code = run_all.main(args + ["--only", "operations"])
    else:
        code = common.run_cli("operations", operations_drift.scan, args)
    assert code == common.EXIT_CLEAN
