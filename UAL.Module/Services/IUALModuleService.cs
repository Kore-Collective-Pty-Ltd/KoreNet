namespace UAL.Module.Services;

public partial interface IUALModuleService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();

    // Access Control
    Task<AccessPolicy> CreatePolicyAsync(CreatePolicyRequest request);
    Task<AccessPolicy> GetPolicyAsync(string policyId);
    Task<IEnumerable<AccessPolicy>> ListPoliciesAsync(PolicyQuery query);
    Task<bool> UpdatePolicyAsync(string policyId, PolicyUpdate update);
    Task<bool> DeletePolicyAsync(string policyId);
    Task<bool> EnablePolicyAsync(string policyId);
    Task<bool> DisablePolicyAsync(string policyId);

    // Permission Management
    Task<Permission> CreatePermissionAsync(CreatePermissionRequest request);
    Task<Permission> GetPermissionAsync(string permissionId);
    Task<IEnumerable<Permission>> ListPermissionsAsync(PermissionQuery query);
    Task<bool> UpdatePermissionAsync(string permissionId, PermissionUpdate update);
    Task<bool> DeletePermissionAsync(string permissionId);

    // Role Management
    Task<Role> CreateRoleAsync(CreateRoleRequest request);
    Task<Role> GetRoleAsync(string roleId);
    Task<IEnumerable<Role>> ListRolesAsync(RoleQuery query);
    Task<bool> UpdateRoleAsync(string roleId, RoleUpdate update);
    Task<bool> DeleteRoleAsync(string roleId);
    Task<bool> AssignPermissionToRoleAsync(string roleId, string permissionId);
    Task<bool> RemovePermissionFromRoleAsync(string roleId, string permissionId);
    Task<IEnumerable<Permission>> GetRolePermissionsAsync(string roleId);

    // User Access
    Task<bool> AssignRoleToUserAsync(string userId, string roleId);
    Task<bool> RemoveRoleFromUserAsync(string userId, string roleId);
    Task<IEnumerable<Role>> GetUserRolesAsync(string userId);
    Task<IEnumerable<Permission>> GetUserPermissionsAsync(string userId);
    Task<bool> GrantDirectPermissionAsync(string userId, string permissionId);
    Task<bool> RevokeDirectPermissionAsync(string userId, string permissionId);

    // Authorization
    Task<AuthorizationResult> AuthorizeAsync(AuthorizationRequest request);
    Task<IEnumerable<AuthorizationResult>> AuthorizeBatchAsync(IEnumerable<AuthorizationRequest> requests);
    Task<bool> CheckPermissionAsync(string userId, string resource, string action);
    Task<IEnumerable<string>> GetAuthorizedResourcesAsync(string userId, string action);

    // Resource Management
    Task<Resource> RegisterResourceAsync(RegisterResourceRequest request);
    Task<Resource> GetResourceAsync(string resourceId);
    Task<IEnumerable<Resource>> ListResourcesAsync(ResourceQuery query);
    Task<bool> UpdateResourceAsync(string resourceId, ResourceUpdate update);
    Task<bool> DeleteResourceAsync(string resourceId);

    // Audit & Compliance
    Task<IEnumerable<AccessLog>> GetAccessLogsAsync(AccessLogQuery query);
    Task<AccessReport> GenerateAccessReportAsync(AccessReportRequest request);
    Task<IEnumerable<PolicyViolation>> GetPolicyViolationsAsync(ViolationQuery query);
}

// Policy Types
public record CreatePolicyRequest(string Name, string Description, PolicyType Type, IEnumerable<PolicyRule> Rules, PolicyEffect DefaultEffect = PolicyEffect.Deny);
public record AccessPolicy(string PolicyId, string Name, string Description, PolicyType Type, IEnumerable<PolicyRule> Rules, PolicyEffect DefaultEffect, bool IsEnabled, DateTime CreatedAt, DateTime LastModified);
public record PolicyQuery(PolicyType? Type = null, bool? IsEnabled = null, int Limit = 100);
public record PolicyUpdate(string? Name = null, string? Description = null, IEnumerable<PolicyRule>? Rules = null, PolicyEffect? DefaultEffect = null);
public record PolicyRule(string RuleId, string Resource, string Action, PolicyEffect Effect, IEnumerable<PolicyCondition>? Conditions = null);
public record PolicyCondition(string Attribute, string Operator, string Value);
public enum PolicyType { RBAC, ABAC, ReBAC, Custom }
public enum PolicyEffect { Allow, Deny }

