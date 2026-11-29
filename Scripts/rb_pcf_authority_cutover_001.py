# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""Governed PCF/data-authority cutover for IN_PROCESS domains; evidence-gated, fail-closed."""

from __future__ import annotations

from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import struct
from typing import Any
from uuid import UUID

RUNBOOK_ID = "RB-PCF-AUTHORITY-CUTOVER-001"
ACTION = "EXECUTE_PCF_AUTHORITY_CUTOVER"
SERVER = "korenet-sql-san-prod.database.windows.net"
DATABASE = "KoreNetProd"
EVIDENCE_DIR = os.environ.get("KORENET_EVIDENCE_DIR", "/var/lib/runbook-executor/evidence")
REGISTRY_REL = Path("config/omegafinal/data-authority.v1.yaml")

# domain -> (expected_source, expected_target, live_check)
DOMAINS = {
    "TRANSACTION_TWIN": ("IN_PROCESS:pcf", "SQL:korenet-sql", "twin"),
    "CASE_STATE": ("IN_PROCESS:pcf", "SQL:korenet-sql", "case"),
    "EVIDENCE_VAULT": ("IN_PROCESS:pcf", "SQL:korenet-sql", "evidence_vault"),
    "FLIGHT_RECORDER": ("IN_PROCESS:pcf", "SQL:korenet-sql", "flight_recorder"),
    "AUDIT_TRAIL": ("IN_PROCESS:pcf", "SQL:korenet-sql", "audit"),
    "KSSCP_REGISTRY": ("SQL:korenet-sql", "SQL:korenet-sql", "ksscp"),
}
ACCEPTABLE_VERDICTS = {"PASS", "PASSED", "COMPLETED", "VERIFIED", "EVIDENCED"}


class ValidationError(ValueError):
    pass


def validate_context() -> tuple[str, dict[str, Any]]:
    correlation = os.environ.get("KORENET_CORRELATION_ID", "")
    try:
        parsed = UUID(correlation)
    except ValueError as error:
        raise ValidationError("UUID v4 correlation ID required") from error
    if parsed.version != 4:
        raise ValidationError("UUID v4 correlation ID required")
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        raise ValidationError("Runbook ID mismatch")
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}":
        raise ValidationError("Confirmation phrase mismatch")
    try:
        parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as error:
        raise ValidationError("Invalid parameters JSON") from error
    if not isinstance(parameters, dict) or set(parameters) - {"domains", "domainEvidence", "registryYamlSha256", "executionIntentObject", "execute"}:
        raise ValidationError("Unexpected authority cutover parameters")
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict) or not {"runbookId", "requestedAction", "movesMoney", "setsCustomerVisible"} <= set(intent):
        raise ValidationError("Explicit execution intent required")
    if (intent["runbookId"] != RUNBOOK_ID or intent["requestedAction"] != ACTION
            or intent["movesMoney"] is not False or intent["setsCustomerVisible"] is not False):
        raise ValidationError("Execution intent mismatch")
    domains = parameters.get("domains")
    if not isinstance(domains, list) or not domains or len(set(domains)) != len(domains):
        raise ValidationError("domains must be a non-empty unique list")
    unknown = set(domains) - set(DOMAINS)
    if unknown:
        raise ValidationError(f"Unsupported domains: {sorted(unknown)}")
    evidence = parameters.get("domainEvidence")
    if not isinstance(evidence, dict) or set(evidence) != set(domains):
        raise ValidationError("domainEvidence must map every requested domain to a sha256 digest")
    for domain, digest in evidence.items():
        if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
            raise ValidationError(f"Invalid evidence digest for {domain}")
    sha = parameters.get("registryYamlSha256")
    if not isinstance(sha, str) or not re.fullmatch(r"[a-f0-9]{64}", sha):
        raise ValidationError("registryYamlSha256 required")
    execute = parameters.get("execute", False)
    if type(execute) is not bool:
        raise ValidationError("execute must be boolean")
    return correlation, parameters


