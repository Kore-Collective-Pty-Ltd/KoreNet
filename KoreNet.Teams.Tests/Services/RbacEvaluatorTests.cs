using Microsoft.Extensions.Options;
using Microsoft.Extensions.Logging.Abstractions;
using KoreNet.Config.Options;
using KoreNet.Common.Constants;
using KoreNet.Teams.Services;
using Xunit;

namespace KoreNet.Teams.Tests.Services;

public class RbacEvaluatorTests
{
    private readonly RbacEvaluator _evaluator;

    public RbacEvaluatorTests()
    {
        var options = new TeamsRbacOptions
        {
            GroupRoleMappings = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
            {
                ["Treasury Exec Approvers"] = TeamsConstants.RbacRoles.ApproverTreasury,
                ["Compliance Exec Approvers"] = TeamsConstants.RbacRoles.ApproverCompliance,
                ["KoreNet Ops Operators"] = TeamsConstants.RbacRoles.Operator,
                ["Sentinel Users"] = TeamsConstants.RbacRoles.SentinelExecutor
            },
            AllowAdminOverride = true
        };

        _evaluator = new RbacEvaluator(Options.Create(options), NullLogger<RbacEvaluator>.Instance);
    }

    [Fact]
    public void GetRolesForGroups_TreasuryGroup_ReturnsApproverTreasury()
    {
        var groups = new List<string> { "Treasury Exec Approvers" };
        var roles = _evaluator.GetRolesForGroups(groups);

        Assert.Contains(TeamsConstants.RbacRoles.ApproverTreasury, roles);
    }

    [Fact]
    public void GetRolesForGroups_ComplianceGroup_ReturnsApproverCompliance()
    {
        var groups = new List<string> { "Compliance Exec Approvers" };
        var roles = _evaluator.GetRolesForGroups(groups);

        Assert.Contains(TeamsConstants.RbacRoles.ApproverCompliance, roles);
    }

    [Fact]
    public void GetRolesForGroups_OperatorsGroup_ReturnsOperator()
    {
        var groups = new List<string> { "KoreNet Ops Operators" };
        var roles = _evaluator.GetRolesForGroups(groups);

        Assert.Contains(TeamsConstants.RbacRoles.Operator, roles);
    }

    [Fact]
    public void GetRolesForGroups_SentinelGroup_ReturnsSentinelExecutor()
    {
        var groups = new List<string> { "Sentinel Users" };
        var roles = _evaluator.GetRolesForGroups(groups);

        Assert.Contains(TeamsConstants.RbacRoles.SentinelExecutor, roles);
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

        Assert.Contains(TeamsConstants.RbacRoles.ApproverTreasury, roles);
        Assert.Contains(TeamsConstants.RbacRoles.Operator, roles);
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
        var result = _evaluator.HasRole(groups, TeamsConstants.RbacRoles.Operator);

        Assert.True(result);
    }

    [Fact]
    public void HasRole_WithoutMatchingRole_ReturnsFalse()
    {
        var groups = new List<string> { "KoreNet Ops Operators" };
        var result = _evaluator.HasRole(groups, TeamsConstants.RbacRoles.SentinelExecutor);

        Assert.False(result);
    }

    [Fact]
    public void EvaluateForAction_WithOperatorCanTrace_ReturnsAllowed()
    {
        var groups = new List<string> { "KoreNet Ops Operators" };
        var result = _evaluator.EvaluateForAction("actor-1", groups, "trace");

        Assert.True(result.Allowed);
    }

    [Fact]
    public void EvaluateForAction_UnknownGroupCannotExecute_ReturnsDenied()
    {
        var groups = new List<string> { "Unknown Group" };
        var result = _evaluator.EvaluateForAction("actor-1", groups, "execute");

        Assert.False(result.Allowed);
    }

    [Fact]
    public void IsTreasuryApprover_WithTreasuryRole_ReturnsTrue()
    {
        var groups = new List<string> { "Treasury Exec Approvers" };
        var result = _evaluator.IsTreasuryApprover(groups);

        Assert.True(result);
    }

    [Fact]
    public void IsComplianceApprover_WithComplianceRole_ReturnsTrue()
    {
        var groups = new List<string> { "Compliance Exec Approvers" };
        var result = _evaluator.IsComplianceApprover(groups);

        Assert.True(result);
    }

    [Fact]
    public void IsTreasuryApprover_WithOperatorRole_ReturnsFalse()
    {
        var groups = new List<string> { "KoreNet Ops Operators" };
        var result = _evaluator.IsTreasuryApprover(groups);

        Assert.False(result);
    }

    [Fact]
    public void IsSentinelExecutor_WithSentinelRole_ReturnsTrue()
    {
        var groups = new List<string> { "Sentinel Users" };
        var result = _evaluator.IsSentinelExecutor(groups);

        Assert.True(result);
    }

    [Fact]
    public void IsSentinelExecutor_WithOperatorRole_ReturnsFalse()
    {
        var groups = new List<string> { "KoreNet Ops Operators" };
        var result = _evaluator.IsSentinelExecutor(groups);

        Assert.False(result);
    }

    [Fact]
    public void IsOperator_WithOperatorRole_ReturnsTrue()
    {
        var groups = new List<string> { "KoreNet Ops Operators" };
        var result = _evaluator.IsOperator(groups);

        Assert.True(result);
    }

    [Fact]
    public void IsOperator_WithApproverRole_ReturnsFalse()
    {
        var groups = new List<string> { "Treasury Exec Approvers" };
        var result = _evaluator.IsOperator(groups);

        Assert.False(result);
    }
}
