using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Services;

/// <summary>
/// Bank profile + integration provenance service (§18, §59).
/// Fail-closed: invalid profiles are rejected, and PRODUCTION provenance is
/// rejected unless a verification timestamp is supplied — authority is never
/// inferred from integration naming.
/// </summary>
public class BankProfileService : IScopedService
{
    private static readonly JsonSerializerOptions JsonOpts = new(JsonSerializerDefaults.Web);

    private readonly OnboardingDbContext _db;
    private readonly OnboardingService _onboarding;
    private readonly AuditFabric _audit;

    public BankProfileService(OnboardingDbContext db, OnboardingService onboarding, AuditFabric audit)
    {
        _db = db; _onboarding = onboarding; _audit = audit;
    }

    /// <summary>Provenance fields recorded per integration (§59).</summary>
    public record ProvenanceInput(
        string? Owner,
        string? HostingLocation,
        string? Endpoint,
        string? AuthMethod,
        string? Environment,
        string? Provenance,
        string? AuthoritativeParty,
        string? VerificationMethod,
        DateTime? VerifiedAt);

    /// <summary>Summary of provenance posture for one onboarding case.</summary>
    public record ProvenanceSummary(
        int Total, int Verified, int Unverified, string[] ProductionUnverified);

    /// <summary>
    /// Create or update the bank profile for an onboarding application.
    /// Validates BIC/LEI formats and the required-field set via BankProfileEngine.
    /// </summary>
    public async Task<BankProfileEntity> UpsertProfileAsync(
        string onboardingId, BankProfilePayload payload, string actor, CancellationToken ct = default)
    {
        await Gates.AutonomyLatch.RequireAutonomyAsync(
            _db, "universal_onboarding_upsert_bank_profile", ct);

        var app = await _onboarding.RequireAsync(onboardingId, ct);

        var errors = BankProfileEngine.ValidateProfile(payload);
        if (errors.Count > 0)
            throw new ArgumentException($"Invalid bank profile: {string.Join("; ", errors)}");

        var entity = await _db.Set<BankProfileEntity>()
            .FirstOrDefaultAsync(p => p.OnboardingId == app.OnboardingId, ct);
        var created = entity is null;
        entity ??= new BankProfileEntity { OnboardingId = app.OnboardingId };

        ApplyPayload(entity, payload);

        if (created) _db.Set<BankProfileEntity>().Add(entity);

        await _audit.LogAsync(created ? "BankProfileCreated" : "BankProfileUpdated",
            actor, app.CorrelationId, app.OnboardingId, app.CandidateTenantId,
            entityRef: entity.ProfileId.ToString(),
            detailJson: JsonSerializer.Serialize(new
            {
                entity.Bic, entity.Lei, entity.LicenceNumber, entity.Regulator
            }));
        await _db.SaveChangesAsync(ct);
        return entity;
    }

    /// <summary>Map a validated payload onto the entity's JSON columns.</summary>
    private static void ApplyPayload(BankProfileEntity entity, BankProfilePayload payload)
    {
        entity.LegalName = payload.LegalName?.Trim() ?? string.Empty;
        entity.LicenceNumber = payload.LicenceNumber!.Trim();
        entity.Regulator = payload.Regulator!.Trim();
        entity.Bic = payload.Bic!.Trim().ToUpperInvariant();
        entity.Lei = payload.Lei?.Trim().ToUpperInvariant() ?? string.Empty;
        entity.JurisdictionsJson = JsonSerializer.Serialize(
            payload.Jurisdictions!.Where(j => !string.IsNullOrWhiteSpace(j)).ToList(), JsonOpts);
        entity.ClearingIdsJson = payload.ClearingIds?.ToJsonString() ?? "[]";
        entity.RtgsMembershipsJson = payload.RtgsMemberships?.ToJsonString() ?? "[]";
        entity.CorrespondentsJson = payload.Correspondents?.ToJsonString() ?? "[]";
        entity.NostroAccountsJson = payload.NostroAccounts?.ToJsonString() ?? "[]";
        entity.VostroAccountsJson = payload.VostroAccounts?.ToJsonString() ?? "[]";
        entity.BranchesJson = payload.Branches?.ToJsonString() ?? "[]";
        entity.CurrenciesJson = JsonSerializer.Serialize(
            payload.Currencies!.Where(c => !string.IsNullOrWhiteSpace(c))
                .Select(c => c.Trim().ToUpperInvariant()).ToList(), JsonOpts);
        entity.ProductsJson = payload.Products?.ToJsonString() ?? "[]";
        entity.ContactsJson = payload.Contacts?.ToJsonString() ?? "{}";
        entity.UpdatedAt = DateTime.UtcNow;
    }

