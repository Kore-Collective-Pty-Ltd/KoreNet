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
            var superadminPrincipal = superadminPrincipals.FirstOrDefault();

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
                posture = verified ? "healthy" : !string.IsNullOrWhiteSpace(signatureHeader) ? "invalid-signature" : "awaiting-signature",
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
                lickHmacKeyRef = (string?)null,
                declaredLickHmacKeyRef = $"agents/{agent.ShortName}/lick-hmac-key",
                signingScope = "shared-service-key",
                agentKeyBindingVerified = false,
                lickVariant = variant,
                signatureBody,
                signedTimestamp = ts,
                signature,
                hmacAlgorithm = "HMAC-SHA256",
                requiredHeaders = new[] { "X-KoreNet-LICK-Signature", "X-KoreNet-Timestamp", "X-KoreNet-Nonce", "X-KoreNet-AgentId" },
                posture = "agent-key-binding-unverified",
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

            var authenticatedIdentities = User.Identities.Where(identity => identity.IsAuthenticated).ToArray();
            var claims = authenticatedIdentities.SelectMany(identity => identity.Claims).ToArray();
            var isSuperadmin = claims.Any(claim =>
                (claim.Type is "role" or "roles" or System.Security.Claims.ClaimTypes.Role)
                && string.Equals(claim.Value, "superadmin", StringComparison.Ordinal));
            var scopes = claims
                .Where(claim => claim.Type is "scp" or "scope" or "http://schemas.microsoft.com/identity/claims/scope")
                .SelectMany(claim => claim.Value.Split(' ', StringSplitOptions.RemoveEmptyEntries))
                .Distinct(StringComparer.Ordinal)
                .OrderBy(scope => scope, StringComparer.Ordinal)
                .ToArray();

            var audience = _config["JwtValidation:Audience"]
                ?? _config["JWT:Audience"]
                ?? "api.korenet.cloud";

            var principalAmbiguous = authenticatedIdentities.Length > 1;
            var email = principalAmbiguous ? null
                : claims.FirstOrDefault(claim => claim.Type is "email" or System.Security.Claims.ClaimTypes.Email)?.Value
                    ?? authenticatedIdentities.Select(identity => identity.Name).FirstOrDefault(name => name is not null);

            return Ok(new
            {
                correlationId,
                capabilityTier = "grandmaster-omega-ultra",
                jwtAudience = audience,
                jwtAudienceSource = "validation-configuration-or-default",
                bearerPresent = Request.Headers.Authorization.Any(h => h?.StartsWith("Bearer ", StringComparison.OrdinalIgnoreCase) == true),
                principalAuthenticated = authenticatedIdentities.Length > 0,
                claimsSource = "authenticated-principal",
                authorizationEvaluated = false,
                superadminClaim = isSuperadmin,
                principal = email,
                principalAmbiguous,
                scopes,
                posture = authenticatedIdentities.Length == 0 ? "unauthenticated"
                    : isSuperadmin ? "superadmin-claim-present" : "superadmin-claim-absent",
                timestamp = DateTime.UtcNow
            });
        }

        /// <summary>
        /// Verify Devin engineering automation access posture.
        /// </summary>
        [HttpGet("devin-access")]
        public async Task<IActionResult> GetDevinAccess(CancellationToken ct = default)
        {
            ct.ThrowIfCancellationRequested();
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            var apiKey = Environment.GetEnvironmentVariable("DEVIN_API_KEY")
                ?? Environment.GetEnvironmentVariable("DEVIN_TOKEN")
                ?? _config["Devin:ApiKey"];

            var baseUrl = (_config["Devin:BaseUrl"] ?? Environment.GetEnvironmentVariable("DEVIN_API_URL") ?? "https://api.devin.ai").TrimEnd('/');
            var healthUrl = (_config["Devin:HealthUrl"] ?? "https://devin.korenet.cloud/health").TrimEnd('/');

            var configured = !string.IsNullOrWhiteSpace(apiKey);
            var validBaseUrl = TryDevinProbeUri(baseUrl, out var baseUri);
            var validHealthUrl = TryDevinProbeUri(healthUrl, out var healthUri);
            var validUrls = validBaseUrl && validHealthUrl;
            var reachable = false;
            var fallbackReachable = false;
            string? healthStatus = null;
            string? fallbackHealthStatus = null;
            string? errorCode = null;

            if (!validUrls)
            {
                healthStatus = errorCode = "DEVIN_INVALID_PROBE_URL";
            }
            else if (configured)
            {
                using var probeCancellation = CancellationTokenSource.CreateLinkedTokenSource(ct);
                probeCancellation.CancelAfter(TimeSpan.FromSeconds(10));
                try
                {
                    using var client = _httpClientFactory.CreateClient("DevinPostureProbe");
                    using var request = new HttpRequestMessage(HttpMethod.Get, $"{baseUri!.AbsoluteUri.TrimEnd('/')}/v1/health");
                    request.Headers.Authorization =
                        new System.Net.Http.Headers.AuthenticationHeaderValue("Bearer", apiKey);

                    using var response = await AwaitDevinProbeAsync(
                        client.SendAsync(request, HttpCompletionOption.ResponseHeadersRead, probeCancellation.Token),
                        probeCancellation.Token, correlationId);
                    reachable = response.IsSuccessStatusCode;
                    healthStatus = response.StatusCode.ToString();
                    if (!reachable)
                    {
                        errorCode = "DEVIN_PRIMARY_PROBE_REJECTED";
                        using var fallbackRequest = new HttpRequestMessage(HttpMethod.Get, healthUri);
                        using var fallbackResponse = await AwaitDevinProbeAsync(
                            client.SendAsync(fallbackRequest, HttpCompletionOption.ResponseHeadersRead, probeCancellation.Token),
                            probeCancellation.Token, correlationId);
                        fallbackReachable = fallbackResponse.IsSuccessStatusCode;
                        fallbackHealthStatus = fallbackResponse.StatusCode.ToString();
                    }
                }
                catch (OperationCanceledException) when (ct.IsCancellationRequested)
                {
                    throw;
                }
                catch (Exception)
                {
                    errorCode = "DEVIN_PROBE_FAILED";
                    if (healthStatus is null)
                        healthStatus = errorCode;
                    else
                        fallbackHealthStatus = errorCode;
                }
            }
            else
            {
                errorCode = "DEVIN_NOT_CONFIGURED";
            }

            ct.ThrowIfCancellationRequested();
            if (errorCode is not null)
            {
                _logger.LogWarning("{CorrelationId} Devin health probe failed: {Code}", correlationId, errorCode);
                using var auditCancellation = CancellationTokenSource.CreateLinkedTokenSource(ct);
                auditCancellation.CancelAfter(TimeSpan.FromSeconds(2));
                await _eventPublisher.PublishAsync("korenet-infrastructure-errors", new
                {
                    correlationId,
                    severity = "Warning",
                    source = "agent-posture-controller",
                    timestamp = DateTime.UtcNow,
                    error = new { code = errorCode, message = "Devin access could not be verified", category = "infrastructure" }
                }, auditCancellation.Token).WaitAsync(auditCancellation.Token);
            }

            return Ok(new
            {
                correlationId,
                capabilityTier = "grandmaster-omega-ultra",
                devinConfigured = configured,
                devinReachable = reachable,
                devinHealthReachable = fallbackReachable,
                authenticatedApiAccessVerified = false,
                devinBaseUrl = validBaseUrl ? baseUri!.GetLeftPart(UriPartial.Authority) : null,
                devinHealthUrl = validHealthUrl ? healthUri!.GetLeftPart(UriPartial.Authority) : null,
                tools = new[] { "devin.createSession", "devin.getSession", "devin.postMessage" },
                toolsVerified = false,
                posture = !validUrls ? "invalid-configuration" : !configured ? "not-configured"
                    : reachable ? "api-access-unverified" : fallbackReachable ? "health-only-api-access-unverified" : "configured-unreachable",
                healthStatus,
                fallbackHealthStatus,
                timestamp = DateTime.UtcNow
            });
        }

        private async Task<HttpResponseMessage> AwaitDevinProbeAsync(
            Task<HttpResponseMessage> pendingResponse, CancellationToken cancellationToken, string correlationId)
        {
            try
            {
                return await pendingResponse.WaitAsync(cancellationToken).ConfigureAwait(false);
            }
            catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
            {
                _ = DisposeLateDevinResponseAsync(pendingResponse, correlationId);
                throw;
            }
        }

        internal async Task DisposeLateDevinResponseAsync(Task<HttpResponseMessage> pendingResponse, string correlationId)
        {
            try
            {
                using var response = await pendingResponse.ConfigureAwait(false);
            }
            catch (OperationCanceledException exception) when (pendingResponse.IsCanceled && exception.GetBaseException() is OperationCanceledException)
            {
            }
            catch (Exception)
            {
                const string errorCode = "DEVIN_LATE_PROBE_CLEANUP_FAILED";
                LogLateDevinFailure(correlationId, errorCode);
                try
                {
                    using var auditCancellation = new CancellationTokenSource(TimeSpan.FromSeconds(2));
                    var publication = _eventPublisher.PublishAsync("korenet-infrastructure-errors", new
                    {
                        correlationId,
                        severity = "Warning",
                        source = "agent-posture-controller",
                        timestamp = DateTime.UtcNow,
                        error = new { code = errorCode, message = "Devin probe cleanup could not be completed", category = "infrastructure" }
                    }, auditCancellation.Token);
                    _ = publication.ContinueWith(faulted => { _ = faulted.Exception; },
                        CancellationToken.None, TaskContinuationOptions.OnlyOnFaulted | TaskContinuationOptions.ExecuteSynchronously,
                        TaskScheduler.Default);
                    await publication.WaitAsync(auditCancellation.Token).ConfigureAwait(false);
                }
                catch (Exception)
                {
                    LogLateDevinFailure(correlationId, "DEVIN_LATE_PROBE_AUDIT_FAILED");
                }
            }
        }

        private void LogLateDevinFailure(string correlationId, string errorCode)
        {
            try
            {
                _logger.LogWarning("{CorrelationId} Devin health probe failed: {Code}", correlationId, errorCode);
            }
            catch (Exception)
            {
                try
                {
                    Console.Error.WriteLine(System.Text.Json.JsonSerializer.Serialize(new
                    {
                        correlationId = correlationId.Length > 128 ? correlationId[..128] : correlationId,
                        severity = "Warning",
                        source = "agent-posture-controller",
                        timestamp = DateTime.UtcNow,
                        code = errorCode,
                        loggingError = "DEVIN_LATE_PROBE_LOG_FAILED"
                    }));
                }
                catch (Exception)
                {
                }
            }
        }

        internal static HttpClientHandler CreateDevinProbeHandler() => new()
        {
            AllowAutoRedirect = false,
            UseCookies = false,
        };

        private static bool TryDevinProbeUri(string value, out Uri? uri) =>
            Uri.TryCreate(value, UriKind.Absolute, out uri)
            && uri.Scheme == Uri.UriSchemeHttps
            && !string.IsNullOrEmpty(uri.Host)
            && string.IsNullOrEmpty(uri.UserInfo)
            && string.IsNullOrEmpty(uri.Query)
            && string.IsNullOrEmpty(uri.Fragment);
    }
}
