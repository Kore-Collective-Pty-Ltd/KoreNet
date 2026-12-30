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
