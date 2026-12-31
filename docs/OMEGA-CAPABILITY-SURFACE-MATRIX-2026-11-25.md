# Omega Capability Surface Matrix — §8 Coverage (2026-11-25)

Coverage matrix for the Omega directive §8. Every row is derived from repository
files; nothing is asserted that a file does not show.

## Sources

| Source | File |
|---|---|
| Canonical Omega capability catalogue (77 entries at this snapshot; extensible) | `KoreNet.OmegaEngine/EndState/OmegaCapabilityCatalogue.cs` (`All()`, lines 45–296) |
| Probe services (`IOmegaCapabilityService`) | `KoreNet.OmegaEngine/Capabilities/*.cs`; DI registration `KoreNet.OmegaEngine/Extensions/OmegaEngineServiceCollectionExtensions.cs:52-142` (`AddOmegaCapabilities`) |
| Probe runner | `KoreNet.OmegaEngine/Capabilities/OmegaProbeRunner.cs:16-51` (transport-free; results feed the certification boundary `SubmitOmegaProbe`) |
| Capability contract | `KoreNet.OmegaEngine/Capabilities/OmegaCapabilityContracts.cs:31-41` |
| Certification seeds | `src/KoreNet.AzureSql/Omega/OmegaSeedProfiles.cs` (`Build()` L173-198 = 20 hand-seeded profiles; `BuildAbif()` L201-226; `BuildCatalogue()` L246-273 = all 77 catalogue entries); consumed by `src/KoreNet.AzureSql/Omega/OmegaEvaluationRunner.cs:54-56` (`EnsureSeededAsync`) |
| Host endpoints | `KoreNet.OmegaEngine.Host/Program.cs` (`AddOmegaCapabilities` L16, `AddOmegaSubsystems` L17; routes L234-705+) |
| API controllers | `KoreNet.API/Controllers/` (omega-named surfaces listed per row) |
| Node Desks / DSM manifests | `config/desired-state/*.json` + `*.yaml`; `config/usettl/member-bank-roots.json` (75 member bank nodes) |
| Tests | `KoreNet.OmegaEngine.Tests/` |

## Reading rules

- **ImplementedBy (assembly/type)** — every catalogue entry's `ImplementedBy`
  resolves to its own capability id and is backed by a registered
  `IOmegaCapabilityService` in `KoreNet.OmegaEngine` (asserted by
  `OmegaCapabilityTests.cs:48-59`). The type column names that service class.
- **Probe service** — the `IOmegaCapabilityService` implementation; all 77 are
  registered in `AddOmegaCapabilities` (`OmegaEngineServiceCollectionExtensions.cs:52-142`)
  and are reachable through `OmegaProbeRunner.RunAllAsync`.
- **Certification seed** — `yes` for all 77: `BuildCatalogue()` registers every
  catalogue entry (`OmegaSeedProfiles.cs:246-273`); OMEGA-01..OMEGA-20 are
  additionally hand-seeded by `Build()` (L173-198) and win on idempotent insert.
  `ABIF-FNB` (`BuildAbif`, L159-170) is an ABIF connector profile, not a capability.
- **Live endpoints** — every capability is generically exposed by
  `GET /omega/capabilities` and `POST /omega/capabilities/{capabilityId}/probe`
  (`Program.cs:234-246`) on the omega-engine host. The column lists only
  *capability-specific* endpoints beyond those two; "none identified" means no
  dedicated route/controller mapping was found in the sources.
- **Desks/nodes** — all 77 probe services execute inside the `omega-engine`
  deployment (component defined in `config/desired-state/global.core.json:16` and
  `config/desired-state/cluster-akskoreneet.korenet.json:15`, namespace `default`,
  akskoreneet). No file maps an individual capability to a specific desk; the
  `cluster-*-banks.json` manifests define per-bank agent nodes and
  `member-bank-roots.json` lists 75 member banks, but neither records a
  capability-level pairing — recorded honestly as "none identified" beyond the
  shared host where no stronger mapping exists.
