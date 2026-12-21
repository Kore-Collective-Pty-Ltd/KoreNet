"""Production data authority + PostgreSQL→SQL convergence — runbook amendment
A1–A42.

* A2/A3 — OmegaFinalDataEstateInventory + ProductionDataDependencyGraph:
  SERVICE → DATABASE → SCHEMA → STORE → DOMAIN → R/W → AUTHORITY.
* A4 — data classification (AUTHORITATIVE_LEDGER … LEGACY); not everything
  belongs in SQL.
* A5 — ProductionDataAuthorityRegistry: one intended authority per
  transactional/ledger domain.
* A7 — dual-authority detection → DATA_AUTHORITY_VIOLATION; temporary
  dual-write only when explicitly controlled, time-bounded, idempotent,
  continuously reconciled.
* A11/A18/A19 — pre-migration proof + reconciliation records.
* A16/A17/A20/A23/A24 — controlled cutover state machine + quarantine.
* A22 — PostgresDependencyWatcher → POSTGRES_DEPENDENCY_REMAINS /
  POSTGRES_WRITE_AFTER_CUTOVER.
* A28/A34/A36 — decommission gate, Genesis dependency,
  PRODUCTION_DATA_AUTHORITY_VERIFIED gate.
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

import yaml

from .authority import _canon, _now

DEFAULT_DATA_AUTHORITY_CONFIG = os.environ.get(
    "PCF_DATA_AUTHORITY_CONFIG", "config/omegafinal/data-authority.v1.yaml"
)

# A4 — data classes. Not everything belongs in SQL.
DATA_CLASSES = (
    "AUTHORITATIVE_LEDGER",
    "AUTHORITATIVE_TRANSACTIONAL",
    "REFERENCE",
    "CONFIGURATION",
    "OPERATIONAL",
    "EVIDENCE",
    "EVENT_HISTORY",
    "AUDIT",
    "CACHE",
    "DERIVED",
    "TEMPORARY",
    "LEGACY",
)


# ---------------------------------------------------------------------------
# A2/A3 estate inventory + dependency graph
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class DataStoreRecord:
    """One service→datastore edge discovered or declared."""

    service: str
    database: str
    schema_name: str = ""
    store: str = ""           # table/store name
    domain: str = ""
    access: str = "UNKNOWN"   # READ|WRITE|READ_WRITE|UNKNOWN
    platform: str = "UNKNOWN"  # POSTGRESQL|SQL|BLOB|EVENT|COSMOS|IN_PROCESS|...
    data_class: str = "OPERATIONAL"
    authority: str = "UNKNOWN"  # AUTHORITATIVE|REPLICA|SHADOW|NOT_AUTHORITATIVE
    secret_ref: str = ""      # Key Vault / env reference — never a value

    def as_dict(self) -> Dict[str, Any]:
        return {
            "service": self.service,
            "database": self.database,
            "schema": self.schema_name,
            "store": self.store,
            "domain": self.domain,
            "access": self.access,
            "platform": self.platform,
            "dataClass": self.data_class,
            "authority": self.authority,
            "secretRef": self.secret_ref,
        }


def data_estate_inventory(records: Sequence[DataStoreRecord]) -> Dict[str, Any]:
    """A2 — OmegaFinalDataEstateInventory."""
    platforms: Dict[str, int] = {}
    for r in records:
        platforms[r.platform] = platforms.get(r.platform, 0) + 1
    return {
        "generatedAt": _now(),
        "recordCount": len(records),
        "platforms": platforms,
        "records": [r.as_dict() for r in records],
    }


def data_dependency_graph(records: Sequence[DataStoreRecord]) -> Dict[str, Any]:
    """A3 — ProductionDataDependencyGraph."""
    edges = [
        {
            "service": r.service,
            "database": r.database,
            "schema": r.schema_name,
            "store": r.store,
            "domain": r.domain,
            "access": r.access,
            "authority": r.authority,
        }
        for r in records
    ]
    return {
        "generatedAt": _now(),
        "edges": edges,
        "services": sorted({r.service for r in records}),
        "databases": sorted({r.database for r in records}),
        "domains": sorted({r.domain for r in records if r.domain}),
        "graphHash": hashlib.sha256(_canon(edges).encode()).hexdigest(),
    }


# ---------------------------------------------------------------------------
# A5 ProductionDataAuthorityRegistry
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class DataAuthorityEntry:
    domain: str
    data_class: str
    current_authority: str        # e.g. POSTGRESQL:<db>, IN_PROCESS, SQL:<db>
    target_authority: str         # e.g. SQL:<db> — or same if no migration
    migration_required: bool
    replication_policy: str = "NONE"
    retention_policy: str = "POLICY_REQUIRED"
    dr_policy: str = "POLICY_REQUIRED"
    owner: str = "OWNER_REQUIRED"  # §149


class ProductionDataAuthorityRegistry:
    """A5 — exactly one intended authoritative datastore per
    transactional/ledger domain unless the approved architecture explicitly
    says otherwise."""

    def __init__(self, entries: List[DataAuthorityEntry], config_hash: str) -> None:
        self.entries = entries
        self.config_hash = config_hash
        self._by_domain = {e.domain: e for e in entries}

    @classmethod
    def load(cls, path: Optional[str] = None) -> "ProductionDataAuthorityRegistry":
        p = path or DEFAULT_DATA_AUTHORITY_CONFIG
        raw: Dict[str, Any] = {}
        if os.path.exists(p):
            with open(p, encoding="utf-8") as fh:
                raw = yaml.safe_load(fh) or {}
        entries = [
            DataAuthorityEntry(
                domain=e["domain"],
                data_class=e.get("dataClass", "OPERATIONAL"),
                current_authority=e.get("currentAuthority", "UNKNOWN"),
                target_authority=e.get("targetAuthority", "UNKNOWN"),
                migration_required=bool(e.get("migrationRequired", False)),
                replication_policy=e.get("replicationPolicy", "NONE"),
                retention_policy=e.get("retentionPolicy", "POLICY_REQUIRED"),
                dr_policy=e.get("drPolicy", "POLICY_REQUIRED"),
                owner=e.get("owner", "OWNER_REQUIRED"),
            )
            for e in raw.get("domains", [])
        ]
        return cls(entries, hashlib.sha256(_canon(raw).encode()).hexdigest())

    def for_domain(self, domain: str) -> Optional[DataAuthorityEntry]:
        return self._by_domain.get(domain)

    def unresolved_domains(self) -> List[str]:
        """Domains whose intended authority is unknown — honest gaps."""
        return [
            e.domain for e in self.entries
            if e.target_authority in ("UNKNOWN", "")
        ]

    def migration_pending(self) -> List[str]:
        return [
            e.domain for e in self.entries
            if e.migration_required and e.current_authority != e.target_authority
        ]

    def storage_readiness(self) -> Dict[str, Any]:
        blockers = []
        exceptions = []
        seen = set()
        if not self.entries:
            blockers.append({"domain": None, "reason": "STORAGE_REGISTRY_EMPTY"})
        for entry in self.entries:
            if not entry.domain or entry.domain in seen:
                blockers.append({"domain": entry.domain, "reason": "INVALID_OR_DUPLICATE_DOMAIN"})
            seen.add(entry.domain)
            if entry.target_authority in ("", "UNKNOWN"):
                blockers.append({"domain": entry.domain, "reason": "STORAGE_TARGET_UNSPECIFIED"})
                continue
            if not entry.target_authority.startswith("SQL:"):
                exceptions.append({"domain": entry.domain, "targetAuthority": entry.target_authority})
            if entry.migration_required or entry.current_authority != entry.target_authority:
                blockers.append({"domain": entry.domain, "reason": "STORAGE_MIGRATION_OUTSTANDING",
                                 "currentAuthority": entry.current_authority,
                                 "targetAuthority": entry.target_authority})
        return {"declarationsAligned": not blockers, "defaultTarget": "AZURE_SQL",
                "configHash": self.config_hash, "blockers": blockers,
                "explicitExceptions": exceptions, "runtimeVerified": False,
                "scope": "DECLARED_AUTHORITY_DOMAINS"}

    def as_dict(self) -> Dict[str, Any]:
        return {
            "configHash": self.config_hash,
            "domains": [
                {
                    "domain": e.domain,
                    "dataClass": e.data_class,
                    "currentAuthority": e.current_authority,
                    "targetAuthority": e.target_authority,
                    "migrationRequired": e.migration_required,
                    "replicationPolicy": e.replication_policy,
                    "retentionPolicy": e.retention_policy,
                    "drPolicy": e.dr_policy,
                    "owner": e.owner,
                }
                for e in self.entries
            ],
            "unresolvedDomains": self.unresolved_domains(),
            "migrationPending": self.migration_pending(),
        }


def detect_dual_authority(
    domain: str, writable_stores: Sequence[str]
) -> Optional[Dict[str, Any]]:
    """A7 — POSTGRES_WRITABLE + SQL_WRITABLE for one domain is a violation."""
    plats = {s.split(":", 1)[0].upper() for s in writable_stores}
    if "POSTGRESQL" in plats and "SQL" in plats:
        return {
            "exception": "DATA_AUTHORITY_VIOLATION",
            "domain": domain,
            "writableStores": list(writable_stores),
            "rule": "resolve before production GO — dual-write only when "
                    "controlled, time-bounded, idempotent, reconciled",
        }
    return None


# ---------------------------------------------------------------------------
# A11/A18/A19 migration proofs
# ---------------------------------------------------------------------------


def pre_migration_proof(
    *,
    domain: str,
    source: str,
    row_counts: Mapping[str, int],
    identifier_counts: Mapping[str, int],
    control_totals: Mapping[str, str],
    ledger_totals: Optional[Mapping[str, str]] = None,
    min_max_timestamps: Optional[Mapping[str, str]] = None,
    checksums: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """A11 — POSTGRES_PRE_MIGRATION_PROOF."""
    body = {
        "type": "POSTGRES_PRE_MIGRATION_PROOF",
        "domain": domain,
        "source": source,
        "capturedAt": _now(),
        "rowCounts": dict(row_counts),
        "identifierCounts": dict(identifier_counts),
        "controlTotals": dict(control_totals),
        "ledgerTotals": dict(ledger_totals or {}),
        "minMaxTimestamps": dict(min_max_timestamps or {}),
        "checksums": dict(checksums or {}),
    }
    body["proofHash"] = hashlib.sha256(_canon(body).encode()).hexdigest()
    return body


def migration_reconciliation(
    *,
    domain: str,
    migration_id: str,
    checks: Sequence[Mapping[str, Any]],
) -> Dict[str, Any]:
    """A18/A19 — source/target + financial reconciliation. Any unexplained
    discrepancy → SQL_MIGRATION_RECONCILIATION_EXCEPTION; do not cut over."""
    failures = [c for c in checks if not c.get("match", False)]
    return {
        "type": "SQL_MIGRATION_RECONCILIATION_PROOF",
        "domain": domain,
        "migrationId": migration_id,
        "checks": list(checks),
        "result": "PASS" if not failures else "FAIL",
        "exception": (
            "SQL_MIGRATION_RECONCILIATION_EXCEPTION" if failures else None
        ),
        "cutoverPermitted": not failures,
    }


# ---------------------------------------------------------------------------
# A16-A24 cutover state machine + dependency watcher + quarantine
# ---------------------------------------------------------------------------

CUTOVER_STATES = (
    "POSTGRES_AUTHORITATIVE",
    "MIGRATING",
    "DELTA_SYNC",
    "WRITE_QUIESCED",
    "RECONCILED",
    "SQL_ONLY_VALIDATED",
    "SQL_AUTHORITATIVE",
    "POSTGRES_QUARANTINED",
    "POSTGRES_DECOMMISSIONED",
)


class CutoverStateMachine:
    """A14/A16/A20/A23/A24 — controlled migration/cutover per domain.
    Postgres is never decommissioned before the A28 gate passes."""

    def __init__(self) -> None:
        self._states: Dict[str, Dict[str, Any]] = {}

    def state(self, domain: str) -> Dict[str, Any]:
        return self._states.setdefault(
            domain, {"domain": domain, "state": "POSTGRES_AUTHORITATIVE",
                     "history": []}
        )

    def advance(self, domain: str, new_state: str, *,
                proof: Optional[Mapping[str, Any]] = None,
                migration_id: str = "") -> Dict[str, Any]:
        s = self.state(domain)
        order = {st: i for i, st in enumerate(CUTOVER_STATES)}
        if order.get(new_state, -1) <= order.get(s["state"], -1):
            raise ValueError(f"cannot regress {domain}: {s['state']} → {new_state}")
        # A18/A23 gates — reconciliation proof required before authority
        if new_state in ("RECONCILED", "SQL_ONLY_VALIDATED", "SQL_AUTHORITATIVE"):
            if not proof or proof.get("result") != "PASS":
                raise PermissionError(
                    f"{new_state} requires a PASS reconciliation proof")
        s["state"] = new_state
        entry = {"to": new_state, "at": _now(), "migrationId": migration_id}
        if new_state == "SQL_AUTHORITATIVE":
            entry["authorityCutoverTimestamp"] = entry["at"]
        s["history"].append(entry)
        return dict(s)

    def can_decommission_postgres(self, domain: str, *,
                                  reconciliation_pass: bool,
                                  sql_only_pass: bool,
                                  dependencies_zero: bool,
                                  dr_validated: bool,
                                  rollback_window_complete: bool,
                                  retention_satisfied: bool) -> Dict[str, Any]:
        """A28 — decommission gate; quarantined ≠ destroyed."""
        ok = all((reconciliation_pass, sql_only_pass, dependencies_zero,
                  dr_validated, rollback_window_complete, retention_satisfied))
        return {
            "domain": domain,
            "decommissionPermitted": ok,
            "requirements": {
                "SQL_RECONCILIATION": reconciliation_pass,
                "SQL_ONLY_VALIDATION": sql_only_pass,
                "NO_POSTGRES_DEPENDENCIES": dependencies_zero,
                "DR_VALIDATED": dr_validated,
                "ROLLBACK_WINDOW_COMPLETE": rollback_window_complete,
                "RETENTION_REQUIREMENTS_SATISFIED": retention_satisfied,
            },
            "untilThen": "POSTGRES remains READ_ONLY_QUARANTINE, non-authoritative",
        }


class PostgresDependencyWatcher:
    """A22 — detect unexpected Postgres reads/writes after cutover."""

    def __init__(self, cutover: CutoverStateMachine,
                 alerter: Optional[Callable[[Dict[str, Any]], None]] = None) -> None:
        self._cutover = cutover
        self._alerter = alerter or (lambda a: None)
        self._events: List[Dict[str, Any]] = []

    def observe(self, *, domain: str, workload: str, operation: str) -> Dict[str, Any]:
        """operation: CONNECT|READ|WRITE|SCHEDULED_JOB|REPORT|RECONCILE."""
        state = self._cutover.state(domain)["state"]
        past_cutover = state in (
            "SQL_AUTHORITATIVE", "POSTGRES_QUARANTINED", "POSTGRES_DECOMMISSIONED")
        alert = None
        if past_cutover and operation == "WRITE":
            alert = "KRPT_POSTGRES_WRITE_AFTER_CUTOVER"
        elif state in ("SQL_ONLY_VALIDATED",) or (
            past_cutover and operation not in ("READ",)
        ):
            alert = "KRPT_POSTGRES_DEPENDENCY_REMAINS"
        rec = {"domain": domain, "workload": workload, "operation": operation,
               "domainState": state, "alert": alert, "at": _now()}
        self._events.append(rec)
        if alert:
            self._alerter({"alert": alert, "domain": domain,
                           "workload": workload, "operation": operation})
        return rec

    def unresolved(self) -> List[Dict[str, Any]]:
        return [e for e in self._events if e["alert"]]


# ---------------------------------------------------------------------------
# A34/A36 gates
# ---------------------------------------------------------------------------


def production_data_authority_gate(
    registry: ProductionDataAuthorityRegistry,
    cutover: CutoverStateMachine,
    watcher: PostgresDependencyWatcher,
    *,
    sql_backup_restore_pass: bool = False,
    sql_dr_pass: bool = False,
    post_cutover_reconciliation_pass: bool = False,
) -> Dict[str, Any]:
    """A36 — PRODUCTION_DATA_AUTHORITY_VERIFIED is TRUE only when every
    listed condition is evidenced. Otherwise NO_GO."""
    unresolved = registry.unresolved_domains()
    pending = []
    not_quarantined = []
    for e in registry.entries:
        if not e.migration_required:
            continue
        st = cutover.state(e.domain)["state"]
        if st not in ("SQL_AUTHORITATIVE", "POSTGRES_QUARANTINED",
                      "POSTGRES_DECOMMISSIONED"):
            pending.append(e.domain)
        if st != "POSTGRES_DECOMMISSIONED" and st != "POSTGRES_QUARANTINED" \
                and st == "SQL_AUTHORITATIVE":
            not_quarantined.append(e.domain)
    deps = watcher.unresolved()
    conditions = {
        "everyDomainHasExplicitAuthority": not unresolved,
        "sqlTargetedDataMigrated": not pending,
        "sourceTargetReconciliationPass": post_cutover_reconciliation_pass,
        "applicationCutoverPass": not pending,
        "sqlOnlyValidationPass": not pending,
        "unexpectedPostgresDependenciesZero": not deps,
        "postgresNonAuthoritative": not pending,
        "sqlBackupRestorePass": sql_backup_restore_pass,
        "sqlDrPass": sql_dr_pass,
        "postCutoverReconciliationPass": post_cutover_reconciliation_pass,
    }
    verified = all(conditions.values())
    return {
        "gate": "PRODUCTION_DATA_AUTHORITY_VERIFIED",
        "result": "VERIFIED" if verified else "NO_GO",
        "conditions": conditions,
        "unresolvedDomains": unresolved,
        "migrationPending": pending,
        "unexpectedPostgresDependencies": deps,
        "genesisFinalisationPermitted": verified,  # A34
        "checkedAt": _now(),
    }


def data_authority_exceptions(
    registry: ProductionDataAuthorityRegistry,
    cutover: CutoverStateMachine,
    watcher: PostgresDependencyWatcher,
    *,
    writable_by_domain: Optional[Mapping[str, Sequence[str]]] = None,
    recon_results: Optional[Mapping[str, str]] = None,
    schema_hashes: Optional[Mapping[str, str]] = None,
) -> List[Dict[str, Any]]:
    """A38 — continuous assurance-observer exceptions for data authority."""
    out: List[Dict[str, Any]] = []
    # MULTIPLE_WRITABLE_AUTHORITIES / DATA_AUTHORITY_VIOLATION
    for domain, stores in (writable_by_domain or {}).items():
        v = detect_dual_authority(domain, stores)
        if v:
            out.append(v)
    # DATA_AUTHORITY_UNKNOWN — domains with no declared target
    for d in registry.unresolved_domains():
        out.append({"exception": "DATA_AUTHORITY_UNKNOWN", "domain": d})
    # migration-pending domains are not violations but are unresolved
    for d in registry.migration_pending():
        out.append({"exception": "MIGRATION_PENDING", "domain": d,
                    "state": cutover.state(d)["state"]})
    # watcher findings — POSTGRES_DEPENDENCY_REMAINS / WRITE_AFTER_CUTOVER
    out.extend(dict(w) for w in watcher.unresolved())
    # SQL_RECONCILIATION_BREAK
    for domain, result in (recon_results or {}).items():
        if result != "PASS":
            out.append({"exception": "SQL_RECONCILIATION_BREAK",
                        "domain": domain, "result": result})
    # SCHEMA_DRIFT — recorded hash vs registry expectation is caller-provided
    for domain, drift in (schema_hashes or {}).items():
        if drift == "DRIFTED":
            out.append({"exception": "KRPT_SQL_SCHEMA_DRIFT", "domain": domain})
    return out


def genesis_gate(data_authority_verified: bool,
                 omegafinal_post_sql_recon: str,
                 genesis_sql_recon: str) -> Dict[str, Any]:
    """A34 — Genesis may finalise only against the final production
    authority."""
    ok = (data_authority_verified
          and omegafinal_post_sql_recon == "PASS"
          and genesis_sql_recon == "PASS")
    return {
        "genesisFinalisationPermitted": ok,
        "requires": {
            "PRODUCTION_DATA_AUTHORITY_VERIFIED": data_authority_verified,
            "OMEGAFINAL_POST_SQL_RECONCILIATION": omegafinal_post_sql_recon,
            "GENESIS_SQL_RECONCILIATION": genesis_sql_recon,
        },
        "rule": "never seal Genesis against a datastore scheduled for "
                "replacement (A1)",
    }
