using FluentAssertions;
using KoreNet.Sentinel.SA.Core.Triggers;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.SA.IntegrationTests;

public class KrptTriggerTests
{
    private readonly KrptTriggerExecutor _executor = new(NullLogger<KrptTriggerExecutor>.Instance);

    [Theory]
    [InlineData(KrptTriggerDefinitions.RunSweep)]
    [InlineData(KrptTriggerDefinitions.CaseOpen)]
    [InlineData(KrptTriggerDefinitions.CaseEscalateBankPosting)]
    [InlineData(KrptTriggerDefinitions.HoldClassifyCompliance)]
    [InlineData(KrptTriggerDefinitions.ChannelRefreshInternal)]
    public async Task UnwiredTriggers_Refuse(string triggerId)
    {
        var result = await _executor.ExecuteAsync(new KrptTriggerRequest
        {
            TriggerId = triggerId,
            Actor = "test-user",
            Reason = "integration test",
            Parameters = new Dictionary<string, string> { ["transactionId"] = Guid.NewGuid().ToString() }
        });

        result.Success.Should().BeFalse();
        result.Status.Should().Be("NOT_IMPLEMENTED");
        result.OutputLinks.Should().ContainKey("intended_endpoint");
    }

    [Fact]
    public async Task RunTransaction_WithoutApiClient_RefusesRatherThanReportingSuccess()
    {
        var result = await _executor.ExecuteAsync(new KrptTriggerRequest
        {
            TriggerId = KrptTriggerDefinitions.RunTransaction,
            Actor = "test-user",
            Parameters = new Dictionary<string, string> { ["transactionId"] = Guid.NewGuid().ToString() }
        });

        result.Success.Should().BeFalse();
        result.Status.Should().Be("NOT_CONFIGURED");
    }

    [Fact]
    public async Task RunTransaction_WithoutBearerToken_RefusesRatherThanCallingUnauthenticated()
    {
        var configured = new KrptTriggerExecutor(
            NullLogger<KrptTriggerExecutor>.Instance,
            new HttpClient(),
            "http://korenet-api.invalid");

        var result = await configured.ExecuteAsync(new KrptTriggerRequest
        {
            TriggerId = KrptTriggerDefinitions.RunTransaction,
            Actor = "test-user",
            Parameters = new Dictionary<string, string> { ["transactionId"] = Guid.NewGuid().ToString() }
        });

        result.Success.Should().BeFalse();
        result.Status.Should().Be("UNAUTHORIZED");
    }

    [Fact]
    public async Task RunTransaction_WithNonGuidTransactionId_Refuses()
    {
        var configured = new KrptTriggerExecutor(
            NullLogger<KrptTriggerExecutor>.Instance,
            new HttpClient(),
            "http://korenet-api.invalid");

        var result = await configured.ExecuteAsync(new KrptTriggerRequest
        {
            TriggerId = KrptTriggerDefinitions.RunTransaction,
            Actor = "test-user",
            BearerToken = "token",
            Parameters = new Dictionary<string, string> { ["transactionId"] = "not-a-guid" }
        });

        result.Success.Should().BeFalse();
        result.Status.Should().Be("INVALID_REQUEST");
    }

    [Fact]
    public async Task Refusal_IsDistinguishableFromUnknownTrigger()
    {
        var known = await _executor.ExecuteAsync(new KrptTriggerRequest
        {
            TriggerId = KrptTriggerDefinitions.RunSweep,
            Actor = "test-user"
        });

        known.Status.Should().Be("NOT_IMPLEMENTED");
        known.Status.Should().NotBe("UNKNOWN_TRIGGER");
    }

    [Fact]
    public async Task UnknownTrigger_ReturnsFalse()
    {
        var result = await _executor.ExecuteAsync(new KrptTriggerRequest
        {
            TriggerId = "KRPT.NONEXISTENT",
            Actor = "test-user"
        });

        result.Success.Should().BeFalse();
        result.Status.Should().Be("UNKNOWN_TRIGGER");
    }
}
