"""Versioned LIFE composition checkpoints; no executable or secret serialization."""

from datetime import date, datetime, timezone
from decimal import Decimal
from enum import Enum
import hashlib
import json
import os
import sys

MODULES = frozenset({
    "audit_evidence", "collateral_credit", "compliance_screening", "contribution_revenue",
    "decision_log", "economic_intelligence", "event_governance", "event_lineage",
    "exchange_network", "governance_constitution", "monetary_ledger", "netting",
    "policy_engine", "programmable_money", "proof_of_reserves", "public_goods",
    "rate_limiter", "reputation_engine", "social_recovery", "staking", "trust_registry",
    "trusted_timestamp", "verifiable_credentials", "wallet_treasury",
})
RUNTIME_FIELDS = frozenset({"_sink", "_clock", "_key", "_issuers", "_salt", "_signer", "predicate", "_rep_fn"})


def checkpoint(state):
    nodes = []
    identities = {}

    def encode(value):
        if value is None or type(value) in (str, int, bool):
            return value
        if isinstance(value, Enum):
            return {"enum": value.__class__.__module__ + ":" + value.__class__.__name__, "value": encode(value.value)}
        if isinstance(value, Decimal):
            return {"decimal": str(value)}
        if isinstance(value, datetime):
            return {"datetime": value.isoformat()}
        if isinstance(value, date):
            return {"date": value.isoformat()}
        if isinstance(value, float):
            return {"float": value.hex()}
        if isinstance(value, dict):
            return {"dict": [[encode(key), encode(item)] for key, item in value.items()]}
        for container, name in ((list, "list"), (tuple, "tuple"), (set, "set"), (frozenset, "frozenset")):
            if isinstance(value, container):
                return {name: [encode(item) for item in value]}
        kind = value.__class__
        if value is not state and (kind.__module__ not in MODULES or not hasattr(value, "__dict__")):
            raise TypeError("Unsupported LIFE checkpoint type: " + kind.__name__)
        identity = id(value)
        if identity in identities:
            return {"ref": identities[identity]}
        index = len(nodes)
        identities[identity] = index
        node = {"type": "STATE" if value is state else kind.__module__ + ":" + kind.__name__, "fields": {}}
        nodes.append(node)
        for key, item in vars(value).items():
            if key in RUNTIME_FIELDS:
                continue
            if callable(item):
                raise TypeError("Unsupported LIFE callback field: " + key)
            node["fields"][key] = encode(item)
        return {"ref": index}

    root = encode(state)
    return {"schemaVersion": 1, "root": root, "nodes": nodes}


