using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Services;

/// <summary>
/// Approval chain service (§33) — mode-aware chain definitions and decisions.
/// Complements the serial chain built into OnboardingService.ApproveAsync with
/// serial | parallel | threshold | quorum | delegated evaluation. Decisions are
/// recorded on onboarding.approvals via _db.Set&lt;OnboardingApprovalEntity&gt;()
/// scoped per chain through subject_ref = chain_key; the attested approver role
/// rides in signature as "role:&lt;role&gt;" so the engine can re-verify
/// delegated authority at evaluation time. Fail closed throughout.
/// </summary>
public class ApprovalChainService : IScopedService
{
    private static readonly JsonSerializerOptions JsonOpts = new(JsonSerializerDefaults.Web);

    private readonly OnboardingDbContext _db;
    private readonly OnboardingService _onboarding;
    private readonly AuditFabric _audit;

    public ApprovalChainService(OnboardingDbContext db, OnboardingService onboarding, AuditFabric audit)
    {
        _db = db; _onboarding = onboarding; _audit = audit;
    }

    // ---------- records ----------

    public record DecideResult(
        bool Satisfied, List<string> PendingStages, string ChainState, string Mode);

    public record StageStatus(
        string Stage, string Role, int Order, bool Required,
        string Status, string? Approver, DateTime? DecidedAt);

    public record ChainStatus(
        string ChainKey, string Subject, string Mode, bool Satisfied,
        List<string> PendingStages, string ChainState, List<StageStatus> Stages);

    // ---------- chain definition ----------

    /// <summary>
    /// Define (or redefine) a chain. Upserts on chain_key. Validates fail-closed:
    /// unknown mode, empty stages, missing threshold_count / out-of-range
    /// quorum_pct are rejected before anything is persisted.
    /// </summary>
    public async Task<ApprovalChainDefinitionEntity> DefineChainAsync(
        string chainKey, string subject, string mode,
        List<ApprovalEngine.StageDef> stages,
        int? thresholdCount, int? quorumPct,
        List<ApprovalEngine.DelegationRule>? delegationRules,
        List<string>? appliesToKinds, bool active,
        string actor, CancellationToken ct = default)
    {
        var key = (chainKey ?? string.Empty).Trim().ToLowerInvariant();
        if (key.Length == 0) throw new ArgumentException("chainKey is required.");
        var subj = (subject ?? string.Empty).Trim().ToLowerInvariant();
        if (subj.Length == 0) throw new ArgumentException("subject is required.");
        var m = (mode ?? string.Empty).Trim().ToLowerInvariant();
        if (!ApprovalEngine.Modes.Contains(m))
            throw new ArgumentException($"Unknown approval mode '{mode}' — expected serial | parallel | threshold | quorum | delegated.");
        if (stages is null || stages.Count == 0 || stages.Any(s => string.IsNullOrWhiteSpace(s.Stage)))
            throw new ArgumentException("stages must be non-empty and every stage needs a name.");
        if (!stages.Any(s => s.Required))
            throw new ArgumentException("chain needs at least one required stage.");
        if (m == "threshold" && (thresholdCount is null or <= 0))
            throw new ArgumentException("threshold chains require threshold_count >= 1.");
        if (m == "quorum" && (quorumPct is null or < 1 or > 100))
            throw new ArgumentException("quorum chains require quorum_pct between 1 and 100.");

        var entity = await _db.Set<ApprovalChainDefinitionEntity>()
            .FirstOrDefaultAsync(c => c.ChainKey == key, ct);
        var created = entity is null;
        entity ??= new ApprovalChainDefinitionEntity { ChainKey = key };

        entity.Subject = subj;
        entity.Mode = m;
        entity.StagesJson = JsonSerializer.Serialize(stages, JsonOpts);
        entity.ThresholdCount = thresholdCount;
        entity.QuorumPct = quorumPct;
        entity.DelegationRulesJson = JsonSerializer.Serialize(delegationRules ?? new(), JsonOpts);
        entity.AppliesToKindsJson = JsonSerializer.Serialize(
            (appliesToKinds ?? new()).Select(k => k.Trim().ToUpperInvariant())
            .Where(k => k.Length > 0).Distinct().ToList(), JsonOpts);
        entity.Active = active;

        if (created) _db.Set<ApprovalChainDefinitionEntity>().Add(entity);

        await _audit.LogAsync("ApprovalChainDefined", actor, $"COR-{Guid.NewGuid():N}",
            entityRef: key,
            detailJson: JsonSerializer.Serialize(new { created, key, subj, mode = m, stages.Count }));
        await _db.SaveChangesAsync(ct);
        return entity;
    }

