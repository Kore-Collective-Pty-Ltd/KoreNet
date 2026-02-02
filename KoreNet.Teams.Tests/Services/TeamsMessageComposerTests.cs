using KoreNet.Common.Enums;
using KoreNet.Shared.Teams.DTOs;
using KoreNet.Teams.Services;
using Xunit;
using System.Security.Cryptography;

namespace KoreNet.Teams.Tests.Services;

public class TeamsMessageComposerTests
{
    private readonly TeamsMessageComposer _composer;

    public TeamsMessageComposerTests()
    {
        _composer = new TeamsMessageComposer();
    }

    [Fact]
    public void ComposeRootMessage_IncludesSeverity()
    {
        var eventDto = CreateTestEvent(TeamsSeverity.Critical);
        var caseDto = CreateTestCase();

        var message = _composer.ComposeRootMessage(eventDto, caseDto);

        Assert.Contains("[SEV:CRITICAL]", message);
    }

    [Fact]
    public void ComposeRootMessage_IncludesCaseId()
    {
        var eventDto = CreateTestEvent();
        var caseDto = CreateTestCase();

        var message = _composer.ComposeRootMessage(eventDto, caseDto);

        Assert.Contains("[CASE:", message);
    }

    [Fact]
    public void ComposeRootMessage_IncludesBank()
    {
        var eventDto = CreateTestEvent();
        eventDto.Bank = "FNB";
        var caseDto = CreateTestCase();

        var message = _composer.ComposeRootMessage(eventDto, caseDto);

        Assert.Contains("[FNB]", message);
    }

    [Fact]
    public void ComposeRootMessage_IncludesAmount()
    {
        var eventDto = CreateTestEvent();
        eventDto.Amount = 1000000m;
        eventDto.Currency = "ZAR";
        var caseDto = CreateTestCase();

        var message = _composer.ComposeRootMessage(eventDto, caseDto);

        Assert.Contains("1,000,000", message);
        Assert.Contains("ZAR", message);
    }

    [Fact]
    public void ComposeRootMessage_IncludesKoreId()
    {
        var eventDto = CreateTestEvent();
        var koreId = new Guid(RandomNumberGenerator.GetBytes(16));
        eventDto.KoreId = koreId;
        var caseDto = CreateTestCase();

        var message = _composer.ComposeRootMessage(eventDto, caseDto);

        Assert.Contains("KoreId:", message);
    }

    [Fact]
    public void ComposeRootMessage_IncludesUetr()
    {
        var eventDto = CreateTestEvent();
        var uetr = new Guid(RandomNumberGenerator.GetBytes(16));
        eventDto.Uetr = uetr;
        var caseDto = CreateTestCase();

        var message = _composer.ComposeRootMessage(eventDto, caseDto);

        Assert.Contains("UETR:", message);
    }

    [Fact]
    public void ComposeRootMessage_ShowsNaForMissingUetr()
    {
        var eventDto = CreateTestEvent();
        eventDto.Uetr = null;
        var caseDto = CreateTestCase();

        var message = _composer.ComposeRootMessage(eventDto, caseDto);

        Assert.Contains("n/a", message);
    }

    [Fact]
    public void ComposeRootMessage_IncludesHumanSummary()
    {
        var eventDto = CreateTestEvent();
        eventDto.HumanSummary = "Test summary message";
        var caseDto = CreateTestCase();

        var message = _composer.ComposeRootMessage(eventDto, caseDto);

        Assert.Contains("Test summary message", message);
    }

    [Fact]
    public void ComposeRootMessage_IncludesNextAction()
    {
        var eventDto = CreateTestEvent();
        eventDto.NextAction = "Review and escalate";
        var caseDto = CreateTestCase();

        var message = _composer.ComposeRootMessage(eventDto, caseDto);

        Assert.Contains("Review and escalate", message);
    }

    [Fact]
    public void ComposeRootMessage_IsUnder25Lines()
    {
        var eventDto = CreateTestEvent();
        var caseDto = CreateTestCase();

        var message = _composer.ComposeRootMessage(eventDto, caseDto);
        var lineCount = message.Split('\n').Length;

        Assert.True(lineCount < 25, $"Message has {lineCount} lines, expected < 25");
    }

