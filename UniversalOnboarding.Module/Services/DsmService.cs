using System.Text.Json;
using System.Text.Json.Nodes;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;
using UniversalOnboarding.Module.Models;

namespace UniversalOnboarding.Module.Services;

/// <summary>
/// DSM lifecycle service — GENERATE → VALIDATE → APPROVE → PLAN → APPLY → VERIFY
/// (§5, §24–§27, §33–§35). Approved manifests are never mutated; changes
/// produce a new hash-chained version.
/// </summary>
public class DsmService
{
    private static readonly JsonSerializerOptions JsonOpts = new(JsonSerializerDefaults.Web);

    private readonly OnboardingDbContext _db;
    private readonly OnboardingService _onboarding;
    private readonly RegistryQueryService _registry;
    private readonly TemplateResolver _templates;
    private readonly CapabilityResolver _capabilities;
    private readonly DsmEngine _engine;
    private readonly DsmHasher _hasher;
    private readonly DsmStateMachine _fsm;
    private readonly DsmDiffEngine _diff;
    private readonly PolicyEngine _policy;
    private readonly ProvisioningPlanner _planner;
    private readonly PreflightEngine _preflight;
    private readonly AuditFabric _audit;

    public DsmService(
        OnboardingDbContext db, OnboardingService onboarding, RegistryQueryService registry,
        TemplateResolver templates, CapabilityResolver capabilities, DsmEngine engine,
        DsmHasher hasher, DsmStateMachine fsm, DsmDiffEngine diff, PolicyEngine policy,
        ProvisioningPlanner planner, PreflightEngine preflight, AuditFabric audit)
    {
        _db = db; _onboarding = onboarding; _registry = registry; _templates = templates;
        _capabilities = capabilities; _engine = engine; _hasher = hasher; _fsm = fsm;
        _diff = diff; _policy = policy; _planner = planner; _preflight = preflight; _audit = audit;
    }

