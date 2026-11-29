-- Migration: AddQgmIdentityRegistry
-- Created: 2026-11-01
-- Description: Durable store for the QGM KoreID facet registry — canonical
--   KoreIDs, scoped identifier facets (BIC/LEI/IBAN/UETR/...), and scoped
--   pseudonymous aliases. Replaces the process-local ConcurrentDictionary
--   state in KoreIdFacetRegistry (src/KoreNet.Qgm) — an in-memory reference
--   implementation that loses all identity bindings on pod restart.
-- Required by: EfKoreIdFacetRegistry (IKoreIdFacetRegistry)

CREATE TABLE IF NOT EXISTS "QgmKoreIds" (
    "KoreId" character varying(128) NOT NULL,
    "SubjectType" character varying(64) NOT NULL,
    "RegisteredAtUtc" timestamp with time zone NOT NULL,
    CONSTRAINT "PK_QgmKoreIds" PRIMARY KEY ("KoreId")
);

CREATE TABLE IF NOT EXISTS "QgmKoreIdFacets" (
    "FacetId" character varying(128) NOT NULL,
    "KoreId" character varying(128) NOT NULL,
    "FacetType" character varying(48) NOT NULL,
    "FacetValue" character varying(512) NOT NULL,
    "Issuer" character varying(256) NOT NULL,
    "Authority" character varying(256),
    "Jurisdiction" character varying(64),
    "Purpose" character varying(512),
    "ValidFromUtc" timestamp with time zone NOT NULL,
    "ValidUntilUtc" timestamp with time zone,
    "Visibility" character varying(32) NOT NULL DEFAULT 'MandatedObservers',
    "Classification" character varying(64),
    "AccessPolicy" character varying(128),
    "DisclosurePolicy" character varying(128),
    "TrustAnchorId" character varying(128),
    "Signature" character varying(512),
    "Revoked" boolean NOT NULL DEFAULT FALSE,
    "RevokedAtUtc" timestamp with time zone,
    "RevokedReason" character varying(512),
    CONSTRAINT "PK_QgmKoreIdFacets" PRIMARY KEY ("FacetId")
);

CREATE INDEX IF NOT EXISTS "IX_QgmKoreIdFacets_KoreId"
    ON "QgmKoreIdFacets" ("KoreId");

-- One live (type, value) binding -> one KoreID (spec §3: facets cannot fork
-- identity). Revoked rows are excluded so the identifier may be re-issued.
CREATE UNIQUE INDEX IF NOT EXISTS "UX_QgmKoreIdFacets_TypeValue"
    ON "QgmKoreIdFacets" ("FacetType", "FacetValue")
    WHERE "Revoked" = FALSE;

CREATE TABLE IF NOT EXISTS "QgmKoreIdAliases" (
    "AliasKoreId" character varying(128) NOT NULL,
    "CanonicalKoreId" character varying(128) NOT NULL,
    "Scope" character varying(256) NOT NULL,
    "CreatedAtUtc" timestamp with time zone NOT NULL,
    "ExpiresAtUtc" timestamp with time zone,
    CONSTRAINT "PK_QgmKoreIdAliases" PRIMARY KEY ("AliasKoreId")
);

CREATE UNIQUE INDEX IF NOT EXISTS "UX_QgmKoreIdAliases_CanonicalScope"
    ON "QgmKoreIdAliases" ("CanonicalKoreId", "Scope");
