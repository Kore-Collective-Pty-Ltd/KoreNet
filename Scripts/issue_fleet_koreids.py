#!/usr/bin/env python3
"""Issue KoreIDs to every fleet agent/bot and every platform app, and enforce
the mutual fail-closed KoreID access gate.

KoreNet doctrine: no actor connects to the network without a KoreID, and the
gate is MUTUAL -- an actor (agent / bot / user) is accepted only when BOTH
its own KoreID and the KoreID of the app/platform it operates in verify ACTIVE.
If EITHER side is missing or not ACTIVE, access is rejected (fail-closed).

Identities issued:
  * Every agent in the canonical fleet registry (infra/agent-registry/agents.yaml).
  * The platform apps that themselves require a KoreID: Copilot, KoreNet, Teams.

Retired identities `benjii` and `general-benjii` are merged into `benjii-prime`
and MUST NEVER receive a KoreID -- only `benjii-prime` of the Benjii identities
carries one. This is enforced defensively here even if the registry is edited.

Uses the live KoreIDService (korenet_infrastructure.sovereign.koreid_service);
it does not create a parallel identity system. Issuance is idempotent: an
identity whose `koreSlug` claim already has an ACTIVE KoreID is not re-issued.

Usage:
  python Scripts/issue_fleet_koreids.py                 # issue (idempotent)
  python Scripts/issue_fleet_koreids.py --dry-run       # show plan, issue nothing
  python Scripts/issue_fleet_koreids.py --list          # list current KoreIDs
  python Scripts/issue_fleet_koreids.py --verify APP ACTOR   # test the mutual gate
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

REGISTRY_YAML = REPO_ROOT / "infra" / "agent-registry" / "agents.yaml"
WORKFORCE_ROSTER_JSON = REPO_ROOT / "_all_employees_extracted.json"

logger = logging.getLogger("KoreNet.KoreID.FleetIssuance")

# Retired -- merged into the sovereign PRIME identity `benjii-prime`.
# These MUST NEVER be issued a KoreID. Defensive guard (registry is already
# scrubbed, but this holds even if someone re-adds them).
FORBIDDEN_SLUGS = frozenset({"benjii", "general-benjii"})

# Platform / app identities that themselves require a KoreID for the mutual gate.
PLATFORM_APPS: List[Dict[str, str]] = [
    {"slug": "copilot", "name": "GitHub Copilot (KoreNet)", "class": "PLATFORM_APP"},
    {"slug": "korenet", "name": "KoreNet Platform", "class": "PLATFORM_APP"},
    {"slug": "teams", "name": "Microsoft Teams (KoreNet)", "class": "PLATFORM_APP"},
]

# Preserve slugs already issued by the earlier five-person plan. New roster
# identities use the immutable employee ID so email/name changes do not mint a
# second identity.
LEGACY_USER_SLUG_BY_EMAIL = {
    "guy@korenet.cloud": "guy-vandal",
    "buddyf@korenet.cloud": "buddy-ford",
    "millicent@korenet.cloud": "millicent",
    "brett.riley@korenet.cloud": "brett",
}

# Canonicalization (2026-07-12): exactly ONE human KoreID per named person,
# pinned to a stable slug, primary email and display name (keyed by the
# immutable employee_id). Overrides the roster row so a canonical person is
# never anonymized and always resolves the primary email.
CANONICAL_PEOPLE: Dict[str, Dict[str, str]] = {
    "EMP-002": {
        "slug": "buddy-ford",
        "name": "David Andrew Ford",
        "email": "buddyf@korenet.cloud",
    },
    "EMP-008": {
        "slug": "millicent",
        "name": "Millicent E Bozeman",
        "email": "millicent@korenet.cloud",
    },
    "EMP-001": {
        "slug": "bryan-maiden",
        "name": "Bryan Wayne Maiden",
        "email": "bryan@korenet.cloud",
    },
    "EMP-005": {
        "slug": "guy-vandal",
        "name": "Guy R Vandal",
        "email": "guy@korenet.cloud",
    },
    "EMP-003": {
        "slug": "zaheer-sheikh",
        "name": "Zaheer Mohammed Sheikh",
        "email": "zaheer@korenet.cloud",
    },
    "EMP-007": {"slug": "brett", "name": "Brett Riley", "email": "brett@korenet.cloud"},
    "EMP-013": {
        "slug": "sarah-thompson",
        "name": "Sarah Thompson",
        "email": "sarah@korenet.cloud",
    },
    "EMP-110513": {
        "slug": "superman",
        "name": "Daniel Venges",
        "email": "superman@korenet.cloud",
    },
    "EMP-308736": {
        "slug": "jesse-brookes",
        "name": "Jesse Brookes",
        "email": "jesse@korenet.cloud",
    },
    # Keeps the already-issued slug so her live KoreID chain is not revoked and re-minted.
    "EMP-004": {
        "slug": "employee-emp-004",
        "name": "Lara Lavi",
        "email": "lara@korenet.cloud",
    },
}

# Workforce members with no payroll roster row (the roster also feeds payroll, so
# identity-only people must not be added there). Keyed by immutable Entra object id.
DIRECTORY_ONLY_PEOPLE: List[Dict[str, str]] = [
    {
        "slug": "luke-lee",
        "name": "Luke Lee",
        "email": "luke@korenet.cloud",
        "entra_object_id": "ebc4a742-af77-4bbe-baf4-b52832e5db03",
    },
]

# Duplicate roster rows for a canonical person (same primary email, different
# employee_id). These are DROPPED at load time and their prior KoreIDs REVOKED.
DUPLICATE_EMPLOYEE_IDS = frozenset({"EMP-480554", "EMP-191538", "EMP-366705"})

# Anonymized slugs from earlier runs that a named canonical slug now supersedes.
# The old anonymized KoreID (and its bio/passport/esim children) is REVOKED and
# re-issued under the canonical slug during --canonicalize + issuance.
RENAMED_ANONYMIZED_SLUGS: Dict[str, str] = {
    "employee-emp-001": "bryan-maiden",
    "employee-emp-003": "zaheer-sheikh",
    "employee-emp-013": "sarah-thompson",
    "employee-emp-110513": "superman",
    "employee-emp-308736": "jesse-brookes",
}

AGENT_IDENTITY_CLASS = "FLEET_AGENT"
USER_IDENTITY_CLASS = "HUMAN_USER"
BIOMETRIC_IDENTITY_CLASS = "BIOMETRIC"
ESIM_IDENTITY_CLASS = "ESIM"
TENANT_IDENTITY_CLASS = "TENANT"

# Key Vault path of the LICK HMAC key that seals every KoreID evidence pack
# (env LICK_HMAC_KEY <- k8s korenet-secrets/LICK_HMAC_KEY <- Azure Key Vault).
# Byte-identical key across the sovereign stack (resolve_lick_hmac_key).
LICK_KEY_KV_PATH = "https://koreconfigsa.vault.azure.net/secrets/KORE-LICK-HMAC-KEY"

# Infrastructure entities that also hold a KoreID. The sovereign identity chain
# covers EVERYTHING, not just agents/apps: control planes, the master
# orchestration control plane, swarms, fleets, and every MCP server. Each is
# issued its own KoreID; operating across two of them still requires a passport.
# (slug, display name, identity_class)
INFRA_ENTITIES: List[Dict[str, str]] = [
    {
        "slug": "benjii-prime-mcp",
        "name": "Benjii Prime Master Orchestration Control Plane",
        "class": "MASTER_CONTROL_PLANE",
    },
    {
        "slug": "control-plane",
        "name": "KoreNet Control Plane",
        "class": "CONTROL_PLANE",
    },
    {
        "slug": "koreops-pnr",
        "name": "KoreOps PNR Control Plane",
        "class": "CONTROL_PLANE",
    },
    {"slug": "gbcc", "name": "GBCC Operational Authority", "class": "CONTROL_PLANE"},
    {"slug": "kors", "name": "KORS Orchestrator", "class": "CONTROL_PLANE"},
    {
        "slug": "orchestration-swarm",
        "name": "Benjii Prime Orchestration Swarm",
        "class": "SWARM",
    },
    {
        "slug": "korenet-fleet-plane",
        "name": "KoreNet Fleet (fleet-level identity)",
        "class": "FLEET",
    },
    {"slug": "korenet-mcp", "name": "KoreNet MCP Server", "class": "MCP_SERVER"},
    {"slug": "sql-mcp", "name": "PostgreSQL MCP Server", "class": "MCP_SERVER"},
    {"slug": "github-mcp", "name": "GitHub MCP Server", "class": "MCP_SERVER"},
    {"slug": "devin-mcp", "name": "Devin MCP Server", "class": "MCP_SERVER"},
    {"slug": "koreoracle-mcp", "name": "KoreOracle MCP Server", "class": "MCP_SERVER"},
    {"slug": "graph-mcp", "name": "Microsoft Graph MCP Server", "class": "MCP_SERVER"},
    {"slug": "eventbus-mcp", "name": "EventBus MCP Server", "class": "MCP_SERVER"},
    {
        "slug": "fabric-proxy-mcp",
        "name": "Fabric Proxy MCP Server",
        "class": "MCP_SERVER",
    },
    {
        "slug": "control-plane-mcp",
        "name": "Control Plane MCP Server",
        "class": "MCP_SERVER",
    },
    {"slug": "settlement-mcp", "name": "Settlement MCP Server", "class": "MCP_SERVER"},
    {"slug": "ull-mcp", "name": "ULL MCP Server", "class": "MCP_SERVER"},
    {
        "slug": "atomic-settlement-mcp",
        "name": "Atomic Settlement MCP Server",
        "class": "MCP_SERVER",
    },
    {
        "slug": "runbook-executor-mcp",
        "name": "Runbook Executor MCP Server",
        "class": "MCP_SERVER",
    },
]


def _load_registry_agents() -> List[Dict[str, Any]]:
    """Return the canonical fleet agents, with retired identities excluded."""
    import yaml  # PyYAML is already a repo dependency (generate_agent_registry.py)

    if not REGISTRY_YAML.exists():
        raise FileNotFoundError(f"Missing canonical registry: {REGISTRY_YAML}")
    with REGISTRY_YAML.open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    agents = data.get("agents", []) or []
    out: List[Dict[str, Any]] = []
    for a in agents:
        slug = str(a.get("slug", "")).strip()
        if not slug:
            continue
        if slug in FORBIDDEN_SLUGS:
            logger.warning(
                "SKIP retired identity '%s' -- merged into benjii-prime; no KoreID issued.",
                slug,
            )
            continue
        out.append(a)
    return out


def _load_workforce_roster() -> List[Dict[str, str]]:
    """Load every canonical workforce row with a stable, unique KoreID slug."""
    if not WORKFORCE_ROSTER_JSON.exists():
        raise FileNotFoundError(
            f"Missing canonical workforce roster: {WORKFORCE_ROSTER_JSON}"
        )

    raw: Any = json.loads(WORKFORCE_ROSTER_JSON.read_text(encoding="utf-8"))
    if not isinstance(raw, list) or not raw:
        raise ValueError("Canonical workforce roster must be a non-empty JSON array")

    users: List[Dict[str, str]] = []
    seen_employee_ids: set[str] = set()
    for index, candidate in enumerate(raw):
        if not isinstance(candidate, dict):
            raise ValueError(f"Workforce roster row {index} must be an object")
        employee_id = str(candidate.get("employee_id") or "").strip().upper()
        name = str(candidate.get("full_name") or "").strip()
        email = str(candidate.get("email") or "").strip().lower()
        if not employee_id or not name:
            raise ValueError(
                f"Workforce roster row {index} is missing employee_id or full_name"
            )
        if employee_id in seen_employee_ids:
            raise ValueError(f"Duplicate workforce employee_id: {employee_id}")
        seen_employee_ids.add(employee_id)
        # Canonicalization: drop known duplicate rows (same person as a canonical
        # survivor under a different employee_id).
        if employee_id in DUPLICATE_EMPLOYEE_IDS:
            logger.warning(
                "SKIP duplicate roster row %s (%s) -- merged into canonical identity.",
                employee_id,
                name,
            )
            continue
        # Pin canonical people to their stable slug / primary email / display name.
        canon = CANONICAL_PEOPLE.get(employee_id)
        if canon:
            slug = canon["slug"]
            name = canon["name"]
            email = canon["email"]
        else:
            slug = LEGACY_USER_SLUG_BY_EMAIL.get(
                email, f"employee-{employee_id.lower()}"
            )
        users.append(
            {
                "slug": slug,
                "name": name,
                "employee_id": employee_id,
                "email": email,
            }
        )
    # Final guard: exactly one row per slug (first/canonical survivor wins).
    deduped: Dict[str, Dict[str, str]] = {}
    for u in users:
        if u["slug"] not in deduped:
            deduped[u["slug"]] = u
        else:
            logger.warning(
                "SKIP slug collision '%s' (employee_id %s) -- kept first.",
                u["slug"],
                u["employee_id"],
            )
    return list(deduped.values())


def _build_service():
    from korenet_infrastructure.sovereign.koreid_service import KoreIDService

    # In production the LICK HMAC key is loaded from Key Vault / env (fail-closed
    # if absent). For local dev only, allow an explicit dev key so issuance can
    # be exercised without secrets -- never use this in production.
    dev_key = None
    have_env = any(
        os.environ.get(k)
        for k in ("KORE_LICK_HMAC_KEY", "KORENET_SIGNING_KEY", "LICK_HMAC_KEY")
    )
    if not have_env and os.environ.get("KOREID_ALLOW_DEV_KEY") == "1":
        dev_key = b"dev-koreid-lick-hmac-key-0123456789abcdef"
        logger.warning(
            "Using DEV LICK HMAC key (KOREID_ALLOW_DEV_KEY=1) -- not for production."
        )
    return KoreIDService(hmac_key=dev_key) if dev_key else KoreIDService()


def _index_by_slug(svc) -> Dict[str, Dict[str, Any]]:
    """Map koreSlug claim -> newest ACTIVE identity record."""
    idx: Dict[str, Dict[str, Any]] = {}
    for rec in svc.list_identities().get("identities", []):
        claims = rec.get("claims") or {}
        slug = claims.get("koreSlug")
        if slug and rec.get("status") == "ACTIVE":
            idx[slug] = rec
    return idx


def _plan() -> List[Dict[str, str]]:
    """The full set of subjects that must hold a KoreID."""
    plan: List[Dict[str, str]] = []
    for app in PLATFORM_APPS:
        plan.append(
            {
                "slug": app["slug"],
                "name": app["name"],
                "identity_class": app["class"],
                "kind": "platform",
            }
        )
    for a in _load_registry_agents():
        plan.append(
            {
                "slug": str(a["slug"]),
                "name": str(a.get("displayName") or a["slug"]),
                "identity_class": AGENT_IDENTITY_CLASS,
                "kind": "agent",
                "botId": str(a.get("botId", "")),
            }
        )
    for u in _load_workforce_roster():
        plan.append(
            {
                "slug": u["slug"],
                "name": u["name"],
                "identity_class": USER_IDENTITY_CLASS,
                "kind": "user",
                "employeeId": u["employee_id"],
                "email": u["email"],
            }
        )
    planned_slugs = {p["slug"] for p in plan}
    for person in DIRECTORY_ONLY_PEOPLE:
        if person["slug"] in planned_slugs:
            continue
        plan.append(
            {
                "slug": person["slug"],
                "name": person["name"],
                "identity_class": USER_IDENTITY_CLASS,
                "kind": "user",
                "email": person["email"],
                "entraObjectId": person["entra_object_id"],
            }
        )
    for e in INFRA_ENTITIES:
        plan.append(
            {
                "slug": e["slug"],
                "name": e["name"],
                "identity_class": e["class"],
                "kind": "infrastructure",
            }
        )
    return plan


def issue_all(dry_run: bool = False) -> Dict[str, Any]:
    svc = _build_service()
    existing = _index_by_slug(svc)
    plan = _plan()
    issued: List[Dict[str, str]] = []
    skipped: List[Dict[str, str]] = []

    for item in plan:
        slug = item["slug"]
        if slug in FORBIDDEN_SLUGS:  # belt-and-braces
            continue
        if slug in existing:
            skipped.append({"slug": slug, "kore_id": existing[slug]["identity_id"]})
            continue
        if dry_run:
            issued.append(
                {"slug": slug, "kore_id": "(dry-run)", "class": item["identity_class"]}
            )
            continue
        claims = {
            "koreSlug": slug,
            "kind": item["kind"],
            "requiresKoreIdToOperate": True,
        }
        if item.get("botId"):
            claims["botId"] = item["botId"]
        if item.get("employeeId"):
            claims["employeeId"] = item["employeeId"]
        if item.get("email"):
            claims["email"] = item["email"]
        if item.get("entraObjectId"):
            claims["entraObjectId"] = item["entraObjectId"]
        rec = svc.issue_identity(item["name"], item["identity_class"], claims)
        issued.append(
            {"slug": slug, "kore_id": rec.identity_id, "class": item["identity_class"]}
        )

    # Second pass: mint a chained biometric (KORE-BIO) KoreID for every fleet
    # agent AND every human user, linked to that subject's KoreID as its parent
    # in the sovereign identity chain (KoreID -> biometric -> passport).
    # Idempotent via koreSlug.
    biometrics: List[Dict[str, str]] = []
    existing_after = existing if dry_run else _index_by_slug(svc)
    for item in plan:
        if item.get("kind") not in ("agent", "user"):
            continue
        agent_slug = item["slug"]
        bio_slug = f"{agent_slug}-bio"
        if bio_slug in existing_after:
            continue
        parent = existing_after.get(agent_slug)
        parent_kid = parent["identity_id"] if parent else None
        if dry_run:
            biometrics.append(
                {"slug": bio_slug, "kore_id": "(dry-run)", "parent": agent_slug}
            )
            continue
        bio_claims = {
            "koreSlug": bio_slug,
            "kind": "biometric",
            "koreIdType": "KORE-BIO",
            "holder": agent_slug,
            "parentKoreId": parent_kid,  # chain link to the agent's KoreID
            "chain": "sovereign-identity",
            "requiresKoreIdToOperate": True,
        }
        bio = svc.issue_identity(
            f"Biometric: {item['name']}", BIOMETRIC_IDENTITY_CLASS, bio_claims
        )
        biometrics.append(
            {
                "slug": bio_slug,
                "kore_id": bio.identity_id,
                "parent": parent_kid or agent_slug,
            }
        )

    # Third pass: mint a chained PASSPORT (KORE-PASS) for every fleet agent AND
    # every human user, parented to that subject's biometric — completing the
    # sovereign identity chain (KoreID -> biometric -> passport). Idempotent.
    # Fourth pass: mint a chained eSIM (KORE-ESIM) sovereign device credential
    # bound to the subject's KoreID. Idempotent via koreSlug.
    passports: List[Dict[str, str]] = []
    esims: List[Dict[str, str]] = []
    index_after_bio = existing if dry_run else _index_by_slug(svc)
    for item in plan:
        if item.get("kind") not in ("agent", "user"):
            continue
        subject_slug = item["slug"]
        if subject_slug in FORBIDDEN_SLUGS:
            continue
        identity_rec = index_after_bio.get(subject_slug)
        identity_kid = identity_rec["identity_id"] if identity_rec else None
        bio_rec = index_after_bio.get(f"{subject_slug}-bio")
        bio_kid = bio_rec["identity_id"] if bio_rec else None

        pass_slug = f"{subject_slug}-passport"
        if pass_slug not in index_after_bio:
            if dry_run:
                passports.append(
                    {"slug": pass_slug, "kore_id": "(dry-run)", "parent": subject_slug}
                )
            else:
                p_claims = {
                    "koreSlug": pass_slug,
                    "kind": "passport",
                    "koreIdType": "KORE-PASS",
                    "holder": subject_slug,
                    "parentKoreId": bio_kid or identity_kid,  # chain: bio -> passport
                    "chain": "sovereign-identity",
                    "requiresKoreIdToOperate": True,
                }
                p = svc.issue_identity(
                    f"Passport: {item['name']}", PASSPORT_IDENTITY_CLASS, p_claims
                )
                passports.append(
                    {
                        "slug": pass_slug,
                        "kore_id": p.identity_id,
                        "parent": bio_kid or identity_kid or subject_slug,
                    }
                )

        esim_slug = f"{subject_slug}-esim"
        if esim_slug not in index_after_bio:
            if dry_run:
                esims.append(
                    {"slug": esim_slug, "kore_id": "(dry-run)", "parent": subject_slug}
                )
            else:
                e_claims = {
                    "koreSlug": esim_slug,
                    "kind": "esim",
                    "koreIdType": "KORE-ESIM",
                    "holder": subject_slug,
                    "parentKoreId": identity_kid,  # eSIM bound to the KoreID
                    "chain": "sovereign-identity",
                    "requiresKoreIdToOperate": True,
                }
                e = svc.issue_identity(
                    f"eSIM: {item['name']}", ESIM_IDENTITY_CLASS, e_claims
                )
                esims.append(
                    {
                        "slug": esim_slug,
                        "kore_id": e.identity_id,
                        "parent": identity_kid or subject_slug,
                    }
                )

    return {
        "dry_run": dry_run,
        "planned": len(plan),
        "issued": issued,
        "skipped_already_active": skipped,
        "biometrics_issued": biometrics,
        "passports_issued": passports,
        "esims_issued": esims,
        "forbidden": sorted(FORBIDDEN_SLUGS),
    }


def issue_tenant(
    slug: str,
    name: str,
    email: Optional[str] = None,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Issue the full sovereign identity chain for a SINGLE tenant entity.

    A tenant is neither a fleet agent, human user, platform app nor an
    infrastructure entity, so it is issued through this explicit single-subject
    path (the tenant-scoped counterpart to :func:`issue_all`). Mints, all
    idempotently keyed by ``koreSlug``:

      * primary TENANT KoreID
      * chained BIOMETRIC (KORE-BIO)  parent = the tenant KoreID
      * chained PASSPORT  (KORE-PASS) parent = the biometric (chain completion)
      * chained eSIM      (KORE-ESIM) parent = the tenant KoreID

    The eSIM is a sovereign device credential; it does NOT provision a carrier
    profile and never fabricates an ICCID / IMSI / MSISDN / activation code.
    """
    slug = (slug or "").strip().lower()
    name = (name or "").strip()
    if not slug or not name:
        raise ValueError("issue_tenant requires a non-empty slug and name")
    if slug in FORBIDDEN_SLUGS:
        raise ValueError(f"slug '{slug}' is a forbidden identity")

    svc = _build_service()
    existing = _index_by_slug(svc)

    issued: List[Dict[str, str]] = []
    skipped: List[Dict[str, str]] = []
    biometrics: List[Dict[str, str]] = []
    passports: List[Dict[str, str]] = []
    esims: List[Dict[str, str]] = []

    # 1) primary TENANT KoreID
    if slug in existing:
        skipped.append({"slug": slug, "kore_id": existing[slug]["identity_id"]})
    elif dry_run:
        issued.append(
            {"slug": slug, "kore_id": "(dry-run)", "class": TENANT_IDENTITY_CLASS}
        )
    else:
        claims = {
            "koreSlug": slug,
            "kind": "tenant",
            "requiresKoreIdToOperate": True,
        }
        if email:
            claims["email"] = email
        rec = svc.issue_identity(name, TENANT_IDENTITY_CLASS, claims)
        issued.append(
            {"slug": slug, "kore_id": rec.identity_id, "class": TENANT_IDENTITY_CLASS}
        )

    # Refresh so chained children parent to the freshly-minted KoreID.
    index_after = existing if dry_run else _index_by_slug(svc)
    identity_kid = (index_after.get(slug) or {}).get("identity_id")

    # 2) chained biometric (KORE-BIO), parent = tenant KoreID
    bio_slug = f"{slug}-bio"
    bio_kid: Optional[str] = None
    if bio_slug in index_after:
        bio_kid = index_after[bio_slug]["identity_id"]
        skipped.append({"slug": bio_slug, "kore_id": bio_kid})
    elif dry_run:
        biometrics.append({"slug": bio_slug, "kore_id": "(dry-run)", "parent": slug})
    else:
        bio = svc.issue_identity(
            f"Biometric: {name}",
            BIOMETRIC_IDENTITY_CLASS,
            {
                "koreSlug": bio_slug,
                "kind": "biometric",
                "koreIdType": "KORE-BIO",
                "holder": slug,
                "parentKoreId": identity_kid,
                "chain": "sovereign-identity",
                "requiresKoreIdToOperate": True,
            },
        )
        bio_kid = bio.identity_id
        biometrics.append(
            {
                "slug": bio_slug,
                "kore_id": bio.identity_id,
                "parent": identity_kid or slug,
            }
        )

    # 3) chained PASSPORT (KORE-PASS), parent = biometric (fallback KoreID)
    pass_slug = f"{slug}-passport"
    if pass_slug in index_after:
        skipped.append(
            {"slug": pass_slug, "kore_id": index_after[pass_slug]["identity_id"]}
        )
    elif dry_run:
        passports.append({"slug": pass_slug, "kore_id": "(dry-run)", "parent": slug})
    else:
        p = svc.issue_identity(
            f"Passport: {name}",
            PASSPORT_IDENTITY_CLASS,
            {
                "koreSlug": pass_slug,
                "kind": "passport",
                "koreIdType": "KORE-PASS",
                "holder": slug,
                "parentKoreId": bio_kid or identity_kid,
                "chain": "sovereign-identity",
                "requiresKoreIdToOperate": True,
            },
        )
        passports.append(
            {
                "slug": pass_slug,
                "kore_id": p.identity_id,
                "parent": bio_kid or identity_kid or slug,
            }
        )

    # 4) chained eSIM sovereign device credential (KORE-ESIM), parent = KoreID
    esim_slug = f"{slug}-esim"
    if esim_slug in index_after:
        skipped.append(
            {"slug": esim_slug, "kore_id": index_after[esim_slug]["identity_id"]}
        )
    elif dry_run:
        esims.append({"slug": esim_slug, "kore_id": "(dry-run)", "parent": slug})
    else:
        e = svc.issue_identity(
            f"eSIM: {name}",
            ESIM_IDENTITY_CLASS,
            {
                "koreSlug": esim_slug,
                "kind": "esim",
                "koreIdType": "KORE-ESIM",
                "holder": slug,
                "parentKoreId": identity_kid,
                "chain": "sovereign-identity",
                "requiresKoreIdToOperate": True,
            },
        )
        esims.append(
            {
                "slug": esim_slug,
                "kore_id": e.identity_id,
                "parent": identity_kid or slug,
            }
        )

    return {
        "dry_run": dry_run,
        "tenant": {"slug": slug, "name": name, "email": email or ""},
        "issued": issued,
        "skipped_already_active": skipped,
        "biometrics_issued": biometrics,
        "passports_issued": passports,
        "esims_issued": esims,
    }