    /// <summary>Generate a DSM for an approved application (APPROVED|BLUEPRINT_GENERATED → DSM_GENERATED).</summary>
    public async Task<DesiredStateManifestEntity> GenerateAsync(
        string onboardingId, string actor, CancellationToken ct = default)
    {
        var app = await _onboarding.RequireAsync(onboardingId, ct);
        if (app.State is not ("APPROVED" or "BLUEPRINT_GENERATED" or "DSM_GENERATED"))
            throw new InvalidOperationException(
                $"DSM generation requires state APPROVED/BLUEPRINT_GENERATED — current {app.State}. " +
                "The DSM path is mandatory; no direct provisioning is permitted.");
        var templateKey = app.SelectedTemplateKey
            ?? throw new InvalidOperationException("No template selected.");
        var template = await _registry.GetTemplateAsync(templateKey, ct)!;
        var resolved = _templates.Resolve(template!, await _registry.TemplateMapAsync(ct));
        var caps = await _registry.CapabilityMapAsync(ct);
        var mods = await _registry.ModuleMapAsync(ct);
        var resolution = _capabilities.Resolve(
            TemplateResolver.ParseStringList(app.CapabilitiesJson).Count > 0
                ? TemplateResolver.ParseStringList(app.CapabilitiesJson)
                : resolved.Capabilities,
            caps, mods);
        if (!resolution.Ok)
            throw new InvalidOperationException("Module resolution failed — see ModuleEnrichmentQueue.");

        var payload = JsonNode.Parse(app.PayloadJson) as JsonObject ?? new JsonObject();

        // Sovereign/central-bank workloads auto-remediate to dedicated MSSQL before
        // policy evaluation — the policy then verifies the outcome rather than blocking.
        if ((app.Subtype.Contains("central", StringComparison.OrdinalIgnoreCase)
             || app.Kind is "COUNTRY" or "KINGDOM" or "REGULATOR")
            && !DsmEngine.Dedicated(resolved.DatabaseTopology))
            resolved.DatabaseTopology = "dedicated";

        // dsm-phase policy gate (§31) — e.g. sovereign workloads require dedicated MSSQL.
        var ctx = OnboardingService.PolicyContext(app, resolved.DatabaseTopology);
        ctx["databases.topology"] = resolved.DatabaseTopology;
        ctx["capabilities"] = JsonSerializer.SerializeToNode(resolved.Capabilities);
        var outcome = await _onboarding.EvaluatePolicyAsync("dsm", ctx, ct);
        if (outcome.Decision == "DENY" || outcome.Decision == "REQUIRE_REMEDIATION")
            throw new InvalidOperationException(
                $"Policy blocked DSM generation: {string.Join("; ", outcome.MatchedPolicies.Select(m => m.Reason))}");

        var previous = await _db.DesiredStateManifests
            .Where(d => d.OnboardingId == app.OnboardingId)
            .OrderByDescending(d => d.Sequence).FirstOrDefaultAsync(ct);

        var training = new Dictionary<string, List<string>>();
        foreach (var kv in resolved.Training)
            training[kv.Key] = (kv.Value as JsonArray)?
                .Select(x => x?.GetValue<string>() ?? "").ToList() ?? new();

        var compose = new DsmComposeRequest
        {
            OnboardingId = app.OnboardingId,
            TenantId = app.CandidateTenantId,
            KoreId = app.KoreId,
            CorrelationId = app.CorrelationId,
            TemplateKey = templateKey,
            TemplateVersion = template!.Version,
            Jurisdiction = app.Jurisdiction,
            DatabaseTopology = resolved.DatabaseTopology,
            Identity = payload["identity"] as JsonObject ?? new JsonObject { ["entityName"] = app.EntityName },
            Hierarchy = payload["hierarchy"] as JsonObject ?? new JsonObject(),
            TemplateDefinition = resolved.Definition,
            ModuleOverrides = resolved.ModuleOverrides,
            Training = training,
            ApprovalChain = resolved.ApprovalChain,
            Capabilities = resolved.Capabilities,
            OrderedModules = resolution.OrderedModules,
            Version = previous is null ? "1.0" : DsmEngine.NextVersion(previous.Version, major: false),
            PreviousHash = previous?.Hash ?? string.Empty,
            CapabilityForModule = moduleKey =>
            {
                foreach (var cap in caps.Values)
                    if (TemplateResolver.ParseStringList(cap.ModuleKeysJson).Contains(moduleKey))
                        return cap.CapabilityKey;
                return string.Empty;
            }
        };

        var manifest = _engine.Compose(compose);
        var entity = new DesiredStateManifestEntity
        {
            ManifestId = manifest.Metadata.ManifestId,
            OnboardingId = app.OnboardingId,
            TenantId = app.CandidateTenantId,
            KoreId = app.KoreId,
            CorrelationId = app.CorrelationId,
            TemplateKey = templateKey,
            TemplateVersion = template.Version,
            Jurisdiction = app.Jurisdiction,
            Version = manifest.Metadata.Version,
            Sequence = (previous?.Sequence ?? 0) + 1,
            State = "GENERATED",
            ManifestJson = _engine.Serialize(manifest),
            Hash = manifest.Metadata.Hash,
            PreviousHash = manifest.Metadata.PreviousHash,
            SupersedesDsmId = previous?.DsmId,
            RequestedBy = actor
        };
        _db.DesiredStateManifests.Add(entity);
        if (previous is not null && previous.State == "ACTIVE")
            await TransitionDsmAsync(previous, "SUPERSEDED", actor, "new DSM version generated", ct);

        app.CurrentDsmId = entity.DsmId;
        if (app.State == "APPROVED")
            await _onboarding.TransitionAsync(app, "BLUEPRINT_GENERATED", actor, "pre-DSM blueprint recorded", ct);
        if (app.State == "BLUEPRINT_GENERATED")
            await _onboarding.TransitionAsync(app, "DSM_GENERATED", actor, "DSM composed", ct);

        await _audit.LogAsync("DSMGenerated", actor, app.CorrelationId, app.OnboardingId,
            app.CandidateTenantId, dsmId: entity.DsmId, dsmVersion: entity.Version, dsmHash: entity.Hash);
        await _db.SaveChangesAsync(ct);
        return entity;
    }

