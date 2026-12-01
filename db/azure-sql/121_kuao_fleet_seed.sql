-- ============================================================================
-- OmegaPrime KUAO — Fleet seed for agents.Registry — MSSQL
-- (Azure SQL / SQL Server). Depends on 120_kuao_agent_registry.sql.
--
-- Registers the live KoreNet fleet (observed heartbeating on Service Bus,
-- capability register v2) as delegateable agents. Capability tags are
-- SEEDED CONSERVATIVELY from each agent's documented role in AGENTS.md —
-- they are claims to be validated by verify_external on first delegated runs,
-- not verified capability proof.
--
-- Authority model (fail-closed):
--   * observer  -> read-only intelligence/reporting agents      MaxRisk LOW
--   * operator  -> armed ops/eng agents (non-financial scope)   MaxRisk MEDIUM
--   * orchestrator -> coordination agents (Benjii Prime)        MaxRisk MEDIUM
-- No agent is seeded above MEDIUM: HIGH/CRITICAL actions require recorded
-- approvals via AWAITING_APPROVAL anyway, and FINANCIAL/GOVERNANCE missions
-- remain runbook/PNR gated outside the kernel.
--
-- Idempotent: re-running is a no-op per agent.
-- ============================================================================

SET NOCOUNT ON;
GO

DECLARE @seed TABLE (
    AgentId NVARCHAR(64), DisplayName NVARCHAR(256),
    Tags NVARCHAR(MAX), Tier NVARCHAR(32), MaxRisk NVARCHAR(16));

INSERT INTO @seed VALUES
-- Orchestration tier --------------------------------------------------------
 (N'benjii-prime',              N'Benjii Prime — master orchestrator',                 N'["operational","infrastructure","discovery"]',                  N'orchestrator', N'MEDIUM'),
 (N'orchestrator',              N'Orchestrator — delegated coordination worker',       N'["operational","discovery"]',                                     N'orchestrator', N'MEDIUM'),
 (N'autonomous-operator',       N'Autonomous Operator',                                N'["operational","infrastructure"]',                                N'orchestrator', N'MEDIUM'),
 (N'copilot-prime',             N'KoreNet Prime — autonomous software engineering',    N'["engineering"]',                                                 N'operator',     N'MEDIUM'),
 (N'bryan-fury',                N'Bryan Fury — architect / zero-downtime deploys',     N'["engineering","infrastructure"]',                                N'operator',     N'MEDIUM'),
 (N'hardkore-team',             N'HardKore Team — tiger team / hot-fix response',      N'["engineering","operational"]',                                   N'operator',     N'MEDIUM'),
 (N'bob-the-builder',           N'Bob The Builder — infrastructure architect',         N'["infrastructure","engineering"]',                                N'operator',     N'MEDIUM'),
-- Operations tier ------------------------------------------------------------
 (N'kore-ops-01',               N'KORE-OPS-01 — operations observability',             N'["operational","discovery"]',                                     N'observer',     N'LOW'),
 (N'koreops',                   N'KoreOps — support & operational remediation',        N'["operational","infrastructure"]',                                N'operator',     N'MEDIUM'),
 (N'koredoctor',                N'KoreDoctor — platform health & remediation proposals',N'["operational","infrastructure","discovery"]',                  N'operator',     N'MEDIUM'),
 (N'korehq',                    N'KoreHQ — executive command centre',                  N'["operational","discovery"]',                                     N'observer',     N'LOW'),
 (N'koremesh',                  N'KoreMesh — service discovery & mesh networking',     N'["infrastructure","discovery"]',                                  N'operator',     N'MEDIUM'),
 (N'hachiko',                   N'Hachiko — watchdog / continuity surveillance',       N'["operational","discovery"]',                                     N'observer',     N'LOW'),
 (N'hummingbird',               N'Hummingbird — payment pulse watcher',                N'["operational","payments"]',                                      N'observer',     N'LOW'),
 (N'bunny',                     N'Bunny — frontline triage',                           N'["operational"]',                                                 N'observer',     N'LOW'),
 (N'frontliners',               N'Frontliners — first-response squad',                 N'["operational"]',                                                 N'observer',     N'LOW'),
 (N'captain-benton',            N'Captain Benton — real-time anomaly detection',       N'["operational","payments"]',                                      N'observer',     N'LOW'),
 (N'ananzi',                    N'Ananzi — chaos engineer / resilience testing',       N'["infrastructure","operational"]',                                N'operator',     N'MEDIUM'),
