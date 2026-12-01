using System.Text.Json;
using System.Text.Json.Nodes;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;
using UniversalOnboarding.Module.Models;

namespace UniversalOnboarding.Module.Services;

/// <summary>
/// Universal Onboarding Engine (§8) — one metadata-driven engine serving all
/// eight onboarding kinds and every entry channel. Drives the state machine,
/// template resolution (§10), capability/module resolution (§12–§13),
/// Blueprint generation (§23) and approval chains (§33).
/// </summary>
public class OnboardingService
{
    private static readonly JsonSerializerOptions JsonOpts = new(JsonSerializerDefaults.Web);

    private readonly OnboardingDbContext _db;
    private readonly OnboardingStateMachine _fsm;
    private readonly TemplateResolver _templates;
    private readonly CapabilityResolver _capabilities;
    private readonly PolicyEngine _policy;
    private readonly AuditFabric _audit;
    private readonly RegistryQueryService _registry;

    public OnboardingService(
        OnboardingDbContext db,
        OnboardingStateMachine fsm,
        TemplateResolver templates,
        CapabilityResolver capabilities,
        PolicyEngine policy,
        AuditFabric audit,
        RegistryQueryService registry)
    {
        _db = db; _fsm = fsm; _templates = templates; _capabilities = capabilities;
        _policy = policy; _audit = audit; _registry = registry;
    }

    public record InitiateRequest(
        string Kind, string? Subtype, string EntityName, string? Jurisdiction,
        string EntryChannel, string? TemplateKey, JsonObject? Payload,
        string? ParentOnboardingId, string? IdempotencyKey, string Actor);

    /// <summary>
    /// Initiate onboarding (§6): generates Application ID, Onboarding ID,
    /// Candidate Tenant ID, KoreID, Workflow ID, Correlation ID, Audit Correlation ID.
    /// Idempotent on IdempotencyKey.
    /// </summary>
    public async Task<OnboardingApplicationEntity> InitiateAsync(InitiateRequest req, CancellationToken ct = default)
    {
        var kind = (req.Kind ?? string.Empty).Trim().ToUpperInvariant();
        if (!Enum.TryParse<OnboardingKind>(kind, out _))
            throw new ArgumentException($"Unknown onboarding kind '{req.Kind}'.");

        if (!string.IsNullOrEmpty(req.IdempotencyKey))
        {
            var existing = await _db.Applications
                .FirstOrDefaultAsync(a => a.IdempotencyKey == req.IdempotencyKey, ct);
            if (existing is not null) return existing;
        }

        var correlationId = $"COR-{Guid.NewGuid():N}";
        var app = new OnboardingApplicationEntity
        {
            OnboardingId = $"OB-{Guid.NewGuid():N}",
            CandidateTenantId = $"TEN-{Guid.NewGuid():N}",
            KoreId = $"KID-{Guid.NewGuid():N}",
            WorkflowId = $"WF-{Guid.NewGuid():N}",
            CorrelationId = correlationId,
            Kind = kind,
            Subtype = req.Subtype ?? string.Empty,
            EntityName = req.EntityName,
            Jurisdiction = req.Jurisdiction ?? string.Empty,
            ParentOnboardingId = req.ParentOnboardingId,
            EntryChannel = req.EntryChannel,
            SelectedTemplateKey = req.TemplateKey,
            PayloadJson = req.Payload?.ToJsonString() ?? "{}",
            IdempotencyKey = req.IdempotencyKey,
            CreatedBy = req.Actor,
            Owner = req.Actor,
            State = "STARTED"
        };

        _db.Applications.Add(app);
        _db.StateEvents.Add(new OnboardingStateEventEntity
        {
            OnboardingId = app.OnboardingId, FromState = "DISCOVER", ToState = "STARTED",
            Reason = "initiated", Actor = req.Actor, CorrelationId = correlationId
        });
        await _audit.LogAsync("OnboardingStarted", req.Actor, correlationId,
            app.OnboardingId, app.CandidateTenantId, newState: "STARTED",
            detailJson: JsonSerializer.Serialize(new { kind, req.Subtype, req.EntryChannel }));
        await _db.SaveChangesAsync(ct);
        return app;
    }

