using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations
{
    /// <inheritdoc />
    public partial class EternalGatewaySharedTables : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.Sql("""
IF OBJECT_ID(N'[fabric].[Participants]', N'U') IS NULL
BEGIN
    CREATE TABLE [fabric].[Participants] (
        [ParticipantId] uniqueidentifier NOT NULL,
        [SovereignId] nvarchar(128) NOT NULL,
        [LegalName] nvarchar(256) NOT NULL,
        [Jurisdiction] nvarchar(16) NOT NULL,
        [ParticipantType] nvarchar(64) NOT NULL,
        [OidcDiscoveryUrl] nvarchar(512) NOT NULL,
        [OidcClientId] nvarchar(256) NOT NULL,
        [ConstitutionHash] nvarchar(512) NOT NULL,
        [RegisteredAt] datetimeoffset NOT NULL,
        [Status] nvarchar(32) NOT NULL,
        CONSTRAINT [PK_Participants] PRIMARY KEY ([ParticipantId])
    );
    CREATE UNIQUE INDEX [IX_Participants_SovereignId] ON [fabric].[Participants] ([SovereignId]);
    CREATE INDEX [IX_Participants_Jurisdiction] ON [fabric].[Participants] ([Jurisdiction]);
END
""");

            migrationBuilder.Sql("""
IF OBJECT_ID(N'[fabric].[Treaties]', N'U') IS NULL
BEGIN
    CREATE TABLE [fabric].[Treaties] (
        [TreatyId] uniqueidentifier NOT NULL,
        [TreatyName] nvarchar(256) NOT NULL,
        [ParticipantASovereignId] nvarchar(128) NOT NULL,
        [ParticipantAJurisdiction] nvarchar(16) NOT NULL,
        [ParticipantAConstitutionHash] nvarchar(512) NOT NULL,
        [ParticipantBSovereignId] nvarchar(128) NOT NULL,
        [ParticipantBJurisdiction] nvarchar(16) NOT NULL,
        [ParticipantBConstitutionHash] nvarchar(512) NOT NULL,
        [PermittedScopes] nvarchar(512) NOT NULL,
        [RatifiedAt] datetimeoffset NOT NULL,
        [ExpiresAt] datetimeoffset NULL,
        [WithdrawalNoticeDays] int NOT NULL,
        [Status] nvarchar(32) NOT NULL,
        [WithdrawalNoticedAt] datetimeoffset NULL,
        [WithdrawalReason] nvarchar(1024) NULL,
        CONSTRAINT [PK_Treaties] PRIMARY KEY ([TreatyId])
    );
    CREATE INDEX [IX_Treaties_ParticipantASovereignId_ParticipantBSovereignId_Status]
        ON [fabric].[Treaties] ([ParticipantASovereignId], [ParticipantBSovereignId], [Status]);
END
""");

            migrationBuilder.Sql("""
IF OBJECT_ID(N'[fabric].[TreatySignatures]', N'U') IS NULL
BEGIN
    CREATE TABLE [fabric].[TreatySignatures] (
        [SignatureId] uniqueidentifier NOT NULL,
        [TreatyId] uniqueidentifier NOT NULL,
        [CustodianId] nvarchar(128) NOT NULL,
        [Algorithm] nvarchar(32) NOT NULL,
        [Signature] nvarchar(max) NOT NULL,
        [SignedAt] datetimeoffset NOT NULL,
        CONSTRAINT [PK_TreatySignatures] PRIMARY KEY ([SignatureId]),
        CONSTRAINT [FK_TreatySignatures_Treaties_TreatyId]
            FOREIGN KEY ([TreatyId]) REFERENCES [fabric].[Treaties] ([TreatyId]) ON DELETE CASCADE
    );
    CREATE INDEX [IX_TreatySignatures_TreatyId] ON [fabric].[TreatySignatures] ([TreatyId]);
END
""");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.Sql("""
IF OBJECT_ID(N'[fabric].[TreatySignatures]', N'U') IS NOT NULL DROP TABLE [fabric].[TreatySignatures];
IF OBJECT_ID(N'[fabric].[Treaties]', N'U') IS NOT NULL DROP TABLE [fabric].[Treaties];
IF OBJECT_ID(N'[fabric].[Participants]', N'U') IS NOT NULL DROP TABLE [fabric].[Participants];
""");
        }
    }
}
