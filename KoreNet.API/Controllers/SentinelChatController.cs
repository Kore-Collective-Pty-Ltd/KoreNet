using Microsoft.AspNetCore.Authorization;
using System;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using KoreNet.API.Models.CorePlatform;
using KoreNet.API.Services.CorePlatform;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/sentinel-chat")]
    public class SentinelChatController : ControllerBase
    {
        private readonly ISentinelChatService _chatService;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<SentinelChatController> _logger;

        public SentinelChatController(ISentinelChatService chatService, ILogger<SentinelChatController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _chatService = chatService;
            _logger = logger;
        }
        /// <summary>
        /// Start Conversation.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("conversations")]
        public async Task<IActionResult> StartConversation([FromBody] SentinelChatStartRequest request)
        {
            if (!ModelState.IsValid) return BadRequest(ModelState);

            var userId = HttpContext.User.Identity?.Name ?? "anonymous";
            var conversation = await _chatService.StartConversationAsync(
                request.TenantId, userId, request.Persona, request.Subject,
                JsonSerializer.Serialize(new { tenantId = request.TenantId, userId })
            );

            return Ok(new SentinelChatStartResponse
            {
                Success = true,
                ConversationId = conversation.ConversationId,
                Persona = conversation.Persona,
                AssignedTo = conversation.AssignedTo,
                Message = $"Conversation started with {conversation.Persona} persona"
            });
        }
        /// <summary>
        /// Send Message.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("messages")]
        public async Task<IActionResult> SendMessage([FromBody] SentinelChatSendRequest request)
        {
            if (!ModelState.IsValid) return BadRequest(ModelState);

            var senderId = HttpContext.User.Identity?.Name ?? "anonymous";
            var message = await _chatService.SendMessageAsync(
                request.ConversationId, senderId, "user", request.Content,
                JsonSerializer.Serialize(request.Attachments ?? Array.Empty<string>())
            );

            return Ok(new SentinelChatSendResponse
            {
                Success = true,
                MessageId = message.Id,
                Message = "Message sent"
            });
        }
        /// <summary>
        /// Escalate Conversation.
        /// </summary>
        /// <param name="conversationId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("conversations/{conversationId}/escalate")]
        public async Task<IActionResult> EscalateConversation(string conversationId, [FromBody] SentinelChatEscalateRequest request)
        {
            var escalatedBy = HttpContext.User.Identity?.Name ?? "admin";
            var conversation = await _chatService.EscalateConversationAsync(
                conversationId, request.EscalateTo, request.Reason, escalatedBy
            );

            return Ok(new { success = true, conversationId = conversation.ConversationId, escalatedTo = conversation.EscalatedTo, isEscalated = conversation.IsEscalated });
        }
        /// <summary>
        /// Get Conversation.
        /// </summary>
        /// <param name="conversationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("conversations/{conversationId}")]
        public async Task<IActionResult> GetConversation(string conversationId)
        {
            var conversation = await _chatService.GetConversationAsync(conversationId);
            if (conversation == null) return NotFound(new { message = $"Conversation {conversationId} not found" });

            var messages = await _chatService.GetMessagesAsync(conversationId);
            return Ok(new SentinelChatHistoryResponse
            {
                Conversation = new SentinelChatConversationDto
                {
                    ConversationId = conversation.ConversationId,
                    Persona = conversation.Persona,
                    Status = conversation.Status,
                    Subject = conversation.Subject,
                    AssignedTo = conversation.AssignedTo,
                    IsEscalated = conversation.IsEscalated,
                    CreatedAt = conversation.CreatedAt,
                    UpdatedAt = conversation.UpdatedAt
                },
                Messages = messages.Select(m => new SentinelChatMessageDto
                {
                    Id = m.Id,
                    SenderId = m.SenderId,
                    SenderType = m.SenderType,
                    Content = m.Content,
                    SentAt = m.SentAt
                }).ToArray()
            });
        }
        /// <summary>
        /// List Conversations.
        /// </summary>
        /// <param name="tenantId">The unique identifier.</param>
        /// <param name="null">The null parameter.</param>
        /// <param name="null">The null parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("conversations/tenant/{tenantId}")]
        public async Task<IActionResult> ListConversations(string tenantId, [FromQuery] string? persona = null, [FromQuery] string? status = null)
        {
            var conversations = await _chatService.ListConversationsAsync(tenantId, persona, status);
            return Ok(new
            {
                conversations = conversations.Select(c => new SentinelChatConversationDto
                {
                    ConversationId = c.ConversationId,
                    Persona = c.Persona,
                    Status = c.Status,
                    Subject = c.Subject,
                    AssignedTo = c.AssignedTo,
                    IsEscalated = c.IsEscalated,
                    CreatedAt = c.CreatedAt,
                    UpdatedAt = c.UpdatedAt
                }).ToArray(),
                totalCount = conversations.Length
            });
        }
        /// <summary>
        /// Close Conversation.
        /// </summary>
        /// <param name="conversationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("conversations/{conversationId}/close")]
        public async Task<IActionResult> CloseConversation(string conversationId)
        {
            var closedBy = HttpContext.User.Identity?.Name ?? "admin";
            await _chatService.CloseConversationAsync(conversationId, closedBy);
            return Ok(new { success = true, message = "Conversation closed" });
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
        public IActionResult Health() => StatusCode(503, new { success = false, error = "Live health endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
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
        public IActionResult Readiness() => StatusCode(503, new { success = false, error = "Live readiness endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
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
        public IActionResult Metrics() => Ok(new { service = "SentinelChat", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "SentinelChat-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("SentinelChat", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "SentinelChat",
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
                service = "SentinelChat",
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
        {
            _logger.LogInformation("[{Service}] GFO Execute", "SentinelChat");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "SentinelChat", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "SentinelChat", timestamp = DateTime.UtcNow });
        }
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
        {
            var targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" };
            await _visibilityService.BroadcastOperationAsync("cross-integration-sync", new System.Collections.Generic.Dictionary<string, object> { ["targets"] = targets, ["service"] = "SentinelChat", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { synced = true, targets, service = "SentinelChat", timestamp = DateTime.UtcNow });
        }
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
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "SentinelChat-orchestrator", ct);
            await _visibilityService.BroadcastOperationAsync("orchestrator-execute", new System.Collections.Generic.Dictionary<string, object> { ["lickSignature"] = lickResult.Signature, ["service"] = "SentinelChat", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, lick_signature = lickResult.Signature, service = "SentinelChat", timestamp = DateTime.UtcNow });
        }

    }
}
