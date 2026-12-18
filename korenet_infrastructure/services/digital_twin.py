# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
KoreNet Digital Twin — isolated, synthetic-data replica engine.

Implements the Digital Twin doctrine
(docs/architecture/enhancements/100-digital-twin-environment.md): a high-fidelity
but *fully isolated* replica used for experiments. Per §H/§I/§N/§O the twin:

  * runs on SYNTHETIC or ANONYMIZED data only — never a copy of production data;
  * carries NO production credentials, endpoints, or connection strings;
  * is network-sealed from production (enforced at the infra layer by the
    default-deny NetworkPolicy in orchestration/twin/twin-namespace.template.yaml);
  * connects to NO real money rails;
  * is provisioned only after an isolation check passes, and is teardown-enforced.

This module is the *runtime* implementation that backs the ``/api/v1/twin`` API.
It is self-contained (stdlib only) so it runs in the app's in-memory dev mode and
under unit tests without PostgreSQL or Service Bus. A ``DIGITAL_TWIN_DDL`` constant
and ``to_row`` mapper are provided for the persistent (ops.digital_twin) mode.

Nothing in this module moves money, touches production, or executes an ungated
state change on the live platform. The isolation guard fails CLOSED.
"""

from __future__ import annotations

import hashlib
import json
import logging
import random
import threading
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger("KoreNet.DigitalTwin")

# --------------------------------------------------------------------------- #
# Constants / doctrine
# --------------------------------------------------------------------------- #

SOURCE = "digital-twin"
AUDIT_TOPIC = "korenet-infrastructure-errors"

ALLOWED_DATA_PROFILES = ("synthetic", "anonymized")

# The production Azure subscription. The twin MUST run in a different one.
PROD_SUBSCRIPTION_ID = "5ebb02ce-71f3-409b-91d3-e33bd7352b03"

# Substrings that, if present in any provided config value, indicate a
# production endpoint / secret has leaked into the twin request. Detection ->
# isolation breach -> provisioning refused (fail-closed).
_PROD_MARKERS = (
    "korenetprod",
    "korenetsacr",
    "akskoreneet",
    ".database.windows.net",
    "servicebus.windows.net",
    "blob.core.windows.net",
    "vault.azure.net",
    PROD_SUBSCRIPTION_ID,
)

# Patterns that look like real secrets / connection strings.
_SECRET_MARKERS = (
    "accountkey=",
    "sharedaccesskey=",
    "password=",
    "pwd=",
    "postgres://",
    "postgresql://",
    "server=tcp:",
    "begin private key",
    "begin rsa private key",
    "connectionstring",
)

# Production hostnames the twin must never be pointed at. Synthetic hosts under
# the reserved *.twin.local suffix are always allowed.
_PROD_HOST_SUFFIX = ".korenet.cloud"


class IsolationError(ValueError):
    """Raised when a twin request would breach production isolation."""


class TwinState:
    PROVISIONING = "PROVISIONING"
    ACTIVE = "ACTIVE"
    TORN_DOWN = "TORN_DOWN"


# ops.digital_twin — persistent-mode schema (doctrine §G). In-memory mode does
# not require this; it is used only when a PostgreSQL backend is wired in.
DIGITAL_TWIN_DDL = """
CREATE SCHEMA IF NOT EXISTS ops;
CREATE TABLE IF NOT EXISTS ops.digital_twin (
    twin_id             UUID PRIMARY KEY,
    source_topology_sha TEXT        NOT NULL,
    data_profile        TEXT        NOT NULL,
    state               TEXT        NOT NULL,
    provisioned_at      TIMESTAMPTZ NOT NULL,
    torn_down_at        TIMESTAMPTZ
);
""".strip()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------- #
# Isolation guard
# --------------------------------------------------------------------------- #


def _iter_strings(obj: Any) -> List[str]:
    """Recursively collect every string in a nested config structure."""
    out: List[str] = []
    if isinstance(obj, str):
        out.append(obj)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            out.append(str(k))
            out.extend(_iter_strings(v))
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            out.extend(_iter_strings(v))
    return out


def verify_isolation(
    *,
    data_profile: str,
    twin_subscription: str,
    source_config: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Verify a twin request cannot reach production. Returns an isolation report.

    Fail-closed: any violation collects a reason; callers treat a non-empty
    ``violations`` list as a hard refusal.
    """
    violations: List[str] = []
    source_config = source_config or {}

    if data_profile not in ALLOWED_DATA_PROFILES:
        violations.append(
            f"data_profile '{data_profile}' not in {ALLOWED_DATA_PROFILES}; "
            "the twin must use synthetic or anonymized data only"
        )

    if not twin_subscription or not twin_subscription.strip():
        violations.append(
            "twin_subscription is required and must be a non-prod subscription"
        )
    elif twin_subscription.strip() == PROD_SUBSCRIPTION_ID:
        violations.append(
            "twin_subscription equals the production subscription — isolation breach"
        )

    for s in _iter_strings(source_config):
        low = s.lower()
        for marker in _PROD_MARKERS:
            if marker.lower() in low:
                violations.append(
                    f"production marker '{marker}' present in config value"
                )
        for marker in _SECRET_MARKERS:
            if marker in low:
                violations.append(
                    f"secret-like value ('{marker}') present in config — refused"
                )
        # A prod hostname (…​.korenet.cloud) that is not a synthetic *.twin.local host.
        if _PROD_HOST_SUFFIX in low and ".twin.local" not in low:
            violations.append(
                f"production hostname reference ('{s}') present in config"
            )

    return {
        "isolated": len(violations) == 0,
        "dataProfile": data_profile,
        "twinSubscription": twin_subscription,
        "violations": violations,
        "checkedAt": _now_iso(),
    }


