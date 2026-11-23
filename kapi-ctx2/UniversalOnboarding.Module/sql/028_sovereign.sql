-- =====================================================================
-- 028 — Sovereign onboarding hierarchy (§16–§17): COUNTRY / KINGDOM roots
-- with declared child institutions.
--
-- Design: no new tables. The hierarchy rides the existing temporal
-- onboarding.applications table — children are ordinary applications
-- (BANK/ENTITY/REGULATOR kinds) linked by parent_onboarding_id and carrying
-- slot metadata inside payload_json:
--
--   payload_json.sovereignSlot         slot on the parent (CENTRAL_BANK,
--                                      MINISTRIES, ROYAL_HOUSE, SOVEREIGN_FUNDS…)
--   payload_json.parentSovereign       root onboarding_id
--   payload_json.databaseTopologyHint  always 'dedicated' for sovereign apps —
--                                      the DSM engine additionally auto-upgrades
--                                      COUNTRY/KINGDOM/REGULATOR kinds to
--                                      dedicated MSSQL at manifest time (§31).
--   payload_json.children (root only)  resolved children map: slot →
--                                      [{onboardingId, candidateTenantId,
--                                        kind, subtype, entityName}]
--
-- Slot taxonomies (Engines/SovereignHierarchyEngine.cs):
--   COUNTRY → CENTRAL_BANK | TREASURY | REGULATORS | MINISTRIES | BANKS |
--             STATE_ENTITIES | MUNICIPALITIES | PROGRAMMES
--   KINGDOM → ROYAL_HOUSE | SOVEREIGN_TREASURY | GOVERNMENT | CENTRAL_BANK |
--             REGULATORS | SOVEREIGN_FUNDS | FOUNDATIONS | PROJECTS
--
-- History is already covered: onboarding.applications is SYSTEM_VERSIONED
-- (001), so hierarchy-relevant mutations keep full temporal provenance.
-- =====================================================================
SET NOCOUNT ON;
GO

-- Hierarchy traversal: children resolve their parent by onboarding_id.
CREATE INDEX IX_applications_parent
    ON onboarding.applications (parent_onboarding_id)
    WHERE parent_onboarding_id IS NOT NULL;
GO

-- Read model: direct children of sovereign roots with slot + topology hint
-- decoded from payload_json. Feeds tree/summary endpoints and audit packs.
CREATE OR ALTER VIEW onboarding.sovereign_children AS
SELECT
    c.application_id,
    c.onboarding_id,
    c.parent_onboarding_id,
    c.kind,
    c.subtype,
    c.entity_name,
    c.jurisdiction,
    c.state,
    JSON_VALUE(c.payload_json, '$.sovereignSlot')        AS sovereign_slot,
    JSON_VALUE(c.payload_json, '$.parentSovereign')      AS parent_sovereign,
    JSON_VALUE(c.payload_json, '$.databaseTopologyHint') AS database_topology_hint,
    c.correlation_id,
    c.created_at,
    c.updated_at
FROM onboarding.applications c
WHERE c.parent_onboarding_id IS NOT NULL;
GO
