using System.Text.Json;
using System.Text.Json.Nodes;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Services;

/// <summary>
/// Safe Decommissioning service (§44). Drives the governed offboard pipeline:
/// REQUEST OFFBOARD → IMPACT ANALYSIS → RETENTION CHECK → REGULATORY CHECK →
/// MSSQL BACKUP → APPROVAL → REVOKE ACCESS → DEACTIVATE → ARCHIVE → DECOMMISSION.
/// Every stage is evidence-backed (impact graph, retention verdict, regulatory
/// verdict, backup reference) and audit-fabric logged under the application's
/// correlation id. Fails closed: missing jurisdiction packs, missing backup
/// evidence, or blocking policies halt the pipeline.
/// </summary>
public class DecommissioningService : IScopedService
{
    private static readonly JsonSerializerOptions JsonOpts = new(JsonSerializerDefaults.Web);

    private readonly OnboardingDbContext _db;
    private readonly OnboardingService _onboarding;
    private readonly DsmService _dsm;
    private readonly RegistryQueryService _registry;
    private readonly DsmEngine _engine;
    private readonly ResourceGraphBuilder _graph;
    private readonly DecommissioningStateMachine _fsm;
    private readonly DsmStateMachine _dsmFsm;
    private readonly OnboardingStateMachine _appFsm;
    private readonly AuditFabric _audit;

    public DecommissioningService(
        OnboardingDbContext db,
        OnboardingService onboarding,
        DsmService dsm,
        RegistryQueryService registry,
        DsmEngine engine,
        ResourceGraphBuilder graph,
        DecommissioningStateMachine fsm,
        DsmStateMachine dsmFsm,
        OnboardingStateMachine appFsm,
        AuditFabric audit)
    {
        _db = db; _onboarding = onboarding; _dsm = dsm; _registry = registry;
        _engine = engine; _graph = graph; _fsm = fsm; _dsmFsm = dsmFsm;
        _appFsm = appFsm; _audit = audit;
    }

    /// <summary>
    /// REQUEST OFFBOARD (§44 step 1) + IMPACT ANALYSIS (step 2, runs inline).
    /// Reads the latest DSM, deserializes it and builds the resource-graph impact
    /// summary (modules / services / MSSQL databases / connectors / counts).
    /// Idempotent on an open case for the same onboarding.
    /// </summary>
    public async Task<DecommissioningCaseEntity> RequestAsync(
        string onboardingId, string reason, string actor, string? backupRef = null,
        CancellationToken ct = default)
    {
        var app = await _onboarding.RequireAsync(onboardingId, ct);

        var open = await _db.DecommissioningCases
            .Where(c => c.OnboardingId == app.OnboardingId
                        && c.State != "DECOMMISSIONED" && c.State != "REJECTED")
            .OrderByDescending(c => c.CreatedAt)
            .FirstOrDefaultAsync(ct);
        if (open is not null) return open;

        var @case = new DecommissioningCaseEntity
        {
            OnboardingId = app.OnboardingId,
            TenantId = app.CandidateTenantId,
            Reason = reason,
            RequestedBy = actor,
            BackupRef = backupRef ?? string.Empty,
            State = "REQUESTED"
        };
        _db.DecommissioningCases.Add(@case);
        await _audit.LogAsync("DecommissionRequested", actor, app.CorrelationId,
            app.OnboardingId, app.CandidateTenantId, entityRef: @case.CaseId.ToString(),
            newState: "REQUESTED",
            detailJson: JsonSerializer.Serialize(new { reason }));

        // Step 2 — resource-graph impact analysis against the current DSM (§30).
        @case.ImpactJson = await BuildImpactJsonAsync(app, ct);
        await TransitionAsync(@case, "IMPACT_ANALYSIS", actor,
            "resource-graph impact analysis complete", app.CorrelationId, ct);

        await _db.SaveChangesAsync(ct);
        return @case;
    }

