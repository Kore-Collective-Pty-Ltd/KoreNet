using System.Text.Json;
using System.Text.Json.Nodes;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Services;

/// <summary>
/// Vendor onboarding domain service (§19). Wraps the universal engine with
/// vendor-specific validation, tier classification, required-review derivation
/// and review recording. Supports BOTH public_portal self-service initiation
/// and internal initiation (tenant_admin / crm / admin / superadmin …).
/// Reviews are recorded into payload.reviews[]; every material change is
/// audit-fabric logged with the application correlation id.
/// </summary>
public class VendorService : IScopedService
{
    private static readonly VendorAssessmentEngine Engine = new();

    /// <summary>Channels allowed to initiate vendor onboarding (§19).</summary>
    private static readonly HashSet<string> AllowedChannels = new(StringComparer.OrdinalIgnoreCase)
    {
        "public_portal", "admin", "superadmin", "tenant_admin", "crm",
        "internal", "bulk", "assisted", "relationship_manager",
        "partner_referral", "invitation"
    };

    private static readonly Dictionary<VendorAssessmentEngine.VendorTier, string> RiskTierMap = new()
    {
        [VendorAssessmentEngine.VendorTier.Strategic] = "HIGH",
        [VendorAssessmentEngine.VendorTier.Critical] = "HIGH",
        [VendorAssessmentEngine.VendorTier.High] = "MEDIUM",
        [VendorAssessmentEngine.VendorTier.Medium] = "LOW",
        [VendorAssessmentEngine.VendorTier.Low] = "LOW"
    };

    private static readonly string[] ReviewOutcomes = { "pass", "fail", "conditional" };

    private readonly OnboardingDbContext _db;
    private readonly OnboardingService _onboarding;
    private readonly OnboardingStateMachine _fsm;
    private readonly AuditFabric _audit;

    public VendorService(
        OnboardingDbContext db,
        OnboardingService onboarding,
        OnboardingStateMachine fsm,
        AuditFabric audit)
    {
        _db = db; _onboarding = onboarding; _fsm = fsm; _audit = audit;
    }

    public record VendorReviewsStatus(
        List<string> Required, List<string> Completed, List<string> Missing, bool AllPassed);

    /// <summary>
    /// Initiate vendor onboarding (§19). Validates the payload, classifies the
    /// vendor tier, stores vendorTier + requiredReviews + completenessScore in
    /// the payload, maps the app risk tier and initiates through the universal
    /// engine as kind VENDOR / subtype {tier}.
    /// </summary>
    public async Task<OnboardingApplicationEntity> InitiateAsync(
        JsonObject payload, string actor, string entryChannel = "public_portal",
        string? parentOnboardingId = null, string? idempotencyKey = null,
        CancellationToken ct = default)
    {
        var channel = (entryChannel ?? "public_portal").Trim().ToLowerInvariant();
        if (!AllowedChannels.Contains(channel))
            throw new ArgumentException(
                $"Entry channel '{entryChannel}' is not permitted for vendor onboarding. " +
                $"Allowed: {string.Join(", ", AllowedChannels.Order())}.");

        var errors = Engine.ValidatePayload(payload);
        if (errors.Count > 0)
            throw new ArgumentException($"Vendor payload invalid: {string.Join("; ", errors)}");

        var tier = Engine.ClassifyTier(payload, payload["reviewScores"] as JsonObject);
        var requiredReviews = Engine.RequiredReviews(tier, payload);

        payload["vendorTier"] = tier.ToString().ToLowerInvariant();
        payload["requiredReviews"] = new JsonArray(requiredReviews.Select(r => (JsonNode)r).ToArray());
        payload["completenessScore"] = Engine.CompletenessScore(payload);
        payload["reviews"] ??= new JsonArray();

        var legalName = payload["legalName"]?.GetValue<string>()
            ?? payload["identity"]?["legalName"]?.GetValue<string>() ?? "vendor";
        var jurisdiction = payload["jurisdictions"] is JsonArray js && js.Count > 0
            ? js[0]?.GetValue<string>() ?? string.Empty
            : payload["jurisdiction"]?.GetValue<string>() ?? string.Empty;

        var app = await _onboarding.InitiateAsync(new OnboardingService.InitiateRequest(
            Kind: "VENDOR",
            Subtype: tier.ToString().ToLowerInvariant(),
            EntityName: legalName.Trim(),
            Jurisdiction: jurisdiction,
            EntryChannel: channel,
            TemplateKey: null,
            Payload: payload,
            ParentOnboardingId: parentOnboardingId,
            IdempotencyKey: idempotencyKey,
            Actor: actor), ct);

        app.RiskTier = RiskTierMap[tier];
        await _audit.LogAsync("VendorInitiated", actor, app.CorrelationId,
            app.OnboardingId, app.CandidateTenantId,
            detailJson: JsonSerializer.Serialize(new
            {
                vendorTier = tier.ToString().ToLowerInvariant(),
                app.RiskTier, channel, requiredReviews,
                completenessScore = payload["completenessScore"]!.GetValue<int>()
            }));
        await _db.SaveChangesAsync(ct);
        return app;
    }