    public Task<List<ApprovalChainDefinitionEntity>> ListChainsAsync(
        bool activeOnly = true, CancellationToken ct = default)
        => _db.Set<ApprovalChainDefinitionEntity>()
            .Where(c => !activeOnly || c.Active)
            .OrderBy(c => c.ChainKey).ToListAsync(ct);

    public Task<ApprovalChainDefinitionEntity?> GetChainAsync(
        string chainKey, CancellationToken ct = default)
        => _db.Set<ApprovalChainDefinitionEntity>()
            .FirstOrDefaultAsync(c => c.ChainKey == chainKey.Trim().ToLowerInvariant(), ct);

    // ---------- seeded defaults ----------

    /// <summary>Idempotent: inserts only chains whose chain_key is absent.</summary>
    public async Task<int> SeedDefaultsAsync(string actor, CancellationToken ct = default)
    {
        var seeded = 0;
        foreach (var def in DefaultChains())
        {
            var exists = await _db.Set<ApprovalChainDefinitionEntity>()
                .AnyAsync(c => c.ChainKey == def.ChainKey, ct);
            if (exists) continue;
            _db.Set<ApprovalChainDefinitionEntity>().Add(def);
            seeded++;
        }
        if (seeded > 0)
        {
            await _audit.LogAsync("ApprovalChainsSeeded", actor, $"COR-{Guid.NewGuid():N}",
                detailJson: JsonSerializer.Serialize(new { seeded }));
            await _db.SaveChangesAsync(ct);
        }
        return seeded;
    }

    /// <summary>
    /// Built-in chains (§33): bank serial pipeline, sovereign quorum board,
    /// vendor parallel review.
    /// </summary>
    public static List<ApprovalChainDefinitionEntity> DefaultChains() => new()
    {
        new ApprovalChainDefinitionEntity
        {
            ChainKey = "bank", Subject = "submission", Mode = "serial",
            StagesJson = JsonSerializer.Serialize(new[]
            {
                new ApprovalEngine.StageDef("compliance", "compliance", true, 1),
                new ApprovalEngine.StageDef("risk", "risk", true, 2),
                new ApprovalEngine.StageDef("security", "security", true, 3),
                new ApprovalEngine.StageDef("architecture", "architecture", true, 4),
                new ApprovalEngine.StageDef("treasury", "treasury", true, 5),
                new ApprovalEngine.StageDef("operations", "operations", true, 6),
                new ApprovalEngine.StageDef("final", "final", true, 7)
            }, JsonOpts),
            AppliesToKindsJson = "[\"BANK\"]", Active = true
        },
        new ApprovalChainDefinitionEntity
        {
            ChainKey = "sovereign", Subject = "submission", Mode = "quorum", QuorumPct = 75,
            StagesJson = JsonSerializer.Serialize(new[]
            {
                new ApprovalEngine.StageDef("compliance", "compliance", true, 1),
                new ApprovalEngine.StageDef("risk", "risk", true, 2),
                new ApprovalEngine.StageDef("sovereign_office", "sovereign_office", true, 3),
                new ApprovalEngine.StageDef("final", "final", true, 4)
            }, JsonOpts),
            AppliesToKindsJson = "[\"COUNTRY\",\"KINGDOM\",\"KORENATION_ENTITY\"]", Active = true
        },
        new ApprovalChainDefinitionEntity
        {
            ChainKey = "vendor", Subject = "submission", Mode = "parallel",
            StagesJson = JsonSerializer.Serialize(new[]
            {
                new ApprovalEngine.StageDef("procurement", "procurement", true, 1),
                new ApprovalEngine.StageDef("security", "security", true, 2),
                new ApprovalEngine.StageDef("compliance", "compliance", true, 3)
            }, JsonOpts),
            AppliesToKindsJson = "[\"VENDOR\"]", Active = true
        }
    };