    /// <summary>
    /// Drive the next pipeline stage (§44 steps 3–5):
    /// IMPACT_ANALYSIS → RETENTION_CHECK → REGULATORY_CHECK → BACKUP_COMPLETE →
    /// AWAITING_APPROVAL. The backup stage requires evidence — a caller-supplied
    /// backupRef or one pre-registered on the case — and is blocked without it.
    /// </summary>
    public async Task<DecommissioningCaseEntity> AdvanceAsync(
        Guid caseId, string actor, string? backupRef = null, CancellationToken ct = default)
    {
        var @case = await RequireAsync(caseId, ct);
        var app = await _onboarding.RequireAsync(@case.OnboardingId, ct);

        switch (@case.State)
        {
            case "IMPACT_ANALYSIS":
                // Step 3 — retention check against the jurisdiction pack.
                @case.RetentionJson = await BuildRetentionJsonAsync(app, ct);
                await TransitionAsync(@case, "RETENTION_CHECK", actor,
                    "retention verdict recorded", app.CorrelationId, ct);
                break;

            case "RETENTION_CHECK":
                // Step 4 — regulatory check (pack + offboard-phase policies). Fail closed.
                @case.RegulatoryJson = await BuildRegulatoryJsonAsync(app, @case.CaseId, actor, ct);
                await TransitionAsync(@case, "REGULATORY_CHECK", actor,
                    "regulatory verdict recorded", app.CorrelationId, ct);
                break;

            case "REGULATORY_CHECK":
                // Step 5 — MSSQL backup / PITR evidence gate.
                var evidence = backupRef ?? @case.BackupRef;
                if (string.IsNullOrWhiteSpace(evidence))
                    throw new InvalidOperationException(
                        "MSSQL backup evidence required — supply a backupRef " +
                        "(backup URI / PITR restore-point reference) before advancing.");
                @case.BackupRef = evidence;
                await TransitionAsync(@case, "BACKUP_COMPLETE", actor,
                    $"backup evidence registered: {evidence}", app.CorrelationId, ct);
                break;

            case "BACKUP_COMPLETE":
                await TransitionAsync(@case, "AWAITING_APPROVAL", actor,
                    "evidence complete — awaiting offboard approval", app.CorrelationId, ct);
                break;

            default:
                throw new InvalidOperationException(
                    $"Decommissioning case in state {@case.State} cannot advance.");
        }

        await _db.SaveChangesAsync(ct);
        return @case;
    }

