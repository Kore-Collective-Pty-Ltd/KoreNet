using Common.Fabric.Audit;
using Common.Fabric.Services;
using Common.Fabric.Services.TreasuryCryptoPurchase;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace Common.Fabric.Tests.Services;

/// <summary>
/// W7-TREASURYCRYPTO: settlement-truth coverage for
/// <see cref="TreasuryCryptoPurchaseOrchestrator"/>. The execute leg must
/// never report COMPLETED/SETTLED without recorded evidence facts at the
/// correct class, ambiguous outcomes must surface as indeterminate (never
/// success), and internal outcomes must pass a durable decision.
/// </summary>
public sealed class TreasuryCryptoPurchaseOrchestratorTruthTests
{
    private static readonly DateTime FutureDeadline = DateTime.UtcNow.AddHours(1);

    private sealed class Fixture
    {
        public required InMemoryTreasuryCryptoPurchaseRepository Repository { get; init; }
        public required Mock<ICitiFedwireConnector> Fedwire { get; init; }
        public required Mock<IKoreLiquidityExchangeAdapter> Exchange { get; init; }
        public required Mock<IErc20WithdrawalService> Erc20 { get; init; }
        public required TreasuryCryptoPurchaseOrchestrator Orchestrator { get; init; }
    }

    private static Fixture CreateFixture()
    {
        var repository = new InMemoryTreasuryCryptoPurchaseRepository(
            NullLogger<InMemoryTreasuryCryptoPurchaseRepository>.Instance);

        var auditTrail = new Mock<IAuditTrail>(MockBehavior.Loose);
        auditTrail.Setup(a => a.LogAsync(It.IsAny<string>(), It.IsAny<object>()))
            .Returns(Task.CompletedTask);
        auditTrail.Setup(a => a.LogAsync(It.IsAny<AuditEntry>()))
            .Returns(Task.CompletedTask);

        var korePulse = new Mock<IKorePulseService>(MockBehavior.Loose);
        korePulse.Setup(p => p.EmitEventAsync(It.IsAny<string>(), It.IsAny<object>(), It.IsAny<CancellationToken>()))
            .Returns(Task.CompletedTask);
        korePulse.Setup(p => p.EmitEventAsync(It.IsAny<string>(), It.IsAny<string>(), It.IsAny<object>(), It.IsAny<CancellationToken>()))
            .Returns(Task.CompletedTask);

        var fedwire = new Mock<ICitiFedwireConnector>(MockBehavior.Loose);
        fedwire.Setup(f => f.InitiateFedwireAsync(It.IsAny<FedwireInitiationRequest>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new FedwireInitiationResponse
            {
                Success = true,
                IMAD = $"IMAD-{Guid.NewGuid():N}",
                FedReference = $"FR-{Guid.NewGuid():N}",
                Status = "SUBMITTED"
            });
        fedwire.Setup(f => f.WaitForAcknowledgementAsync(It.IsAny<string>(), It.IsAny<TimeSpan>(), It.IsAny<bool>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new FedwireAckResponse
            {
                Success = true,
                OMAD = $"OMAD-{Guid.NewGuid():N}",
                Status = "ACKNOWLEDGED",
                AckAt = DateTime.UtcNow
            });
        fedwire.Setup(f => f.WaitForSettlementAsync(It.IsAny<string>(), It.IsAny<TimeSpan>(), It.IsAny<bool>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new FedwireAckResponse
            {
                Success = true,
                OMAD = $"OMAD-{Guid.NewGuid():N}",
                Status = "SETTLED",
                AckAt = DateTime.UtcNow,
                SettledAt = DateTime.UtcNow
            });

        var exchange = new Mock<IKoreLiquidityExchangeAdapter>(MockBehavior.Loose);
        exchange.Setup(e => e.GetLiquidityPoolBalanceAsync(It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(1_000_000m);
        exchange.Setup(e => e.CreditLiquidityPoolAsync(It.IsAny<string>(), It.IsAny<decimal>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new LiquidityCreditResult
            {
                Success = true,
                NewBalance = 1_025_000m,
                LedgerEntryHash = $"LEDGER-{Guid.NewGuid():N}",
                CreditedAt = DateTime.UtcNow
            });
        exchange.Setup(e => e.ExecuteMarketBuyAsync(It.IsAny<MarketBuyRequest>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new MarketBuyResponse
            {
                Success = true,
                OrderId = $"ORD-{Guid.NewGuid():N}",
                Exchange = "TEST-EXCHANGE",
                FilledAmount = 24_999m,
                AvgPrice = 1.0m,
                Status = MarketOrderStatus.FILLED,
                FilledAt = DateTime.UtcNow
            });

        var erc20 = new Mock<IErc20WithdrawalService>(MockBehavior.Loose);
        erc20.Setup(e => e.ExecuteWithdrawalAsync(It.IsAny<Erc20WithdrawalRequest>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new Erc20WithdrawalResponse
            {
                Success = true,
                WithdrawalId = $"WDR-{Guid.NewGuid():N}",
                TxId = $"0x{Guid.NewGuid():N}",
                Status = CryptoWithdrawalStatus.WITHDRAWAL_SUBMITTED,
                Confirmations = 0
            });

        var orchestrator = new TreasuryCryptoPurchaseOrchestrator(
            NullLogger<TreasuryCryptoPurchaseOrchestrator>.Instance,
            auditTrail.Object,
            Mock.Of<IUniversalLickService>(),
            Mock.Of<global::Common.Fabric.Services.TreasuryCryptoPurchase.IKoreIdService>(),
            korePulse.Object,
            repository,
            fedwire.Object,
            exchange.Object,
            erc20.Object,
            Mock.Of<global::Common.Fabric.Services.TreasuryCryptoPurchase.IComplianceService>(),
            Mock.Of<IWhitelistService>());

        return new Fixture
        {
            Repository = repository,
            Fedwire = fedwire,
            Exchange = exchange,
            Erc20 = erc20,
            Orchestrator = orchestrator
        };
    }

    private static async Task<TreasuryPaymentIntentModel> SeedApprovedIntentAsync(
        InMemoryTreasuryCryptoPurchaseRepository repository, string correlationId)
    {
        var intent = new TreasuryPaymentIntentModel
        {
            Id = Guid.NewGuid(),
            CorrelationId = correlationId,
            KoreId = $"KORE-{Guid.NewGuid():N}",
            AmountUsd = 25_000m,
            Rail = "FEDWIRE",
            Asset = "USDT",
            WithdrawalNetwork = "ERC20",
            DestinationWalletErc20 = $"0x{Guid.NewGuid():N}",
            RequestedByKoreId = "KORE-REQUESTER",
            DeadlineUtc = FutureDeadline,
            Status = TreasuryPaymentIntentStatus.APPROVED,
            IdempotencyKey = $"IDEM-{Guid.NewGuid():N}",
            RequiredApprovers = 2,
            CurrentApprovers = 2,
            CreatedAt = DateTime.UtcNow,
            UpdatedAt = DateTime.UtcNow
        };
        await repository.SaveIntentAsync(intent);
        return intent;
    }

    [Fact]
    public async Task ExecuteIntent_UnderConfirmedWithdrawal_IsIndeterminate_NotCompleted()
    {
        var fixture = CreateFixture();
        var correlationId = $"TCP-TEST-{Guid.NewGuid():N}";
        var intent = await SeedApprovedIntentAsync(fixture.Repository, correlationId);

        // Ambiguous outcome: tx submitted but only 5 of 12 required
        // confirmations observed — must NOT be reported as success.
        fixture.Erc20.Setup(e => e.WaitForConfirmationsAsync(
                It.IsAny<string>(), It.IsAny<int>(), It.IsAny<TimeSpan>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new Erc20ConfirmationResult
            {
                Success = true,
                TxId = $"0x{Guid.NewGuid():N}",
                Confirmations = 5,
                ConfirmedAt = DateTime.UtcNow
            });

        var response = await fixture.Orchestrator.ExecuteIntentAsync(
            new ExecuteTreasuryCryptoIntentRequest { CorrelationId = correlationId });

        Assert.False(response.Success);
        Assert.Equal("CONFIRMATION_INDETERMINATE", response.ErrorCode);
        Assert.Equal(TreasuryPaymentIntentStatus.CREDITED, response.Status);
        Assert.NotEqual(TreasuryPaymentIntentStatus.COMPLETED, response.Status);

        var persisted = await fixture.Repository.GetIntentByCorrelationIdAsync(correlationId);
        Assert.NotNull(persisted);
        Assert.Equal(TreasuryPaymentIntentStatus.CREDITED, persisted!.Status);
        Assert.Null(persisted.CompletedAt);
    }

    [Fact]
    public async Task ExecuteIntent_ConfirmedWithdrawal_Completes()
    {
        var fixture = CreateFixture();
        var correlationId = $"TCP-TEST-{Guid.NewGuid():N}";
        var intent = await SeedApprovedIntentAsync(fixture.Repository, correlationId);

        fixture.Erc20.Setup(e => e.WaitForConfirmationsAsync(
                It.IsAny<string>(), It.IsAny<int>(), It.IsAny<TimeSpan>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new Erc20ConfirmationResult
            {
                Success = true,
                TxId = $"0x{Guid.NewGuid():N}",
                Confirmations = 12,
                ConfirmedAt = DateTime.UtcNow
            });

        var response = await fixture.Orchestrator.ExecuteIntentAsync(
            new ExecuteTreasuryCryptoIntentRequest { CorrelationId = correlationId });

        Assert.True(response.Success);
        Assert.Equal(TreasuryPaymentIntentStatus.COMPLETED, response.Status);

        var persisted = await fixture.Repository.GetIntentByCorrelationIdAsync(correlationId);
        Assert.NotNull(persisted);
        Assert.Equal(TreasuryPaymentIntentStatus.COMPLETED, persisted!.Status);
        Assert.NotNull(persisted.CompletedAt);
    }

    [Fact]
    public async Task ExecuteIntent_TimedOutConfirmation_IsIndeterminate_NotCompleted()
    {
        var fixture = CreateFixture();
        var correlationId = $"TCP-TEST-{Guid.NewGuid():N}";
        await SeedApprovedIntentAsync(fixture.Repository, correlationId);

        // Ambiguous outcome: confirmation wait failed/timed out entirely.
        fixture.Erc20.Setup(e => e.WaitForConfirmationsAsync(
                It.IsAny<string>(), It.IsAny<int>(), It.IsAny<TimeSpan>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new Erc20ConfirmationResult
            {
                Success = false,
                TxId = $"0x{Guid.NewGuid():N}",
                Confirmations = 0,
                ErrorMessage = "confirmation wait timed out"
            });

        var response = await fixture.Orchestrator.ExecuteIntentAsync(
            new ExecuteTreasuryCryptoIntentRequest { CorrelationId = correlationId });

        Assert.False(response.Success);
        Assert.Equal("CONFIRMATION_INDETERMINATE", response.ErrorCode);

        var persisted = await fixture.Repository.GetIntentByCorrelationIdAsync(correlationId);
        Assert.NotNull(persisted);
        Assert.Equal(TreasuryPaymentIntentStatus.CREDITED, persisted!.Status);
    }
}
