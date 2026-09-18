using System.Numerics;

namespace KoreNet.API.Services;

/// <summary>
/// Human approval bands from DA-HVP-001-PROD. The maker is the authenticated
/// originator, so RequiredApprovalCount is the number of additional human votes.
/// This policy is independent of agent/runbook execution controls.
/// </summary>
public static class DelegatedAuthorityApprovalPolicy
{
    public const string CheckerRole = "CHECKER";
    public const string Releaser1Role = "RELEASER-1";
    public const string Releaser2Role = "RELEASER-2";
    public const string ComplianceRole = "COMPLIANCE";
    public const string CfoRole = "CFO";
    public const decimal ProposedMakerOnlyLimitGbp = 200_000_000m;

    public static GbpValuationProposalAssessment AssessQuotedGbpProposal(
        string tenantId,
        string assetId,
        decimal quantity,
        GbpValuationQuote quote,
        DateTimeOffset evaluatedAt,
        TimeSpan maximumQuoteAge)
    {
        ArgumentNullException.ThrowIfNull(quote);
        ArgumentException.ThrowIfNullOrWhiteSpace(tenantId);
        ArgumentException.ThrowIfNullOrWhiteSpace(assetId);
        ArgumentException.ThrowIfNullOrWhiteSpace(quote.QuoteId);
        ArgumentException.ThrowIfNullOrWhiteSpace(quote.Source);
        if (!string.Equals(tenantId, quote.TenantId, StringComparison.Ordinal) ||
            !string.Equals(assetId, quote.AssetId, StringComparison.Ordinal))
            throw new ArgumentException("Quote tenant and asset must match the transaction exactly.", nameof(quote));
        if (quote.QuoteCurrency != "GBP")
            throw new ArgumentException("Quote must express GBP per one asset unit.", nameof(quote));
        if (quantity <= 0 || quote.GbpPerUnit <= 0)
            throw new ArgumentOutOfRangeException(nameof(quantity), "Quantity and GBP-per-unit rate must be positive.");
        if (maximumQuoteAge <= TimeSpan.Zero)
            throw new ArgumentOutOfRangeException(nameof(maximumQuoteAge), "Maximum quote age must be positive.");
        if (quote.ObservedAt > evaluatedAt || evaluatedAt - quote.ObservedAt > maximumQuoteAge ||
            quote.ExpiresAt <= quote.ObservedAt || evaluatedAt >= quote.ExpiresAt)
            throw new ArgumentException("Quote is future-dated, stale, expired or has an invalid validity interval.", nameof(quote));
        if (assetId == "GBP" && quote.GbpPerUnit != 1m)
            throw new ArgumentException("GBP valuation requires a unit rate of one.", nameof(quote));

        var amountGbp = MultiplyExact(quantity, quote.GbpPerUnit);
        return new GbpValuationProposalAssessment(
            quantity, quote, evaluatedAt, maximumQuoteAge, AssessGbpProposal(amountGbp));
    }

    private static decimal MultiplyExact(decimal quantity, decimal rate)
    {
        var quantityBits = decimal.GetBits(quantity);
        var rateBits = decimal.GetBits(rate);
        var quantityCoefficient = (BigInteger)(uint)quantityBits[0] |
            ((BigInteger)(uint)quantityBits[1] << 32) | ((BigInteger)(uint)quantityBits[2] << 64);
        var rateCoefficient = (BigInteger)(uint)rateBits[0] |
            ((BigInteger)(uint)rateBits[1] << 32) | ((BigInteger)(uint)rateBits[2] << 64);
        var product = quantityCoefficient * rateCoefficient;
        var scale = ((quantityBits[3] >> 16) & 0xff) + ((rateBits[3] >> 16) & 0xff);
        while (scale > 0 && product % 10 == 0)
        {
            product /= 10;
            scale--;
        }
        if (scale > 28 || product > (BigInteger.One << 96) - 1)
            throw new OverflowException("GBP valuation cannot be represented exactly as a decimal; rounding is forbidden.");

        return new decimal(
            unchecked((int)(uint)(product & uint.MaxValue)),
            unchecked((int)(uint)((product >> 32) & uint.MaxValue)),
            unchecked((int)(uint)((product >> 64) & uint.MaxValue)),
            false,
            (byte)scale);
    }

    public static GbpApprovalProposalAssessment AssessGbpProposal(decimal amountGbp)
    {
        if (amountGbp <= 0)
            throw new ArgumentOutOfRangeException(nameof(amountGbp), "GBP equivalent must be positive.");

        return new GbpApprovalProposalAssessment(
            amountGbp,
            amountGbp > ProposedMakerOnlyLimitGbp ? 1 : 0);
    }