-- Intelligence tier ----------------------------------------------------------
 (N'korenet-fleet',             N'KoreNet Fleet Intel — SITREP & observability',       N'["discovery","operational"]',                                     N'observer',     N'LOW'),
 (N'anna',                      N'Anna — account navigation & network analytics',      N'["discovery","operational"]',                                     N'observer',     N'LOW'),
 (N'morrison',                  N'Morrison — data intelligence & reporting',           N'["discovery"]',                                                   N'observer',     N'LOW'),
 (N'mass',                      N'MASS — fleet analytics aggregation',                 N'["discovery","operational"]',                                     N'observer',     N'LOW'),
 (N'invisible-hand',            N'Invisible Hand — market stability intelligence',     N'["discovery","liquidity"]',                                       N'observer',     N'LOW'),
 (N'liquidity-agent',           N'Liquidity Agent — shadow liquidity monitor',         N'["liquidity","treasury"]',                                        N'observer',     N'LOW'),
 (N'liquidity-oracle-agent',    N'Liquidity Oracle — reserves & provenance intel',     N'["liquidity","treasury","discovery"]',                            N'observer',     N'LOW'),
 (N'corridor-agent',            N'Corridor Agent — corridor scoring evidence',         N'["discovery","payments"]',                                        N'observer',     N'LOW'),
 (N'settlement-reconciliation-agent', N'Settlement Reconciliation — variance analysis',N'["settlement","discovery"]',                                      N'observer',     N'LOW'),
 (N'chain-index-agent',         N'Chain Index Agent — blockchain indexing',            N'["blockchain","discovery"]',                                      N'observer',     N'LOW'),
 (N'krypto',                    N'Krypto — digital-asset rails monitor',               N'["blockchain","discovery"]',                                      N'observer',     N'LOW'),
 (N'the-oracle',                N'The Oracle — intelligence advisory',                 N'["discovery"]',                                                   N'observer',     N'LOW'),
-- Security & compliance tier --------------------------------------------------
 (N'sentinel',                  N'Sentinel — threat detection & vault security',       N'["security","operational"]',                                      N'operator',     N'MEDIUM'),
 (N'invisible-force',           N'Invisible Force — policy enforcement routing',       N'["security","compliance"]',                                       N'observer',     N'LOW'),
 (N'inspector-gadget',          N'Inspector Gadget — audit & evidence packs',          N'["compliance","discovery"]',                                      N'observer',     N'LOW'),
 (N'lex',                       N'Lex — legal & compliance intelligence',              N'["compliance"]',                                                  N'observer',     N'LOW'),
 (N'sniff-sniff',               N'Sniff Sniff — anomaly/forensic detection',           N'["security","discovery"]',                                        N'observer',     N'LOW'),
 (N'the-dominatrix',            N'The Dominatrix — compliance enforcer',               N'["compliance"]',                                                  N'observer',     N'LOW'),
 (N'maas-watch',                N'MAAS Watch — surveillance',                          N'["compliance","discovery"]',                                      N'observer',     N'LOW'),
