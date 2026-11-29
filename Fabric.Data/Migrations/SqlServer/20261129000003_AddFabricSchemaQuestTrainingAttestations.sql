-- fabric.QuestTrainingAttestations: EF-baseline-exact creation.
-- The hand-applied 20261101000002 script created dbo.QuestTrainingAttestations,
-- but the EF model (and the now-wired EfQuestTrainingAttestationStore) uses the
-- shared-fabric default schema. Idempotent, additive; dbo table left untouched.
IF NOT EXISTS (SELECT 1 FROM sys.tables t JOIN sys.schemas s ON t.schema_id = s.schema_id WHERE s.name = 'fabric' AND t.name = 'QuestTrainingAttestations')
BEGIN
    CREATE TABLE [fabric].[QuestTrainingAttestations] (
        [CandidateOperatorId] nvarchar(256) NOT NULL,
        [ScenarioId] nvarchar(128) NOT NULL,
        [ShadowCampaignId] nvarchar(128) NOT NULL,
        [Result] nvarchar(32) NOT NULL,
        [AssertionsJson] nvarchar(max) NOT NULL,
        [ExecutedAtUtc] datetime2 NOT NULL,
        [ValidUntilUtc] datetime2 NOT NULL,
        [FailureReason] nvarchar(2000) NULL,
        [Signature] nvarchar(256) NULL,
        [AnchoredAtUtc] datetime2 NOT NULL,
        CONSTRAINT [PK_QuestTrainingAttestations] PRIMARY KEY ([CandidateOperatorId], [ScenarioId])
    )
END
IF NOT EXISTS (SELECT 1 FROM sys.indexes i JOIN sys.tables t ON i.object_id = t.object_id JOIN sys.schemas s ON t.schema_id = s.schema_id WHERE s.name = 'fabric' AND t.name = 'QuestTrainingAttestations' AND i.name = 'IX_QuestTrainingAttestations_ShadowCampaignId')
    CREATE INDEX [IX_QuestTrainingAttestations_ShadowCampaignId] ON [fabric].[QuestTrainingAttestations] ([ShadowCampaignId])
IF NOT EXISTS (SELECT 1 FROM sys.indexes i JOIN sys.tables t ON i.object_id = t.object_id JOIN sys.schemas s ON t.schema_id = s.schema_id WHERE s.name = 'fabric' AND t.name = 'QuestTrainingAttestations' AND i.name = 'IX_QuestTrainingAttestations_ValidUntilUtc')
    CREATE INDEX [IX_QuestTrainingAttestations_ValidUntilUtc] ON [fabric].[QuestTrainingAttestations] ([ValidUntilUtc])