    private static readonly IReadOnlyDictionary<string, string[]> RoleAliases =
        new Dictionary<string, string[]>(StringComparer.OrdinalIgnoreCase)
        {
            [CheckerRole] = [CheckerRole, "APPROVER_TREASURY", "release.conditional"],
            [Releaser1Role] = [Releaser1Role, "release.conditional"],
            [Releaser2Role] = [Releaser2Role, "release.execute"],
            [ComplianceRole] = [ComplianceRole, "APPROVER_COMPLIANCE", "compliance.execute", "ComplianceOfficer"],
            [CfoRole] = [CfoRole]
        };

    public static DelegatedAuthorityApprovalBand Resolve(decimal amountZar)
    {
        if (amountZar <= 0)
            throw new ArgumentOutOfRangeException(nameof(amountZar), "Approval value must be positive.");

        return amountZar switch
        {
            <= 1_000_000m => new("B1", 1, [CheckerRole], false),
            <= 10_000_000m => new("B2", 2, [CheckerRole, Releaser1Role], false),
            <= 25_000_000m => new("B3", 2, [CheckerRole, Releaser2Role], false),
            <= 50_000_000m => new("B3-X", 3, [CheckerRole, Releaser2Role, ComplianceRole], true),
            _ => new("B4", 4, [CheckerRole, Releaser2Role, ComplianceRole, CfoRole], true)
        };
    }

    public static string? MatchRequiredRole(
        IEnumerable<string> requiredRoles,
        IEnumerable<string> actorRoles,
        IEnumerable<string>? occupiedRoles = null)
    {
        var actorSet = new HashSet<string>(actorRoles, StringComparer.OrdinalIgnoreCase);
        var occupiedSet = new HashSet<string>(
            occupiedRoles ?? Array.Empty<string>(),
            StringComparer.OrdinalIgnoreCase);

        return requiredRoles.FirstOrDefault(requiredRole =>
            !occupiedSet.Contains(requiredRole) &&
            RoleAliases.TryGetValue(requiredRole, out var aliases) &&
            aliases.Any(actorSet.Contains));
    }

    public static void EnsureMakerCheckerSeparation(string makerId, string actorId)
    {
        if (string.IsNullOrWhiteSpace(makerId) || string.IsNullOrWhiteSpace(actorId) ||
            !string.Equals(makerId, makerId.Trim(), StringComparison.Ordinal) ||
            !string.Equals(actorId, actorId.Trim(), StringComparison.Ordinal))
            throw new UnauthorizedAccessException("Canonical maker and checker identities are required");

        if (string.Equals(makerId, actorId, StringComparison.OrdinalIgnoreCase))
            throw new UnauthorizedAccessException("The maker cannot approve or reject their own request");
    }
}

public sealed record DelegatedAuthorityApprovalBand(
    string BandId,
    int RequiredApprovalCount,
    string[] RequiredApproverRoles,
    bool ComplianceSignOffRequired);

public sealed record GbpApprovalProposalAssessment(
    decimal SuppliedGbpEquivalent,
    int RequiredAdditionalCheckerCount)
{
    public string PolicyStatus => "PROPOSED_NOT_ACTIVE";
    public string ReferenceCurrency => "GBP";
    public string Scope => "PER_TRANSACTION";
    public decimal MakerOnlyLimit => DelegatedAuthorityApprovalPolicy.ProposedMakerOnlyLimitGbp;
    public bool LimitInclusive => true;
    public bool RequiresDistinctChecker => RequiredAdditionalCheckerCount > 0;
    public bool ValuationVerified => false;
    public bool CheckerIdentityVerified => false;
    public bool FinancialExecution => false;
    public IReadOnlyList<string> ProposedCheckerNames { get; } = Array.AsReadOnly(
        new[] { "Guy", "Millicent", "Bryan", "Buddy", "Zaheer" });
}

public sealed record GbpValuationQuote(
    string TenantId,
    string AssetId,
    string QuoteCurrency,
    decimal GbpPerUnit,
    DateTimeOffset ObservedAt,
    DateTimeOffset ExpiresAt,
    string QuoteId,
    string Source);

public sealed record GbpValuationProposalAssessment(
    decimal Quantity,
    GbpValuationQuote Quote,
    DateTimeOffset EvaluatedAt,
    TimeSpan MaximumQuoteAge,
    GbpApprovalProposalAssessment Approval)
{
    public string EvidenceStatus => "SUPPLIED_QUOTE_NOT_AUTHENTICATED";
    public bool FinancialExecution => false;
}