    /// <summary>Validate — structural, contractual (MSSQL-only), policy + module completeness.</summary>
    public async Task<(DesiredStateManifestEntity Entity, List<string> Errors)> ValidateAsync(
        Guid dsmId, string actor, CancellationToken ct = default)
    {
        var entity = await RequireDsmAsync(dsmId, ct);
        var manifest = _engine.Deserialize(entity.ManifestJson);
        var errors = _engine.Validate(manifest);

        if (errors.Count == 0)
        {
            await TransitionDsmAsync(entity, "VALIDATED", actor, "validation passed", ct);
            await TransitionDsmAsync(entity, "PENDING_APPROVAL", actor, "awaiting approval chain", ct);
            var app = await _onboarding.RequireAsync(entity.OnboardingId, ct);
            if (app.State == "DSM_GENERATED")
                await _onboarding.TransitionAsync(app, "DSM_VALIDATED", actor, "DSM validated", ct);
            await _audit.LogAsync("DSMValidated", actor, entity.CorrelationId,
                entity.OnboardingId, entity.TenantId, dsmId: entity.DsmId,
                dsmVersion: entity.Version, dsmHash: entity.Hash);
            // Seed the required approval stages from the manifest approvals section.
            var order = 0;
            foreach (var stage in manifest.Approvals.Select(a => a.Name).DefaultIfEmpty("final"))
                _db.DsmApprovals.Add(new DsmApprovalEntity
                {
                    DsmId = entity.DsmId, Stage = stage, StageOrder = order++
                });
        }
        else
        {
            await TransitionDsmAsync(entity, "FAILED", actor, $"validation failed: {errors.Count} error(s)", ct);
        }
        await _db.SaveChangesAsync(ct);
        return (entity, errors);
    }

    /// <summary>Record one stage of the DSM approval chain (§33); completes → APPROVED.</summary>
    public async Task<DesiredStateManifestEntity> ApproveAsync(
        Guid dsmId, string stage, string approver, string decision, string? reason, string? signature, CancellationToken ct = default)
    {
        var entity = await RequireDsmAsync(dsmId, ct);
        if (entity.State != "PENDING_APPROVAL" && entity.State != "VALIDATED")
            throw new InvalidOperationException($"DSM state {entity.State} is not awaiting approval.");

        var record = await _db.DsmApprovals
            .FirstOrDefaultAsync(a => a.DsmId == dsmId && a.Stage == stage && a.Decision == "PENDING", ct);
        if (record is null)
            _db.DsmApprovals.Add(record = new DsmApprovalEntity { DsmId = dsmId, Stage = stage });
        record.Approver = approver;
        record.Decision = decision.ToUpperInvariant();
        record.Reason = reason ?? string.Empty;
        record.Signature = signature ?? string.Empty;
        record.DecidedAt = DateTime.UtcNow;

        if (record.Decision == "REJECTED")
        {
            await TransitionDsmAsync(entity, "FAILED", approver, $"approval rejected: {reason}", ct);
        }
        else
        {
            var pending = await _db.DsmApprovals
                .AnyAsync(a => a.DsmId == dsmId && a.Decision == "PENDING" && a.Id != record.Id, ct);
            if (!pending)
            {
                await TransitionDsmAsync(entity, "APPROVED", approver, "approval chain satisfied", ct);
                entity.ApprovedBy = approver;
                entity.ApprovedAt = DateTime.UtcNow;
                entity.Signature = signature ?? string.Empty;
                var manifest = _engine.Deserialize(entity.ManifestJson);
                manifest.Metadata.ApprovedAt = entity.ApprovedAt.Value.ToString("O");
                entity.ManifestJson = _engine.Serialize(manifest);
                var app = await _onboarding.RequireAsync(entity.OnboardingId, ct);
                if (app.State == "DSM_VALIDATED")
                    await _onboarding.TransitionAsync(app, "DSM_APPROVED", approver, "DSM approved", ct);
                await _audit.LogAsync("DSMApproved", approver, entity.CorrelationId,
                    entity.OnboardingId, entity.TenantId, dsmId: entity.DsmId,
                    dsmVersion: entity.Version, dsmHash: entity.Hash);
            }
        }
        await _db.SaveChangesAsync(ct);
        return entity;
    }