    public Task<OnboardingApplicationEntity?> GetAsync(string onboardingId, CancellationToken ct = default)
        => _db.Applications.FirstOrDefaultAsync(
            a => a.OnboardingId == onboardingId || a.CandidateTenantId == onboardingId, ct);

    public async Task<OnboardingApplicationEntity> RequireAsync(string onboardingId, CancellationToken ct = default)
        => await GetAsync(onboardingId, ct)
           ?? throw new KeyNotFoundException($"Onboarding '{onboardingId}' not found.");

    public Task<List<OnboardingApplicationEntity>> ListAsync(
        string? kind = null, string? state = null, int take = 100, CancellationToken ct = default)
        => _db.Applications
            .Where(a => kind == null || a.Kind == kind.ToUpperInvariant())
            .Where(a => state == null || a.State == state.ToUpperInvariant())
            .OrderByDescending(a => a.CreatedAt).Take(Math.Clamp(take, 1, 500))
            .ToListAsync(ct);

    public async Task<OnboardingApplicationEntity> PatchAsync(
        string onboardingId, JsonObject patch, string actor, CancellationToken ct = default)
    {
        var app = await RequireAsync(onboardingId, ct);
        if (app.State is not ("STARTED" or "DRAFT" or "REMEDIATION"))
            throw new InvalidOperationException($"Cannot patch application in state {app.State}.");

        var payload = JsonNode.Parse(app.PayloadJson) as JsonObject ?? new JsonObject();
        foreach (var kv in patch) payload[kv.Key] = kv.Value?.DeepClone();
        app.PayloadJson = payload.ToJsonString();
        if (patch["templateKey"]?.GetValue<string>() is { } tk) app.SelectedTemplateKey = tk;
        if (patch["jurisdiction"]?.GetValue<string>() is { } j) app.Jurisdiction = j;
        app.UpdatedAt = DateTime.UtcNow;
        if (app.State == "STARTED")
            await TransitionAsync(app, "DRAFT", actor, "draft saved", ct);
        await _db.SaveChangesAsync(ct);
        return app;
    }

    /// <summary>Submit for verification (§9 DRAFT → SUBMITTED → VERIFYING).</summary>
    public async Task<OnboardingApplicationEntity> SubmitAsync(
        string onboardingId, string actor, CancellationToken ct = default)
    {
        var app = await RequireAsync(onboardingId, ct);
        if (app.State == "STARTED")
            await TransitionAsync(app, "DRAFT", actor, "auto-draft on submit", ct);
        await TransitionAsync(app, "SUBMITTED", actor, "submitted for verification", ct);
        app.SubmittedAt = DateTime.UtcNow;
        await TransitionAsync(app, "VERIFYING", actor, "verification pipeline started", ct);
        await _db.SaveChangesAsync(ct);
        return app;
    }

