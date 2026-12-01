using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Services;

/// <summary>
/// Master Quantum Sovereign Global Audit — read/query surface (§57).
/// Composable event queries, end-to-end correlation traces, tamper-evidence
/// hash-chain verification, coverage reporting and a merged per-onboarding
/// timeline (state transitions + audit events + approvals + DSM lifecycle).
/// </summary>
public class AuditQueryService : IScopedService
{
    /// <summary>Hard upper bound on any single result page.</summary>
    public const int MaxTake = 500;

    private readonly OnboardingDbContext _db;
    private readonly DsmHasher _hasher;

    public AuditQueryService(OnboardingDbContext db, DsmHasher hasher)
    {
        _db = db;
        _hasher = hasher;
    }

    /// <summary>Result of a hash-chain verification pass over one onboarding.</summary>
    public sealed record ChainVerificationResult(
        bool Valid, int Checked, long? FirstBrokenId, DateTime? FirstBrokenAt);

    /// <summary>Action histogram bucket for coverage reporting.</summary>
    public sealed record ActionCount(string Action, int Count);

    /// <summary>
    /// A privileged state transition whose correlation id never produced an
    /// audit event — i.e. a change that escaped the audit fabric (§57).
    /// </summary>
    public sealed record UnauditedAction(
        string OnboardingId, string CorrelationId, string FromState,
        string ToState, string Actor, DateTime OccurredAt);

    /// <summary>Store-wide coverage report.</summary>
    public sealed record CoverageReport(
        int Total,
        IReadOnlyList<ActionCount> ByAction,
        IReadOnlyList<UnauditedAction> UnauditedPrivilegedActions);

    /// <summary>One merged-timeline row (TrailAsync).</summary>
    public sealed record TrailEntry(
        DateTime At, string Kind, string Summary, string? Actor,
        string? CorrelationId, string? Ref);

    /// <summary>
    /// Composable filtered query over the audit store. Every supplied filter
    /// narrows the result; events are returned in append order (id ascending),
    /// bounded to <see cref="MaxTake"/>.
    /// </summary>
    public async Task<IReadOnlyList<AuditEventEntity>> QueryAsync(
        string? onboardingId = null,
        string? tenantId = null,
        string? correlationId = null,
        string? actor = null,
        string? action = null,
        DateTime? from = null,
        DateTime? to = null,
        int take = 100,
        CancellationToken ct = default)
    {
        var q = _db.AuditEvents.AsNoTracking().AsQueryable();

        if (!string.IsNullOrWhiteSpace(onboardingId))
            q = q.Where(e => e.OnboardingId == onboardingId);
        if (!string.IsNullOrWhiteSpace(tenantId))
            q = q.Where(e => e.TenantId == tenantId);
        if (!string.IsNullOrWhiteSpace(correlationId))
            q = q.Where(e => e.CorrelationId == correlationId);
        if (!string.IsNullOrWhiteSpace(actor))
            q = q.Where(e => e.Actor == actor);
        if (!string.IsNullOrWhiteSpace(action))
            q = q.Where(e => e.Action == action);
        if (from.HasValue)
            q = q.Where(e => e.OccurredAt >= from.Value);
        if (to.HasValue)
            q = q.Where(e => e.OccurredAt <= to.Value);

        var limit = take <= 0 ? 100 : Math.Min(take, MaxTake);
        return await q.OrderBy(e => e.Id).Take(limit).ToListAsync(ct);
    }

    /// <summary>Full end-to-end audit trace for a single request correlation id.</summary>
    public async Task<IReadOnlyList<AuditEventEntity>> ForCorrelationAsync(
        string correlationId, CancellationToken ct = default)
        => await _db.AuditEvents.AsNoTracking()
            .Where(e => e.CorrelationId == correlationId)
            .OrderBy(e => e.Id)
            .Take(MaxTake)
            .ToListAsync(ct);

    /// <summary>
    /// Recompute every event hash exactly as <see cref="AuditFabric.LogAsync"/>
    /// produced it and validate the previous-event-hash linkage. The chain is
    /// per onboarding, ordered by identity id — the same ordering AuditFabric
    /// uses when it selects the previous hash. The first event that fails
    /// either check is reported as the break point.
    /// </summary>
    /// <remarks>
    /// OccurredAt is normalised to <see cref="DateTimeKind.Utc"/> before
    /// hashing: the fabric hashes it while it is still a Utc value, whereas a
    /// datetime2 read-back arrives Unspecified and would serialise without the
    /// 'Z' suffix, breaking an otherwise intact chain.
    /// </remarks>
    public async Task<ChainVerificationResult> VerifyChainAsync(
        string onboardingId, CancellationToken ct = default)
    {
        var events = await _db.AuditEvents.AsNoTracking()
            .Where(e => e.OnboardingId == onboardingId)
            .OrderBy(e => e.Id)
            .ToListAsync(ct);

        var previousHash = string.Empty;
        for (var i = 0; i < events.Count; i++)
        {
            var e = events[i];

            // Replicate AuditFabric's anonymous-object hash input exactly —
            // same property names, same order, same fields.
            var recomputed = _hasher.HashObject(new
            {
                OccurredAt = e.OccurredAt.Kind == DateTimeKind.Utc
                    ? e.OccurredAt
                    : DateTime.SpecifyKind(e.OccurredAt, DateTimeKind.Utc),
                e.Actor,
                e.Action,
                e.OnboardingId,
                e.CorrelationId,
                e.PreviousState,
                e.NewState,
                e.DsmHash,
                e.PreviousEventHash
            });

            var hashOk = string.Equals(recomputed, e.EventHash, StringComparison.Ordinal);
            var linkOk = string.Equals(e.PreviousEventHash, previousHash, StringComparison.Ordinal);
            if (!hashOk || !linkOk)
                return new ChainVerificationResult(false, i + 1, e.Id, e.OccurredAt);

            previousHash = e.EventHash;
        }

        return new ChainVerificationResult(true, events.Count, null, null);
    }

