<<<<<<< origin/main
#!/usr/bin/env python3
"""Apply missing Eternal Gateway tables when Participants exists but Treaties does not."""
from __future__ import annotations

import base64
import re
import subprocess
import sys

import psycopg2


def ado_to_psycopg2(conn_str: str) -> str:
    parts: dict[str, str] = {}
    for part in conn_str.split(";"):
        if "=" not in part:
            continue
        k, v = part.split("=", 1)
        parts[k.strip().lower()] = v.strip()
    host = parts.get("host") or parts.get("server")
    db = parts.get("database") or parts.get("initial catalog")
    user = parts.get("username") or parts.get("user id") or parts.get("uid")
    password = parts.get("password") or parts.get("pwd")
    ssl = (parts.get("ssl mode") or parts.get("sslmode") or "require").lower()
    return f"host={host} dbname={db} user={user} password={password} sslmode={ssl}"


def get_conn_str() -> str:
    if len(sys.argv) > 1:
        return sys.argv[1]
    out = subprocess.check_output(
        [
            "kubectl",
            "get",
            "secret",
            "eternal-gateway-secrets",
            "-n",
            "kore-gateway",
            "-o",
            "jsonpath={.data.db-connection-string}",
        ]
    )
    return base64.b64decode(out).decode()


FIXUP_SQL = """
CREATE TABLE IF NOT EXISTS "Treaties" (
    "TreatyId" uuid NOT NULL,
    "TreatyName" character varying(256) NOT NULL,
    "ParticipantASovereignId" character varying(128) NOT NULL,
    "ParticipantAJurisdiction" character varying(16) NOT NULL,
    "ParticipantAConstitutionHash" character varying(512) NOT NULL,
    "ParticipantBSovereignId" character varying(128) NOT NULL,
    "ParticipantBJurisdiction" character varying(16) NOT NULL,
    "ParticipantBConstitutionHash" character varying(512) NOT NULL,
    "PermittedScopes" character varying(512) NOT NULL,
    "RatifiedAt" timestamp with time zone NOT NULL,
    "ExpiresAt" timestamp with time zone,
    "WithdrawalNoticeDays" integer NOT NULL,
    "Status" character varying(32) NOT NULL,
    "WithdrawalNoticedAt" timestamp with time zone,
    "WithdrawalReason" character varying(1024),
    CONSTRAINT "PK_Treaties" PRIMARY KEY ("TreatyId")
);
CREATE TABLE IF NOT EXISTS "TreatySignatures" (
    "SignatureId" uuid NOT NULL,
    "TreatyId" uuid NOT NULL,
    "CustodianId" character varying(128) NOT NULL,
    "Algorithm" character varying(32) NOT NULL,
    "Signature" character varying(4096) NOT NULL,
    "SignedAt" timestamp with time zone NOT NULL,
    CONSTRAINT "PK_TreatySignatures" PRIMARY KEY ("SignatureId"),
    CONSTRAINT "FK_TreatySignatures_Treaties_TreatyId" FOREIGN KEY ("TreatyId") REFERENCES "Treaties" ("TreatyId") ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS "IX_Treaties_ParticipantASovereignId_ParticipantBSovereignId_St~" ON "Treaties" ("ParticipantASovereignId", "ParticipantBSovereignId", "Status");
CREATE INDEX IF NOT EXISTS "IX_TreatySignatures_TreatyId" ON "TreatySignatures" ("TreatyId");
CREATE TABLE IF NOT EXISTS "__EFMigrationsHistory" (
    "MigrationId" character varying(150) NOT NULL,
    "ProductVersion" character varying(32) NOT NULL,
    CONSTRAINT "PK___EFMigrationsHistory" PRIMARY KEY ("MigrationId")
);
INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
SELECT '20260526135259_InitialEternalGatewaySchema', '10.0.8'
WHERE NOT EXISTS (
  SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260526135259_InitialEternalGatewaySchema'
);
"""


def main() -> int:
    dsn = ado_to_psycopg2(get_conn_str())
    conn = psycopg2.connect(dsn)
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY 1")
    before = [r[0] for r in cur.fetchall()]
    print("before:", before)
    cur.execute(FIXUP_SQL)
    cur.execute("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY 1")
    after = [r[0] for r in cur.fetchall()]
    print("after:", after)
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
=======
#!/usr/bin/env python3
"""Apply missing Eternal Gateway tables when Participants exists but Treaties does not."""
from __future__ import annotations