- **Test coverage** — "generic" = the all-capabilities suites in
  `OmegaCapabilityTests.cs` (registration/consistency L47-59; probe
  self-verification L62-74; probe digest L74+; runner order/completeness L400-415,
  asserting that every registered capability has exactly one probe). "dedicated" =
  capability-specific `[Fact]`s.
- **Status** — `IMPLEMENTED`: dedicated live endpoint(s) beyond the generic
  registry routes. `PROBE-ONLY`: reachable and probe-verified but no dedicated
  live endpoint or desk pairing identified. `GAP`: no registered service or no
  exposure at all.

## Tier Omega-20 — canonical register (OMEGA-01..OMEGA-20)

| CapabilityId | Name | Tier | ImplementedBy (assembly/type) | Probe service | Cert seed | Live endpoints exposing it | Desks/nodes | Test coverage | Status |
|---|---|---|---|---|---|---|---|---|---|
| OMEGA-01 | OmegaTranscendental | Omega20 | KoreNet.OmegaEngine.Capabilities.OmegaTranscendentalService | same (`Capabilities/OmegaTranscendental.cs:15`) | yes | none identified | omega-engine host only | generic + dedicated (`OmegaCapabilityTests.cs` Transcendental_rejects_circular_assurance…) | PROBE-ONLY |
| OMEGA-02 | OmegaCelestial | Omega20 | KoreNet.OmegaEngine.Capabilities.OmegaCelestialService | same (`OmegaCelestial.cs`) | yes | `api/celestial/*` — CelestialController.cs:54-828 (prime-infinity, sync-infinity, nostro-dominus, sentinel-godmode, deploy-infinity, status/health) | omega-engine host only | generic + dedicated (Celestial_denies_unfederated…) | IMPLEMENTED |
| OMEGA-03 | OmegaUltra | Omega20 | KoreNet.OmegaEngine.Capabilities.OmegaUltraService | same (`OmegaUltra.cs`) | yes | `api/omega-ultra/*` — OmegaUltraController.cs:114-1517 (dashboard, visibility sweep/report, banks, krpt, checklist); `api/v1/sovereign/bankbridge/omega-ultra/*` — SovereignBankBridgeOmegaUltraController.cs:28-65 | omega-engine host only | generic + dedicated (Ultra_never_reports_unmeasured_improvement…) | IMPLEMENTED |
| OMEGA-04 | OmegaPrime | Omega20 | KoreNet.OmegaEngine.Capabilities.OmegaPrimeService | same (`OmegaPrime.cs`) | yes | none identified | omega-engine host only | generic + dedicated (Prime_denies_unapproved_remediation…) | PROBE-ONLY |
| OMEGA-05 | Omega777 | Omega20 | KoreNet.OmegaEngine.Capabilities.Omega777Service | same (`Omega777.cs`) | yes | `/api/v1/settlements` + `/settlements` — CustomerLayerSettlementsController.cs:44-45 (serves rows promoted via "omega777 eternal visibility lift", L19-31) | omega-engine host only | generic + dedicated (Omega777_blocks_anchor_without_settlement_final_truth, L357-366) | IMPLEMENTED |
| OMEGA-06 | OmegaUnification | Omega20 | KoreNet.OmegaEngine.Capabilities.OmegaUnificationService | same (`OmegaUnification.cs`) | yes | none identified | omega-engine host only | generic + dedicated (Unification_flags_duplicate_identities…) | PROBE-ONLY |
| OMEGA-07 | OmegaConvergence | Omega20 | KoreNet.OmegaEngine.Capabilities.OmegaConvergenceService | same (`OmegaConvergence.cs`) | yes | `/omega/desired-state/manifests|evaluate|reports|evaluate-now` — Program.cs:326-392, 470-482 (desired-vs-actual reconciliation) | omega-engine host; DSM manifests in config/desired-state/ | generic + dedicated (Convergence_reports_drift…) | IMPLEMENTED |
| OMEGA-08 | OmegaGenesis | Omega20 | KoreNet.OmegaEngine.Capabilities.OmegaGenesisService | same (`OmegaGenesis.cs`) | yes | none identified | omega-engine host only | generic + dedicated (Genesis_requires_full_preconditions…) | PROBE-ONLY |
| OMEGA-09 | OmegaContinuum | Omega20 | KoreNet.OmegaEngine.Capabilities.OmegaContinuumService | same (`OmegaContinuum.cs`) | yes | none identified | omega-engine host only | generic + dedicated (Continuum_catches_temporal_regression) | PROBE-ONLY |
| OMEGA-10 | OmegaNexus | Omega20 | KoreNet.OmegaEngine.Capabilities.OmegaNexusService | same (`OmegaNexus.cs`, registry-consuming via IServiceProvider) | yes | none identified | omega-engine host only | generic (aggregate; no dedicated [Fact] identified) | PROBE-ONLY |
| OMEGA-11 | OmegaSingularity | Omega20 | KoreNet.OmegaEngine.Capabilities.OmegaSingularityService | same (`OmegaSingularity.cs`) | yes | none identified | omega-engine host only | generic + dedicated (Singularity_projects_worst_case_state) | PROBE-ONLY |
| OMEGA-12 | OmegaResonance | Omega20 | KoreNet.OmegaEngine.Capabilities.OmegaResonanceService | same (`OmegaResonance.cs`) | yes | none identified (seals endpoints attributed to OMEGA-33 — Harmonic folder is its discovered impl) | omega-engine host only | generic + dedicated (Resonance_flags_conflicting_contract_versions) | PROBE-ONLY |
| OMEGA-13 | OmegaOmniscience | Omega20 | KoreNet.OmegaEngine.Capabilities.OmegaOmniscienceService | same (`OmegaOmniscience.cs`) | yes | none identified | omega-engine host only | generic only (no dedicated [Fact] identified) | PROBE-ONLY |
| OMEGA-14 | OmegaSymmetry | Omega20 | KoreNet.OmegaEngine.Capabilities.OmegaSymmetryService | same (`OmegaSymmetry.cs`) | yes | none identified | omega-engine host only | generic + dedicated (Symmetry_rejects_unbalanced_journals) | PROBE-ONLY |
| OMEGA-15 | OmegaEternity | Omega20 | KoreNet.OmegaEngine.Capabilities.OmegaEternityService | same (`OmegaEternity.cs`) | yes | none identified | omega-engine host only | generic + dedicated (Eternity_flags_missing_retention…) | PROBE-ONLY |
| OMEGA-16 | OmegaEquilibrium | Omega20 | KoreNet.OmegaEngine.Capabilities.OmegaEquilibriumService | same (`OmegaEquilibrium.cs`) | yes | none identified | omega-engine host only | generic + dedicated (Equilibrium_drags_index_on_open_breaks) | PROBE-ONLY |
| OMEGA-17 | OmegaSynthesis | Omega20 | KoreNet.OmegaEngine.Capabilities.OmegaSynthesisService | same (`OmegaSynthesis.cs`) | yes | none identified | omega-engine host only | generic + dedicated (Synthesis_resolves_queries…) | PROBE-ONLY |
| OMEGA-18 | OmegaAutogenesis | Omega20 | KoreNet.OmegaEngine.Capabilities.OmegaAutogenesisService | same (`OmegaAutogenesis.cs`) | yes | none identified | omega-engine host only | generic + dedicated (Autogenesis_proposals_always_require_human_approval) | PROBE-ONLY |
| OMEGA-19 | OmegaFull | Omega20 | KoreNet.OmegaEngine.Capabilities.OmegaFullService | same (`OmegaFull.cs`) | yes | none identified | omega-engine host only | generic + dedicated (OmegaFull_never_completes_on_health_alone…, OmegaFull_reports_blocked…) | PROBE-ONLY |
| OMEGA-20 | OmegaFinal | Omega20 | KoreNet.OmegaEngine.Capabilities.OmegaFinalService | same (`OmegaFinal.cs`) | yes | none identified | omega-engine host only | generic + dedicated (OmegaFinal_rejects_settlement_finality…, keeps_workflow_completion_distinct…) | PROBE-ONLY |

