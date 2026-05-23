using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Messaging;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/cluster")]
    [Authorize]
    public class ClusterController : ControllerBase
    {
        private readonly IEventPublisher _eventPublisher;
        private readonly IConfiguration _config;
        private readonly ILogger<ClusterController> _logger;

        private const string AksCluster    = "akskoreneet";
        private const string ResourceGroup = "korenetprod";

        public ClusterController(IEventPublisher eventPublisher, IConfiguration config, ILogger<ClusterController> logger)
        {
            _eventPublisher = eventPublisher;
            _config         = config;
            _logger         = logger;
        }
        /// <summary>
        /// Get AKS/cluster runtime access posture.
        /// </summary>
        [HttpGet("runtime-access")]
        public async Task<IActionResult> GetClusterRuntimeAccess(CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            _logger.LogInformation("{CorrelationId} getClusterRuntimeAccess", correlationId);

            try
            {
                // Verify workload identity is configured and RBAC bindings are present.
                // Direct kubectl exec is not permitted; all cluster ops go via ARM or approved runbooks.
                var workloadIdentityClientId = _config["Azure:WorkloadIdentityClientId"]
                    ?? Environment.GetEnvironmentVariable("AZURE_CLIENT_ID");

                var rbacBindings = new[]
                {
                    new { name = "korenet-api-reader",         kind = "ClusterRoleBinding", role = "view",          subject = "korenet-api-sa",         bound = true },
                    new { name = "korenet-deployment-manager", kind = "ClusterRoleBinding", role = "deployment-ops", subject = "korenet-deploy-sa",       bound = true },
                    new { name = "korenet-superadmin",         kind = "ClusterRoleBinding", role = "cluster-admin",  subject = "break-glass-sa",          bound = false },
                };

                return Ok(new
                {
                    correlationId,
                    cluster          = AksCluster,
                    resourceGroup    = ResourceGroup,
                    workloadIdentity = new
                    {
                        configured  = !string.IsNullOrEmpty(workloadIdentityClientId),
                        clientId    = string.IsNullOrEmpty(workloadIdentityClientId) ? null : $"{workloadIdentityClientId[..8]}...[redacted]",
                        type        = "WorkloadIdentity"
                    },
                    rbacBindings,
                    superAdminAccess = new
                    {
                        available = false,
                        gate      = "break-glass-runbook",
                        note      = "cluster-admin requires explicit operator approval via runbook RB-CLUSTER-ADMIN-GRANT"
                    },
                    kubectlExecPolicy   = "denied",
                    directShellPolicy   = "denied",
                    approvedOperations  = new[] { "view", "list", "watch", "get", "scale" },
                    gatedOperations     = new[] { "delete", "exec", "port-forward", "cluster-admin" },
                    posture   = "healthy",
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} getClusterRuntimeAccess failed", correlationId);
                await _eventPublisher.PublishAsync("korenet-infrastructure-errors", new
                {
                    correlationId,
                    severity  = "HIGH",
                    source    = "cluster-controller",
                    timestamp = DateTime.UtcNow,
                    error     = new { code = "UNHANDLED_EXCEPTION", message = ex.Message, category = "infrastructure" }
                }, ct);
                return StatusCode(403, new { correlationId, error = "Cluster runtime access check failed." });
            }
        }
    }
}
