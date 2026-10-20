using System.Text.Json;
using System.Text.Json.Nodes;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;
using UniversalOnboarding.Module.Models;

namespace UniversalOnboarding.Module.Services;

/// <summary>
/// Governed change management (§40) + rollback (§41).
///
/// Change pipeline: REQUEST CHANGE → POLICY (phase "change") → DSM vNEXT →
/// DIFF → APPROVAL → PLAN → APPLY → VERIFY. The change request record tracks
/// governance; the linked DSM carries the manifest and traverses the normal
/// DSM lifecycle (validate / approve / plan / apply on DsmService).
///
/// Rollback pipeline: generate a reversal prescription from an applied
/// provisioning plan (reverse-ordered items + MSSQL backup refs), then execute
/// it through the DSM FSM ROLLBACK path. The superseded target DSM is never
/// resurrected — SUPERSEDED→ARCHIVED is its only exit.
/// </summary>
public class ChangeManagementService : IScopedService
{
    private static readonly JsonSerializerOptions JsonOpts = new(JsonSerializerDefaults.Web);

    private static readonly HashSet<string> TerminalDsmStates = new()
        { "SUPERSEDED", "ARCHIVED", "FAILED", "ROLLED_BACK" };

    private static readonly HashSet<string> TerminalChangeStates = new()
        { "BLOCKED", "REJECTED", "CLOSED" };

    private readonly OnboardingDbContext _db;
    private readonly OnboardingService _onboarding;
    private readonly DsmService _dsm;
    private readonly DsmEngine _engine;
    private readonly DsmStateMachine _fsm;
    private readonly AuditFabric _audit;

    public ChangeManagementService(
        OnboardingDbContext db, OnboardingService onboarding, DsmService dsm,
        DsmEngine engine, DsmStateMachine fsm, AuditFabric audit)
    {
        _db = db; _onboarding = onboarding; _dsm = dsm;
        _engine = engine; _fsm = fsm; _audit = audit;
    }