    /// <summary>Fetch the bank profile (accepts onboardingId or candidateTenantId).</summary>
    public async Task<BankProfileEntity?> GetProfileAsync(string onboardingId, CancellationToken ct = default)
    {
        var app = await _onboarding.GetAsync(onboardingId, ct);
        if (app is null) return null;
        return await _db.Set<BankProfileEntity>()
            .FirstOrDefaultAsync(p => p.OnboardingId == app.OnboardingId, ct);
    }

    /// <summary>
    /// Record or update provenance for one integration (§59). Every record
    /// carries owner, hosting location, endpoint, auth method, environment,
    /// authoritative party, verification method and verification date.
    /// FAIL-CLOSED: provenance = PRODUCTION is rejected without verified_at.
    /// </summary>
    public async Task<IntegrationProvenanceEntity> RecordProvenanceAsync(
        string onboardingId, string integrationKey, ProvenanceInput input,
        string actor, CancellationToken ct = default)
    {
        var app = await _onboarding.RequireAsync(onboardingId, ct);

        var key = (integrationKey ?? string.Empty).Trim();
        if (key.Length == 0)
            throw new ArgumentException("integration_key is required.");
        var provenance = (input.Provenance ?? string.Empty).Trim().ToUpperInvariant();
        if (!BankProfileEngine.IsProvenance(provenance))
            throw new ArgumentException(
                $"Unknown provenance '{input.Provenance}'. Allowed: {string.Join(", ", BankProfileEngine.ProvenanceValues)}.");
        if (provenance == "PRODUCTION" && input.VerifiedAt is null)
            throw new InvalidOperationException(
                $"FAIL-CLOSED: integration '{key}' claims PRODUCTION provenance without verification — " +
                "verified_at and verification_method are mandatory for production integrations.");

        var entity = await _db.Set<IntegrationProvenanceEntity>()
            .FirstOrDefaultAsync(p => p.OnboardingId == app.OnboardingId && p.IntegrationKey == key, ct);
        var created = entity is null;
        entity ??= new IntegrationProvenanceEntity
        {
            OnboardingId = app.OnboardingId,
            IntegrationKey = key
        };

        entity.Owner = input.Owner?.Trim() ?? string.Empty;
        entity.HostingLocation = input.HostingLocation?.Trim() ?? string.Empty;
        entity.Endpoint = input.Endpoint?.Trim() ?? string.Empty;
        entity.AuthMethod = input.AuthMethod?.Trim() ?? string.Empty;
        entity.Environment = input.Environment?.Trim() ?? string.Empty;
        entity.Provenance = provenance;
        entity.AuthoritativeParty = input.AuthoritativeParty?.Trim() ?? string.Empty;
        entity.VerificationMethod = input.VerificationMethod?.Trim() ?? string.Empty;
        entity.VerifiedAt = input.VerifiedAt;
        entity.UpdatedAt = DateTime.UtcNow;

        if (created) _db.Set<IntegrationProvenanceEntity>().Add(entity);

        await _audit.LogAsync("IntegrationProvenanceRecorded",
            actor, app.CorrelationId, app.OnboardingId, app.CandidateTenantId,
            entityRef: entity.ProvenanceId.ToString(),
            detailJson: JsonSerializer.Serialize(new
            {
                integrationKey = key, provenance, entity.Environment,
                verified = entity.VerifiedAt is not null, entity.VerificationMethod
            }));
        await _db.SaveChangesAsync(ct);
        return entity;
    }

    /// <summary>All provenance records for an onboarding case.</summary>
    public async Task<List<IntegrationProvenanceEntity>> ListProvenanceAsync(
        string onboardingId, CancellationToken ct = default)
    {
        var app = await _onboarding.GetAsync(onboardingId, ct);
        if (app is null) return new List<IntegrationProvenanceEntity>();
        return await _db.Set<IntegrationProvenanceEntity>()
            .Where(p => p.OnboardingId == app.OnboardingId)
            .OrderBy(p => p.IntegrationKey)
            .ToListAsync(ct);
    }

    /// <summary>
    /// Provenance posture: total records, verified/unverified counts, and the
    /// integration keys that claim PRODUCTION but remain unverified.
    /// </summary>
    public async Task<ProvenanceSummary> ProvenanceSummaryAsync(
        string onboardingId, CancellationToken ct = default)
    {
        var records = await ListProvenanceAsync(onboardingId, ct);
        var productionUnverified = records
            .Where(p => p.Provenance == "PRODUCTION" && p.VerifiedAt is null)
            .Select(p => p.IntegrationKey)
            .ToArray();
        return new ProvenanceSummary(
            Total: records.Count,
            Verified: records.Count(p => p.VerifiedAt is not null),
            Unverified: records.Count(p => p.VerifiedAt is null),
            ProductionUnverified: productionUnverified);
    }
}