    /// <summary>PLAN before APPLY (§34) — requires APPROVED DSM; pre-flight (§35) runs inline.</summary>
    public async Task<ProvisioningPlanEntity> PlanAsync(
        Guid dsmId, string actor, PreflightEngine.PreflightOptions? options = null, CancellationToken ct = default)
    {
        var entity = await RequireDsmAsync(dsmId, ct);
        if (entity.State != "APPROVED")
            throw new InvalidOperationException(
                $"Planning requires APPROVED DSM — current {entity.State}. PLAN → APPROVE → APPLY → VERIFY.");

        var manifest = _engine.Deserialize(entity.ManifestJson);
        var plan = _planner.Plan(manifest);
        var preflight = _preflight.Run(manifest, options ?? new PreflightEngine.PreflightOptions());

        var planEntity = new ProvisioningPlanEntity
        {
            DsmId = entity.DsmId,
            OnboardingId = entity.OnboardingId,
            PlanJson = JsonSerializer.Serialize(plan, JsonOpts),
            Hash = _hasher.HashJson(JsonSerializer.Serialize(plan, JsonOpts)),
            PreflightJson = JsonSerializer.Serialize(preflight, JsonOpts),
            State = "PLANNED",
            CostClass = plan.CostClass,
            CapacityClass = plan.CapacityClass
        };
        _db.ProvisioningPlans.Add(planEntity);
        await TransitionDsmAsync(entity, "PLANNED", actor, "provisioning plan generated", ct);

        var app = await _onboarding.RequireAsync(entity.OnboardingId, ct);
        if (app.State == "DSM_APPROVED")
            await _onboarding.TransitionAsync(app, "PLANNING", actor, "planning complete", ct);

        await _audit.LogAsync("ProvisioningPlanned", actor, entity.CorrelationId,
            entity.OnboardingId, entity.TenantId, dsmId: entity.DsmId,
            dsmVersion: entity.Version, dsmHash: entity.Hash,
            detailJson: JsonSerializer.Serialize(new
            {
                plan.ExpectedDowntimeMinutes, plan.CostClass,
                preflight.CriticalFailures, preflight.Passed
            }));
        await _db.SaveChangesAsync(ct);
        return planEntity;
    }

