using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Services;
using System;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    public class UserMigrationController : ControllerBase
    {
        private readonly IUserMigrationService _migrationService;
        private readonly IPromptExecutionQueueService _queueService;
        private readonly ILogger<UserMigrationController> _logger;

        public UserMigrationController(
            IUserMigrationService migrationService,
            IPromptExecutionQueueService queueService,
            ILogger<UserMigrationController> logger)
        {
            _migrationService = migrationService;
            _queueService = queueService;
            _logger = logger;
        }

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
                return StatusCode(500, new { success = false, error = ex.Message });
            }
        }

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
                return StatusCode(500, new { success = false, error = ex.Message });
            }
        }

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
                return StatusCode(500, new { success = false, error = ex.Message });
            }
        }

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
                return StatusCode(500, new { success = false, error = ex.Message });
            }
        }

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
                return StatusCode(500, new { success = false, error = ex.Message });
            }
        }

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
                return StatusCode(500, new { success = false, error = ex.Message });
            }
        }
    }

    public class ValidateSandboxUserRequest
    {
        public string UserId { get; set; } = string.Empty;
    }
}
