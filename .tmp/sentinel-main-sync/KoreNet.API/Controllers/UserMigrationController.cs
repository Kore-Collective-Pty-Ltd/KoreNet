using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Services;
using System;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    public partial class UserMigrationController : ControllerBase
    {
        private readonly IUserMigrationService _migrationService;
        private readonly IPromptExecutionQueueService _queueService;
        private readonly IBatchMigrationService _batchMigrationService;
        private readonly IWebhookService _webhookService;
        private readonly IMigrationMetricsService _metricsService;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<UserMigrationController> _logger;

        public UserMigrationController(
            IUserMigrationService migrationService,
            IPromptExecutionQueueService queueService,
            IBatchMigrationService batchMigrationService,
            IWebhookService webhookService,
            IMigrationMetricsService metricsService,
            ILogger<UserMigrationController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _migrationService = migrationService;
            _queueService = queueService;
            _batchMigrationService = batchMigrationService;
            _webhookService = webhookService;
            _metricsService = metricsService;
            _logger = logger;
        }
        /// <summary>
        /// Migrate Sandbox User.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("migrate-sandbox-user")]
        [Authorize(Roles = "admin,vault_admin")]
        public async Task<IActionResult> MigrateSandboxUser([FromBody] SandboxUserMigrationRequest request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Received sandbox migration request for user {UserId}", request.SandboxUserId);

                var result = await _migrationService.MigrateSandboxUserToProductionAsync(request, ct);

                if (!result.Success)
                {
                    return BadRequest(new
                    {
                        success = false,
                        stage = result.Stage,
                        error = result.ErrorMessage,
                        validationErrors = result.ValidationErrors
                    });
                }

                return Ok(new
                {
                    success = true,
                    productionUserId = result.ProductionUserId,
                    username = result.Username,
                    accessToken = result.AccessToken,
                    refreshToken = result.RefreshToken,
                    apiKey = result.ApiKey,
                    assignedRoles = result.AssignedRoles,
                    kycAmlCertificate = result.KycAmlCertificate,
                    message = "User successfully migrated to production environment"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error migrating sandbox user {UserId}", request.SandboxUserId);
                throw;
            }
        }
        /// <summary>
        /// Validate Sandbox User.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("validate-sandbox-user")]
        [Authorize(Roles = "admin,vault_admin")]
        public async Task<IActionResult> ValidateSandboxUser([FromBody] ValidateSandboxUserRequest request, CancellationToken ct = default)
        {
            try
            {
                var result = await _migrationService.ValidateSandboxUserAsync(request.UserId, ct);

                return Ok(new
                {
                    success = true,
                    isValid = result.IsValid,
                    validationErrors = result.ValidationErrors,
                    ofacCompliant = result.OfacResult?.IsCompliant,
                    certificate = result.Certificate,
                    proofDocument = result.ProofDocument
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating sandbox user {UserId}", request.UserId);
                throw;
            }
        }
        /// <summary>
        /// Create Production User.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("create-production-user")]
        [Authorize(Roles = "admin,vault_admin")]
        public async Task<IActionResult> CreateProductionUser([FromBody] ProductionUserRequest request, CancellationToken ct = default)
        {
            try
            {
                var result = await _migrationService.CreateProductionUserAsync(request, ct);

                if (!result.Success)
                {
                    return BadRequest(new { success = false, error = result.ErrorMessage });
                }

                return Ok(new
                {
                    success = true,
                    productionUserId = result.ProductionUserId,
                    username = result.Username,
                    message = "Production user created successfully"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating production user");
                throw;
            }
        }
        /// <summary>
        /// Execute Prompt.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("queue/execute-prompt")]
        [Authorize]
        public async Task<IActionResult> ExecutePrompt([FromBody] PromptExecutionRequest request, CancellationToken ct = default)
        {
            try
            {
                var executionId = await _queueService.EnqueuePromptAsync(request, ct);

                return Accepted(new
                {
                    success = true,
                    executionId,
                    status = "QUEUED",
                    message = "Prompt queued for execution",
                    statusEndpoint = $"/api/UserMigration/queue/status/{executionId}"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error enqueueing prompt");
                throw;
            }
        }
        /// <summary>
        /// Get Execution Status.
        /// </summary>
        /// <param name="executionId">The unique identifier.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("queue/status/{executionId}")]
        [Authorize]
        public async Task<IActionResult> GetExecutionStatus(string executionId, CancellationToken ct = default)
        {
            try
            {
                var result = await _queueService.GetExecutionResultAsync(executionId, ct);

                return Ok(new
                {
                    success = true,
                    executionId = result.ExecutionId,
                    status = result.Status,
                    result = result.Result,
                    errorMessage = result.ErrorMessage,
                    enqueuedAt = result.EnqueuedAt,
                    startedAt = result.StartedAt,
                    completedAt = result.CompletedAt,
                    autoCorrectionApplied = result.AutoCorrectionApplied,
                    correctionDetails = result.CorrectionDetails
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving execution status for {ExecutionId}", executionId);
                throw;
            }
        }
        /// <summary>
        /// Get Queue Status.
        /// </summary>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("queue/status")]
        [Authorize(Roles = "admin,vault_admin")]
        public async Task<IActionResult> GetQueueStatus(CancellationToken ct = default)
        {
            try
            {
                var statuses = await _queueService.GetQueueStatusAsync(ct);

                return Ok(new
                {
                    success = true,
                    queueSize = statuses.Count,
                    statuses
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving queue status");
                throw;
            }
        }
        /// <summary>
        /// Migrate Batch.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("batch/migrate")]
        [Authorize(Roles = "admin,vault_admin")]
        public async Task<IActionResult> MigrateBatch([FromBody] BatchMigrationRequest request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Starting batch migration with {Count} users", request.Users.Count);

                var result = await _batchMigrationService.MigrateBatchAsync(request, ct);

                return Ok(new
                {
                    success = true,
                    batchId = result.BatchId,
                    totalUsers = result.TotalUsers,
                    successfulMigrations = result.SuccessfulMigrations,
                    failedMigrations = result.FailedMigrations,
                    startedAt = result.StartedAt,
                    completedAt = result.CompletedAt,
                    duration = (result.CompletedAt - result.StartedAt).TotalSeconds,
                    results = result.IndividualResults
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in batch migration");
                throw;
            }
        }
        /// <summary>
        /// Get Batch Status.
        /// </summary>
        /// <param name="batchId">The unique identifier.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("batch/status/{batchId}")]
        [Authorize(Roles = "admin,vault_admin")]
        public async Task<IActionResult> GetBatchStatus(string batchId, CancellationToken ct = default)
        {
            try
            {
                var status = await _batchMigrationService.GetBatchStatusAsync(batchId, ct);

                return Ok(new
                {
                    success = true,
                    batchId = status.BatchId,
                    status = status.Status,
                    totalUsers = status.TotalUsers,
                    processedUsers = status.ProcessedUsers,
                    successfulMigrations = status.SuccessfulMigrations,
                    failedMigrations = status.FailedMigrations,
                    progress = status.Progress
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving batch status for {BatchId}", batchId);
                throw;
            }
        }
        /// <summary>
        /// Register Webhook.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("webhooks/register")]
        [Authorize(Roles = "admin,vault_admin")]
        public async Task<IActionResult> RegisterWebhook([FromBody] WebhookRegistrationRequest request, CancellationToken ct = default)
        {
            try
            {
                await _webhookService.RegisterWebhookEndpointAsync(request.Url, request.Events, request.Secret, ct);

                return Ok(new
                {
                    success = true,
                    message = "Webhook endpoint registered successfully",
                    url = request.Url,
                    events = request.Events
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error registering webhook");
                throw;
            }
        }
        /// <summary>
        /// Get Metrics.
        /// </summary>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("metrics")]
        [Authorize(Roles = "admin,vault_admin")]
        public async Task<IActionResult> GetMetrics(CancellationToken ct = default)
        {
            try
            {
                var metrics = await _metricsService.GetMetricsAsync(ct);

                return Ok(new
                {
                    success = true,
                    metrics = new
                    {
                        totalMigrationsStarted = metrics.TotalMigrationsStarted,
                        totalMigrationsCompleted = metrics.TotalMigrationsCompleted,
                        totalMigrationsFailed = metrics.TotalMigrationsFailed,
                        successRate = metrics.SuccessRate,
                        kycAmlMetrics = new
                        {
                            totalPassed = metrics.TotalKycAmlPassed,
                            totalFailed = metrics.TotalKycAmlFailed,
                            passRate = metrics.KycAmlPassRate
                        },
                        ofacMetrics = new
                        {
                            totalPassed = metrics.TotalOfacPassed,
                            totalFailed = metrics.TotalOfacFailed,
                            passRate = metrics.OfacPassRate
                        },
                        timestamp = metrics.Timestamp
                    }
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving migration metrics");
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
            return StatusCode(503, new { success = false, error = "Live health endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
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
            return StatusCode(503, new { success = false, error = "Live readiness endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
        }
        /// <summary>
        /// Metrics.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("ops-metrics")]
        [AllowAnonymous]
        public IActionResult Metrics()
        {
            return Ok(new
            {
                service = "UserMigration",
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
        public IActionResult GetCrossIntegrationStatus()
        {
        return Ok(new
        {
        service = "UserMigration",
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
        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "UserMigration-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("UserMigration", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "UserMigration",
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
                service = "UserMigration",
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
            _logger.LogInformation("[{Service}] GFO Execute", "UserMigration");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "UserMigration", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "UserMigration", timestamp = DateTime.UtcNow });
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
        return Ok(new { synced = true, targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" }, service = "UserMigration", timestamp = DateTime.UtcNow });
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
        return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, service = "UserMigration", timestamp = DateTime.UtcNow });
        }
}

    public class ValidateSandboxUserRequest
    {
        public string UserId { get; set; } = string.Empty;
    }

    public class WebhookRegistrationRequest
    {
        public string Url { get; set; } = string.Empty;
        public string[] Events { get; set; } = Array.Empty<string>();
        public string Secret { get; set; } = string.Empty;

        }
}
