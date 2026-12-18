using System.Text.Json;
using System.Text.Json.Nodes;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Services;

/// <summary>
/// User onboarding domain service (§21) — drives the USER kind through the
/// universal engine and materialises a <see cref="UserProfileEntity"/> per
/// application. Enforces segregation of duties, MFA forcing, privileged-access
/// fail-closed semantics and Academy training auto-assignment. KoreID is an
/// integration seam (payload.koreIdRef) — the module records the reference,
/// it does not own the identity provider.
/// </summary>
public class UserOnboardingService : IScopedService
{
    private static readonly JsonSerializerOptions JsonOpts = new(JsonSerializerDefaults.Web);

    private readonly OnboardingDbContext _db;
    private readonly OnboardingService _onboarding;
    private readonly AuditFabric _audit;

    public UserOnboardingService(OnboardingDbContext db, OnboardingService onboarding, AuditFabric audit)
    {
        _db = db; _onboarding = onboarding; _audit = audit;
    }

    /// <summary>
    /// Initiate a USER-kind onboarding and create the user profile.
    /// SoD conflicts are written back to the payload and raise the risk tier
    /// (MEDIUM; CRITICAL when combined with privileged access). The engine
    /// forces MFA for administrator/privileged/signing/approval profiles, and
    /// privileged access is refused outright when MFA is explicitly disabled —
    /// fail closed, never downgraded.
    /// </summary>
    public async Task<(OnboardingApplicationEntity App, UserProfileEntity Profile)> InitiateAsync(
        JsonObject payload, string actor, string? parentTenantId = null, CancellationToken ct = default)
    {
        var userType = (Str(payload, "userType") ?? string.Empty).Trim().ToLowerInvariant();
        if (!UserAccessEngine.IsValidUserType(userType))
            throw new ArgumentException(
                $"Unknown user type '{Str(payload, "userType")}'. " +
                $"Valid: {string.Join(", ", UserAccessEngine.ValidUserTypes)}.");

        var displayName = (Str(payload, "displayName") ?? string.Empty).Trim();
        if (displayName.Length == 0)
            throw new ArgumentException("payload.displayName is required.");
        var upn = (Str(payload, "upn") ?? string.Empty).Trim();
        if (upn.Length == 0)
            throw new ArgumentException("payload.upn is required.");

        var roles = StringList(payload, "roles");
        var groups = StringList(payload, "groups");
        var privileged = Bool(payload, "privilegedAccess") == true;
        var signing = Bool(payload, "signingAuthority") == true;
        var approval = Bool(payload, "approvalAuthority") == true;
        var explicitMfa = Bool(payload, "mfaRequired");
        var limit = Long(payload, "transactionLimitMinor");
        if (limit < 0)
            throw new ArgumentException("payload.transactionLimitMinor must be >= 0.");
        var currency = (Str(payload, "currency") ?? "ZAR").Trim().ToUpperInvariant();
        if (currency.Length is 0 or > 8)
            throw new ArgumentException("payload.currency must be 1–8 characters.");

        var conflicts = UserAccessEngine.EvaluateSod(roles);
        var mfaRequired = UserAccessEngine.RequireMfa(userType, privileged, signing, approval)
                          || explicitMfa == true;

        // Fail closed: privileged access is never provisioned while MFA is off.
        // An explicit mfaRequired=false on a privileged request is rejected, not downgraded.
        if (privileged && (explicitMfa == false || !mfaRequired))
            throw new InvalidOperationException(
                "privileged_access requires mfa_required=true; refusing to fail open.");

        // Write computed controls back into the application payload (§21).
        var appPayload = (JsonObject)payload.DeepClone();
        appPayload["userType"] = userType;
        appPayload["roles"] = ToJsonArray(roles);
        appPayload["groups"] = ToJsonArray(groups);
        appPayload["mfaRequired"] = mfaRequired;
        appPayload["sodConflicts"] = UserAccessEngine.ConflictsToJson(conflicts);

        var app = await _onboarding.InitiateAsync(new OnboardingService.InitiateRequest(
            Kind: "USER", Subtype: userType, EntityName: displayName,
            Jurisdiction: Str(payload, "jurisdiction"),
            EntryChannel: Str(payload, "entryChannel") ?? "admin",
            TemplateKey: null, Payload: appPayload,
            ParentOnboardingId: parentTenantId,
            IdempotencyKey: Str(payload, "idempotencyKey"), Actor: actor), ct);

        // Idempotent replay: the application already carries a profile.
        var existing = await _db.Set<UserProfileEntity>()
            .FirstOrDefaultAsync(p => p.OnboardingId == app.OnboardingId, ct);
        if (existing is not null) return (app, existing);

        app.RiskTier = conflicts.Count > 0
            ? (privileged ? "CRITICAL" : "MEDIUM")
            : app.RiskTier;
        app.UpdatedAt = DateTime.UtcNow;

        var profile = new UserProfileEntity
        {
            OnboardingId = app.OnboardingId,
            UserType = userType,
            DisplayName = displayName,
            Upn = upn,
            KoreIdRef = Str(payload, "koreIdRef") ?? string.Empty,
            RolesJson = JsonSerializer.Serialize(roles, JsonOpts),
            GroupsJson = JsonSerializer.Serialize(groups, JsonOpts),
            MfaRequired = mfaRequired,
            PasskeyEnrolled = Bool(payload, "passkeyEnrolled") == true,
            SigningAuthority = signing,
            ApprovalAuthority = approval,
            TransactionLimitMinor = limit,
            Currency = currency,
            PrivilegedAccess = privileged,
            SodConflictsJson = UserAccessEngine.ConflictsToJson(conflicts).ToJsonString(),
            TrainingAssigned = Bool(payload, "autoAssignTraining") != false
        };
        _db.Set<UserProfileEntity>().Add(profile);

        await _audit.LogAsync("UserProfileCreated", actor, app.CorrelationId,
            app.OnboardingId, app.CandidateTenantId, entityRef: profile.ProfileId.ToString(),
            detailJson: JsonSerializer.Serialize(new
            {
                userType, upn, profile.KoreIdRef, mfaRequired,
                privileged, signing, approval, profile.TrainingAssigned
            }));
        if (conflicts.Count > 0)
            await _audit.LogAsync("SoDConflictDetected", actor, app.CorrelationId,
                app.OnboardingId, app.CandidateTenantId, entityRef: profile.ProfileId.ToString(),
                detailJson: profile.SodConflictsJson);
        if (privileged)
            await _audit.LogAsync("PrivilegedAccessGranted", actor, app.CorrelationId,
                app.OnboardingId, app.CandidateTenantId, entityRef: profile.ProfileId.ToString(),
                detailJson: UserAccessEngine.BuildAccessReview(profile).ToJsonString());

        await _db.SaveChangesAsync(ct);
        return (app, profile);
    }