// Permission Types
public record CreatePermissionRequest(string Name, string Description, string Resource, string Action);
public record Permission(string PermissionId, string Name, string Description, string Resource, string Action, DateTime CreatedAt);
public record PermissionQuery(string? Resource = null, string? Action = null, int Limit = 100);
public record PermissionUpdate(string? Name = null, string? Description = null);

// Role Types
public record CreateRoleRequest(string Name, string Description, IEnumerable<string>? PermissionIds = null);
public record Role(string RoleId, string Name, string Description, int PermissionCount, DateTime CreatedAt, DateTime LastModified);
public record RoleQuery(string? NameContains = null, int Limit = 100);
public record RoleUpdate(string? Name = null, string? Description = null);

// Authorization Types
public record AuthorizationRequest(string UserId, string Resource, string Action, Dictionary<string, object>? Context = null);
public record AuthorizationResult(string UserId, string Resource, string Action, bool IsAuthorized, string? DenialReason, IEnumerable<string>? MatchedPolicies = null);

// Resource Types
public record RegisterResourceRequest(string ResourceType, string ResourceId, string Name, Dictionary<string, object>? Attributes = null);
public record Resource(string ResourceId, string ResourceType, string Name, Dictionary<string, object>? Attributes, DateTime CreatedAt);
public record ResourceQuery(string? ResourceType = null, int Limit = 100);
public record ResourceUpdate(string? Name = null, Dictionary<string, object>? Attributes = null);

// Audit Types
public record AccessLog(string LogId, string UserId, string Resource, string Action, bool Allowed, DateTime Timestamp, string? IPAddress, Dictionary<string, object>? Context = null);
public record AccessLogQuery(string? UserId = null, string? Resource = null, bool? Allowed = null, DateTime? From = null, DateTime? To = null, int Limit = 100);
public record AccessReportRequest(DateTime From, DateTime To, string? UserId = null, string? Resource = null);
public record AccessReport(DateTime From, DateTime To, int TotalRequests, int AllowedRequests, int DeniedRequests, IEnumerable<AccessSummary> ByResource, IEnumerable<AccessSummary> ByUser);
public record AccessSummary(string Identifier, int TotalRequests, int AllowedRequests, int DeniedRequests);
public record PolicyViolation(string ViolationId, string PolicyId, string UserId, string Resource, string Action, string Description, DateTime DetectedAt);
public record ViolationQuery(string? PolicyId = null, string? UserId = null, DateTime? From = null, DateTime? To = null, int Limit = 100);

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, int ActivePolicies, int TotalPermissions);

// UAL Module operation envelope types
public record UALModuleRequest(string Operation, string? EntityId = null, Dictionary<string, object>? Parameters = null, string? IdempotencyKey = null);
public record UALModuleResult(bool Success, string Operation, string? EntityId, Dictionary<string, object>? Data = null, string? ErrorCode = null, string? ErrorMessage = null, DateTime? CompletedAt = null);
public record UALModuleHealthResult(bool IsHealthy, string Version, DateTime Timestamp, Dictionary<string, string> Components);
public record UALModuleCapabilities(string Version, IEnumerable<string> SupportedOperations, IEnumerable<string> IntegratedRails, Dictionary<string, object> Features);

public partial interface IUALModuleService
{
    Task<UALModuleResult> ProcessAsync(UALModuleRequest request, CancellationToken ct = default);
    Task<UALModuleCapabilities> GetCapabilitiesAsync();
}