def build_register() -> Dict[str, Any]:
    """Read-only: emit the full enriched sovereign identity register.

    One row per PRIMARY identity (platform/agent/user/infrastructure) with its
    LICK signature, the Key Vault path of the sealing LICK key, and its chained
    biometric / passport / eSIM KoreIDs. No issuance occurs.
    """
    svc = _build_service()
    records = svc.list_identities().get("identities", [])
    children: Dict[str, Dict[str, str]] = {"biometric": {}, "passport": {}, "esim": {}}
    primaries: List[Dict[str, Any]] = []
    for r in records:
        # Register reflects the live canonical set: exclude revoked identities
        # (e.g. anonymized-slug ancestors and deduplicated rows) entirely.
        if (r.get("status") or "").upper() == "REVOKED":
            continue
        claims = r.get("claims") or {}
        kind = claims.get("kind")
        holder = claims.get("holder")
        if kind in children and holder:
            children[kind][holder] = r["identity_id"]
        elif kind in ("platform", "agent", "user", "infrastructure"):
            primaries.append(r)
    rows: List[Dict[str, Any]] = []
    for r in sorted(
        primaries,
        key=lambda x: (
            x["identity_class"],
            ((x.get("claims") or {}).get("koreSlug") or ""),
        ),
    ):
        claims = r.get("claims") or {}
        slug = claims.get("koreSlug")
        rows.append(
            {
                "name": r["subject"],
                "slug": slug,
                "class": r["identity_class"],
                "status": r.get("status", "ACTIVE"),
                "kore_id": r["identity_id"],
                "lick_signature_hex": r.get("lick_signature_hex", ""),
                "canonical_sha256": r.get("canonical_sha256", ""),
                "lick_key_kv_path": LICK_KEY_KV_PATH,
                "biometric_kore_id": children["biometric"].get(slug, ""),
                "passport_kore_id": children["passport"].get(slug, ""),
                "esim_kore_id": children["esim"].get(slug, ""),
                "email": claims.get("email", ""),
            }
        )
    return {"total_primary": len(rows), "register": rows}


