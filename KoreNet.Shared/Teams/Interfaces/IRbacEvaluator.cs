using KoreNet.Shared.Teams.DTOs;

namespace KoreNet.Shared.Teams.Interfaces;

/// <summary>
/// Interface for RBAC evaluation based on Azure AD groups.
/// Enforces role-based access control for Teams operations.
/// </summary>
public interface IRbacEvaluator
{
    /// <summary>
    /// Evaluates if an actor is authorized for an action.
    /// </summary>
    /// <param name="actorAadId">Actor Azure AD ID</param>
    /// <param name="actorGroups">Actor's group memberships</param>
    /// <param name="requiredRoles">Required roles for the action</param>
    /// <returns>Evaluation response</returns>
    RbacEvaluationResponse Evaluate(
        string actorAadId,
        IEnumerable<string> actorGroups,
        IEnumerable<string> requiredRoles);

    /// <summary>
    /// Evaluates if an actor can perform a specific action type.
    /// </summary>
    /// <param name="actorAadId">Actor Azure AD ID</param>
    /// <param name="actorGroups">Actor's group memberships</param>
    /// <param name="actionType">Action type (trace, escalate, approve, execute, etc.)</param>
    /// <returns>Evaluation response</returns>
    RbacEvaluationResponse EvaluateForAction(
        string actorAadId,
        IEnumerable<string> actorGroups,
        string actionType);

    /// <summary>
    /// Gets the roles for an actor based on their group memberships.
    /// </summary>
    /// <param name="actorGroups">Actor's group memberships</param>
    /// <returns>List of roles</returns>
    IReadOnlyList<string> GetRolesForGroups(IEnumerable<string> actorGroups);

    /// <summary>
    /// Maps an Azure AD group name to a KoreNet role.
    /// </summary>
    /// <param name="groupName">Azure AD group name</param>
    /// <returns>KoreNet role or null if no mapping</returns>
    string? MapGroupToRole(string groupName);

    /// <summary>
    /// Checks if an actor has a specific role.
    /// </summary>
    /// <param name="actorGroups">Actor's group memberships</param>
    /// <param name="role">Role to check</param>
    /// <returns>True if actor has the role</returns>
    bool HasRole(IEnumerable<string> actorGroups, string role);

    /// <summary>
    /// Checks if an actor is an operator.
    /// </summary>
    /// <param name="actorGroups">Actor's group memberships</param>
    /// <returns>True if actor is an operator</returns>
    bool IsOperator(IEnumerable<string> actorGroups);

    /// <summary>
    /// Checks if an actor is a treasury approver.
    /// </summary>
    /// <param name="actorGroups">Actor's group memberships</param>
    /// <returns>True if actor is a treasury approver</returns>
    bool IsTreasuryApprover(IEnumerable<string> actorGroups);

    /// <summary>
    /// Checks if an actor is a compliance approver.
    /// </summary>
    /// <param name="actorGroups">Actor's group memberships</param>
    /// <returns>True if actor is a compliance approver</returns>
    bool IsComplianceApprover(IEnumerable<string> actorGroups);

    /// <summary>
    /// Checks if an actor is a Sentinel executor.
    /// </summary>
    /// <param name="actorGroups">Actor's group memberships</param>
    /// <returns>True if actor is a Sentinel executor</returns>
    bool IsSentinelExecutor(IEnumerable<string> actorGroups);

    /// <summary>
    /// Checks if an actor is an admin.
    /// </summary>
    /// <param name="actorGroups">Actor's group memberships</param>
    /// <returns>True if actor is an admin</returns>
    bool IsAdmin(IEnumerable<string> actorGroups);

    /// <summary>
    /// Gets the required roles for an action type.
    /// </summary>
    /// <param name="actionType">Action type</param>
    /// <returns>Required roles</returns>
    IReadOnlyList<string> GetRequiredRolesForAction(string actionType);

    /// <summary>
    /// Evaluates if an actor is authorized for a specific role and action asynchronously.
    /// </summary>
    /// <param name="actorAadId">Actor Azure AD ID</param>
    /// <param name="actorGroups">Actor's group memberships</param>
    /// <param name="requiredRole">Required role for the action</param>
    /// <param name="action">Action being performed</param>
    /// <returns>Evaluation response with IsAuthorized and MatchedRole</returns>
    Task<RbacEvaluationResult> EvaluateAsync(
        string actorAadId,
        IEnumerable<string> actorGroups,
        string requiredRole,
        string action);
}

/// <summary>
/// Result of an RBAC evaluation.
/// </summary>
public sealed class RbacEvaluationResult
{
    /// <summary>
    /// Whether the actor is authorized.
    /// </summary>
    public bool IsAuthorized { get; set; }

    /// <summary>
    /// The role that matched (if authorized).
    /// </summary>
    public string MatchedRole { get; set; } = string.Empty;

    /// <summary>
    /// Denial reason if not authorized.
    /// </summary>
    public string? DenialReason { get; set; }
}
