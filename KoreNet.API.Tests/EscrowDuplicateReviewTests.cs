using EscrowSettlementEntity = global::Fabric.Data.Data.Models.EscrowSettlementEntity;
using KoreNet.API.Services;
using Xunit;

namespace KoreNet.API.Tests;

public class EscrowDuplicateReviewTests
{
    [Fact]
    public void FlagsCloseDistinctEscrowsWithoutChangingRecords()
    {
        var now = new DateTime(2026, 12, 31, 9, 0, 0, DateTimeKind.Utc);
        EscrowSettlementEntity Row(string id, int seconds, decimal amount = 100m,
            string currency = "USD", string account = "00001234", string bank = "Test Bank",
            string routing = "TEST01") => new()
        {
            EscrowId = id,
            Uetr = "test-uetr-" + id,
            Amount = amount,
            Currency = currency,
            BeneficiaryAccountNumber = account,
            BeneficiaryBankName = bank,
            BeneficiaryRoutingNumber = routing,
            InitiatedAt = now.AddSeconds(seconds),
            FinalStatus = "INITIATED_AWAITING_BANK_CONFIRMATION"
        };

        var first = Row("a", 0);
        var sameDestination = Row("b", 112);
        var third = Row("c", 600, 10m, "ZAR");
        var fourth = Row("d", 620, 10m, "ZAR");
        var candidates = EscrowDuplicateReview.FindCandidates(new[]
        {
            first, sameDestination, third, fourth,
            Row("different-account", 15, account: "1234"),
            Row("different-amount", 15, amount: 99m),
            Row("different-currency", 15, currency: "EUR"),
            Row("different-bank", 15, bank: "Other Bank"),
            Row("different-routing", 15, routing: "TEST02"),
            Row("late", 1200),
            Row("missing-account", 15, account: ""),
            first
        });
        Assert.Equal(new[] { "a", "b", "c", "d" }, candidates.OrderBy(id => id).ToArray());
        Assert.Empty(first.TreasurySignature);
        Assert.Empty(sameDestination.LegalSignature);
        Assert.False(first.BankCreditConfirmed);
        Assert.Equal("INITIATED_AWAITING_BANK_CONFIRMATION", first.FinalStatus);
    }

    [Theory]
    [InlineData("SETTLED", true)]
    [InlineData("RELEASED_PENDING_CREDIT", true)]
    [InlineData("ROLLED_BACK", false)]
    [InlineData("VALIDATION_FAILED", false)]
    public void MatchesTwinsThatPaidButNotTwinsThatNeverDid(string twinStatus, bool flagged)
    {
        var now = new DateTime(2026, 12, 31, 9, 0, 0, DateTimeKind.Utc);
        EscrowSettlementEntity Row(string id, string status, int seconds) => new()
        {
            EscrowId = id,
            Uetr = "test-uetr-" + id,
            Amount = 100m,
            Currency = "AED",
            BeneficiaryBankName = "Test Bank",
            BeneficiaryAccountNumber = "00001234",
            InitiatedAt = now.AddSeconds(seconds),
            FinalStatus = status
        };

        var candidates = EscrowDuplicateReview.FindCandidates(new[]
        {
            Row("open", "INITIATED_AWAITING_BANK_CONFIRMATION", 0), Row("twin", twinStatus, 40)
        });

        Assert.Equal(flagged, candidates.Contains("open"));
    }

    [Fact]
    public void NormalizesFormattedIdentifiersAndPreservesDistinctRoutingAndLeadingZeroes()
    {
        var now = new DateTime(2026, 12, 31, 9, 0, 0, DateTimeKind.Utc);
        EscrowSettlementEntity Row(string id, string account, string routing, int seconds = 0) => new()
        {
            EscrowId = id,
            Uetr = "test-uetr-" + id,
            Amount = 100m,
            Currency = "EUR",
            BeneficiaryBankName = "Test Bank",
            BeneficiaryAccountNumber = account,
            BeneficiaryRoutingNumber = routing,
            InitiatedAt = now.AddSeconds(seconds)
        };

        var candidates = EscrowDuplicateReview.FindCandidates(new[]
        {
            Row("a", "de00 1234", "test de 01"),
            Row("b", "DE001234", "TESTDE01", 300),
            Row("different-account", "DE01234", "TESTDE01"),
            Row("different-routing", "DE001234", "TESTDE02"),
            Row("outside-window", "DE001234", "TESTDE01", 601)
        });

        Assert.Equal(new[] { "a", "b" }, candidates.OrderBy(id => id).ToArray());
    }

    [Fact]
    public void CandidateSetMatchesPairwiseOracleForLargeRepeatedIdGroups()
    {
        var now = new DateTime(2026, 12, 31, 9, 0, 0, DateTimeKind.Utc);
        var random = new Random(777);
        var rows = Enumerable.Range(0, 1200).Select(i => new EscrowSettlementEntity
        {
            EscrowId = "id-" + random.Next(100),
            Uetr = "test-uetr-" + i,
            Amount = 100m,
            Currency = "USD",
            BeneficiaryBankName = "Test Bank",
            BeneficiaryAccountNumber = "00001234",
            BeneficiaryRoutingNumber = "TEST01",
            InitiatedAt = now.AddSeconds(random.Next(0, 100000))
        }).ToArray();

        var expected = new HashSet<string>(StringComparer.Ordinal);
        for (var i = 0; i < rows.Length; i++)
        {
            for (var j = i + 1; j < rows.Length; j++)
            {
                if (rows[i].EscrowId != rows[j].EscrowId &&
                    (rows[i].InitiatedAt - rows[j].InitiatedAt).Duration() <= TimeSpan.FromMinutes(5))
                {
                    expected.Add(rows[i].EscrowId);
                    expected.Add(rows[j].EscrowId);
                }
            }
        }

        Assert.True(expected.SetEquals(EscrowDuplicateReview.FindCandidates(rows)));
    }
}