    /// <summary>
    /// Template selection + capability/module resolution (§10–§14).
    /// Resolves inheritance, maps capabilities to modules, runs template-phase
    /// policy, stores the resolution on the application.
    /// </summary>
    public async Task<(OnboardingApplicationEntity App, CapabilityResolver.ResolutionResult Resolution)>
        SelectTemplateAsync(string onboardingId, string templateKey, string actor, CancellationToken ct = default)
    {
        var app = await RequireAsync(onboardingId, ct);
        var template = await _registry.GetTemplateAsync(templateKey, ct)
            ?? throw new KeyNotFoundException($"Template '{templateKey}' not found.");
        if (template.Status is not ("CERTIFIED" or "PUBLISHED"))
            throw new InvalidOperationException($"Template '{templateKey}' status {template.Status} is not selectable.");

        var byKey = await _registry.TemplateMapAsync(ct);
        var resolved = _templates.Resolve(template, byKey);
        var caps = await _registry.CapabilityMapAsync(ct);
        var mods = await _registry.ModuleMapAsync(ct);

        var explicitModules = TemplateResolver.ParseObject(resolved.ModuleOverrides.ToJsonString())
            .Select(kv => kv.Key).Where(k => mods.ContainsKey(k)).ToList();
        var resolution = _capabilities.Resolve(resolved.Capabilities, caps, mods, explicitModules);
        if (!resolution.Ok)
            throw new InvalidOperationException(
                $"Module resolution failed: missing [{string.Join(", ", resolution.MissingModules)}] " +
                $"incompatible [{string.Join(", ", resolution.Incompatibilities)}]");

        // template-phase policy (§31)
        var outcome = await EvaluatePolicyAsync("template", PolicyContext(app, resolved.DatabaseTopology), ct);
        if (outcome.Blocking)
            throw new InvalidOperationException(
                $"Policy blocked template selection: {string.Join("; ", outcome.MatchedPolicies.Select(m => m.Reason))}");

        app.SelectedTemplateKey = templateKey;
        app.CapabilitiesJson = JsonSerializer.Serialize(resolved.Capabilities, JsonOpts);
        app.ModulesJson = JsonSerializer.Serialize(
            resolution.OrderedModules.Select(m => m.ModuleKey).ToList(), JsonOpts);
        app.UpdatedAt = DateTime.UtcNow;

        await _audit.LogAsync("TemplateSelected", actor, app.CorrelationId,
            app.OnboardingId, app.CandidateTenantId,
            detailJson: JsonSerializer.Serialize(new
            {
                templateKey, resolved.Capabilities,
                modules = resolution.OrderedModules.Select(m => m.ModuleKey),
                resolution.ImplicitDependencies, resolution.EnrichmentQueue
            }));
        await _audit.LogAsync("CapabilityResolved", actor, app.CorrelationId,
            app.OnboardingId, app.CandidateTenantId,
            detailJson: JsonSerializer.Serialize(new { resolved.Capabilities }));
        await _audit.LogAsync("ModulesResolved", actor, app.CorrelationId,
            app.OnboardingId, app.CandidateTenantId,
            detailJson: JsonSerializer.Serialize(new
            {
                modules = resolution.OrderedModules.Select(m => m.ModuleKey),
                resolution.ImplicitDependencies
            }));
        await _db.SaveChangesAsync(ct);
        return (app, resolution);
    }

    /// <summary>Recommendation engine for the discovery wizard (§14).</summary>
    public async Task<List<TemplateEntity>> RecommendTemplatesAsync(
        string kind, string? subtype, string? jurisdiction, CancellationToken ct = default)
        => _templates.Recommend(kind, subtype, jurisdiction,
            await _registry.ListTemplatesAsync(ct: ct));

    /// <summary>Blueprint — human-readable target architecture before DSM (§23).</summary>
    public async Task<OnboardingBlueprint> GenerateBlueprintAsync(
        string onboardingId, string actor, CancellationToken ct = default)
    {
        var app = await RequireAsync(onboardingId, ct);
        var templateKey = app.SelectedTemplateKey
            ?? throw new InvalidOperationException("No template selected — select a template first.");
        var template = await _registry.GetTemplateAsync(templateKey, ct)!;
        var resolved = _templates.Resolve(template!, await _registry.TemplateMapAsync(ct));
        var modules = TemplateResolver.ParseStringList(app.ModulesJson);

        var blueprint = new OnboardingBlueprint
        {
            OnboardingId = app.OnboardingId,
            Identity = new JsonObject
            {
                ["entityName"] = app.EntityName, ["kind"] = app.Kind, ["subtype"] = app.Subtype,
                ["jurisdiction"] = app.Jurisdiction, ["koreId"] = app.KoreId
            },
            Hierarchy = BuildHierarchy(app),
            Template = templateKey,
            Capabilities = TemplateResolver.ParseStringList(app.CapabilitiesJson),
            Modules = modules,
            MssqlArchitecture = new JsonObject
            {
                ["engine"] = "MSSQL",
                ["topology"] = resolved.DatabaseTopology,
                ["isolation"] = DsmEngine.TopologyToIsolation(resolved.DatabaseTopology),
                ["schemas"] = new JsonArray("onboarding", "registry", "policy", "dsm", "audit")
            },
            Infrastructure = new List<string> { "AKS", "Azure SQL", "Service Bus", "Event Grid", "Key Vault", "OpenTelemetry" },
            Integrations = new List<string> { "KoreID", "KoreCRM", "Kore Academy", "Sovereign Control Plane", "Service Bus" },
            Security = new List<string> { "Zero Trust", "mTLS 1.3", "LICK signature", "Key Vault", "RBAC", "least privilege" },
            Compliance = new List<string> { "KYC/KYB/KYV", "AML", "sanctions", "jurisdiction pack", "Master Audit" },
            Risk = new List<string> { $"risk_tier={app.RiskTier}", "segregation of duties", "dual approval" },
            Training = resolved.Training,
            ImplementationSequence = new List<string>
            {
                "credentials", "mssql", "eventing", "modules", "connectors",
                "policies", "observability", "validation", "osm", "activation"
            },
            ActivationCriteria = new List<string>
            {
                "dsm.approved", "preflight.pass", "training.complete", "drift.in_sync"
            }
        };

        app.BlueprintJson = JsonSerializer.Serialize(blueprint, JsonOpts);
        if (app.State == "APPROVED")
            await TransitionAsync(app, "BLUEPRINT_GENERATED", actor, "blueprint generated", ct);
        await _audit.LogAsync("BlueprintGenerated", actor, app.CorrelationId,
            app.OnboardingId, app.CandidateTenantId, detailJson: app.BlueprintJson);
        await _db.SaveChangesAsync(ct);
        return blueprint;
    }

