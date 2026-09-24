using Common.Fabric.Audit;
using Common.Fabric.Services;
using Common.Fabric.Services.UnifiedAccount;
using Common.Fabric.ULL;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace Common.Fabric.Tests;

public sealed class UnifiedAccountBalanceServiceTests
{
    private static readonly LinkBankAccountRequest Request = new()
    {
        VaultId = "STANDBANK_ZAR_CORRIDOR",
        KoreId = "bryan@korenet.cloud",
        Role = AccountRole.Treasury,
        AccountName = "Bryan Wayne Maiden Standard Bank Treasury",
        BankName = "Standard Bank of South Africa Limited",
        SwiftCode = "SBZAZAJJ",
        AccountNumber = "10277185279",
        Currency = "ZAR",
        Jurisdiction = "ZA",
        RequestedBy = "bryan@korenet.cloud",
    };

    [Fact]
    public async Task LinkBankAccountAsync_PersistsAndReturnsStoredLink()
    {
        var store = new FakeLinkedBankAccountStore();
        var service = CreateService(store);

        var result = await service.LinkBankAccountAsync(Request);
        var balance = await service.GetUnifiedBalanceAsync(Request.VaultId, "USD");

        Assert.True(result.Success);
        Assert.Equal("link-1", result.NostroAccountId);
        Assert.Equal(1, store.CreateCount);
        Assert.True(balance.BankAccountLinked);
        Assert.Equal(Request.AccountNumber, balance.BankAccountNumber);
        Assert.Equal(Request.AccountName, balance.AccountName);
        Assert.Equal("ZAR", balance.Currency);
    }

    [Fact]
    public async Task LinkBankAccountAsync_IsIdempotentForSameVaultAccountAndOwner()
    {
        var store = new FakeLinkedBankAccountStore();
        var service = CreateService(store);

        var first = await service.LinkBankAccountAsync(Request);
        var second = await service.LinkBankAccountAsync(Request);

        Assert.True(first.Success);
        Assert.True(second.Success);
        Assert.Equal(first.NostroAccountId, second.NostroAccountId);
        Assert.Equal(1, store.CreateCount);
    }

    [Fact]
    public async Task LinkBankAccountAsync_RejectsConflictingVaultLink()
    {
        var store = new FakeLinkedBankAccountStore();
        var service = CreateService(store);
        await service.LinkBankAccountAsync(Request);
        var conflict = new LinkBankAccountRequest
        {
            VaultId = Request.VaultId,
            KoreId = Request.KoreId,
            AccountNumber = "99999999999",
            SwiftCode = Request.SwiftCode,
            // Attribution is refused outright without an accountable identity, so the
            // conflicting link must still name one to be judged on the conflict itself.
            RequestedBy = Request.RequestedBy,
        };

        var result = await service.LinkBankAccountAsync(conflict);

        Assert.False(result.Success);
        Assert.Equal("Vault is already linked to a different bank account.", result.Error);
        Assert.Equal(1, store.CreateCount);
    }

    private static UnifiedAccountBalanceService CreateService(ILinkedBankAccountStore store) => new(
        NullLogger<UnifiedAccountBalanceService>.Instance,
        new Mock<IAuditTrail>(MockBehavior.Loose).Object,
        new Mock<ILedgerService>(MockBehavior.Loose).Object,
        new Mock<IUniversalLiquidityLedgerService>(MockBehavior.Loose).Object,
        new Mock<IKoreIdService>(MockBehavior.Loose).Object,
        store);

    private sealed class FakeLinkedBankAccountStore : ILinkedBankAccountStore
    {
        private readonly List<LinkedBankAccountEntry> _entries = [];

        public int CreateCount { get; private set; }

        public Task<LinkedBankAccountEntry?> GetByVaultIdAsync(
            string vaultId,
            CancellationToken ct = default) =>
            Task.FromResult(_entries.FirstOrDefault(entry => entry.VaultId == vaultId));

        public Task<List<LinkedBankAccountEntry>> GetAllByKoreIdAsync(
            string koreId,
            CancellationToken ct = default) =>
            Task.FromResult(_entries.Where(entry => entry.KoreId == koreId).ToList());

        public Task<string> CreateAsync(
            LinkedBankAccountEntry entry,
            CancellationToken ct = default)
        {
            CreateCount++;
            entry.Id = $"link-{CreateCount}";
            _entries.Add(entry);
            return Task.FromResult(entry.Id);
        }

        public Task UpdateBalancesAsync(
            string vaultId,
            decimal availableBalance,
            decimal pendingBalance,
            bool isReconciled,
            CancellationToken ct = default) => Task.CompletedTask;
    }
}