    /// <summary>
    /// Store-wide coverage: total events, top-30 action histogram and a
    /// best-effort list of privileged state transitions that carry a
    /// correlation id which never reached the audit fabric.
    /// </summary>
    public async Task<CoverageReport> CoverageAsync(CancellationToken ct = default)
    {
        var total = await _db.AuditEvents.CountAsync(ct);

        var byAction = (await _db.AuditEvents.AsNoTracking()
                .Select(e => e.Action)
                .ToListAsync(ct))
            .GroupBy(a => a)
            .Select(g => new ActionCount(g.Key, g.Count()))
            .OrderByDescending(a => a.Count)
            .ThenBy(a => a.Action)
            .Take(30)
            .ToList();

        // Best-effort gap detection: onboarding state transitions are
        // privileged by definition; any whose correlation id has no audit
        // footprint is an unaudited change.
        var auditedCorrelations = await _db.AuditEvents.AsNoTracking()
            .Select(e => e.CorrelationId)
            .Distinct()
            .ToListAsync(ct);

        var unaudited = await _db.StateEvents.AsNoTracking()
            .Where(s => !auditedCorrelations.Contains(s.CorrelationId))
            .OrderByDescending(s => s.TransitionedAt)
            .Take(100)
            .Select(s => new UnauditedAction(
                s.OnboardingId, s.CorrelationId, s.FromState, s.ToState,
                s.Actor, s.TransitionedAt))
            .ToListAsync(ct);

        return new CoverageReport(total, byAction, unaudited);
    }

    /// <summary>
    /// Merged, time-ordered timeline for one onboarding: onboarding state
    /// transitions, audit fabric events, onboarding approvals and DSM
    /// lifecycle (manifest creation/approval plus per-stage DSM approvals).
    /// </summary>
    public async Task<IReadOnlyList<TrailEntry>> TrailAsync(
        string onboardingId, CancellationToken ct = default)
    {
        var stateEvents = await _db.StateEvents.AsNoTracking()
            .Where(s => s.OnboardingId == onboardingId)
            .ToListAsync(ct);
        var auditEvents = await _db.AuditEvents.AsNoTracking()
            .Where(e => e.OnboardingId == onboardingId)
            .ToListAsync(ct);
        var approvals = await _db.Approvals.AsNoTracking()
            .Where(a => a.OnboardingId == onboardingId)
            .ToListAsync(ct);
        var manifests = await _db.DesiredStateManifests.AsNoTracking()
            .Where(d => d.OnboardingId == onboardingId)
            .ToListAsync(ct);
        var dsmIds = manifests.Select(m => m.DsmId).ToList();
        var dsmApprovals = dsmIds.Count == 0
            ? new List<DsmApprovalEntity>()
            : await _db.DsmApprovals.AsNoTracking()
                .Where(a => dsmIds.Contains(a.DsmId))
                .ToListAsync(ct);

        var trail = new List<TrailEntry>(
            stateEvents.Count + auditEvents.Count + approvals.Count +
            manifests.Count + dsmApprovals.Count);

        trail.AddRange(stateEvents.Select(s => new TrailEntry(
            s.TransitionedAt,
            "state",
            s.Reason.Length > 0
                ? $"{s.FromState} → {s.ToState} ({s.Reason})"
                : $"{s.FromState} → {s.ToState}",
            s.Actor,
            s.CorrelationId,
            s.OnboardingId)));

        trail.AddRange(auditEvents.Select(e => new TrailEntry(
            e.OccurredAt,
            "audit",
            e.NewState.Length > 0
                ? $"{e.Action}: {e.PreviousState} → {e.NewState}"
                : e.Action,
            e.Actor,
            e.CorrelationId,
            e.EntityRef.Length > 0 ? e.EntityRef : e.Id.ToString())));

        trail.AddRange(approvals.Select(a => new TrailEntry(
            a.DecidedAt ?? a.CreatedAt,
            "approval",
            $"{a.Subject}/{a.Stage}: {a.Decision}",
            a.Approver.Length > 0 ? a.Approver : null,
            null,
            a.ApprovalId.ToString())));

        foreach (var m in manifests)
        {
            trail.Add(new TrailEntry(
                m.CreatedAt,
                "dsm",
                $"DSM {m.ManifestId} v{m.Version} seq {m.Sequence} created (state {m.State})",
                m.RequestedBy.Length > 0 ? m.RequestedBy : null,
                m.CorrelationId.Length > 0 ? m.CorrelationId : null,
                m.DsmId.ToString()));
            if (m.ApprovedAt is { } approvedAt)
                trail.Add(new TrailEntry(
                    approvedAt,
                    "dsm",
                    $"DSM {m.ManifestId} v{m.Version} approved (state {m.State})",
                    m.ApprovedBy.Length > 0 ? m.ApprovedBy : null,
                    m.CorrelationId.Length > 0 ? m.CorrelationId : null,
                    m.DsmId.ToString()));
        }

        trail.AddRange(dsmApprovals.Select(a => new TrailEntry(
            a.DecidedAt ?? a.CreatedAt,
            "dsmApproval",
            $"{a.Stage}: {a.Decision}",
            a.Approver.Length > 0 ? a.Approver : null,
            null,
            a.DsmId.ToString())));

        return trail
            .OrderBy(t => t.At)
            .ThenBy(t => t.Kind, StringComparer.Ordinal)
            .ToList();
    }
}
