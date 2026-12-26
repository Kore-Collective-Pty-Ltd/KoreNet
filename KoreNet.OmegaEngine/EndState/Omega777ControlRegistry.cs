namespace KoreNet.OmegaEngine.EndState;

/// <summary>
/// One Omega777 execution control and where it lives. <see cref="CatalogueId"/>
/// is an existing entry in <see cref="OmegaCapabilityCatalogue"/> — the
/// controls extend or map onto established capabilities; they never add
/// catalogue entries implicitly.
/// </summary>
public sealed record Omega777ControlEntry(
    string ControlName,
    string CatalogueId,
    IReadOnlyList<string> RelatedCatalogueIds,
    string Owner,
    IReadOnlyList<string> EnforcementPoints,
    string EvidenceRequirement,
    IReadOnlyList<string> AcceptanceTests,
    string MappingNote);

/// <summary>
/// Canonical register of the Omega777 controls (docs/omegafinal/OMEGA777-EXECUTION-CONTROLS.md).
/// Acceptance tests are written <c>Assembly:Type</c>; every OmegaEngine test
/// listed here is asserted to exist by Omega777ControlRegistryTests.
/// </summary>
public static class Omega777ControlRegistry
{
    public static IReadOnlyList<Omega777ControlEntry> All { get; } =
    [
        new("OmegaSupreme", "OMEGA-39", ["OMEGA-A14", "OMEGA-48"],
            "KoreNet.OmegaEngine/Omega777/OmegaSupremeReleaseAuthority.cs (ReleaseAuthorityVerifier, RouteActivationService); " +
            "signatures via Harmonic.ISealSigner, independence via Mqsga.MqsgaAuditEngine.RequireIndependent",
            ["RouteActivationService.ActivateAsync (POST /api/v1/omega777/routes/{routeId}/activate)",
             "Omega777OutboundExecutionGate.AuthorizeAsync (re-verified on every transmission)"],
            "Signed ScopedReleaseDecision: owner authorisation plus >= RequiredIndependentApprovals MQSGA-independent approvals " +
            "over the commitment of {decisionId, verdict, releaseDigest, environment, authorisedRoutes, validity}; " +
            "digest and environment must equal the running release; the route must be listed.",
            ["KoreNet.OmegaEngine.Tests:OmegaSupremeReleaseAuthorityTests"],
            "The control currently maps onto OMEGA-39 OmegaDeploy (release authority), OMEGA-A14 OmegaQuorum " +
            "(independent approval) and OMEGA-48 OmegaAudit (MQSGA); the catalogue may add a dedicated entry " +
            "without changing these enforcement points."),

        new("OmegaSovereign", "OMEGA-A08", ["OMEGAGOVERNANCE", "OMEGA-A14"],
            "KoreNet.OmegaEngine/Omega777/OmegaSovereignMandate.cs (MandateEnforcer, IInstitutionMandateSource, IMandateUsageLedger)",
            ["Omega777OutboundExecutionGate.AuthorizeAsync — every path: Api, Operator, Scheduled, Retry, Recovery",
             "KoreNet.API Omega777BankBoundary (FNB, Capitec, Standard Bank orchestrators)"],
            "The authenticated institution's current mandate: Active, within validity, route, rail and currency in scope, " +
            "amount <= per-instruction limit, distinct eligible verified signers >= required, cumulative limit reserved " +
            "atomically per instruction (SqlMandateUsageLedger / InMemoryMandateUsageLedger).",
            ["KoreNet.OmegaEngine.Tests:OmegaSovereignMandateTests", "KoreNet.API.Tests:FnbIso20022DispatchIntegrityTests"],
            "Candidate name matched the existing OMEGA-A08 OmegaSovereign (corridor jurisdiction policy); extended in place. " +
            "KoreNet.Ledger.Core SigningMandate carries no route/rail/cumulative scope, so it is not mapped — a mandate source " +
            "with explicit scope must be provisioned (no mandate is inferred)."),

        new("OmegaAssurance", "OMEGAASSURANCE", ["OMEGA-26", "OMEGA-A13"],
            "KoreNet.OmegaEngine/Omega777/OmegaAssuranceRouteMonitor.cs (RouteAssuranceMonitor, IRouteFindingStore, ISentinelFindingSink)",
            ["RouteAssuranceMonitor.ObserveAsync / ObserveMandateAsync (suspends the route)",
             "Omega777OutboundExecutionGate.AuthorizeAsync (refuses suspended routes / open findings)",
             "RouteActivationService.ActivateAsync (reactivation refused while findings are open)"],
            "Observation of a route-critical condition (certificate identity, host key, mandate status, route health) " +
            "compared with the RouteApprovalConditions recorded at activation; findings carry route, failed condition, " +
            "observation time and evidence reference and are published to Sentinel (sentinel-escalations).",
            ["KoreNet.OmegaEngine.Tests:OmegaAssuranceRouteMonitorTests"],
            "Candidate name matched the existing Tier-20 OMEGAASSURANCE; Sentinel (OMEGA-26) owns publication, OMEGA-A13 " +
            "OmegaVanguard the proactive discovery. Inbound evidence ingestion never consults route state."),

        new("OmegaEternal", "OMEGA-A10", ["OMEGA-45", "OMEGA-A09"],
            "KoreNet.OmegaEngine/Omega777/OmegaEternalRecovery.cs (RecoverableInstructionDispatcher, IInstructionJournal, RtnEvidenceIngestor)",
            ["RecoverableInstructionDispatcher.DispatchAsync / RetryAsync / RecoverAsync",
             "RtnEvidenceIngestor.IngestAsync (idempotent on evidence id; ULL posting once per instruction)"],
            "Instruction identity and dispatch intent persisted before transmission; an interrupted dispatch becomes " +
            "PendingReconciliation and is resolved only by an authenticated status enquiry, authenticated RTN evidence, " +
            "or the rail's contractual safe-replay guarantee — never by blind retransmission.",
            ["KoreNet.OmegaEngine.Tests:OmegaEternalRecoveryTests"],
            "Extends the existing OMEGA-A10 OmegaEternal (continuity) with payment recovery; OMEGA-45 OmegaRecovery owns repair."),

        new("OmegaFinal", "OMEGA-20", ["OMEGA-44", "OMEGASETTLEMENT"],
            "Common.Fabric/PaymentConfirmation/Services/CustomerPaymentStatusProjection.cs",
            ["CustomerPaymentStatusProjection.Project — the shared projection for APIs, portals and notifications"],
            "Delivered: transport acknowledgement. Posted: authenticated bank evidence of a posting type under the " +
            "bank/rail contract, for this account, amount and transaction. AvailableToSpend: authenticated bank " +
            "availability evidence for this account with available amount >= payment amount after holds. " +
            "Internal records (ULL anchor, oracle broadcast, connector ledger, PCF event) are retained, never upgrade status.",
            ["Common.Fabric.Tests:CustomerPaymentStatusProjectionTests"],
            "Extended in place (OMEGA-20 OmegaFinal); complements PCF's payment-finality-vector.v1 without changing it."),
    ];
}