    /// <summary>
    /// Replace the role set and re-evaluate segregation of duties.
    /// Request shape: { roles[], approvedBy?, privilegedAccess? }.
    /// Privileged escalation requires request.approvedBy — no unaudited
    /// privileged changes; grants and conflicts are audit-logged.
    /// </summary>
    public async Task<UserProfileEntity> UpdateRolesAsync(
        string onboardingId, JsonObject request, string actor, CancellationToken ct = default)
    {
        var app = await _onboarding.RequireAsync(onboardingId, ct);
        var profile = await _db.Set<UserProfileEntity>()
            .FirstOrDefaultAsync(p => p.OnboardingId == app.OnboardingId, ct)
            ?? throw new KeyNotFoundException($"User profile for onboarding '{onboardingId}' not found.");

        var roles = StringList(request, "roles");
        var conflicts = UserAccessEngine.EvaluateSod(roles);
        var approvedBy = Str(request, "approvedBy");
        var privilegedRequested = Bool(request, "privilegedAccess") == true;
        var privilegedRevoked = Bool(request, "privilegedAccess") == false && profile.PrivilegedAccess;
        var privilegedEscalation = privilegedRequested && !profile.PrivilegedAccess;

        if (privilegedEscalation && string.IsNullOrWhiteSpace(approvedBy))
            throw new InvalidOperationException(
                "Privileged access escalation requires request.approvedBy — " +
                "no unaudited privileged changes.");

        profile.RolesJson = JsonSerializer.Serialize(roles, JsonOpts);
        profile.SodConflictsJson = UserAccessEngine.ConflictsToJson(conflicts).ToJsonString();
        if (privilegedRequested)
        {
            profile.PrivilegedAccess = true;
            profile.MfaRequired = true; // privileged never persists without MFA
        }
        else if (privilegedRevoked)
        {
            profile.PrivilegedAccess = false;
        }
        profile.UpdatedAt = DateTime.UtcNow;

        app.RiskTier = conflicts.Count > 0
            ? (profile.PrivilegedAccess ? "CRITICAL" : "MEDIUM")
            : "LOW";
        app.UpdatedAt = DateTime.UtcNow;

        var appPayload = TemplateResolver.ParseObject(app.PayloadJson);
        appPayload["roles"] = ToJsonArray(roles);
        appPayload["sodConflicts"] = UserAccessEngine.ConflictsToJson(conflicts);
        app.PayloadJson = appPayload.ToJsonString();

        await _audit.LogAsync("UserRolesUpdated", actor, app.CorrelationId,
            app.OnboardingId, app.CandidateTenantId, entityRef: profile.ProfileId.ToString(),
            detailJson: JsonSerializer.Serialize(new { roles, conflicts, approvedBy }));
        if (conflicts.Count > 0)
            await _audit.LogAsync("SoDConflictDetected", actor, app.CorrelationId,
                app.OnboardingId, app.CandidateTenantId, entityRef: profile.ProfileId.ToString(),
                detailJson: profile.SodConflictsJson);
        if (privilegedEscalation)
            await _audit.LogAsync("PrivilegedAccessGranted", actor, app.CorrelationId,
                app.OnboardingId, app.CandidateTenantId, entityRef: profile.ProfileId.ToString(),
                actorRole: approvedBy,
                detailJson: UserAccessEngine.BuildAccessReview(profile).ToJsonString());
        if (privilegedRevoked)
            await _audit.LogAsync("PrivilegedAccessRevoked", actor, app.CorrelationId,
                app.OnboardingId, app.CandidateTenantId, entityRef: profile.ProfileId.ToString(),
                detailJson: JsonSerializer.Serialize(new { approvedBy }));

        await _db.SaveChangesAsync(ct);
        return profile;
    }

