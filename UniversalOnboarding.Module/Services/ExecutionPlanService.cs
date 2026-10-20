using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Services;

/// <summary>
/// Execution-plan service (§42–§43): derives ordered, gated runbook artifacts
/// from a DSM for blue-green, disaster-recovery and rehearsal modes. This is
/// the CONTROL-PLANE HANDOFF boundary — plans sequence and prove execution;
/// they never mutate infrastructure themselves.
/// Steps advance strictly in seq order; a FAILED step arms rollback.
/// </summary>
public class ExecutionPlanService : IScopedService
{
    private static readonly HashSet<string> Modes =
        new(StringComparer.OrdinalIgnoreCase) { "blue-green", "disaster-recovery", "rehearsal" };

    private static readonly HashSet<string> PlanStates =
        new(StringComparer.OrdinalIgnoreCase)
        { "DRAFT", "APPROVED", "RUNNING", "ROLLING_BACK", "ROLLED_BACK", "COMPLETED", "FAILED" };

    private readonly OnboardingDbContext _db;
    private readonly DsmService _dsm;
    private readonly DsmEngine _engine;
    private readonly AuditFabric _audit;

    public ExecutionPlanService(
        OnboardingDbContext db, DsmService dsm, DsmEngine engine, AuditFabric audit)
    {
        _db = db;
        _dsm = dsm;
        _engine = engine;
        _audit = audit;
    }

    /// <summary>Generate a deterministic ordered plan for a mode.</summary>
    public async Task<ExecutionPlanEntity> GenerateAsync(
        Guid dsmId, string mode, string actor, CancellationToken ct = default)
    {
        if (!Modes.Contains(mode))
            throw new ArgumentException(
                $"Unknown mode '{mode}' — expected blue-green|disaster-recovery|rehearsal.");

        var dsm = await _dsm.RequireDsmAsync(dsmId, ct);
        var manifest = _engine.Deserialize(dsm.ManifestJson);
        var normalized = mode.ToLowerInvariant();

        var steps = normalized switch
        {
            "blue-green" => BlueGreenSteps(manifest),
            "disaster-recovery" => DrSteps(manifest, cutover: true),
            _ => DrSteps(manifest, cutover: false) // rehearsal — same order, no cutover
        };

        var plan = new ExecutionPlanEntity
        {
            OnboardingId = dsm.OnboardingId,
            DsmId = dsm.DsmId,
            Mode = normalized,
            CorrelationId = $"EXP-{Guid.NewGuid():N}",
            CreatedBy = actor
        };
        _db.Set<ExecutionPlanEntity>().Add(plan);
        foreach (var s in steps) { s.PlanId = plan.PlanId; _db.Set<ExecutionPlanStepEntity>().Add(s); }

        await _audit.LogAsync("ExecutionPlanGenerated", actor, plan.CorrelationId,
            onboardingId: dsm.OnboardingId, tenantId: dsm.TenantId,
            entityRef: $"execution_plans:{plan.PlanId}", dsmId: dsm.DsmId,
            detailJson: JsonSerializer.Serialize(new { normalized, steps = steps.Count }), ct: ct);
        await _db.SaveChangesAsync(ct);
        return plan;
    }

    private static List<ExecutionPlanStepEntity> BlueGreenSteps(Models.DesiredStateManifest m)
    {
        var steps = new List<ExecutionPlanStepEntity>();
        var seq = 0;
        void Add(string kind, string target, string? gate = null, bool evidence = false)
            => steps.Add(new ExecutionPlanStepEntity
            {
                Seq = ++seq, Kind = kind, Target = target,
                GateCondition = gate, EvidenceRequired = evidence
            });

        Add("deploy", $"mssql:{m.Databases.Topology}", "schema parity check");
        foreach (var module in m.Modules)
            Add("deploy", $"module:{module.ModuleKey}", "health probe green");
        Add("deploy", "eventing:topics", "topic existence + authz");
        Add("rollback-point", "pre-cutover snapshot", evidence: true);
        Add("switch", "traffic:green", "smoke suite green", evidence: true);
        Add("verify", "osm-reconcile", "drift = 0");
        Add("rollback", "traffic:blue — auto on verify failure");
        return steps;
    }

    private static List<ExecutionPlanStepEntity> DrSteps(Models.DesiredStateManifest m, bool cutover)
    {
        var steps = new List<ExecutionPlanStepEntity>();
        var seq = 0;
        void Add(string kind, string target, string? gate = null, bool evidence = false)
            => steps.Add(new ExecutionPlanStepEntity
            {
                Seq = ++seq, Kind = kind, Target = target,
                GateCondition = gate, EvidenceRequired = evidence
            });

        Add("deploy", "identity:workload-identity", "kv reachable");
        Add("deploy", "network:egress", "control-plane reachable");
        Add("deploy", $"mssql:{m.Databases.Topology}", "restore bundle applied", evidence: true);
        foreach (var module in m.Modules)
            Add("deploy", $"module:{module.ModuleKey}", "image pulled + health green");
        Add("deploy", "eventing:topics", "topic existence + authz");
        Add("rollback-point", "pre-cutover snapshot", evidence: true);
        if (cutover)
            Add("switch", "traffic:dr-site", "smoke suite green", evidence: true);
        Add("verify", "osm-reconcile", "drift = 0");
        Add("rollback", "traffic:primary — auto on verify failure");
        return steps;
    }

