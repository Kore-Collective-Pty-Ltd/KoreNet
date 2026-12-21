-- Migration: AddQgmIdentityRegistry
-- Created: 2026-11-01
-- Description: Durable store for the QGM KoreID facet registry â€” canonical
--   KoreIDs, scoped identifier facets (BIC/LEI/IBAN/UETR/...), and scoped
--   pseudonymous aliases. Replaces the process-local ConcurrentDictionary
--   state in KoreIdFacetRegistry (src/KoreNet.Qgm) â€” an in-memory reference
--   implementation that loses all identity bindings on pod restart.
-- Required by: EfKoreIdFacetRegistry (IKoreIdFacetRegistry)

IF OBJECT_ID(N'dbo.QgmKoreIds', N'U') IS NULL
CREATE TABLE [dbo].[QgmKoreIds] (
    [KoreId] nvarchar(128) NOT NULL,
    [SubjectType] nvarchar(64) NOT NULL,
    [RegisteredAtUtc] datetimeoffset(7) NOT NULL,
    CONSTRAINT [PK_QgmKoreIds] PRIMARY KEY ([KoreId])
);

IF OBJECT_ID(N'dbo.QgmKoreIdFacets', N'U') IS NULL
CREATE TABLE [dbo].[QgmKoreIdFacets] (
    [FacetId] nvarchar(128) NOT NULL,
    [KoreId] nvarchar(128) NOT NULL,
    [FacetType] nvarchar(48) NOT NULL,
    [FacetValue] nvarchar(512) NOT NULL,
    [Issuer] nvarchar(256) NOT NULL,
    [Authority] nvarchar(256),
    [Jurisdiction] nvarchar(64),
    [Purpose] nvarchar(512),
    [ValidFromUtc] datetimeoffset(7) NOT NULL,
    [ValidUntilUtc] datetimeoffset(7),
    [Visibility] nvarchar(32) NOT NULL DEFAULT 'MandatedObservers',
    [Classification] nvarchar(64),
    [AccessPolicy] nvarchar(128),
    [DisclosurePolicy] nvarchar(128),
    [TrustAnchorId] nvarchar(128),
    [Signature] nvarchar(512),
    [Revoked] bit NOT NULL DEFAULT 0,
    [RevokedAtUtc] datetimeoffset(7),
    [RevokedReason] nvarchar(512),
    CONSTRAINT [PK_QgmKoreIdFacets] PRIMARY KEY ([FacetId])
);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_QgmKoreIdFacets_KoreId' AND object_id = OBJECT_ID(N'dbo.QgmKoreIdFacets'))
CREATE INDEX [IX_QgmKoreIdFacets_KoreId] ON [dbo].[QgmKoreIdFacets] ([KoreId]);

-- One live (type, value) binding -> one KoreID (spec Â§3: facets cannot fork
-- identity). Revoked rows are excluded so the identifier may be re-issued.
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'UX_QgmKoreIdFacets_TypeValue' AND object_id = OBJECT_ID(N'dbo.QgmKoreIdFacets'))
CREATE UNIQUE INDEX [UX_QgmKoreIdFacets_TypeValue] ON [dbo].[QgmKoreIdFacets] ([FacetType], [FacetValue])
    WHERE [Revoked] = 0;

IF OBJECT_ID(N'dbo.QgmKoreIdAliases', N'U') IS NULL
CREATE TABLE [dbo].[QgmKoreIdAliases] (
    [AliasKoreId] nvarchar(128) NOT NULL,
    [CanonicalKoreId] nvarchar(128) NOT NULL,
    [Scope] nvarchar(256) NOT NULL,
    [CreatedAtUtc] datetimeoffset(7) NOT NULL,
    [ExpiresAtUtc] datetimeoffset(7),
    CONSTRAINT [PK_QgmKoreIdAliases] PRIMARY KEY ([AliasKoreId])
);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'UX_QgmKoreIdAliases_CanonicalScope' AND object_id = OBJECT_ID(N'dbo.QgmKoreIdAliases'))
CREATE UNIQUE INDEX [UX_QgmKoreIdAliases_CanonicalScope] ON [dbo].[QgmKoreIdAliases] ([CanonicalKoreId], [Scope]);
