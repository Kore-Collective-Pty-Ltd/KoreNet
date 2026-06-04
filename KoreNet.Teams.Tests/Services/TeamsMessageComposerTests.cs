using KoreNet.Common.Enums;
using KoreNet.Common.Constants;
using KoreNet.Shared.Teams.DTOs;
using KoreNet.Teams.Services;
using KoreNet.Config.Options;
using Microsoft.Extensions.Options;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.Teams.Tests.Services;

public class TeamsMessageComposerTests
{
    private readonly TeamsMessageComposer _composer;

    public TeamsMessageComposerTests()
    {
        var options = Options.Create(new TeamsOptions());
        _composer = new TeamsMessageComposer(options, NullLogger<TeamsMessageComposer>.Instance);
    }

    [Fact]
    public void ComposeRootCaseMessage_IncludesSeverity()
    {
        var eventDto = CreateTestEvent(TeamsConstants.Severity.Critical);
        var caseDto = CreateTestCase();

        var message = _composer.ComposeRootCaseMessage(caseDto, eventDto);

        Assert.Contains("[SEV:CRITICAL]", message);
    }

    [Fact]
    public void ComposeRootCaseMessage_IncludesCaseId()
    {
        var eventDto = CreateTestEvent();
        var caseDto = CreateTestCase();

        var message = _composer.ComposeRootCaseMessage(caseDto, eventDto);

        Assert.Contains("[CASE:", message);
    }

    [Fact]
    public void ComposeRootCaseMessage_IncludesBank()
    {
        var eventDto = CreateTestEvent();
        eventDto.Bank = "FNB";
        var caseDto = CreateTestCase();

        var message = _composer.ComposeRootCaseMessage(caseDto, eventDto);

        Assert.Contains("[FNB]", message);
    }

    [Fact]
    public void ComposeRootCaseMessage_IncludesAmount()
    {
        var eventDto = CreateTestEvent();
        eventDto.Amount = 1000000m;
        eventDto.Currency = "ZAR";
        var caseDto = CreateTestCase();

        var message = _composer.ComposeRootCaseMessage(caseDto, eventDto);
        var formattedAmount = _composer.FormatAmount(eventDto.Amount, eventDto.Currency);

        Assert.Contains(formattedAmount, message);
    }

    [Fact]
    public void ComposeRootCaseMessage_IncludesKoreId()
    {
        var eventDto = CreateTestEvent();
        var koreId = Guid.NewGuid();
        eventDto.KoreId = koreId;
        var caseDto = CreateTestCase();

        var message = _composer.ComposeRootCaseMessage(caseDto, eventDto);

        Assert.Contains("KoreId:", message);
    }

    [Fact]
    public void ComposeRootCaseMessage_IncludesUetr()
    {
        var eventDto = CreateTestEvent();
        var uetr = Guid.NewGuid();
        eventDto.Uetr = uetr;
        var caseDto = CreateTestCase();

        var message = _composer.ComposeRootCaseMessage(caseDto, eventDto);

        Assert.Contains("UETR:", message);
    }

    [Fact]
    public void ComposeRootCaseMessage_ShowsNaForMissingUetr()
    {
        var eventDto = CreateTestEvent();
        eventDto.Uetr = null;
        var caseDto = CreateTestCase();

        var message = _composer.ComposeRootCaseMessage(caseDto, eventDto);

        Assert.Contains("n/a", message);
    }

    [Fact]
    public void ComposeRootCaseMessage_IncludesHumanSummary()
    {
        var eventDto = CreateTestEvent();
        eventDto.HumanSummary = "Test summary message";
        var caseDto = CreateTestCase();

        var message = _composer.ComposeRootCaseMessage(caseDto, eventDto);

        Assert.Contains("Test summary message", message);
    }

    [Fact]
    public void ComposeRootCaseMessage_IncludesNextAction()
    {
        var eventDto = CreateTestEvent();
        eventDto.NextAction = "Review and escalate";
        var caseDto = CreateTestCase();

        var message = _composer.ComposeRootCaseMessage(caseDto, eventDto);

        Assert.Contains("Review and escalate", message);
    }

    [Fact]
    public void ComposeRootCaseMessage_IsUnder25Lines()
    {
        var eventDto = CreateTestEvent();
        var caseDto = CreateTestCase();

        var message = _composer.ComposeRootCaseMessage(caseDto, eventDto);
        var lineCount = message.Split('\n').Length;

        Assert.True(lineCount < 25, $"Message has {lineCount} lines, expected < 25");
    }

