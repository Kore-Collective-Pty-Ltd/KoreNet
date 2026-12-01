using System.Text.Json;
using System.Text.Json.Nodes;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Services;

/// <summary>
/// Credential Factory (§48) — issues KoreID, managed / workload identities,
/// service principals, and client / mTLS / signing / encryption certificates.
///
/// NEVER-STORE-SECRETS INVARIANT: this service NEVER generates, returns or
/// persists secret material. The sole issuance artefact is an env-scoped
/// kv:// Key Vault / Workload Identity reference produced by
/// <see cref="CredentialPolicyEngine.KeyVaultRef"/>; materialisation happens
/// downstream in the sovereign control plane. Audit detail carries references
/// and metadata only — never payload material.
/// </summary>
public class CredentialFactoryService : IScopedService
{
    private readonly OnboardingDbContext _db;
    private readonly OnboardingService _onboarding;
    private readonly AuditFabric _audit;

    public CredentialFactoryService(OnboardingDbContext db, OnboardingService onboarding, AuditFabric audit)
    {
        _db = db; _onboarding = onboarding; _audit = audit;
    }

    /// <summary>Result of an issuance attempt — request row plus the gated flag.</summary>
    public record IssueOutcome(CredentialRequestEntity Request, bool NeedsApproval);

    /// <summary>Credential manifest produced by IssueForDsmAsync (§48).</summary>
    public record DsmCredentialManifest(
        List<CredentialRequestEntity> Issued,
        List<CredentialRequestEntity> PendingApproval,
        List<string> KeyVaultRefs);

    /// <summary>Outcome of the expiry/rotation sweep.</summary>
    public record SweepResult(int Expired, int RotationFlagged);

    /// <summary>
    /// Issue a credential for an onboarding. Validation via the policy engine;
    /// approval-gated types (signing_cert always, service_principal in
    /// production) create a REQUESTED row and return needsApproval — nothing is
    /// issued until ApproveAsync. All other types issue immediately with an
    /// env-scoped kv:// reference and the type's expiry policy.
    /// </summary>
    public async Task<IssueOutcome> IssueAsync(
        string onboardingId, string credType, string subject, string purpose,
        string environment, string actor, string? approvedBy = null,
        CancellationToken ct = default)
    {
        credType = (credType ?? string.Empty).Trim().ToLowerInvariant();
        environment = CredentialPolicyEngine.NormaliseEnv(environment);

        var errors = CredentialPolicyEngine.ValidateRequest(credType, subject, purpose, environment);
        if (errors.Count > 0)
            throw new ArgumentException($"Invalid credential request: {string.Join("; ", errors)}");

        var app = await _onboarding.RequireAsync(onboardingId, ct);
        var outcome = await IssueCoreAsync(
            app, credType, subject!.Trim(), purpose?.Trim() ?? string.Empty,
            environment, actor, approvedBy, ct);
        await _db.SaveChangesAsync(ct);
        return outcome;
    }

    /// <summary>Approve a gated request: REQUESTED → ISSUED with the vault reference minted here.</summary>
    public async Task<CredentialRequestEntity> ApproveAsync(
        Guid requestId, string approver, CancellationToken ct = default)
    {
        var entity = await RequireAsync(requestId, ct);
        if (entity.State != "REQUESTED")
            throw new InvalidOperationException(
                $"Credential request '{requestId}' is {entity.State} — only REQUESTED can be approved.");

        await _audit.LogAsync("CredentialApproved", approver, entity.CorrelationId,
            entity.OnboardingId, entityRef: entity.RequestId.ToString(),
            previousState: "REQUESTED", newState: "ISSUED",
            detailJson: JsonSerializer.Serialize(new { entity.CredType, entity.Subject }));
        await IssueNowAsync(entity, approver, approver, ct);
        await _db.SaveChangesAsync(ct);
        return entity;
    }

