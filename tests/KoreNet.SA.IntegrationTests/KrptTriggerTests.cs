using FluentAssertions;
using KoreNet.Sentinel.SA.Core.Triggers;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.SA.IntegrationTests;

public class KrptTriggerTests
{
    private readonly KrptTriggerExecutor _executor = new(NullLogger<KrptTriggerExecutor>.Instance);

    [Theory]
    [InlineData(KrptTriggerDefinitions.RunTransaction)]
    [InlineData(KrptTriggerDefinitions.RunSweep)]
    [InlineData(KrptTriggerDefinitions.CaseOpen)]
    public async Task NonApprovalTriggers_ExecuteSuccessfully(string triggerId)
    {
        var result = await _executor.ExecuteAsync(new KrptTriggerRequest
        {
            TriggerId = triggerId,
            Actor = "test-user",
            Reason = "integration test",
            Parameters = new Dictionary<string, string> { ["transactionId"] = Guid.NewGuid().ToString() }
        });

        result.Success.Should().BeTrue();
        result.Status.Should().Be("DISPATCHED");
    }

    [Theory]
    [InlineData(KrptTriggerDefinitions.CaseEscalateBankPosting)]
    [InlineData(KrptTriggerDefinitions.ChannelRefreshInternal)]
    public async Task ApprovalTriggers_ReturnApprovalRequired(string triggerId)
    {
        var result = await _executor.ExecuteAsync(new KrptTriggerRequest
        {
            TriggerId = triggerId,
            Actor = "test-user",
            RequiresApproval = true,
            Parameters = new Dictionary<string, string> { ["caseId"] = Guid.NewGuid().ToString() }
        });

        result.Success.Should().BeTrue();
        result.Status.Should().Be("APPROVAL_REQUIRED");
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