    /// <summary>
    /// APPROVAL → REVOKE ACCESS → DEACTIVATE → ARCHIVE → DECOMMISSION
    /// (§44 steps 6–10), or REJECTED. On APPROVED the teardown runs
    /// automatically and synchronously: the revoke list (DSM credentials +
    /// roles) is emitted to the audit fabric, the application is terminated and
    /// archived through the onboarding FSM, and the governing DSM is archived
    /// through the DSM FSM — legal transitions only.
    /// </summary>
    public async Task<DecommissioningCaseEntity> ApproveAsync(
        Guid caseId, string approver, string decision, string? reason,
        CancellationToken ct = default)
    {
        var @case = await RequireAsync(caseId, ct);
        var app = await _onboarding.RequireAsync(@case.OnboardingId, ct);
        decision = decision.Trim().ToUpperInvariant();
        if (decision is not ("APPROVED" or "REJECTED"))
            throw new ArgumentException($"Decision '{decision}' must be APPROVED or REJECTED.");

        _db.Approvals.Add(new OnboardingApprovalEntity
        {
            OnboardingId = @case.OnboardingId,
            Subject = "offboard",
            SubjectRef = @case.CaseId.ToString(),
            Stage = "final",
            Approver = approver,
            Decision = decision,
            Reason = reason ?? string.Empty,
            DecidedAt = DateTime.UtcNow
        });

        if (decision == "REJECTED")
        {
            @case.DecidedBy = approver;
            @case.DecidedAt = DateTime.UtcNow;
            await TransitionAsync(@case, "REJECTED", approver,
                reason ?? "offboard rejected", app.CorrelationId, ct);
            await _db.SaveChangesAsync(ct);
            return @case;
        }

        @case.DecidedBy = approver;
        @case.DecidedAt = DateTime.UtcNow;
        await TransitionAsync(@case, "APPROVED", approver,
            reason ?? "offboard approved", app.CorrelationId, ct);

        var dsmEntity = await _dsm.CurrentAsync(@case.OnboardingId, ct);

        // Step 7 — REVOKE ACCESS: emit the revoke list derived from the DSM.
        await TransitionAsync(@case, "REVOKING", approver,
            "revoking access — credentials, roles, connectors", app.CorrelationId, ct);
        var revokeList = BuildRevokeList(dsmEntity);
        await _audit.LogAsync("DecommissionAccessRevoked", approver, app.CorrelationId,
            app.OnboardingId, app.CandidateTenantId, entityRef: @case.CaseId.ToString(),
            dsmId: dsmEntity?.DsmId, detailJson: revokeList);

        // Step 8 — DEACTIVATE: application → TERMINATED, DSM → archived/superseded.
        await TerminateApplicationAsync(app, approver, @case.CaseId, ct);
        if (dsmEntity is not null)
            await ArchiveDsmAsync(dsmEntity, approver, ct);
        await TransitionAsync(@case, "DEACTIVATED", approver,
            "application terminated; access revoked", app.CorrelationId, ct);

        // Step 9 — ARCHIVE: application TERMINATED → ARCHIVED.
        await ArchiveApplicationAsync(app, approver, @case.CaseId, ct);
        await TransitionAsync(@case, "ARCHIVED", approver,
            "application archived", app.CorrelationId, ct);

        // Step 10 — DECOMMISSION.
        @case.CompletedAt = DateTime.UtcNow;
        await TransitionAsync(@case, "DECOMMISSIONED", approver,
            "decommission complete — backup ref " +
            (string.IsNullOrEmpty(@case.BackupRef) ? "n/a" : @case.BackupRef),
            app.CorrelationId, ct);

        await _db.SaveChangesAsync(ct);
        return @case;
    }

    public Task<DecommissioningCaseEntity?> GetAsync(Guid caseId, CancellationToken ct = default)
        => _db.DecommissioningCases.FirstOrDefaultAsync(c => c.CaseId == caseId, ct);

    public async Task<DecommissioningCaseEntity> RequireAsync(Guid caseId, CancellationToken ct = default)
        => await GetAsync(caseId, ct)
           ?? throw new KeyNotFoundException($"Decommissioning case '{caseId}' not found.");

    public Task<List<DecommissioningCaseEntity>> ListAsync(
        string? onboardingId = null, string? state = null, int take = 100, CancellationToken ct = default)
        => _db.DecommissioningCases
            .Where(c => onboardingId == null || c.OnboardingId == onboardingId || c.TenantId == onboardingId)
            .Where(c => state == null || c.State == state.ToUpperInvariant())
            .OrderByDescending(c => c.CreatedAt).Take(Math.Clamp(take, 1, 500))
            .ToListAsync(ct);

    // ---------- stage implementations ----------