def canonicalize(dry_run: bool = False) -> Dict[str, Any]:
    """Enforce one KoreID per named person.

    1. Revoke anonymized primaries superseded by a canonical named slug, plus
       their bio/passport/esim children.
    2. Revoke duplicate identities (extra employee_id for a canonical person),
       but NOT the shared bio/passport/esim child (it belongs to the survivor).
    3. Reconcile surviving canonical identities' subject + primary email.

    Fail-closed; idempotent. Revocation sets status=REVOKED (reversible).
    """
    svc = _build_service()
    actions: Dict[str, Any] = {
        "dry_run": dry_run,
        "revoked_renamed": [],
        "revoked_children": [],
        "revoked_duplicates": [],
        "reconciled": [],
    }
    index = _index_by_slug(svc)  # ACTIVE only, keyed by claims.koreSlug

    # 1. Revoke superseded anonymized primaries + their children.
    for anon_slug, new_slug in RENAMED_ANONYMIZED_SLUGS.items():
        rec = index.get(anon_slug)
        if not rec:
            continue
        for suffix in ("bio", "passport", "esim"):
            child = index.get(f"{anon_slug}-{suffix}")
            if child:
                if not dry_run:
                    svc.revoke_identity(child["identity_id"])
                actions["revoked_children"].append(
                    {"slug": f"{anon_slug}-{suffix}", "kore_id": child["identity_id"]}
                )
        if not dry_run:
            svc.revoke_identity(rec["identity_id"])
        actions["revoked_renamed"].append(
            {"slug": anon_slug, "kore_id": rec["identity_id"], "renamed_to": new_slug}
        )

    # 2. Revoke duplicate identities (by claims.employeeId).
    for r in svc.list_identities().get("identities", []):
        if r.get("status") != "ACTIVE":
            continue
        claims = r.get("claims") or {}
        if str(claims.get("employeeId") or "").upper() in DUPLICATE_EMPLOYEE_IDS:
            if not dry_run:
                svc.revoke_identity(r["identity_id"])
            actions["revoked_duplicates"].append(
                {
                    "employeeId": claims.get("employeeId"),
                    "kore_id": r["identity_id"],
                    "slug": claims.get("koreSlug"),
                }
            )

    # 3. Reconcile surviving canonical identities' subject + primary email.
    index2 = index if dry_run else _index_by_slug(svc)
    for emp, spec in CANONICAL_PEOPLE.items():
        rec = index2.get(spec["slug"])
        if not rec:
            continue  # not yet active (will be minted with canonical values)
        cur = rec.get("claims") or {}
        if cur.get("email") == spec["email"] and rec.get("subject") == spec["name"]:
            continue
        if not dry_run:
            svc.reconcile_identity(
                rec["identity_id"],
                subject=spec["name"],
                claims_update={"email": spec["email"], "employeeId": emp},
            )
        actions["reconciled"].append(
            {
                "slug": spec["slug"],
                "kore_id": rec["identity_id"],
                "email": spec["email"],
                "name": spec["name"],
            }
        )

    return actions


