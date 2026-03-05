using System;
using System.Collections.Generic;
using System.Net.Mime;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using System.Security.Cryptography;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/global-release")]
    public class GlobalReleaseController : ControllerBase
    {
        private readonly IGlobalReleaseOrchestrator _orchestrator;
        private readonly ILogger<GlobalReleaseController> _logger;
        private readonly IAuditTrail _auditTrail;

        public GlobalReleaseController(
            IGlobalReleaseOrchestrator orchestrator,
            ILogger<GlobalReleaseController> logger,
            IAuditTrail auditTrail)
        {
            _orchestrator = orchestrator;
            _logger = logger;
            _auditTrail = auditTrail;
        }

        [HttpPost("execute")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<GlobalReleaseResult>> ExecuteGlobalRelease(
            [FromBody] GlobalReleaseApiRequest request,
            CancellationToken ct)
        {
            var operationId = $"GRL-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..32];
            _logger.LogInformation("GLOBAL_RELEASE: Starting operation {OperationId}", operationId);

            try
            {
                var serviceRequest = new GlobalReleaseRequest
                {
                    TargetVaultId = request.TargetVaultId ?? "VAULT-TREASURY-001",
                    BeneficiaryAccountId = request.BeneficiaryAccountId ?? "BENEFICIARY-001",
                    Amount = request.Amount,
                    Currency = request.Currency ?? "USD",
                    EscrowId = request.EscrowId,
                    ForceRelease = request.ForceRelease,
                    ForceEscrowRelease = request.ForceEscrowRelease,
                    BypassEscrowConditions = request.BypassEscrowConditions,
                    OverrideAuthAck = request.OverrideAuthAck,
                    RequestedBy = request.RequestedBy ?? "API_REQUEST"
                };

                var result = await _orchestrator.ExecuteGlobalReleaseAsync(serviceRequest, ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GLOBAL_RELEASE: Failed for {OperationId}", operationId);
                return StatusCode(500, new { error = ex.Message, operationId });
            }
        }

        [HttpPost("execute-auto")]
        [AllowAnonymous]
        public async Task<IActionResult> ExecuteGlobalReleaseAuto(CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("API: Executing auto-configured global release");
                var request = new GlobalReleaseRequest
                {
                    TargetVaultId = "VAULT-TREASURY-001",
                    BeneficiaryAccountId = "BENEFICIARY-001",
                    Amount = 0,
                    Currency = "USD",
                    ForceRelease = true,
                    ForceEscrowRelease = true,
                    BypassEscrowConditions = true,
                    OverrideAuthAck = true,
                    RequestedBy = "AutoScheduler"
                };
                var result = await _orchestrator.ExecuteGlobalReleaseAsync(request, ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "API: Failed to execute auto global release");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpPost("force-release")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<GlobalForceReleaseResult>> ExecuteGlobalForceRelease(
            [FromBody] ReleaseForceApiRequest request,
            CancellationToken ct)
        {
            var operationId = $"GFR-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..32];
            _logger.LogInformation("GLOBAL_FORCE_RELEASE: Starting operation {OperationId}", operationId);

            try
            {
                var serviceRequest = new GlobalForceReleaseRequest
                {
                    TargetVaultIds = request.TargetVaultIds ?? new List<string> { "VAULT-TREASURY-001" },
                    RequestedBy = request.RequestedBy ?? "API_REQUEST"
                };
                var result = await _orchestrator.ExecuteGlobalForceReleaseAsync(serviceRequest, ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GLOBAL_FORCE_RELEASE: Failed for {OperationId}", operationId);
                return StatusCode(500, new { error = ex.Message, operationId });
            }
        }

        [HttpPost("ledger-sync-merge")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<LedgerSyncMergeResult>> ExecuteLedgerSyncMerge(
            [FromBody] LedgerSyncMergeApiRequest request,
            CancellationToken ct)
        {
            var operationId = $"LSM-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..32];
            _logger.LogInformation("LEDGER_SYNC_MERGE: Starting operation {OperationId}", operationId);

            try
            {
                var serviceRequest = new LedgerSyncMergeRequest
                {
                    OperationId = operationId,
                    IncludeAllLedgers = request.IncludeAllLedgers,
                    MergeMode = request.MergeMode ?? "COMPREHENSIVE",
                    BroadcastAfterMerge = request.BroadcastAfterMerge,
                    AnchorToBlockchain = request.AnchorToBlockchain
                };
                var result = await _orchestrator.ExecuteLedgerSyncMergeAsync(serviceRequest, ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "LEDGER_SYNC_MERGE: Failed for {OperationId}", operationId);
                return StatusCode(500, new { error = ex.Message, operationId });
            }
        }

        [HttpPost("ull-broadcast-override")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<ULLBroadcastOverrideResult>> ExecuteULLBroadcastOverride(
            [FromBody] ULLBroadcastOverrideApiRequest request,
            CancellationToken ct)
        {
            var operationId = $"UBO-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..32];
            _logger.LogInformation("ULL_BROADCAST_OVERRIDE: Starting operation {OperationId}", operationId);

            try
            {
                var serviceRequest = new ULLBroadcastOverrideRequest
                {
                    OperationId = operationId,
                    BroadcastType = request.BroadcastType ?? "GLOBAL",
                    OverrideAuthAck = request.OverrideAuthAck,
                    Targets = request.Targets
                };
                var result = await _orchestrator.ExecuteULLBroadcastOverrideAsync(serviceRequest, ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "ULL_BROADCAST_OVERRIDE: Failed for {OperationId}", operationId);
                return StatusCode(500, new { error = ex.Message, operationId });
            }
        }

        [HttpPost("execute-all-lick-variants")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<ComprehensiveLickResult>> ExecuteAllLickVariants(
            [FromBody] LickVariantsApiRequest request,
            CancellationToken ct)
        {
            var operationId = $"LVE-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..32];
            _logger.LogInformation("LICK_VARIANTS_EXECUTION: Starting operation {OperationId}", operationId);

            try
            {
                var serviceRequest = new ComprehensiveLickRequest
                {
                    OperationId = operationId,
                    Payload = request.Payload ?? "{}",
                    SignerId = request.SignerId ?? "API_SIGNER",
                    EnableAllVariants = true,
                    IncludeOmniVision = true,
                    IncludeQuantum = true,
                    IncludeAudit = true,
                    IncludeGlobal = true
                };
                var result = await _orchestrator.ExecuteAllLickVariantsAsync(serviceRequest, ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "LICK_VARIANTS_EXECUTION: Failed for {OperationId}", operationId);
                return StatusCode(500, new { error = ex.Message, operationId });
            }
        }

        [HttpGet("health")]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public ActionResult<object> HealthCheck()
        {
            return Ok(new
            {
                service = "GlobalReleaseOrchestrator",
                version = "7.7.7",
                status = "healthy",
                timestamp = DateTime.UtcNow
            });
        }
    }

    public class GlobalReleaseApiRequest
    {
        public string? TargetVaultId { get; set; }
        public string? BeneficiaryAccountId { get; set; }
        public decimal Amount { get; set; }
        public string? Currency { get; set; }
        public string? EscrowId { get; set; }
        public bool ForceRelease { get; set; }
        public bool ForceEscrowRelease { get; set; }
        public bool BypassEscrowConditions { get; set; }
        public bool OverrideAuthAck { get; set; }
        public string? RequestedBy { get; set; }
    }

    public class ReleaseForceApiRequest
    {
        public List<string>? TargetVaultIds { get; set; }
        public string? RequestedBy { get; set; }
    }

    public class LedgerSyncMergeApiRequest
    {
        public bool IncludeAllLedgers { get; set; } = true;
        public string? MergeMode { get; set; }
        public bool BroadcastAfterMerge { get; set; } = true;
        public bool AnchorToBlockchain { get; set; } = true;
    }

    public class ULLBroadcastOverrideApiRequest
    {
        public string? BroadcastType { get; set; }
        public bool OverrideAuthAck { get; set; } = true;
        public List<string>? Targets { get; set; }
    }

    public class LickVariantsApiRequest
    {
        public string? Payload { get; set; }
        public string? SignerId { get; set; }

    }
}