## Tier Omega-20 — functional requirements (no canonical OMEGA-nn number)

| CapabilityId | Name | Tier | ImplementedBy (assembly/type) | Probe service | Cert seed | Live endpoints exposing it | Desks/nodes | Test coverage | Status |
|---|---|---|---|---|---|---|---|---|---|
| OMEGAAUTONOMY | OmegaAutonomy | Omega20 | KoreNet.OmegaEngine.Capabilities.OmegaAutonomyService | same (`OmegaFunctionalRequirements.cs`) | yes | none identified | omega-engine host only | generic only | PROBE-ONLY |
| OMEGAINTELLIGENCE | OmegaIntelligence | Omega20 | KoreNet.OmegaEngine.Capabilities.OmegaIntelligenceService | same | yes | none identified | omega-engine host only | generic only | PROBE-ONLY |
| OMEGATRUST | OmegaTrust | Omega20 | KoreNet.OmegaEngine.Capabilities.OmegaTrustService | same | yes | `POST /omega/authenticate` — LickAuthController.cs:894 (LICK trust surface) | omega-engine host only | generic only | IMPLEMENTED |
| OMEGASECURITY | OmegaSecurity | Omega20 | KoreNet.OmegaEngine.Capabilities.OmegaSecurityService | same | yes | none identified | omega-engine host only | generic only | PROBE-ONLY |
| OMEGAGOVERNANCE | OmegaGovernance | Omega20 | KoreNet.OmegaEngine.Capabilities.OmegaGovernanceService | same | yes | none identified | omega-engine host only | generic only | PROBE-ONLY |
| OMEGALEDGER | OmegaLedger | Omega20 | KoreNet.OmegaEngine.Capabilities.OmegaLedgerService | same | yes | none identified | omega-engine host only | generic only | PROBE-ONLY |
| OMEGASETTLEMENT | OmegaSettlement | Omega20 | KoreNet.OmegaEngine.Capabilities.OmegaSettlementService | same | yes | none identified (deps OMEGALEDGER, OMEGA-20 — catalogue L125-128) | omega-engine host only | generic only | PROBE-ONLY |
| OMEGALIQUIDITY | OmegaLiquidity | Omega20 | KoreNet.OmegaEngine.Capabilities.OmegaLiquidityService | same | yes | none identified | omega-engine host only | generic only | PROBE-ONLY |
| OMEGAORCHESTRATION | OmegaOrchestration | Omega20 | KoreNet.OmegaEngine.Capabilities.OmegaOrchestrationService | same | yes | `POST /api/v1/ecosystem/omega-orchestrate` — EcosystemApexController.cs:122 | omega-engine host only | generic only | IMPLEMENTED |
| OMEGAASSURANCE | OmegaAssurance | Omega20 | KoreNet.OmegaEngine.Capabilities.OmegaAssuranceService | same | yes | none identified | omega-engine host only | generic only | PROBE-ONLY |

