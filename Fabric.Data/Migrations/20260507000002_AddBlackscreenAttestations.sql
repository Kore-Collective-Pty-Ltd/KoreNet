-- Migration: AddBlackscreenAttestations
-- Created: 2026-05-07
-- Description: Creates BlackscreenAttestations table for sovereign stack attestation registration
-- Required by: POST /api/v1/sovereign/stack/orchestrate-all (AttestationsGlobal phase)

CREATE TABLE IF NOT EXISTS "BlackscreenAttestations" (
    "AttestationId"           character varying(100)  NOT NULL,
    "KoreId"                  character varying(200)  NOT NULL,
    "Uetr"                    character varying(50)   NOT NULL DEFAULT '',
    "Trn"                     character varying(100)  NOT NULL DEFAULT '',
    "SourceModule"            character varying(100)  NOT NULL DEFAULT '',
    "Environment"             character varying(20)   NOT NULL DEFAULT '',
    "CanonicalHash"           character varying(200)  NOT NULL,
    "ArtifactHash"            character varying(200)  NOT NULL DEFAULT '',
    "Signature"               character varying(1000) NOT NULL DEFAULT '',
    "SignatureKeyId"          character varying(100)  NOT NULL DEFAULT '',
    "GeneratedAt"             timestamp with time zone NOT NULL,
    "RegisteredAt"            timestamp with time zone NOT NULL,
    "KipAnchorId"             character varying(100),
    "UllAnchorId"             character varying(100),
    "KesfContractId"          character varying(100),
    "EscrowContractId"        character varying(100),
    "OrchestratorWorkflowId"  character varying(100),
    "AccountContextJson"      text,
    "LayoutVersion"           character varying(20)   NOT NULL DEFAULT 'v1',
    "TrustProfile"            character varying(50)   NOT NULL DEFAULT 'kore',
    CONSTRAINT "PK_BlackscreenAttestations" PRIMARY KEY ("AttestationId")
);

CREATE INDEX IF NOT EXISTS "IX_BlackscreenAttestations_KoreId"
    ON "BlackscreenAttestations" ("KoreId");

CREATE INDEX IF NOT EXISTS "IX_BlackscreenAttestations_Uetr"
    ON "BlackscreenAttestations" ("Uetr");

CREATE INDEX IF NOT EXISTS "IX_BlackscreenAttestations_RegisteredAt"
    ON "BlackscreenAttestations" ("RegisteredAt");

INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
VALUES ('20260507000002_AddBlackscreenAttestations', '10.0.3')
ON CONFLICT ("MigrationId") DO NOTHING;
