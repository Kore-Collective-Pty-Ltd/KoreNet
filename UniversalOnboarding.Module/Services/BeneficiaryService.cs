using System.Text.Json;
using System.Text.Json.Nodes;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Services;

/// <summary>
/// Beneficiary onboarding (§22) — captures beneficiary identity, jurisdiction,
/// bank/branch/account/IBAN/BIC/routing/wallet, currency, purpose, relationship,
/// sanctions results and limits. Runs duplicate fingerprint detection and risk
/// tiering through <see cref="BeneficiaryRulesEngine"/>, then rides the universal
/// onboarding engine (kind=BENEFICIARY) for correlation IDs, state events and
/// the master audit fabric.
///
/// Domain action mapping onto the universal FSM (§9):
///   verify   → SubmitAsync         (DRAFT → SUBMITTED → VERIFYING)
///   approve  → review advance + approval chain "final" (→ AWAITING_APPROVAL → APPROVED)
///   activate → ACTIVE              (from APPROVED | SUSPENDED | RESTRICTED)
///   restrict → RESTRICTED          (from ACTIVE | APPROVED)
///   suspend  → SUSPENDED           (from ACTIVE | RESTRICTED)
///   block    → RESTRICTED, reason "blocked" (BLOCKED is a domain alias, not a state)
///   archive  → ARCHIVED
/// </summary>
public class BeneficiaryService : IScopedService
{
    private static readonly JsonSerializerOptions JsonOpts = new(JsonSerializerDefaults.Web);

    /// <summary>States excluded from duplicate detection — closed/ended records.</summary>
    private static readonly string[] DuplicateExcludedStates = { "REJECTED", "TERMINATED", "ARCHIVED" };

    private readonly OnboardingDbContext _db;
    private readonly OnboardingService _onboarding;
    private readonly AuditFabric _audit;

    public BeneficiaryService(OnboardingDbContext db, OnboardingService onboarding, AuditFabric audit)
    {
        _db = db; _onboarding = onboarding; _audit = audit;
    }

    /// <summary>
    /// Initiate a beneficiary onboarding (§22): validate payload → fingerprint →
    /// in-memory duplicate detection over live BENEFICIARY applications → risk
    /// tier → universal InitiateAsync (kind=BENEFICIARY). Duplicates are flagged
    /// (payload.duplicateOf + HIGH risk + BeneficiaryDuplicateDetected audit),
    /// never silently merged.
    /// </summary>
    public async Task<OnboardingApplicationEntity> InitiateAsync(
        JsonObject payload, string actor, string? parentOnboardingId = null,
        string entryChannel = "tenant_admin", CancellationToken ct = default)
    {
        var errors = BeneficiaryRulesEngine.ValidatePayload(payload);
        if (errors.Count > 0)
            throw new ArgumentException(
                $"Invalid beneficiary payload: {string.Join("; ", errors)}");

        var fingerprint = BeneficiaryRulesEngine.Fingerprint(payload);
        payload["fingerprint"] = fingerprint;

        // Duplicate detection: fingerprints cannot be queried in SQL (payload is
        // opaque JSON), so live candidates' PayloadJson is fetched and hashed
        // in memory (§22).
        var candidates = await _db.Applications
            .Where(a => a.Kind == "BENEFICIARY" && !DuplicateExcludedStates.Contains(a.State))
            .Select(a => new { a.OnboardingId, a.PayloadJson })
            .ToListAsync(ct);
        var duplicates = candidates
            .Where(c => ParsePayload(c.PayloadJson) is { } p
                        && BeneficiaryRulesEngine.Fingerprint(p) == fingerprint)
            .Select(c => c.OnboardingId)
            .ToList();
        var duplicateExists = duplicates.Count > 0;
        if (duplicateExists)
            payload["duplicateOf"] = new JsonArray(duplicates.Select(d => JsonValue.Create(d)).ToArray());

        var sanctionsHits = payload["sanctions"] is JsonObject s
            && s["hits"] is JsonValue hv && hv.TryGetValue<int>(out var h) ? h : 0;
        var riskTier = BeneficiaryRulesEngine.RiskScore(payload, duplicateExists, sanctionsHits);

        var app = await _onboarding.InitiateAsync(new OnboardingService.InitiateRequest(
            Kind: "BENEFICIARY",
            Subtype: Str(payload, "type") ?? "beneficiary",
            EntityName: Str(payload, "name")!,
            Jurisdiction: Str(payload, "jurisdiction"),
            EntryChannel: entryChannel,
            TemplateKey: null,
            Payload: payload,
            ParentOnboardingId: parentOnboardingId,
            IdempotencyKey: null,
            Actor: actor), ct);

        app.RiskTier = riskTier;

        if (duplicateExists)
            await _audit.LogAsync("BeneficiaryDuplicateDetected", actor, app.CorrelationId,
                app.OnboardingId, app.CandidateTenantId, newState: app.State,
                detailJson: JsonSerializer.Serialize(new { fingerprint, duplicateOf = duplicates }, JsonOpts));

        await _db.SaveChangesAsync(ct);
        return app;
    }

