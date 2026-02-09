using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using KoreNet.Common.Constants;
using KoreNet.Config.Options;
using KoreNet.Shared.Teams.DTOs;
using KoreNet.Shared.Teams.Interfaces;

namespace KoreNet.Teams.Services;

/// <summary>
/// Implementation of RBAC evaluator for Teams integration.
/// Evaluates access based on Azure AD group memberships.
/// </summary>
public sealed class RbacEvaluator : IRbacEvaluator
{
    private readonly TeamsRbacOptions _options;
    private readonly ILogger<RbacEvaluator> _logger;

    public RbacEvaluator(
        IOptions<TeamsRbacOptions> options,
        ILogger<RbacEvaluator> logger)
    {
        _options = options.Value;
        _logger = logger;
    }

    /// <inheritdoc />
    public RbacEvaluationResponse Evaluate(
        string actorAadId,
        IEnumerable<string> actorGroups,
        IEnumerable<string> requiredRoles)
    {
        var groupsList = actorGroups.ToList();
        var requiredRolesList = requiredRoles.ToList();
        var actorRoles = GetRolesForGroups(groupsList);

        _logger.LogDebug("Evaluating RBAC for actor {ActorId} with groups [{Groups}], required roles [{RequiredRoles}]",
            actorAadId, string.Join(", ", groupsList), string.Join(", ", requiredRolesList));

        // Check if actor has admin role and admin override is allowed
        if (_options.AllowAdminOverride && actorRoles.Contains(TeamsConstants.RbacRoles.Admin))
        {
            _logger.LogDebug("Actor {ActorId} has admin role, granting access via admin override", actorAadId);
            return new RbacEvaluationResponse
            {
                Allowed = true,
                ActorAadId = actorAadId,
                Roles = actorRoles.ToList(),
                Groups = groupsList
            };
        }

        // Check if actor has any of the required roles
        var hasRequiredRole = requiredRolesList.Any(required =>
            actorRoles.Any(actual => actual.Equals(required, StringComparison.OrdinalIgnoreCase)));

        if (hasRequiredRole)
        {
            _logger.LogDebug("Actor {ActorId} has required role, granting access", actorAadId);
            return new RbacEvaluationResponse
            {
                Allowed = true,
                ActorAadId = actorAadId,
                Roles = actorRoles.ToList(),
                Groups = groupsList
            };
        }

        // Access denied
        var denialReason = $"Actor does not have any of the required roles: {string.Join(", ", requiredRolesList)}";
        _logger.LogWarning("RBAC denied for actor {ActorId}: {Reason}", actorAadId, denialReason);

        if (_options.LogEvaluations)
        {
            _logger.LogInformation("RBAC evaluation: Actor={ActorId}, Groups=[{Groups}], Roles=[{Roles}], Required=[{Required}], Result=DENIED",
                actorAadId, string.Join(", ", groupsList), string.Join(", ", actorRoles), string.Join(", ", requiredRolesList));
        }

        return new RbacEvaluationResponse
        {
            Allowed = false,
            ActorAadId = actorAadId,
            Roles = actorRoles.ToList(),
            Groups = groupsList,
            DenialReason = denialReason
        };
    }

    /// <inheritdoc />
    public RbacEvaluationResponse EvaluateForAction(
        string actorAadId,
        IEnumerable<string> actorGroups,
        string actionType)
    {
        var requiredRoles = GetRequiredRolesForAction(actionType);
        return Evaluate(actorAadId, actorGroups, requiredRoles);
    }

    /// <inheritdoc />
    public IReadOnlyList<string> GetRolesForGroups(IEnumerable<string> actorGroups)
    {
        var roles = new HashSet<string>(StringComparer.OrdinalIgnoreCase);

        foreach (var group in actorGroups)
        {
            var role = MapGroupToRole(group);
            if (!string.IsNullOrEmpty(role))
            {
                roles.Add(role);
            }
        }

        return roles.ToList();
    }

    /// <inheritdoc />
    public string? MapGroupToRole(string groupName)
    {
        if (string.IsNullOrEmpty(groupName))
        {
            return null;
        }

        // Check configured mappings first
        if (_options.GroupRoleMappings.TryGetValue(groupName, out var role))
        {
            return role;
        }

        // Check default mappings
        return groupName switch
        {
            TeamsConstants.AadGroups.TreasuryExecApprovers => TeamsConstants.RbacRoles.ApproverTreasury,
            TeamsConstants.AadGroups.ComplianceExecApprovers => TeamsConstants.RbacRoles.ApproverCompliance,
            TeamsConstants.AadGroups.KoreNetOpsOperators => TeamsConstants.RbacRoles.Operator,
            TeamsConstants.AadGroups.SentinelUsers => TeamsConstants.RbacRoles.SentinelExecutor,
            TeamsConstants.AadGroups.KoreNetAdmins => TeamsConstants.RbacRoles.Admin,
            _ => null
        };
    }

    /// <inheritdoc />
    public bool HasRole(IEnumerable<string> actorGroups, string role)
    {
        var roles = GetRolesForGroups(actorGroups);
        return roles.Any(r => r.Equals(role, StringComparison.OrdinalIgnoreCase));
    }

    /// <inheritdoc />
    public bool IsOperator(IEnumerable<string> actorGroups)
    {
        var groupsList = actorGroups.ToList();
        return HasRole(groupsList, TeamsConstants.RbacRoles.Operator) ||
               HasRole(groupsList, TeamsConstants.RbacRoles.Admin);
    }

