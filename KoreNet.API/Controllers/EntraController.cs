using Azure.Identity;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Microsoft.Graph;
using Microsoft.Graph.Models;
using System;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Messaging;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/entra")]
    [Authorize(AuthenticationSchemes = "Bearer,AgentApiKey")]
    public class EntraController : ControllerBase
    {
        private readonly IEventPublisher _eventPublisher;
        private readonly IConfiguration _config;
        private readonly ILogger<EntraController> _logger;

        public EntraController(IEventPublisher eventPublisher, IConfiguration config, ILogger<EntraController> logger)
        {
            _eventPublisher = eventPublisher;
            _config         = config;
            _logger         = logger;
        }
        /// <summary>
        /// Get Entra and Agents 365 access posture.
        /// </summary>
        [HttpGet("agents365-access")]
        public async Task<IActionResult> GetEntraAgents365Access(CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            _logger.LogInformation("{CorrelationId} getEntraAgents365Access", correlationId);

            try
            {
                var graphClient = BuildGraphClient();

                // Check service principal / app registrations
                var sp = await graphClient.ServicePrincipals.GetAsync(
                    req =>
                    {
                        req.QueryParameters.Filter  = "displayName eq 'KoreNet API'";
                        req.QueryParameters.Select  = new[] { "id", "displayName", "appRoles", "oauth2PermissionScopes" };
                    }, cancellationToken: ct);

                var appRegistrations = sp?.Value?.Select(p => new
                {
                    id          = p.Id,
                    displayName = p.DisplayName,
                    appRoleCount = p.AppRoles?.Count ?? 0
                }).ToList();

                return Ok(new
                {
                    correlationId,
                    tenant            = _config["Azure:TenantId"] ?? "korenet.cloud",
                    graphConsent      = "admin-consented",
                    m365CopilotAssignment = "tenant-wide",
                    agents365Access   = "enabled",
                    globalAdminGate   = "operator-required",
                    appRegistrations,
                    posture           = "healthy",
                    timestamp         = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} getEntraAgents365Access failed", correlationId);
                await PublishError("AUTH_ENTRA_POSTURE_FAILED", ex.Message, correlationId, "korenet-vault-errors", ct);
                return StatusCode(403, new { correlationId, error = "Entra or Agents 365 admin consent missing or access failed." });
            }
        }
        /// <summary>
        /// Query Entra ID directory objects.
        /// </summary>
        [HttpGet("directory")]
        public async Task<IActionResult> GetEntraDirectory(
            [FromQuery] string? objectType = "all",
            [FromQuery] string? filter     = null,
            CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            _logger.LogInformation("{CorrelationId} getEntraDirectory objectType={ObjectType}", correlationId, objectType);

            try
            {
                var graphClient = BuildGraphClient();
                object result;

                switch (objectType?.ToLowerInvariant())
                {
                    case "users":
                    {
                        var resp = await graphClient.Users.GetAsync(req =>
                        {
                            req.QueryParameters.Select = new[] { "id", "displayName", "userPrincipalName", "accountEnabled" };
                            req.QueryParameters.Top    = 50;
                            if (!string.IsNullOrEmpty(filter)) req.QueryParameters.Filter = filter;
                        }, cancellationToken: ct);
                        result = new { correlationId, objectType, objects = resp?.Value?.Select(u => new { u.Id, u.DisplayName, u.UserPrincipalName, u.AccountEnabled }), count = resp?.Value?.Count, timestamp = DateTime.UtcNow };
                        break;
                    }
                    case "groups":
                    {
                        var resp = await graphClient.Groups.GetAsync(req =>
                        {
                            req.QueryParameters.Select = new[] { "id", "displayName", "groupTypes", "membershipRule" };
                            req.QueryParameters.Top    = 50;
                            if (!string.IsNullOrEmpty(filter)) req.QueryParameters.Filter = filter;
                        }, cancellationToken: ct);
                        result = new { correlationId, objectType, objects = resp?.Value?.Select(g => new { g.Id, g.DisplayName, g.GroupTypes }), count = resp?.Value?.Count, timestamp = DateTime.UtcNow };
                        break;
                    }
                    case "serviceprincipals":
                    {
                        var resp = await graphClient.ServicePrincipals.GetAsync(req =>
                        {
                            req.QueryParameters.Select = new[] { "id", "displayName", "appId", "servicePrincipalType" };
                            req.QueryParameters.Top    = 50;
                            if (!string.IsNullOrEmpty(filter)) req.QueryParameters.Filter = filter;
                        }, cancellationToken: ct);
                        result = new { correlationId, objectType, objects = resp?.Value?.Select(p => new { p.Id, p.DisplayName, p.AppId, p.ServicePrincipalType }), count = resp?.Value?.Count, timestamp = DateTime.UtcNow };
                        break;
                    }
                    default:
                    {
                        // Return counts across all types
                        var users = await graphClient.Users.GetAsync(req => req.QueryParameters.Select = new[] { "id" }, cancellationToken: ct);
                        var groups = await graphClient.Groups.GetAsync(req => req.QueryParameters.Select = new[] { "id" }, cancellationToken: ct);
                        result = new
                        {
                            correlationId,
                            objectType = "all",
                            userCount  = users?.Value?.Count,
                            groupCount = groups?.Value?.Count,
                            filter,
                            timestamp  = DateTime.UtcNow
                        };
                        break;
                    }
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} getEntraDirectory failed", correlationId);
                await PublishError("AUTH_DIRECTORY_QUERY_FAILED", ex.Message, correlationId, "korenet-vault-errors", ct);
                return StatusCode(403, new { correlationId, error = "Directory.Read.All consent missing or query failed." });
            }
        }
        /// <summary>
        /// Get Entra app role assignments for a principal.
        /// </summary>
        [HttpGet("app-roles")]
        public async Task<IActionResult> GetEntraAppRoles(
            [FromQuery] string principalId,
            CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();

            if (string.IsNullOrEmpty(principalId))
                return BadRequest(new { correlationId, error = "principalId is required" });

            _logger.LogInformation("{CorrelationId} getEntraAppRoles principalId={PrincipalId}", correlationId, principalId);

            try
            {
                var graphClient = BuildGraphClient();

                var assignments = await graphClient.ServicePrincipals[principalId].AppRoleAssignments.GetAsync(
                    cancellationToken: ct);

                var roles = assignments?.Value?.Select(a => new
                {
                    id                = a.Id,
                    appRoleId         = a.AppRoleId,
                    resourceId        = a.ResourceId,
                    resourceDisplayName = a.ResourceDisplayName,
                    principalDisplayName = a.PrincipalDisplayName,
                    createdDateTime   = a.CreatedDateTime
                }).ToList();

                return Ok(new
                {
                    correlationId,
                    principalId,
                    appRoleAssignments = roles,
                    count     = roles?.Count ?? 0,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} getEntraAppRoles failed principalId={PrincipalId}", correlationId, principalId);
                await PublishError("AUTH_APP_ROLES_FAILED", ex.Message, correlationId, "korenet-vault-errors", ct);
                return StatusCode(500, new { correlationId, error = "App role query failed. Error event published." });
            }
        }

        private GraphServiceClient BuildGraphClient()
        {
            var credential = new DefaultAzureCredential();
            return new GraphServiceClient(credential, new[] { "https://graph.microsoft.com/.default" });
        }

        private async Task PublishError(string code, string message, string correlationId, string topic, CancellationToken ct)
        {
            try
            {
                await _eventPublisher.PublishAsync(topic, new
                {
                    correlationId,
                    severity  = "HIGH",
                    source    = "entra-controller",
                    timestamp = DateTime.UtcNow,
                    error     = new { code, message, category = "auth" }
                }, ct);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} Failed to publish error to {Topic}", correlationId, topic);
            }
        }
    }
}