    /// <summary>Move the case through review → awaiting approval → approved (§33).</summary>
    public async Task<OnboardingApplicationEntity> AdvanceReviewAsync(
        string onboardingId, string actor, CancellationToken ct = default)
    {
        var app = await RequireAsync(onboardingId, ct);
        if (app.State == "VERIFYING") await TransitionAsync(app, "UNDER_REVIEW", actor, "review started", ct);
        if (app.State == "UNDER_REVIEW") await TransitionAsync(app, "AWAITING_APPROVAL", actor, "awaiting approval chain", ct);
        await _db.SaveChangesAsync(ct);
        return app;
    }

    /// <summary>Record an approval stage decision; completes the chain → APPROVED.</summary>
    public async Task<OnboardingApplicationEntity> ApproveAsync(
        string onboardingId, string stage, string approver, string decision, string? reason, CancellationToken ct = default)
    {
        var app = await RequireAsync(onboardingId, ct);
        var record = new OnboardingApprovalEntity
        {
            OnboardingId = app.OnboardingId,
            Subject = "submission",
            Stage = stage,
            Approver = approver,
            Decision = decision.ToUpperInvariant(),
            Reason = reason ?? string.Empty,
            DecidedAt = DateTime.UtcNow
        };
        _db.Approvals.Add(record);

        if (record.Decision == "REJECTED")
        {
            await TransitionAsync(app, "REJECTED", approver, reason ?? "approval rejected", ct);
        }
        else if (app.State == "AWAITING_APPROVAL" || app.State == "UNDER_REVIEW" || app.State == "VERIFYING")
        {
            // Determine the required chain from the selected template; default single-stage.
            var required = await RequiredApprovalChainAsync(app, ct);
            var approvals = await _db.Approvals
                .Where(a => a.OnboardingId == app.OnboardingId && a.Subject == "submission")
                .ToListAsync(ct);
            // The record just staged above is not yet persisted — count it explicitly.
            approvals.Add(record);
            var approved = approvals.Where(a => a.Decision == "APPROVED").Select(a => a.Stage).ToHashSet();
            var allDone = required.All(r => approved.Contains(r)) || required.Count == 0;
            if (allDone)
            {
                if (app.State != "AWAITING_APPROVAL")
                    await TransitionAsync(app, "AWAITING_APPROVAL", approver, "approval chain reached", ct);
                await TransitionAsync(app, "APPROVED", approver, "approval chain satisfied", ct);
            }
            else if (app.State != "AWAITING_APPROVAL")
            {
                await AdvanceReviewAsync(onboardingId, approver, ct);
            }
        }
        await _db.SaveChangesAsync(ct);
        return app;
    }

