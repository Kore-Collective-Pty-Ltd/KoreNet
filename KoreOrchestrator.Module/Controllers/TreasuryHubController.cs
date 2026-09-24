using KoreOrchestrator.Module.Models;
using KoreOrchestrator.Module.Services;

using MultiVaultTransferRequest = KoreOrchestrator.Module.Services.MultiVaultTransferRequest;
using EscrowSettlementRequest = KoreOrchestrator.Module.Services.EscrowSettlementRequest;
using TreasuryReportGenerationRequest = KoreOrchestrator.Module.Services.TreasuryReportGenerationRequest;
using TreasuryComplianceValidationRequest = KoreOrchestrator.Module.Services.TreasuryComplianceValidationRequest;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreOrchestrator.Module.Controllers;

[ApiController]
[Route("api/orchestrator/treasury-hub")]
[Authorize]
public class TreasuryHubController : ControllerBase
{
    private readonly ILogger<TreasuryHubController> _logger;
    private readonly ITreasuryHubOrchestrationService _treasuryHubService;

    public TreasuryHubController(
        ILogger<TreasuryHubController> logger,
        ITreasuryHubOrchestrationService treasuryHubService)
    {
        _logger = logger;
        _treasuryHubService = treasuryHubService;
    }

    /// <summary>
    /// Execute Treasury Operation.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <param name="cancellationToken">Authentication or session token.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("execute")]
    public async Task<ActionResult<TreasuryHubOrchestrationResponse>> ExecuteTreasuryOperation(
        [FromBody] TreasuryHubOrchestrationRequest request,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("Executing treasury hub operation {RequestId} for treasury {TreasuryId}",
            request.RequestId, request.TreasuryId);

        try
        {
            var response = await _treasuryHubService.ExecuteTreasuryOperationAsync(request, cancellationToken);
            return Ok(response);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Treasury hub operation failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Allocate Funds.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <param name="cancellationToken">Authentication or session token.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("allocate")]
    public async Task<ActionResult<TreasuryHubOrchestrationResponse>> AllocateFunds(
        [FromBody] TreasuryAllocationRequest request,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("Allocating {Amount} {Currency} from treasury {TreasuryId} to vault {DestinationVaultId}",
            request.Amount, request.Currency, request.TreasuryId, request.DestinationVaultId);

        try
        {
            var response = await _treasuryHubService.AllocateFundsWithOrchestrationAsync(request, cancellationToken);
            return Ok(response);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Treasury allocation failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Execute Multi Vault Transfer.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <param name="cancellationToken">Authentication or session token.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("multi-vault-transfer")]
    public async Task<ActionResult<TreasuryHubOrchestrationResponse>> ExecuteMultiVaultTransfer(
        [FromBody] MultiVaultTransferRequest request,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("Executing multi-vault transfer {RequestId} with {InstructionCount} instructions",
            request.RequestId, request.TransferInstructions.Length);

        try
        {
            var response = await _treasuryHubService.ExecuteMultiVaultTransferAsync(request, cancellationToken);
            return Ok(response);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Multi-vault transfer failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Manage Liquidity Pool.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <param name="cancellationToken">Authentication or session token.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("liquidity-pool")]
    public async Task<ActionResult<TreasuryHubOrchestrationResponse>> ManageLiquidityPool(
        [FromBody] LiquidityPoolManagementRequest request,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("Managing liquidity pool {PoolId}: {Operation} {Amount} {Currency}",
            request.PoolId, request.Operation, request.Amount, request.Currency);

        try
        {
            var response = await _treasuryHubService.ManageLiquidityPoolsAsync(request, cancellationToken);
            return Ok(response);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Liquidity pool management failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Execute Escrow Settlement.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <param name="cancellationToken">Authentication or session token.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("escrow-settlement")]
    public async Task<ActionResult<TreasuryHubOrchestrationResponse>> ExecuteEscrowSettlement(
        [FromBody] EscrowSettlementRequest request,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("Executing escrow settlement {RequestId} for escrow {EscrowId}",
            request.RequestId, request.EscrowId);

        try
        {
            var response = await _treasuryHubService.ExecuteEscrowSettlementAsync(request, cancellationToken);
            return Ok(response);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Escrow settlement failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Process Reserve Operation.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <param name="cancellationToken">Authentication or session token.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("reserve-operation")]
    public async Task<ActionResult<TreasuryHubOrchestrationResponse>> ProcessReserveOperation(
        [FromBody] ReserveOperationRequest request,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("Processing reserve operation {RequestId}: {Operation} for reserve type {ReserveType}",
            request.RequestId, request.Operation, request.ReserveType);

        try
        {
            var response = await _treasuryHubService.ProcessReserveOperationAsync(request, cancellationToken);
            return Ok(response);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Reserve operation failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Generate Treasury Report.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <param name="cancellationToken">Authentication or session token.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("generate-report")]
    public async Task<ActionResult<TreasuryHubOrchestrationResponse>> GenerateTreasuryReport(
        [FromBody] TreasuryReportGenerationRequest request,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("Generating treasury report {RequestId} for treasury {TreasuryId}, type: {ReportType}",
            request.RequestId, request.TreasuryId, request.ReportType);

        try
        {
            var response = await _treasuryHubService.GenerateComprehensiveTreasuryReportAsync(request, cancellationToken);
            return Ok(response);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Treasury report generation failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Validate Treasury Compliance.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <param name="cancellationToken">Authentication or session token.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("validate-compliance")]
    public async Task<ActionResult<TreasuryHubOrchestrationResponse>> ValidateTreasuryCompliance(
        [FromBody] TreasuryComplianceValidationRequest request,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("Validating treasury compliance {RequestId} for treasury {TreasuryId}",
            request.RequestId, request.TreasuryId);

        try
        {
            var response = await _treasuryHubService.ValidateTreasuryComplianceAsync(request, cancellationToken);
            return Ok(response);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Treasury compliance validation failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Sync With Master Vault.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <param name="cancellationToken">Authentication or session token.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("sync-master-vault")]
    public async Task<ActionResult<TreasuryHubOrchestrationResponse>> SyncWithMasterVault(
        [FromBody] TreasurySyncRequest request,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("Syncing treasury {TreasuryId} with master vault {MasterVaultId}",
            request.TreasuryId, request.MasterVaultId);

        try
        {
            var response = await _treasuryHubService.SyncTreasuryWithMasterVaultAsync(request, cancellationToken);
            return Ok(response);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Treasury sync with master vault failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Broadcast To ULL.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <param name="cancellationToken">Authentication or session token.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("broadcast-ull")]
    public async Task<ActionResult<TreasuryHubOrchestrationResponse>> BroadcastToULL(
        [FromBody] ULLBroadcastRequest request,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("Broadcasting treasury operation to ULL");

        try
        {
            var serviceRequest = new Services.ULLBroadcastRequest
            {
                OperationId = request.CorrelationId ?? Guid.NewGuid().ToString("N"),
                TreasuryId = "",
                CorrelationId = request.CorrelationId,
                EventType = request.EventType,
                EventData = request.EventData
            };
            var response = await _treasuryHubService.BroadcastTreasuryOperationToULLAsync(serviceRequest, cancellationToken);
            return Ok(response);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "ULL broadcast failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Get Aggregated Balance.
    /// </summary>
    /// <param name="treasuryId">The unique identifier.</param>
    /// <param name="cancellationToken">Authentication or session token.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("balance/{treasuryId}")]
    public async Task<ActionResult<TreasuryHubBalanceResponse>> GetAggregatedBalance(
        string treasuryId,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("Getting aggregated treasury balance for {TreasuryId}", treasuryId);

        try
        {
            var response = await _treasuryHubService.GetAggregatedTreasuryBalanceAsync(treasuryId, cancellationToken);
            return Ok(response);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to get aggregated treasury balance");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Get Treasury Hub Health.
    /// </summary>
    /// <param name="cancellationToken">Authentication or session token.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("health")]
    [AllowAnonymous]
    public async Task<ActionResult<TreasuryHubHealthResponse>> GetTreasuryHubHealth(CancellationToken cancellationToken)
    {
        try
        {
            var response = await _treasuryHubService.GetTreasuryHubHealthAsync(cancellationToken);
            return Ok(response);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to get treasury hub health");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Execute Treasury Operation Auto Approve.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <param name="cancellationToken">Authentication or session token.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("auto-approve/execute")]
    [AllowAnonymous]
    public async Task<ActionResult<TreasuryHubOrchestrationResponse>> ExecuteTreasuryOperationAutoApprove(
        [FromBody] TreasuryHubOrchestrationRequest request,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("Executing treasury hub operation with auto-approval {RequestId} for treasury {TreasuryId}",
            request.RequestId, request.TreasuryId);

        try
        {
            var autoApproveRequest = request with { AutoApprove = true };
            var response = await _treasuryHubService.ExecuteTreasuryOperationAsync(autoApproveRequest, cancellationToken);
            return Ok(response);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Treasury hub auto-approve operation failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Allocate Funds Auto Approve.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <param name="cancellationToken">Authentication or session token.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("auto-approve/allocate")]
    [AllowAnonymous]
    public async Task<ActionResult<TreasuryHubOrchestrationResponse>> AllocateFundsAutoApprove(
        [FromBody] TreasuryAllocationRequest request,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("Allocating with auto-approval {Amount} {Currency} from treasury {TreasuryId}",
            request.Amount, request.Currency, request.TreasuryId);

        try
        {
            var autoApproveRequest = request with { AutoApprove = true };
            var response = await _treasuryHubService.AllocateFundsWithOrchestrationAsync(autoApproveRequest, cancellationToken);
            return Ok(response);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Treasury allocation auto-approve failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Execute Multi Vault Transfer Auto Approve.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <param name="cancellationToken">Authentication or session token.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("auto-approve/multi-vault-transfer")]
    [AllowAnonymous]
    public async Task<ActionResult<TreasuryHubOrchestrationResponse>> ExecuteMultiVaultTransferAutoApprove(
        [FromBody] MultiVaultTransferRequest request,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("Executing multi-vault transfer with auto-approval {RequestId}",
            request.RequestId);

        try
        {
            var autoApproveRequest = request with { AutoApprove = true };
            var response = await _treasuryHubService.ExecuteMultiVaultTransferAsync(autoApproveRequest, cancellationToken);
            return Ok(response);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Multi-vault transfer auto-approve failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Execute Escrow Settlement Auto Approve.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <param name="cancellationToken">Authentication or session token.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("auto-approve/escrow-settlement")]
    [AllowAnonymous]
    public async Task<ActionResult<TreasuryHubOrchestrationResponse>> ExecuteEscrowSettlementAutoApprove(
        [FromBody] EscrowSettlementRequest request,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("Executing escrow settlement with auto-approval {RequestId} for escrow {EscrowId}",
            request.RequestId, request.EscrowId);

        try
        {
            var autoApproveRequest = request with { AutoApprove = true };
            var response = await _treasuryHubService.ExecuteEscrowSettlementAsync(autoApproveRequest, cancellationToken);
            return Ok(response);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Escrow settlement auto-approve failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Process Reserve Operation Auto Approve.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <param name="cancellationToken">Authentication or session token.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("auto-approve/reserve-operation")]
    [AllowAnonymous]
    public async Task<ActionResult<TreasuryHubOrchestrationResponse>> ProcessReserveOperationAutoApprove(
        [FromBody] ReserveOperationRequest request,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("Processing reserve operation with auto-approval {RequestId}: {Operation}",
            request.RequestId, request.Operation);

        try
        {
            var autoApproveRequest = request with { AutoApprove = true };
            var response = await _treasuryHubService.ProcessReserveOperationAsync(autoApproveRequest, cancellationToken);
            return Ok(response);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Reserve operation auto-approve failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Manage Liquidity Pool Auto Approve.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <param name="cancellationToken">Authentication or session token.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("auto-approve/liquidity-pool")]
    [AllowAnonymous]
    public async Task<ActionResult<TreasuryHubOrchestrationResponse>> ManageLiquidityPoolAutoApprove(
        [FromBody] LiquidityPoolManagementRequest request,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("Managing liquidity pool with auto-approval {PoolId}: {Operation}",
            request.PoolId, request.Operation);

        try
        {
            var autoApproveRequest = request with { AutoApprove = true };
            var response = await _treasuryHubService.ManageLiquidityPoolsAsync(autoApproveRequest, cancellationToken);
            return Ok(response);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Liquidity pool auto-approve failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }
}