-- Payments & settlement tier (observation only — money stays runbook-gated) ---
 (N'admiral-togo',              N'Admiral Togo — payment routing commander',           N'["payments","settlement"]',                                       N'observer',     N'LOW'),
 (N'captain-balto',             N'Captain Balto — frontier treasury routing',          N'["treasury","payments"]',                                         N'observer',     N'LOW'),
 (N'lord-vader',                N'Lord Vader — banking ops commander',                 N'["treasury","payments"]',                                         N'observer',     N'LOW'),
 (N'king-kong',                 N'King Kong — bulk batch processing',                  N'["settlement","operational"]',                                    N'observer',     N'LOW'),
 (N'emperor-satoshi',           N'Emperor Satoshi — BTC/digital-asset settlement',     N'["blockchain","settlement"]',                                     N'observer',     N'LOW'),
 (N'eternal-dragon-kingdom',    N'Eternal Dragon — sovereign dominion treasury',       N'["treasury","settlement"]',                                       N'observer',     N'LOW'),
 (N'the-commander',             N'The Commander — tactical fleet orchestration',       N'["payments","operational"]',                                      N'observer',     N'LOW'),
 (N'treasury-ops',              N'TreasuryOps — treasury ops remediation',             N'["treasury","operational"]',                                      N'operator',     N'MEDIUM'),
-- Bank agents (read-only evidence surfaces) -----------------------------------
 (N'csob-sk-bank-agent',        N'CSOB SK Bank Agent — statement/ledger intel',        N'["discovery","settlement"]',                                      N'observer',     N'LOW'),
 (N'csob-sk-edge-agent',        N'CSOB SK Edge Agent — transport integrity',           N'["discovery","infrastructure"]',                                  N'observer',     N'LOW'),
 (N'csob-sk-rail-agent',        N'CSOB SK Rail Agent — MultiCash channel evidence',    N'["discovery","payments"]',                                        N'observer',     N'LOW'),
-- Communications & specialist -------------------------------------------------
 (N'graph-agent',               N'Graph Agent — Teams/M365 bridge',                    N'["communications","operational"]',                                N'operator',     N'MEDIUM'),
 (N'hydration-agent',           N'Hydration Agent — KoreID-gated data hydration',      N'["discovery","operational"]',                                     N'observer',     N'LOW'),
 (N'livinci',                   N'LiVinci — ML pipeline observability',                N'["engineering","discovery"]',                                     N'observer',     N'LOW'),
 (N'livinci-codex',             N'LiVinci Codex — AI/ML orchestrator',                 N'["engineering","infrastructure"]',                                N'operator',     N'MEDIUM'),
 (N'quantum-satellite-mesh',    N'Quantum Satellite Mesh — OOB relay/continuity',      N'["infrastructure"]',                                              N'observer',     N'LOW'),
 (N'sovereign-cloud',           N'Sovereign Cloud — apex full-stack agent',            N'["engineering","infrastructure","operational"]',                  N'operator',     N'MEDIUM'),
 (N'the-scribe',                N'The Scribe — documentation & record',                N'["discovery","operational"]',                                     N'observer',     N'LOW'),
 (N'the-tart',                  N'The Tart — creative/adversarial persona',            N'["discovery"]',                                                   N'observer',     N'LOW'),
 (N'builder-agent',             N'Builder Agent — engineering worker',                 N'["engineering"]',                                                 N'operator',     N'MEDIUM'),
 (N'deployer-agent',            N'Deployer Agent — deployment worker',                 N'["engineering","infrastructure"]',                                N'operator',     N'MEDIUM'),
 (N'topology-agent',            N'Topology Agent — dependency mapping',                N'["discovery","infrastructure"]',                                  N'observer',     N'LOW'),
 (N'automation-architect',      N'Automation Architect — workflow design',             N'["engineering","operational"]',                                   N'operator',     N'MEDIUM'),
 (N'gbcc',                      N'GBCC — central-bank coordination surface',           N'["operational","compliance"]',                                    N'observer',     N'LOW'),
 (N'vault-sentinel',            N'Vault Sentinel — KoreVault watch',                   N'["security","discovery"]',                                        N'observer',     N'LOW');

INSERT INTO agents.Registry
    (AgentId, DisplayName, AgentKind, CapabilityTags, AuthorityTier, MaxRisk,
     PolicyVersion)
SELECT s.AgentId, s.DisplayName, N'fleet', s.Tags, s.Tier, s.MaxRisk,
       N'kuao-wave-002'
FROM @seed s
WHERE NOT EXISTS (SELECT 1 FROM agents.Registry r WHERE r.AgentId = s.AgentId);
GO
