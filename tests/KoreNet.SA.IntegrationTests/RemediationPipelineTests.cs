using FluentAssertions;
using KoreNet.Bankserv.SA.Core.Entities;
using KoreNet.Bankserv.SA.Core.Enums;
using KoreNet.Bankserv.SA.Core.Interfaces;
using KoreNet.Channel.SA.Core.Entities;
using KoreNet.Channel.SA.Core.Interfaces;
using KoreNet.Compliance.SA.Core.Entities;
using KoreNet.Compliance.SA.Core.Interfaces;
using KoreNet.GLControl.SA.Core.Interfaces;
using KoreNet.Payments.SA.Application.Remediation;
using KoreNet.Payments.SA.Application.Remediation.Models;
using KoreNet.Treasury.SA.Core.Interfaces;
using KoreNet.VisibilityEngine.SA.Core.Enums;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreNet.SA.IntegrationTests;

public class RemediationPipelineTests
{
    private readonly Mock<IBankservSettlementRepository> _settlementRepo = new();
    private readonly Mock<IBankservReturnRepository> _returnRepo = new();
    private readonly Mock<IGlSuspenseRepository> _glSuspenseRepo = new();
    private readonly Mock<IComplianceFlagRepository> _complianceFlagRepo = new();
    private readonly Mock<IComplianceBasisRepository> _complianceBasisRepo = new();
    private readonly Mock<ILiquidityStateRepository> _liquidityRepo = new();
    private readonly Mock<IPrefundingEventRepository> _prefundingRepo = new();
    private readonly Mock<IChannelSyncLogRepository> _channelSyncRepo = new();

    private SaRemediationPipeline CreatePipeline() => new(
        _settlementRepo.Object, _returnRepo.Object, _glSuspenseRepo.Object,
        _complianceFlagRepo.Object, _complianceBasisRepo.Object,
        _liquidityRepo.Object, _prefundingRepo.Object,
        _channelSyncRepo.Object, NullLogger<SaRemediationPipeline>.Instance);

    [Fact]
    public async Task NoSettlement_Returns_DataIntegrityError()
    {
        _settlementRepo.Setup(x => x.GetByTransactionIdAsync(It.IsAny<Guid>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync((BankservSettlementConfirmation?)null);

        var pipeline = CreatePipeline();
        var result = await pipeline.RunAsync(new RemediationRequest { TransactionId = Guid.NewGuid() });

        result.IsSpendable.Should().BeFalse();
        result.Classification.Should().Be(BlockerClassification.DataIntegrityError);
        result.Steps.Should().HaveCount(1);
        result.Steps[0].StepName.Should().Be("SettlementProofCheck");
    }

    [Fact]
    public async Task SettlementExists_NoBlockers_Returns_Spendable()
    {
        var txnId = Guid.NewGuid();
        var tenantId = Guid.NewGuid();
        _settlementRepo.Setup(x => x.GetByTransactionIdAsync(txnId, It.IsAny<CancellationToken>()))
            .ReturnsAsync(BankservSettlementConfirmation.Create(tenantId, txnId, DateTime.UtcNow, "{}", "REF-001"));

        _returnRepo.Setup(x => x.GetByTransactionIdAsync(txnId, It.IsAny<CancellationToken>()))
            .ReturnsAsync((BankservReturn?)null);

        _glSuspenseRepo.Setup(x => x.GetByTransactionIdAsync(txnId, It.IsAny<CancellationToken>()))
            .ReturnsAsync((KoreNet.GLControl.SA.Core.Entities.GlSuspense?)null);

        _complianceFlagRepo.Setup(x => x.GetActiveByTransactionIdAsync(txnId, It.IsAny<CancellationToken>()))
            .ReturnsAsync((ComplianceFlag?)null);

        _prefundingRepo.Setup(x => x.GetByTransactionIdAsync(txnId, It.IsAny<CancellationToken>()))
            .ReturnsAsync(new List<KoreNet.Treasury.SA.Core.Entities.PrefundingEvent>());

        _channelSyncRepo.Setup(x => x.GetByTransactionIdAsync(txnId, It.IsAny<CancellationToken>()))
            .ReturnsAsync(new List<ChannelSyncLog>());

        var pipeline = CreatePipeline();
        var result = await pipeline.RunAsync(new RemediationRequest { TransactionId = txnId });

        result.IsSpendable.Should().BeTrue();
        result.Classification.Should().BeNull();
        result.FinalState.Should().Be("SPENDABLE");
        result.Steps.Should().HaveCount(9);
    }

    [Fact]
    public async Task BankservReturn_Returns_BankReturnClassification()
    {
        var txnId = Guid.NewGuid();
        var tenantId = Guid.NewGuid();
        _settlementRepo.Setup(x => x.GetByTransactionIdAsync(txnId, It.IsAny<CancellationToken>()))
            .ReturnsAsync(BankservSettlementConfirmation.Create(tenantId, txnId, DateTime.UtcNow, "{}", "REF-001"));

        _returnRepo.Setup(x => x.GetByTransactionIdAsync(txnId, It.IsAny<CancellationToken>()))
            .ReturnsAsync(BankservReturn.Create(tenantId, "AC01", "Incorrect account", BankservReturnReasonCategory.AccountNotFound, "{}", null, txnId));

        var pipeline = CreatePipeline();
        var result = await pipeline.RunAsync(new RemediationRequest { TransactionId = txnId });

        result.IsSpendable.Should().BeFalse();
        result.Classification.Should().Be(BlockerClassification.BankReturn);
    }

    [Fact]
    public async Task Remediation_IsIdempotent_SameResult()
    {
        var txnId = Guid.NewGuid();
        var tenantId = Guid.NewGuid();
        _settlementRepo.Setup(x => x.GetByTransactionIdAsync(txnId, It.IsAny<CancellationToken>()))
            .ReturnsAsync((BankservSettlementConfirmation?)null);

        var pipeline = CreatePipeline();
        var result1 = await pipeline.RunAsync(new RemediationRequest { TransactionId = txnId });
        var result2 = await pipeline.RunAsync(new RemediationRequest { TransactionId = txnId });

        result1.Classification.Should().Be(result2.Classification);
        result1.IsSpendable.Should().Be(result2.IsSpendable);
        result1.Steps.Count.Should().Be(result2.Steps.Count);
    }
}
