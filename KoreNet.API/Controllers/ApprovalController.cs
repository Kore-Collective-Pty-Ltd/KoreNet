using Microsoft.AspNetCore.Mvc;

using KoreNet.API.Helpers;

using Microsoft.Extensions.DependencyInjection;

using Microsoft.AspNetCore.Authorization;

using System.Security.Claims;

using KoreNet.API.Models;

using KoreNet.API.Services;

using global::Common.Fabric.Audit;

using global::Common.Fabric.Services;



namespace KoreNet.API.Controllers

{

    [ApiController]

    [Route("api/[controller]")]

    [Authorize]

    public class ApprovalController : ControllerBase

        {

            private readonly ILogger<ApprovalController> _logger;

    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;

        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;

        private readonly IApprovalWorkflowService _approvalService;

        private readonly IAuditTrail _auditTrail;



        public ApprovalController(

            IApprovalWorkflowService approvalService,

            IAuditTrail auditTrail,

            global::Common.Fabric.Services.IUniversalLickService lickService,

            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)

        {

            _lickService = lickService;

            _visibilityService = visibilityService;

            _approvalService = approvalService;

            _auditTrail = auditTrail;

        }

        // Restrict delegated Entra authentication to this approval-only action.
        // The original endpoint and all decision routes keep their existing scheme.
        [HttpPost("delegated-initiation")]
        [Authorize(AuthenticationSchemes = global::KoreNet.API.Authorization.NostroAuthorization.EntraScheme)]
        public Task<IActionResult> InitiateDelegatedPayment(
            [FromBody] PaymentInitiationRequest request,
            [FromServices] IConfiguration configuration)
        {
            var audience = configuration["Approvals:Delegation:Audience"];
            var scope = configuration["Approvals:Delegation:Scope"];
            var client = User.FindFirst("azp")?.Value ?? User.FindFirst("appid")?.Value;
            if (string.IsNullOrWhiteSpace(audience) || string.IsNullOrWhiteSpace(scope) ||
                !Guid.TryParse(configuration["Approvals:Delegation:GatewayClientId"], out var gatewayId) ||
                !Guid.TryParse(client, out var callerId) || callerId != gatewayId ||
                !Guid.TryParse(User.FindFirst("oid")?.Value, out _) ||
                !User.HasClaim("aud", audience) ||
                !User.FindAll("scp").SelectMany(c => c.Value.Split(' ', StringSplitOptions.RemoveEmptyEntries))
                    .Contains(scope, StringComparer.Ordinal))
                return Task.FromResult<IActionResult>(StatusCode(403));

            return InitiatePayment(request);
        }

        /// <summary>

        /// Initiate Payment.

        /// </summary>

        /// <param name="request">The request payload.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpPost("initiate-payment")]

        public async Task<IActionResult> InitiatePayment([FromBody] PaymentInitiationRequest request)

        {

            try

            {

                var userId = User.FindFirst("sub")?.Value;

                if (string.IsNullOrEmpty(userId))

                    return Unauthorized();



                var approvalRequest = await _approvalService.InitiatePaymentApprovalAsync(request, userId);



                return Ok(new

                {

                    success = true,

                    requestId = approvalRequest.RequestId,

                    paymentId = approvalRequest.PaymentId,

                    status = approvalRequest.Status.ToString(),

                    requiredApprovers = approvalRequest.RequiredApprovers,

                    requiredApprovalCount = approvalRequest.RequiredApprovalCount,

                    expiresAt = approvalRequest.ExpiresAt,

                    message = approvalRequest.RequiredApprovalCount == 0
                        ? "Approved under initiator policy. No further sign-off required."
                        : "Approval request initiated. Approvers have been notified."

                });

            }

            catch (KoreNet.API.Services.ApprovalRuleRequiredException)

            {

                return UnprocessableEntity(new { success = false, error = "APPROVAL_RULE_REQUIRED" });

            }

            catch (Exception ex)

            {

                throw;

            }

        }

        /// <summary>

        /// Get Approval Request.

        /// </summary>

        /// <param name="requestId">The unique identifier.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpGet("requests/{requestId}")]

        public async Task<IActionResult> GetApprovalRequest(string requestId)