    /// <summary>
    /// APPLY — Sovereign Control Plane handoff (§36). This service does NOT
    /// provision infrastructure; it validates gates (approved plan + passing
    /// pre-flight), marks the plan APPLYING and emits the auditable handoff
    /// record the control plane consumes.
    /// </summary>
    public async Task<ProvisioningPlanEntity> ApplyAsync(
        Guid planId, string actor, CancellationToken ct = default)
    {
        var plan = await _db.ProvisioningPlans.FirstOrDefaultAsync(p => p.PlanId == planId, ct)
            ?? throw new KeyNotFoundException($"Plan '{planId}' not found.");
        if (plan.State != "PLANNED" && plan.State != "APPROVED")
            throw new InvalidOperationException($"Plan state {plan.State} cannot be applied.");

        var preflight = JsonSerializer.Deserialize<PreflightEngine.PreflightResult>(
            plan.PreflightJson ?? "{}", JsonOpts);
        if (preflight is not null && !preflight.Passed)
            throw new InvalidOperationException(
                $"Pre-flight has {preflight.CriticalFailures} critical failure(s) — apply is blocked.");

        var dsm = await RequireDsmAsync(plan.DsmId, ct);
        if (dsm.State != "PLANNED" && dsm.State != "APPLYING")
            throw new InvalidOperationException($"DSM state {dsm.State} cannot be applied.");

        plan.State = "APPLYING";
        await TransitionDsmAsync(dsm, "APPLYING", actor, "control plane apply initiated", ct);
        var app = await _onboarding.RequireAsync(plan.OnboardingId, ct);
        if (app.State == "PLANNING")
            await _onboarding.TransitionAsync(app, "PROVISIONING", actor, "provisioning started", ct);

        await _audit.LogAsync("ProvisioningStarted", actor, dsm.CorrelationId,
            plan.OnboardingId, dsm.TenantId, dsmId: dsm.DsmId,
            dsmVersion: dsm.Version, dsmHash: dsm.Hash,
            detailJson: JsonSerializer.Serialize(new { handoff = "sovereign_control_plane" }));
        await _db.SaveChangesAsync(ct);
        return plan;
    }

    /// <summary>Control-plane callback: mark plan applied → DSM APPLIED → VERIFIED after OSM reconciles.</summary>
    public async Task<ProvisioningPlanEntity> CompleteApplyAsync(
        Guid planId, string actor, CancellationToken ct = default)
    {
        var plan = await _db.ProvisioningPlans.FirstOrDefaultAsync(p => p.PlanId == planId, ct)
            ?? throw new KeyNotFoundException($"Plan '{planId}' not found.");
        if (plan.State != "APPLYING")
            throw new InvalidOperationException($"Plan state {plan.State} — expected APPLYING.");
        var dsm = await RequireDsmAsync(plan.DsmId, ct);

        plan.State = "APPLIED";
        plan.AppliedAt = DateTime.UtcNow;
        await TransitionDsmAsync(dsm, "APPLIED", actor, "control plane reported applied", ct);
        await _db.SaveChangesAsync(ct);
        return plan;
    }

    /// <summary>DSM vNext — change management (§40): derive new version from a base DSM + patch.</summary>
    public async Task<DesiredStateManifestEntity> NewVersionAsync(
        Guid baseDsmId, JsonObject patch, string actor, string changeTicket, string reason,
        bool major, CancellationToken ct = default)
    {
        var baseDsm = await RequireDsmAsync(baseDsmId, ct);
        if (baseDsm.State is "SUPERSEDED" or "ARCHIVED" or "FAILED" or "ROLLED_BACK")
            throw new InvalidOperationException(
                $"Cannot derive vNext from DSM in terminal state {baseDsm.State}.");

        var manifest = _engine.Deserialize(baseDsm.ManifestJson);
        var node = JsonSerializer.SerializeToNode(manifest, JsonOpts)!;
        MergePatch(node, patch);

        // Re-version + re-hash; lineage preserved via previousHash (§26).
        var derived = _engine.Deserialize(node.ToJsonString());
        derived.Metadata.Version = DsmEngine.NextVersion(baseDsm.Version, major);
        derived.Metadata.ManifestId = $"DSM-{Guid.NewGuid():N}";
        derived.Metadata.CreatedAt = DateTime.UtcNow.ToString("O");
        derived.Metadata.ApprovedAt = null;
        derived.Metadata.PreviousHash = baseDsm.Hash;
        derived.Metadata.Hash = _hasher.HashManifest(JsonSerializer.SerializeToNode(derived, JsonOpts)!);

        var errors = _engine.Validate(derived);
        if (errors.Count > 0)
            throw new InvalidOperationException($"Derived DSM invalid: {string.Join("; ", errors)}");

        var entity = new DesiredStateManifestEntity
        {
            ManifestId = derived.Metadata.ManifestId,
            OnboardingId = baseDsm.OnboardingId,
            TenantId = baseDsm.TenantId,
            KoreId = baseDsm.KoreId,
            CorrelationId = baseDsm.CorrelationId,
            TemplateKey = baseDsm.TemplateKey,
            TemplateVersion = baseDsm.TemplateVersion,
            Jurisdiction = baseDsm.Jurisdiction,
            Version = derived.Metadata.Version,
            Sequence = baseDsm.Sequence + 1,
            State = "GENERATED",
            ManifestJson = _engine.Serialize(derived),
            Hash = derived.Metadata.Hash,
            PreviousHash = baseDsm.Hash,
            SupersedesDsmId = baseDsm.DsmId,
            RequestedBy = actor,
            ChangeTicket = changeTicket,
            ChangeReason = reason
        };
        _db.DesiredStateManifests.Add(entity);
        await _audit.LogAsync("DSMVersionCreated", actor, baseDsm.CorrelationId,
            baseDsm.OnboardingId, baseDsm.TenantId, dsmId: entity.DsmId,
            dsmVersion: entity.Version, dsmHash: entity.Hash,
            detailJson: JsonSerializer.Serialize(new { changeTicket, reason, major }));
        await _db.SaveChangesAsync(ct);
        return entity;
    }