def connect_sql():
    import pyodbc
    from azure.identity import DefaultAzureCredential

    credentials = DefaultAzureCredential(exclude_interactive_browser_credential=True,
        exclude_environment_credential=bool(os.environ.get("AZURE_FEDERATED_TOKEN_FILE")))
    try:
        raw = credentials.get_token("https://database.windows.net/.default").token.encode("utf-16-le")
        drivers = pyodbc.drivers()
        driver = next((name for name in ("ODBC Driver 18 for SQL Server", "ODBC Driver 17 for SQL Server")
                       if name in drivers), None)
        if driver is None:
            raise ValidationError("Microsoft SQL Server ODBC driver required")
        connection = pyodbc.connect(
            f"Driver={{{driver}}};Server=tcp:{SERVER},1433;Database={DATABASE};"
            "Encrypt=yes;TrustServerCertificate=no;Connection Timeout=30;",
            attrs_before={1256: struct.pack("<I", len(raw)) + raw}, autocommit=False, timeout=30)
        connection.timeout = 30
        return connection
    finally:
        credentials.close()


def load_evidence(digest: str) -> dict[str, Any]:
    """Load sealed evidence by literal digest filename; never enumerate the share root."""
    path = Path(EVIDENCE_DIR) / f"{digest}.json"
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except Exception as error:
        raise ValidationError(f"Evidence artifact unreadable: {digest[:16]}") from error
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValidationError(f"Evidence digest mismatch: {digest[:16]}")
    return doc


def verify_domain_evidence(domain: str, digest: str) -> dict[str, Any]:
    doc = load_evidence(digest)
    verdict = doc.get("verdict") or doc.get("status")
    if str(verdict).upper() not in ACCEPTABLE_VERDICTS:
        raise ValidationError(f"Evidence for {domain} does not attest (verdict={verdict})")
    declared = doc.get("domain") or doc.get("dataDomain") or doc.get("terminalFlag")
    if declared and declared != domain:
        raise ValidationError(f"Evidence for {domain} declares different domain {declared}")
    return doc


def _require_table(cur, schema: str, table: str) -> None:
    row = cur.execute(
        "SELECT COUNT(*) FROM sys.tables t JOIN sys.schemas s ON s.schema_id=t.schema_id "
        "WHERE s.name=? AND t.name=?", schema, table).fetchone()
    if not row or row[0] != 1:
        raise ValidationError(f"{schema}.{table} table missing")


def _write_probe(cur, domain: str) -> None:
    """Prove the SQL write path for the domain: transactional INSERT + ROLLBACK (zero net state)."""
    cur.execute("BEGIN TRAN")
    try:
        cur.execute(
            "INSERT INTO pcf.StateRecords (TenantId, Domain, RecordId, Version, Payload) "
            "VALUES (?,?,?,?,?)",
            "cutover-probe", domain, "write-probe", 1, "{}")
        cur.execute("ROLLBACK")
    except Exception as error:
        try:
            cur.execute("ROLLBACK")
        except Exception:
            pass
        raise ValidationError(f"{domain} write probe failed: {error}") from error


def verify_live(connection, check: str, domain: str) -> None:
    cur = connection.cursor()
    if check in ("twin", "case"):
        _require_table(cur, "pcf", "StateRecords")
        _require_table(cur, "pcf", "StateHistory")
        _write_probe(cur, domain)
    elif check == "audit":
        _require_table(cur, "pcf", "AuditTrail")
    elif check == "evidence_vault":
        _require_table(cur, "pcf", "EvidenceVault")
    elif check == "flight_recorder":
        _require_table(cur, "pcf", "FlightRecorder")
    elif check == "ksscp":
        row = cur.execute(
            "SELECT COUNT(*) FROM sys.tables t JOIN sys.schemas s ON s.schema_id=t.schema_id "
            "WHERE s.name='ksscp' AND t.name IN ('Registry','RegistryHistory')").fetchone()
        if not row or row[0] != 2:
            raise ValidationError("ksscp registry tables missing")


def registry_path(root: Path) -> Path:
    override = os.environ.get("KORENET_REGISTRY_YAML", "").strip()
    return Path(override) if override else root / REGISTRY_REL


