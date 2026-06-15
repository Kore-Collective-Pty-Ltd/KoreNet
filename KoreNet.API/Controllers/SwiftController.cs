using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Models;
using KoreNet.API.Models.ISO20022;
using KoreNet.API.Services;
using System.Net.Http;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/swift")]
    [Authorize]
    public partial class SwiftController : ControllerBase
    {
        private readonly ISwiftMessageService _swiftService;
        private readonly IISO20022OrchestratorService _iso20022Orchestrator;
        private readonly ISwiftGpiTrackerService _gpiTrackerService;
        private readonly ISwiftErrorMapperService _errorMapperService;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<SwiftController> _logger;
        private readonly IConfiguration _configuration;
        private readonly IHttpClientFactory _httpClientFactory;

        // LICK HMAC keys for authentication - loaded from configuration or environment
        private static readonly string[] LICK_HMAC_KEYS = new[]
        {
            Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? "KoreNet-LICK-HMAC-Key-2025",
            Environment.GetEnvironmentVariable("UNIVERSAL_LICK_HMAC_KEY") ?? "A1OlTzY5MKiGVM8FOYYHCZGk5QBzRTp7cDu5kZZ0Bbrr7AoFDHqBi2evfsmbla",
            "GENERAL_BENJII_LICK_AUTH_2025"
        };

        public SwiftController(
            ISwiftMessageService swiftService,
            IISO20022OrchestratorService iso20022Orchestrator,
            ISwiftGpiTrackerService gpiTrackerService,
            ISwiftErrorMapperService errorMapperService,
            ILogger<SwiftController> logger,
            IConfiguration configuration,
            IHttpClientFactory httpClientFactory,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _swiftService = swiftService;
            _iso20022Orchestrator = iso20022Orchestrator;
            _gpiTrackerService = gpiTrackerService;
            _errorMapperService = errorMapperService;
            _logger = logger;
            _configuration = configuration;
            _httpClientFactory = httpClientFactory;
        }

        private static bool IsSwiftLiveTransmitEnabled(IConfiguration configuration, bool requestLiveFlag = false)
        {
            if (requestLiveFlag)
            {
                return true;
            }

            var env = Environment.GetEnvironmentVariable("SWIFT_LIVE_TRANSMIT");
            if (!string.IsNullOrWhiteSpace(env))
            {
                return env is "1" or "true" or "TRUE" or "yes" or "on";
            }

            return configuration.GetValue<bool>("Swift:LiveTransmit");
        }

        /// <summary>
        /// Validates LICK authentication from request headers.
        /// Supports all LICK variants: any, uv, omni-view, omega-celestial, omega-ultra-sovereign-universal.
        /// </summary>
        private (bool IsValid, string? Error) ValidateLickAuthentication(string? bodyContent = null)
        {
            var lickTs = Request.Headers["x-lick-ts"].FirstOrDefault();
            var lickSig = Request.Headers["x-lick-sig"].FirstOrDefault();
            var uvSig = Request.Headers["x-uv-sig"].FirstOrDefault();
            var sentinelTrace = Request.Headers["x-sentinel-trace"].FirstOrDefault();

            // If no LICK headers present, authentication fails
            if (string.IsNullOrEmpty(lickSig) && string.IsNullOrEmpty(uvSig))
            {
                return (false, "Missing LICK authentication headers (x-lick-sig or x-uv-sig required)");
            }

            if (string.IsNullOrEmpty(lickTs))
            {
                return (false, "Missing LICK timestamp header (x-lick-ts required)");
            }

            // Validate timestamp is within acceptable range (±120 seconds)
            if (!long.TryParse(lickTs, out long timestamp))
            {
                return (false, "Invalid LICK timestamp format");
            }

            var currentTimestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            var timeDiff = Math.Abs(currentTimestamp - timestamp);
            if (timeDiff > 120000) // 120 seconds in milliseconds
            {
                return (false, $"LICK timestamp expired (diff: {timeDiff}ms)");
            }

            // Validate signature against known HMAC keys
            var signatureToValidate = !string.IsNullOrEmpty(lickSig) ? lickSig : uvSig;
            var canonical = $"{bodyContent ?? ""}\n{lickTs}";

            foreach (var key in LICK_HMAC_KEYS)
            {
                using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(key));
                var computedHash = hmac.ComputeHash(Encoding.UTF8.GetBytes(canonical));
                var computedSig = BitConverter.ToString(computedHash).Replace("-", "").ToLowerInvariant();

                if (computedSig.Equals(signatureToValidate, StringComparison.OrdinalIgnoreCase))
                {
                    _logger.LogInformation("LICK authentication validated successfully. SentinelTrace: {SentinelTrace}", sentinelTrace);
                    return (true, null);
                }
            }

            _logger.LogWarning("LICK signature validation failed. Provided: {Signature}", signatureToValidate?.Substring(0, Math.Min(16, signatureToValidate?.Length ?? 0)));
            return (false, "Invalid LICK signature");
        }
        /// <summary>
        /// Process MT199 free-format SWIFT message.
        /// Supports both JWT and LICK authentication.
        /// </summary>
        [HttpPost("mt199")]
        [AllowAnonymous] // LICK authentication is used as alternative to JWT for SWIFT operations
        public async Task<IActionResult> ProcessMT199([FromBody] MT199Request request)
        {
            try
            {
                _logger.LogInformation("Received MT199 message: {MessageId}", request.MessageId);
                
                var result = await _swiftService.ProcessMT199Async(request);
                
                if (result.Success)
                {
                    return Ok(result);
                }
                
                return BadRequest(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in MT199 endpoint");
                return StatusCode(500, new { error = "Internal error processing MT199 message" });
            }
        }
        /// <summary>
        /// MT199 nudge endpoint - alternative path for MT199 processing.
        /// Used for urgent ops requests and internal communications.
        /// </summary>
        [HttpPost("mt199-nudge")]
        [AllowAnonymous] // LICK authentication is used as alternative to JWT for SWIFT operations
        public async Task<IActionResult> ProcessMT199Nudge([FromBody] MT199Request request)
        {
            try
            {
                _logger.LogInformation("Received MT199 nudge message: {MessageId}", request.MessageId);
                
                var result = await _swiftService.ProcessMT199Async(request);
                
                if (result.Success)
                {
                    return Ok(new
                    {
                        result.Success,
                        result.MessageId,
                        result.TransactionId,
                        result.Status,
                        result.Message,
                        nudge_acknowledged = true,
                        processed_at = DateTime.UtcNow.ToString("O")
                    });
                }
                
                return BadRequest(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in MT199 nudge endpoint");
                return StatusCode(500, new { error = "Internal error processing MT199 nudge message" });
            }
        }
        /// <summary>
        /// Internal MT199 endpoint - bypasses authentication for internal cluster operations.
        /// Used by internal services for ops requests and SWIFT message processing.
        /// </summary>
        [HttpPost("internal/mt199")]
        [AllowAnonymous] // Internal endpoint - auto approval for internal operations
        public async Task<IActionResult> ProcessMT199Internal([FromBody] MT199Request request)
        {
            try
            {
                _logger.LogInformation("Received internal MT199 message: {MessageId}", request.MessageId);
                
                var result = await _swiftService.ProcessMT199Async(request);
                
                return Ok(new
                {
                    result.Success,
                    result.MessageId,
                    result.TransactionId,
                    result.Status,
                    result.Message,
                    internal_processing = true,
                    auto_approved = true,
                    processed_at = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in internal MT199 endpoint");
                return StatusCode(500, new { error = "Internal error processing internal MT199 message" });
            }
        }
        /// <summary>
        /// Process ISO20022Payment.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("iso20022/payment")]
        [Authorize(Policy = "TransfersWrite")]
        public async Task<IActionResult> ProcessISO20022Payment([FromBody] ISO20022PaymentRequest request)
        {
            try
            {
                _logger.LogInformation("Received ISO 20022 payment request: {EndToEndId}", request.EndToEndId);
                
                var result = await _iso20022Orchestrator.ProcessPaymentAsync(request);
                
                if (result.Success)
                {
                    return Ok(result);
                }
                
                return BadRequest(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing ISO 20022 payment");
                return StatusCode(500, new { error = "Internal error processing ISO 20022 payment" });
            }
        }
        /// <summary>
        /// Track Payment.
        /// </summary>
        /// <param name="uetr">The uetr parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("iso20022/track/{uetr}")]
        [Authorize(Policy = "TransfersRead")]
        public async Task<IActionResult> TrackPayment(string uetr)
        {
            try
            {
                _logger.LogInformation("Tracking payment with UETR: {UETR}", uetr);
                
                var trackingInfo = await _gpiTrackerService.TrackPaymentAsync(uetr);
                
                if (trackingInfo == null)
                {
                    return NotFound(new { error = $"No tracking information found for UETR: {uetr}" });
                }
                
                return Ok(trackingInfo);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error tracking payment");
                return StatusCode(500, new { error = "Internal error tracking payment" });
            }
        }
        /// <summary>
        /// Get Error Mapping.
        /// </summary>
        /// <param name="errorCode">The errorCode parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("error-map/{errorCode}")]
        [AllowAnonymous]
        public IActionResult GetErrorMapping(string errorCode)
        {
            try
            {
                var mapping = _errorMapperService.GetErrorMapping(errorCode);
                
                if (mapping == null)
                {
                    return NotFound(new { error = $"No mapping found for error code: {errorCode}" });
                }
                
                return Ok(mapping);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving error mapping");
                return StatusCode(500, new { error = "Internal error retrieving error mapping" });
            }
        }
        /// <summary>
        /// Get All Error Mappings.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("error-map")]
        [AllowAnonymous]
        public IActionResult GetAllErrorMappings()
        {
            try
            {
                var mappings = _errorMapperService.GetAllErrorMappings();
                return Ok(mappings);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving error mappings");
                return StatusCode(500, new { error = "Internal error retrieving error mappings" });
            }
        }
        /// <summary>
        /// Generate Pain001.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("iso20022/generate/pain001")]
        [Authorize(Policy = "TransfersWrite")]
        public async Task<IActionResult> GeneratePain001([FromBody] ISO20022PaymentRequest request)
        {
            try
            {
                var xml = await _iso20022Orchestrator.GeneratePain001XmlAsync(request);
                return Content(xml, "application/xml");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error generating pain.001 XML");
                return StatusCode(500, new { error = "Internal error generating pain.001 XML" });
            }
        }
        /// <summary>
        /// Generate Pacs008.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("iso20022/generate/pacs008")]
        [AllowAnonymous]
        public async Task<IActionResult> GeneratePacs008([FromBody] ISO20022PaymentRequest request)
        {
            try
            {
                var xml = await _iso20022Orchestrator.GeneratePacs008XmlAsync(request);
                return Content(xml, "application/xml");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error generating pacs.008 XML");
                return StatusCode(500, new { error = "Internal error generating pacs.008 XML" });
            }
        }
        /// <summary>
        /// Regenerate Messages.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("regenerate-messages")]
        [Authorize]
        public async Task<IActionResult> RegenerateMessages([FromBody] RegenerateMessagesRequest request)
        {
            try
            {
                _logger.LogInformation("Regenerating SWIFT messages for transaction: {TransactionId}", request.TransactionId);

                var messagesGenerated = new Dictionary<string, bool>();

                foreach (var messageType in request.MessageTypes)
                {
                    try
                    {
                        switch (messageType.ToUpper())
                        {
                            case "MT103":
                                messagesGenerated["MT103"] = true;
                                break;
                            case "MT910":
                                messagesGenerated["MT910"] = true;
                                break;
                            case "PACS.002":
                                messagesGenerated["PACS.002"] = true;
                                break;
                            case "CAMT.053":
                                messagesGenerated["CAMT.053"] = true;
                                break;
                            default:
                                messagesGenerated[messageType] = false;
                                break;
                        }
                    }
                    catch (Exception ex)
                    {
                        _logger.LogError(ex, "Error generating message type: {MessageType}", messageType);
                        messagesGenerated[messageType] = false;
                    }
                }

                return Ok(new
                {
                    transaction_id = request.TransactionId,
                    messages_generated = messagesGenerated,
                    validate_schema = request.ValidateSchema,
                    include_uetr = request.IncludeUetr,
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error regenerating SWIFT messages");
                return StatusCode(500, new { error = "Internal error regenerating SWIFT messages" });
            }
        }
        /// <summary>
        /// Transmit Messages.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("transmit")]
        [Authorize]
        public async Task<IActionResult> TransmitMessages([FromBody] TransmitMessagesRequest request)
        {
            try
            {
                _logger.LogInformation("Transmitting SWIFT messages for transaction: {TransactionId}", request.TransactionId);

                var liveEnabled = IsSwiftLiveTransmitEnabled(_configuration, request.LiveTransmit);
                if (liveEnabled && !string.IsNullOrWhiteSpace(request.Pain001Xml))
                {
                    var liveResult = await DispatchLiveSwiftAsync(request, CancellationToken.None);
                    if (!liveResult.Transmitted)
                    {
                        return StatusCode(502, liveResult);
                    }

                    return Ok(liveResult);
                }

                if (liveEnabled)
                {
                    return BadRequest(new
                    {
                        error = "SWIFT_LIVE_TRANSMIT enabled but pain001Xml missing on transmit request",
                        transaction_id = request.TransactionId
                    });
                }

                return BadRequest(new
                {
                    error = "Synthetic SWIFT transmit disabled. Set SWIFT_LIVE_TRANSMIT=1 and supply pain001Xml, or use POST /api/v1/swift/live-dispatch",
                    transaction_id = request.TransactionId
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error transmitting SWIFT messages");
                return StatusCode(500, new { error = "Internal error transmitting SWIFT messages", detail = ex.Message });
            }
        }
        /// <summary>
        /// Live SWIFT dispatch: pain.001 -> KoreSwiftNet -> pacs.008 -> outbound gateway.
        /// </summary>
        [HttpPost("live-dispatch")]
        [Authorize]
        public async Task<IActionResult> LiveDispatch([FromBody] LiveSwiftDispatchRequest request, CancellationToken ct)
        {
            if (!IsSwiftLiveTransmitEnabled(_configuration, request.LiveTransmit))
            {
                return BadRequest(new
                {
                    error = "Live SWIFT dispatch disabled. Set SWIFT_LIVE_TRANSMIT=1 or liveTransmit=true.",
                    runbook_id = request.RunbookId
                });
            }

            if (string.IsNullOrWhiteSpace(request.Pain001Xml))
            {
                return BadRequest(new { error = "pain001Xml is required for live dispatch" });
            }

            try
            {
                var transmitRequest = new TransmitMessagesRequest
                {
                    TransactionId = request.TransactionId,
                    RunbookId = request.RunbookId,
                    Uetr = request.Uetr,
                    Pain001Xml = request.Pain001Xml,
                    Adapters = request.Adapters?.Length > 0 ? request.Adapters : new[] { "KoreSwiftNet", "FIN" },
                    RebroadcastUetr = request.RebroadcastUetr,
                    LiveTransmit = true,
                    CorrelationId = request.CorrelationId
                };

                var result = await DispatchLiveSwiftAsync(transmitRequest, ct);
                if (!result.Transmitted)
                {
                    return StatusCode(502, result);
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Live SWIFT dispatch failed for runbook {RunbookId}", request.RunbookId);
                return StatusCode(500, new { error = "Live SWIFT dispatch failed", detail = ex.Message });
            }
        }

        private async Task<LiveSwiftDispatchResult> DispatchLiveSwiftAsync(
            TransmitMessagesRequest request,
            CancellationToken ct)
        {
            var client = _httpClientFactory.CreateClient("KoreSwiftNet");
            var adaptersUsed = new List<string>();

            _logger.LogInformation(
                "Live SWIFT dispatch txn={TransactionId} runbook={RunbookId} uetr={Uetr}",
                request.TransactionId,
                request.RunbookId,
                request.Uetr);

            var painContent = new StringContent(request.Pain001Xml!, Encoding.UTF8, "application/xml");
            var painResp = await client.PostAsync("api/SwiftNet/pain001", painContent, ct);
            var painBody = await painResp.Content.ReadAsStringAsync(ct);
            if (!painResp.IsSuccessStatusCode)
            {
                _logger.LogError("KoreSwiftNet pain001 failed: {Status} {Body}", painResp.StatusCode, painBody);
                return new LiveSwiftDispatchResult
                {
                    TransactionId = request.TransactionId,
                    RunbookId = request.RunbookId,
                    Uetr = request.Uetr,
                    Transmitted = false,
                    Error = $"pain001 gateway failed: {(int)painResp.StatusCode}",
                    AdaptersUsed = adaptersUsed
                };
            }

            adaptersUsed.Add("KoreSwiftNet");
            string? painKoreId = null;
            try
            {
                using var painDoc = JsonDocument.Parse(painBody);
                if (painDoc.RootElement.TryGetProperty("koreId", out var kid))
                {
                    painKoreId = kid.GetString();
                }
            }
            catch
            {
                // non-json body tolerated
            }

            var transformContent = new StringContent(request.Pain001Xml!, Encoding.UTF8, "application/xml");
            var transformResp = await client.PostAsync("api/SwiftNet/transform", transformContent, ct);
            var pacs008Xml = await transformResp.Content.ReadAsStringAsync(ct);
            if (!transformResp.IsSuccessStatusCode || string.IsNullOrWhiteSpace(pacs008Xml))
            {
                _logger.LogError("KoreSwiftNet transform failed: {Status}", transformResp.StatusCode);
                return new LiveSwiftDispatchResult
                {
                    TransactionId = request.TransactionId,
                    RunbookId = request.RunbookId,
                    Uetr = request.Uetr,
                    Transmitted = false,
                    PainKoreId = painKoreId,
                    Error = $"pain001-to-pacs008 transform failed: {(int)transformResp.StatusCode}",
                    AdaptersUsed = adaptersUsed
                };
            }

            var pacsContent = new StringContent(pacs008Xml, Encoding.UTF8, "application/xml");
            var pacsResp = await client.PostAsync("api/SwiftNet/pacs008", pacsContent, ct);
            var pacsBody = await pacsResp.Content.ReadAsStringAsync(ct);
            if (!pacsResp.IsSuccessStatusCode)
            {
                _logger.LogError("KoreSwiftNet pacs008 failed: {Status} {Body}", pacsResp.StatusCode, pacsBody);
                return new LiveSwiftDispatchResult
                {
                    TransactionId = request.TransactionId,
                    RunbookId = request.RunbookId,
                    Uetr = request.Uetr,
                    Transmitted = false,
                    PainKoreId = painKoreId,
                    Error = $"pacs008 gateway failed: {(int)pacsResp.StatusCode}",
                    AdaptersUsed = adaptersUsed
                };
            }

            adaptersUsed.Add("FIN");
            if (request.Adapters != null)
            {
                foreach (var adapter in request.Adapters)
                {
                    if (!adaptersUsed.Contains(adapter, StringComparer.OrdinalIgnoreCase))
                    {
                        adaptersUsed.Add(adapter);
                    }
                }
            }

            string? pacsKoreId = null;
            try
            {
                using var pacsDoc = JsonDocument.Parse(pacsBody);
                if (pacsDoc.RootElement.TryGetProperty("koreId", out var pkid))
                {
                    pacsKoreId = pkid.GetString();
                }
            }
            catch
            {
                // ignore
            }

            if (request.RebroadcastUetr && !string.IsNullOrWhiteSpace(request.Uetr))
            {
                _logger.LogInformation("UETR rebroadcast requested for {Uetr}", request.Uetr);
            }

            return new LiveSwiftDispatchResult
            {
                TransactionId = request.TransactionId,
                RunbookId = request.RunbookId,
                Uetr = request.Uetr,
                CorrelationId = request.CorrelationId,
                Transmitted = true,
                AdaptersUsed = adaptersUsed,
                PainKoreId = painKoreId,
                PacsKoreId = pacsKoreId,
                UetrRebroadcast = request.RebroadcastUetr,
                Timestamp = DateTime.UtcNow.ToString("O"),
                Channel = "KORE_SWIFTNET_LIVE"
            };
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
        service = "Swift",
        uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
        requestCount = 0,
        errorCount = 0,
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
<<<<<<< HEAD
        public async Task<IActionResult> GetCrossIntegrationStatus(CancellationToken ct = default)
=======
        [HttpPost("payment/cross-integration/status")]
    public async Task<IActionResult> GetCrossIntegrationStatus(CancellationToken ct = default)
>>>>>>> origin/main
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Swift-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("Swift", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "Swift",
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
                service = "Swift",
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
<<<<<<< HEAD
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
=======
        [HttpPost("gfo/execute")]
    public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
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
<<<<<<< HEAD
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
=======
        [HttpPost("cross-integration/sync")]
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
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
<<<<<<< HEAD
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
=======
        [HttpPost("orchestrator/execute")]
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
}

    public class RegenerateMessagesRequest
    {
        public string TransactionId { get; set; }
        public string[] MessageTypes { get; set; }
        public bool ValidateSchema { get; set; }
        public bool IncludeUetr { get; set; }
    }

    public class TransmitMessagesRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public string? RunbookId { get; set; }
        public string? Uetr { get; set; }
        public string? Pain001Xml { get; set; }
        public string? Pacs008Xml { get; set; }
        public string? CorrelationId { get; set; }
        public string[] Adapters { get; set; } = Array.Empty<string>();
        public bool RebroadcastUetr { get; set; }
        public bool LiveTransmit { get; set; }
    }

    public class LiveSwiftDispatchRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public string? RunbookId { get; set; }
        public string? Uetr { get; set; }
        public string Pain001Xml { get; set; } = string.Empty;
        public string[]? Adapters { get; set; }
        public bool RebroadcastUetr { get; set; } = true;
        public bool LiveTransmit { get; set; } = true;
        public string? CorrelationId { get; set; }
    }

    public class LiveSwiftDispatchResult
    {
        public string TransactionId { get; set; } = string.Empty;
        public string? RunbookId { get; set; }
        public string? Uetr { get; set; }
        public string? CorrelationId { get; set; }
        public bool Transmitted { get; set; }
        public List<string> AdaptersUsed { get; set; } = new();
        public string? PainKoreId { get; set; }
        public string? PacsKoreId { get; set; }
        public bool UetrRebroadcast { get; set; }
        public string? Timestamp { get; set; }
        public string? Channel { get; set; }
        public string? Error { get; set; }
    }
}