# --------------------------------------------------------------------------- #
# Synthetic data generator
# --------------------------------------------------------------------------- #

# Obviously-synthetic corridors/currencies so a twin dataset can never be
# mistaken for production data.
_SYN_CORRIDORS = ("ZA-XX", "XX-ZA", "AA-BB", "BB-AA", "QQ-ZZ")
_SYN_CURRENCIES = ("XTS", "XXX")  # ISO test/no-currency codes only


def generate_synthetic_dataset(*, seed: int, records: int = 25) -> Dict[str, Any]:
    """Deterministically generate a synthetic settlement dataset.

    Uses a seeded RNG so a given seed always yields the same dataset (required
    for reproducible experiments). Identifiers are prefixed ``SYN-`` and amounts
    use ``Decimal`` (no float rounding). No production value is ever read.
    """
    rng = random.Random(seed)
    rows: List[Dict[str, Any]] = []
    for i in range(records):
        amount = Decimal(rng.randint(1_00, 9_999_99)) / Decimal(100)  # 1.00 .. 9999.99
        rows.append(
            {
                "syntheticId": f"SYN-{seed:08x}-{i:04d}",
                "corridor": rng.choice(_SYN_CORRIDORS),
                "currency": rng.choice(_SYN_CURRENCIES),
                "amount": f"{amount:.2f}",  # string — never a rounded float
                "status": rng.choice(("PENDING", "UNCONFIRMED", "EXCEPTION")),
            }
        )
    total = sum(Decimal(r["amount"]) for r in rows)
    return {
        "seed": seed,
        "recordCount": len(rows),
        "totalValue": f"{total:.2f}",
        "currencySet": sorted({r["currency"] for r in rows}),
        "records": rows,
        "generatedAt": _now_iso(),
        "synthetic": True,
    }


# --------------------------------------------------------------------------- #
# Manager
# --------------------------------------------------------------------------- #


