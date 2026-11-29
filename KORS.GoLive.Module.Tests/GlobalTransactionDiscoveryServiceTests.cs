using System.Net;
using System.Text;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using CoreBanking.Connectors.Module.Abstractions;
using CoreBanking.Connectors.Module.Services;
using FluentAssertions;
using KORS.GoLive.Module.Services;
using MessagingRail.Adapters.Module.Abstractions;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KORS.GoLive.Module.Tests;

/// <summary>
/// Section 5 regression tests: account IDs that cannot be expressed as a single
/// gateway path segment (e.g. composite KoreIDs "bankId/koreId" containing '/')
/// must be skipped with evidence-unavailable semantics instead of failing the
/// whole discovery section. Routable accounts that fail retrieval still fail closed.
/// </summary>
public class GlobalTransactionDiscoveryServiceTests
{
    private const string SlashAccountId = "30082601/01140001-3488-9ad5-09db-f113c2bf2509";
    private const string RoutableAccountId = "KORE-OPS-1-STD";

    [Fact]
    public async Task Discovery_SkipsUnroutableAccountIds_AndStillIndexesRoutableAccounts()
    {
        var connector = CreateConnectorReturningAccounts(
            SlashAccountId, RoutableAccountId);
        SetupRetrieval(connector, RoutableAccountId, transactionCount: 2);

        var service = CreateService(connector, orchestratorTransactionCount: 1);

        var index = await service.DiscoverAllTransactionsAsync(
            new DateTime(2020, 1, 1, 0, 0, 0, DateTimeKind.Utc));

        // 2 connector transactions + 4 orchestrator sources x 1
        index.TotalTransactionsIndexed.Should().Be(6);
        index.TransactionsBySource["Core_FIS_MODERN"].Should().Be(2);

        // The slash-containing account must never reach the connector retrieval call.
        connector.Verify(c => c.RetrieveTransactionsAsync(
            It.Is<TransactionRetrievalRequest>(r => r.AccountId == SlashAccountId),
            It.IsAny<CancellationToken>()), Times.Never);
        connector.Verify(c => c.RetrieveTransactionsAsync(
            It.Is<TransactionRetrievalRequest>(r => r.AccountId == RoutableAccountId),
            It.IsAny<CancellationToken>()), Times.Once);
    }

    [Fact]
    public async Task Discovery_UnroutableOnlyAccounts_DoNotFailSection_WhenOtherEvidenceExists()
    {
        var connector = CreateConnectorReturningAccounts(SlashAccountId);
        var service = CreateService(connector, orchestratorTransactionCount: 3);

        var index = await service.DiscoverAllTransactionsAsync(
            new DateTime(2020, 1, 1, 0, 0, 0, DateTimeKind.Utc));

        // 4 orchestrator sources x 3; connector contributes 0 but does not throw.
        index.TotalTransactionsIndexed.Should().Be(12);
        index.TransactionsBySource["Core_FIS_MODERN"].Should().Be(0);
        connector.Verify(c => c.RetrieveTransactionsAsync(
            It.IsAny<TransactionRetrievalRequest>(), It.IsAny<CancellationToken>()), Times.Never);
    }