    /// <summary>Approve a DRAFT plan — required before any step may run.</summary>
    public async Task<ExecutionPlanEntity> ApproveAsync(
        Guid planId, string actor, CancellationToken ct = default)
    {
        var plan = await _db.Set<ExecutionPlanEntity>()
            .FirstOrDefaultAsync(p => p.PlanId == planId, ct)
            ?? throw new KeyNotFoundException($"Plan '{planId}' not found.");
        if (plan.State != "DRAFT")
            throw new InvalidOperationException($"Plan {planId} is {plan.State} — expected DRAFT.");
        plan.State = "APPROVED";
        plan.ApprovedBy = actor;
        plan.ApprovedAt = DateTime.UtcNow;
        plan.UpdatedAt = DateTime.UtcNow;
        await _audit.LogAsync("ExecutionPlanApproved", actor, plan.CorrelationId,
            onboardingId: plan.OnboardingId, entityRef: $"execution_plans:{planId}", ct: ct);
        await _db.SaveChangesAsync(ct);
        return plan;
    }

    /// <summary>
    /// Advance step <paramref name="seq"/> with an outcome. Enforces order
    /// (earlier steps must be COMPLETED or SKIPPED), requires approval, arms
    /// rollback on failure. outcome: completed | failed | skipped.
    /// </summary>
    public async Task<ExecutionPlanStepEntity> AdvanceAsync(
        Guid planId, int seq, string outcome, string? evidenceRef,
        string actor, CancellationToken ct = default)
    {
        var plan = await _db.Set<ExecutionPlanEntity>()
            .FirstOrDefaultAsync(p => p.PlanId == planId, ct)
            ?? throw new KeyNotFoundException($"Plan '{planId}' not found.");
        if (plan.State is "DRAFT")
            throw new InvalidOperationException($"Plan {planId} not approved — approve first.");
        if (plan.State is "COMPLETED" or "ROLLED_BACK" or "FAILED")
            throw new InvalidOperationException($"Plan {planId} is {plan.State} — terminal.");

        var steps = await _db.Set<ExecutionPlanStepEntity>()
            .Where(s => s.PlanId == planId).OrderBy(s => s.Seq).ToListAsync(ct);
        var step = steps.FirstOrDefault(s => s.Seq == seq)
            ?? throw new KeyNotFoundException($"Step seq {seq} not found in plan {planId}.");
        if (steps.Any(s => s.Seq < seq && s.State is "PENDING" or "RUNNING"))
            throw new InvalidOperationException(
                $"Step {seq} out of order — earlier steps are incomplete.");
        if (step.State is "COMPLETED" or "SKIPPED")
            throw new InvalidOperationException($"Step {seq} already {step.State}.");
        if (step.EvidenceRequired && string.IsNullOrWhiteSpace(evidenceRef))
            throw new InvalidOperationException($"Step {seq} requires evidence.");

        var normalized = outcome.ToLowerInvariant();
        if (normalized is not ("completed" or "failed" or "skipped"))
            throw new ArgumentException($"Unknown outcome '{outcome}' — completed|failed|skipped.");

        plan.State = plan.State is "ROLLING_BACK" ? "ROLLING_BACK" : "RUNNING";
        step.StartedAt ??= DateTime.UtcNow;
        step.CompletedAt = DateTime.UtcNow;
        step.State = normalized.ToUpperInvariant();
        step.EvidenceRef = evidenceRef;
        step.Error = normalized == "failed" ? evidenceRef : null;

        if (normalized == "failed")
        {
            // Arm the rollback path: mark rollback-kind steps RUNNABLE by
            // moving the plan into ROLLING_BACK; all other pending steps skip.
            plan.State = "ROLLING_BACK";
            foreach (var s in steps.Where(s => s.Seq > seq))
                s.State = s.Kind is "rollback" or "rollback-point"
                    ? "PENDING" : "SKIPPED";
        }
        else if (steps.All(s => s.State is "COMPLETED" or "SKIPPED" or "FAILED"))
        {
            plan.State = plan.State == "ROLLING_BACK" ? "ROLLED_BACK" : "COMPLETED";
        }
        plan.UpdatedAt = DateTime.UtcNow;

        await _audit.LogAsync("ExecutionStepAdvanced", actor, plan.CorrelationId,
            onboardingId: plan.OnboardingId, entityRef: $"execution_plans:{planId}",
            detailJson: JsonSerializer.Serialize(new
            { seq, step.Kind, step.Target, outcome = step.State, plan.State }), ct: ct);
        await _db.SaveChangesAsync(ct);
        return step;
    }

    public async Task<ExecutionPlanEntity> RequireAsync(Guid planId, CancellationToken ct = default)
        => await _db.Set<ExecutionPlanEntity>().AsNoTracking()
            .FirstOrDefaultAsync(p => p.PlanId == planId, ct)
           ?? throw new KeyNotFoundException($"Plan '{planId}' not found.");

    public Task<List<ExecutionPlanStepEntity>> StepsAsync(Guid planId, CancellationToken ct = default)
        => _db.Set<ExecutionPlanStepEntity>().AsNoTracking()
            .Where(s => s.PlanId == planId).OrderBy(s => s.Seq).ToListAsync(ct);

    public Task<List<ExecutionPlanEntity>> ListAsync(string onboardingId, CancellationToken ct = default)
        => _db.Set<ExecutionPlanEntity>().AsNoTracking()
            .Where(p => p.OnboardingId == onboardingId)
            .OrderByDescending(p => p.CreatedAt).ToListAsync(ct);
}