import base64
import re
import subprocess
import sys

import psycopg2


def ado_to_psycopg2(conn_str: str) -> str:
    parts: dict[str, str] = {}
    for part in conn_str.split(";"):
        if "=" not in part:
            continue
        k, v = part.split("=", 1)
        parts[k.strip().lower()] = v.strip()
    host = parts.get("host") or parts.get("server")
    db = parts.get("database") or parts.get("initial catalog")
    user = parts.get("username") or parts.get("user id") or parts.get("uid")
    password = parts.get("password") or parts.get("pwd")
    ssl = (parts.get("ssl mode") or parts.get("sslmode") or "require").lower()
    return f"host={host} dbname={db} user={user} password={password} sslmode={ssl}"


def get_conn_str() -> str:
    if len(sys.argv) > 1:
        return sys.argv[1]
    out = subprocess.check_output(
        [
            "kubectl",
            "get",
            "secret",
            "eternal-gateway-secrets",
            "-n",
            "kore-gateway",
            "-o",
            "jsonpath={.data.db-connection-string}",
        ]
    )
    return base64.b64decode(out).decode()


FIXUP_SQL = """
CREATE TABLE IF NOT EXISTS "Treaties" (
    "TreatyId" uuid NOT NULL,
    "TreatyName" character varying(256) NOT NULL,
    "ParticipantASovereignId" character varying(128) NOT NULL,
    "ParticipantAJurisdiction" character varying(16) NOT NULL,
    "ParticipantAConstitutionHash" character varying(512) NOT NULL,
    "ParticipantBSovereignId" character varying(128) NOT NULL,
    "ParticipantBJurisdiction" character varying(16) NOT NULL,
    "ParticipantBConstitutionHash" character varying(512) NOT NULL,
    "PermittedScopes" character varying(512) NOT NULL,
    "RatifiedAt" timestamp with time zone NOT NULL,
    "ExpiresAt" timestamp with time zone,
    "WithdrawalNoticeDays" integer NOT NULL,
    "Status" character varying(32) NOT NULL,
    "WithdrawalNoticedAt" timestamp with time zone,
    "WithdrawalReason" character varying(1024),
    CONSTRAINT "PK_Treaties" PRIMARY KEY ("TreatyId")
);
CREATE TABLE IF NOT EXISTS "TreatySignatures" (
    "SignatureId" uuid NOT NULL,
    "TreatyId" uuid NOT NULL,
    "CustodianId" character varying(128) NOT NULL,
    "Algorithm" character varying(32) NOT NULL,
    "Signature" character varying(4096) NOT NULL,
    "SignedAt" timestamp with time zone NOT NULL,
    CONSTRAINT "PK_TreatySignatures" PRIMARY KEY ("SignatureId"),
    CONSTRAINT "FK_TreatySignatures_Treaties_TreatyId" FOREIGN KEY ("TreatyId") REFERENCES "Treaties" ("TreatyId") ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS "IX_Treaties_ParticipantASovereignId_ParticipantBSovereignId_St~" ON "Treaties" ("ParticipantASovereignId", "ParticipantBSovereignId", "Status");
CREATE INDEX IF NOT EXISTS "IX_TreatySignatures_TreatyId" ON "TreatySignatures" ("TreatyId");
CREATE TABLE IF NOT EXISTS "__EFMigrationsHistory" (
    "MigrationId" character varying(150) NOT NULL,
    "ProductVersion" character varying(32) NOT NULL,
    CONSTRAINT "PK___EFMigrationsHistory" PRIMARY KEY ("MigrationId")
);
INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
SELECT '20260526135259_InitialEternalGatewaySchema', '10.0.8'
WHERE NOT EXISTS (
  SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260526135259_InitialEternalGatewaySchema'
);
"""


def main() -> int:
    dsn = ado_to_psycopg2(get_conn_str())
    conn = psycopg2.connect(dsn)
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY 1")
    before = [r[0] for r in cur.fetchall()]
    print("before:", before)
    cur.execute(FIXUP_SQL)
    cur.execute("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY 1")
    after = [r[0] for r in cur.fetchall()]
    print("after:", after)
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