    /// <inheritdoc />
    public bool IsTreasuryApprover(IEnumerable<string> actorGroups)
    {
        var groupsList = actorGroups.ToList();
        return HasRole(groupsList, TeamsConstants.RbacRoles.ApproverTreasury) ||
               HasRole(groupsList, TeamsConstants.RbacRoles.Admin);
    }

    /// <inheritdoc />
    public bool IsComplianceApprover(IEnumerable<string> actorGroups)
    {
        var groupsList = actorGroups.ToList();
        return HasRole(groupsList, TeamsConstants.RbacRoles.ApproverCompliance) ||
               HasRole(groupsList, TeamsConstants.RbacRoles.Admin);
    }

    /// <inheritdoc />
    public bool IsSentinelExecutor(IEnumerable<string> actorGroups)
    {
        var groupsList = actorGroups.ToList();
        return HasRole(groupsList, TeamsConstants.RbacRoles.SentinelExecutor) ||
               HasRole(groupsList, TeamsConstants.RbacRoles.Admin);
    }

    /// <inheritdoc />
    public bool IsAdmin(IEnumerable<string> actorGroups)
    {
        return HasRole(actorGroups, TeamsConstants.RbacRoles.Admin);
    }

    /// <inheritdoc />
    public IReadOnlyList<string> GetRequiredRolesForAction(string actionType)
    {
        var normalizedAction = actionType.ToLowerInvariant();

        // Check configured mappings first
        if (_options.ActionRoleMappings.TryGetValue(normalizedAction, out var roles))
        {
            return roles;
        }

        // Default mappings
        return normalizedAction switch
        {
            "trace" => new[] { TeamsConstants.RbacRoles.Operator, TeamsConstants.RbacRoles.Admin },
            "escalate" => new[] { TeamsConstants.RbacRoles.Operator, TeamsConstants.RbacRoles.Admin },
            "approve" => new[] { TeamsConstants.RbacRoles.ApproverTreasury, TeamsConstants.RbacRoles.ApproverCompliance, TeamsConstants.RbacRoles.Admin },
            "reject" => new[] { TeamsConstants.RbacRoles.ApproverTreasury, TeamsConstants.RbacRoles.ApproverCompliance, TeamsConstants.RbacRoles.Admin },
            "execute" => new[] { TeamsConstants.RbacRoles.SentinelExecutor, TeamsConstants.RbacRoles.Admin },
            "release" => new[] { TeamsConstants.RbacRoles.Operator, TeamsConstants.RbacRoles.Admin },
            "view_case" => new[] { TeamsConstants.RbacRoles.Operator, TeamsConstants.RbacRoles.ApproverTreasury, TeamsConstants.RbacRoles.ApproverCompliance, TeamsConstants.RbacRoles.SentinelExecutor, TeamsConstants.RbacRoles.Viewer, TeamsConstants.RbacRoles.Admin },
            "view_pack" => new[] { TeamsConstants.RbacRoles.Operator, TeamsConstants.RbacRoles.ApproverTreasury, TeamsConstants.RbacRoles.ApproverCompliance, TeamsConstants.RbacRoles.SentinelExecutor, TeamsConstants.RbacRoles.Viewer, TeamsConstants.RbacRoles.Admin },
            _ => _options.EnforceStrict ? Array.Empty<string>() : new[] { TeamsConstants.RbacRoles.Admin }
        };
    }

    /// <inheritdoc />
    public async Task<RbacEvaluationResponse> EvaluateAsync(
        string actorAadId,
        IEnumerable<string> actorGroups,
        string requiredRole,
        string actionType)
    {
        var groupsList = actorGroups.ToList();
        var actorRoles = GetRolesForGroups(groupsList);

        _logger.LogDebug("Async RBAC evaluation for actor {ActorId}, required role {RequiredRole}, action {ActionType}",
            actorAadId, requiredRole, actionType);

        // Check if actor has admin role and admin override is allowed
        if (_options.AllowAdminOverride && actorRoles.Contains(TeamsConstants.RbacRoles.Admin))
        {
            _logger.LogDebug("Actor {ActorId} has admin role, granting access via admin override", actorAadId);
            await Task.CompletedTask; // Production: async operation completed
            return new RbacEvaluationResponse
            {
                Allowed = true,
                IsAuthorized = true,
                ActorAadId = actorAadId,
                Roles = actorRoles.ToList(),
                Groups = groupsList,
                MatchedRole = TeamsConstants.RbacRoles.Admin
            };
        }

        // Check if actor has the required role
        var hasRequiredRole = actorRoles.Any(actual => actual.Equals(requiredRole, StringComparison.OrdinalIgnoreCase));

        if (hasRequiredRole)
        {
            _logger.LogDebug("Actor {ActorId} has required role {RequiredRole}, granting access", actorAadId, requiredRole);
            await Task.CompletedTask; // Production: async operation completed
            return new RbacEvaluationResponse
            {
                Allowed = true,
                IsAuthorized = true,
                ActorAadId = actorAadId,
                Roles = actorRoles.ToList(),
                Groups = groupsList,
                MatchedRole = requiredRole
            };
        }

        // Access denied
        var denialReason = $"Actor does not have required role: {requiredRole}";
        _logger.LogWarning("RBAC denied for actor {ActorId}: {Reason}", actorAadId, denialReason);

        await Task.CompletedTask; // Production: async operation completed
        return new RbacEvaluationResponse
        {
            Allowed = false,
            IsAuthorized = false,
            ActorAadId = actorAadId,
            Roles = actorRoles.ToList(),
            Groups = groupsList,
            DenialReason = denialReason
        };
    }
}
