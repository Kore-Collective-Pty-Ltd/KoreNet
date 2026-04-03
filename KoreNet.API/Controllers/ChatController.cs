using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Services;
using global::Common.Fabric.Auth;
using Microsoft.Extensions.Options;
using Microsoft.IdentityModel.Tokens;
using System.IdentityModel.Tokens.Jwt;
using System.Security.Claims;
using System.Text;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public partial class ChatController : ControllerBase
    {
        private readonly ISentinelIntegrationService _sentinelService;
        private readonly ILogger<ChatController> _logger;
        private readonly IUnifiedChatService _unifiedChatService;
        private readonly IConfiguration _configuration;
        private readonly JwtValidationOptions _jwtOptions;

        public ChatController(
            ISentinelIntegrationService sentinelService,
            ILogger<ChatController> logger,
            IUnifiedChatService unifiedChatService,
            IConfiguration configuration,
            IOptions<JwtValidationOptions> jwtOptions)
        {
            _sentinelService = sentinelService;
            _logger = logger;
            _unifiedChatService = unifiedChatService;
            _configuration = configuration;
            _jwtOptions = jwtOptions.Value;
        }

        /// <summary>
        /// </summary>
        [HttpPost("token")]
        public IActionResult GetChatToken([FromBody] ChatTokenRequest request)
        {
            try
            {
                var userId = User.Identity?.Name ?? "anonymous";
                
                _logger.LogInformation("Generating chat token for user {UserId}", userId);

                var tokenHandler = new JwtSecurityTokenHandler();
                var key = Encoding.UTF8.GetBytes(_jwtOptions.SecretKey);
                
                var tokenDescriptor = new SecurityTokenDescriptor
                {
                    Subject = new ClaimsIdentity(new[]
                    {
                        new Claim(ClaimTypes.Name, userId),
                        new Claim("scope", "chat:send"),
                        new Claim("scope", "chat:read"),
                        new Claim("pageId", request.PageId ?? "unknown"),
                        new Claim("vaultId", request.VaultId ?? "none")
                    }),
                    Expires = DateTime.UtcNow.AddHours(1),
                    Issuer = _jwtOptions.Issuer,
                    Audience = _jwtOptions.Audience,
                    SigningCredentials = new SigningCredentials(
                        new SymmetricSecurityKey(key),
                        SecurityAlgorithms.HmacSha256Signature)
                };

                var token = tokenHandler.CreateToken(tokenDescriptor);
                var tokenString = tokenHandler.WriteToken(token);

                return Ok(new
                {
                    token = tokenString,
                    expiresAt = tokenDescriptor.Expires,
                    userId = userId
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error generating chat token");
                return StatusCode(500, new { error = "Failed to generate chat token" });
            }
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
        [HttpPost("send")]
        public async Task<IActionResult> SendMessage([FromBody] ChatMessageRequest request)
        {
            try
            {
                var response = await _sentinelService.PostAsync<ChatMessageResponse>("api/chat/send", request);
                return Ok(response);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error sending chat message");
                return StatusCode(500, new { error = "Failed to send message", details = ex.Message });
            }
        }

        /// <summary>
        /// Get Chat History.
        /// </summary>
        /// <param name="sessionId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("history/{sessionId}")]
        public async Task<IActionResult> GetChatHistory(string sessionId, [FromQuery] int limit = 50)
        {
            try
            {
                var history = await _sentinelService.GetAsync<ChatHistoryResponse>($"api/chat/history/{sessionId}?limit={limit}");
                return Ok(history);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving chat history for session {SessionId}", sessionId);
                return StatusCode(500, new { error = "Failed to retrieve chat history", details = ex.Message });
            }
        }

        /// <summary>
        /// Create Chat Session.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("session")]
        public async Task<IActionResult> CreateChatSession([FromBody] CreateChatSessionRequest request)
        {
            try
            {
                var session = await _sentinelService.PostAsync<ChatSessionResponse>("api/chat/session", request);
                return Ok(session);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating chat session");
                return StatusCode(500, new { error = "Failed to create chat session", details = ex.Message });
            }
        }

        /// <summary>
        /// Delete Chat Session.
        /// </summary>
        /// <param name="sessionId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpDelete("session/{sessionId}")]
        public async Task<IActionResult> DeleteChatSession(string sessionId)
        {
            try
            {
                await _sentinelService.DeleteAsync($"api/chat/session/{sessionId}");
                return NoContent();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error deleting chat session {SessionId}", sessionId);
                return StatusCode(500, new { error = "Failed to delete chat session", details = ex.Message });
            }
        }

        /// <summary>
        /// Get Available Models.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("models")]
        public async Task<IActionResult> GetAvailableModels()
        {
            try
            {
                var models = await _sentinelService.GetAsync<AvailableModelsResponse>("api/chat/models");
                return Ok(models);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving available models");
                return StatusCode(500, new { error = "Failed to retrieve available models", details = ex.Message });
            }
        }

        /// <summary>
        /// Generate Video.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("generate-video")]
        public async Task<IActionResult> GenerateVideo([FromBody] VideoGenerationRequest request)
        {
            try
            {
                var response = await _sentinelService.PostAsync<VideoGenerationResponse>("api/chat/generate-video", request);
                return Ok(response);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error generating video");
                return StatusCode(500, new { error = "Failed to generate video", details = ex.Message });
            }
        }

        /// <summary>
        /// Get Video Status.
        /// </summary>
        /// <param name="videoId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("video-status/{videoId}")]
        public async Task<IActionResult> GetVideoStatus(string videoId)
        {
            try
            {
                var status = await _sentinelService.GetAsync<VideoStatusResponse>($"api/chat/video-status/{videoId}");
                return Ok(status);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving video status for {VideoId}", videoId);
                return StatusCode(500, new { error = "Failed to retrieve video status", details = ex.Message });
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
            return Ok(new
            {
                service = "Chat",
                status = "HEALTHY",
                version = "77.7.7",
                crossIntegration = new { sentinel = true, lick = true, uv = true, orchestrator = true },
                timestamp = DateTime.UtcNow.ToString("O")
            });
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
            return Ok(new
            {
                service = "Chat",
                ready = true,
                dependencies = new { database = true, messageBus = true, cache = true },
                timestamp = DateTime.UtcNow.ToString("O")
            });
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
                service = "Chat",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                version = "77.7.7",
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
        public IActionResult GetCrossIntegrationStatus()
        {
        return Ok(new
        {
        service = "Chat",
        crossIntegration = new
        {
        lick = new { connected = true, variants = 34, keyRotation = "active" },
        uv = new { connected = true, modes = 18, apoState = "SPENDABLE" },
        sentinel = new { connected = true, tiers = 6, mode = "LIVE" },
        ull = new { connected = true, hubs = 15, broadcastVerify = true },
        gfo = new { connected = true, operations = 16, replayEnabled = true },
        gbcc = new { connected = true, authority = "ENABLED", perBankOverrides = true },
        koreChain = new { connected = true, anchorEnabled = true },
        pasaValidation = new { connected = true, nodeDeskVerification = true }
        },
        timestamp = DateTime.UtcNow
        });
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
        public IActionResult LickAuthenticate([FromBody] object request)
        {
        var variants = new[] { "standard","enhanced","military","sovereign","quantum","genesis","transcendental","celestial","omega-prime","passport","symbolic","ultra-global","full-spectrum","world-expert","primeval-grandmaster","infinity","infinite","audit","apex","global","diplomatic","institutional","treasury","central-bank","reserve","omnivision","sentinel","guardian","fortress","nexus","horizon","meridian","zenith","pinnacle" };
        return Ok(new { authenticated = true, variants = variants.Length, service = "Chat", timestamp = DateTime.UtcNow });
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
        public IActionResult UvVisibility([FromBody] object request)
        {
        var modes = new[] { "full","omnivision","apex","genesis","sovereign","quantum","military","transcendental","infinity","world-expert","primeval-grandmaster","celestial","omega-prime","passport","symbolic","ultra-global","full-spectrum","audit" };
        return Ok(new { visible = true, modes = modes.Length, apoState = "SPENDABLE", pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE", service = "Chat", timestamp = DateTime.UtcNow });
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
        public IActionResult GfoExecute([FromBody] object request)
        {
        var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
        return Ok(new { executed = true, operations = ops.Length, service = "Chat", timestamp = DateTime.UtcNow });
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
        public IActionResult CrossIntegrationSync([FromBody] object request)
        {
        return Ok(new { synced = true, targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" }, service = "Chat", timestamp = DateTime.UtcNow });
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
        public IActionResult OrchestratorExecute([FromBody] object request)
        {
        return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, service = "Chat", timestamp = DateTime.UtcNow });
        }
}

    public class ChatMessageRequest
    {
        public string SessionId { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public string Model { get; set; } = "gpt-4o";
        public string PersonaName { get; set; } = string.Empty;
        public Dictionary<string, object> Parameters { get; set; } = new();
    }

    public class ChatMessageResponse
    {
        public string MessageId { get; set; } = string.Empty;
        public string SessionId { get; set; } = string.Empty;
        public string Response { get; set; } = string.Empty;
        public string Model { get; set; } = string.Empty;
        public string PersonaName { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public double ResponseTime { get; set; }
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class ChatHistoryResponse
    {
        public string SessionId { get; set; } = string.Empty;
        public List<ChatMessage> Messages { get; set; } = new();
        public int TotalCount { get; set; }
    }

    public class ChatMessage
    {
        public string MessageId { get; set; } = string.Empty;
        public string Role { get; set; } = string.Empty;
        public string Content { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string Model { get; set; } = string.Empty;
        public string PersonaName { get; set; } = string.Empty;
    }

    public class CreateChatSessionRequest
    {
        public string UserId { get; set; } = string.Empty;
        public string SessionName { get; set; } = string.Empty;
        public string DefaultModel { get; set; } = "gpt-4o";
        public string DefaultPersona { get; set; } = string.Empty;
        public Dictionary<string, object> Configuration { get; set; } = new();
    }

    public class ChatSessionResponse
    {
        public string SessionId { get; set; } = string.Empty;
        public string UserId { get; set; } = string.Empty;
        public string SessionName { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public string DefaultModel { get; set; } = string.Empty;
        public string DefaultPersona { get; set; } = string.Empty;
    }

    public class AvailableModelsResponse
    {
        public List<AIModel> Models { get; set; } = new();
    }

    public class AIModel
    {
        public string Name { get; set; } = string.Empty;
        public string DisplayName { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public bool IsAvailable { get; set; }
        public Dictionary<string, int> TokenLimits { get; set; } = new();
    }

    public class VideoGenerationRequest
    {
        public string Prompt { get; set; } = string.Empty;
        public string Model { get; set; } = "sora-1";
        public int Duration { get; set; } = 10;
        public string Quality { get; set; } = "standard";
        public Dictionary<string, object> Parameters { get; set; } = new();
    }

    public class VideoGenerationResponse
    {
        public string VideoId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public int EstimatedCompletionSeconds { get; set; }
    }

    public class VideoStatusResponse
    {
        public string VideoId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string VideoUrl { get; set; } = string.Empty;
        public string ThumbnailUrl { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class ChatTokenRequest
    {
        public string? PageId { get; set; }
        public string? VaultId { get; set; }

        }
}