PASSPORT_IDENTITY_CLASS = "PASSPORT"


def issue_passport(
    holder_slug: str, home_entity: str, target_entity: str
) -> Dict[str, Any]:
    """Issue a cross-entity passport (a KoreID-backed credential) that authorizes
    an actor to operate within a target entity that is NOT its home entity.

    Retired identities benjii/general-benjii can never hold a passport.
    """
    if holder_slug in FORBIDDEN_SLUGS:
        raise ValueError(
            f"Refusing to issue a passport to retired identity '{holder_slug}'."
        )
    if home_entity == target_entity:
        raise ValueError(
            "A passport is only required to operate in a DIFFERENT entity than the home entity."
        )
    svc = _build_service()
    claims = {
        "kind": "passport",
        "holder": holder_slug,
        "homeEntity": home_entity,
        "targetEntity": target_entity,
        "requiresKoreIdToOperate": True,
    }
    rec = svc.issue_identity(
        f"Passport: {holder_slug} @ {target_entity}",
        PASSPORT_IDENTITY_CLASS,
        claims,
    )
    return {
        "passportKoreId": rec.identity_id,
        "holder": holder_slug,
        "homeEntity": home_entity,
        "targetEntity": target_entity,
        "status": rec.status,
    }


def _passport_authorizes(
    svc, passport_kore_id: str, holder_slug: str, target_entity: str
) -> Tuple[bool, str]:
    """True only if the passport is ACTIVE and authorizes holder -> target_entity."""
    if not passport_kore_id:
        return False, "no passport supplied for cross-entity operation"
    rec = svc.get_identity(passport_kore_id)
    if rec is None:
        return False, f"passport {passport_kore_id} NOT_FOUND"
    if rec.status != "ACTIVE":
        return False, f"passport {passport_kore_id} {rec.status}"
    if rec.identity_class != PASSPORT_IDENTITY_CLASS:
        return False, f"{passport_kore_id} is not a PASSPORT"
    claims = rec.claims or {}
    if claims.get("holder") != holder_slug:
        return (
            False,
            f"passport holder mismatch (holder={claims.get('holder')}, actor={holder_slug})",
        )
    if claims.get("targetEntity") != target_entity:
        return False, f"passport not valid for entity '{target_entity}'"
    return True, "PASSPORT_VALID"


