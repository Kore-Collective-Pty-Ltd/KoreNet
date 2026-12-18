using KoreNet.OmegaEngine.Mqsga;
using OmegaOmega.KoreNet.Core.Services;

namespace OmegaOmega.KoreNet.Infrastructure.Services;

/// <summary>
/// §24 MQSGA surface. Runs submitted gate evidence through the audit engine —
/// auditor independence and gate-set validation are enforced structurally by
/// the engine — seal-verifies the produced report, and persists it immutably.
/// A report that fails its own seal verification is refused, never stored.
/// </summary>
public sealed class MqsgaAuditService : IMqsgaService
{
    private readonly IMqsgaAuditStore _store;
    private readonly MqsgaAuditEngine _engine = new();

    public MqsgaAuditService(IMqsgaAuditStore store) => _store = store;

    public string PersistenceMode => _store.PersistenceMode;

    public async Task<EndStateActionResult<MqsgaAuditReport>> RunAuditAsync(
        MqsgaAuditSubmission submission, CancellationToken cancellationToken = default)
    {
        if (!Enum.TryParse<MqsgaAuditKind>(submission.Kind, ignoreCase: true, out var kind))
            return EndStateActionResult<MqsgaAuditReport>.Fail(
                $"unknown audit kind '{submission.Kind}' — expected one of {string.Join(", ", Enum.GetNames<MqsgaAuditKind>())}");

        var gates = new List<MqsgaGateResult>();
        foreach (var g in submission.Gates)
        {
            if (!Enum.TryParse<GateVerdict>(g.Verdict, ignoreCase: true, out var verdict))
                return EndStateActionResult<MqsgaAuditReport>.Fail(
                    $"unknown gate verdict '{g.Verdict}' — expected Pass, Fail or NotRun");
            gates.Add(new MqsgaGateResult(g.Gate, verdict,
                g.EvidenceRefs ?? [], g.Findings ?? []));
        }

        MqsgaAuditReport report;
        try
        {
            var now = DateTimeOffset.UtcNow;
            report = _engine.RunAudit(
                kind,
                new MqsgaSubject(submission.SubjectId, submission.OwnerIdentity,
                    submission.SignerIdentities ?? []),
                new MqsgaAuditor(submission.AuditorIdentity,
                    submission.AuditorPermissions ?? []),
                gates, submission.Exceptions ?? [], submission.Limitations ?? [], now, now);
        }
        catch (InvalidOperationException ex)
        {
            // Independence violations and unknown gates are refused, not flagged.
            return EndStateActionResult<MqsgaAuditReport>.Fail(ex.Message);
        }

        if (!_engine.VerifySeal(report))
            return EndStateActionResult<MqsgaAuditReport>.Fail(
                "engine produced an unverifiable seal — refusing to store");

        await _store.SaveAsync(report, cancellationToken);
        return EndStateActionResult<MqsgaAuditReport>.Success(report);
    }

    public Task<MqsgaAuditReport?> GetAuditAsync(string auditId, CancellationToken cancellationToken = default) =>
        _store.GetAsync(auditId, cancellationToken);

    public async Task<IReadOnlyList<MqsgaAuditSummary>> GetAuditSummariesAsync(
        CancellationToken cancellationToken = default)
    {
        var reports = await _store.GetAllAsync(cancellationToken);
        return reports.Select(r => new MqsgaAuditSummary(
            r.AuditId, r.Kind.ToString(), r.SubjectId, r.AuditorIdentity,
            r.Outcome.ToString(), r.AuditComplete, r.CompletedAt,
            r.Gates.Count(g => g.Verdict == GateVerdict.Pass),
            r.Gates.Count(g => g.Verdict == GateVerdict.Fail),
            r.Gates.Count(g => g.Verdict == GateVerdict.NotRun),
            _engine.VerifySeal(r))).ToList();
    }

    public Task<IReadOnlyList<MqsgaAuditReport>> GetSubjectAuditsAsync(
        string subjectId, CancellationToken cancellationToken = default) =>
        _store.GetBySubjectAsync(subjectId, cancellationToken);

    public async Task<bool?> VerifyAuditSealAsync(string auditId, CancellationToken cancellationToken = default) =>
        await _store.GetAsync(auditId, cancellationToken) is { } report ? _engine.VerifySeal(report) : null;
}