    /// <summary>
    /// Drive the beneficiary domain lifecycle onto legal universal-FSM states.
    /// verify/approve delegate to OnboardingService; activate/restrict/suspend/
    /// block/archive apply direct state sets with state event + audit entries
    /// (BLOCKED is not a universal state — it lands as RESTRICTED with
    /// reason "blocked").
    /// </summary>
    public async Task<OnboardingApplicationEntity> UpdateStateAsync(
        string onboardingId, string action, string actor, CancellationToken ct = default)
    {
        var app = await _onboarding.RequireAsync(onboardingId, ct);
        RequireBeneficiary(app);

        switch ((action ?? string.Empty).Trim().ToLowerInvariant())
        {
            case "verify":
                // DRAFT → SUBMITTED → VERIFYING (domain PENDING_VERIFICATION).
                if (app.State is not ("STARTED" or "DRAFT"))
                    throw new InvalidOperationException(
                        $"Cannot verify beneficiary in state {app.State}.");
                return await _onboarding.SubmitAsync(onboardingId, actor, ct);

            case "approve":
                // VERIFYING → UNDER_REVIEW → AWAITING_APPROVAL → APPROVED.
                if (app.State is "VERIFYING" or "UNDER_REVIEW")
                    app = await _onboarding.AdvanceReviewAsync(onboardingId, actor, ct);
                if (app.State != "AWAITING_APPROVAL")
                    throw new InvalidOperationException(
                        $"Cannot approve beneficiary in state {app.State}.");
                return await _onboarding.ApproveAsync(
                    onboardingId, "final", actor, "APPROVED", "beneficiary approved", ct);

            case "activate":
                RequireState(app, "APPROVED", "SUSPENDED", "RESTRICTED");
                return await ApplyTransitionAsync(app, "ACTIVE", actor, "beneficiary activated", ct);

            case "restrict":
                RequireState(app, "ACTIVE", "APPROVED");
                return await ApplyTransitionAsync(app, "RESTRICTED", actor, "beneficiary restricted", ct);

            case "suspend":
                RequireState(app, "ACTIVE", "RESTRICTED");
                return await ApplyTransitionAsync(app, "SUSPENDED", actor, "beneficiary suspended", ct);

            case "block":
                // BLOCKED is a domain alias → RESTRICTED with reason "blocked".
                RequireState(app, "ACTIVE", "APPROVED", "AWAITING_APPROVAL", "UNDER_REVIEW",
                    "VERIFYING", "SUSPENDED", "RESTRICTED");
                return await ApplyTransitionAsync(app, "RESTRICTED", actor, "blocked", ct);

            case "archive":
                if (app.State == "ARCHIVED")
                    throw new InvalidOperationException("Beneficiary is already archived.");
                return await ApplyTransitionAsync(app, "ARCHIVED", actor, "beneficiary archived", ct);

            default:
                throw new ArgumentException(
                    $"Unknown beneficiary action '{action}'. Legal actions: " +
                    "verify | approve | activate | restrict | suspend | block | archive.");
        }
    }

    /// <summary>
    /// Record a sanctions screening result (§22): payload.sanctions =
    /// { hits, result, screenedAt, screenedBy } and risk tier recomputed —
    /// any hit or sanctioned jurisdiction forces CRITICAL.
    /// </summary>
    public async Task<OnboardingApplicationEntity> SanctionsScreenAsync(
        string onboardingId, int hits, string actor, CancellationToken ct = default)
    {
        var app = await _onboarding.RequireAsync(onboardingId, ct);
        RequireBeneficiary(app);

        var payload = ParsePayload(app.PayloadJson) ?? new JsonObject();
        payload["sanctions"] = new JsonObject
        {
            ["hits"] = hits,
            ["result"] = hits > 0 ? "HIT" : "CLEAR",
            ["screenedAt"] = DateTime.UtcNow.ToString("O"),
            ["screenedBy"] = actor
        };
        app.PayloadJson = payload.ToJsonString();

        var duplicateExists = payload["duplicateOf"] is JsonArray dup && dup.Count > 0;
        app.RiskTier = BeneficiaryRulesEngine.RiskScore(payload, duplicateExists, hits);
        app.UpdatedAt = DateTime.UtcNow;

        await _audit.LogAsync("BeneficiarySanctionsScreened", actor, app.CorrelationId,
            app.OnboardingId, app.CandidateTenantId,
            detailJson: JsonSerializer.Serialize(new { hits, app.RiskTier }, JsonOpts));
        await _db.SaveChangesAsync(ct);
        return app;
    }

