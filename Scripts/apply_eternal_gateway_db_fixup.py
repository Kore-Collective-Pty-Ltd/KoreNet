#!/usr/bin/env python3
"""Apply missing Eternal Gateway tables when Participants exists but Treaties does not."""
from __future__ import annotations

import base64
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Scripts"))
from _sql_env import connect, to_pyodbc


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
IF OBJECT_ID(N'dbo.Treaties', 'U') IS NULL
CREATE TABLE "Treaties" (
    "TreatyId" uniqueidentifier NOT NULL,
    "TreatyName" nvarchar(256) NOT NULL,
    "ParticipantASovereignId" nvarchar(128) NOT NULL,
    "ParticipantAJurisdiction" nvarchar(16) NOT NULL,
    "ParticipantAConstitutionHash" nvarchar(512) NOT NULL,
    "ParticipantBSovereignId" nvarchar(128) NOT NULL,
    "ParticipantBJurisdiction" nvarchar(16) NOT NULL,
    "ParticipantBConstitutionHash" nvarchar(512) NOT NULL,
    "PermittedScopes" nvarchar(512) NOT NULL,
    "RatifiedAt" datetimeoffset NOT NULL,
    "ExpiresAt" datetimeoffset NULL,
    "WithdrawalNoticeDays" int NOT NULL,
    "Status" nvarchar(32) NOT NULL,
    "WithdrawalNoticedAt" datetimeoffset NULL,
    "WithdrawalReason" nvarchar(1024),
    CONSTRAINT "PK_Treaties" PRIMARY KEY ("TreatyId")
);
IF OBJECT_ID(N'dbo.TreatySignatures', 'U') IS NULL
CREATE TABLE "TreatySignatures" (
    "SignatureId" uniqueidentifier NOT NULL,
    "TreatyId" uniqueidentifier NOT NULL,
    "CustodianId" nvarchar(128) NOT NULL,
    "Algorithm" nvarchar(32) NOT NULL,
    "Signature" nvarchar(4096) NOT NULL,
    "SignedAt" datetimeoffset NOT NULL,
    CONSTRAINT "PK_TreatySignatures" PRIMARY KEY ("SignatureId"),
    CONSTRAINT "FK_TreatySignatures_Treaties_TreatyId" FOREIGN KEY ("TreatyId") REFERENCES "Treaties" ("TreatyId") ON DELETE CASCADE
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_Treaties_ParticipantA_ParticipantB_Status' AND object_id = OBJECT_ID(N'dbo.Treaties'))
    CREATE INDEX "IX_Treaties_ParticipantA_ParticipantB_Status" ON "Treaties" ("ParticipantASovereignId", "ParticipantBSovereignId", "Status");
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_TreatySignatures_TreatyId' AND object_id = OBJECT_ID(N'dbo.TreatySignatures'))
    CREATE INDEX "IX_TreatySignatures_TreatyId" ON "TreatySignatures" ("TreatyId");
IF OBJECT_ID(N'dbo.__EFMigrationsHistory', 'U') IS NULL
CREATE TABLE "__EFMigrationsHistory" (
    "MigrationId" nvarchar(150) NOT NULL,
    "ProductVersion" nvarchar(32) NOT NULL,
    CONSTRAINT "PK___EFMigrationsHistory" PRIMARY KEY ("MigrationId")
);
IF NOT EXISTS (SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260526135259_InitialEternalGatewaySchema')
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260526135259_InitialEternalGatewaySchema', '10.0.8');
"""


def main() -> int:
    conn = connect(to_pyodbc(get_conn_str()), autocommit=True, timeout=15)
    cur = conn.cursor()
    cur.execute(
        "SELECT t.name FROM sys.tables t JOIN sys.schemas s ON t.schema_id = s.schema_id WHERE s.name = 'dbo' ORDER BY 1"
    )
    before = [r[0] for r in cur.fetchall()]
    print("before:", before)
    import re

    for batch in re.split(r"(?im)^\s*GO\s*$", FIXUP_SQL):
        if batch.strip():
            cur.execute(batch)
    cur.execute(
        "SELECT t.name FROM sys.tables t JOIN sys.schemas s ON t.schema_id = s.schema_id WHERE s.name = 'dbo' ORDER BY 1"
    )
    after = [r[0] for r in cur.fetchall()]
    print("after:", after)
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
