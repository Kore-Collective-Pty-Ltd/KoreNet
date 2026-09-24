using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Models;
using Sentinel.Core.Services;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
public class SentinelOperatorController : ControllerBase
{
    private readonly ILogger<SentinelOperatorController> _logger;
    private readonly ISentinelOperatorPruningService _operatorPruningService;
    private readonly LICKValidationService _lickValidation;

    public SentinelOperatorController(
        ILogger<SentinelOperatorController> logger,
        ISentinelOperatorPruningService operatorPruningService,
        LICKValidationService lickValidation)
    {
        _logger = logger;
        _operatorPruningService = operatorPruningService;
        _lickValidation = lickValidation;
    }

    /// <summary>
    /// Get All Operators.
    /// </summary>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("operators")]
    public async Task<IActionResult> GetAllOperators(CancellationToken ct)
    {
        try
        {
            var operators = await _operatorPruningService.GetAllOperatorsAsync(ct);
            return Ok(new { Operators = operators, Count = operators.Count });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving all operators");
            return StatusCode(500, new { error = "Failed to retrieve operators" });
        }
    }

    /// <summary>
    /// Get Allowed Operators.
    /// </summary>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("operators/allowed")]
    public async Task<IActionResult> GetAllowedOperators(CancellationToken ct)
    {
        try
        {
            var operators = await _operatorPruningService.GetAllowedOperatorsAsync(ct);
            return Ok(new { AllowedOperators = operators, Count = operators.Count });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving allowed operators");
            return StatusCode(500, new { error = "Failed to retrieve allowed operators" });
        }
    }

    /// <summary>
    /// Get Operator By Kore Id.
    /// </summary>
    /// <param name="koreId">The unique identifier.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("operators/{koreId}")]
    public async Task<IActionResult> GetOperatorByKoreId(string koreId, CancellationToken ct)
    {
        try
        {
            var op = await _operatorPruningService.GetOperatorByKoreIdAsync(koreId, ct);
            if (op == null)
            {
                return NotFound(new { error = $"Operator with KoreId {koreId} not found" });
            }
            return Ok(op);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving operator {KoreId}", koreId);
            return StatusCode(500, new { error = "Failed to retrieve operator" });
        }
    }