    [Fact]
    public void ComposeUpdateMessage_IncludesTimestamp()
    {
        var message = _composer.ComposeUpdateMessage(
            TeamsCaseState.AwaitingApproval,
            "State changed",
            "Approve release");

        Assert.Matches(@"\[\d{4}-\d{2}-\d{2}", message);
    }

    [Fact]
    public void ComposeUpdateMessage_IncludesState()
    {
        var message = _composer.ComposeUpdateMessage(
            TeamsCaseState.AwaitingApproval,
            "State changed",
            "Approve release");

        Assert.Contains("AWAITING_APPROVAL", message);
    }

    [Fact]
    public void ComposeApprovalRequestMessage_IncludesPolicy()
    {
        var message = _composer.ComposeApprovalRequestMessage(
            "actor-name",
            "Release",
            "abc123");

        Assert.Contains("Treasury Exec", message);
        Assert.Contains("Compliance Exec", message);
        Assert.Contains("2-person rule", message);
    }

    [Fact]
    public void ComposeExecutionMessage_IncludesExecutor()
    {
        var message = _composer.ComposeExecutionMessage(
            "executor-name",
            true,
            "Release",
            new Guid(RandomNumberGenerator.GetBytes(16)));

        Assert.Contains("executor-name", message);
    }

    [Fact]
    public void ComposeExecutionMessage_IncludesLickStatus()
    {
        var messageVerified = _composer.ComposeExecutionMessage(
            "executor-name",
            true,
            "Release",
            new Guid(RandomNumberGenerator.GetBytes(16)));

        var messageRejected = _composer.ComposeExecutionMessage(
            "executor-name",
            false,
            "Release",
            new Guid(RandomNumberGenerator.GetBytes(16)));

        Assert.Contains("Verified", messageVerified);
        Assert.Contains("Rejected", messageRejected);
    }

    [Fact]
    public void ComposeResolutionMessage_IncludesFinalState()
    {
        var message = _composer.ComposeResolutionMessage(
            "SPENDABLE",
            "proof-ref-123",
            "actor-name",
            TimeSpan.FromHours(2));

        Assert.Contains("SPENDABLE", message);
    }

    [Fact]
    public void ComposeResolutionMessage_IncludesDuration()
    {
        var message = _composer.ComposeResolutionMessage(
            "SPENDABLE",
            "proof-ref-123",
            "actor-name",
            TimeSpan.FromHours(2));

        Assert.Contains("2", message);
    }

    private static KoreNetEventDto CreateTestEvent(TeamsSeverity severity = TeamsSeverity.Warn)
    {
        return new KoreNetEventDto
        {
            EventType = "PAYMENT.LIMBO_DETECTED",
            Severity = severity,
            CorrelationId = new Guid(RandomNumberGenerator.GetBytes(16)),
            KoreId = new Guid(RandomNumberGenerator.GetBytes(16)),
            Uetr = new Guid(RandomNumberGenerator.GetBytes(16)),
            Trn = "TRN123456",
            Bank = "FNB",
            Amount = 100000m,
            Currency = "ZAR",
            Timestamp = DateTimeOffset.UtcNow,
            HumanSummary = "Payment stuck in limbo",
            NextAction = "Investigate and escalate"
        };
    }

    private static TeamsCaseDto CreateTestCase()
    {
        return new TeamsCaseDto
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            KoreId = new Guid(RandomNumberGenerator.GetBytes(16)),
            Uetr = new Guid(RandomNumberGenerator.GetBytes(16)),
            Trn = "TRN123456",
            Bank = "FNB",
            Severity = TeamsSeverity.Warn,
            State = TeamsCaseState.Open,
            TeamsTeamId = "team-123",
            TeamsChannelId = "channel-456",
            TeamsMessageId = "message-789",
            CreatedAt = DateTimeOffset.UtcNow,
            UpdatedAt = DateTimeOffset.UtcNow
        };
    }
}