    /// <summary>§44 step 2 — impact summary from the resource graph of the current DSM.</summary>
    private async Task<string> BuildImpactJsonAsync(
        OnboardingApplicationEntity app, CancellationToken ct)
    {
        var dsmEntity = await _dsm.CurrentAsync(app.OnboardingId, ct);
        if (dsmEntity is null)
            return JsonSerializer.Serialize(new
            {
                hasDsm = false,
                note = "no DSM for this onboarding — nothing provisioned to retire",
                counts = new { modules = 0, services = 0, mssqlDatabases = 0, connectors = 0 }
            }, JsonOpts);

        var manifest = _engine.Deserialize(dsmEntity.ManifestJson);
        var graph = _graph.Build(manifest);
        var nodes = graph["nodes"] as JsonArray ?? new JsonArray();
        var edges = graph["edges"] as JsonArray ?? new JsonArray();
        var byType = nodes.OfType<JsonObject>()
            .GroupBy(n => n["type"]?.GetValue<string>() ?? "unknown")
            .ToDictionary(g => g.Key, g => g.Count());

        var impact = new JsonObject
        {
            ["hasDsm"] = true,
            ["dsmId"] = dsmEntity.DsmId.ToString(),
            ["manifestId"] = dsmEntity.ManifestId,
            ["dsmVersion"] = dsmEntity.Version,
            ["dsmState"] = dsmEntity.State,
            ["generatedAt"] = DateTime.UtcNow.ToString("O"),
            ["counts"] = new JsonObject
            {
                ["modules"] = manifest.Modules.Count,
                ["services"] = manifest.Services.Count,
                ["mssqlDatabases"] = manifest.Databases.Resources.Count,
                ["connectors"] = manifest.Connectors.Count,
                ["identities"] = manifest.Credentials.Count,
                ["roles"] = manifest.Roles.Count,
                ["apis"] = manifest.Apis.Count,
                ["serviceBusResources"] = manifest.Eventing.ServiceBus.Count,
                ["policies"] = manifest.Policies.Count,
                ["graphNodes"] = nodes.Count,
                ["graphEdges"] = edges.Count
            },
            ["graphNodeTypes"] = JsonSerializer.SerializeToNode(byType, JsonOpts),
            ["modules"] = new JsonArray(manifest.Modules
                .Select(m => (JsonNode?)JsonValue.Create(m.ModuleKey)).ToArray()),
            ["databases"] = new JsonArray(manifest.Databases.Resources
                .Select(r => (JsonNode?)JsonValue.Create(r.Name)).ToArray()),
            ["connectors"] = new JsonArray(manifest.Connectors
                .Select(c => (JsonNode?)JsonValue.Create(c.Name)).ToArray()),
            ["credentials"] = new JsonArray(manifest.Credentials
                .Select(c => (JsonNode?)JsonValue.Create(c.Name)).ToArray())
        };
        return impact.ToJsonString();
    }

    /// <summary>
    /// §44 step 3 — retention check: jurisdiction pack retention years vs
    /// application age. Verdict is recorded for the archive stage; decommission
    /// archives (never deletes), so an unmet window yields ARCHIVE_AND_RETAIN,
    /// not destruction. Missing pack → fail closed.
    /// </summary>
    private async Task<string> BuildRetentionJsonAsync(
        OnboardingApplicationEntity app, CancellationToken ct)
    {
        var pack = await JurisdictionPackOrFallbackAsync(app.Jurisdiction, ct);

        int requiredYears = 0;
        try
        {
            var node = JsonNode.Parse(pack.RetentionJson) as JsonObject;
            requiredYears = node?["years"]?.GetValue<int>() ?? 0;
        }
        catch (JsonException) { /* malformed pack data → requiredYears stays 0 */ }

        var ageYears = (DateTime.UtcNow - app.CreatedAt).TotalDays / 365.25;
        var retentionMet = ageYears >= requiredYears;
        var retention = new JsonObject
        {
            ["jurisdictionKey"] = pack.JurisdictionKey,
            ["packVersion"] = pack.Version,
            ["requiredYears"] = requiredYears,
            ["applicationAgeYears"] = Math.Round(ageYears, 2),
            ["applicationCreatedAt"] = app.CreatedAt.ToString("O"),
            ["retainUntil"] = app.CreatedAt.AddYears(requiredYears).ToString("O"),
            ["verdict"] = retentionMet ? "RETENTION_MET" : "ARCHIVE_AND_RETAIN",
            ["note"] = retentionMet
                ? "data age satisfies jurisdiction retention window"
                : "data younger than retention window — archive and backup MUST be retained until retainUntil"
        };
        return retention.ToJsonString();
    }

