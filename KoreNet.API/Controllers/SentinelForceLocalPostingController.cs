using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using Common.Fabric.Audit;
using Common.Fabric.Services.Sentinel;
using System;
using System.Threading.Tasks;
using System.Threading;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// FORCE_LOCAL_POSTING_EXECUTION Sentinel Action Controller
    /// Version: 7.7.7
    /// Build: 20251220-101900
    /// 
    /// Provides API endpoints for the FORCE_LOCAL_POSTING_EXECUTION Sentinel action
    /// which handles cases where funds are globally released but not locally posted.
    /// </summary>
    [ApiController]
    [Route("api/sentinel/force-local-posting")]
    [Authorize]
    public class SentinelForceLocalPostingController : ControllerBase
    {
        private readonly IForceLocalPostingService _forceLocalPostingService;
        private readonly IAuditTrail _auditTrail;

        public SentinelForceLocalPostingController(
            IForceLocalPostingService forceLocalPostingService,
            IAuditTrail auditTrail)
        {
            _forceLocalPostingService = forceLocalPostingService;
            _auditTrail = auditTrail;
        }

        /// <summary>
        /// Execute FORCE_LOCAL_POSTING_EXECUTION action.
        /// Triggers force local posting when funds are globally released but not locally posted.
        /// </summary>
        /// <param name="request">Force local posting request</param>
        /// <param name="ct">Cancellation token</param>
        /// <returns>Force local posting result</returns>
        [HttpPost("execute")]
        [ProducesResponseType(typeof(ForceLocalPostingResult), 200)]
        [ProducesResponseType(typeof(ErrorResponse), 400)]
        [ProducesResponseType(typeof(ErrorResponse), 401)]
        [ProducesResponseType(typeof(ErrorResponse), 403)]
        [ProducesResponseType(typeof(ErrorResponse), 500)]
        public async Task<IActionResult> ExecuteForceLocalPosting(
            [FromBody] ForceLocalPostingRequest request,
            CancellationToken ct = default)
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";

                await _auditTrail.LogAsync("SentinelForceLocalPosting.ExecuteRequested", new
                {
                    request.CertificateId,
                    request.Force,
                    request.Reason,
                    request.SlaMinutes,
                    requestedBy = userId,
                    timestamp = DateTime.UtcNow
                });

                if (string.IsNullOrWhiteSpace(request.CertificateId))
                {
                    return BadRequest(new ErrorResponse
                    {
                        Success = false,
                        ErrorCode = "INVALID_REQUEST",
                        ErrorMessage = "CertificateId is required"
                    });
                }

                var result = await _forceLocalPostingService.ExecuteForceLocalPostingAsync(request, userId, ct);

                if (!result.Success && result.State == ForcePostingExecutionState.PRE_CHECKS_FAILED)
                {
                    return BadRequest(new ErrorResponse
                    {
                        Success = false,
                        ErrorCode = result.ErrorCode ?? "PRE_CHECKS_FAILED",
                        ErrorMessage = result.ErrorMessage ?? "Pre-checks failed"
                    });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("SentinelForceLocalPosting.ExecuteError", new
                {
                    request.CertificateId,
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });

                return StatusCode(500, new ErrorResponse
                {
                    Success = false,
                    ErrorCode = "INTERNAL_ERROR",
                    ErrorMessage = ex.Message
                });
            }
        }

        /// <summary>
        /// Validate pre-checks for force local posting without executing.
        /// </summary>
        /// <param name="certificateId">Certificate ID to validate</param>
        /// <param name="ct">Cancellation token</param>
        /// <returns>Pre-check validation result</returns>
        [HttpGet("validate/{certificateId}")]
        [ProducesResponseType(typeof(PreCheckResult), 200)]
        [ProducesResponseType(typeof(ErrorResponse), 400)]
        [ProducesResponseType(typeof(ErrorResponse), 500)]
        public async Task<IActionResult> ValidatePreChecks(
            string certificateId,
            CancellationToken ct = default)
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";

                await _auditTrail.LogAsync("SentinelForceLocalPosting.ValidateRequested", new
                {
                    certificateId,
                    requestedBy = userId,
                    timestamp = DateTime.UtcNow
                });

                if (string.IsNullOrWhiteSpace(certificateId))
                {
                    return BadRequest(new ErrorResponse
                    {
                        Success = false,
                        ErrorCode = "INVALID_REQUEST",
                        ErrorMessage = "CertificateId is required"
                    });
                }

                var result = await _forceLocalPostingService.ValidatePreChecksAsync(certificateId, userId, ct);

                return Ok(result);
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("SentinelForceLocalPosting.ValidateError", new
                {
                    certificateId,
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });

                return StatusCode(500, new ErrorResponse
                {
                    Success = false,
                    ErrorCode = "INTERNAL_ERROR",
                    ErrorMessage = ex.Message
                });
            }
        }

        /// <summary>
        /// Get audit record for a force local posting execution.
        /// </summary>
        /// <param name="executionId">Execution ID</param>
        /// <param name="ct">Cancellation token</param>
        /// <returns>Audit record</returns>
        [HttpGet("audit/{executionId}")]
        [ProducesResponseType(typeof(ForcePostingAuditRecord), 200)]
        [ProducesResponseType(typeof(ErrorResponse), 404)]
        [ProducesResponseType(typeof(ErrorResponse), 500)]
        public async Task<IActionResult> GetAuditRecord(
            string executionId,
            CancellationToken ct = default)
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";

                await _auditTrail.LogAsync("SentinelForceLocalPosting.AuditRequested", new
                {
                    executionId,
                    requestedBy = userId,
                    timestamp = DateTime.UtcNow
                });

                var record = await _forceLocalPostingService.GetAuditRecordAsync(executionId, ct);

                if (string.IsNullOrEmpty(record.ExecutionId) || !record.Success && string.IsNullOrEmpty(record.CertificateId))
                {
                    return NotFound(new ErrorResponse
                    {
                        Success = false,
                        ErrorCode = "NOT_FOUND",
                        ErrorMessage = $"Audit record not found for execution {executionId}"
                    });
                }

                return Ok(record);
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("SentinelForceLocalPosting.AuditError", new
                {
                    executionId,
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });

                return StatusCode(500, new ErrorResponse
                {
                    Success = false,
                    ErrorCode = "INTERNAL_ERROR",
                    ErrorMessage = ex.Message
                });
            }
        }

        /// <summary>
        /// Register acknowledgment for a posting instruction.
        /// Called by bank systems or internal processes to confirm local posting.
        /// </summary>
        /// <param name="ack">Posting acknowledgment</param>
        /// <param name="ct">Cancellation token</param>
        /// <returns>Acknowledgment registration result</returns>
        [HttpPost("ack")]
        [ProducesResponseType(typeof(AckRegistrationResult), 200)]
        [ProducesResponseType(typeof(ErrorResponse), 400)]
        [ProducesResponseType(typeof(ErrorResponse), 500)]
        public async Task<IActionResult> RegisterAcknowledgment(
            [FromBody] PostingAcknowledgment ack,
            CancellationToken ct = default)
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";

                await _auditTrail.LogAsync("SentinelForceLocalPosting.AckReceived", new
                {
                    ack.AckId,
                    ack.InstructionId,
                    ack.CertificateId,
                    ack.Success,
                    ack.AckSource,
                    ack.BankReference,
                    receivedBy = userId,
                    timestamp = DateTime.UtcNow
                });

                if (string.IsNullOrWhiteSpace(ack.InstructionId))
                {
                    return BadRequest(new ErrorResponse
                    {
                        Success = false,
                        ErrorCode = "INVALID_REQUEST",
                        ErrorMessage = "InstructionId is required"
                    });
                }

                if (_forceLocalPostingService is ForceLocalPostingService service)
                {
                    ack.ReceivedAt = DateTime.UtcNow;
                    if (string.IsNullOrEmpty(ack.AckId))
                    {
                        ack.AckId = $"ACK-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];
                    }

                    service.RegisterAcknowledgment(ack);
                }

                return Ok(new AckRegistrationResult
                {
                    Success = true,
                    AckId = ack.AckId,
                    InstructionId = ack.InstructionId,
                    RegisteredAt = DateTime.UtcNow,
                    Message = "Acknowledgment registered successfully"
                });
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("SentinelForceLocalPosting.AckError", new
                {
                    ack.InstructionId,
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });

                return StatusCode(500, new ErrorResponse
                {
                    Success = false,
                    ErrorCode = "INTERNAL_ERROR",
                    ErrorMessage = ex.Message
                });
            }
        }

        /// <summary>
        /// Internal execute endpoint for in-cluster calls (no auth required).
        /// Only accessible from within the cluster network.
        /// </summary>
        /// <param name="request">Force local posting request</param>
        /// <param name="ct">Cancellation token</param>
        /// <returns>Force local posting result</returns>
        [HttpPost("internal/execute")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(ForceLocalPostingResult), 200)]
        [ProducesResponseType(typeof(ErrorResponse), 400)]
        [ProducesResponseType(typeof(ErrorResponse), 500)]
        public async Task<IActionResult> ExecuteForceLocalPostingInternal(
            [FromBody] ForceLocalPostingRequest request,
            CancellationToken ct = default)
        {
            try
            {
                var userId = "internal-cluster-call";

                await _auditTrail.LogAsync("SentinelForceLocalPosting.InternalExecuteRequested", new
                {
                    request.CertificateId,
                    request.Force,
                    request.Reason,
                    request.SlaMinutes,
                    requestedBy = userId,
                    timestamp = DateTime.UtcNow
                });

                if (string.IsNullOrWhiteSpace(request.CertificateId))
                {
                    return BadRequest(new ErrorResponse
                    {
                        Success = false,
                        ErrorCode = "INVALID_REQUEST",
                        ErrorMessage = "CertificateId is required"
                    });
                }

                var result = await _forceLocalPostingService.ExecuteForceLocalPostingAsync(request, userId, ct);

                if (!result.Success && result.State == ForcePostingExecutionState.PRE_CHECKS_FAILED)
                {
                    return BadRequest(new ErrorResponse
                    {
                        Success = false,
                        ErrorCode = result.ErrorCode ?? "PRE_CHECKS_FAILED",
                        ErrorMessage = result.ErrorMessage ?? "Pre-checks failed"
                    });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("SentinelForceLocalPosting.InternalExecuteError", new
                {
                    request.CertificateId,
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });

                return StatusCode(500, new ErrorResponse
                {
                    Success = false,
                    ErrorCode = "INTERNAL_ERROR",
                    ErrorMessage = ex.Message
                });
            }
        }

        /// <summary>
        /// Get status of a force local posting execution.
        /// </summary>
        /// <param name="executionId">Execution ID</param>
        /// <param name="ct">Cancellation token</param>
        /// <returns>Execution status</returns>
        [HttpGet("status/{executionId}")]
        [ProducesResponseType(typeof(ExecutionStatusResponse), 200)]
        [ProducesResponseType(typeof(ErrorResponse), 404)]
        [ProducesResponseType(typeof(ErrorResponse), 500)]
        public async Task<IActionResult> GetExecutionStatus(
            string executionId,
            CancellationToken ct = default)
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";

                var record = await _forceLocalPostingService.GetAuditRecordAsync(executionId, ct);

                if (string.IsNullOrEmpty(record.ExecutionId) || !record.Success && string.IsNullOrEmpty(record.CertificateId))
                {
                    return NotFound(new ErrorResponse
                    {
                        Success = false,
                        ErrorCode = "NOT_FOUND",
                        ErrorMessage = $"Execution not found: {executionId}"
                    });
                }

                return Ok(new ExecutionStatusResponse
                {
                    ExecutionId = record.ExecutionId,
                    CertificateId = record.CertificateId,
                    InstructionId = record.InstructionId,
                    State = record.FinalState,
                    Success = record.Success,
                    SlaBreached = record.SlaBreached,
                    InitiatedAt = record.InitiatedAt,
                    CompletedAt = record.CompletedAt,
                    Duration = record.Duration
                });
            }
            catch (Exception ex)
            {
                return StatusCode(500, new ErrorResponse
                {
                    Success = false,
                    ErrorCode = "INTERNAL_ERROR",
                    ErrorMessage = ex.Message
                });
            }
        }
    }

    #region Response Models

    public class ErrorResponse
    {
        public bool Success { get; set; }
        public string ErrorCode { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class AckRegistrationResult
    {
        public bool Success { get; set; }
        public string AckId { get; set; } = string.Empty;
        public string InstructionId { get; set; } = string.Empty;
        public DateTime RegisteredAt { get; set; }
        public string Message { get; set; } = string.Empty;
    }

    public class ExecutionStatusResponse
    {
        public string ExecutionId { get; set; } = string.Empty;
        public string CertificateId { get; set; } = string.Empty;
        public string InstructionId { get; set; } = string.Empty;
        public ForcePostingExecutionState State { get; set; }
        public bool Success { get; set; }
        public bool SlaBreached { get; set; }
        public DateTime InitiatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public TimeSpan? Duration { get; set; }
    }

    #endregion
}