    public Task<UserProfileEntity?> ProfileAsync(string onboardingId, CancellationToken ct = default)
        => _db.Set<UserProfileEntity>().FirstOrDefaultAsync(p => p.OnboardingId == onboardingId, ct);

    public Task<List<UserProfileEntity>> ListAsync(
        string? userType = null, int take = 100, CancellationToken ct = default)
        => _db.Set<UserProfileEntity>()
            .Where(p => userType == null ||
                        p.UserType == userType.Trim().ToLowerInvariant())
            .OrderByDescending(p => p.CreatedAt).Take(Math.Clamp(take, 1, 500))
            .ToListAsync(ct);

    // ---------- payload accessors ----------

    private static string? Str(JsonObject o, string key)
        => o[key] is JsonValue v && v.TryGetValue<string>(out var s) ? s : null;

    private static bool? Bool(JsonObject o, string key)
        => o[key] is JsonValue v && v.TryGetValue<bool>(out var b) ? b : null;

    private static long Long(JsonObject o, string key)
    {
        if (o[key] is not JsonValue v) return 0;
        if (v.TryGetValue<long>(out var l)) return l;
        if (v.TryGetValue<int>(out var i)) return i;
        if (v.TryGetValue<double>(out var d)) return (long)d;
        if (v.TryGetValue<string>(out var s) && long.TryParse(s, out var parsed)) return parsed;
        return 0;
    }

    private static List<string> StringList(JsonObject o, string key)
        => o[key] is JsonArray arr
            ? UserAccessEngine.NormalizeNames(arr.Select(n =>
                n is JsonValue v && v.TryGetValue<string>(out var s) ? s ?? string.Empty : string.Empty))
            : new List<string>();

    private static JsonArray ToJsonArray(IEnumerable<string> items)
        => new(items.Select(i => (JsonNode?)JsonValue.Create(i)).ToArray());
}
