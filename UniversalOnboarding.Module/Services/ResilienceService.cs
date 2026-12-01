using System.Text.Json;
using System.Text.Json.Nodes;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;
using UniversalOnboarding.Module.Models;

namespace UniversalOnboarding.Module.Services;

/// <summary>
/// Resilience service — §45 cost/capacity report, §43 deployment strategy,
/// §42 disaster-recovery reconstruction bundle and DR test evidence log.
/// Cost/capacity and strategy are read-only computations over the DSM; the
/// bundle and DR test records are audited through the AuditFabric (§57).
/// </summary>
public class ResilienceService : IScopedService
{
    private static readonly JsonSerializerOptions JsonOpts = new(JsonSerializerDefaults.Web);

    /// <summary>DSM states that have passed the approval gate (§33) — bundle source.</summary>
    private static readonly string[] ApprovedOrLater =
        { "APPROVED", "PLANNED", "APPLYING", "APPLIED", "VERIFIED", "ACTIVE", "SUPERSEDED" };

    private readonly OnboardingDbContext _db;
    private readonly OnboardingService _onboarding;
    private readonly DsmService _dsm;
    private readonly DsmEngine _engine;
    private readonly AuditFabric _audit;
    private readonly CostCapacityEngine _costCapacity = new();

    public ResilienceService(
        OnboardingDbContext db, OnboardingService onboarding, DsmService dsm,
        DsmEngine engine, AuditFabric audit)
    {
        _db = db; _onboarding = onboarding; _dsm = dsm; _engine = engine; _audit = audit;
    }

    /// <summary>§45 — deterministic cost/capacity classification over a DSM (read-only).</summary>
    public async Task<CostCapacityReport> CostCapacityAsync(Guid dsmId, CancellationToken ct = default)
    {
        var entity = await _dsm.RequireDsmAsync(dsmId, ct);
        var manifest = _engine.Deserialize(entity.ManifestJson);
        return _costCapacity.Compute(manifest, await KindForAsync(entity, ct));
    }

    /// <summary>§43 — rolling | blue_green with reason + switch criteria (read-only).</summary>
    public async Task<DeploymentStrategyResult> DeploymentStrategyAsync(
        Guid dsmId, CancellationToken ct = default)
    {
        var entity = await _dsm.RequireDsmAsync(dsmId, ct);
        var manifest = _engine.Deserialize(entity.ManifestJson);
        return _costCapacity.DeploymentStrategy(manifest, await KindForAsync(entity, ct));
    }