def restore(document, template):
    if document.get("schemaVersion") != 1:
        raise ValueError("Unsupported LIFE checkpoint version")
    objects = []
    for node in document["nodes"]:
        name = node["type"]
        if name == "STATE":
            kind = template.__class__
        else:
            module, classname = name.split(":", 1)
            if module not in MODULES:
                raise ValueError("Unapproved LIFE checkpoint class")
            kind = vars(sys.modules[module]).get(classname)
            if not isinstance(kind, type) or kind.__module__ != module:
                raise ValueError("Unknown LIFE checkpoint class")
        objects.append(kind.__new__(kind))

    def decode(value):
        if not isinstance(value, dict):
            return value
        if "ref" in value:
            return objects[value["ref"]]
        if "decimal" in value:
            return Decimal(value["decimal"])
        if "datetime" in value:
            return datetime.fromisoformat(value["datetime"])
        if "date" in value:
            return date.fromisoformat(value["date"])
        if "float" in value:
            return float.fromhex(value["float"])
        if "enum" in value:
            module, classname = value["enum"].split(":", 1)
            if module not in MODULES:
                raise ValueError("Unapproved LIFE checkpoint enum")
            kind = vars(sys.modules[module])[classname]
            if not issubclass(kind, Enum):
                raise ValueError("Invalid LIFE checkpoint enum")
            return kind(decode(value["value"]))
        if "dict" in value:
            return {decode(key): decode(item) for key, item in value["dict"]}
        for name, kind in (("list", list), ("tuple", tuple), ("set", set), ("frozenset", frozenset)):
            if name in value:
                return kind(decode(item) for item in value[name])
        raise ValueError("Malformed LIFE checkpoint value")

    for node, target in zip(document["nodes"], objects):
        if any(key in RUNTIME_FIELDS for key in node["fields"]):
            raise ValueError("LIFE checkpoint contains runtime secret or callback fields")
        for key, value in node["fields"].items():
            object.__setattr__(target, key, decode(value))
    state = decode(document["root"])
    state._sink = lambda subject, body: state._emit(subject, body)
    kernel_module = sys.modules["governance_constitution"]
    charter_kernel = kernel_module.ConstitutionKernel(state.constitution, event_sink=state._sink)
    for invariant_id, invariant in state.kernel._invariants.items():
        known = charter_kernel._invariants.get(invariant_id)
        if known is None or known.description != invariant.description or known.severity != invariant.severity:
            raise ValueError("Unknown LIFE constitutional predicate")
        object.__setattr__(invariant, "predicate", known.predicate)
    defaults = {type(value): value for value in vars(template).values() if hasattr(value, "__dict__")}
    for target in objects:
        baseline = defaults.get(type(target))
        if baseline:
            for key in RUNTIME_FIELDS:
                if hasattr(baseline, key):
                    setattr(target, key, state._sink if key == "_sink" else getattr(baseline, key))
    state.credit._rep_fn = state._reputation_of
    state.vc_verifier._issuers = {state.vc_issuer_id: state.vc_issuer._key}
    if not state.ledger.validate() or not state.constitution.verify():
        raise ValueError("LIFE checkpoint failed ledger or constitution validation")
    return state


def canonical(document):
    return json.dumps(document, sort_keys=True, separators=(",", ":"), allow_nan=False)


class LifeSqlStore:
    def __init__(self, connect, tenant):
        if not tenant:
            raise ValueError("LIFE SQL tenant required")
        self.connect = connect
        self.tenant = tenant

    def begin(self):
        connection = self.connect()
        try:
            cursor = connection.cursor()
            cursor.execute("SET XACT_ABORT ON; SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;")
            row = cursor.execute("SELECT Version,Payload,PayloadHash FROM life.Checkpoint WITH (UPDLOCK,HOLDLOCK) WHERE TenantId=?", self.tenant).fetchone()
            if row is None:
                raise RuntimeError("LIFE SQL checkpoint missing; explicit reconciled import required")
            if hashlib.sha256(row[1].encode()).hexdigest() != row[2]:
                raise RuntimeError("LIFE SQL checkpoint hash mismatch")
            return connection, row[0], json.loads(row[1])
        except Exception:
            connection.rollback()
            connection.close()
            raise

    def save(self, connection, version, document, operation, correlation):
        body = canonical(document)
        digest = hashlib.sha256(body.encode()).hexdigest()
        cursor = connection.cursor()
        cursor.execute("UPDATE life.Checkpoint SET Version=?,Payload=?,PayloadHash=? WHERE TenantId=? AND Version=?",
                       version + 1, body, digest, self.tenant, version)
        if cursor.rowcount != 1:
            raise RuntimeError("Stale LIFE checkpoint version")
        cursor.execute("INSERT life.History (TenantId,Version,OperationId,CorrelationId,Payload,PayloadHash) VALUES (?,?,?,?,?,?)",
                       self.tenant, version + 1, operation, correlation, body, digest)


def from_env():
    dsn = os.environ.get("LIFE_SQL_WRITER_CONNECTION_STRING", "").strip()
    if not dsn:
        raise RuntimeError("LIFE requires dedicated MSSQL persistence")
    import pyodbc
    return LifeSqlStore(lambda: pyodbc.connect(dsn, autocommit=False, timeout=10), os.environ.get("LIFE_SQL_TENANT_ID", ""))