    /// <summary>
    /// Record a vendor review outcome (§19): kyv | sanctions | compliance |
    /// security_review | third_party_risk | privacy_review with outcome
    /// pass | fail | conditional. Appends to payload.reviews[].
    /// A fail drives the application toward REMEDIATION when the state machine
    /// permits and audits VendorReviewFailed; when every required review has a
    /// passing outcome the first time, VendorReviewsComplete is audited.
    /// </summary>
    public async Task<VendorReviewsStatus> RecordReviewAsync(
        string onboardingId, string reviewType, string outcome,
        string reviewer, string? notes = null, CancellationToken ct = default)
    {
        var app = await RequireVendorAsync(onboardingId, ct);

        var type = (reviewType ?? string.Empty).Trim().ToLowerInvariant();
        if (!VendorAssessmentEngine.AllReviewTypes.Contains(type))
            throw new ArgumentException(
                $"Unknown vendor review type '{reviewType}'. " +
                $"Expected one of: {string.Join(", ", VendorAssessmentEngine.AllReviewTypes)}.");

        var result = (outcome ?? string.Empty).Trim().ToLowerInvariant();
        if (!ReviewOutcomes.Contains(result))
            throw new ArgumentException(
                $"Outcome must be one of: {string.Join(", ", ReviewOutcomes)}.");

        var payload = JsonNode.Parse(app.PayloadJson) as JsonObject ?? new JsonObject();
        var before = Status(payload);
        if (payload["reviews"] is not JsonArray reviews)
        {
            reviews = new JsonArray();
            payload["reviews"] = reviews;
        }

        reviews.Add(new JsonObject
        {
            ["type"] = type,
            ["outcome"] = result,
            ["reviewer"] = reviewer,
            ["notes"] = notes ?? string.Empty,
            ["at"] = DateTime.UtcNow.ToString("O")
        });
        app.PayloadJson = payload.ToJsonString();
        app.UpdatedAt = DateTime.UtcNow;

        // Normalized reporting copy — relational stores only; the payload
        // reviews[] array remains the system of record.
        if (_db.Database.IsSqlServer())
        {
            await _db.Database.ExecuteSqlInterpolatedAsync($@"
                INSERT INTO vendor.reviews
                    (review_id, onboarding_id, review_type, outcome, reviewer, notes, correlation_id, recorded_at)
                VALUES
                    ({Guid.NewGuid()}, {app.OnboardingId}, {type}, {result}, {reviewer},
                     {notes ?? string.Empty}, {app.CorrelationId}, {DateTime.UtcNow})", ct);
        }

        await _audit.LogAsync("VendorReviewRecorded", reviewer, app.CorrelationId,
            app.OnboardingId, app.CandidateTenantId,
            detailJson: JsonSerializer.Serialize(new { type, outcome = result, notes }));

        var after = Status(payload);

        if (result == "fail")
        {
            await _audit.LogAsync("VendorReviewFailed", reviewer, app.CorrelationId,
                app.OnboardingId, app.CandidateTenantId,
                detailJson: JsonSerializer.Serialize(new { type, notes }));
            if (_fsm.CanTransition(app.State, "REMEDIATION"))
                await _onboarding.TransitionAsync(app, "REMEDIATION", reviewer,
                    $"vendor review '{type}' failed", ct);
        }

        if (after.AllPassed && !before.AllPassed)
        {
            await _audit.LogAsync("VendorReviewsComplete", reviewer, app.CorrelationId,
                app.OnboardingId, app.CandidateTenantId,
                detailJson: JsonSerializer.Serialize(new { required = after.Required }));
        }

        await _db.SaveChangesAsync(ct);
        return after;
    }

    /// <summary>Review battery status for the case (§19).</summary>
    public async Task<VendorReviewsStatus> ReviewsStatusAsync(
        string onboardingId, CancellationToken ct = default)
    {
        var app = await RequireVendorAsync(onboardingId, ct);
        var payload = JsonNode.Parse(app.PayloadJson) as JsonObject ?? new JsonObject();
        return Status(payload);
    }

    /// <summary>Fetch a vendor application (onboardingId or candidateTenantId).</summary>
    public async Task<OnboardingApplicationEntity?> GetAsync(
        string onboardingId, CancellationToken ct = default)
    {
        var app = await _onboarding.GetAsync(onboardingId, ct);
        return app is { Kind: "VENDOR" } ? app : null;
    }

    /// <summary>List vendor applications, optionally filtered by tier.</summary>
    public Task<List<OnboardingApplicationEntity>> ListAsync(
        string? tier = null, int take = 100, CancellationToken ct = default)
        => _db.Applications
            .Where(a => a.Kind == "VENDOR")
            .Where(a => tier == null || a.Subtype == tier.ToLowerInvariant())
            .OrderByDescending(a => a.CreatedAt)
            .Take(Math.Clamp(take, 1, 500))
            .ToListAsync(ct);

    private async Task<OnboardingApplicationEntity> RequireVendorAsync(
        string onboardingId, CancellationToken ct)
    {
        var app = await _onboarding.RequireAsync(onboardingId, ct);
        if (app.Kind != "VENDOR")
            throw new InvalidOperationException(
                $"Onboarding '{onboardingId}' is a {app.Kind} case, not VENDOR.");
        return app;
    }

    /// <summary>
    /// Compute review status from the payload. Completed = a review type with at
    /// least one recorded outcome; allPassed = every required review recorded
    /// and no required review's latest outcome is 'fail' ('conditional' passes).
    /// </summary>
    private static VendorReviewsStatus Status(JsonObject payload)
    {
        var required = payload["requiredReviews"] is JsonArray req
            ? req.Select(r => r?.GetValue<string>()).Where(s => s is not null)
                .Select(s => s!.ToLowerInvariant()).ToList()
            : new List<string>();

        var latest = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        if (payload["reviews"] is JsonArray reviews)
        {
            foreach (var r in reviews.OfType<JsonObject>())
            {
                var type = r["type"]?.GetValue<string>()?.ToLowerInvariant();
                var outcome = r["outcome"]?.GetValue<string>()?.ToLowerInvariant();
                if (type is not null && outcome is not null)
                    latest[type] = outcome; // array order = chronological; last wins
            }
        }

        var completed = required.Where(latest.ContainsKey).ToList();
        var missing = required.Where(t => !latest.ContainsKey(t)).ToList();
        var allPassed = required.Count > 0
            && missing.Count == 0
            && required.All(t => latest[t] is "pass" or "conditional");
        return new VendorReviewsStatus(required, completed, missing, allPassed);
    }
}