## Tier Omega-30 (OMEGA-21..OMEGA-30)

| CapabilityId | Name | Tier | ImplementedBy (assembly/type) | Probe service | Cert seed | Live endpoints exposing it | Desks/nodes | Test coverage | Status |
|---|---|---|---|---|---|---|---|---|---|
| OMEGA-21 | OmegaFabric | Omega30 | KoreNet.OmegaEngine.Capabilities.OmegaFabricService | same (`OmegaTier30Capabilities.cs`) | yes | none identified | omega-engine host only | generic only | PROBE-ONLY |
| OMEGA-22 | OmegaEdge | Omega30 | KoreNet.OmegaEngine.Capabilities.OmegaEdgeService | same | yes | none identified | omega-engine host only | generic only | PROBE-ONLY |
| OMEGA-23 | OmegaGateway | Omega30 | KoreNet.OmegaEngine.Capabilities.OmegaGatewayService | same | yes | `POST /api/v1/fnb/portal/omega-ultra/ecosystem`, `GET .../omega-ultra/status` — FnbRailsPortalController.cs:96-198; `api/v1/standardbank/h2h/omega-ultra/ecosystem` — StandardBankH2HController.cs:44 | omega-engine host only | generic only | IMPLEMENTED |
| OMEGA-24 | OmegaWallet | Omega30 | KoreNet.OmegaEngine.Capabilities.OmegaWalletService | same | yes | `api/omega-escrow/*` — OmegaEscrowController.cs:18-545 (execute, status, release, rollback, quest 2PC begin/commit/abort/quantum-proof) | omega-engine host only | generic only | IMPLEMENTED |
| OMEGA-25 | OmegaPipeline | Omega30 | KoreNet.OmegaEngine.Capabilities.OmegaPipelineService | same | yes | none identified | omega-engine host only | generic only | PROBE-ONLY |
| OMEGA-26 | OmegaSentinel | Omega30 | KoreNet.OmegaEngine.Capabilities.OmegaSentinelCapabilityService | same | yes | none identified (SentinelEscalationHandler is an internal Service Bus handler, not an endpoint — `Services/SentinelEscalationHandler.cs`) | omega-engine host only | generic only | PROBE-ONLY |
| OMEGA-27 | OmegaWorkflow | Omega30 | KoreNet.OmegaEngine.Capabilities.OmegaWorkflowService | same | yes | none identified | omega-engine host only | generic only | PROBE-ONLY |
| OMEGA-28 | OmegaIdentity | Omega30 | KoreNet.OmegaEngine.Capabilities.OmegaIdentityService | same | yes | none identified | omega-engine host only | generic only | PROBE-ONLY |
| OMEGA-29 | OmegaBusiness | Omega30 | KoreNet.OmegaEngine.Capabilities.OmegaBusinessService | same | yes | none identified | omega-engine host only | generic only | PROBE-ONLY |
| OMEGA-30 | OmegaCertification | Omega30 | KoreNet.OmegaEngine.Capabilities.OmegaCertificationService | same | yes | none identified (certification boundary is gRPC/store-side, not an `/omega/*` HTTP route) | omega-engine host only | generic only | PROBE-ONLY |

