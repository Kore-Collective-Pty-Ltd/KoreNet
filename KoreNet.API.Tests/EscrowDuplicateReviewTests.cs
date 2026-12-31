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
}
