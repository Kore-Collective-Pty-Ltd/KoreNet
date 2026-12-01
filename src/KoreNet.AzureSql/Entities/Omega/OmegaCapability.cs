namespace KoreNet.AzureSql.Entities.Omega;

/// <summary>
/// A registered certifiable capability — one of the twenty Omega profiles, an
/// ABIF connector, or any other ecosystem service (directive §2.1, §13).
/// </summary>
/// <remarks>
/// <see cref="CurrentStatus"/> is a derived value. The only paths that change it
/// are an engine evaluation, a recorded certification decision, or an unresolved
/// critical drift signal — each writes a matching
/// <see cref="OmegaStatusHistory"/> row so the claim is always traceable to the
/// evidence that produced it.
/// </remarks>
public sealed class OmegaCapability
{
    public long CapabilityPk { get; set; }

    /// <summary>OMEGA-01 … OMEGA-20, or a free-form id for reusable scopes.</summary>
    public string CapabilityId { get; set; } = null!;

    public string Name { get; set; } = null!;

    /// <summary>OMEGA, ABIF or SERVICE.</summary>
    public string Scope { get; set; } = OmegaScope.Omega;

    /// <summary>Short statement of what certification of this capability covers.</summary>
    public string CertificationScope { get; set; } = null!;

    public string Version { get; set; } = null!;

    /// <summary>Team or agent accountable for the implementation.</summary>
    public string ImplementationOwner { get; set; } = null!;

    /// <summary>
    /// Identity of the implementing agent or team. A certification decision whose
    /// signer equals this value is rejected by constraint — a capability cannot
    /// certify itself (directive §17).
    /// </summary>
    public string ImplementedBy { get; set; } = null!;

    /// <summary>JSON array of source repositories and paths.</summary>
    public string SourceRepositories { get; set; } = "[]";

    /// <summary>JSON array of service dependencies.</summary>
    public string ServiceDependencies { get; set; } = "[]";

    /// <summary>JSON array of infrastructure dependencies.</summary>
    public string InfrastructureDependencies { get; set; } = "[]";

    /// <summary>JSON array of API contract references.</summary>
    public string ApiContracts { get; set; } = "[]";

    /// <summary>JSON array of event contract references.</summary>
    public string EventContracts { get; set; } = "[]";

    /// <summary>JSON array of database dependencies.</summary>
    public string DatabaseDependencies { get; set; } = "[]";

    /// <summary>JSON array of security requirements.</summary>
    public string SecurityRequirements { get; set; } = "[]";

    /// <summary>JSON array of operational requirements.</summary>
    public string OperationalRequirements { get; set; } = "[]";

    /// <summary>JSON array of required test suites.</summary>
    public string RequiredTestSuites { get; set; } = "[]";

    /// <summary>JSON array of required audit controls.</summary>
    public string RequiredAuditControls { get; set; } = "[]";

    /// <summary>One of <see cref="OmegaStatus"/>. Derived, never asserted.</summary>
    public string CurrentStatus { get; set; } = OmegaStatus.NotDiscovered;

    /// <summary>Weighted quality score 0–100 from the last evaluation. Never overrides a failed gate.</summary>
    public decimal? QualityScore { get; set; }

    /// <summary>Number of currently passing dimensions, 0–16.</summary>
    public int DimensionsPassing { get; set; }

    /// <summary>Number of currently passing gates, 0–8.</summary>
    public int GatesPassing { get; set; }

    public DateTimeOffset? LastEvaluatedAt { get; set; }
    public DateTimeOffset? NextEvaluationDue { get; set; }

    public DateTimeOffset CreatedAt { get; set; }
    public DateTimeOffset UpdatedAt { get; set; }

    public ICollection<OmegaEvidenceItem> Evidence { get; set; } = new List<OmegaEvidenceItem>();
    public ICollection<OmegaDimensionAssessment> Assessments { get; set; } = new List<OmegaDimensionAssessment>();
    public ICollection<OmegaGateResult> GateResults { get; set; } = new List<OmegaGateResult>();
    public ICollection<OmegaCertificationRecord> Certifications { get; set; } = new List<OmegaCertificationRecord>();
    public ICollection<OmegaStatusHistory> StatusHistory { get; set; } = new List<OmegaStatusHistory>();
    public ICollection<OmegaRemediationWorkItem> WorkItems { get; set; } = new List<OmegaRemediationWorkItem>();
    public ICollection<OmegaDriftSignal> DriftSignals { get; set; } = new List<OmegaDriftSignal>();
}

/// <summary>
/// An append-only record of a derived status change.
/// </summary>
/// <remarks>
/// Every transition names the actor and the reason, so "how did this get its
/// status" is a query, not an argument. Historical certification records are
/// retained (directive §8) — rows are never updated or deleted.
/// </remarks>
public sealed class OmegaStatusHistory
{
    public long HistoryPk { get; set; }
    public long CapabilityPk { get; set; }

    /// <summary>Null only for the initial registration row.</summary>
    public string? FromStatus { get; set; }
    public string ToStatus { get; set; } = null!;

    public string Reason { get; set; } = null!;

    /// <summary>Who or what derived the transition — the engine, a worker, or a signer.</summary>
    public string Actor { get; set; } = null!;

    /// <summary>SHA-256 of the evidence root the derivation ran over, when one existed.</summary>
    public string? EvidenceRootSha256 { get; set; }

    public string CorrelationId { get; set; } = null!;
    public DateTimeOffset OccurredAt { get; set; }

    public OmegaCapability Capability { get; set; } = null!;
}