        {

            try

            {

                var request = await _approvalService.GetApprovalRequestAsync(requestId);

                return Ok(request);

            }

            catch (KeyNotFoundException)

            {

                return NotFound(new { success = false, error = "Approval request not found" });

            }

            catch (Exception ex)

            {

                throw;

            }

        }

        /// <summary>

        /// Get Pending Approvals.

        /// </summary>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpGet("pending")]

        public async Task<IActionResult> GetPendingApprovals()

        {

            try

            {

                var (identities, roles) = ResolvePendingApprovalReader(User);
                if (identities.Length == 0)
                    return Unauthorized();

                // Only the existing scoped read service is used, once for each
                // verified alias. This does not mint roles or authorize any vote.
                var scoped = await Task.WhenAll(identities.Select(id =>
                    _approvalService.GetPendingApprovalsForUserAsync(id, roles)));
                var pendingApprovals = FilterPendingApprovalInbox(scoped.SelectMany(items => items), identities);

                return Ok(new

                {

                    success = true,

                    count = pendingApprovals.Length,

                    approvals = pendingApprovals.Select(a => new

                    {

                        requestId = a.RequestId,
                        canAct = CanAct(a, User),
                        revision = SigningApprovalPolicy.Revision(a),

                        paymentId = a.PaymentId,

                        paymentType = a.PaymentType,

                        amount = a.Amount,

                        currency = a.Currency,

                        fromVaultId = a.FromVaultId,

                        toAddress = a.ToAddress,

                        initiatedBy = a.InitiatedBy,

                        createdAt = a.CreatedAt,

                        expiresAt = a.ExpiresAt,

                        currentVotes = a.Votes.Length,

                        requiredVotes = a.RequiredApprovalCount

                    })

                });

            }

            catch (Exception ex)

            {

                throw;

            }

        }

        internal static bool CanAct(ApprovalRequest request, ClaimsPrincipal principal)
        {
            var actor = principal.Identity?.Name ?? principal.FindFirst(ClaimTypes.NameIdentifier)?.Value
                ?? principal.FindFirst("sub")?.Value;
            var (ids, _) = ResolvePendingApprovalReader(principal);
            if (string.IsNullOrEmpty(actor) || !ids.Contains(actor, StringComparer.OrdinalIgnoreCase)
                || FilterPendingApprovalInbox(new[] { request }, ids).Length == 0) return false;
            var roles = principal.FindAll(ClaimTypes.Role).Select(c => c.Value)
                .Concat(principal.FindAll("roles").SelectMany(c => c.Value.Split(',',
                    StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)));
            return request.RequiredApprovers.Contains(actor, StringComparer.OrdinalIgnoreCase)
                || DelegatedAuthorityApprovalPolicy.MatchRequiredRole(request.RequiredApprovers, roles,
                    request.Votes.Select(v => v.ApprovalRole)) != null;
        }

