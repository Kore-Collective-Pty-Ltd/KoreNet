using KoreNetMobileApp.Models;

namespace KoreNetMobileApp.Services.Api;

// Display only. The API authorises each request independently.
internal sealed record MobileSsoProfile(string? Email, string? Name, string? ObjectId,
    string? AuthenticationMethod, string[]? Roles, MobilePermissions? Permissions)
{
    public UserProfile? ToUser()
    {
        if (AuthenticationMethod != "azure_ad_sso" || string.IsNullOrWhiteSpace(Email) ||
            !Guid.TryParse(ObjectId, out var oid) || oid == Guid.Empty || Permissions is null)
            return null;
        return new UserProfile
        {
            Id = oid, Email = Email, Name = Name ?? Email,
            Role = Permissions.IsSuperAdmin ? "SuperAdmin" : Roles?.FirstOrDefault(role => !string.Equals(role, "superadmin", StringComparison.OrdinalIgnoreCase)) ?? "User",
            IsSuperAdmin = Permissions.IsSuperAdmin
        };
    }
}

internal sealed record MobilePermissions(bool IsSuperAdmin);
internal sealed record MobileVoteReceipt(string? RequestId, string? Status);

internal sealed record MobileInbox(bool Success, int? Count, List<MobilePendingRequest?>? Approvals)
{
    public static ApiResult<List<ApprovalItem>> Read(MobileInbox? inbox)
    {
        static ApiResult<List<ApprovalItem>> Invalid() => ApiResult<List<ApprovalItem>>.Fail(
            new KoreNetError(ApiErrorKind.Server, "Invalid scoped inbox",
                "The approvals response was incomplete. Refresh before deciding."));

        if (inbox is not { Success: true, Approvals: { } rows } || rows.Count != inbox.Count)
            return Invalid();

        var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var items = new List<ApprovalItem>();
        foreach (var row in rows)
        {
            if (row is null || !ValidId(row.RequestId) || !seen.Add(row.RequestId) ||
                row.Amount is null || string.IsNullOrWhiteSpace(row.Currency) ||
                row.RequiredVotes is not > 0 || row.CurrentVotes is not >= 0)
                return Invalid();
            items.Add(new ApprovalItem
            {
                Id = row.RequestId, SubjectType = row.PaymentType ?? "Payment",
                SubjectId = string.IsNullOrWhiteSpace(row.PaymentId) ? row.RequestId : row.PaymentId,
                Amount = row.Amount, Currency = row.Currency, Beneficiary = row.ToAddress,
                InitiatedBy = row.InitiatedBy, RequestedAt = row.CreatedAt, ExpiresAt = row.ExpiresAt,
                ApprovalsRecorded = row.CurrentVotes.Value, ApprovalsRequired = row.RequiredVotes.Value
            });
        }
        return ApiResult<List<ApprovalItem>>.Ok(items);
    }

    private static bool ValidId(string id) =>
        !string.IsNullOrWhiteSpace(id) && id.Length <= 200 && id == id.Trim() &&
        id is not ("." or "..") && !id.Any(c => char.IsControl(c) || c is '/' or '\\' or '%');

    public static string? DecisionPath(string id, bool approve) =>
        ValidId(id) ? $"approvals/{Uri.EscapeDataString(id)}/{(approve ? "approve" : "reject")}" : null;
}

internal sealed record MobilePendingRequest(string RequestId, string? PaymentId, string? PaymentType,
    decimal? Amount, string? Currency, string? ToAddress, string? InitiatedBy,
    DateTimeOffset CreatedAt, DateTimeOffset? ExpiresAt, int? CurrentVotes, int? RequiredVotes);

internal static class OrganisationScope
{
    public const string Empty = "No organisations were returned for this sign-in. Check the account shown in Settings and ask support to verify its organisation assignments.";
    public const string Invalid = "The organisation list was incomplete. Refresh organisations before selecting one.";

    public static string? Validate(IReadOnlyList<OrganisationContext>? rows)
    {
        if (rows is null) return Invalid;
        if (rows.Count == 0) return Empty;
        var ids = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (var row in rows)
        {
            if (row is null || string.IsNullOrWhiteSpace(row.Id) || row.Id != row.Id.Trim() ||
                row.Id.Any(char.IsControl) || !ids.Add(row.Id) || string.IsNullOrWhiteSpace(row.LegalName))
                return Invalid;
        }
        return null;
    }

    // Never guess between organisations or silently switch when a saved
    // assignment is revoked. The caller has already validated the list.
    public static OrganisationContext? Restore(IReadOnlyList<OrganisationContext> rows, string? savedId) =>
        savedId is null ? (rows.Count == 1 ? rows[0] : null) :
            rows.FirstOrDefault(row => string.Equals(row.Id, savedId, StringComparison.Ordinal));

    public static bool Matches(string? originalId, string? currentId) =>
        string.Equals(originalId, currentId, StringComparison.Ordinal);

    public static string Failure(KoreNetError? error)
    {
        if (error is null) return "Could not load organisations.";
        if (error.Kind != ApiErrorKind.Forbidden) return error.UserMessage;
        var reference = string.IsNullOrWhiteSpace(error.ReferenceId) ? "" : $" Reference: {error.ReferenceId}";
        return "The identity service denied access to the organisation list." + reference;
    }
}
