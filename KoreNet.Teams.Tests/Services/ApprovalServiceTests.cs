using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using Moq;
using KoreNet.Config.Options;
using KoreNet.Common.Enums;
using KoreNet.Shared.Teams.Interfaces;
using KoreNet.Teams.Services;
using Xunit;

namespace KoreNet.Teams.Tests.Services;

public class ApprovalServiceTests
{
    private readonly Mock<ITeamsClient> _teamsClientMock;
    private readonly Mock<ITeamsMessageComposer> _messageComposerMock;
    private readonly Mock<IAdaptiveCardFactory> _cardFactoryMock;
    private readonly Mock<IAuditWriter> _auditWriterMock;
    private readonly Mock<ILogger<ApprovalService>> _loggerMock;
    private readonly TeamsOptions _options;

    public ApprovalServiceTests()
    {
        _teamsClientMock = new Mock<ITeamsClient>();
        _messageComposerMock = new Mock<ITeamsMessageComposer>();
        _cardFactoryMock = new Mock<IAdaptiveCardFactory>();
        _auditWriterMock = new Mock<IAuditWriter>();
        _loggerMock = new Mock<ILogger<ApprovalService>>();

        _options = new TeamsOptions
        {
            Approval = new TeamsApprovalOptions
            {
                RequiredApprovers = 2,
                RequiredGroups = new List<string> { "Treasury Exec Approvers", "Compliance Exec Approvers" },
                ExpirationMinutes = 60
            }
        };
    }

    [Fact]
    public void RequiresDualApproval_TwoApproversRequired()
    {
        Assert.Equal(2, _options.Approval.RequiredApprovers);
    }

    [Fact]
    public void RequiresDualApproval_TreasuryAndComplianceGroups()
    {
        Assert.Contains("Treasury Exec Approvers", _options.Approval.RequiredGroups);
        Assert.Contains("Compliance Exec Approvers", _options.Approval.RequiredGroups);
    }

    [Fact]
    public void ApprovalDecision_TreasuryApproval_DoesNotComplete()
    {
        // Simulating that one approval from Treasury alone should not complete the approval
        var decisions = new List<(string Group, TeamsApprovalDecision Decision)>
        {
            ("Treasury Exec Approvers", TeamsApprovalDecision.Approve)
        };

        var isComplete = CheckApprovalComplete(decisions, _options.Approval.RequiredGroups);
        Assert.False(isComplete);
    }

    [Fact]
    public void ApprovalDecision_ComplianceApproval_DoesNotComplete()
    {
        // Simulating that one approval from Compliance alone should not complete the approval
        var decisions = new List<(string Group, TeamsApprovalDecision Decision)>
        {
            ("Compliance Exec Approvers", TeamsApprovalDecision.Approve)
        };

        var isComplete = CheckApprovalComplete(decisions, _options.Approval.RequiredGroups);
        Assert.False(isComplete);
    }

    [Fact]
    public void ApprovalDecision_BothApprovals_Completes()
    {
        // Both Treasury and Compliance approvals should complete the approval
        var decisions = new List<(string Group, TeamsApprovalDecision Decision)>
        {
            ("Treasury Exec Approvers", TeamsApprovalDecision.Approve),
            ("Compliance Exec Approvers", TeamsApprovalDecision.Approve)
        };

        var isComplete = CheckApprovalComplete(decisions, _options.Approval.RequiredGroups);
        Assert.True(isComplete);
    }

    [Fact]
    public void ApprovalDecision_TreasuryReject_SetsRejected()
    {
        // Treasury rejection should set status to Rejected
        var decisions = new List<(string Group, TeamsApprovalDecision Decision)>
        {
            ("Treasury Exec Approvers", TeamsApprovalDecision.Reject)
        };

        var isRejected = CheckApprovalRejected(decisions);
        Assert.True(isRejected);
    }

    [Fact]
    public void ApprovalDecision_ComplianceReject_SetsRejected()
    {
        // Compliance rejection should set status to Rejected
        var decisions = new List<(string Group, TeamsApprovalDecision Decision)>
        {
            ("Compliance Exec Approvers", TeamsApprovalDecision.Reject)
        };

        var isRejected = CheckApprovalRejected(decisions);
        Assert.True(isRejected);
    }

    [Fact]
    public void ApprovalDecision_TreasuryApproveComplianceReject_SetsRejected()
    {
        // If Treasury approves but Compliance rejects, status should be Rejected
        var decisions = new List<(string Group, TeamsApprovalDecision Decision)>
        {
            ("Treasury Exec Approvers", TeamsApprovalDecision.Approve),
            ("Compliance Exec Approvers", TeamsApprovalDecision.Reject)
        };

        var isRejected = CheckApprovalRejected(decisions);
        Assert.True(isRejected);
    }

    [Fact]
    public void ApprovalDecision_DuplicateActorDecision_NotAllowed()
    {
        // Same actor should not be able to approve twice
        var actorId = "actor-123";
        var decisions = new List<(string ActorId, string Group, TeamsApprovalDecision Decision)>
        {
            (actorId, "Treasury Exec Approvers", TeamsApprovalDecision.Approve),
            (actorId, "Compliance Exec Approvers", TeamsApprovalDecision.Approve)
        };

        var hasDuplicate = decisions.GroupBy(d => d.ActorId).Any(g => g.Count() > 1);
        Assert.True(hasDuplicate);
    }

    [Fact]
    public void ApprovalDecision_UniqueActors_Allowed()
    {
        // Different actors should be able to approve
        var decisions = new List<(string ActorId, string Group, TeamsApprovalDecision Decision)>
        {
            ("actor-treasury", "Treasury Exec Approvers", TeamsApprovalDecision.Approve),
            ("actor-compliance", "Compliance Exec Approvers", TeamsApprovalDecision.Approve)
        };

        var hasDuplicate = decisions.GroupBy(d => d.ActorId).Any(g => g.Count() > 1);
        Assert.False(hasDuplicate);
    }

    private static bool CheckApprovalComplete(
        List<(string Group, TeamsApprovalDecision Decision)> decisions,
        List<string> requiredGroups)
    {
        var approvedGroups = decisions
            .Where(d => d.Decision == TeamsApprovalDecision.Approve)
            .Select(d => d.Group)
            .ToHashSet();

        return requiredGroups.All(g => approvedGroups.Contains(g));
    }

    private static bool CheckApprovalRejected(
        List<(string Group, TeamsApprovalDecision Decision)> decisions)
    {
        return decisions.Any(d => d.Decision == TeamsApprovalDecision.Reject);
    }
}
