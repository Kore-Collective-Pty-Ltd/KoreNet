using KoreNet.Ledger.Core.Services;
using Xunit;

namespace KoreNet.Ledger.Core.Tests;

public sealed class CustomerAssetSegregationVerifierTests
{
    private readonly CustomerAssetSegregationVerifier _verifier = new();

    [Fact]
    public void Verify_PassesCoveredInsolvencyRemoteBalancedLedger()
    {
        var report = _verifier.Verify(Request(
            [Account("CA", SegregatedAccountPurpose.CustomerAsset, 100m, "KID-CUSTOMER", true),
             Account("CL", SegregatedAccountPurpose.CustomerLiability, 100m, "KID-CUSTOMER", false)],
            [Line("T1", "CA", 100m, 0m), Line("T1", "CL", 0m, 100m)]));

        Assert.True(report.Passed);
        Assert.Equal(1m, report.CustomerAssetCoverage["EUR"]);
        Assert.Equal(64, report.ReportSha256.Length);
    }

    [Fact]
    public void Verify_DetectsShortfallAndNonRemoteAccount()
    {
        var report = _verifier.Verify(Request(
            [Account("CA", SegregatedAccountPurpose.CustomerAsset, 90m, "KID-CUSTOMER", false),
             Account("CL", SegregatedAccountPurpose.CustomerLiability, 100m, "KID-CUSTOMER", false)], []));

        Assert.False(report.Passed);
        Assert.Contains(report.Findings, item => item.Code == "CUSTOMER_ASSET_SHORTFALL");
        Assert.Contains(report.Findings, item => item.Code == "NOT_INSOLVENCY_REMOTE");
    }

    [Fact]
    public void Verify_DetectsUnbalancedAndUnknownJournalAccount()
    {
        var report = _verifier.Verify(Request(
            [Account("CA", SegregatedAccountPurpose.CustomerAsset, 100m, "KID-CUSTOMER", true),
             Account("CL", SegregatedAccountPurpose.CustomerLiability, 100m, "KID-CUSTOMER", false)],
            [Line("T1", "UNKNOWN", 10m, 0m), Line("T1", "CL", 0m, 9m)]));

        Assert.Contains(report.Findings, item => item.Code == "UNBALANCED_JOURNAL");
        Assert.Contains(report.Findings, item => item.Code == "UNKNOWN_ACCOUNT");
    }

    [Fact]
    public void Verify_IsDeterministicAcrossInputOrder()
    {
        var accounts = new[]
        {
            Account("CA", SegregatedAccountPurpose.CustomerAsset, 100m, "KID-CUSTOMER", true),
            Account("CL", SegregatedAccountPurpose.CustomerLiability, 100m, "KID-CUSTOMER", false)
        };
        var first = _verifier.Verify(Request(accounts, []));
        var second = _verifier.Verify(Request(accounts.Reverse().ToArray(), []));
        Assert.Equal(first.ReportSha256, second.ReportSha256);
    }

    [Fact]
    public void Verify_DuplicateAssetSnapshotCannotInflateCoverage()
    {
        var duplicated = Account("CA", SegregatedAccountPurpose.CustomerAsset, 60m, "KID-CUSTOMER", true);
        var report = _verifier.Verify(Request(
            [duplicated, duplicated, Account("CL", SegregatedAccountPurpose.CustomerLiability, 100m, "KID-CUSTOMER", false)], []));

        Assert.False(report.Passed);
        Assert.Equal(0.6m, report.CustomerAssetCoverage["EUR"]);
        Assert.Contains(report.Findings, item => item.Code == "DUPLICATE_ACCOUNT_SNAPSHOT");
        Assert.Contains(report.Findings, item => item.Code == "CUSTOMER_ASSET_SHORTFALL");
    }

    [Fact]
    public void Verify_DoesNotNetAssetsAcrossBeneficialOwners()
    {
        var report = _verifier.Verify(Request(
            [Account("CA-A", SegregatedAccountPurpose.CustomerAsset, 200m, "KID-A", true),
             Account("CL-A", SegregatedAccountPurpose.CustomerLiability, 50m, "KID-A", false),
             Account("CA-B", SegregatedAccountPurpose.CustomerAsset, 0m, "KID-B", true),
             Account("CL-B", SegregatedAccountPurpose.CustomerLiability, 150m, "KID-B", false)], []));

        Assert.Equal(1m, report.CustomerAssetCoverage["EUR"]);
        Assert.False(report.Passed);
        Assert.Contains(report.Findings, item =>
            item.Code == "CUSTOMER_OWNER_ASSET_SHORTFALL" && item.SubjectId == "LEI-KORE|KID-B|EUR");
    }

    [Fact]
    public void Verify_ReportProofChangesWhenSourceEvidenceChanges()
    {
        var accounts = new[]
        {
            Account("CA", SegregatedAccountPurpose.CustomerAsset, 100m, "KID-CUSTOMER", true),
            Account("CL", SegregatedAccountPurpose.CustomerLiability, 100m, "KID-CUSTOMER", false)
        };
        var first = _verifier.Verify(Request(accounts, []));
        var second = _verifier.Verify(Request(
            [accounts[0] with { EvidenceSha256 = new string('c', 64) }, accounts[1]], []));

        Assert.True(first.Passed);
        Assert.True(second.Passed);
        Assert.NotEqual(first.ReportSha256, second.ReportSha256);
    }

    private static CustomerAssetSegregationRequest Request(
        IReadOnlyList<SegregatedAccountSnapshot> accounts,
        IReadOnlyList<SegregationJournalLine> lines) => new()
    {
        CorrelationId = "5cfdb02c-2fec-4e72-ae30-adacfc805450", CausationId = "close-001",
        AsOfUtc = new DateTime(2026, 7, 11, 12, 0, 0, DateTimeKind.Utc), Accounts = accounts, JournalLines = lines
    };
    private static SegregatedAccountSnapshot Account(
        string id, SegregatedAccountPurpose purpose, decimal balance, string? owner, bool remote) => new()
    {
        AccountId = id, LegalEntityId = "LEI-KORE", BeneficialOwnerKoreId = owner, AssetCode = "EUR",
        Purpose = purpose, Balance = balance, InsolvencyRemote = remote, EvidenceSha256 = new string('a', 64)
    };
    private static SegregationJournalLine Line(string transaction, string account, decimal debit, decimal credit) => new()
    {
        TransactionId = transaction, AccountId = account, AssetCode = "EUR", Debit = debit, Credit = credit,
        EvidenceSha256 = new string('b', 64)
    };
}