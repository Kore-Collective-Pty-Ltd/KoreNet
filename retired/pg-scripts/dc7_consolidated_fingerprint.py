"""DC7 backup-and-fingerprint evidence for the consolidated migration.

RETIRED (PostgreSQL): this script fingerprinted the pre-cutover PostgreSQL
source estate for RB-PG-TO-SQL-MIGRATION-001. The cutover is complete and
KoreNetProd (Azure SQL) is authoritative; the psycopg2 code below is retained
for provenance only and must not be executed. The row-digest method is
PostgreSQL-specific (md5 over the row's text cast) and has no SQL Server
equivalent — a post-cutover fingerprint would need a new SQL Server tool.

Produces deployments/sovereign_evidence/dc7-pg-backup-evidence-consolidated.json
attesting:
  - Azure PostgreSQL managed backup posture (PITR coverage) at capture time
  - per-source-table row count + md5 row digest for every spec entry in
    db/migration-specs/consolidated.spec.json plus the hand-declared core
    sources (RB-PG-TO-SQL-MIGRATION-001)

Digest: md5(string_agg(md5(t::text) ORDER BY md5(t::text))) — content digest,
order-independent in the row stream, deterministic for identical content.
"""

import hashlib
import json
import os
import subprocess
import sys
import urllib.parse
from datetime import datetime, timezone

import psycopg2

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
SPEC = os.path.join(REPO, "db", "migration-specs", "consolidated.spec.json")

# hand-declared core sources still under the same runbook
CORE_SOURCES = [
    ("korenet_fabric", "railsync", "canonical_payment"),
    ("korenet_fabric", "settlement", "inward_statements"),
    ("korenet_fabric", "settlement", "inward_statement_entries"),
    ("korenet_fabric", "settlement", "bank_ack"),
    ("korenet_fabric", "settlement", "inward_confirmations"),
    ("korenet_fabric", "settlement", "payment"),
    ("korenet_fabric", "ledger", "ledger_accounts"),
    ("korenet_fabric", "railsync", "reconciliation_break"),
]


def dsn(db):
    raw = os.environ["KORENET_PG_CONNECTION_STRING"]
    u = urllib.parse.urlparse(raw)
    return dict(
        host=u.hostname,
        port=u.port or 5432,
        user=urllib.parse.unquote(u.username),
        password=urllib.parse.unquote(u.password),
        dbname=db,
        sslmode="require",
    )


def fingerprint_table(cur, schema, table):
    cur.execute(
        f"SELECT count(*), md5(coalesce(string_agg(h, '' ORDER BY h), '')) "
        f'FROM (SELECT md5(t::text) AS h FROM "{schema}"."{table}" t) q'
    )
    rows, digest = cur.fetchone()
    return rows, digest


def main():
    raise RuntimeError(
        "RETIRED: DC7 PostgreSQL fingerprint tool. The cutover is complete; "
        "KoreNetProd (Azure SQL) is authoritative. This script is provenance "
        "only and cannot run (no PostgreSQL source remains)."
    )
    spec = json.load(open(SPEC))
    sources = []  # (db, schema, table)
    seen = set()
    for entries in spec["domains"].values():
        for e in entries:
            sch, tbl = e["source"].split(".", 1)
            key = (e["sourceDb"], sch, tbl)
            if key not in seen:
                seen.add(key)
                sources.append(key)
    for s in CORE_SOURCES:
        if s not in seen:
            seen.add(s)
            sources.append(s)

    # Azure backup posture
    posture = {}
    try:
        out = subprocess.run(
            [
                "az",
                "postgres",
                "flexible-server",
                "show",
                "-n",
                "korenetprog",
                "-g",
                "korenet-prod-rg",
                "--query",
                "{retention:backup.backupRetentionDays,"
                "geo:backup.geoRedundantBackup,"
                "ha:highAvailability.mode}",
                "-o",
                "json",
            ],
            capture_output=True,
            shell=True,
            text=True,
            timeout=60,
        )
        if out.returncode == 0:
            posture = json.loads(out.stdout)
    except Exception as e:
        posture = {"error": str(e)[:200]}

    conns = {}
    fp = {}
    total = 0
    for db, sch, tbl in sorted(sources):
        if db not in conns:
            conns[db] = psycopg2.connect(**dsn(db))
            conns[db].set_session(readonly=True)
        cur = conns[db].cursor()
        try:
            rows, digest = fingerprint_table(cur, sch, tbl)
            fp[f"{db}.{sch}.{tbl}"] = {"rows": rows, "rowDigestMd5": digest}
            total += rows
        except Exception as e:
            conns[db].rollback()
            fp[f"{db}.{sch}.{tbl}"] = {"error": str(e)[:200]}
            print(f"  fingerprint failed {db}.{sch}.{tbl}: {e}", file=sys.stderr)
        finally:
            cur.close()
    for c in conns.values():
        c.close()

    ev = {
        "artifact": "DC7-source-backup-and-fingerprint-consolidated",
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "source": {
            "host": "korenetprog.postgres.database.azure.com",
            "databases": sorted(conns),
            "access": "READ_ONLY",
        },
        "azureBackupPosture": posture,
        "tableCount": len(fp),
        "totalRows": total,
        "sourceFingerprint": fp,
    }
    canon = json.dumps(fp, sort_keys=True).encode()
    ev["fingerprintSha256"] = hashlib.sha256(canon).hexdigest()
    out = os.path.join(
        REPO,
        "deployments",
        "sovereign_evidence",
        "dc7-pg-backup-evidence-consolidated.json",
    )
    json.dump(ev, open(out, "w"), indent=1)
    file_sha = hashlib.sha256(open(out, "rb").read()).hexdigest()
    print(
        json.dumps(
            {
                "file": out,
                "fileSha256": file_sha,
                "fingerprintSha256": ev["fingerprintSha256"],
                "tables": len(fp),
                "totalRows": total,
                "errors": sum(1 for v in fp.values() if "error" in v),
            }
        )
    )


if __name__ == "__main__":
    main()
