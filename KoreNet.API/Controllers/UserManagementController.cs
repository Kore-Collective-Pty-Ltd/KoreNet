using Azure.Identity;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Graph;
using Microsoft.Graph.Models;
using KoreNet.API.Services;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;

using KoreNet.API.Helpers;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/usermanagement")]
    public partial class UserManagementController : ControllerBase
    {
        private readonly IClientCertificateService _certificateService;
        private readonly IAuditTrail _auditTrail;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly IConfiguration _configuration;
        private readonly ILogger<UserManagementController> _logger;

        public UserManagementController(
            IClientCertificateService certificateService,
            IAuditTrail auditTrail,
            ILogger<UserManagementController> logger,
            IConfiguration configuration,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _certificateService = certificateService;
            _auditTrail = auditTrail;
            _configuration = configuration;
            _logger = logger;
        }
        /// <summary>
        /// Create User.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("users")]
        [Authorize]
        public async Task<ActionResult> GetUsers([FromServices] KoreNet.API.Services.Admin.IAdminConsoleService adminConsole, CancellationToken ct)
        {
            var users = await adminConsole.GetDirectoryUsersAsync(ct);
            return Ok(new { users });
        }

        [HttpGet("m365/status")]
        [Authorize]
        public ActionResult GetM365Status()
        {
            var tenantId = ResolveGraphSetting("MicrosoftGraph:TenantId", "AZURE_TENANT_ID");
            var clientId = ResolveGraphSetting("MicrosoftGraph:ClientId", "AZURE_CLIENT_ID");
            var clientSecret = ResolveGraphSetting("MicrosoftGraph:ClientSecret", "AZURE_CLIENT_SECRET");
            return Ok(new
            {
                configured = !string.IsNullOrWhiteSpace(tenantId)
                    && !string.IsNullOrWhiteSpace(clientId)
                    && !string.IsNullOrWhiteSpace(clientSecret),
                tenantId,
                requiredDomain = "korenet.cloud",
                timestamp = DateTime.UtcNow
            });
        }

        [HttpGet("m365/users")]
        [Authorize]
        public async Task<ActionResult> GetM365Users([FromQuery] int top = 100, CancellationToken ct = default)
        {
            try
            {
                var users = await FetchM365DirectoryUsersAsync(Math.Clamp(top, 1, 999), ct);
                return Ok(new { users, count = users.Count, source = "microsoft-graph" });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to load M365 directory users");
                return StatusCode(503, new { error = "m365_directory_unavailable", message = ex.Message });
            }
        }

        [HttpPost("m365/sync")]
        [Authorize]
        public async Task<ActionResult> SyncM365Users(
            [FromServices] KoreNet.API.Services.Admin.IAdminConsoleService adminConsole,
            CancellationToken ct = default)
        {
            try
            {
                var m365Users = await FetchM365DirectoryUsersAsync(999, ct);
                var existing = await adminConsole.GetDirectoryUsersAsync(ct);
                var existingEmails = new HashSet<string>(
                    existing.Select(u => u.Email.Trim().ToLowerInvariant()),
                    StringComparer.OrdinalIgnoreCase);

                var imported = 0;
                foreach (var entry in m365Users.Where(u => u.AccountEnabled))
                {
                    var email = (entry.Mail ?? entry.UserPrincipalName ?? string.Empty).Trim();
                    if (string.IsNullOrWhiteSpace(email) || existingEmails.Contains(email))
                        continue;

                    var created = await adminConsole.CreateDirectoryUserAsync(new KoreNet.API.Services.Admin.AdminCreateUserRequest
                    {
                        Username = entry.DisplayName ?? email,
                        Email = email,
                        Role = entry.JobTitle ?? "Operator",
                        MfaEnabled = true
                    }, ct);

                    if (created != null)
                    {
                        imported++;
                        existingEmails.Add(email);
                    }
                }

                await _auditTrail.LogAsync("admin_m365_directory_sync", new { imported, scanned = m365Users.Count });
                return Ok(new
                {
                    success = true,
                    scanned = m365Users.Count,
                    imported,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "M365 directory sync failed");
                return StatusCode(503, new { error = "m365_sync_failed", message = ex.Message });
            }
        }

        [HttpPost("users")]
        [Authorize]
        public async Task<ActionResult> CreateDirectoryUser(
            [FromBody] AdminDirectoryUserRequest request,
            [FromServices] KoreNet.API.Services.Admin.IAdminConsoleService adminConsole,
            CancellationToken ct)
        {
            var created = await adminConsole.CreateDirectoryUserAsync(new KoreNet.API.Services.Admin.AdminCreateUserRequest
            {
                Username = request.Username,
                Email = request.Email,
                Role = request.Role,
                MfaEnabled = request.MfaEnabled
            }, ct);

            if (created == null)
                return BadRequest(new { success = false, error = "Unable to create user in live directory" });

            await _auditTrail.LogAsync("admin_user_created", new { created.Id, created.Email, created.Role });
            return Ok(new { success = true, user = created });
        }

        [HttpDelete("users/{userId}")]
        [Authorize]
        public async Task<ActionResult> DeactivateUser(
            string userId,
            [FromServices] KoreNet.API.Services.Admin.IAdminConsoleService adminConsole,
            CancellationToken ct)
        {
            var deactivated = await adminConsole.DeactivateDirectoryUserAsync(userId, ct);
            if (!deactivated)
                return NotFound(new { success = false, error = "User not found" });

            await _auditTrail.LogAsync("admin_user_deactivated", new { userId });
            return Ok(new { success = true, userId });
        }

        [HttpPost("create-user")]
        public async Task<ActionResult> CreateUser([FromBody] CreateBondUserRequest request)
        {
            try
            {
                _logger.LogInformation("Creating user account for {Email}", request.Email);

                var result = await _certificateService.CreateUserWithCertificateAsync(
                    request.Email, 
                    request.Password);

                await _auditTrail.LogAsync("user_created_with_certificate", new
                {
                    email = request.Email,
                    certificateThumbprint = result.CertificateThumbprint
                });

                return Ok(new
                {
                    success = true,
                    email = result.Email,
                    certificateThumbprint = result.CertificateThumbprint,
                    certificatePem = result.CertificatePem,
                    message = "User created successfully with client certificate"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to create user {Email}", request.Email);
                throw;
            }
        }
        /// <summary>
        /// Get User Certificate.
        /// </summary>
        /// <param name="email">The email address.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("certificate/{email}")]
        public async Task<ActionResult> GetUserCertificate(string email)
        {
            try
            {
                _logger.LogInformation("Retrieving certificate for {Email}", email);

                var certificate = await _certificateService.GetUserCertificateAsync(email);

                if (certificate == null)
                {
                    return NotFound(new { success = false, error = "Certificate not found" });
                }

                return Ok(new
                {
                    success = true,
                    email = certificate.Email,
                    certificateThumbprint = certificate.CertificateThumbprint,
                    certificatePem = certificate.CertificatePem,
                    issuedAt = certificate.IssuedAt,
                    expiresAt = certificate.ExpiresAt
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to retrieve certificate for {Email}", email);
                throw;
            }
        }
        /// <summary>
        /// Get User Certificate Pdf.
        /// </summary>
        /// <param name="email">The email address.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("certificate/{email}/pdf")]
        public async Task<ActionResult> GetUserCertificatePdf(string email)
        {
            try
            {
                _logger.LogInformation("Generating certificate PDF for {Email}", email);

                var pdfBytes = await _certificateService.GenerateCertificatePdfAsync(email);

                if (pdfBytes == null || pdfBytes.Length == 0)
                {
                    return NotFound(new { success = false, error = "Certificate not found" });
                }

                var fileName = $"client-certificate-{email.Replace("@", "-")}.pdf";
                return File(pdfBytes, "application/pdf", fileName);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate certificate PDF for {Email}", email);
                throw;
            }
        }
        /// <summary>
        /// Lick Authenticate.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lick/authenticate")]
        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "UserManagement-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("UserManagement", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "UserManagement",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Uv Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("uv/visibility")]
        public async Task<IActionResult> UvVisibility([FromBody] object request, CancellationToken ct = default)
        {
            var dashboard = await _visibilityService.GetSystemDashboardAsync(ct);
            return Ok(new
            {
                visible = true,
                modes = global::Common.Fabric.Services.UniversalVisibilityService.SupportedModes.Count,
                apoState = "SPENDABLE",
                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "UserManagement",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Gfo Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("gfo/execute")]
    public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "gfo/execute", request, ct);
        /// <summary>
        /// Cross Integration Sync.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cross-integration/sync")]
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "cross-integration/sync", request, ct);
        /// <summary>
        /// Orchestrator Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("orchestrator/execute")]
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
        /// <summary>
        /// Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health() => Ok(new { success = true, service = "UserManagement", status = "healthy", timestamp = DateTime.UtcNow });
        /// <summary>
        /// Readiness.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness() => Ok(new { success = true, service = "UserManagement", ready = true, timestamp = DateTime.UtcNow });
        /// <summary>
        /// Metrics.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics() => Ok(new { service = "UserManagement", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });

        private string? ResolveGraphSetting(string configKey, string envKey)
        {
            var configured = _configuration[configKey];
            if (!string.IsNullOrEmpty(configured))
            {
                return configured;
            }

            // Graph app-only needs an App Registration. Under AKS Workload Identity
            // AZURE_CLIENT_ID is a managed identity, which Entra rejects on the
            // client-secret flow (AADSTS7000232).
            if (!string.IsNullOrEmpty(Environment.GetEnvironmentVariable("AZURE_FEDERATED_TOKEN_FILE"))
                && (envKey == "AZURE_CLIENT_ID" || envKey == "AZURE_CLIENT_SECRET"))
            {
                return null;
            }

            return Environment.GetEnvironmentVariable(envKey);
        }

        private GraphServiceClient BuildGraphClient()
        {
            var tenantId = ResolveGraphSetting("MicrosoftGraph:TenantId", "AZURE_TENANT_ID")
                ?? throw new InvalidOperationException("Microsoft Graph tenant id is not configured.");
            var clientId = ResolveGraphSetting("MicrosoftGraph:ClientId", "AZURE_CLIENT_ID")
                ?? throw new InvalidOperationException("Microsoft Graph client id is not configured.");
            var clientSecret = ResolveGraphSetting("MicrosoftGraph:ClientSecret", "AZURE_CLIENT_SECRET")
                ?? throw new InvalidOperationException("Microsoft Graph client secret is not configured.");

            var credential = new ClientSecretCredential(tenantId, clientId, clientSecret);
            return new GraphServiceClient(credential, new[] { "https://graph.microsoft.com/.default" });
        }

        private async Task<List<M365DirectoryUser>> FetchM365DirectoryUsersAsync(int top, CancellationToken ct)
        {
            var graphClient = BuildGraphClient();
            var response = await graphClient.Users.GetAsync(req =>
            {
                req.QueryParameters.Select = new[]
                {
                    "id", "displayName", "mail", "userPrincipalName",
                    "jobTitle", "department", "officeLocation", "accountEnabled"
                };
                req.QueryParameters.Top = top;
                req.QueryParameters.Orderby = new[] { "displayName" };
            }, cancellationToken: ct);

            return response?.Value?.Select(u => new M365DirectoryUser
            {
                Id = u.Id ?? string.Empty,
                DisplayName = u.DisplayName ?? string.Empty,
                Mail = u.Mail ?? u.UserPrincipalName ?? string.Empty,
                UserPrincipalName = u.UserPrincipalName ?? string.Empty,
                JobTitle = u.JobTitle ?? string.Empty,
                Department = u.Department ?? string.Empty,
                OfficeLocation = u.OfficeLocation ?? string.Empty,
                AccountEnabled = u.AccountEnabled ?? false
            }).ToList() ?? new List<M365DirectoryUser>();
        }
}

    public sealed class M365DirectoryUser
    {
        public string Id { get; init; } = string.Empty;
        public string DisplayName { get; init; } = string.Empty;
        public string Mail { get; init; } = string.Empty;
        public string UserPrincipalName { get; init; } = string.Empty;
        public string JobTitle { get; init; } = string.Empty;
        public string Department { get; init; } = string.Empty;
        public string OfficeLocation { get; init; } = string.Empty;
        public bool AccountEnabled { get; init; }
    }

    public class CreateBondUserRequest
    {
        public string Email { get; set; } = string.Empty;
        public string Password { get; set; } = string.Empty;
    }

    public class AdminDirectoryUserRequest
    {
        public string Username { get; set; } = string.Empty;
        public string Email { get; set; } = string.Empty;
        public string Role { get; set; } = "Operator";
        public bool MfaEnabled { get; set; }
    }
}
