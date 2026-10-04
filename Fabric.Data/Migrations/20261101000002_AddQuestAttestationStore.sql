-- Migration: AddQuestAttestationStore
-- Created: 2026-11-01
-- Description: Durable projection for Q.U.E.S.T. training attestations.
--   Replaces the process-local ConcurrentDictionary projection inside
--   KoreChainQuestTrainingAttestationStore so coverage queries are
--   consistent across replicas and restarts. The KoreChain decision log
--   remains the cryptographic authority for each attestation signature.
-- Required by: EfQuestTrainingAttestationStore (IQuestTrainingAttestationStore)

CREATE TABLE IF NOT EXISTS "QuestTrainingAttestations" (
    "CandidateOperatorId" character varying(256) NOT NULL,
    "ScenarioId" character varying(128) NOT NULL,
    "ShadowCampaignId" character varying(128) NOT NULL,
    "Result" character varying(32) NOT NULL,
    "AssertionsJson" text NOT NULL DEFAULT '[]',
    "ExecutedAtUtc" timestamp with time zone NOT NULL,
    "ValidUntilUtc" timestamp with time zone NOT NULL,
    "FailureReason" character varying(2000),
    "Signature" character varying(256),
    "AnchoredAtUtc" timestamp with time zone NOT NULL,
    CONSTRAINT "PK_QuestTrainingAttestations" PRIMARY KEY ("CandidateOperatorId", "ScenarioId")
);

CREATE INDEX IF NOT EXISTS "IX_QuestTrainingAttestations_ValidUntilUtc"
    ON "QuestTrainingAttestations" ("ValidUntilUtc");

CREATE INDEX IF NOT EXISTS "IX_QuestTrainingAttestations_ShadowCampaignId"
    ON "QuestTrainingAttestations" ("ShadowCampaignId");