    // ---------- decisions ----------

    /// <summary>
    /// Record one stage decision against a named chain and evaluate it.
    /// delegated mode: the approver's role must be the stage role or a delegate
    /// inside a valid window. serial mode: earlier required stages must be
    /// APPROVED first (next only after prior APPROVED). Any REJECTED decision
    /// on a required stage fails the chain. Audits ApprovalStageDecided.
    /// </summary>
    public async Task<DecideResult> DecideAsync(
        string onboardingId, string subject, string chainKey, string stage,
        string approver, string approverRole, string decision, string? reason,
        string actor, CancellationToken ct = default)
    {
        var app = await _onboarding.RequireAsync(onboardingId, ct);
        var subj = (subject ?? "submission").Trim().ToLowerInvariant();
        var chain = await GetChainAsync(chainKey, ct)
            ?? throw new KeyNotFoundException($"Approval chain '{chainKey}' not found.");
        if (!chain.Active)
            throw new InvalidOperationException($"Approval chain '{chainKey}' is inactive.");
        if (!string.Equals(chain.Subject, subj, StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException(
                $"Chain '{chainKey}' governs subject '{chain.Subject}', not '{subj}'.");

        var stages = ApprovalEngine.Stages(chain);
        var stageDef = stages.FirstOrDefault(s =>
            string.Equals(s.Stage, stage, StringComparison.OrdinalIgnoreCase))
            ?? throw new ArgumentException($"Stage '{stage}' is not part of chain '{chainKey}'.");

        var dec = (decision ?? string.Empty).Trim().ToUpperInvariant();
        if (dec is not ("APPROVED" or "REJECTED"))
            throw new ArgumentException($"decision must be APPROVED or REJECTED, got '{decision}'.");

        var role = (approverRole ?? string.Empty).Trim();

        // delegated mode: authority must exist at decision time.
        if (string.Equals(chain.Mode, "delegated", StringComparison.OrdinalIgnoreCase)
            && !ApprovalEngine.DelegationAllowed(chain, stageDef.Role, role))
            throw new InvalidOperationException(
                $"Role '{role}' holds no delegated authority for stage '{stageDef.Stage}' " +
                $"(required role '{stageDef.Role}') on chain '{chainKey}'.");

        var prior = await _db.Set<OnboardingApprovalEntity>()
            .Where(a => a.OnboardingId == app.OnboardingId
                        && a.Subject == subj && a.SubjectRef == chain.ChainKey)
            .ToListAsync(ct);

        // serial mode: earlier required stages must be APPROVED first.
        if (string.Equals(chain.Mode, "serial", StringComparison.OrdinalIgnoreCase) && dec == "APPROVED")
        {
            var missing = stages
                .Where(s => s.Required && s.Order < stageDef.Order)
                .Where(s => !prior.Any(p => p.Decision == "APPROVED"
                                            && string.Equals(p.Stage, s.Stage, StringComparison.OrdinalIgnoreCase)))
                .Select(s => s.Stage).ToList();
            if (missing.Count > 0)
                throw new InvalidOperationException(
                    $"Serial chain '{chainKey}': stage '{stageDef.Stage}' cannot be approved " +
                    $"before [{string.Join(", ", missing)}].");
        }

        var record = new OnboardingApprovalEntity
        {
            OnboardingId = app.OnboardingId,
            Subject = subj,
            SubjectRef = chain.ChainKey,
            Stage = stageDef.Stage,
            StageOrder = stageDef.Order,
            Mode = chain.Mode,
            Approver = approver,
            Decision = dec,
            Reason = reason ?? string.Empty,
            Signature = $"role:{role}",
            DecidedAt = DateTime.UtcNow
        };
        _db.Set<OnboardingApprovalEntity>().Add(record);

        // Evaluate against prior decisions plus the not-yet-persisted record.
        var eval = ApprovalEngine.EvaluateChain(chain, prior.Concat(new[] { record }));
        var state = eval.Rejected ? "REJECTED" : eval.Satisfied ? "SATISFIED" : "PENDING";

        await _audit.LogAsync("ApprovalStageDecided", actor, app.CorrelationId,
            app.OnboardingId, app.CandidateTenantId, entityRef: chain.ChainKey,
            newState: state, actorRole: role,
            detailJson: JsonSerializer.Serialize(new
            {
                chain = chain.ChainKey, subject = subj, stage = stageDef.Stage,
                decision = dec, approver, approverRole = role,
                eval.Satisfied, eval.PendingStages
            }));
        await _db.SaveChangesAsync(ct);
        return new DecideResult(eval.Satisfied, eval.PendingStages, state, chain.Mode);
    }

    // ---------- status ----------

    /// <summary>
    /// Full stage-status view for one onboarding + subject. With chainKey → that
    /// chain only (KeyNotFound if undefined); without → every active chain for
    /// the subject that applies to the application's kind.
    /// </summary>
    public async Task<List<ChainStatus>> ChainStatusAsync(
        string onboardingId, string subject, string? chainKey = null,
        CancellationToken ct = default)
    {
        var app = await _onboarding.RequireAsync(onboardingId, ct);
        var subj = (subject ?? "submission").Trim().ToLowerInvariant();

        var query = _db.Set<ApprovalChainDefinitionEntity>()
            .Where(c => c.Active && c.Subject == subj);
        if (chainKey is not null)
            query = query.Where(c => c.ChainKey == chainKey.Trim().ToLowerInvariant());
        var chains = await query.OrderBy(c => c.ChainKey).ToListAsync(ct);
        if (chainKey is not null && chains.Count == 0)
            throw new KeyNotFoundException($"Approval chain '{chainKey}' not found for subject '{subj}'.");
        if (chainKey is null)
            chains = chains.Where(c =>
            {
                var kinds = ApprovalEngine.AppliesToKinds(c);
                return kinds.Count == 0 || kinds.Contains(app.Kind, StringComparer.OrdinalIgnoreCase);
            }).ToList();

        var approvals = await _db.Set<OnboardingApprovalEntity>()
            .Where(a => a.OnboardingId == app.OnboardingId && a.Subject == subj)
            .ToListAsync(ct);

        var result = new List<ChainStatus>();
        foreach (var chain in chains)
        {
            var scoped = approvals.Where(a => a.SubjectRef == chain.ChainKey).ToList();
            var eval = ApprovalEngine.EvaluateChain(chain, scoped);
            var state = eval.Rejected ? "REJECTED" : eval.Satisfied ? "SATISFIED" : "PENDING";

            var statuses = new List<StageStatus>();
            foreach (var s in ApprovalEngine.Stages(chain))
            {
                var last = scoped
                    .Where(a => string.Equals(a.Stage, s.Stage, StringComparison.OrdinalIgnoreCase))
                    .OrderByDescending(a => a.DecidedAt ?? a.CreatedAt)
                    .FirstOrDefault();
                var status = last?.Decision
                    ?? (eval.PendingStages.Contains(s.Stage, StringComparer.OrdinalIgnoreCase)
                        ? "PENDING"
                        : eval.Satisfied || !s.Required ? "NOT_REQUIRED" : "BLOCKED");
                statuses.Add(new StageStatus(s.Stage, s.Role, s.Order, s.Required,
                    status, last?.Approver, last?.DecidedAt));
            }

            result.Add(new ChainStatus(chain.ChainKey, chain.Subject, chain.Mode,
                eval.Satisfied, eval.PendingStages, state, statuses));
        }
        return result;
    }
}