    /// <summary>
    /// REQUEST CHANGE (§40): policy gate → DSM vNext → computed diff. A blocked
    /// policy verdict persists the request as BLOCKED and throws — fail closed.
    /// </summary>
    public async Task<ChangeRequestEntity> RequestChangeAsync(
        string onboardingId, Guid baseDsmId, JsonObject patch, string ticket,
        string reason, bool major, string actor, CancellationToken ct = default)
    {
        var app = await _onboarding.RequireAsync(onboardingId, ct);
        var baseDsm = await _dsm.RequireDsmAsync(baseDsmId, ct);

        if (!string.Equals(baseDsm.OnboardingId, app.OnboardingId, StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException(
                $"DSM '{baseDsmId}' does not belong to onboarding '{onboardingId}'.");
        if (TerminalDsmStates.Contains(baseDsm.State))
            throw new InvalidOperationException(
                $"Cannot derive vNext from DSM in terminal state {baseDsm.State}.");

        var request = new ChangeRequestEntity
        {
            OnboardingId = onboardingId,
            BaseDsmId = baseDsmId,
            Ticket = ticket,
            Reason = reason,
            Major = major,
            PatchJson = patch.ToJsonString(),
            State = "REQUESTED",
            RequestedBy = actor
        };
        _db.ChangeRequests.Add(request);

        // POLICY gate (§40): phase "change". The seeded pack ships
        // production-change-approved-dsm (REQUIRE_APPROVAL) — blocking verdicts
        // (DENY | REQUIRE_REMEDIATION) fail closed here.
        var ctx = OnboardingService.PolicyContext(app);
        ctx["environment"] = baseDsm.Environment;
        ctx["databases.topology"] = ReadTopology(baseDsm);
        ctx["change.major"] = major;
        ctx["change.ticket"] = ticket;
        var outcome = await _onboarding.EvaluatePolicyAsync("change", ctx, ct);
        request.PolicyJson = JsonSerializer.Serialize(outcome, JsonOpts);
        request.UpdatedAt = DateTime.UtcNow;

        if (outcome.Blocking)
        {
            request.State = "BLOCKED";
            await _audit.LogAsync("ChangeRequestBlocked", actor, app.CorrelationId,
                onboardingId, app.CandidateTenantId, dsmId: baseDsm.DsmId,
                dsmVersion: baseDsm.Version, dsmHash: baseDsm.Hash,
                detailJson: JsonSerializer.Serialize(new
                {
                    ticket, outcome.Decision,
                    matched = outcome.MatchedPolicies.Select(m => m.PolicyKey)
                }));
            await _db.SaveChangesAsync(ct);
            throw new InvalidOperationException(
                $"Policy blocked change request: {string.Join("; ", outcome.MatchedPolicies.Select(m => m.Reason))}");
        }

        // DSM vNEXT — hash-chained version derived from base + merge patch (§26, §40).
        var newDsm = await _dsm.NewVersionAsync(baseDsmId, patch, actor, ticket, reason, major, ct);

        // DIFF — computed and persisted on the request for the approval gate (§27).
        var diff = await _dsm.DiffAsync(baseDsmId, newDsm.DsmId, ct);
        request.NewDsmId = newDsm.DsmId;
        request.DiffJson = JsonSerializer.Serialize(diff, JsonOpts);
        request.State = "DSM_GENERATED";
        request.UpdatedAt = DateTime.UtcNow;

        await _audit.LogAsync("ChangeRequested", actor, app.CorrelationId,
            onboardingId, app.CandidateTenantId, previousState: "REQUESTED",
            newState: "DSM_GENERATED", dsmId: newDsm.DsmId,
            dsmVersion: newDsm.Version, dsmHash: newDsm.Hash,
            detailJson: JsonSerializer.Serialize(new
            {
                ticket, reason, major, baseDsmId,
                diffEntries = diff.Count,
                policyDecision = outcome.Decision
            }));
        await _db.SaveChangesAsync(ct);
        return request;
    }

    /// <summary>
    /// Re-derive the change request's state from the linked DSM's lifecycle
    /// state. Terminal change states (BLOCKED/REJECTED/CLOSED) never reopen.
    /// </summary>
    public async Task<ChangeRequestEntity> RefreshStateAsync(
        Guid changeRequestId, string actor, CancellationToken ct = default)
    {
        var request = await RequireChangeAsync(changeRequestId, ct);
        if (request.NewDsmId is null || TerminalChangeStates.Contains(request.State))
            return request;

        var dsm = await _dsm.RequireDsmAsync(request.NewDsmId.Value, ct);
        var derived = dsm.State switch
        {
            "APPROVED" => "APPROVED",
            "PLANNED" => "PLANNED",
            "APPLYING" or "APPLIED" => "APPLIED",
            "VERIFIED" or "ACTIVE" => "VERIFIED",
            "FAILED" => "REJECTED",
            "ROLLED_BACK" or "SUPERSEDED" or "ARCHIVED" => "CLOSED",
            _ => "DSM_GENERATED"
        };

        if (derived == request.State) return request;

        var previous = request.State;
        request.State = derived;
        request.UpdatedAt = DateTime.UtcNow;
        await _audit.LogAsync("ChangeRequestStateRefreshed", actor, dsm.CorrelationId,
            request.OnboardingId, dsm.TenantId, previousState: previous, newState: derived,
            dsmId: dsm.DsmId, dsmVersion: dsm.Version, dsmHash: dsm.Hash,
            detailJson: JsonSerializer.Serialize(new { request.Ticket, derivedFrom = dsm.State }));
        await _db.SaveChangesAsync(ct);
        return request;
    }

    public Task<ChangeRequestEntity?> GetAsync(Guid changeRequestId, CancellationToken ct = default)
        => _db.ChangeRequests.FirstOrDefaultAsync(c => c.ChangeRequestId == changeRequestId, ct);

    public Task<List<ChangeRequestEntity>> ListAsync(string onboardingId, CancellationToken ct = default)
        => _db.ChangeRequests
            .Where(c => c.OnboardingId == onboardingId)
            .OrderByDescending(c => c.CreatedAt).ToListAsync(ct);

    /// <summary>
    /// ROLLBACK — plan phase (§41). Builds the reversal prescription for an
    /// applied provisioning plan: reverse-ordered items (create→remove,
    /// remove→create, change→restore), the superseded target DSM reference and
    /// hash, and the MSSQL backup/PITR references that must exist before the
    /// reversal is destructive.
    /// </summary>
    public async Task<RollbackPlanEntity> GenerateRollbackPlanAsync(
        Guid planId, string actor, CancellationToken ct = default)
    {
        var plan = await _db.ProvisioningPlans.FirstOrDefaultAsync(p => p.PlanId == planId, ct)
            ?? throw new KeyNotFoundException($"Plan '{planId}' not found.");
        var dsm = await _dsm.RequireDsmAsync(plan.DsmId, ct);

        var target = dsm.SupersedesDsmId is Guid targetId
            ? await _dsm.GetDsmAsync(targetId, ct)
            : null;

        var forward = JsonSerializer.Deserialize<ProvisioningPlan>(plan.PlanJson, JsonOpts)
            ?? throw new InvalidOperationException($"Plan '{planId}' body is unreadable.");
        var manifest = _engine.Deserialize(dsm.ManifestJson);

        var reverseItems = forward.Items
            .OrderByDescending(i => i.Order)
            .Select(i => (JsonNode)new JsonObject
            {
                ["action"] = i.Action switch
                {
                    "create" => "remove",
                    "remove" => "create",
                    _ => "restore"
                },
                ["resourceType"] = i.ResourceType,
                ["name"] = i.Name,
                ["order"] = i.Order,
                ["instruction"] = i.Rollback
            }).ToList();

        var backupRefs = manifest.Databases.Resources
            .Select(r => r.Name)
            .Where(n => !string.IsNullOrWhiteSpace(n))
            .ToList();

        var prescription = new JsonObject
        {
            ["targetDsmId"] = target?.DsmId.ToString(),
            ["targetHash"] = target?.Hash,
            ["targetVersion"] = target?.Version,
            ["sourcePlanId"] = plan.PlanId.ToString(),
            ["sourceDsmId"] = dsm.DsmId.ToString(),
            ["sourceHash"] = dsm.Hash,
            ["requiresApproval"] = true,
            ["mssqlBackupRefs"] = new JsonArray(backupRefs.Select(n => (JsonNode)JsonValue.Create(n)!).ToArray()),
            ["reverseItems"] = new JsonArray(reverseItems.ToArray())
        };

        var entity = new RollbackPlanEntity
        {
            PlanId = plan.PlanId,
            DsmId = dsm.DsmId,
            TargetDsmId = target?.DsmId,
            PlanJson = prescription.ToJsonString(),
            State = "PLANNED",
            RequestedBy = actor
        };
        _db.Set<RollbackPlanEntity>().Add(entity);

        await _audit.LogAsync("RollbackPlanGenerated", actor, dsm.CorrelationId,
            dsm.OnboardingId, dsm.TenantId, dsmId: dsm.DsmId,
            dsmVersion: dsm.Version, dsmHash: dsm.Hash,
            detailJson: JsonSerializer.Serialize(new
            {
                entity.RollbackPlanId, planId,
                targetDsmId = target?.DsmId,
                reverseItems = reverseItems.Count,
                mssqlBackupRefs = backupRefs
            }));
        await _db.SaveChangesAsync(ct);
        return entity;
    }

    /// <summary>
    /// ROLLBACK — execute (§41). The source plan must be APPLIED. Drives the
    /// DSM down the FSM rollback path (→ROLLBACK_REQUIRED→ROLLED_BACK), marks
    /// plan and rollback plan ROLLED_BACK, and audits RollbackExecuted. The
    /// superseded target DSM is never resurrected — its only legal exit is
    /// SUPERSEDED→ARCHIVED, handled by archival, not by rollback.
    /// </summary>
    public async Task<RollbackPlanEntity> ExecuteRollbackAsync(
        Guid rollbackPlanId, string actor, CancellationToken ct = default)
    {
        var rollback = await _db.Set<RollbackPlanEntity>()
            .FirstOrDefaultAsync(r => r.RollbackPlanId == rollbackPlanId, ct)
            ?? throw new KeyNotFoundException($"Rollback plan '{rollbackPlanId}' not found.");
        if (rollback.State != "PLANNED")
            throw new InvalidOperationException(
                $"Rollback plan state {rollback.State} — expected PLANNED.");

        var plan = await _db.ProvisioningPlans.FirstOrDefaultAsync(p => p.PlanId == rollback.PlanId, ct)
            ?? throw new KeyNotFoundException($"Plan '{rollback.PlanId}' not found.");
        if (plan.State != "APPLIED")
            throw new InvalidOperationException(
                $"Plan state {plan.State} cannot be rolled back — expected APPLIED.");

        var dsm = await _dsm.RequireDsmAsync(rollback.DsmId, ct);
        if (!_fsm.CanTransition(dsm.State, "ROLLBACK_REQUIRED"))
            throw new InvalidOperationException(
                $"DSM state {dsm.State} cannot enter the rollback path.");

        rollback.State = "EXECUTING";
        await _audit.LogAsync("RollbackExecuting", actor, dsm.CorrelationId,
            dsm.OnboardingId, dsm.TenantId, previousState: "PLANNED", newState: "EXECUTING",
            dsmId: dsm.DsmId, dsmVersion: dsm.Version, dsmHash: dsm.Hash,
            detailJson: JsonSerializer.Serialize(new { rollbackPlanId, plan.PlanId }));
        await _db.SaveChangesAsync(ct);

        try
        {
            await _dsm.TransitionDsmAsync(dsm, "ROLLBACK_REQUIRED", actor,
                "rollback execution initiated", ct);
            await _dsm.TransitionDsmAsync(dsm, "ROLLED_BACK", actor,
                "rollback executed per rollback plan", ct);

            plan.State = "ROLLED_BACK";
            rollback.State = "ROLLED_BACK";
            rollback.CompletedAt = DateTime.UtcNow;

            await _audit.LogAsync("RollbackExecuted", actor, dsm.CorrelationId,
                dsm.OnboardingId, dsm.TenantId, previousState: "EXECUTING",
                newState: "ROLLED_BACK", dsmId: dsm.DsmId,
                dsmVersion: dsm.Version, dsmHash: dsm.Hash,
                detailJson: JsonSerializer.Serialize(new
                {
                    rollbackPlanId, plan.PlanId, rollback.TargetDsmId
                }));
            await _db.SaveChangesAsync(ct);
            return rollback;
        }
        catch
        {
            rollback.State = "FAILED";
            await _audit.LogAsync("RollbackFailed", actor, dsm.CorrelationId,
                dsm.OnboardingId, dsm.TenantId, previousState: "EXECUTING",
                newState: "FAILED", dsmId: dsm.DsmId,
                dsmVersion: dsm.Version, dsmHash: dsm.Hash,
                detailJson: JsonSerializer.Serialize(new { rollbackPlanId, plan.PlanId }));
            await _db.SaveChangesAsync(ct);
            throw;
        }
    }

    public Task<RollbackPlanEntity?> GetRollbackPlanAsync(Guid rollbackPlanId, CancellationToken ct = default)
        => _db.Set<RollbackPlanEntity>()
            .FirstOrDefaultAsync(r => r.RollbackPlanId == rollbackPlanId, ct);

    private async Task<ChangeRequestEntity> RequireChangeAsync(Guid changeRequestId, CancellationToken ct)
        => await GetAsync(changeRequestId, ct)
           ?? throw new KeyNotFoundException($"Change request '{changeRequestId}' not found.");

    private string ReadTopology(DesiredStateManifestEntity dsm)
        => _engine.Deserialize(dsm.ManifestJson).Databases.Topology;
}
