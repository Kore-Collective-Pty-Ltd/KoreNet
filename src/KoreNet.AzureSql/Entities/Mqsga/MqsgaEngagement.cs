using KoreNet.AzureSql.Entities.Omega;

namespace KoreNet.AzureSql.Entities.Mqsga;

/// <summary>
/// One independent audit engagement over one capability (directive §11).
/// </summary>
/// <remarks>
/// The engagement is the unit of separation: the auditor who opens it is
/// recorded at creation, and the table constraint makes it impossible to open
/// an engagement where auditor and implementer are the same identity. An audit
/// that cannot be independent is refused at the boundary, not caught later.
/// </remarks>
public sealed class MqsgaEngagement
{
    public long EngagementPk { get; set; }

    /// <summary>Caller-visible identity — MQSGAA-&lt;seq&gt; or caller-supplied.</summary>
    public string EngagementId { get; set; } = null!;

    public long CapabilityPk { get; set; }

    /// <summary>Auditor identity (MQSGA / KoreID). Never the implementer.</summary>
    public string Auditor { get; set; } = null!;

    /// <summary>Copy of the implementer identity the constraint compares against.</summary>
    public string ImplementedBy { get; set; } = null!;

    /// <summary>What the engagement covers — e.g. FULL_2026, RECERTIFICATION, DRIFT_REVIEW.</summary>
    public string Scope { get; set; } = null!;

    /// <summary>One of <see cref="MqsgaEngagementStatus"/>.</summary>
    public string Status { get; set; } = MqsgaEngagementStatus.Open;

    public DateTimeOffset OpenedAt { get; set; }
    public DateTimeOffset? ConcludedAt { get; set; }

    public string CorrelationId { get; set; } = null!;
    public string? Detail { get; set; }

    public OmegaCapability Capability { get; set; } = null!;
    public ICollection<MqsgaEvidenceReview> Reviews { get; set; } = new List<MqsgaEvidenceReview>();
    public ICollection<MqsgaFinding> Findings { get; set; } = new List<MqsgaFinding>();
    public ICollection<MqsgaAttestation> Attestations { get; set; } = new List<MqsgaAttestation>();
}

/// <summary>
/// The auditor's verdict on one evidence item submitted for a capability.
/// </summary>
/// <remarks>
/// MQSGA does not trust the intake timestamp or the producer's claim — each
/// item gets its own review row, so "independently verified" is a set of
/// attributable judgements, not a flag on the engagement.
/// </remarks>
public sealed class MqsgaEvidenceReview
{
    public long ReviewPk { get; set; }
    public long EngagementPk { get; set; }

    /// <summary>The evidence item under review.</summary>
    public long EvidencePk { get; set; }

    /// <summary>One of <see cref="MqsgaReviewOutcome"/>.</summary>
    public string Outcome { get; set; } = null!;

    /// <summary>SHA-256 the reviewer computed over the artefact itself.</summary>
    public string? ReviewerSha256 { get; set; }

    public string Reviewer { get; set; } = null!;
    public DateTimeOffset ReviewedAt { get; set; }

    public string CorrelationId { get; set; } = null!;
    public string? Detail { get; set; }

    public MqsgaEngagement Engagement { get; set; } = null!;
    public OmegaEvidenceItem Evidence { get; set; } = null!;
}

/// <summary>
/// An audit finding raised against a capability.
/// </summary>
/// <remarks>
/// BLOCKER findings are what make a verdict ADVERSE — and what the continuous
/// sweep turns into an AUDIT_CONTROL_FAILURE drift signal when they stay open
/// against a certified capability (directive §8, §11).
/// </remarks>
public sealed class MqsgaFinding
{
    public long FindingPk { get; set; }
    public long EngagementPk { get; set; }
    public long CapabilityPk { get; set; }

    /// <summary>The dimension (C01–C16), gate (G1–G8) or FREE form reference.</summary>
    public string SubjectRef { get; set; } = null!;

    /// <summary>One of <see cref="MqsgaFindingSeverity"/>.</summary>
    public string Severity { get; set; } = null!;

    /// <summary>One of <see cref="MqsgaFindingStatus"/>.</summary>
    public string Status { get; set; } = MqsgaFindingStatus.Open;

    public string Title { get; set; } = null!;
    public string? Detail { get; set; }

    public string RaisedBy { get; set; } = null!;
    public DateTimeOffset RaisedAt { get; set; }
    public DateTimeOffset? ResolvedAt { get; set; }
    public string? Resolution { get; set; }

    public string CorrelationId { get; set; } = null!;

    public MqsgaEngagement Engagement { get; set; } = null!;
    public OmegaCapability Capability { get; set; } = null!;
}