        internal static (string[] Identities, string[] Roles) ResolvePendingApprovalReader(ClaimsPrincipal principal)
        {
            if (principal.Identity?.IsAuthenticated != true)
                return (Array.Empty<string>(), Array.Empty<string>());

            // The authenticated principal is the sole source of identity. Never
            // match a display name, query parameter, or portal-local role grant.
            var subject = principal.FindFirst("sub")?.Value ?? principal.FindFirst(ClaimTypes.NameIdentifier)?.Value;
            var emails = principal.FindAll("email").Concat(principal.FindAll(ClaimTypes.Email))
                .Select(c => c.Value).Distinct(StringComparer.OrdinalIgnoreCase).ToArray();
            var email = emails.Length == 1 && emails[0].Contains('@') &&
                !emails[0].Any(char.IsWhiteSpace) ? emails[0] : null;
            var identities = new[] { subject, email }
                .Where(id => !string.IsNullOrWhiteSpace(id) && id == id.Trim())
                .Select(id => id!).Distinct(StringComparer.OrdinalIgnoreCase).ToArray();
            if (identities.Length == 0)
                return (identities, Array.Empty<string>());

            var roles = principal.FindAll(ClaimTypes.Role).Select(claim => claim.Value)
                .Concat(principal.FindAll("roles").SelectMany(claim => claim.Value.Split(
                    ',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)))
                // Resolve only the existing API-owned approval roster, for read
                // discovery only. SubmitVote retains its original authorization.
                .Concat(AzureAdSsoService.ResolveRoles(email).Where(role =>
                    role == "release.conditional" || role == "release.execute"))
                .Distinct(StringComparer.OrdinalIgnoreCase).ToArray();
            return (identities, roles);
        }

        internal static ApprovalRequest[] FilterPendingApprovalInbox(
            IEnumerable<ApprovalRequest> items, IReadOnlyCollection<string> identities)
        {
            if (identities.Count == 0)
                return Array.Empty<ApprovalRequest>();
            return items.Where(request => request.Status == ApprovalStatus.Pending &&
                    (!request.ExpiresAt.HasValue || request.ExpiresAt.Value > DateTime.UtcNow) &&
                    !identities.Contains(request.InitiatedBy, StringComparer.OrdinalIgnoreCase) &&
                    !request.Votes.Any(vote => identities.Contains(vote.VoterId, StringComparer.OrdinalIgnoreCase)))
                .DistinctBy(request => request.RequestId, StringComparer.OrdinalIgnoreCase)
                .ToArray();
        }

        /// <summary>

        /// Submit Vote.

        /// </summary>

        /// <param name="voteRequest">The request payload.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpPost("vote")]

        public async Task<IActionResult> SubmitVote([FromBody] ApprovalVoteRequest voteRequest)

        {

            try

            {

                var userId = User.FindFirst("sub")?.Value ?? User.FindFirst("name")?.Value;

                if (string.IsNullOrEmpty(userId))

                    return Unauthorized();



                var roles = User.FindAll(ClaimTypes.Role).Select(claim => claim.Value)
                    .Concat(User.FindAll("roles").SelectMany(claim => claim.Value.Split(
                        ',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)))
                    .Distinct(StringComparer.OrdinalIgnoreCase)
                    .ToArray();
                var updatedRequest = await _approvalService.SubmitVoteAsync(
                    voteRequest.RequestId,
                    voteRequest,
                    userId,
                    roles);



                return Ok(new

                {

                    success = true,

                    requestId = updatedRequest.RequestId,

                    status = updatedRequest.Status.ToString(),

                    currentVotes = updatedRequest.Votes.Length,

                    requiredVotes = updatedRequest.RequiredApprovalCount,

                    isApproved = updatedRequest.Status == ApprovalStatus.Approved,

                    message = $"Vote submitted successfully. Decision: {voteRequest.Decision}"

                });

            }

            catch (Exception ex)

            {

                throw;

            }

        }

        /// <summary>

        /// Get Approval Status.

        /// </summary>

        /// <param name="requestId">The unique identifier.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpGet("status/{requestId}")]

        public async Task<IActionResult> GetApprovalStatus(string requestId)

        {

            try

            {

                var isApproved = await _approvalService.IsPaymentApprovedAsync(requestId);

                var request = await _approvalService.GetApprovalRequestAsync(requestId);



                return Ok(new

                {

                    success = true,

                    requestId,

                    status = request.Status.ToString(),

                    isApproved,

                    currentVotes = request.Votes.Length,

                    requiredVotes = request.RequiredApprovalCount,

                    votes = request.Votes.Select(v => new

                    {

                        voter = v.VoterUsername,

                        decision = v.Decision.ToString(),

                        votedAt = v.VotedAt,

                        reason = v.Reason

                    })

                });

            }

            catch (Exception ex)

            {

                throw;

            }

        }

        /// <summary>

        /// Get Approval Rules.

        /// </summary>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpGet("rules")]

        [Authorize(Roles = "admin,vault_admin")]

        public async Task<IActionResult> GetApprovalRules()

        {

            try

            {

                var rules = await _approvalService.GetApprovalRulesAsync();

                return Ok(new { success = true, rules });

            }

            catch (Exception ex)

            {

                throw;

            }

        }

        /// <summary>

        /// Create Approval Rule.

        /// </summary>

        /// <param name="rule">The rule parameter.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpPost("rules")]

        [Authorize(Roles = "admin,vault_admin")]

        public async Task<IActionResult> CreateApprovalRule([FromBody] ApprovalRule rule)

        {

            try

            {

                var createdRule = await _approvalService.CreateApprovalRuleAsync(rule);

                return Ok(new { success = true, rule = createdRule });

            }

            catch (Exception ex)

            {

                throw;

            }

        }

        /// <summary>

        /// Update Approval Rule.

        /// </summary>

        /// <param name="ruleId">The unique identifier.</param>

        /// <param name="rule">The rule parameter.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpPut("rules/{ruleId}")]

        [Authorize(Roles = "admin,vault_admin")]

        public async Task<IActionResult> UpdateApprovalRule(string ruleId, [FromBody] ApprovalRule rule)

        {

            try

            {

                rule.RuleId = ruleId;

                var updatedRule = await _approvalService.UpdateApprovalRuleAsync(rule);

                return Ok(new { success = true, rule = updatedRule });

            }

            catch (Exception ex)

            {

                throw;

            }

        }

        /// <summary>

        /// Delete Approval Rule.

        /// </summary>

        /// <param name="ruleId">The unique identifier.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpDelete("rules/{ruleId}")]

        [Authorize(Roles = "admin,vault_admin")]

        public async Task<IActionResult> DeleteApprovalRule(string ruleId)

        {

            try

            {

                var deleted = await _approvalService.DeleteApprovalRuleAsync(ruleId);

                if (!deleted)

                    return NotFound(new { success = false, error = "Approval rule not found" });



                return Ok(new { success = true, message = "Approval rule deleted successfully" });

            }

            catch (Exception ex)

            {

                throw;

            }

        }

        /// <summary>

        /// Get Notifications.

        /// </summary>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpGet("notifications")]

        public async Task<IActionResult> GetNotifications()

        {

            try

            {

                var userId = User.FindFirst("sub")?.Value ?? User.FindFirst("name")?.Value;

                if (string.IsNullOrEmpty(userId))

                    return Unauthorized();



                var notifications = await _approvalService.GetNotificationsForUserAsync(userId);



                return Ok(new

                {

                    success = true,

                    count = notifications.Length,

                    unreadCount = notifications.Count(n => !n.IsRead),

                    notifications = notifications.Select(n => new

                    {

                        notificationId = n.NotificationId,

                        requestId = n.RequestId,

                        title = n.Title,

                        message = n.Message,

                        createdAt = n.CreatedAt,

                        isRead = n.IsRead,

                        actionUrl = n.ActionUrl

                    })

                });

            }

            catch (Exception ex)

            {

                throw;

            }

        }

        /// <summary>

        /// Mark Notification As Read.

        /// </summary>

        /// <param name="notificationId">The unique identifier.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpPost("notifications/{notificationId}/read")]

        public async Task<IActionResult> MarkNotificationAsRead(string notificationId)

        {

            try

            {

                var marked = await _approvalService.MarkNotificationAsReadAsync(notificationId);

                if (!marked)

                    return NotFound(new { success = false, error = "Notification not found" });



                return Ok(new { success = true, message = "Notification marked as read" });

            }

            catch (Exception ex)

            {

                throw;

            }

        }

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

        public IActionResult Health()

        {

            return KoreNet.API.Helpers.LiveHealthResponses.Health(this);

        }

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

        public IActionResult Readiness()

        {

            return KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);

        }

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

        public IActionResult Metrics()

        {

            return Ok(new

            {

                service = "Approval",

                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,

                requestCount = 0,

                errorCount = 0,

                version = "7.7.7",

                timestamp = DateTime.UtcNow.ToString("O")

            });

        }

        /// <summary>

        /// Get Cross Integration Status.

        /// </summary>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpGet("cross-integration/status")]

        [AllowAnonymous]

        [HttpPost("payment/cross-integration/status")]
    public async Task<IActionResult> GetCrossIntegrationStatus(CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "payment/cross-integration/status", null, ct);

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

            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Approval-sovereign", ct);

            var keyRotation = await _lickService.RotateLickKeysAsync("Approval", ct);

            return Ok(new

            {

                authenticated = true,

                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,

                signature = lickResult.Signature,

                signerId = lickResult.SignerId,

                algorithm = lickResult.SignatureAlgorithm,

                keyRotated = keyRotation.Success,

                service = "Approval",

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

                apoState = "UNVERIFIED",

                pipeline = "UNVERIFIED",

                systemHealth = dashboard.SystemHealth.OverallHealth,

                activeAlerts = dashboard.ActiveAlerts.Count,

                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,

                service = "Approval",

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



}



}