    /// <summary>Diff two DSM versions (§27).</summary>
    public async Task<List<DsmDiffEntry>> DiffAsync(
        Guid fromDsmId, Guid toDsmId, CancellationToken ct = default)
    {
        var from = await RequireDsmAsync(fromDsmId, ct);
        var to = await RequireDsmAsync(toDsmId, ct);
        var before = JsonNode.Parse(from.ManifestJson)!;
        var after = JsonNode.Parse(to.ManifestJson)!;
        return _diff.Diff(before, after);
    }

    public Task<DesiredStateManifestEntity?> GetDsmAsync(Guid dsmId, CancellationToken ct = default)
        => _db.DesiredStateManifests.FirstOrDefaultAsync(d => d.DsmId == dsmId, ct);

    public async Task<DesiredStateManifestEntity> RequireDsmAsync(Guid dsmId, CancellationToken ct = default)
        => await GetDsmAsync(dsmId, ct)
           ?? throw new KeyNotFoundException($"DSM '{dsmId}' not found.");

    public Task<List<DesiredStateManifestEntity>> HistoryAsync(string onboardingId, CancellationToken ct = default)
        => _db.DesiredStateManifests
            .Where(d => d.OnboardingId == onboardingId || d.TenantId == onboardingId)
            .OrderByDescending(d => d.Sequence).ToListAsync(ct);

    public Task<DesiredStateManifestEntity?> CurrentAsync(string onboardingId, CancellationToken ct = default)
        => _db.DesiredStateManifests
            .Where(d => d.OnboardingId == onboardingId || d.TenantId == onboardingId)
            .OrderByDescending(d => d.Sequence).FirstOrDefaultAsync(ct);

    internal async Task TransitionDsmAsync(
        DesiredStateManifestEntity entity, string to, string actor, string reason, CancellationToken ct)
    {
        var from = entity.State;
        _fsm.Guard(from, to);
        entity.State = to;
        await _audit.LogAsync($"Dsm:{to}", actor, entity.CorrelationId,
            entity.OnboardingId, entity.TenantId, previousState: from, newState: to,
            dsmId: entity.DsmId, dsmVersion: entity.Version, dsmHash: entity.Hash,
            detailJson: JsonSerializer.Serialize(new { reason }));
    }

    private static void MergePatch(JsonNode node, JsonObject patch)
    {
        if (node is not JsonObject target) return;
        foreach (var kv in patch)
        {
            if (kv.Value is JsonObject srcObj && target[kv.Key] is JsonObject dstObj)
                MergePatch(dstObj, srcObj);
            else
                target[kv.Key] = kv.Value?.DeepClone();
        }
    }
}