def verify_mutual(
    app_kore_id: str,
    actor_kore_id: str,
    home_entity: Optional[str] = None,
    operating_entity: Optional[str] = None,
    actor_slug: Optional[str] = None,
    passport_kore_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Fail-closed access gate.

    Tier 1 (mutual KoreID): accept only if BOTH the app KoreID and the actor
    KoreID verify ACTIVE.
    Tier 2 (passport): if the actor operates in an entity OTHER than its home
    entity, a valid passport authorizing (actor -> operating_entity) is also
    required. Same-entity operation needs no passport.
    """
    svc = _build_service()
    app = svc.verify_identity(app_kore_id)
    actor = svc.verify_identity(actor_kore_id)
    reasons = []
    if not app.verified:
        reasons.append(f"app KoreID {app_kore_id} {app.reason}")
    if not actor.verified:
        reasons.append(f"actor KoreID {actor_kore_id} {actor.reason}")

    cross_entity = bool(
        operating_entity and home_entity and operating_entity != home_entity
    )
    passport_ok = True
    passport_reason = "same-entity (no passport required)"
    if cross_entity:
        holder = actor_slug or (
            svc.get_identity(actor_kore_id).claims.get("koreSlug")
            if svc.get_identity(actor_kore_id)
            else None
        )
        passport_ok, passport_reason = _passport_authorizes(
            svc, passport_kore_id or "", holder, operating_entity
        )
        if not passport_ok:
            reasons.append(passport_reason)

    accepted = bool(app.verified and actor.verified and passport_ok)
    decision = {
        "accepted": accepted,
        "appKoreId": app_kore_id,
        "appVerified": app.verified,
        "actorKoreId": actor_kore_id,
        "actorVerified": actor.verified,
        "homeEntity": home_entity,
        "operatingEntity": operating_entity,
        "crossEntity": cross_entity,
        "passportKoreId": passport_kore_id,
        "passportOk": passport_ok,
        "passportReason": passport_reason,
        "reason": "ACCEPTED" if accepted else "REJECTED: " + "; ".join(reasons),
    }
    # Fail-closed audit: rejection is a security-relevant event.
    level = logging.INFO if accepted else logging.WARNING
    logger.log(level, "KoreID access gate: %s", json.dumps(decision))
    return decision


def main() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format='{"ts":"%(asctime)s","level":"%(levelname)s","source":"%(name)s","msg":"%(message)s"}',
    )
    parser = argparse.ArgumentParser(
        description="Issue fleet + platform KoreIDs and test the mutual gate."
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Show the issuance plan without issuing."
    )
    parser.add_argument(
        "--list", action="store_true", help="List current KoreIDs and exit."
    )
    parser.add_argument(
        "--register",
        action="store_true",
        help="Emit the full enriched identity register (read-only) and exit.",
    )
    parser.add_argument(
        "--canonicalize",
        action="store_true",
        help="Revoke duplicate/superseded identities and reconcile canonical survivors.",
    )
    parser.add_argument(
        "--canonicalize-dry-run",
        action="store_true",
        help="Show the canonicalization plan without changing anything.",
    )
    parser.add_argument(
        "--verify",
        nargs=2,
        metavar=("APP_KOREID", "ACTOR_KOREID"),
        help="Test the mutual gate for an app KoreID and an actor KoreID.",
    )
    parser.add_argument(
        "--issue-passport",
        nargs=3,
        metavar=("HOLDER_SLUG", "HOME_ENTITY", "TARGET_ENTITY"),
        help="Issue a cross-entity passport authorizing HOLDER to operate in TARGET_ENTITY.",
    )
    parser.add_argument(
        "--issue-tenant",
        nargs="+",
        metavar="SLUG NAME [EMAIL]",
        help="Issue the full sovereign identity chain (KoreID + BIO + PASSPORT + eSIM) for one tenant entity.",
    )
    parser.add_argument(
        "--verify-cross",
        nargs=5,
        metavar=(
            "APP_KOREID",
            "ACTOR_KOREID",
            "HOME_ENTITY",
            "OPERATING_ENTITY",
            "PASSPORT_KOREID",
        ),
        help="Test the full three-tier gate for a cross-entity operation.",
    )
    args = parser.parse_args()

    if args.issue_passport:
        holder, home, target = args.issue_passport
        print(json.dumps(issue_passport(holder, home, target), indent=2))
        return 0

    if args.issue_tenant:
        parts = list(args.issue_tenant)
        if len(parts) < 2:
            parser.error("--issue-tenant requires at least SLUG and NAME")
        t_slug = parts[0]
        rest = parts[1:]
        # Trailing token containing '@' is treated as the tenant email.
        if len(rest) >= 2 and "@" in rest[-1]:
            t_email = rest[-1]
            t_name = " ".join(rest[:-1])
        else:
            t_email = ""
            t_name = " ".join(rest)
        print(
            json.dumps(
                issue_tenant(t_slug, t_name, t_email or None, dry_run=args.dry_run),
                indent=2,
            )
        )
        return 0

    if args.verify_cross:
        app_id, actor_id, home, operating, passport = args.verify_cross
        print(
            json.dumps(
                verify_mutual(
                    app_id,
                    actor_id,
                    home_entity=home,
                    operating_entity=operating,
                    passport_kore_id=passport,
                ),
                indent=2,
            )
        )
        return 0

    if args.verify:
        print(json.dumps(verify_mutual(args.verify[0], args.verify[1]), indent=2))
        return 0

    if args.list:
        svc = _build_service()
        listing = svc.list_identities()
        rows = [
            {
                "kore_id": r["identity_id"],
                "subject": r["subject"],
                "class": r["identity_class"],
                "slug": (r.get("claims") or {}).get("koreSlug"),
                "status": r["status"],
            }
            for r in listing.get("identities", [])
        ]
        print(json.dumps({"total": listing.get("total"), "identities": rows}, indent=2))
        return 0

    if args.register:
        print(json.dumps(build_register(), indent=2))
        return 0

    if args.canonicalize or args.canonicalize_dry_run:
        print(json.dumps(canonicalize(dry_run=args.canonicalize_dry_run), indent=2))
        return 0

    result = issue_all(dry_run=args.dry_run)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