## Tier Omega-40 (OMEGA-31..OMEGA-40)

| CapabilityId | Name | Tier | ImplementedBy (assembly/type) | Probe service | Cert seed | Live endpoints exposing it | Desks/nodes | Test coverage | Status |
|---|---|---|---|---|---|---|---|---|---|
| OMEGA-31 | OmegaTruth | Omega40 | KoreNet.OmegaEngine.Capabilities.OmegaTruthService | same (`OmegaTier40Capabilities.cs`) | yes | none identified (TruthGraph registered in DI but no `/omega/truth*` route in Program.cs) | omega-engine host only | generic only | PROBE-ONLY |
| OMEGA-32 | OmegaRipples | Omega40 | KoreNet.OmegaEngine.Capabilities.OmegaRipplesService | same | yes | none identified | omega-engine host only | generic only | PROBE-ONLY |
| OMEGA-33 | OmegaHarmonics | Omega40 | KoreNet.OmegaEngine.Capabilities.OmegaHarmonicsService | same | yes | `POST /omega/seals`, `POST /omega/seals/verify` — Program.cs:248-266 (HarmonicSealService, `Harmonic/` folder is this entry's discovered impl) | omega-engine host only | generic only | IMPLEMENTED |
| OMEGA-34 | OmegaMerge | Omega40 | KoreNet.OmegaEngine.Capabilities.OmegaMergeService | same | yes | none identified (dep OMEGALEDGER — catalogue L190-191) | omega-engine host only | generic only | PROBE-ONLY |
| OMEGA-35 | OmegaBankFactory | Omega40 | KoreNet.OmegaEngine.Capabilities.OmegaBankFactoryService | same | yes | none identified | omega-engine host only | generic only | PROBE-ONLY |
| OMEGA-36 | OmegaNodes | Omega40 | KoreNet.OmegaEngine.Capabilities.OmegaNodesService | same | yes | none identified | omega-engine host only | generic only | PROBE-ONLY |
| OMEGA-37 | OmegaControl | Omega40 | KoreNet.OmegaEngine.Capabilities.OmegaControlService | same | yes | none identified | omega-engine host only | generic only | PROBE-ONLY |
| OMEGA-38 | OmegaConfig | Omega40 | KoreNet.OmegaEngine.Capabilities.OmegaConfigService | same | yes | `/omega/desired-state/manifests`, `/manifests/reload`, `/evaluate`, `/evaluate-now`, `/reports`, `/report/{id}`, `/evaluate/{id}` — Program.cs:326-392, 470-492 (DesiredStateEvaluator/ManifestStore — DSM manifests live in `config/desired-state/`) | omega-engine host + all DSM-defined desks (global.core.json, cluster-*.korenet.json, cluster-*-banks.json) | generic only | IMPLEMENTED |
| OMEGA-39 | OmegaDeploy | Omega40 | KoreNet.OmegaEngine.Capabilities.OmegaDeployService | same | yes | `/omega/scale-control/instructions|reload|reports|report/{id}|evaluate` — Program.cs:394-468 (ScaleInstructionStore/Reconciler) | omega-engine host + cluster DSMs | generic only | IMPLEMENTED |
| OMEGA-40 | OmegaStress | Omega40 | KoreNet.OmegaEngine.Capabilities.OmegaStressService | same | yes | none identified | omega-engine host only | generic only | PROBE-ONLY |

## Tier Omega-50 (OMEGA-41..OMEGA-50)

| CapabilityId | Name | Tier | ImplementedBy (assembly/type) | Probe service | Cert seed | Live endpoints exposing it | Desks/nodes | Test coverage | Status |
|---|---|---|---|---|---|---|---|---|---|
| OMEGA-41 | OmegaDigitalTwin | Omega50 | KoreNet.OmegaEngine.Capabilities.OmegaDigitalTwinService | same (`OmegaTier50Capabilities.cs`) | yes | `/omega/twins`, `/twins/snapshots/reload`, `/twins/{domainId}/snapshot|scenarios|project|stress` — Program.cs:562-~860 (Twins/ folder; DigitalTwinTests.cs, TwinDomainTests.cs) | omega-engine host only | generic + dedicated (DigitalTwinTests, TwinDomainTests) | IMPLEMENTED |
| OMEGA-42 | OmegaCausality | Omega50 | KoreNet.OmegaEngine.Capabilities.OmegaCausalityService | same | yes | `POST /omega/cascades/{family}/events`, `GET /omega/cascades/runs/{eventId}`, `GET /omega/cascades/audit/{eventId}`, `POST /omega/loop/{family}` — Program.cs:268-310 (CascadeEngine, ClosedLoopOrchestrator — Cascades/ folder) | omega-engine host only | generic + dedicated (CascadeEngineTests, DomainCascadeHandlerTests, ClosedLoopTests) | IMPLEMENTED |
| OMEGA-43 | OmegaPredict | Omega50 | KoreNet.OmegaEngine.Capabilities.OmegaPredictService | same | yes | none identified | omega-engine host only | generic only | PROBE-ONLY |
| OMEGA-44 | OmegaFinality | Omega50 | KoreNet.OmegaEngine.Capabilities.OmegaFinalityService | same | yes | none identified (dep OMEGASETTLEMENT — catalogue L223-224) | omega-engine host only | generic only | PROBE-ONLY |
| OMEGA-45 | OmegaRecovery | Omega50 | KoreNet.OmegaEngine.Capabilities.OmegaRecoveryService | same | yes | none identified (OmegaEscrowController rollback route L176 is escrow-scoped, attributed to OMEGA-24) | omega-engine host only | generic only | PROBE-ONLY |
| OMEGA-46 | OmegaCommerce | Omega50 | KoreNet.OmegaEngine.Capabilities.OmegaCommerceService | same | yes | none identified | omega-engine host only | generic only | PROBE-ONLY |
| OMEGA-47 | OmegaAcademy | Omega50 | KoreNet.OmegaEngine.Capabilities.OmegaAcademyService | same | yes | none identified | omega-engine host only | generic only | PROBE-ONLY |
| OMEGA-48 | OmegaAudit | Omega50 | KoreNet.OmegaEngine.Capabilities.OmegaAuditService | same | yes | `POST /omega/mqsga/audits` — Program.cs:312-324 (MqsgaAuditEngine, Mqsga/ folder; MqsgaAuditEngineTests.cs) | omega-engine host only | generic + dedicated (MqsgaAuditEngineTests) | IMPLEMENTED |
| OMEGA-49 | OmegaSynchrony | Omega50 | KoreNet.OmegaEngine.Capabilities.OmegaSynchronyService | same | yes | none identified | omega-engine host only | generic only | PROBE-ONLY |
| OMEGA-50 | OmegaEvolution | Omega50 | KoreNet.OmegaEngine.Capabilities.OmegaEvolutionService | same | yes | none identified | omega-engine host only | generic only | PROBE-ONLY |

## Advanced register (OMEGA-A01..OMEGA-A17)

| CapabilityId | Name | Tier | ImplementedBy (assembly/type) | Probe service | Cert seed | Live endpoints exposing it | Desks/nodes | Test coverage | Status |
|---|---|---|---|---|---|---|---|---|---|
| OMEGA-A01 | OmegaCelestial | Advanced | KoreNet.OmegaEngine.Capabilities.OmegaAdvancedCelestialService | same (`OmegaAdvancedCapabilities.cs`) | yes | `api/celestial/*` — CelestialController.cs:54-828 (shared surface with OMEGA-02) | omega-engine host only | generic only | IMPLEMENTED |
| OMEGA-A02 | OmegaTranscendental | Advanced | KoreNet.OmegaEngine.Capabilities.OmegaAdvancedTranscendentalService | same | yes | none identified | omega-engine host only | generic only | PROBE-ONLY |
| OMEGA-A03 | OmegaAbsolute | Advanced | KoreNet.OmegaEngine.Capabilities.OmegaAbsoluteService | same | yes | none identified | omega-engine host only | generic only | PROBE-ONLY |
| OMEGA-A04 | OmegaOmniVision | Advanced | KoreNet.OmegaEngine.Capabilities.OmegaOmniVisionService | same | yes | none identified (OmniView/UniversalVisibilityController surfaces exist but carry no omega capability mapping) | omega-engine host only | generic only | PROBE-ONLY |
| OMEGA-A05 | OmegaResonance | Advanced | KoreNet.OmegaEngine.Capabilities.OmegaAdvancedResonanceService | same | yes | none identified | omega-engine host only | generic only | PROBE-ONLY |
| OMEGA-A06 | OmegaHorizon | Advanced | KoreNet.OmegaEngine.Capabilities.OmegaHorizonService | same | yes | none identified | omega-engine host only | generic only | PROBE-ONLY |
| OMEGA-A07 | OmegaSingularity | Advanced | KoreNet.OmegaEngine.Capabilities.OmegaAdvancedSingularityService | same | yes | none identified | omega-engine host only | generic only | PROBE-ONLY |
| OMEGA-A08 | OmegaSovereign | Advanced | KoreNet.OmegaEngine.Capabilities.OmegaSovereignService | same | yes | none identified | omega-engine host only | generic only | PROBE-ONLY |
| OMEGA-A09 | OmegaRegenesis | Advanced | KoreNet.OmegaEngine.Capabilities.OmegaRegenesisService | same | yes | none identified | omega-engine host only | generic only | PROBE-ONLY |
| OMEGA-A10 | OmegaEternal | Advanced | KoreNet.OmegaEngine.Capabilities.OmegaAdvancedEternalService | same | yes | none identified | omega-engine host only | generic only | PROBE-ONLY |
| OMEGA-A11 | OmegaMetamorphosis | Advanced | KoreNet.OmegaEngine.Capabilities.OmegaMetamorphosisService | same | yes | none identified | omega-engine host only | generic only | PROBE-ONLY |
| OMEGA-A12 | OmegaCoherence | Advanced | KoreNet.OmegaEngine.Capabilities.OmegaCoherenceService | same | yes | none identified | omega-engine host only | generic only | PROBE-ONLY |
| OMEGA-A13 | OmegaVanguard | Advanced | KoreNet.OmegaEngine.Capabilities.OmegaVanguardService | same | yes | none identified | omega-engine host only | generic only | PROBE-ONLY |
| OMEGA-A14 | OmegaQuorum | Advanced | KoreNet.OmegaEngine.Capabilities.OmegaQuorumService | same | yes | none identified | omega-engine host only | generic only | PROBE-ONLY |
| OMEGA-A15 | OmegaOmega | Advanced | KoreNet.OmegaEngine.Capabilities.OmegaOmegaCapabilityService | same | yes | none identified — note: `OmegaIntegrationProbeTests.cs` references `POST /omega/endstate/refresh`, but **no `/omega/endstate*` route exists in Program.cs** (routes end at `/omega/twins/*`, L705+) | omega-engine host only | generic + dedicated (OmegaOmegaEndStateTests.cs — evaluator logic, in-process) | PROBE-ONLY |
| OMEGA-A16 | OmegaInfinity | Advanced | KoreNet.OmegaEngine.Capabilities.OmegaInfinityService | same (`OmegaAdvancedCapabilities.cs:612+`) | yes | none identified | omega-engine host only | generic only | PROBE-ONLY |
| OMEGA-A17 | OmegaInfinityPrime | Advanced | KoreNet.OmegaEngine.Capabilities.OmegaInfinityPrimeService | same (`OmegaInfinityPrime.cs`) | yes | none identified | omega-engine host only | generic + dedicated (InfinityPrime_evaluates_lifecycle_preflight, Theory at OmegaCapabilityTests.cs:334) | PROBE-ONLY |

## Gap summary

- **GAP (no registered service / no exposure): none.** All 77 catalogue entries
  have `ImplementedBy` resolving to a registered `IOmegaCapabilityService`
  (enforced by `OmegaCapabilityTests.cs:48-59`), are seeded by
  `OmegaSeedProfiles.BuildCatalogue()` and consumed by
  `OmegaEvaluationRunner.EnsureSeededAsync` (`OmegaEvaluationRunner.cs:54-56`),
  and are reachable via `GET /omega/capabilities` +
  `POST /omega/capabilities/{id}/probe` (`Program.cs:234-246`).

- **IMPLEMENTED (15):** OMEGA-02, OMEGA-03, OMEGA-05, OMEGA-07, OMEGA-23,
  OMEGA-24, OMEGA-33, OMEGA-38, OMEGA-39, OMEGA-41, OMEGA-42, OMEGA-48,
  OMEGATRUST, OMEGAORCHESTRATION, OMEGA-A01 — each has at least one dedicated
  live route beyond the generic capability registry endpoints.

- **PROBE-ONLY (62):** all remaining capabilities — probe service registered,
  certification seed present, generic `/omega/capabilities*` endpoints live, but
  **no capability-specific live endpoint and no per-capability desk/node
  pairing identified** in `KoreNet.API/Controllers/`, `Program.cs`,
  `config/desired-state/`, or `config/usettl/member-bank-roots.json`.

- **Notable findings:**
  1. `OmegaIntegrationProbe` expects `POST /omega/endstate/refresh`
     (`OmegaIntegrationProbeTests.cs:30`) but no such route is mapped in
     `Program.cs` — the end-state refresh surface is not exposed over HTTP.
  2. `DesiredStateEvaluator` is deliberately outside the
     `IOmegaCapabilityService` enumerable
     (`OmegaEngineServiceCollectionExtensions.cs:186-189`) — DSM evaluation is
     served only through the `/omega/desired-state/*` routes, not through the
     capability probe registry.
  3. `config/usettl/member-bank-roots.json` defines 75 signed-manifest member
     bank nodes and `config/desired-state/cluster-*-banks.json` defines
     per-bank agent-node desks, but **no file records which of the 77
     capabilities apply to which desk** — the Desks/nodes column is therefore
     uniform (omega-engine host) except where DSM manifests are the evaluated
     artefact itself (OMEGA-38/OMEGA-39/OMEGA-07).
  4. Probe evidence proves deterministic self-verification only
     (`OmegaCapabilityContracts.cs:36-39`); per `OmegaProbeRunner` docstring it
     is mapped onto the certification boundary's `SubmitOmegaProbe` intake by
     the caller — no in-repo HTTP caller of `RunAllAsync` was identified.
  5. `OmniversalIntegrationController` (`api/v1/omniversal/*`) and the
     `omega-*` variant strings in `BankStatementController.cs:332-337` /
     `InvestecOpenBankingController.cs:404-408` are omega-*branded* surfaces
     but carry no `CapabilityId` mapping — recorded as unmapped, not counted.
