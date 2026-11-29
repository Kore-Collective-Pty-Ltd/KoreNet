-- Migration: AddQuestAttestationStore
-- Created: 2026-11-01
-- Description: Durable projection for Q.U.E.S.T. training attestations.
--   Replaces the process-local ConcurrentDictionary projection inside
--   KoreChainQuestTrainingAttestationStore so coverage queries are
--   consistent across replicas and restarts. The KoreChain decision log
--   remains the cryptographic authority for each attestation signature.
-- Required by: EfQuestTrainingAttestationStore (IQuestTrainingAttestationStore)

IF OBJECT_ID(N'dbo.QuestTrainingAttestations', N'U') IS NULL
CREATE TABLE [dbo].[QuestTrainingAttestations] (
    [CandidateOperatorId] nvarchar(256) NOT NULL,
    [ScenarioId] nvarchar(128) NOT NULL,
    [ShadowCampaignId] nvarchar(128) NOT NULL,
    [Result] nvarchar(32) NOT NULL,
    [AssertionsJson] nvarchar(max) NOT NULL DEFAULT '[]',
    [ExecutedAtUtc] datetimeoffset(7) NOT NULL,
    [ValidUntilUtc] datetimeoffset(7) NOT NULL,
    [FailureReason] nvarchar(2000),
    [Signature] nvarchar(256),
    [AnchoredAtUtc] datetimeoffset(7) NOT NULL,
    CONSTRAINT [PK_QuestTrainingAttestations] PRIMARY KEY ([CandidateOperatorId], [ScenarioId])
);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_QuestTrainingAttestations_ValidUntilUtc' AND object_id = OBJECT_ID(N'dbo.QuestTrainingAttestations'))
CREATE INDEX [IX_QuestTrainingAttestations_ValidUntilUtc] ON [dbo].[QuestTrainingAttestations] ([ValidUntilUtc]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_QuestTrainingAttestations_ShadowCampaignId' AND object_id = OBJECT_ID(N'dbo.QuestTrainingAttestations'))
CREATE INDEX [IX_QuestTrainingAttestations_ShadowCampaignId] ON [dbo].[QuestTrainingAttestations] ([ShadowCampaignId]);
