using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace KoreNet.Ledger.Core.Services;

public enum SegregatedAccountPurpose { CustomerAsset, CustomerLiability, HouseAsset, HouseLiability }

public sealed record SegregatedAccountSnapshot
{
    public required string AccountId { get; init; }
    public required string LegalEntityId { get; init; }
    public string? BeneficialOwnerKoreId { get; init; }
    public required string AssetCode { get; init; }
    public required SegregatedAccountPurpose Purpose { get; init; }
    public required decimal Balance { get; init; }
    public required bool InsolvencyRemote { get; init; }
    public required string EvidenceSha256 { get; init; }
}

public sealed record SegregationJournalLine
{
    public required string TransactionId { get; init; }
    public required string AccountId { get; init; }
    public required string AssetCode { get; init; }
    public required decimal Debit { get; init; }
    public required decimal Credit { get; init; }
    public required string EvidenceSha256 { get; init; }
}

public sealed record CustomerAssetSegregationRequest
{
    public required string CorrelationId { get; init; }
    public required string CausationId { get; init; }
    public required DateTime AsOfUtc { get; init; }
    public required IReadOnlyList<SegregatedAccountSnapshot> Accounts { get; init; }
    public required IReadOnlyList<SegregationJournalLine> JournalLines { get; init; }
}

public sealed record SegregationFinding(string Code, string SubjectId, string Detail);

public sealed record CustomerAssetSegregationReport
{
    public required string EventType { get; init; }
    public required string CorrelationId { get; init; }
    public required string CausationId { get; init; }
    public required DateTime AsOfUtc { get; init; }
    public required bool ShadowModeOnly { get; init; }
    public required bool Passed { get; init; }
    public required IReadOnlyDictionary<string, decimal> CustomerAssetCoverage { get; init; }
    public required IReadOnlyList<SegregationFinding> Findings { get; init; }
    public required string ReportSha256 { get; init; }
}

public sealed class CustomerAssetSegregationVerifier
{
    public CustomerAssetSegregationReport Verify(CustomerAssetSegregationRequest request)
    {
        ArgumentNullException.ThrowIfNull(request);
        Validate(request);
        var findings = new List<SegregationFinding>();
        foreach (var duplicate in request.Accounts.GroupBy(item => item.AccountId, StringComparer.Ordinal).Where(group => group.Count() > 1))
            findings.Add(new("DUPLICATE_ACCOUNT_SNAPSHOT", duplicate.Key, "Account appears more than once in the snapshot"));
        foreach (var account in request.Accounts.Where(item => item.Purpose == SegregatedAccountPurpose.CustomerAsset))
        {
            if (string.IsNullOrWhiteSpace(account.BeneficialOwnerKoreId))
                findings.Add(new("MISSING_BENEFICIAL_OWNER", account.AccountId, "Customer asset account has no beneficial owner KoreID"));
            if (!account.InsolvencyRemote)
                findings.Add(new("NOT_INSOLVENCY_REMOTE", account.AccountId, "Customer asset account is not marked insolvency remote"));
        }
            foreach (var account in request.Accounts.Where(item => item.Purpose == SegregatedAccountPurpose.CustomerLiability &&
                     string.IsNullOrWhiteSpace(item.BeneficialOwnerKoreId)))
                findings.Add(new("MISSING_BENEFICIAL_OWNER", account.AccountId, "Customer liability account has no beneficial owner KoreID"));
        foreach (var account in request.Accounts.Where(item => item.Purpose is SegregatedAccountPurpose.HouseAsset or SegregatedAccountPurpose.HouseLiability &&
                     !string.IsNullOrWhiteSpace(item.BeneficialOwnerKoreId)))
            findings.Add(new("HOUSE_ACCOUNT_HAS_CUSTOMER_OWNER", account.AccountId, "House account must not carry a customer beneficial owner"));

        var uniqueAccounts = request.Accounts.GroupBy(item => item.AccountId, StringComparer.Ordinal).Select(group => group.First()).ToArray();
        var assets = uniqueAccounts.Where(item => item.Purpose == SegregatedAccountPurpose.CustomerAsset)
            .GroupBy(item => item.AssetCode).ToDictionary(group => group.Key, group => group.Sum(item => item.Balance));
        var liabilities = uniqueAccounts.Where(item => item.Purpose == SegregatedAccountPurpose.CustomerLiability)
            .GroupBy(item => item.AssetCode).ToDictionary(group => group.Key, group => group.Sum(item => item.Balance));
        var coverage = new SortedDictionary<string, decimal>(StringComparer.Ordinal);
        foreach (var assetCode in assets.Keys.Union(liabilities.Keys, StringComparer.Ordinal).Order())
        {
            var assetValue = assets.GetValueOrDefault(assetCode);
            var liabilityValue = liabilities.GetValueOrDefault(assetCode);
            coverage[assetCode] = liabilityValue == 0m ? 0m : assetValue / liabilityValue;
            if (assetValue < liabilityValue)
                findings.Add(new("CUSTOMER_ASSET_SHORTFALL", assetCode, $"Assets {assetValue} are below liabilities {liabilityValue}"));
        }
        var customerAssets = uniqueAccounts.Where(item => item.Purpose == SegregatedAccountPurpose.CustomerAsset)
            .GroupBy(CustomerBucket).ToDictionary(group => group.Key, group => group.Sum(item => item.Balance));
        var customerLiabilities = uniqueAccounts.Where(item => item.Purpose == SegregatedAccountPurpose.CustomerLiability)
            .GroupBy(CustomerBucket).ToDictionary(group => group.Key, group => group.Sum(item => item.Balance));
        foreach (var bucket in customerAssets.Keys.Union(customerLiabilities.Keys).OrderBy(BucketId, StringComparer.Ordinal))
        {
            var assetValue = customerAssets.GetValueOrDefault(bucket);
            var liabilityValue = customerLiabilities.GetValueOrDefault(bucket);
            if (assetValue < liabilityValue)
                findings.Add(new("CUSTOMER_OWNER_ASSET_SHORTFALL", BucketId(bucket),
                    $"Owner assets {assetValue} are below owner liabilities {liabilityValue}"));
        }
        foreach (var transaction in request.JournalLines.GroupBy(item => (item.TransactionId, item.AssetCode)))
        {
            var debit = transaction.Sum(item => item.Debit);
            var credit = transaction.Sum(item => item.Credit);
            if (debit != credit)
                findings.Add(new("UNBALANCED_JOURNAL", transaction.Key.TransactionId,
                    $"{transaction.Key.AssetCode} debits {debit} do not equal credits {credit}"));
            foreach (var line in transaction.Where(line => request.Accounts.All(account => account.AccountId != line.AccountId)))
                findings.Add(new("UNKNOWN_ACCOUNT", line.AccountId, "Journal line references an account absent from the snapshot"));
        }
        var ordered = findings.OrderBy(item => item.Code, StringComparer.Ordinal).ThenBy(item => item.SubjectId, StringComparer.Ordinal).ToArray();
        var hash = Hash(new
        {
            request.CorrelationId,
            request.CausationId,
            request.AsOfUtc,
            Accounts = request.Accounts.OrderBy(item => item.AccountId, StringComparer.Ordinal)
                .ThenBy(item => item.EvidenceSha256, StringComparer.Ordinal),
            JournalLines = request.JournalLines.OrderBy(item => item.TransactionId, StringComparer.Ordinal)
                .ThenBy(item => item.AccountId, StringComparer.Ordinal)
                .ThenBy(item => item.EvidenceSha256, StringComparer.Ordinal),
            Coverage = coverage,
            Findings = ordered
        });
        return new CustomerAssetSegregationReport
        {
            EventType = "ledger.customer_asset_segregation.verified", CorrelationId = request.CorrelationId,
            CausationId = request.CausationId, AsOfUtc = request.AsOfUtc, ShadowModeOnly = true,
            Passed = ordered.Length == 0, CustomerAssetCoverage = coverage, Findings = ordered, ReportSha256 = hash
        };
    }

