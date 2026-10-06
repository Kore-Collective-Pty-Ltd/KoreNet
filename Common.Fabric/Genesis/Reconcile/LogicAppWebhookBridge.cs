using System;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace Common.Fabric.Genesis.Reconcile
{
    /// <summary>
    /// Interface for webhook signature validation.
    /// </summary>
    public interface IWebhookSignatureValidator
    {
        bool ValidateSignature(string payload, string signature, string secret);
    }

    /// <summary>
    /// Logic App Webhook Bridge Controller.
    /// Provides HTTP endpoint for Logic App integration with Genesis Reconcile.
    /// </summary>
    [ApiController]
    [Route("api/genesis/reconcile")]
    public class LogicAppWebhookBridgeController : ControllerBase
    {
        private readonly ILogger<LogicAppWebhookBridgeController> _logger;
        private readonly ISentinelGenesisReconcileTrigger _triggerHandler;
        private readonly IWebhookSignatureValidator _signatureValidator;
        private readonly GenesisReconcileConfig _config;

        private static readonly JsonSerializerOptions JsonOptions = new()
        {
            PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
            PropertyNameCaseInsensitive = true,
            Converters = { new JsonStringEnumConverter(JsonNamingPolicy.CamelCase, allowIntegerValues: true) }
        };

        public LogicAppWebhookBridgeController(
            ILogger<LogicAppWebhookBridgeController> logger,
            ISentinelGenesisReconcileTrigger triggerHandler,
            IWebhookSignatureValidator signatureValidator,
            IOptions<GenesisReconcileConfig> config)
        {
            _logger = logger;
            _triggerHandler = triggerHandler;
            _signatureValidator = signatureValidator;
            _config = config.Value;
        }

        /// <summary>
        /// Webhook endpoint for Logic App integration.
        /// POST /api/genesis/reconcile/webhook
        /// </summary>
        [HttpPost("webhook")]
        [Consumes("application/json")]
        [Produces("application/json")]
        public async Task<IActionResult> HandleWebhook(CancellationToken ct)
        {
            _logger.LogInformation("Received Genesis Reconcile webhook request");

            try
            {
                using var reader = new StreamReader(Request.Body);
                var body = await reader.ReadToEndAsync(ct);

                var signature = Request.Headers["X-Webhook-Signature"].ToString();
                var webhookSecret = Environment.GetEnvironmentVariable("GENESIS_WEBHOOK_SECRET") ?? string.Empty;

                var payload = JsonSerializer.Deserialize<LogicAppWebhookPayload>(body, JsonOptions);
                if (payload == null)
                {
                    _logger.LogWarning("Failed to deserialize webhook payload");
                    return BadRequest(new { error = "Invalid payload", code = "INVALID_PAYLOAD" });
                }

                if (!string.IsNullOrEmpty(webhookSecret))
                {
                    if (string.IsNullOrEmpty(signature) || !_signatureValidator.ValidateSignature(body, signature, webhookSecret))
                    {
                        _logger.LogWarning("Invalid or missing webhook signature");
                        return Unauthorized(new { error = "Invalid signature", code = "INVALID_SIGNATURE" });
                    }
                }
                else if (payload.Request.Mode != GenesisReconcileMode.DRY_RUN)
                {
                    _logger.LogWarning("Rejecting unsigned non-DRY_RUN webhook — GENESIS_WEBHOOK_SECRET is not configured");
                    return Unauthorized(new { error = "Unsigned requests may only run DRY_RUN", code = "SIGNATURE_NOT_CONFIGURED" });
                }

                _logger.LogInformation(
                    "Processing webhook {WebhookId} for environment {Environment}, mode {Mode}",
                    payload.WebhookId, payload.Request.Environment, payload.Request.Mode);

                var result = await _triggerHandler.ProcessWebhookAsync(payload, ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        run_id = result.RunId,
                        phase = result.Phase.ToString(),
                        mode = result.Mode.ToString(),
                        audit_path = result.AuditPath,
                        ack_required = result.AckRequest != null,
                        ack_request = result.AckRequest != null ? new
                        {
                            required_phrase = result.AckRequest.RequiredAckPhrase,
                            expires_at = result.AckRequest.ExpiresAt,
                            total_actions = result.AckRequest.TotalActions,
                            completed_skipped = result.AckRequest.CompletedSkipped
                        } : null,
                        certificate = result.Certificate != null ? new
                        {
                            certificate_id = result.Certificate.CertificateId,
                            totals = result.Certificate.Totals,
                            duration_seconds = result.Certificate.Duration.TotalSeconds
                        } : null
                    });
                }
                else
                {
                    return StatusCode(500, new
                    {
                        success = false,
                        run_id = result.RunId,
                        error = result.ErrorMessage,
                        error_code = result.ErrorCode,
                        phase = result.Phase.ToString()
                    });
                }
            }
            catch (JsonException ex)
            {
                _logger.LogError(ex, "JSON parsing error in webhook");
                return BadRequest(new { error = "Invalid JSON payload", code = "JSON_PARSE_ERROR" });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing webhook");
                return StatusCode(500, new { error = ex.Message, code = "INTERNAL_ERROR" });
            }
        }

        /// <summary>
        /// Submit human acknowledgment for a pending run.
        /// POST /api/genesis/reconcile/ack
        /// </summary>
        [HttpPost("ack")]
        [Consumes("application/json")]
        [Produces("application/json")]
        public async Task<IActionResult> SubmitAck([FromBody] HumanAckResponse ackResponse, CancellationToken ct)
        {
            _logger.LogInformation(
                "Received ACK submission for run {RunId} from {AcknowledgedBy}",
                ackResponse.RunId, ackResponse.AcknowledgedBy);

            try
            {
                var result = await _triggerHandler.ContinueAfterAckAsync(ackResponse.RunId, ackResponse, ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        run_id = result.RunId,
                        phase = result.Phase.ToString(),
                        audit_path = result.AuditPath,
                        certificate = result.Certificate != null ? new
                        {
                            certificate_id = result.Certificate.CertificateId,
                            totals = result.Certificate.Totals,
                            duration_seconds = result.Certificate.Duration.TotalSeconds
                        } : null
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        run_id = result.RunId,
                        error = result.ErrorMessage,
                        error_code = result.ErrorCode,
                        phase = result.Phase.ToString()
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing ACK for run {RunId}", ackResponse.RunId);
                return StatusCode(500, new { error = ex.Message, code = "INTERNAL_ERROR" });
            }
        }

        /// <summary>
        /// Get status of a reconcile run.
        /// GET /api/genesis/reconcile/status/{runId}
        /// </summary>
        [HttpGet("status/{runId}")]
        [Produces("application/json")]
        public async Task<IActionResult> GetStatus(string runId, [FromServices] IGenesisReconcileAuditService auditService, CancellationToken ct)
        {
            _logger.LogInformation("Getting status for run {RunId}", runId);

            try
            {
                var header = await auditService.GetRunHeaderAsync(runId, ct);
                if (header == null)
                {
                    return NotFound(new { error = "Run not found", code = "RUN_NOT_FOUND" });
                }

                var plan = await auditService.GetReconcilePlanAsync(runId, ct);
                var certificate = await auditService.GetCompletionCertificateAsync(runId, ct);

                return Ok(new
                {
                    run_id = runId,
                    environment = header.Environment,
                    mode = header.Mode.ToString(),
                    scope = header.Scope.ToString(),
                    started_at = header.StartedAt,
                    initiated_by = header.InitiatedBy,
                    plan = plan != null ? new
                    {
                        total_transactions = plan.TotalTransactions,
                        completed_count = plan.CompletedCount,
                        action_count = plan.Actions.Count,
                        exception_count = plan.Exceptions.Count
                    } : null,
                    certificate = certificate != null ? new
                    {
                        certificate_id = certificate.CertificateId,
                        completed_at = certificate.CompletedAt,
                        duration_seconds = certificate.Duration.TotalSeconds,
                        totals = certificate.Totals,
                        human_ack_by = certificate.HumanAckBy
                    } : null,
                    is_completed = certificate != null
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting status for run {RunId}", runId);
                return StatusCode(500, new { error = ex.Message, code = "INTERNAL_ERROR" });
            }
        }

        /// <summary>
        /// Health check endpoint.
        /// GET /api/genesis/reconcile/health
        /// </summary>
        [HttpGet("health")]
        [Produces("application/json")]
        public IActionResult HealthCheck()
        {
            return Ok(new
            {
                status = "healthy",
                service = "genesis-reconcile-webhook-bridge",
                timestamp = DateTime.UtcNow,
                version = "1.0.0"
            });
        }
    }

    /// <summary>
    /// HMAC-SHA256 webhook signature validator.
    /// </summary>
    public class HmacWebhookSignatureValidator : IWebhookSignatureValidator
    {
        public bool ValidateSignature(string payload, string signature, string secret)
        {
            if (string.IsNullOrEmpty(payload) || string.IsNullOrEmpty(signature) || string.IsNullOrEmpty(secret))
            {
                return false;
            }

            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(secret));
            var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(payload));
            var expectedSignature = Convert.ToHexString(hash).ToLowerInvariant();

            var providedSignature = signature.StartsWith("sha256=", StringComparison.OrdinalIgnoreCase)
                ? signature[7..]
                : signature;

            return string.Equals(expectedSignature, providedSignature, StringComparison.OrdinalIgnoreCase);
        }
    }

    /// <summary>
    /// Sample payloads for Logic App integration.
    /// </summary>
    public static class LogicAppWebhookSamples
    {
        /// <summary>
        /// Sample DRY_RUN webhook payload.
        /// </summary>
        public static LogicAppWebhookPayload CreateDryRunSample()
        {
            return new LogicAppWebhookPayload
            {
                WebhookId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                // PRODUCTION ENFORCEMENT: Sample webhook secret - actual secret must be configured via GENESIS_WEBHOOK_SECRET env var
                WebhookSecret = Environment.GetEnvironmentVariable("GENESIS_WEBHOOK_SECRET") ?? "SAMPLE_SECRET_FOR_DOCUMENTATION_ONLY",
                Timestamp = DateTime.UtcNow,
                Request = new GenesisReconcileRequest
                {
                    Environment = "uat",
                    TargetScope = new TargetScope
                    {
                        Type = TargetScopeType.ALL
                    },
                    TimeWindow = new TimeWindow
                    {
                        Start = DateTime.UtcNow.AddDays(-7),
                        End = DateTime.UtcNow
                    },
                    MinAmount = 0,
                    CurrencyFilter = new System.Collections.Generic.List<string> { "ZAR", "USD", "EUR" },
                    Mode = GenesisReconcileMode.DRY_RUN,
                    RequireHumanAck = false,
                    NotifyOps = true,
                    OpsDestinations = new OpsDestinations
                    {
                        Emails = new System.Collections.Generic.List<string> { "acbops@korenet.cloud" },
                        TeamsChannel = "https://outlook.office.com/webhook/..."
                    },
                    MaxBatchSize = 250
                }
            };
        }

        /// <summary>
        /// Sample EXECUTE webhook payload.
        /// </summary>
        public static LogicAppWebhookPayload CreateExecuteSample()
        {
            var sample = CreateDryRunSample();
            sample.Request.Mode = GenesisReconcileMode.EXECUTE;
            sample.Request.RequireHumanAck = true;
            sample.Request.Environment = "prod";
            return sample;
        }

        /// <summary>
        /// Get sample payloads as JSON strings.
        /// </summary>
        public static (string DryRunJson, string ExecuteJson) GetSampleJsonPayloads()
        {
            var options = new JsonSerializerOptions
            {
                WriteIndented = true,
                PropertyNamingPolicy = JsonNamingPolicy.CamelCase
            };

            var dryRunJson = JsonSerializer.Serialize(CreateDryRunSample(), options);
            var executeJson = JsonSerializer.Serialize(CreateExecuteSample(), options);

            return (dryRunJson, executeJson);
        }
    }
}