class DigitalTwinManager:
    """Thread-safe, in-memory Digital Twin lifecycle manager.

    Every mutating call emits a structured event (correlationId / causationId /
    timestamp / source / eventType / severity). An optional ``event_sink``
    callable receives each event (e.g. to forward to Service Bus); by default
    events are logged and retained in-memory. The manager never contacts
    production and never moves money.
    """

    def __init__(
        self, event_sink: Optional[Callable[[Dict[str, Any]], None]] = None
    ) -> None:
        self._lock = threading.RLock()
        self._twins: Dict[str, Dict[str, Any]] = {}
        self._datasets: Dict[str, Dict[str, Any]] = {}
        self._experiments: Dict[str, List[Dict[str, Any]]] = {}
        self._events: List[Dict[str, Any]] = []
        self._event_sink = event_sink

    # -- events ----------------------------------------------------------- #
    def _emit(
        self,
        event_type: str,
        *,
        correlation_id: str,
        severity: str = "LOW",
        data: Optional[Dict[str, Any]] = None,
        causation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        event = {
            "eventType": event_type,
            "correlationId": correlation_id,
            "causationId": causation_id,
            "timestamp": _now_iso(),
            "source": SOURCE,
            "severity": severity,
            "auditTopic": AUDIT_TOPIC,
            "data": data or {},
        }
        with self._lock:
            self._events.append(event)
        logger.info(json.dumps(event))
        if self._event_sink is not None:
            try:
                self._event_sink(event)
            except Exception:  # pragma: no cover - sink must never break the flow
                logger.exception("digital-twin event sink failed")
        return event

    def events(self) -> List[Dict[str, Any]]:
        with self._lock:
            return list(self._events)

    # -- provisioning ----------------------------------------------------- #
    def provision(
        self,
        *,
        data_profile: str = "synthetic",
        twin_subscription: str,
        source_config: Optional[Dict[str, Any]] = None,
        source_topology: Optional[Dict[str, Any]] = None,
        records: int = 25,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Provision an isolated synthetic twin. Fails closed on isolation breach."""
        correlation_id = correlation_id or str(uuid.uuid4())
        report = verify_isolation(
            data_profile=data_profile,
            twin_subscription=twin_subscription,
            source_config=source_config,
        )
        if not report["isolated"]:
            self._emit(
                "korenet.twin.isolation.breached.v1",
                correlation_id=correlation_id,
                severity="HIGH",
                data={"report": report},
            )
            raise IsolationError("; ".join(report["violations"]))

        twin_id = str(uuid.uuid4())
        # SHA of the *sanitized* topology config only (structure, never secrets).
        topo = source_topology or {
            "note": "synthetic-topology",
            "profile": data_profile,
        }
        source_topology_sha = _sha256(
            json.dumps(topo, sort_keys=True, separators=(",", ":"))
        )
        seed = int(source_topology_sha[:8], 16)
        dataset = generate_synthetic_dataset(seed=seed, records=records)

        now = _now_iso()
        record = {
            "twinId": twin_id,
            "sourceTopologySha": source_topology_sha,
            "dataProfile": data_profile,
            "state": TwinState.ACTIVE,
            "twinSubscription": twin_subscription,
            "provisionedAt": now,
            "tornDownAt": None,
            "isolation": report,
            "datasetSummary": {
                "recordCount": dataset["recordCount"],
                "totalValue": dataset["totalValue"],
                "currencySet": dataset["currencySet"],
                "seed": dataset["seed"],
            },
        }
        with self._lock:
            self._twins[twin_id] = record
            self._datasets[twin_id] = dataset
            self._experiments[twin_id] = []

        self._emit(
            "korenet.twin.provisioned.v1",
            correlation_id=correlation_id,
            severity="MEDIUM",
            data={
                "twinId": twin_id,
                "sourceTopologySha": source_topology_sha,
                "dataProfile": data_profile,
            },
        )
        return record

    # -- reads ------------------------------------------------------------ #
    def get(self, twin_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            rec = self._twins.get(twin_id)
            return dict(rec) if rec else None

    def list(self) -> List[Dict[str, Any]]:
        with self._lock:
            return [dict(r) for r in self._twins.values()]

    def get_dataset(self, twin_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            ds = self._datasets.get(twin_id)
            return dict(ds) if ds else None

    def list_experiments(self, twin_id: str) -> List[Dict[str, Any]]:
        with self._lock:
            return [dict(e) for e in self._experiments.get(twin_id, [])]

    # -- experiment harness ---------------------------------------------- #
    def run_experiment(
        self,
        twin_id: str,
        *,
        name: str,
        kind: str = "replay",
        parameters: Optional[Dict[str, Any]] = None,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Run a deterministic experiment against the twin's synthetic dataset.

        Supported kinds (all read the synthetic dataset only):
          * ``replay``    — replays the synthetic settlements, counts by status.
          * ``load-shape``— aggregates synthetic value per corridor.
          * ``what-if``   — applies a numeric ``amountMultiplier`` to totals.
        """
        correlation_id = correlation_id or str(uuid.uuid4())
        parameters = parameters or {}
        with self._lock:
            twin = self._twins.get(twin_id)
            dataset = self._datasets.get(twin_id)
        if twin is None:
            raise KeyError(f"twin '{twin_id}' not found")
        if twin["state"] != TwinState.ACTIVE:
            raise ValueError(f"twin '{twin_id}' is {twin['state']}, not ACTIVE")
        if dataset is None:
            raise KeyError(f"dataset for twin '{twin_id}' not found")

        rows = dataset["records"]
        if kind == "replay":
            counts: Dict[str, int] = {}
            for r in rows:
                counts[r["status"]] = counts.get(r["status"], 0) + 1
            result: Dict[str, Any] = {"statusCounts": counts, "replayed": len(rows)}
        elif kind == "load-shape":
            per: Dict[str, Decimal] = {}
            for r in rows:
                per[r["corridor"]] = per.get(r["corridor"], Decimal(0)) + Decimal(
                    r["amount"]
                )
            result = {
                "valueByCorridor": {k: f"{v:.2f}" for k, v in sorted(per.items())}
            }
        elif kind == "what-if":
            mult = Decimal(str(parameters.get("amountMultiplier", "1")))
            total = sum(Decimal(r["amount"]) for r in rows) * mult
            result = {"amountMultiplier": f"{mult}", "projectedTotal": f"{total:.2f}"}
        else:
            raise ValueError(f"unknown experiment kind '{kind}'")

        experiment = {
            "experimentId": str(uuid.uuid4()),
            "twinId": twin_id,
            "name": name,
            "kind": kind,
            "parameters": parameters,
            "result": result,
            "completedAt": _now_iso(),
            "synthetic": True,
        }
        with self._lock:
            self._experiments.setdefault(twin_id, []).append(experiment)

        self._emit(
            "korenet.twin.experiment.completed.v1",
            correlation_id=correlation_id,
            severity="LOW",
            data={
                "twinId": twin_id,
                "experimentId": experiment["experimentId"],
                "kind": kind,
            },
        )
        return experiment

    # -- teardown --------------------------------------------------------- #
    def teardown(
        self, twin_id: str, *, correlation_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Tear down a twin: mark TORN_DOWN, drop its synthetic data (enforced)."""
        correlation_id = correlation_id or str(uuid.uuid4())
        with self._lock:
            twin = self._twins.get(twin_id)
            if twin is None:
                raise KeyError(f"twin '{twin_id}' not found")
            twin["state"] = TwinState.TORN_DOWN
            twin["tornDownAt"] = _now_iso()
            # Enforced teardown: synthetic dataset is dropped.
            self._datasets.pop(twin_id, None)
            record = dict(twin)

        self._emit(
            "korenet.twin.torndown.v1",
            correlation_id=correlation_id,
            severity="MEDIUM",
            data={"twinId": twin_id},
        )
        return record

    # -- persistence helper (postgres mode) ------------------------------ #
    @staticmethod
    def to_row(record: Dict[str, Any]) -> Dict[str, Any]:
        """Map a twin record to an ops.digital_twin row dict."""
        return {
            "twin_id": record["twinId"],
            "source_topology_sha": record["sourceTopologySha"],
            "data_profile": record["dataProfile"],
            "state": record["state"],
            "provisioned_at": record["provisionedAt"],
            "torn_down_at": record.get("tornDownAt"),
        }