    private static void Validate(CustomerAssetSegregationRequest request)
    {
        if (string.IsNullOrWhiteSpace(request.CorrelationId) || string.IsNullOrWhiteSpace(request.CausationId) ||
            request.AsOfUtc.Kind != DateTimeKind.Utc || request.Accounts.Count == 0)
            throw new ArgumentException("Correlation, causation, UTC as-of and accounts are required");
        if (request.Accounts.Any(item => string.IsNullOrWhiteSpace(item.AccountId) || string.IsNullOrWhiteSpace(item.LegalEntityId) ||
                string.IsNullOrWhiteSpace(item.AssetCode) || item.Balance < 0m || !IsHash(item.EvidenceSha256)) ||
            request.JournalLines.Any(item => string.IsNullOrWhiteSpace(item.TransactionId) || string.IsNullOrWhiteSpace(item.AccountId) ||
                string.IsNullOrWhiteSpace(item.AssetCode) || item.Debit < 0m || item.Credit < 0m ||
                (item.Debit == 0m && item.Credit == 0m) || (item.Debit > 0m && item.Credit > 0m) || !IsHash(item.EvidenceSha256)))
            throw new ArgumentException("Account or journal evidence is invalid");
    }
    private static bool IsHash(string value) => System.Text.RegularExpressions.Regex.IsMatch(value, "^[a-f0-9]{64}$");
    private static (string LegalEntityId, string OwnerKoreId, string AssetCode) CustomerBucket(
        SegregatedAccountSnapshot account) =>
        (account.LegalEntityId, account.BeneficialOwnerKoreId ?? string.Empty, account.AssetCode);
    private static string BucketId((string LegalEntityId, string OwnerKoreId, string AssetCode) bucket) =>
        $"{bucket.LegalEntityId}|{bucket.OwnerKoreId}|{bucket.AssetCode}";
    private static string Hash(object value) => Convert.ToHexString(SHA256.HashData(
        Encoding.UTF8.GetBytes(JsonSerializer.Serialize(value)))).ToLowerInvariant();
}