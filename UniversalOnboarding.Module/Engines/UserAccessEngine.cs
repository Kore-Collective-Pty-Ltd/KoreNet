using System.Text.Json;
using System.Text.Json.Nodes;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Engines;

/// <summary>
/// User access policy engine (§21) — pure and deterministic: no I/O, no clock,
/// no database. Owns the valid user-type set, the segregation-of-duties (SoD)
/// matrix, the MFA requirement rule and the access-review payload projection.
/// Static members only — the engine carries no state.
/// </summary>
public static class UserAccessEngine
{
    /// <summary>Valid user types (§21).</summary>
    public static readonly IReadOnlyList<string> ValidUserTypes = new[]
    {
        "employee", "administrator", "officer", "director",
        "contractor", "authorised_representative", "customer"
    };

    /// <summary>
    /// Segregation-of-duties matrix — a single user must never hold both sides
    /// of any pair. Symmetric; evaluated in declared order so results are
    /// deterministic.
    /// </summary>
    public static readonly IReadOnlyList<(string First, string Second)> SodMatrix = new[]
    {
        ("initiator", "approver"),
        ("payer", "reconciler"),
        ("admin", "auditor")
    };

    /// <summary>A detected SoD violation: the user holds both <paramref name="First"/> and <paramref name="Second"/>.</summary>
    public record SodConflict(string First, string Second);

    public static bool IsValidUserType(string? userType)
        => !string.IsNullOrWhiteSpace(userType) && ValidUserTypes.Any(
            t => string.Equals(t, userType.Trim(), StringComparison.OrdinalIgnoreCase));

    /// <summary>Normalise a role/group list: trim, drop blanks, distinct (case-insensitive).</summary>
    public static List<string> NormalizeNames(IEnumerable<string> names)
        => names.Where(n => !string.IsNullOrWhiteSpace(n))
            .Select(n => n.Trim())
            .Distinct(StringComparer.OrdinalIgnoreCase)
            .ToList();

    /// <summary>
    /// Evaluate roles against the SoD matrix. Returns every pair where the
    /// user holds both sides, in matrix order — deterministic.
    /// </summary>
    public static List<SodConflict> EvaluateSod(IEnumerable<string> roles)
    {
        var held = new HashSet<string>(NormalizeNames(roles), StringComparer.OrdinalIgnoreCase);
        return SodMatrix
            .Where(p => held.Contains(p.First) && held.Contains(p.Second))
            .Select(p => new SodConflict(p.First, p.Second))
            .ToList();
    }

    /// <summary>
    /// MFA is mandatory for administrators, privileged access, signing
    /// authority and approval authority. Fail-closed — any doubt requires MFA.
    /// </summary>
    public static bool RequireMfa(string userType, bool privilegedAccess,
        bool signingAuthority, bool approvalAuthority)
        => privilegedAccess || signingAuthority || approvalAuthority
           || string.Equals(userType.Trim(), "administrator", StringComparison.OrdinalIgnoreCase);

    /// <summary>Serialise conflicts for persistence / payload write-back.</summary>
    public static JsonArray ConflictsToJson(IEnumerable<SodConflict> conflicts)
        => new(conflicts.Select(c => (JsonNode?)new JsonObject
        {
            ["first"] = c.First, ["second"] = c.Second
        }).ToArray());

    /// <summary>
    /// Access-review payload — the projection a periodic access review
    /// certifies and the detail recorded on privileged-access audit events.
    /// Deterministic for a given profile state.
    /// </summary>
    public static JsonObject BuildAccessReview(UserProfileEntity profile)
        => new()
        {
            ["profileId"] = profile.ProfileId,
            ["onboardingId"] = profile.OnboardingId,
            ["userType"] = profile.UserType,
            ["displayName"] = profile.DisplayName,
            ["upn"] = profile.Upn,
            ["koreIdRef"] = profile.KoreIdRef,
            ["roles"] = SafeParse(profile.RolesJson),
            ["groups"] = SafeParse(profile.GroupsJson),
            ["mfaRequired"] = profile.MfaRequired,
            ["passkeyEnrolled"] = profile.PasskeyEnrolled,
            ["signingAuthority"] = profile.SigningAuthority,
            ["approvalAuthority"] = profile.ApprovalAuthority,
            ["transactionLimitMinor"] = profile.TransactionLimitMinor,
            ["currency"] = profile.Currency,
            ["privilegedAccess"] = profile.PrivilegedAccess,
            ["sodConflicts"] = SafeParse(profile.SodConflictsJson),
            ["trainingAssigned"] = profile.TrainingAssigned
        };

    private static JsonNode SafeParse(string json)
    {
        try { return JsonNode.Parse(json) ?? new JsonArray(); }
        catch (JsonException) { return new JsonArray(); }
    }
}
