using Microsoft.Extensions.Options;
using KoreNet.Config.Options;
using KoreNet.Common.Enums;
using KoreNet.Teams.Services;
using Xunit;

namespace KoreNet.Teams.Tests.Services;

public class RbacEvaluatorTests
{
    private readonly RbacEvaluator _evaluator;
    private readonly TeamsRbacOptions _options;

    public RbacEvaluatorTests()
    {
        _options = new TeamsRbacOptions
        {
            GroupMappings = new TeamsGroupMappingsOptions
            {
                TreasuryExecApprovers = "Treasury Exec Approvers",
                ComplianceExecApprovers = "Compliance Exec Approvers",
                KorenetOpsOperators = "KoreNet Ops Operators",
                SentinelUsers = "Sentinel Users"
            }
        };

        _evaluator = new RbacEvaluator(Options.Create(_options));
    }

    [Fact]
    public void GetRolesForGroups_TreasuryGroup_ReturnsApproverTreasury()
    {
        var groups = new List<string> { "Treasury Exec Approvers" };
        var roles = _evaluator.GetRolesForGroups(groups);

        Assert.Contains(TeamsRole.ApproverTreasury, roles);
    }

    [Fact]
    public void GetRolesForGroups_ComplianceGroup_ReturnsApproverCompliance()
    {
        var groups = new List<string> { "Compliance Exec Approvers" };
        var roles = _evaluator.GetRolesForGroups(groups);

        Assert.Contains(TeamsRole.ApproverCompliance, roles);
    }

    [Fact]
    public void GetRolesForGroups_OperatorsGroup_ReturnsOperator()
    {
        var groups = new List<string> { "KoreNet Ops Operators" };
        var roles = _evaluator.GetRolesForGroups(groups);

        Assert.Contains(TeamsRole.Operator, roles);
    }

    [Fact]
    public void GetRolesForGroups_SentinelGroup_ReturnsSentinelExecutor()
    {
        var groups = new List<string> { "Sentinel Users" };
        var roles = _evaluator.GetRolesForGroups(groups);

        Assert.Contains(TeamsRole.SentinelExecutor, roles);
    }

    [Fact]
    public void GetRolesForGroups_MultipleGroups_ReturnsMultipleRoles()
    {
        var groups = new List<string> 
        { 
            "Treasury Exec Approvers", 
            "KoreNet Ops Operators" 
        };
        var roles = _evaluator.GetRolesForGroups(groups);

        Assert.Contains(TeamsRole.ApproverTreasury, roles);
        Assert.Contains(TeamsRole.Operator, roles);
    }

    [Fact]
    public void GetRolesForGroups_UnknownGroup_ReturnsEmpty()
    {
        var groups = new List<string> { "Unknown Group" };
        var roles = _evaluator.GetRolesForGroups(groups);

        Assert.Empty(roles);
    }

    [Fact]
    public void HasRole_WithMatchingRole_ReturnsTrue()
    {
        var groups = new List<string> { "KoreNet Ops Operators" };
        var result = _evaluator.HasRole(groups, TeamsRole.Operator);

        Assert.True(result);
    }

    [Fact]
    public void HasRole_WithoutMatchingRole_ReturnsFalse()
    {
        var groups = new List<string> { "KoreNet Ops Operators" };
        var result = _evaluator.HasRole(groups, TeamsRole.SentinelExecutor);

        Assert.False(result);
    }

    [Fact]
    public void HasAnyRole_WithOneMatchingRole_ReturnsTrue()
    {
        var groups = new List<string> { "KoreNet Ops Operators" };
        var requiredRoles = new[] { TeamsRole.Operator, TeamsRole.SentinelExecutor };
        var result = _evaluator.HasAnyRole(groups, requiredRoles);

        Assert.True(result);
    }

    [Fact]
    public void HasAnyRole_WithNoMatchingRole_ReturnsFalse()
    {
        var groups = new List<string> { "Unknown Group" };
        var requiredRoles = new[] { TeamsRole.Operator, TeamsRole.SentinelExecutor };
        var result = _evaluator.HasAnyRole(groups, requiredRoles);

        Assert.False(result);
    }

    [Fact]
    public void CanApprove_WithTreasuryRole_ReturnsTrue()
    {
        var groups = new List<string> { "Treasury Exec Approvers" };
        var result = _evaluator.CanApprove(groups);

        Assert.True(result);
    }

    [Fact]
    public void CanApprove_WithComplianceRole_ReturnsTrue()
    {
        var groups = new List<string> { "Compliance Exec Approvers" };
        var result = _evaluator.CanApprove(groups);

        Assert.True(result);
    }

    [Fact]
    public void CanApprove_WithOperatorRole_ReturnsFalse()
    {
        var groups = new List<string> { "KoreNet Ops Operators" };
        var result = _evaluator.CanApprove(groups);

        Assert.False(result);
    }

    [Fact]
    public void CanExecute_WithSentinelRole_ReturnsTrue()
    {
        var groups = new List<string> { "Sentinel Users" };
        var result = _evaluator.CanExecute(groups);

        Assert.True(result);
    }

    [Fact]
    public void CanExecute_WithOperatorRole_ReturnsFalse()
    {
        var groups = new List<string> { "KoreNet Ops Operators" };
        var result = _evaluator.CanExecute(groups);

        Assert.False(result);
    }

    [Fact]
    public void CanOperate_WithOperatorRole_ReturnsTrue()
    {
        var groups = new List<string> { "KoreNet Ops Operators" };
        var result = _evaluator.CanOperate(groups);

        Assert.True(result);
    }

    [Fact]
    public void CanOperate_WithApproverRole_ReturnsFalse()
    {
        var groups = new List<string> { "Treasury Exec Approvers" };
        var result = _evaluator.CanOperate(groups);

        Assert.False(result);
    }
}
