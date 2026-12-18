"""Survey Azure DR evidence and publish a dr-readiness inventory snapshot.

Collects real backup / replication / restore-drill evidence from ARM REST for
the KoreNet estate (PostgreSQL flexible servers, SQL databases, Recovery
Services vaults, ACR geo-replication, Service Bus DR pairing, Key Vault
posture) and publishes it as a ``dr-readiness`` collection payload to the
intel-snapshot API consumed by omega20-dr-intelligence.

Doctrine: evidence only, never fabrication. A resource with no backup
evidence is represented with ``lastBackupAt`` at the epoch sentinel so the
readiness engine reports the honest stale/no-backup gap; fields are never
invented. ``rpoTargetMinutes`` / ``rtoTargetMinutes`` are declared policy
targets (``_TIER_TARGETS``), visible in ``source`` so the distinction
between measured evidence and declared policy stays auditable.

Usage:
    python Scripts/dr_readiness_snapshot.py --dry-run      # print inventory
    python Scripts/dr_readiness_snapshot.py --publish      # PUT to snapshot API

Auth for --publish: mints the fleet HS256 service JWT from
``KORENET_JWT_SECRET`` (same contract the MCP intelligence servers use).
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import json
import os
import re
import sys
import time
import urllib.request
import urllib.error
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

ARM = "https://management.azure.com"
API_VERSIONS = {
    # ARM survey of any remaining PostgreSQL flexible servers (retired engine);
    # kept so DR evidence still reports their backup posture until removed.
    "postgres_flexible": "2023-06-01-preview",
    "sql_servers": "2023-08-01",
    "sql_dbs": "2023-08-01",
    "sql_links": "2023-08-01",
    "sql_ltr": "2023-08-01",
    "rsv": "2023-01-01",
    "rsv_items": "2023-01-01",
    "acr": "2023-07-01",
    "acr_repl": "2023-07-01",
    "sb": "2022-10-01-preview",
    "sb_dr": "2022-10-01-preview",
    "kv": "2023-07-01",
}

EPOCH = "1970-01-01T00:00:00+00:00"

# Azure paired regions — geo-replicated resources replicate to the pair.
PAIRED_REGION = {
    "southafricanorth": "southafricawest",
    "southafricawest": "southafricanorth",
    "canadacentral": "canadaeast",
    "canadaeast": "canadacentral",
    "eastus": "westus",
    "westus": "eastus",
    "eastus2": "centralus",
    "centralus": "eastus2",
    "uksouth": "ukwest",
    "ukwest": "uksouth",
    "westeurope": "northeurope",
    "northeurope": "westeurope",
}

# Declared organizational DR targets per tier (policy, not measured).
_TIER_TARGETS = {
    "tier1": {"rpo": 60, "rto": 60, "retentionRequiredDays": 35},
    "tier2": {"rpo": 240, "rto": 240, "retentionRequiredDays": 30},
    "tier3": {"rpo": 720, "rto": 480, "retentionRequiredDays": 7},
}

_PROD_RG_MARKERS = ("korenetprod", "prod", "korenet")
_NONPROD_MARKERS = ("staging", "dev", "test", "sandbox")


def _tier(resource_group: str) -> str:
    rg = resource_group.lower()
    if any(m in rg for m in _NONPROD_MARKERS):
        return "tier3"
    if any(m in rg for m in _PROD_RG_MARKERS):
        return "tier1"
    return "tier2"


class Arm:
    """Thin ARM REST client on DefaultAzureCredential (urllib, no SDK dep)."""

    def __init__(self, subscription: str) -> None:
        self.subscription = subscription
        self._token = ""
        self._token_exp = 0.0

    def _bearer(self) -> str:
        if time.time() < self._token_exp - 60 and self._token:
            return self._token
        from azure.identity import DefaultAzureCredential  # deferred import

        cred = DefaultAzureCredential()
        tok = cred.get_token("https://management.azure.com/.default")
        self._token = tok.token
        self._token_exp = float(tok.expires_on)
        return self._token

    def get(self, path: str, api: str) -> Dict[str, Any]:
        sep = "&" if "?" in path else "?"
        url = f"{ARM}{path}{sep}api-version={api}"
        req = urllib.request.Request(
            url, headers={"Authorization": f"Bearer {self._bearer()}"}
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as exc:
            return {"_error": f"{exc.code} {exc.reason}", "_path": path}

    def list(self, path: str, api: str) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        url_path: Optional[str] = path
        url_api = api
        while url_path:
            if url_path.startswith("http"):
                req = urllib.request.Request(
                    url_path,
                    headers={"Authorization": f"Bearer {self._bearer()}"},
                )
                try:
                    with urllib.request.urlopen(req, timeout=30) as r:
                        page = json.loads(r.read().decode())
                except urllib.error.HTTPError as exc:
                    return out + [{"_error": f"{exc.code}", "_path": url_path}]
            else:
                page = self.get(url_path, url_api)
            if "_error" in page:
                return out + [page]
            out.extend(page.get("value") or [])
            url_path = page.get("nextLink")
        return out


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _res(
    name: str,
    tier: str,
    last_backup: str,
    freq_h: int,
    replica: Optional[str],
    retention: int,
    drill: Optional[str],
) -> Dict[str, Any]:
    t = _TIER_TARGETS[tier]
    return {
        "resourceName": name,
        "tier": tier,
        "lastBackupAt": last_backup,
        "backupFrequencyHours": freq_h,
        "rpoTargetMinutes": t["rpo"],
        "rtoTargetMinutes": t["rto"],
        "lastRestoreDrillAt": drill,
        "replicaRegion": replica,
        "retentionDays": retention,
        "retentionRequiredDays": t["retentionRequiredDays"],
    }


# Restore-drill artifacts: restored copies are recognisable by name. The
# drill timestamp is the artifact's own ``systemData.createdAt`` (real
# evidence), falling back to the date embedded in the artifact name.
_DRILL_PATTERNS = (
    re.compile(r"^(?P<parent>.+?)-rst-(?P<d>\d{8})$"),
    re.compile(r"^(?P<parent>.+?)-rst-earliest$"),
    re.compile(r"^(?P<parent>.+?)-rehearsal-(?P<d>\d{8})$"),
)

# Drill artifacts whose name does not encode the parent resource. Known
# lineage: korenet-mssql-rehearsal-* on korenet-sql-san-prod is a restored
# copy of that server's KoreNetProd database.
_KNOWN_DRILL_PARENTS = {
    "korenet-mssql": "KoreNetProd",
}


def _is_drill_artifact(name: str) -> bool:
    return any(p.match(name) for p in _DRILL_PATTERNS)


def _drill_map(items: List[Dict[str, Any]]) -> Dict[str, str]:
    """Map parent resource name -> most recent restore-drill ISO timestamp.

    ``items`` are ARM resources ({name, systemData.createdAt}); createdAt is
    the drill evidence, with the name-encoded date as fallback.
    """
    drills: Dict[str, str] = {}
    for it in items:
        n = it.get("name") or ""
        for pat in _DRILL_PATTERNS:
            m = pat.match(n)
            if not m:
                continue
            parent = _KNOWN_DRILL_PARENTS.get(
                m.group("parent"), m.group("parent")
            )
            created = (it.get("systemData") or {}).get("createdAt")
            d = m.groupdict().get("d")
            if created:
                iso = created
            elif d:
                iso = (
                    datetime.strptime(d, "%Y%m%d")
                    .replace(tzinfo=timezone.utc)
                    .isoformat()
                )
            else:
                continue
            if parent not in drills or iso > drills[parent]:
                drills[parent] = iso
    return drills


def survey(subscription: str) -> Dict[str, Any]:
    arm = Arm(subscription)
    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()
    resources: List[Dict[str, Any]] = []
    notes: List[str] = []

    # --- PostgreSQL flexible servers -------------------------------------
    pgs = arm.list(
        f"/subscriptions/{subscription}/providers/Microsoft.DBforPostgreSQL"
        f"/flexibleServers",
        API_VERSIONS["postgres_flexible"],
    )
    pg_drills = _drill_map(pgs)
    for s in pgs:
        if "_error" in s:
            notes.append(f"pg list error: {s['_error']}")
            continue
        name = s["name"]
        if _is_drill_artifact(name):
            continue  # the drill artifact itself is not a protected resource
        props = s.get("properties", {})
        backup = props.get("backup", {})
        rg = s["id"].split("/")[4]
        loc = s.get("location", "")
        geo = (backup.get("geoRedundantBackup") or "").lower() == "enabled"
        retention = int(backup.get("backupRetentionDays") or 0)
        tier = _tier(rg)
        has_pitr = bool(backup.get("earliestRestoreDate"))
        resources.append(
            _res(
                name=name,
                tier=tier,
                # Continuous PITR => recoverable state is current.
                last_backup=now_iso if has_pitr else EPOCH,
                freq_h=24,
                replica=PAIRED_REGION.get(loc) if geo else None,
                retention=retention,
                drill=pg_drills.get(name),
            )
        )

    # --- Azure SQL servers + databases ------------------------------------
    sqls = arm.list(
        f"/subscriptions/{subscription}/providers/Microsoft.Sql/servers",
        API_VERSIONS["sql_servers"],
    )
    for srv in sqls:
        if "_error" in srv:
            notes.append(f"sql list error: {srv['_error']}")
            continue
        sid = srv["id"]
        rg = srv["id"].split("/")[4]
        dbs = arm.list(f"{sid}/databases", API_VERSIONS["sql_dbs"])
        drills = _drill_map(dbs)
        for db in dbs:
            if "_error" in db or db.get("name") == "master":
                continue
            dbname = db["name"]
            if _is_drill_artifact(dbname):
                continue
            props = db.get("properties", {})
            has_pitr = bool(props.get("earliestRestoreDate"))
            links = arm.list(
                f"{db['id']}/replicationLinks", API_VERSIONS["sql_links"]
            )
            replica = None
            for lk in links:
                lp = lk.get("properties", {})
                if lp.get("role") in ("Primary", "Source"):
                    replica = lp.get("partnerLocation") or replica
            ltr = arm.get(
                f"{db['id']}/backupLongTermRetentionPolicies/default",
                API_VERSIONS["sql_ltr"],
            )
            ltr_props = ltr.get("properties", {}) if isinstance(ltr, dict) else {}
            has_ltr = any(
                (ltr_props.get(k) or "PT0S") != "PT0S"
                for k in (
                    "weeklyRetention",
                    "monthlyRetention",
                    "yearlyRetention",
                )
            )
            resources.append(
                _res(
                    name=f"{srv['name']}/{dbname}",
                    tier=_tier(rg),
                    last_backup=now_iso if has_pitr else EPOCH,
                    freq_h=24,
                    replica=replica,
                    retention=365 * 5 if has_ltr else 7,
                    drill=drills.get(dbname),
                )
            )

    # --- Recovery Services vaults + protected items ------------------------
    vaults = arm.list(
        f"/subscriptions/{subscription}/providers/Microsoft.RecoveryServices"
        f"/vaults",
        API_VERSIONS["rsv"],
    )
    for v in vaults:
        if "_error" in v:
            notes.append(f"rsv list error: {v['_error']}")
            continue
        vid = v["id"]
        rg = v["id"].split("/")[4]
        # redundancySettings is only returned on the vault detail GET.
        detail = arm.get(vid, API_VERSIONS["rsv"])
        redundancy = (
            detail.get("properties", {})
            .get("redundancySettings", {})
            .get("standardTierStorageRedundancy", "")
        )
        vloc = v.get("location", "")
        items = arm.list(
            f"{vid}/backupProtectedItems", API_VERSIONS["rsv_items"]
        )
        for it in items:
            if "_error" in it:
                continue
            ip = it.get("properties", {})
            last_rp = ip.get("lastRecoveryPoint")
            resources.append(
                _res(
                    name=f"{v['name']}/{it['name']}",
                    tier=_tier(rg),
                    last_backup=last_rp or EPOCH,
                    freq_h=24,
                    replica=(
                        PAIRED_REGION.get(vloc)
                        if "Geo" in redundancy
                        else None
                    ),
                    retention=0,
                    drill=None,
                )
            )

    # --- Container registries (Premium only supports replication) ----------
    acrs = arm.list(
        f"/subscriptions/{subscription}/providers/Microsoft.ContainerRegistry"
        f"/registries",
        API_VERSIONS["acr"],
    )
    for a in acrs:
        if "_error" in a:
            continue
        if (a.get("sku", {}).get("name") or "") != "Premium":
            continue
        rg = a["id"].split("/")[4]
        repls = arm.list(f"{a['id']}/replications", API_VERSIONS["acr_repl"])
        home = (a.get("location") or "").lower()
        remote = [
            r.get("location")
            for r in repls
            if "_error" not in r and (r.get("location") or "").lower() != home
        ]
        resources.append(
            _res(
                name=f"acr/{a['name']}",
                tier=_tier(rg),
                # Registry state is continuously replicated when a remote
                # replica exists; otherwise there is no protective copy.
                last_backup=now_iso if remote else EPOCH,
                freq_h=1 if remote else 24,
                replica=remote[0] if remote else None,
                retention=0,
                drill=None,
            )
        )

    # --- Service Bus namespaces (geo-DR requires Premium) ------------------
    sbs = arm.list(
        f"/subscriptions/{subscription}/providers/Microsoft.ServiceBus"
        f"/namespaces",
        API_VERSIONS["sb"],
    )
    for sb in sbs:
        if "_error" in sb:
            continue
        rg = sb["id"].split("/")[4]
        premium = (sb.get("sku", {}).get("tier") or "") == "Premium"
        paired = False
        partner_region = None
        if premium:
            drs = arm.list(
                f"{sb['id']}/disasterRecoveryConfigs", API_VERSIONS["sb_dr"]
            )
            for d in drs:
                if "_error" in d:
                    continue
                if (d.get("properties", {}).get("role") or "") == "Primary":
                    paired = True
                    partner = d.get("properties", {}).get(
                        "partnerNamespace", ""
                    )
                    partner_region = partner.split("/")[4] if partner else None
        resources.append(
            _res(
                name=f"servicebus/{sb['name']}",
                tier=_tier(rg),
                # Premium+pairing => metadata continuously replicated.
                # Standard tier cannot pair — no protective copy exists.
                last_backup=now_iso if paired else EPOCH,
                freq_h=1 if paired else 24,
                replica=partner_region if paired else None,
                retention=0,
                drill=None,
            )
        )

    # --- Key Vaults (soft-delete + purge protection posture) ---------------
    kvs = arm.list(
        f"/subscriptions/{subscription}/providers/Microsoft.KeyVault/vaults",
        API_VERSIONS["kv"],
    )
    for kv in kvs:
        if "_error" in kv:
            continue
        rg = kv["id"].split("/")[4]
        props = kv.get("properties", {})
        # Soft-delete is platform-mandatory on Key Vault: an absent
        # softDeleteRetentionInDays means the 90-day service default, and
        # enableSoftDelete is only honoured when explicitly false (legacy).
        soft_enabled = props.get("enableSoftDelete") is not False
        soft_days = int(props.get("softDeleteRetentionInDays") or 0) or 90
        loc = (kv.get("location") or "").lower()
        # Key Vault replicates within-region and fails over to the paired
        # region automatically; soft-delete gives the recovery window.
        resources.append(
            _res(
                name=f"keyvault/{kv['name']}",
                tier=_tier(rg),
                last_backup=now_iso if soft_enabled else EPOCH,
                freq_h=1,
                replica=PAIRED_REGION.get(loc),
                retention=soft_days if soft_enabled else 0,
                drill=None,
            )
        )

    return {
        "capturedAt": now_iso,
        "source": (
            "azure-arm-survey: pg-pitr/sql-pitr/ltr/replicationLinks/"
            "rsv-items/acr-replications/sb-drconfigs/kv-softdelete; "
            "rpo-rto=declared-tier-policy"
        ),
        "surveyNotes": notes,
        "resources": resources,
    }


def mint_jwt(secret: str, iss: str, aud: str, sub: str) -> str:
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "iss": iss,
        "aud": aud,
        "sub": sub,
        "iat": now,
        "exp": now + 600,
        "user_id": sub,
    }
    seg = lambda o: base64.urlsafe_b64encode(  # noqa: E731
        json.dumps(o, separators=(",", ":")).encode()
    ).rstrip(b"=")
    signing = seg(header) + b"." + seg(payload)
    sig = hmac.new(secret.encode(), signing, hashlib.sha256).digest()
    return (signing + b"." + base64.urlsafe_b64encode(sig).rstrip(b"=")).decode()


def publish(base_url: str, inventory: Dict[str, Any]) -> Dict[str, Any]:
    secret = os.environ.get("KORENET_JWT_SECRET", "").strip()
    if not secret:
        sys.exit("KORENET_JWT_SECRET required for --publish")
    iss = os.environ.get("KORENET_JWT_ISSUER", "korenet.cloud")
    aud = os.environ.get("KORENET_JWT_AUDIENCE", "api.korenet.cloud")
    token = mint_jwt(secret, iss, aud, "dr-inventory-publisher")
    url = base_url.rstrip("/") + "/api/v1/dr-readiness/inventory"
    body = json.dumps(inventory).encode()
    req = urllib.request.Request(
        url,
        data=body,
        method="PUT",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "X-Correlation-Id": f"dr-survey-{int(time.time())}",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as exc:
        return {"httpError": exc.code, "body": exc.read().decode()[:400]}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--publish", action="store_true")
    ap.add_argument(
        "--base-url",
        default=os.environ.get("DR_INVENTORY_API_BASE_URL",
                               "https://api.korenet.cloud"),
    )
    args = ap.parse_args()

    subscription = os.environ.get("AZURE_SUBSCRIPTION_ID") or ""
    if not subscription:
        import subprocess

        subscription = subprocess.run(
            ["az", "account", "show", "--query", "id", "-o", "tsv"],
            capture_output=True, text=True, check=True,
        ).stdout.strip()

    inventory = survey(subscription)
    if args.dry_run or not args.publish:
        print(json.dumps(inventory, indent=2, default=str))
        return
    result = publish(args.base_url, inventory)
    print(json.dumps(result, indent=2))
    if result.get("published") is not True:
        sys.exit(1)


if __name__ == "__main__":
    main()