    /// <summary>Fetch one beneficiary application (onboardingId or candidateTenantId).</summary>
    public async Task<OnboardingApplicationEntity?> GetAsync(string onboardingId, CancellationToken ct = default)
    {
        var app = await _onboarding.GetAsync(onboardingId, ct);
        return app is { Kind: "BENEFICIARY" } ? app : null;
    }

    /// <summary>
    /// List beneficiary applications, optionally scoped to a parent tenant
    /// (accepts the parent's onboardingId OB-… or its candidateTenantId TEN-…).
    /// </summary>
    public Task<List<OnboardingApplicationEntity>> ListByTenantAsync(
        string? tenantId = null, string? state = null, int take = 100, CancellationToken ct = default)
        => _db.Applications
            .Where(a => a.Kind == "BENEFICIARY")
            .Where(a => tenantId == null
                        || a.ParentOnboardingId == tenantId
                        || _db.Applications.Any(p =>
                            p.OnboardingId == a.ParentOnboardingId && p.CandidateTenantId == tenantId))
            .Where(a => state == null || a.State == state.ToUpperInvariant())
            .OrderByDescending(a => a.CreatedAt).Take(Math.Clamp(take, 1, 500))
            .ToListAsync(ct);

    /// <summary>
    /// Direct state set for beneficiary domain transitions — records the
    /// OnboardingStateEventEntity + audit entry exactly as the engine's internal
    /// TransitionAsync does. Used for edges the provisioning-oriented FSM does
    /// not carry (APPROVED→ACTIVE for beneficiaries) and for domain aliases
    /// (block→RESTRICTED).
    /// </summary>
    private async Task<OnboardingApplicationEntity> ApplyTransitionAsync(
        OnboardingApplicationEntity app, string to, string actor, string reason, CancellationToken ct)
    {
        var from = app.State;
        app.State = to;
        app.UpdatedAt = DateTime.UtcNow;
        if (to == "ACTIVE") app.ActivatedAt = DateTime.UtcNow;
        _db.Set<OnboardingStateEventEntity>().Add(new OnboardingStateEventEntity
        {
            OnboardingId = app.OnboardingId, FromState = from, ToState = to,
            Reason = reason, Actor = actor, CorrelationId = app.CorrelationId
        });
        await _audit.LogAsync($"State:{to}", actor, app.CorrelationId,
            app.OnboardingId, app.CandidateTenantId, previousState: from, newState: to,
            detailJson: JsonSerializer.Serialize(new { reason }));
        await _db.SaveChangesAsync(ct);
        return app;
    }

    private static void RequireBeneficiary(OnboardingApplicationEntity app)
    {
        if (app.Kind != "BENEFICIARY")
            throw new InvalidOperationException(
                $"Onboarding '{app.OnboardingId}' is kind {app.Kind}, not BENEFICIARY.");
    }

    private static void RequireState(OnboardingApplicationEntity app, params string[] allowed)
    {
        if (!allowed.Contains(app.State))
            throw new InvalidOperationException(
                $"Beneficiary action not permitted in state {app.State} (allowed: {string.Join(", ", allowed)}).");
    }

    private static JsonObject? ParsePayload(string payloadJson)
    {
        try { return JsonNode.Parse(payloadJson) as JsonObject; }
        catch (JsonException) { return null; }
    }

    private static string? Str(JsonObject node, string path)
    {
        JsonNode? cur = node;
        foreach (var seg in path.Split('.'))
        {
            if (cur is not JsonObject o) return null;
            cur = o[seg];
        }
        return cur is JsonValue v && v.TryGetValue<string>(out var s) && !string.IsNullOrWhiteSpace(s)
            ? s.Trim()
            : null;
    }
}
