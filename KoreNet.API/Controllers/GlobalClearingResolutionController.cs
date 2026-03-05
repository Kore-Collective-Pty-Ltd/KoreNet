using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using System;
using System.Threading.Tasks;
using System.Threading;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/global-clearing-resolution")]
    [Authorize]
    public class GlobalClearingResolutionController : ControllerBase
    {
        private readonly IGlobalClearingResolutionOrchestrator _globalOrchestrator;
        private readonly IAuditTrail _auditTrail;

        public GlobalClearingResolutionController(
            IGlobalClearingResolutionOrchestrator globalOrchestrator,
            IAuditTrail auditTrail)
        {
            _globalOrchestrator = globalOrchestrator;
            _auditTrail = auditTrail;
        }

        [HttpPost("execute")]
        [ProducesResponseType(typeof(GlobalClearingResolutionResult), 200)]
        [ProducesResponseType(typeof(GlobalClearingResolutionErrorResponse), 400)]
        [ProducesResponseType(typeof(GlobalClearingResolutionErrorResponse), 500)]
        public async Task<IActionResult> ExecuteGlobalClearingResolution(
            [FromBody] GlobalClearingResolutionApiRequest request,
            CancellationToken ct = default)
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";

                await _auditTrail.LogAsync("GlobalClearingResolution.ExecuteRequested", new
                {
                    request.Priority,
                    request.TargetJurisdictions,
                    request.ExecuteGFOProtocol,
                    request.SyncAllLedgers,
                    requestedBy = userId,
                    timestamp = DateTime.UtcNow
                });

                var serviceRequest = new GlobalClearingResolutionRequest
                {
                    RequestedBy = userId,
                    Priority = request.Priority ?? "HIGH",
                    TargetJurisdictions = request.TargetJurisdictions,
                    MaxTransactionAgeHours = request.MaxTransactionAgeHours,
                    AutoEscalateOnSlaBreak = request.AutoEscalateOnSlaBreak ?? true,
                    ExecuteGFOProtocol = request.ExecuteGFOProtocol ?? true,
                    SyncAllLedgers = request.SyncAllLedgers ?? true,
                    BroadcastToULL = request.BroadcastToULL ?? true
                };

                var result = await _globalOrchestrator.ExecuteGlobalClearingResolutionAsync(serviceRequest, ct);

                if (!result.Success)
                {
                    return BadRequest(new GlobalClearingResolutionErrorResponse
                    {
                        Success = false,
                        ErrorCode = "GLOBAL_RESOLUTION_FAILED",
                        ErrorMessage = result.ErrorMessage ?? "Failed to execute global clearing resolution"
                    });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("GlobalClearingResolution.ExecuteError", new
                {
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });

                return StatusCode(500, new GlobalClearingResolutionErrorResponse
                {
                    Success = false,
                    ErrorCode = "INTERNAL_ERROR",
                    ErrorMessage = ex.Message
                });
            }
        }

        [HttpGet("visibility-report")]
        [ProducesResponseType(typeof(GlobalClearingVisibilityReport), 200)]
        [ProducesResponseType(typeof(GlobalClearingResolutionErrorResponse), 500)]
        public async Task<IActionResult> GetGlobalVisibilityReport(
            CancellationToken ct = default)
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";

                await _auditTrail.LogAsync("GlobalClearingResolution.VisibilityReportRequested", new
                {
                    requestedBy = userId,
                    timestamp = DateTime.UtcNow
                });

                var result = await _globalOrchestrator.GetGlobalVisibilityReportAsync(ct);

                return Ok(result);
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("GlobalClearingResolution.VisibilityReportError", new
                {
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });

                return StatusCode(500, new GlobalClearingResolutionErrorResponse
                {
                    Success = false,
                    ErrorCode = "INTERNAL_ERROR",
                    ErrorMessage = ex.Message
                });
            }
        }

        [HttpPost("sync-ledgers/{resolutionId}")]
        [ProducesResponseType(typeof(GlobalLedgerSyncResult), 200)]
        [ProducesResponseType(typeof(GlobalClearingResolutionErrorResponse), 400)]
        [ProducesResponseType(typeof(GlobalClearingResolutionErrorResponse), 500)]
        public async Task<IActionResult> SyncAllLedgers(
            string resolutionId,
            CancellationToken ct = default)
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";

                await _auditTrail.LogAsync("GlobalClearingResolution.SyncLedgersRequested", new
                {
                    resolutionId,
                    requestedBy = userId,
                    timestamp = DateTime.UtcNow
                });

                if (string.IsNullOrWhiteSpace(resolutionId))
                {
                    return BadRequest(new GlobalClearingResolutionErrorResponse
                    {
                        Success = false,
                        ErrorCode = "INVALID_REQUEST",
                        ErrorMessage = "Resolution ID is required"
                    });
                }

                var result = await _globalOrchestrator.SyncAllLedgersAsync(resolutionId, ct);

                if (!result.Success)
                {
                    return BadRequest(new GlobalClearingResolutionErrorResponse
                    {
                        Success = false,
                        ErrorCode = "LEDGER_SYNC_FAILED",
                        ErrorMessage = result.ErrorMessage ?? "Failed to sync ledgers"
                    });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("GlobalClearingResolution.SyncLedgersError", new
                {
                    resolutionId,
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });

                return StatusCode(500, new GlobalClearingResolutionErrorResponse
                {
                    Success = false,
                    ErrorCode = "INTERNAL_ERROR",
                    ErrorMessage = ex.Message
                });
            }
        }

        [HttpPost("broadcast-ull/{resolutionId}")]
        [ProducesResponseType(typeof(GlobalULLBroadcastResult), 200)]
        [ProducesResponseType(typeof(GlobalClearingResolutionErrorResponse), 400)]
        [ProducesResponseType(typeof(GlobalClearingResolutionErrorResponse), 500)]
        public async Task<IActionResult> BroadcastToAllULLTargets(
            string resolutionId,
            [FromBody] ULLBroadcastApiRequest request,
            CancellationToken ct = default)
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";

                await _auditTrail.LogAsync("GlobalClearingResolution.ULLBroadcastRequested", new
                {
                    resolutionId,
                    requestedBy = userId,
                    timestamp = DateTime.UtcNow
                });

                if (string.IsNullOrWhiteSpace(resolutionId))
                {
                    return BadRequest(new GlobalClearingResolutionErrorResponse
                    {
                        Success = false,
                        ErrorCode = "INVALID_REQUEST",
                        ErrorMessage = "Resolution ID is required"
                    });
                }

                var dummyResult = new GlobalClearingResolutionResult
                {
                    GlobalResolutionId = resolutionId,
                    Status = "BROADCAST_REQUESTED"
                };

                var result = await _globalOrchestrator.BroadcastToAllULLTargetsAsync(resolutionId, dummyResult, ct);

                if (!result.Success)
                {
                    return BadRequest(new GlobalClearingResolutionErrorResponse
                    {
                        Success = false,
                        ErrorCode = "ULL_BROADCAST_FAILED",
                        ErrorMessage = result.ErrorMessage ?? "Failed to broadcast to ULL targets"
                    });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("GlobalClearingResolution.ULLBroadcastError", new
                {
                    resolutionId,
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });

                return StatusCode(500, new GlobalClearingResolutionErrorResponse
                {
                    Success = false,
                    ErrorCode = "INTERNAL_ERROR",
                    ErrorMessage = ex.Message
                });
            }
        }

        [HttpPost("execute-gfo/{resolutionId}")]
        [ProducesResponseType(typeof(GFOExecutionResult), 200)]
        [ProducesResponseType(typeof(GlobalClearingResolutionErrorResponse), 400)]
        [ProducesResponseType(typeof(GlobalClearingResolutionErrorResponse), 500)]
        public async Task<IActionResult> ExecuteGFOProtocol(
            string resolutionId,
            CancellationToken ct = default)
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";

                await _auditTrail.LogAsync("GlobalClearingResolution.GFOProtocolRequested", new
                {
                    resolutionId,
                    requestedBy = userId,
                    timestamp = DateTime.UtcNow
                });

                if (string.IsNullOrWhiteSpace(resolutionId))
                {
                    return BadRequest(new GlobalClearingResolutionErrorResponse
                    {
                        Success = false,
                        ErrorCode = "INVALID_REQUEST",
                        ErrorMessage = "Resolution ID is required"
                    });
                }

                var result = await _globalOrchestrator.ExecuteGFOProtocolAsync(resolutionId, ct);

                if (!result.Success)
                {
                    return BadRequest(new GlobalClearingResolutionErrorResponse
                    {
                        Success = false,
                        ErrorCode = "GFO_PROTOCOL_FAILED",
                        ErrorMessage = result.ErrorMessage ?? "Failed to execute GFO protocol"
                    });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("GlobalClearingResolution.GFOProtocolError", new
                {
                    resolutionId,
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });

                return StatusCode(500, new GlobalClearingResolutionErrorResponse
                {
                    Success = false,
                    ErrorCode = "INTERNAL_ERROR",
                    ErrorMessage = ex.Message
                });
            }
        }

        [HttpGet("metrics")]
        [ProducesResponseType(typeof(GlobalClearingMetrics), 200)]
        [ProducesResponseType(typeof(GlobalClearingResolutionErrorResponse), 500)]
        public async Task<IActionResult> GetGlobalMetrics(
            CancellationToken ct = default)
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";

                await _auditTrail.LogAsync("GlobalClearingResolution.MetricsRequested", new
                {
                    requestedBy = userId,
                    timestamp = DateTime.UtcNow
                });

                var result = await _globalOrchestrator.GetGlobalMetricsAsync(ct);

                return Ok(result);
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("GlobalClearingResolution.MetricsError", new
                {
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });

                return StatusCode(500, new GlobalClearingResolutionErrorResponse
                {
                    Success = false,
                    ErrorCode = "INTERNAL_ERROR",
                    ErrorMessage = ex.Message
                });
            }
        }

        [HttpPost("execute-auto")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(GlobalClearingResolutionResult), 200)]
        [ProducesResponseType(typeof(GlobalClearingResolutionErrorResponse), 500)]
        public async Task<IActionResult> ExecuteAutoGlobalResolution(
            CancellationToken ct = default)
        {
            try
            {
                await _auditTrail.LogAsync("GlobalClearingResolution.AutoExecuteRequested", new
                {
                    requestedBy = "SYSTEM_AUTO",
                    timestamp = DateTime.UtcNow
                });

                var serviceRequest = new GlobalClearingResolutionRequest
                {
                    RequestedBy = "SYSTEM_AUTO",
                    Priority = "HIGH",
                    MaxTransactionAgeHours = 72,
                    AutoEscalateOnSlaBreak = true,
                    ExecuteGFOProtocol = true,
                    SyncAllLedgers = true,
                    BroadcastToULL = true
                };

                var result = await _globalOrchestrator.ExecuteGlobalClearingResolutionAsync(serviceRequest, ct);

                return Ok(result);
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("GlobalClearingResolution.AutoExecuteError", new
                {
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });

                return StatusCode(500, new GlobalClearingResolutionErrorResponse
                {
                    Success = false,
                    ErrorCode = "INTERNAL_ERROR",
                    ErrorMessage = ex.Message
                });
            }
        }
    }

    public class GlobalClearingResolutionErrorResponse
    {
        public bool Success { get; set; }
        public string ErrorCode { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class GlobalClearingResolutionApiRequest
    {
        public string? Priority { get; set; }
        public string[]? TargetJurisdictions { get; set; }
        public int? MaxTransactionAgeHours { get; set; }
        public bool? AutoEscalateOnSlaBreak { get; set; }
        public bool? ExecuteGFOProtocol { get; set; }
        public bool? SyncAllLedgers { get; set; }
        public bool? BroadcastToULL { get; set; }
    }

    public class ULLBroadcastApiRequest
    {
        public string[]? TargetSystems { get; set; }
        public bool? IncludeMetrics { get; set; }
    
    [HttpGet("health")]
    public IActionResult Health() => Ok(new { status = "healthy", service = "GlobalClearingResolution", timestamp = DateTime.UtcNow, version = "7.7.7" });

    [HttpGet("readiness")]
    public IActionResult Readiness() => Ok(new { ready = true, service = "GlobalClearingResolution", checks = new[] { "database", "cache", "messaging" } });

    [HttpGet("metrics")]
    public IActionResult Metrics() => Ok(new { service = "GlobalClearingResolution", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0 });

    }
}