    /// <summary>
    /// Derive the credential manifest from a DSM and issue everything:
    /// non-gated types issue immediately; gated types land as REQUESTED.
    /// Idempotent — subjects already tracked by a live request are skipped.
    /// </summary>
    public async Task<DsmCredentialManifest> IssueForDsmAsync(
        Guid dsmId, string actor, CancellationToken ct = default)
    {
        var dsm = await _db.DesiredStateManifests.FirstOrDefaultAsync(d => d.DsmId == dsmId, ct)
            ?? throw new KeyNotFoundException($"DSM '{dsmId}' not found.");
        var manifest = JsonNode.Parse(dsm.ManifestJson) as JsonObject
            ?? throw new InvalidOperationException($"DSM '{dsmId}' manifest is not a JSON object.");
        var app = await _onboarding.RequireAsync(dsm.OnboardingId, ct);

        var environment = CredentialPolicyEngine.NormaliseEnv(
            manifest["metadata"]?["environment"]?.GetValue<string>() ?? dsm.Environment);
        var requirements = CredentialPolicyEngine.RequiredCredentials(manifest);

        // Skip requirements already tracked by a live (non-terminal) request.
        var live = await _db.Set<CredentialRequestEntity>()
            .Where(r => r.OnboardingId == app.OnboardingId
                        && r.State != "REVOKED" && r.State != "EXPIRED")
            .Select(r => r.CredType + "|" + r.Subject)
            .ToListAsync(ct);
        var seen = live.ToHashSet(StringComparer.OrdinalIgnoreCase);

        var issued = new List<CredentialRequestEntity>();
        var pending = new List<CredentialRequestEntity>();
        foreach (var req in requirements)
        {
            if (!seen.Add($"{req.CredType}|{req.Subject}")) continue;
            var outcome = await IssueCoreAsync(
                app, req.CredType, req.Subject, req.Purpose, environment, actor,
                approvedBy: null, ct);
            (outcome.NeedsApproval ? pending : issued).Add(outcome.Request);
        }
        // Audit BEFORE SaveChanges — LogAsync only stages the event.
        await _audit.LogAsync("CredentialManifestIssued", actor, app.CorrelationId,
            app.OnboardingId, app.CandidateTenantId, entityRef: dsmId.ToString(),
            dsmId: dsmId, dsmVersion: dsm.Version, dsmHash: dsm.Hash,
            detailJson: JsonSerializer.Serialize(new
            { issued = issued.Count, pendingApproval = pending.Count }));
        await _db.SaveChangesAsync(ct);

        return new DsmCredentialManifest(issued, pending,
            issued.Select(i => i.KeyVaultRef).Where(r => r.Length > 0).ToList());
    }

    /// <summary>
    /// Rotate an issued/expired credential: ROTATING → ISSUED with a new
    /// keyvault_ref version segment (a new reference — never material here)
    /// and rotation_due pushed +365d.
    /// </summary>
    public async Task<CredentialRequestEntity> RotateAsync(
        Guid requestId, string actor, CancellationToken ct = default)
    {
        var entity = await RequireAsync(requestId, ct);
        if (entity.State is "REQUESTED" or "REVOKED")
            throw new InvalidOperationException(
                $"Credential request '{requestId}' is {entity.State} — cannot rotate.");

        var previousRef = entity.KeyVaultRef;
        var now = DateTime.UtcNow;

        entity.State = "ROTATING";                       // rotation in flight
        entity.KeyVaultRef = CredentialPolicyEngine.KeyVaultRef(
            entity.Environment, entity.OnboardingId, entity.CredType, Guid.NewGuid());
        entity.IssuedAt = now;
        // Same lifetime policy as issuance: rotation stays due ahead of expiry.
        (entity.ExpiresAt, entity.RotationDue) =
            CredentialPolicyEngine.ExpiryPolicy(entity.CredType, now);
        entity.State = "ISSUED";                         // re-issued on the new version
        entity.UpdatedAt = now;

        await _audit.LogAsync("CredentialRotated", actor, entity.CorrelationId,
            entity.OnboardingId, entityRef: entity.RequestId.ToString(),
            previousState: "ROTATING", newState: "ISSUED",
            detailJson: JsonSerializer.Serialize(new
            { entity.CredType, entity.Subject, entity.KeyVaultRef, previousRef }));
        await _db.SaveChangesAsync(ct);
        return entity;
    }

    /// <summary>Revoke a credential — terminal; the vault reference is left for evidence.</summary>
    public async Task<CredentialRequestEntity> RevokeAsync(
        Guid requestId, string actor, string? reason, CancellationToken ct = default)
    {
        var entity = await RequireAsync(requestId, ct);
        if (entity.State == "REVOKED")
            throw new InvalidOperationException($"Credential request '{requestId}' is already REVOKED.");

        var from = entity.State;
        var now = DateTime.UtcNow;
        entity.State = "REVOKED";
        entity.RevokedAt = now;
        entity.RevokeReason = reason?.Trim() ?? string.Empty;
        entity.UpdatedAt = now;

        await _audit.LogAsync("CredentialRevoked", actor, entity.CorrelationId,
            entity.OnboardingId, entityRef: entity.RequestId.ToString(),
            previousState: from, newState: "REVOKED",
            detailJson: JsonSerializer.Serialize(new
            { entity.CredType, entity.Subject, entity.RevokeReason }));
        await _db.SaveChangesAsync(ct);
        return entity;
    }

