using KoreNet.API.Models;
using KoreNet.API.Services;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

public class StandardBankIso20022AckStoreTests
{
    [Fact]
    public void IsComplete_accepts_acsc_settlement_for_intra_bank_h2h()
    {
        var store = new StandardBankIso20022AckStore();
        store.RegisterInitiation("11111111-1111-4111-8111-111111111111", "RB-TEST", "SB-PAY-1");
        store.UpsertAck(new StandardBankIso20022InboundAckRequest
        {
            Uetr = "11111111-1111-4111-8111-111111111111",
            MessageType = "pain.002.001.10",
            GroupStatus = "ACCP",
            Source = "TEST",
        });
        store.UpsertAck(new StandardBankIso20022InboundAckRequest
        {
            Uetr = "11111111-1111-4111-8111-111111111111",
            MessageType = "pacs.002.001.10",
            GroupStatus = "ACSC",
            Source = "TEST",
        });

        Assert.True(store.TryGet("11111111-1111-4111-8111-111111111111", out var state));
        Assert.NotNull(state);
        Assert.True(state!.IsComplete);
    }

    [Fact]
    public void IsRejected_detects_rjct_on_pain002()
    {
        var store = new StandardBankIso20022AckStore();
        store.UpsertAck(new StandardBankIso20022InboundAckRequest
        {
            Uetr = "22222222-2222-4222-8222-222222222222",
            MessageType = "pain.002.001.10",
            GroupStatus = "RJCT",
            Source = "TEST",
        });

        Assert.True(store.TryGet("22222222-2222-4222-8222-222222222222", out var state));
        Assert.NotNull(state);
        Assert.True(state!.IsRejected);
    }
}

public class StandardBankIso20022OrchestrationServiceTests
{
    [Fact]
    public async Task DispatchLiquidityBatchAsync_rejects_missing_source_account()
    {
        var service = new StandardBankIso20022OrchestrationService(
            Mock.Of<IStandardBankApiService>(),
            new StandardBankIso20022AckStore(),
            Mock.Of<IISO20022OrchestratorService>(),
            NullLogger<StandardBankIso20022OrchestrationService>.Instance);

        var result = await service.DispatchLiquidityBatchAsync(new StandardBankH2HLiquidityBatchRequest
        {
            RunbookId = "RB-TEST",
            CorrelationId = "corr-1",
            Transfers =
            [
                new StandardBankH2HLiquidityTransferLeg
                {
                    Sequence = 1,
                    BeneficiaryName = "TEST",
                    AccountNumber = "1234567890",
                    Amount = "100.00",
                    ValueDate = "2026-06-03",
                }
            ],
        });

        Assert.False(result.Success);
        Assert.Equal("sourceAccount is required", result.Error);
    }
}