    /// <summary>
    /// §42 — everything needed to reconstruct a tenant/institution after
    /// disaster: latest APPROVED+ manifest, MSSQL backup posture, Key Vault
    /// secret references (references only — never secret material), IaC module
    /// references, resolved configuration and the latest provisioning plan.
    /// </summary>
    public async Task<JsonObject> ReconstructionBundleAsync(
        string onboardingId, string actor, CancellationToken ct = default)
    {
        var dsm = await _db.DesiredStateManifests
            .Where(d => (d.OnboardingId == onboardingId || d.TenantId == onboardingId)
                        && ApprovedOrLater.Contains(d.State))
            .OrderByDescending(d => d.Sequence)
            .FirstOrDefaultAsync(ct)
            ?? throw new KeyNotFoundException(
                $"No approved DSM for '{onboardingId}' — reconstruction requires an APPROVED+ manifest.");

        var manifest = _engine.Deserialize(dsm.ManifestJson);

        var backups = new JsonArray();
        foreach (var db in manifest.Databases.Resources)
        {
            backups.Add(new JsonObject
            {
                ["database"] = db.Name,
                ["pitrRetentionDays"] = db.Isolation == "dedicated" ? 35 : 14,
                ["geoRedundant"] = true
            });
        }

        // Credentials section — Key Vault / Workload Identity references ONLY.
        // Secret values are never emitted, logged, or reconstructable from here.
        var secretReferences = new JsonArray();
        foreach (var cred in manifest.Credentials)
        {
            var kvRef = cred.Properties["keyVaultRef"] is JsonValue v
                        && v.TryGetValue<string>(out var s) && !string.IsNullOrEmpty(s)
                ? s
                : $"kv://korenet-secrets/{cred.Name}";
            secretReferences.Add(new JsonObject
            {
                ["name"] = cred.Name,
                ["type"] = cred.Type,
                ["keyVaultRef"] = kvRef
            });
        }

        var plan = await _db.ProvisioningPlans
            .Where(p => p.OnboardingId == onboardingId || p.DsmId == dsm.DsmId)
            .OrderByDescending(p => p.CreatedAt)
            .FirstOrDefaultAsync(ct);

        var bundle = new JsonObject
        {
            ["onboardingId"] = onboardingId,
            ["latestApprovedDsm"] = new JsonObject
            {
                ["id"] = dsm.DsmId,
                ["version"] = dsm.Version,
                ["hash"] = dsm.Hash,
                ["manifest"] = JsonNode.Parse(dsm.ManifestJson)
            },
            ["mssqlBackups"] = backups,
            ["secretReferences"] = secretReferences,
            ["iacReferences"] = new JsonArray("terraform/korenet", "bicep/korenet"),
            ["configuration"] = new JsonObject
            {
                ["template"] = dsm.TemplateKey,
                ["capabilities"] = new JsonArray(
                    manifest.Capabilities.Select(c => (JsonNode?)JsonValue.Create(c)).ToArray()),
                ["modules"] = new JsonArray(
                    manifest.Modules.Select(m => (JsonNode?)JsonValue.Create(m.ModuleKey)).ToArray())
            },
            ["plan"] = plan is null ? null : JsonNode.Parse(plan.PlanJson),
            ["generatedAt"] = DateTime.UtcNow.ToString("O")
        };

        await _audit.LogAsync("ReconstructionBundleGenerated", actor, dsm.CorrelationId,
            dsm.OnboardingId, dsm.TenantId, dsmId: dsm.DsmId,
            dsmVersion: dsm.Version, dsmHash: dsm.Hash,
            detailJson: JsonSerializer.Serialize(new
            {
                databases = manifest.Databases.Resources.Count,
                secretReferences = secretReferences.Count
            }, JsonOpts));
        await _db.SaveChangesAsync(ct);
        return bundle;
    }

    /// <summary>
    /// §42 — record the outcome of a DR reconstruction test. Append-only
    /// evidence; result normalised to pass|fail and audited.
    /// </summary>
    public async Task<DrTestRecordEntity> DrTestRecordAsync(
        string onboardingId, string actor, string result, string? evidenceRef,
        CancellationToken ct = default)
    {
        var app = await _onboarding.RequireAsync(onboardingId, ct);
        var normalized = (result ?? string.Empty).Trim().ToLowerInvariant();
        if (normalized is not ("pass" or "fail"))
            throw new ArgumentException("result must be 'pass' or 'fail'.");

        var dsm = await _db.DesiredStateManifests
            .Where(d => d.OnboardingId == app.OnboardingId || d.TenantId == app.CandidateTenantId)
            .OrderByDescending(d => d.Sequence)
            .FirstOrDefaultAsync(ct);

        var record = new DrTestRecordEntity
        {
            OnboardingId = app.OnboardingId,
            DsmId = dsm?.DsmId,
            Result = normalized,
            EvidenceRef = evidenceRef ?? string.Empty,
            TestedBy = actor
        };
        _db.Set<DrTestRecordEntity>().Add(record);
        await _audit.LogAsync("DrTestRecorded", actor, app.CorrelationId,
            app.OnboardingId, app.CandidateTenantId,
            entityRef: record.RecordId.ToString(), newState: normalized,
            dsmId: record.DsmId, dsmVersion: dsm?.Version, dsmHash: dsm?.Hash,
            detailJson: JsonSerializer.Serialize(new { record.EvidenceRef }, JsonOpts));
        await _db.SaveChangesAsync(ct);
        return record;
    }

    /// <summary>DR test history for an onboarding (accepts OB- or TEN- id).</summary>
    public async Task<List<DrTestRecordEntity>> ListDrTestsAsync(
        string onboardingId, CancellationToken ct = default)
    {
        var app = await _onboarding.GetAsync(onboardingId, ct);
        var key = app?.OnboardingId ?? onboardingId;
        return await _db.Set<DrTestRecordEntity>()
            .Where(r => r.OnboardingId == key)
            .OrderByDescending(r => r.TestedAt)
            .ToListAsync(ct);
    }

    private async Task<string?> KindForAsync(DesiredStateManifestEntity dsm, CancellationToken ct)
        => (await _onboarding.GetAsync(dsm.OnboardingId, ct))?.Kind;
}