    /// <summary>
    /// Create Operator.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("operators")]
    public async Task<IActionResult> CreateOperator([FromBody] CreateSentinelOperatorRequest request, CancellationToken ct)
    {
        try
        {
            var isValidSignature = await _lickValidation.ValidateSignatureAsync(request.Signature, request.CreatedBy);
            if (!isValidSignature)
            {
                return BadRequest(new { error = "Invalid LICK signature" });
            }

            var operatorEntity = new SentinelOperator
            {
                KoreId = request.KoreId,
                OperatorName = request.OperatorName,
                Email = request.Email,
                OperatorType = request.OperatorType,
                ServicePrincipalId = request.ServicePrincipalId,
                AppRegistrationId = request.AppRegistrationId,
                Roles = request.Roles,
                AssociatedKoreIdentities = request.AssociatedKoreIdentities
            };

            var created = await _operatorPruningService.CreateOperatorAsync(operatorEntity, ct);
            return Ok(new
            {
                OperatorId = created.Id,
                KoreId = created.KoreId,
                Status = created.Status.ToString(),
                Message = "Operator created. Requires CEO approval before activation."
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error creating operator");
            return StatusCode(500, new { error = "Operator creation failed" });
        }
    }

    /// <summary>
    /// Approve Operator.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("operators/approve")]
    public async Task<IActionResult> ApproveOperator([FromBody] SentinelOperatorApprovalRequest request, CancellationToken ct)
    {
        try
        {
            var isValidSignature = await _lickValidation.ValidateSignatureAsync(request.CeoSignature, Guid.Parse(request.CeoApproverKoreId.Split('/')[0].Substring(6)));
            if (!isValidSignature)
            {
                return BadRequest(new { error = "Invalid CEO LICK signature. CEO approval is required for new operators." });
            }

            var success = await _operatorPruningService.ApproveOperatorAsync(request, ct);
            if (!success)
            {
                return BadRequest(new { error = "Operator approval failed. Operator may not exist or is not in pending approval status." });
            }

            return Ok(new
            {
                Success = true,
                Message = "Operator approved by CEO and is now active."
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error approving operator {OperatorId}", request.OperatorId);
            return StatusCode(500, new { error = "Operator approval failed" });
        }
    }

    /// <summary>
    /// Disable Operator.
    /// </summary>
    /// <param name="operatorId">The unique identifier.</param>
    /// <param name="request">The request payload.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("operators/{operatorId}/disable")]
    public async Task<IActionResult> DisableOperator(Guid operatorId, [FromBody] DisableOperatorRequest request, CancellationToken ct)
    {
        try
        {
            var isValidSignature = await _lickValidation.ValidateSignatureAsync(request.Signature, request.DisabledBy);
            if (!isValidSignature)
            {
                return BadRequest(new { error = "Invalid LICK signature" });
            }

            var success = await _operatorPruningService.DisableOperatorAsync(operatorId, request.DisabledByName, request.Reason, ct);
            if (!success)
            {
                return NotFound(new { error = $"Operator {operatorId} not found" });
            }

            return Ok(new
            {
                Success = true,
                Message = "Operator disabled successfully."
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error disabling operator {OperatorId}", operatorId);
            return StatusCode(500, new { error = "Operator disable failed" });
        }
    }

    /// <summary>
    /// Prune Unauthorized Operators.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("prune")]
    public async Task<IActionResult> PruneUnauthorizedOperators([FromBody] SentinelOperatorPruneRequest request, CancellationToken ct)
    {
        try
        {
            _logger.LogInformation("Starting Sentinel operator pruning by {PerformedBy}", request.PerformedBy);

            var result = await _operatorPruningService.PruneUnauthorizedOperatorsAsync(request, ct);

            return Ok(new
            {
                Success = true,
                Result = result,
                Summary = new
                {
                    result.TotalOperatorsReviewed,
                    result.OperatorsDisabled,
                    result.ApiKeysRevoked,
                    result.AccessTokensRevoked,
                    result.KrptActionsReviewed,
                    result.AnomaliesDetected,
                    result.ExecutedAt,
                    result.ExecutedBy
                }
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error during operator pruning");
            return StatusCode(500, new { error = "Operator pruning failed" });
        }
    }

    /// <summary>
    /// Get Audit History.
    /// </summary>
    /// <param name="operatorId">The unique identifier.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("audit")]
    public async Task<IActionResult> GetAuditHistory([FromQuery] Guid? operatorId, CancellationToken ct)
    {
        try
        {
            var auditRecords = await _operatorPruningService.GetAuditHistoryAsync(operatorId, ct);
            return Ok(new { AuditRecords = auditRecords, Count = auditRecords.Count });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving audit history");
            return StatusCode(500, new { error = "Failed to retrieve audit history" });
        }
    }

    /// <summary>
    /// Review Krpt Actions For Operator.
    /// </summary>
    /// <param name="operatorId">The unique identifier.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("operators/{operatorId}/review-krpt")]
    public async Task<IActionResult> ReviewKrptActionsForOperator(Guid operatorId, CancellationToken ct)
    {
        try
        {
            var reviewRecords = await _operatorPruningService.ReviewKrptActionsForOperatorAsync(operatorId, ct);
            var anomalies = reviewRecords.Where(r => r.AnomalyDetected).ToList();

            return Ok(new
            {
                OperatorId = operatorId,
                TotalActionsReviewed = reviewRecords.Count,
                AnomaliesDetected = anomalies.Count,
                ReviewRecords = reviewRecords,
                AnomalyDetails = anomalies.Select(a => new { a.KrptActionId, a.KrptActionSummary, a.AnomalyDetails })
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error reviewing KRPT actions for operator {OperatorId}", operatorId);
            return StatusCode(500, new { error = "KRPT action review failed" });
        }
    }

    /// <summary>
    /// Mark Operator As Allowed.
    /// </summary>
    /// <param name="operatorId">The unique identifier.</param>
    /// <param name="request">The request payload.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("operators/{operatorId}/mark-allowed")]
    public async Task<IActionResult> MarkOperatorAsAllowed(Guid operatorId, [FromBody] MarkAllowedRequest request, CancellationToken ct)
    {
        try
        {
            var isValidSignature = await _lickValidation.ValidateSignatureAsync(request.Signature, request.ApprovedBy);
            if (!isValidSignature)
            {
                return BadRequest(new { error = "Invalid LICK signature" });
            }

            await _operatorPruningService.MarkOperatorAsAllowedAsync(operatorId, ct);
            return Ok(new
            {
                Success = true,
                Message = "Operator marked as allowed."
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error marking operator {OperatorId} as allowed", operatorId);
            return StatusCode(500, new { error = "Failed to mark operator as allowed" });
        }
    }
}

public class CreateSentinelOperatorRequest
{
    public string KoreId { get; set; } = string.Empty;
    public string OperatorName { get; set; } = string.Empty;
    public string Email { get; set; } = string.Empty;
    public SentinelOperatorType OperatorType { get; set; } = SentinelOperatorType.Human;
    public string ServicePrincipalId { get; set; } = string.Empty;
    public string AppRegistrationId { get; set; } = string.Empty;
    public List<string> Roles { get; set; } = new();
    public List<string> AssociatedKoreIdentities { get; set; } = new();
    public byte[] Signature { get; set; } = Array.Empty<byte>();
    public Guid CreatedBy { get; set; }
}

public class DisableOperatorRequest
{
    public string DisabledByName { get; set; } = string.Empty;
    public string Reason { get; set; } = string.Empty;
    public byte[] Signature { get; set; } = Array.Empty<byte>();
    public Guid DisabledBy { get; set; }
}

public class MarkAllowedRequest
{
    public byte[] Signature { get; set; } = Array.Empty<byte>();
    public Guid ApprovedBy { get; set; }
}