    public async Task<OnboardingApplicationEntity> RejectAsync(
        string onboardingId, string actor, string reason, CancellationToken ct = default)
    {
        var app = await RequireAsync(onboardingId, ct);
        await TransitionAsync(app, "REJECTED", actor, reason, ct);
        await _db.SaveChangesAsync(ct);
        return app;
    }

    public async Task<List<OnboardingStateEventEntity>> HistoryAsync(string onboardingId, CancellationToken ct = default)
        => await _db.StateEvents.Where(e => e.OnboardingId == onboardingId)
            .OrderBy(e => e.TransitionedAt).ToListAsync(ct);

    internal async Task<OnboardingApplicationEntity> TransitionAsync(
        OnboardingApplicationEntity app, string to, string actor, string reason, CancellationToken ct)
    {
        var from = app.State;
        _fsm.Guard(from, to);
        app.State = to;
        app.UpdatedAt = DateTime.UtcNow;
        if (to == "ACTIVE") app.ActivatedAt = DateTime.UtcNow;
        _db.StateEvents.Add(new OnboardingStateEventEntity
        {
            OnboardingId = app.OnboardingId, FromState = from, ToState = to,
            Reason = reason, Actor = actor, CorrelationId = app.CorrelationId
        });
        await _audit.LogAsync($"State:{to}", actor, app.CorrelationId,
            app.OnboardingId, app.CandidateTenantId, previousState: from, newState: to,
            detailJson: JsonSerializer.Serialize(new { reason }));

        // Canonical lifecycle events (§51): activation milestones emit their
        // kind-specific events into the outbox via the audit hook.
        if (to == "READY_FOR_ACTIVATION")
            await _audit.LogAsync("ActivationApproved", actor, app.CorrelationId,
                app.OnboardingId, app.CandidateTenantId, newState: to,
                detailJson: JsonSerializer.Serialize(new { reason }));
        else if (to == "ACTIVE")
            await _audit.LogAsync(LifecycleEvents.ActivationForKind(app.Kind), actor, app.CorrelationId,
                app.OnboardingId, app.CandidateTenantId, previousState: from, newState: to,
                detailJson: JsonSerializer.Serialize(new { reason, kind = app.Kind }));
        return app;
    }

    internal async Task<List<string>> RequiredApprovalChainAsync(
        OnboardingApplicationEntity app, CancellationToken ct)
    {
        if (app.SelectedTemplateKey is null) return new List<string> { "final" };
        var template = await _registry.GetTemplateAsync(app.SelectedTemplateKey, ct);
        if (template is null) return new List<string> { "final" };
        var resolved = _templates.Resolve(template, await _registry.TemplateMapAsync(ct));
        return resolved.ApprovalChain.Count > 0 ? resolved.ApprovalChain : new List<string> { "final" };
    }

    internal async Task<PolicyOutcome> EvaluatePolicyAsync(
        string phase, Dictionary<string, JsonNode?> context, CancellationToken ct)
    {
        var policies = await _registry.ListPoliciesAsync(phase, ct);
        return _policy.Evaluate(policies, phase, context);
    }

    internal static Dictionary<string, JsonNode?> PolicyContext(
        OnboardingApplicationEntity app, string? topology = null)
    {
        var map = new Dictionary<string, JsonNode?>(StringComparer.OrdinalIgnoreCase)
        {
            ["kind"] = app.Kind,
            ["subtype"] = app.Subtype,
            ["jurisdiction"] = app.Jurisdiction,
            ["entryChannel"] = app.EntryChannel,
            ["riskTier"] = app.RiskTier,
            ["state"] = app.State
        };
        if (topology is not null) map["databases.topology"] = topology;
        return map;
    }

    private static JsonObject BuildHierarchy(OnboardingApplicationEntity app)
    {
        var hierarchy = new JsonObject { ["self"] = app.EntityName };
        if (app.ParentOnboardingId is not null)
            hierarchy["parentOnboardingId"] = app.ParentOnboardingId;
        return hierarchy;
    }
}