    [Fact]
    public void ComposeUpdateMessage_IncludesTimestamp()
    {
        var caseDto = CreateTestCase();
        caseDto.StateString = "AWAITING_APPROVAL";

        var message = _composer.ComposeUpdateMessage(caseDto, "State changed", "delta detail", "Approve release");

        Assert.Matches(@"\[\d{4}-\d{2}-\d{2}", message);
    }

    [Fact]
    public void ComposeUpdateMessage_IncludesState()
    {
        var caseDto = CreateTestCase();
        caseDto.StateString = "AWAITING_APPROVAL";

        var message = _composer.ComposeUpdateMessage(caseDto, "State changed", "delta detail", "Approve release");

        Assert.Contains("AWAITING_APPROVAL", message);
    }

    [Fact]
    public void ComposeApprovalRequestMessage_IncludesPolicy()
    {
        var caseDto = CreateTestCase();
        var approval = new TeamsApprovalDto
        {
            ActionName = "Release",
            ActionHashShort = "abc123"
        };

        var message = _composer.ComposeApprovalRequestMessage(
            caseDto,
            approval,
            "actor-name");

        Assert.Contains("Treasury Exec", message);
        Assert.Contains("Compliance Exec", message);
        Assert.Contains("2-person rule", message);
    }

    [Fact]
    public void ComposeExecutionMessage_IncludesExecutor()
    {
        var caseDto = CreateTestCase();

        var message = _composer.ComposeExecutionMessage(
            caseDto,
            "executor-name",
            true,
            "Release",
            Guid.NewGuid());

        Assert.Contains("executor-name", message);
    }

    [Fact]
    public void ComposeExecutionMessage_IncludesLickStatus()
    {
        var caseDto = CreateTestCase();

        var messageVerified = _composer.ComposeExecutionMessage(
            caseDto,
            "executor-name",
            true,
            "Release",
            Guid.NewGuid());

        var messageRejected = _composer.ComposeExecutionMessage(
            caseDto,
            "executor-name",
            false,
            "Release",
            Guid.NewGuid());

        Assert.Contains("Verified", messageVerified);
        Assert.Contains("Rejected", messageRejected);
    }

    [Fact]
    public void ComposeResolutionMessage_IncludesFinalState()
    {
        var caseDto = CreateTestCase();

        var message = _composer.ComposeResolutionMessage(
            caseDto,
            "SPENDABLE",
            "proof-ref-123",
            "actor-name",
            TimeSpan.FromHours(2));

        Assert.Contains("SPENDABLE", message);
    }

    [Fact]
    public void ComposeResolutionMessage_IncludesDuration()
    {
        var caseDto = CreateTestCase();

        var message = _composer.ComposeResolutionMessage(
            caseDto,
            "SPENDABLE",
            "proof-ref-123",
            "actor-name",
            TimeSpan.FromHours(2));

        Assert.Contains("2", message);
    }

    [Fact]
    public void RedactSensitiveInfo_MasksLongAccountNumbers()
    {
        var redacted = _composer.RedactSensitiveInfo("acct 1234567890123456");
        Assert.DoesNotContain("1234567890123456", redacted);
        Assert.Contains("****", redacted);
    }

    private static KoreNetEventDto CreateTestEvent(string severity = TeamsConstants.Severity.Warn)
    {
        return new KoreNetEventDto
        {
            EventType = "PAYMENT.LIMBO_DETECTED",
            Severity = severity,
            CorrelationId = Guid.NewGuid(),
            KoreId = Guid.NewGuid(),
            Uetr = Guid.NewGuid(),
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
            Id = Guid.NewGuid(),
            KoreId = Guid.NewGuid(),
            Uetr = Guid.NewGuid(),
            Trn = "TRN123456",
            Bank = "FNB",
            Severity = (int)TeamsSeverity.Warn,
            State = (int)TeamsCaseState.Open,
            StateString = "OPEN",
            TeamsTeamId = "team-123",
            TeamsChannelId = "channel-456",
            TeamsMessageId = "message-789",
            CreatedAt = DateTime.UtcNow,
            UpdatedAt = DateTime.UtcNow
        };
    }
}