    [Fact]
    public async Task Discovery_RoutableAccountRetrievalFailure_StillFailsClosed()
    {
        var connector = CreateConnectorReturningAccounts(RoutableAccountId);
        connector.Setup(c => c.RetrieveTransactionsAsync(
                It.IsAny<TransactionRetrievalRequest>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new TransactionRetrievalResult(
                false, new List<CoreBankingTransaction>(), 0,
                ErrorMessage: "FIS returned HTTP 503"));

        var service = CreateService(connector, orchestratorTransactionCount: 5);

        var act = () => service.DiscoverAllTransactionsAsync(
            new DateTime(2020, 1, 1, 0, 0, 0, DateTimeKind.Utc));

        await act.Should().ThrowAsync<InvalidOperationException>()
            .WithMessage("*Transaction retrieval failed*");
    }

    [Fact]
    public void Validator_RejectsSlashAccountIdRoute_ButAcceptsRoutableAccountId()
    {
        var slashRoute = $"api/v1/accounts/{Uri.EscapeDataString(SlashAccountId)}/transactions";
        var routableRoute = $"api/v1/accounts/{Uri.EscapeDataString(RoutableAccountId)}/transactions";

        CoreBankingReadPayloadValidator.IsApprovedRoute(slashRoute).Should().BeFalse();
        CoreBankingReadPayloadValidator.IsApprovedRoute(routableRoute).Should().BeTrue();
    }

    private static Mock<ICoreBankingConnector> CreateConnectorReturningAccounts(
        params string[] accountIds)
    {
        var accounts = accountIds.Select(id => new DiscoveredAccount(
            id, id, "TRANSACTIONAL", "ZAR", null, "Test Account", null, null,
            null, null, null, "ACTIVE")).ToList();

        var connector = new Mock<ICoreBankingConnector>();
        connector.SetupGet(c => c.ConnectorId).Returns("FIS_MODERN");
        connector.SetupGet(c => c.SystemName).Returns("FIS Modern Banking Platform");
        connector.Setup(c => c.DiscoverAccountsAsync(
                It.IsAny<AccountDiscoveryRequest>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new AccountDiscoveryResult(true, accounts, accounts.Count));
        return connector;
    }

    private static void SetupRetrieval(
        Mock<ICoreBankingConnector> connector, string accountId, int transactionCount)
    {
        var transactions = Enumerable.Range(0, transactionCount)
            .Select(i => new CoreBankingTransaction(
                $"TXN-{i}", accountId, "CREDIT", 100m, "ZAR",
                DateTime.UtcNow, DateTime.UtcNow, null, null, null, "SBZAZAJJ",
                null, null, PostingStates.POSTED, null))
            .ToList();

        connector.Setup(c => c.RetrieveTransactionsAsync(
                It.Is<TransactionRetrievalRequest>(r => r.AccountId == accountId),
                It.IsAny<CancellationToken>()))
            .ReturnsAsync(new TransactionRetrievalResult(true, transactions, transactions.Count));
    }

    private static GlobalTransactionDiscoveryService CreateService(
        Mock<ICoreBankingConnector> connector, int orchestratorTransactionCount)
    {
        var registry = new Mock<IConnectorRegistryService>();
        registry.Setup(r => r.GetAllConnectors())
            .Returns(new[] { connector.Object });

        var lickSigner = new Mock<ILickSigner>();
        lickSigner.Setup(s => s.Sign(It.IsAny<string>(), It.IsAny<long>())).Returns("test-signature");

        var auditTrail = new Mock<IAuditTrail>();
        auditTrail.Setup(a => a.LogAsync(It.IsAny<string>(), It.IsAny<object>()))
            .Returns(Task.CompletedTask);
        auditTrail.Setup(a => a.LogAsync(It.IsAny<AuditEntry>()))
            .Returns(Task.CompletedTask);
        auditTrail.Setup(a => a.LogSecurityEventAsync(It.IsAny<string>(), It.IsAny<string>(), It.IsAny<object>()))
            .Returns(Task.CompletedTask);
        auditTrail.Setup(a => a.LogVaultOperationAsync(It.IsAny<string>(), It.IsAny<string>(), It.IsAny<object>()))
            .Returns(Task.CompletedTask);
        auditTrail.Setup(a => a.LogComplianceEventAsync(It.IsAny<string>(), It.IsAny<object>()))
            .Returns(Task.CompletedTask);

        var httpClient = new HttpClient(new StubHandler(orchestratorTransactionCount));
        var config = new Mock<IConfiguration>();

        return new GlobalTransactionDiscoveryService(
            registry.Object,
            Array.Empty<IMessagingRailAdapter>(),
            lickSigner.Object,
            auditTrail.Object,
            NullLogger<GlobalTransactionDiscoveryService>.Instance,
            httpClient,
            config.Object);
    }

    private sealed class StubHandler : HttpMessageHandler
    {
        private readonly int _transactionCount;

        public StubHandler(int transactionCount) => _transactionCount = transactionCount;

        protected override Task<HttpResponseMessage> SendAsync(
            HttpRequestMessage request, CancellationToken cancellationToken)
        {
            var body = $"{{\"transactionCount\":{_transactionCount},\"source\":\"stub\"}}";
            return Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
            {
                Content = new StringContent(body, Encoding.UTF8, "application/json")
            });
        }
    }
}
