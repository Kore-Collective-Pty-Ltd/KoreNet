-- =====================================================================
-- Vendor Onboarding domain layer (§19) — MSSQL / Azure SQL ONLY.
--
-- System of record at MVP: vendor domain data (identity, ownership,
-- contracts, services, jurisdictions, banking, tax, insurance, security,
-- privacy, certificates, integrations, criticality) plus classified
-- vendorTier / requiredReviews / reviews[] lives inside
-- onboarding.applications.payload_json (kind = 'VENDOR', subtype = tier).
-- Risk tier is mapped onto applications.risk_tier:
--   Strategic | Critical -> HIGH, High -> MEDIUM, Medium | Low -> LOW.
--
-- This fragment provisions the normalized reporting plane:
--   vendor schema, vendor.reviews table (written by VendorService on
--   relational providers, mirroring payload.reviews[]), and the
--   vendor.profiles view over onboarding.applications.
-- =====================================================================
SET NOCOUNT ON;
GO

CREATE SCHEMA vendor AUTHORIZATION dbo;
GO

-- ---------- vendor.reviews (normalized review outcomes) ----------
CREATE TABLE vendor.reviews (
    review_id        uniqueidentifier NOT NULL CONSTRAINT PK_vendor_reviews PRIMARY KEY DEFAULT NEWID(),
    onboarding_id    nvarchar(64)   NOT NULL,
    review_type      nvarchar(32)   NOT NULL
                     CONSTRAINT CK_vendor_reviews_type CHECK (review_type IN
                        ('kyv','sanctions','compliance','security_review','third_party_risk','privacy_review')),
    outcome          nvarchar(16)   NOT NULL
                     CONSTRAINT CK_vendor_reviews_outcome CHECK (outcome IN ('pass','fail','conditional')),
    reviewer         nvarchar(256)  NOT NULL CONSTRAINT DF_vendor_reviews_reviewer DEFAULT '',
    notes            nvarchar(2048) NOT NULL CONSTRAINT DF_vendor_reviews_notes DEFAULT '',
    correlation_id   nvarchar(64)   NOT NULL CONSTRAINT DF_vendor_reviews_corr DEFAULT '',
    recorded_at      datetime2      NOT NULL CONSTRAINT DF_vendor_reviews_at DEFAULT SYSUTCDATETIME(),
    row_version      rowversion     NOT NULL,
    CONSTRAINT FK_vendor_reviews_app FOREIGN KEY (onboarding_id)
        REFERENCES onboarding.applications (onboarding_id)
);
CREATE INDEX IX_vendor_reviews_case ON vendor.reviews (onboarding_id, recorded_at);
CREATE INDEX IX_vendor_reviews_type ON vendor.reviews (review_type, outcome);
GO

-- ---------- vendor.profiles (projection over applications) ----------
CREATE VIEW vendor.profiles
AS
SELECT
    onboarding_id,
    candidate_tenant_id,
    kore_id,
    correlation_id,
    entity_name          AS legal_name,
    subtype              AS vendor_tier,
    risk_tier,
    state,
    jurisdiction,
    entry_channel,
    payload_json,
    created_by,
    created_at,
    updated_at
FROM onboarding.applications
WHERE kind = 'VENDOR';
GO
