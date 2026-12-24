using KoreNet.API.Models;
using KoreNet.API.Services;
using KoreNet.API.Services.Omega777;
using KoreNet.OmegaEngine.Extensions;
using KoreNet.OmegaEngine.Omega777;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

/// <summary>OmegaEternal recovery through the banks' authenticated status polling.</summary>
public sealed class Omega777RecoveryTests
{
    private const string Uetr = "3f2b1c0d-9e8f-4a7b-8c6d-5e4f3a2b1c0d";

    [Theory]
    [InlineData("ACCP", null, BankStatusEnquiryOutcome.Accepted)]
    [InlineData("ACTC", null, BankStatusEnquiryOutcome.Accepted)]
    [InlineData(null, "ACSC", BankStatusEnquiryOutcome.Accepted)]
    [InlineData("ACCP", "RJCT", BankStatusEnquiryOutcome.Rejected)]
    [InlineData("PDNG", null, BankStatusEnquiryOutcome.Unavailable)]
    public void Status_codes_classify_conservatively(string? group, string? transaction, BankStatusEnquiryOutcome expected)
    {
        var result = H2HBankStatusEnquiry.Classify([("pain.002", group, transaction)], "REF", "ev");

        Assert.Equal(expected, result.Outcome);
        Assert.Equal(expected != BankStatusEnquiryOutcome.Unavailable, result.Authenticated);
    }

    [Fact]
    public void No_status_from_the_bank_is_never_treated_as_not_received()
    {
        var result = H2HBankStatusEnquiry.Classify([], null, "ev");

        Assert.Equal(BankStatusEnquiryOutcome.Unavailable, result.Outcome);
        Assert.False(result.Authenticated);
    }

    [Theory]
    [InlineData("ACCP", InstructionState.Transmitted)]
    [InlineData("RJCT", InstructionState.Rejected)]
    [InlineData(null, InstructionState.PendingReconciliation)]
    public async Task Unknown_FNB_outcome_is_resolved_only_by_the_bank_status_poll(string? polledStatus, InstructionState expected)
    {
        var provider = Omega777TestStack.Build(activateRoutes: true);
        var fnb = new Mock<IFnbApiService>();
        fnb.Setup(f => f.SubmitCrossBorderPain001Async(It.IsAny<FnbIso20022InitiationRequest>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new FnbIso20022InitiationResult { Success = false, Transmitted = null, Error = "connection reset" });
        fnb.Setup(f => f.PollCrossBorderStatusesAsync(Uetr, It.IsAny<string?>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(polledStatus is null
                ? []
                : [new FnbIso20022InboundAckRequest { Uetr = Uetr, MessageType = "pain.002.001.10", GroupStatus = polledStatus }]);

        var orchestration = new FnbIso20022OrchestrationService(
            fnb.Object, new FnbIso20022AckStore(), Mock.Of<IISO20022OrchestratorService>(),
            Mock.Of<ITreasuryReservationService>(), provider.GetRequiredService<Omega777BankBoundary>(),
            new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["FnbApi:RequireReservation"] = "false",
            }).Build(),
            NullLogger<FnbIso20022OrchestrationService>.Instance);

        var submitted = await orchestration.SubmitPain001Async(new FnbIso20022InitiationRequest
        {
            Pain001Xml = "<Document/>", Uetr = Uetr, Amount = 900m, Currency = "ZAR", CorrelationId = "corr-rec",
        });
        Assert.False(submitted.Success);

        var journal = provider.GetRequiredService<IInstructionJournal>();
        Assert.Equal(InstructionState.PendingReconciliation, (await journal.GetAsync(Uetr))!.State);

        var recovery = new RecoverableInstructionDispatcher(
            provider.GetRequiredService<IOutboundExecutionGate>(), journal,
            new RailRecoveryProfiles([new RailRecoveryProfile(Omega777BankBoundary.Rail, false, true)]),
            provider.GetRequiredService<IOmega777AuditSink>(),
            new H2HBankStatusEnquiry(fnb.Object, Mock.Of<ICapitecH2HApiService>(), Mock.Of<IStandardBankApiService>()));
        await recovery.RecoverAsync();

        Assert.Equal(expected, (await journal.GetAsync(Uetr))!.State);
        fnb.Verify(f => f.SubmitCrossBorderPain001Async(It.IsAny<FnbIso20022InitiationRequest>(), It.IsAny<CancellationToken>()), Times.Once);
    }

    [Fact]
    public async Task Singleton_dispatcher_resolves_scoped_bank_services_per_enquiry()
    {
        var services = new ServiceCollection()
            .AddLogging()
            .AddScoped(_ => Mock.Of<IFnbApiService>())
            .AddScoped(_ => Mock.Of<ICapitecH2HApiService>())
            .AddScoped(_ => Mock.Of<IStandardBankApiService>())
            .AddScoped<H2HBankStatusEnquiry>()
            .AddSingleton<IBankStatusEnquiry, ScopedBankStatusEnquiry>()
            .AddOmega777ExecutionControls(o =>
                o.RailRecoveryProfiles.Add(new RailRecoveryProfile(Omega777BankBoundary.Rail, false, true)));
        await using var provider = services.BuildServiceProvider(new ServiceProviderOptions
        {
            ValidateOnBuild = true,
            ValidateScopes = true,
        });

        var results = await provider.GetRequiredService<RecoverableInstructionDispatcher>().RecoverAsync();

        Assert.Empty(results);
    }
}
