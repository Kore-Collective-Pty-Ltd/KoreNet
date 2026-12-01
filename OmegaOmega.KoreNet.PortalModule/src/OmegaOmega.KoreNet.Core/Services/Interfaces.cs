using KoreNet.OmegaEngine.EndState;
using KoreNet.OmegaEngine.Mqsga;
using OmegaOmega.KoreNet.Core.Domain;

namespace OmegaOmega.KoreNet.Core.Services;

public interface IVisibilityService
{
    Task<IReadOnlyList<VisibilityRecord>> GetAllAsync(CancellationToken cancellationToken = default);
    Task<IReadOnlyList<VisibilityRecord>> GetByStatusAsync(VisibilityStatus status, CancellationToken cancellationToken = default);
}

public interface IVaultSummaryService
{
    Task<IReadOnlyList<VaultSummary>> GetAllAsync(CancellationToken cancellationToken = default);
}

public interface IRailSummaryService
{
    Task<IReadOnlyList<RailSummary>> GetAllAsync(CancellationToken cancellationToken = default);
}

public interface IRoleContextService
{
    UserRole CurrentRole { get; }
    event Action<UserRole>? RoleChanged;
    void SetRole(UserRole role);
}

public interface IQuestHyperledgerQuantumService
{
    Task<QuestHyperledgerState> GetStateAsync(CancellationToken cancellationToken = default);
    Task<QuestDiagnostics?> GetDiagnosticsAsync(CancellationToken cancellationToken = default);
    Task<QuestConversionQuote?> ConvertAsync(decimal amount, string from, string to, CancellationToken cancellationToken = default);
}

/// <summary>Result carrier for write operations — the failure reason is part of the record.</summary>
public sealed record EndStateActionResult<T>(T? Value, string? Error)
{
    public bool Ok => Error is null;
    public static EndStateActionResult<T> Success(T value) => new(value, null);
    public static EndStateActionResult<T> Fail(string error) => new(default, error);
}

/// <summary>
/// §3/§5 OMEGAOMEGA end-state surface. Read operations evaluate the canonical
/// capability catalogue against recorded evidence plus measured probe results.
/// Entries with no evidence report Discovered, never assumed states. The
/// backing store declares its <see cref="PersistenceMode"/> — session memory
/// is labelled as such and never presented as a durable certification record.
///
/// Operator submissions enter as Asserted; an independent verifier (never the
/// submitter) transitions them to Verified or Rejected. Asserted evidence can
/// never reach Certified — §29: no certification without verifiable evidence.
/// </summary>
public interface IEndStateService
{
    /// <summary>What backs the evidence store (e.g. "mssql:omega_endstate", "memory-session").</summary>
    string PersistenceMode { get; }

    /// <summary>
    /// Provenance of the most recent runtime-integration measurements
    /// (api/events/permissions/deployment per criterion) for operational
    /// diagnosis. Empty until the first collection.
    /// </summary>
    IReadOnlyDictionary<string, string> LastIntegrationSources { get; }

    IReadOnlyList<OmegaCatalogueEntry> GetCatalogue();
    Task<OmegaConvergenceReport> GetConvergenceAsync(CancellationToken cancellationToken = default);
    Task<IReadOnlyList<OmegaRemediationItem>> GetRemediationQueueAsync(CancellationToken cancellationToken = default);

    /// <summary>All recorded evidence (latest per entry), including pending and rejected submissions.</summary>
    Task<IReadOnlyList<OmegaEndStateEvidence>> GetEvidenceRecordsAsync(CancellationToken cancellationToken = default);

    /// <summary>
    /// Re-runs every registered capability's self-verification probe and
    /// persists measured evidence for entries without operator submissions.
    /// Returns the number of entries whose probe evidence was refreshed.
    /// </summary>
    Task<int> RefreshEvidenceAsync(CancellationToken cancellationToken = default);

    /// <summary>
    /// Records operator-submitted evidence for a catalogue entry (Asserted).
    /// Asserting <see cref="OmegaAcceptance.MqsgaRequirementsSatisfied"/>
    /// requires MqsgaAuditId referencing a stored, seal-verified audit whose
    /// outcome is ControlsVerified for the same catalogue entry.
    /// </summary>
    Task<EndStateActionResult<OmegaEndStateReport>> SubmitEvidenceAsync(
        OmegaEndStateEvidence evidence, string? submittedBy = null, CancellationToken cancellationToken = default);

    /// <summary>
    /// Verifies or rejects a pending operator submission. The verifier must
    /// be independent of the submitter and carry a verify/audit permission.
    /// </summary>
    Task<EndStateActionResult<OmegaEndStateReport>> VerifyEvidenceAsync(
        string catalogueId, string verifierIdentity, IReadOnlyList<string> verifierPermissions,
        bool approve, string? reason = null, CancellationToken cancellationToken = default);

    /// <summary>§6: records a remediation attempt against a catalogue entry (append-only history).</summary>
    Task<EndStateActionResult<OmegaRemediationAction>> RecordRemediationActionAsync(
        string catalogueId, string action, string actor, string outcome, string? detail = null,
        CancellationToken cancellationToken = default);

    /// <summary>Complete remediation history for an entry, oldest first.</summary>
    Task<IReadOnlyList<OmegaRemediationAction>> GetRemediationHistoryAsync(
        string catalogueId, CancellationToken cancellationToken = default);
}

/// <summary>Operator submission for running an MQSGA audit over a subject.</summary>
public sealed record MqsgaGateSubmission(
    string Gate, string Verdict,
    IReadOnlyList<string> EvidenceRefs, IReadOnlyList<string> Findings);

public sealed record MqsgaAuditSubmission(
    string SubjectId,
    string OwnerIdentity,
    IReadOnlyList<string> SignerIdentities,
    string AuditorIdentity,
    IReadOnlyList<string> AuditorPermissions,
    string Kind,
    IReadOnlyList<MqsgaGateSubmission> Gates,
    IReadOnlyList<string> Exceptions,
    IReadOnlyList<string> Limitations);

/// <summary>List-view projection of a sealed audit report, including live seal verification.</summary>
public sealed record MqsgaAuditSummary(
    string AuditId, string Kind, string SubjectId, string AuditorIdentity,
    string Outcome, bool AuditComplete, DateTimeOffset CompletedAt,
    int GatesPassed, int GatesFailed, int GatesNotRun, bool SealValid);

/// <summary>
/// §24 MQSGA surface. Runs the audit engine (auditor independence is enforced
/// structurally), seal-verifies the produced report, and persists it
/// immutably. A report is written once and never amended.
/// </summary>
public interface IMqsgaService
{
    string PersistenceMode { get; }
    Task<EndStateActionResult<MqsgaAuditReport>> RunAuditAsync(
        MqsgaAuditSubmission submission, CancellationToken cancellationToken = default);
    Task<MqsgaAuditReport?> GetAuditAsync(string auditId, CancellationToken cancellationToken = default);
    Task<IReadOnlyList<MqsgaAuditSummary>> GetAuditSummariesAsync(CancellationToken cancellationToken = default);
    Task<IReadOnlyList<MqsgaAuditReport>> GetSubjectAuditsAsync(string subjectId, CancellationToken cancellationToken = default);
    /// <summary>Re-verifies a stored report's seal against its content — false on tampering or unknown id.</summary>
    Task<bool?> VerifyAuditSealAsync(string auditId, CancellationToken cancellationToken = default);
}