    /// <summary>
    /// Periodic hygiene: expires_at &lt; now → EXPIRED; rotation_due &lt; now on a
    /// live credential → ROTATING (flagged for the rotation pipeline).
    /// </summary>
    public async Task<SweepResult> ExpirySweepAsync(string actor, CancellationToken ct = default)
    {
        var now = DateTime.UtcNow;

        var expiring = await _db.Set<CredentialRequestEntity>()
            .Where(r => (r.State == "ISSUED" || r.State == "ROTATING")
                        && r.ExpiresAt != null && r.ExpiresAt < now)
            .ToListAsync(ct);
        foreach (var r in expiring)
        {
            var from = r.State;
            r.State = "EXPIRED";
            r.UpdatedAt = now;
            await _audit.LogAsync("CredentialExpired", actor, r.CorrelationId,
                r.OnboardingId, entityRef: r.RequestId.ToString(),
                previousState: from, newState: "EXPIRED",
                detailJson: JsonSerializer.Serialize(new { r.CredType, r.Subject }));
        }

        var due = await _db.Set<CredentialRequestEntity>()
            .Where(r => r.State == "ISSUED"
                        && r.RotationDue != null && r.RotationDue < now)
            .ToListAsync(ct);
        foreach (var r in due)
        {
            r.State = "ROTATING";
            r.UpdatedAt = now;
            await _audit.LogAsync("CredentialRotationDue", actor, r.CorrelationId,
                r.OnboardingId, entityRef: r.RequestId.ToString(),
                previousState: "ISSUED", newState: "ROTATING",
                detailJson: JsonSerializer.Serialize(new { r.CredType, r.Subject }));
        }

        await _db.SaveChangesAsync(ct);
        return new SweepResult(expiring.Count, due.Count);
    }

    /// <summary>All credential requests for an onboarding (accepts onboardingId or tenantId).</summary>
    public async Task<List<CredentialRequestEntity>> ListAsync(
        string onboardingId, CancellationToken ct = default)
    {
        var app = await _onboarding.GetAsync(onboardingId, ct);
        var resolved = app?.OnboardingId ?? onboardingId;
        return await _db.Set<CredentialRequestEntity>()
            .Where(r => r.OnboardingId == resolved)
            .OrderBy(r => r.CreatedAt)
            .ToListAsync(ct);
    }

    /// <summary>Fetch one request by id.</summary>
    public Task<CredentialRequestEntity?> GetAsync(Guid requestId, CancellationToken ct = default)
        => _db.Set<CredentialRequestEntity>().FirstOrDefaultAsync(r => r.RequestId == requestId, ct);

    /// <summary>Fetch one request by id or throw.</summary>
    public async Task<CredentialRequestEntity> RequireAsync(Guid requestId, CancellationToken ct = default)
        => await GetAsync(requestId, ct)
           ?? throw new KeyNotFoundException($"Credential request '{requestId}' not found.");

    // ---------- internals ----------

    /// <summary>
    /// Shared issuance core: build the request row, then either park it as
    /// REQUESTED (approval-gated, no approver) or mint the vault reference.
    /// Caller owns SaveChangesAsync.
    /// </summary>
    private async Task<IssueOutcome> IssueCoreAsync(
        OnboardingApplicationEntity app, string credType, string subject,
        string purpose, string environment, string actor, string? approvedBy,
        CancellationToken ct)
    {
        var entity = new CredentialRequestEntity
        {
            OnboardingId = app.OnboardingId,
            CredType = credType,
            Subject = subject,
            Purpose = purpose,
            Environment = environment,
            RequestedBy = actor,
            CorrelationId = app.CorrelationId
        };
        _db.Set<CredentialRequestEntity>().Add(entity);

        if (CredentialPolicyEngine.ApprovalRequired(credType, environment) && approvedBy is null)
        {
            entity.State = "REQUESTED";
            await _audit.LogAsync("CredentialRequested", actor, app.CorrelationId,
                app.OnboardingId, app.CandidateTenantId,
                entityRef: entity.RequestId.ToString(), newState: "REQUESTED",
                detailJson: JsonSerializer.Serialize(new
                { credType, entity.Subject, approvalRequired = true }));
            return new IssueOutcome(entity, NeedsApproval: true);
        }

        await IssueNowAsync(entity, actor, approvedBy, ct);
        return new IssueOutcome(entity, NeedsApproval: false);
    }

    /// <summary>
    /// Mint the issuance artefact — the env-scoped kv:// reference only — and
    /// stamp the expiry policy. Never produces or touches secret material.
    /// Caller owns SaveChangesAsync.
    /// </summary>
    private async Task IssueNowAsync(
        CredentialRequestEntity entity, string actor, string? approvedBy,
        CancellationToken ct)
    {
        var now = DateTime.UtcNow;
        var from = entity.State;
        entity.ApprovedBy = approvedBy ?? entity.ApprovedBy;
        entity.KeyVaultRef = CredentialPolicyEngine.KeyVaultRef(
            entity.Environment, entity.OnboardingId, entity.CredType, Guid.NewGuid());
        entity.IssuedAt = now;
        (entity.ExpiresAt, entity.RotationDue) =
            CredentialPolicyEngine.ExpiryPolicy(entity.CredType, now);
        entity.State = "ISSUED";
        entity.UpdatedAt = now;

        await _audit.LogAsync("CredentialIssued", actor, entity.CorrelationId,
            entity.OnboardingId, entityRef: entity.RequestId.ToString(),
            previousState: from, newState: "ISSUED",
            detailJson: JsonSerializer.Serialize(new
            {
                entity.CredType, entity.Subject, entity.Environment,
                entity.KeyVaultRef, entity.ExpiresAt
                // Reference + metadata only — payload material is never audited.
            }));
    }
}