    /// <summary>
    /// §44 step 4 — regulatory check: jurisdiction pack evidence + offboard-phase
    /// policy evaluation. Fails closed when the pack is missing or policy blocks.
    /// </summary>
    private async Task<string> BuildRegulatoryJsonAsync(
        OnboardingApplicationEntity app, Guid caseId, string actor, CancellationToken ct)
    {
        var pack = await JurisdictionPackOrFallbackAsync(app.Jurisdiction, ct);

        var ctx = OnboardingService.PolicyContext(app);
        ctx["case"] = "offboard";
        var outcome = await _onboarding.EvaluatePolicyAsync("offboard", ctx, ct);

        var regulatory = new JsonObject
        {
            ["jurisdictionKey"] = pack.JurisdictionKey,
            ["packVersion"] = pack.Version,
            ["dataResidency"] = JsonNode.Parse(pack.DataResidencyJson)?.DeepClone(),
            ["privacy"] = JsonNode.Parse(pack.PrivacyJson)?.DeepClone(),
            ["sanctions"] = JsonNode.Parse(pack.SanctionsJson)?.DeepClone(),
            ["policyPhase"] = "offboard",
            ["policyDecision"] = outcome.Decision,
            ["matchedPolicies"] = JsonSerializer.SerializeToNode(
                outcome.MatchedPolicies.Select(m => new { m.PolicyKey, m.Decision, m.Reason }).ToList(), JsonOpts),
            ["verdict"] = outcome.Blocking ? "DENIED" : "PASS"
        };
        var json = regulatory.ToJsonString();

        if (outcome.Blocking)
        {
            await _audit.LogAsync("DecommissionRegulatoryDenied", actor, app.CorrelationId,
                app.OnboardingId, app.CandidateTenantId, entityRef: caseId.ToString(),
                detailJson: json);
            throw new InvalidOperationException(
                $"Regulatory check denied decommissioning: " +
                string.Join("; ", outcome.MatchedPolicies.Select(m => m.Reason)));
        }
        return json;
    }

    /// <summary>Jurisdiction pack lookup — exact key, then GLOBAL fallback; fail closed.</summary>
    private async Task<JurisdictionPackEntity> JurisdictionPackOrFallbackAsync(
        string jurisdiction, CancellationToken ct)
    {
        JurisdictionPackEntity? pack = null;
        if (!string.IsNullOrWhiteSpace(jurisdiction))
            pack = await _registry.GetJurisdictionAsync(jurisdiction, ct);
        pack ??= await _registry.GetJurisdictionAsync("GLOBAL", ct);
        return pack ?? throw new InvalidOperationException(
            $"No jurisdiction pack for '{jurisdiction}' and no GLOBAL fallback — " +
            "decommissioning cannot proceed without regulatory evidence (fail closed).");
    }

    /// <summary>§44 step 7 — revoke list: DSM credentials/roles/connectors to tear down.</summary>
    private string BuildRevokeList(DesiredStateManifestEntity? dsmEntity)
    {
        if (dsmEntity is null)
            return JsonSerializer.Serialize(new
            {
                credentials = Array.Empty<string>(), roles = Array.Empty<string>(),
                connectors = Array.Empty<string>(), note = "no DSM — nothing to revoke"
            }, JsonOpts);

        var manifest = _engine.Deserialize(dsmEntity.ManifestJson);
        return JsonSerializer.Serialize(new
        {
            dsmId = dsmEntity.DsmId,
            dsmVersion = dsmEntity.Version,
            credentials = manifest.Credentials.Select(c => new { c.Name, c.Type }).ToList(),
            roles = manifest.Roles.Select(r => r.Name).ToList(),
            connectors = manifest.Connectors.Select(c => c.Name).ToList(),
            serviceBusResources = manifest.Eventing.ServiceBus.Select(s => s.Name).ToList()
        }, JsonOpts);
    }