def flip_registry(root: Path, domains: list[str]) -> tuple[str, str]:
    """Flip currentAuthority->targetAuthority + migrationRequired for requested domains.
    Returns (new_yaml, old_yaml)."""
    path = registry_path(root)
    old_yaml = path.read_text(encoding="utf-8")
    new_yaml = old_yaml
    for domain in domains:
        _, target, _ = DOMAINS[domain]
        # locate the domain block: `domain: X` ... next `domain:` or EOF, flip within it
        pattern = re.compile(
            rf"(domain:\s*{re.escape(domain)}\b(?:(?!\n\s*domain:).)*?)"
            rf"currentAuthority:\s*\"[^\"]+\"", re.S)
        match = pattern.search(new_yaml)
        if not match:
            raise ValidationError(f"Registry entry for {domain} not found")
        block = match.group(0)
        flipped = block[:block.rfind("currentAuthority:")] + f'currentAuthority: "{target}"'
        new_yaml = new_yaml.replace(block, flipped, 1)
        # clear migrationRequired inside the same domain block
        m = re.search(rf"(domain:\s*{re.escape(domain)}\b(?:(?!\n\s*domain:).)*?migrationRequired:\s*)true",
                      new_yaml, re.S)
        if m:
            new_yaml = new_yaml[:m.start(0)] + m.group(1) + "false" + new_yaml[m.end(0):]
    return new_yaml, old_yaml


def emit_verdict(domains: list[str], new_sha: str, evidence: dict[str, Any]) -> dict[str, Any]:
    doc = {
        "eventType": "pcf.authority.cutover",
        "runbookId": RUNBOOK_ID,
        "domains": domains,
        "registryYamlSha256": new_sha,
        "verdict": "NOT_EVIDENCED",
        "movesMoney": False,
        "setsCustomerVisible": False,
        "evidence": {d: {"digest": evidence[d].get("_digest"), "verdict": evidence[d].get("verdict") or evidence[d].get("status")}
                      for d in domains},
    }
    blob = json.dumps(doc, sort_keys=True, separators=(",", ":")).encode()
    sha = hashlib.sha256(blob).hexdigest()
    Path(EVIDENCE_DIR).mkdir(parents=True, exist_ok=True)
    (Path(EVIDENCE_DIR) / f"{sha}.json").write_bytes(blob)
    doc["verdictDigest"] = sha
    return doc


def execute(root: Path, parameters: dict[str, Any]) -> dict[str, Any]:
    domains: list[str] = parameters["domains"]
    apply = parameters["execute"]
    evidence_docs = {d: {**verify_domain_evidence(d, parameters["domainEvidence"][d]),
                         "_digest": parameters["domainEvidence"][d]} for d in domains}
    with closing(connect_sql()) as connection:
        for domain in domains:
            verify_live(connection, DOMAINS[domain][2], domain)
        if not apply:
            return {"mode": "DRY_RUN", "domains": domains, "evidenceVerified": len(evidence_docs)}
        new_yaml, old_yaml = flip_registry(root, domains)
        new_sha = hashlib.sha256(new_yaml.encode()).hexdigest()
        if hashlib.sha256(old_yaml.encode()).hexdigest() != parameters["registryYamlSha256"]:
            raise ValidationError("Registry YAML hash mismatch with declared source")
        registry_path(root).write_text(new_yaml, encoding="utf-8")
        verdict = emit_verdict(domains, new_sha, evidence_docs)
        connection.commit()
        return {"mode": "EXECUTE", "domains": domains, "changedDomains": domains,
                "registryYamlSha256": new_sha, "verdictDigest": verdict["verdictDigest"]}


def main() -> int:
    correlation = os.environ.get("KORENET_CORRELATION_ID", "")
    try:
        correlation, parameters = validate_context()
        result = execute(Path(__file__).resolve().parents[1], parameters)
        status, code, reason = "COMPLETED", 0, "PCF authority cutover finished"
    except Exception as error:
        result = {"errorType": type(error).__name__, "requiresStateReconciliation": True}
        if error.args and isinstance(error.args[0], str) and re.fullmatch(r"[A-Z0-9]{5}", error.args[0]):
            result["sqlState"] = error.args[0]
        status, code = "FAILED", 1
        reason = str(error) if isinstance(error, ValidationError) else "PCF authority cutover failed; inspect correlated diagnostics"
    print(json.dumps({"eventType": "pcf.authority.cutover", "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "runbookId": RUNBOOK_ID, "source": RUNBOOK_ID, "correlationId": correlation,
        "causationId": correlation, "severity": "HIGH" if code else "LOW", "status": status,
        "reason": reason, "movesMoney": False, "setsCustomerVisible": False, **result}), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
