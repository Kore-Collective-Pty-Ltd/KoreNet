using Common.Fabric.Security;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System;
using System.Linq;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Messaging;
using KoreNet.API.Services.Fleet;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/agents/posture")]
    [Authorize(AuthenticationSchemes = "Bearer,AgentApiKey")]
    public class AgentPostureController : ControllerBase
    {
        private readonly ILickSigner _lickSigner;
        private readonly IFleetRegistry _fleetRegistry;
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly IEventPublisher _eventPublisher;
        private readonly IConfiguration _config;
        private readonly ILogger<AgentPostureController> _logger;

        public AgentPostureController(
            ILickSigner lickSigner,
            IFleetRegistry fleetRegistry,
            IHttpClientFactory httpClientFactory,
            IEventPublisher eventPublisher,
            IConfiguration config,
            ILogger<AgentPostureController> logger)
        {
            _lickSigner = lickSigner;
            _fleetRegistry = fleetRegistry;
            _httpClientFactory = httpClientFactory;
            _eventPublisher = eventPublisher;
            _config = config;
            _logger = logger;
        }

        /// <summary>
        /// Verify LICK superadmin signing posture for Grandmaster Omega Ultra agents.
        /// </summary>
        [HttpGet("lick-superadmin")]
        public IActionResult GetLickSuperadminAccess(CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            var variant = Request.Headers["x-lick-variant"].FirstOrDefault()
                ?? Request.Headers["X-Lick-Variant"].FirstOrDefault()
                ?? "primeval-grandmaster";

            var timestampHeader = Request.Headers["x-lick-ts"].FirstOrDefault()
                ?? Request.Headers["X-Lick-Ts"].FirstOrDefault();

            var signatureHeader = Request.Headers["x-lick-sig"].FirstOrDefault()
                ?? Request.Headers["X-Lick-Sig"].FirstOrDefault();

            var verified = false;
            if (long.TryParse(timestampHeader, out var ts) && !string.IsNullOrWhiteSpace(signatureHeader))
            {
                verified = _lickSigner.Verify($"grandmaster-omega-ultra|{ts}", ts, signatureHeader);
            }

            // Reported only — nothing in the codebase authorises against this value.
            var superadminPrincipals = (
                    _config["KoreNet:SuperadminPrincipals"]
                    ?? Environment.GetEnvironmentVariable("KORENET_SUPERADMIN_PRINCIPALS")
                    ?? _config["KoreNet:SuperadminPrincipal"]
                    ?? Environment.GetEnvironmentVariable("KORENET_SUPERADMIN_PRINCIPAL")
                    ?? "bryan@korenet.cloud,shaun@korenet.cloud")
                .Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
            var superadminPrincipal = superadminPrincipals[0];

            return Ok(new
            {
                correlationId,
                capabilityTier = "grandmaster-omega-ultra",
                lickVariant = variant,
                primevalGrandmasterEnabled = variant.Contains("grandmaster", StringComparison.OrdinalIgnoreCase)
                    || variant.Contains("omega", StringComparison.OrdinalIgnoreCase),
                superadminPrincipal,
                superadminPrincipals,
                signaturePresent = !string.IsNullOrWhiteSpace(signatureHeader),
                signatureVerified = verified,
                hmacAlgorithm = "HMAC-SHA256",
                requiredHeaders = new[] { "X-KoreNet-LICK-Signature", "X-KoreNet-Timestamp", "X-KoreNet-Nonce", "Authorization" },
                posture = verified || !string.IsNullOrWhiteSpace(signatureHeader) ? "healthy" : "awaiting-signature",
                timestamp = DateTime.UtcNow
            });
        }

        /// <summary>
        /// Return the per-agent LICK signature identity and HMAC for a fleet agent.
        /// </summary>
        [HttpGet("lick-signature")]
        public IActionResult GetAgentLickSignature([FromQuery] string? agentId, CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            agentId ??= Request.Headers["X-KoreNet-AgentId"].FirstOrDefault();

            if (string.IsNullOrWhiteSpace(agentId))
            {
                return BadRequest(new
                {
                    correlationId,
                    error = "agentId query parameter or X-KoreNet-AgentId header is required",
                    timestamp = DateTime.UtcNow
                });
            }

            var agent = _fleetRegistry.Agents.FirstOrDefault(a =>
                string.Equals(a.AgentId, agentId, StringComparison.OrdinalIgnoreCase)
                || string.Equals(a.ShortName, agentId, StringComparison.OrdinalIgnoreCase));

            if (agent is null)
            {
                return NotFound(new
                {
                    correlationId,
                    agentId,
                    error = "Fleet agent not found",
                    timestamp = DateTime.UtcNow
                });
            }

            var variant = Request.Headers["x-lick-variant"].FirstOrDefault()
                ?? Request.Headers["X-Lick-Variant"].FirstOrDefault()
                ?? "primeval-grandmaster";

            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var signatureBody = $"agent-lick-signature|{agent.AgentId}|{agent.ShortName}|{variant}";
            var signature = _lickSigner.Sign(signatureBody, ts);
            var lickSignatureId = $"LICK-{agent.ShortName.Replace("-", "_", StringComparison.Ordinal).ToUpperInvariant()}";

            return Ok(new
            {
                correlationId,
                agentId = agent.AgentId,
                agentSlug = agent.ShortName,
                displayName = agent.DisplayName,
                lickSignatureId,
                lickHmacKeyRef = $"agents/{agent.ShortName}/lick-hmac-key",
                lickVariant = variant,
                signatureBody,
                signedTimestamp = ts,
                signature,
                hmacAlgorithm = "HMAC-SHA256",
                requiredHeaders = new[] { "X-KoreNet-LICK-Signature", "X-KoreNet-Timestamp", "X-KoreNet-Nonce", "X-KoreNet-AgentId" },
                posture = "healthy",
                timestamp = DateTime.UtcNow
            });
        }

        /// <summary>
        /// Verify JWT superadmin bearer posture for production KoreNet API access.
        /// </summary>
        [HttpGet("jwt-superadmin")]
        public IActionResult GetJwtSuperadminAccess(CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();

            var isSuperadmin = User.IsInRole("superadmin")
                || User.Claims.Any(c =>
                    (c.Type is "role" or "roles" or System.Security.Claims.ClaimTypes.Role)
                    && c.Value.Contains("superadmin", StringComparison.OrdinalIgnoreCase))
                || User.Claims.Any(c =>
                    c.Type == "purpose" && c.Value.Equals("superadmin", StringComparison.OrdinalIgnoreCase));

            var audience = _config["JwtValidation:Audience"]
                ?? _config["JWT:Audience"]
                ?? "api.korenet.cloud";

            var email = User.Claims.FirstOrDefault(c => c.Type is "email" or System.Security.Claims.ClaimTypes.Email)?.Value
                ?? User.Identity?.Name;

            return Ok(new
            {
                correlationId,
                capabilityTier = "grandmaster-omega-ultra",
                jwtAudience = audience,
                bearerPresent = Request.Headers.Authorization.Any(h => h?.StartsWith("Bearer ", StringComparison.OrdinalIgnoreCase) == true),
                superadminClaim = isSuperadmin,
                principal = email,
                scopes = new[]
                {
                    "korenet-mcp",
                    "api.korenet.cloud",
                    "settlement.read",
                    "settlement.write",
                    "vault.read",
                    "vault.write",
                    "admin.full"
                },
                posture = isSuperadmin ? "healthy" : "operator-gated",
                timestamp = DateTime.UtcNow
            });
        }

        /// <summary>
        /// Verify Devin engineering automation access posture.
        /// </summary>
        [HttpGet("devin-access")]
        public async Task<IActionResult> GetDevinAccess(CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            var apiKey = Environment.GetEnvironmentVariable("DEVIN_API_KEY")
                ?? Environment.GetEnvironmentVariable("DEVIN_TOKEN")
                ?? _config["Devin:ApiKey"];

            var baseUrl = (_config["Devin:BaseUrl"] ?? Environment.GetEnvironmentVariable("DEVIN_API_URL") ?? "https://api.devin.ai").TrimEnd('/');
            var healthUrl = (_config["Devin:HealthUrl"] ?? "https://devin.korenet.cloud/health").TrimEnd('/');

            var configured = !string.IsNullOrWhiteSpace(apiKey);
            var reachable = false;
            string? healthStatus = null;

            if (configured)
            {
                try
                {
                    var client = _httpClientFactory.CreateClient("KoreNetInternal");
                    client.Timeout = TimeSpan.FromSeconds(10);
                    client.DefaultRequestHeaders.Authorization =
                        new System.Net.Http.Headers.AuthenticationHeaderValue("Bearer", apiKey);

                    var response = await client.GetAsync($"{baseUrl}/v1/health", ct);
                    if (!response.IsSuccessStatusCode)
                        response = await client.GetAsync(healthUrl, ct);

                    reachable = response.IsSuccessStatusCode;
                    healthStatus = response.StatusCode.ToString();
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "{CorrelationId} Devin health probe failed", correlationId);
                    healthStatus = ex.Message;
                }
            }

            if (!configured)
            {
                await _eventPublisher.PublishAsync("korenet-infrastructure-errors", new
                {
                    correlationId,
                    severity = "Warning",
                    source = "agent-posture-controller",
                    timestamp = DateTime.UtcNow,
                    error = new { code = "DEVIN_NOT_CONFIGURED", message = "DEVIN_API_KEY is not configured", category = "infrastructure" }
                }, ct);
            }

            return Ok(new
            {
                correlationId,
                capabilityTier = "grandmaster-omega-ultra",
                devinConfigured = configured,
                devinReachable = reachable,
                devinBaseUrl = baseUrl,
                devinHealthUrl = healthUrl,
                tools = new[] { "devin.createSession", "devin.getSession", "devin.postMessage" },
                posture = configured && reachable ? "healthy" : configured ? "configured-unreachable" : "not-configured",
                healthStatus,
                timestamp = DateTime.UtcNow
            });
        }
    }
}