    /// <summary>§44 step 8 — application → TERMINATED via the onboarding FSM (legal edges only).</summary>
    private async Task TerminateApplicationAsync(
        OnboardingApplicationEntity app, string actor, Guid caseId, CancellationToken ct)
    {
        if (app.State is "TERMINATED" or "ARCHIVED") return;
        if (_appFsm.CanTransition(app.State, "TERMINATED"))
        {
            await _onboarding.TransitionAsync(app, "TERMINATED", actor,
                $"safe decommissioning — case {caseId}", ct);
            return;
        }
        await _audit.LogAsync("DecommissionTerminateSkipped", actor, app.CorrelationId,
            app.OnboardingId, app.CandidateTenantId, entityRef: caseId.ToString(),
            previousState: app.State,
            detailJson: JsonSerializer.Serialize(new
            { app.State, note = "no legal onboarding transition to TERMINATED" }));
    }

    /// <summary>§44 step 9 — application → ARCHIVED. Fail closed if unreachable.</summary>
    private async Task ArchiveApplicationAsync(
        OnboardingApplicationEntity app, string actor, Guid caseId, CancellationToken ct)
    {
        if (app.State == "ARCHIVED") return;
        if (!_appFsm.CanTransition(app.State, "ARCHIVED"))
            throw new InvalidOperationException(
                $"Application state {app.State} cannot reach ARCHIVED — " +
                "decommissioning halted before final archive.");
        await _onboarding.TransitionAsync(app, "ARCHIVED", actor,
            $"archived by decommissioning case {caseId}", ct);
    }

    /// <summary>
    /// §44 step 8 — governing DSM to ARCHIVED through legal DsmStateMachine
    /// edges only (ARCHIVED direct, else via SUPERSEDED / ROLLED_BACK).
    /// Non-terminal states that cannot reach ARCHIVED are left and audited.
    /// </summary>
    private async Task ArchiveDsmAsync(
        DesiredStateManifestEntity dsm, string actor, CancellationToken ct)
    {
        var guard = 0;
        while (dsm.State != "ARCHIVED" && guard++ < 8)
        {
            if (_dsmFsm.CanTransition(dsm.State, "ARCHIVED"))
                await _dsm.TransitionDsmAsync(dsm, "ARCHIVED", actor, "decommissioned", ct);
            else if (_dsmFsm.CanTransition(dsm.State, "SUPERSEDED"))
                await _dsm.TransitionDsmAsync(dsm, "SUPERSEDED", actor, "superseded for decommission", ct);
            else if (_dsmFsm.CanTransition(dsm.State, "ROLLED_BACK"))
                await _dsm.TransitionDsmAsync(dsm, "ROLLED_BACK", actor, "rolled back for decommission", ct);
            else
            {
                await _audit.LogAsync("DecommissionDsmArchiveSkipped", actor, dsm.CorrelationId,
                    dsm.OnboardingId, dsm.TenantId, entityRef: dsm.DsmId.ToString(),
                    dsmId: dsm.DsmId, dsmVersion: dsm.Version, dsmHash: dsm.Hash,
                    detailJson: JsonSerializer.Serialize(new
                    { dsm.State, note = "no legal DSM path to ARCHIVED — left in place" }));
                return;
            }
        }
    }

    /// <summary>Guarded case transition + audit-fabric entry (§57).</summary>
    private async Task TransitionAsync(
        DecommissioningCaseEntity @case, string to, string actor, string reason,
        string correlationId, CancellationToken ct)
    {
        var from = @case.State;
        _fsm.Guard(from, to);
        @case.State = to;
        @case.UpdatedAt = DateTime.UtcNow;
        await _audit.LogAsync($"Decommission:{to}", actor, correlationId,
            @case.OnboardingId, @case.TenantId, entityRef: @case.CaseId.ToString(),
            previousState: from, newState: to,
            detailJson: JsonSerializer.Serialize(new { reason }));
    }
}
