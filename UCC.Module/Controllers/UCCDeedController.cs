using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using UCC.Module.Models;
using UCC.Module.Services;
using Common.Fabric.Audit;
using Common.Fabric.Logging;

namespace UCC.Module.Controllers;

[ApiController]
[Route("api/v1/deeds")]
[Authorize]
public class UCCDeedController : ControllerBase
{
    private readonly ILogger<UCCDeedController> _logger;
    private readonly IUCCDeedService _deedService;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;

    public UCCDeedController(
        ILogger<UCCDeedController> logger,
        IUCCDeedService deedService,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger)
    {
        _logger = logger;
        _deedService = deedService;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
    }

    /// <summary>
    /// Get Recent Deeds.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("recent")]
    [Authorize(Policy = "InternalServiceOnly")] // Only KoreNet internal services may fetch deeds
    public async Task<ActionResult<List<UCCDeedOfAssignment>>> GetRecentDeeds([FromQuery] int minutes = 5)
    {
        try
        {
            var sentinelTrace = Request.Headers["x-sentinel-trace"].FirstOrDefault();
            await _structuredLogger.LogAsync("UCC.GetRecentDeeds", new 
            { 
                minutes, 
                sentinelTrace 
            }, LogLevel.Information);

            var deeds = await _deedService.GetRecentDeedsAsync(minutes);
            
            var response = deeds.Select(d => new
            {
                deedId = d.DeedId,
                uccFilingNumber = d.UccFilingNumber,
                debtorName = d.DebtorName,
                securedParty = d.SecuredParty,
                collateralDescription = d.CollateralDescription,
                assignmentAmount = d.AssignmentAmount,
                currency = d.Currency,
                assignmentDate = d.AssignmentDate.ToString("o"),
                expirationDate = d.ExpirationDate?.ToString("o"),
                jurisdiction = d.Jurisdiction,
                filingState = d.FilingState,
                validationStatus = d.ValidationStatus,
                metadata = d.Metadata,
                assigneeName = d.AssigneeName,
                assigneeContact = d.AssigneeContact,
                assigneeEmail = d.AssigneeEmail,
                assigneePhone = d.AssigneePhone,
                purpose = d.Purpose,
                beneficiary = d.Beneficiary,
                walletValueHex = d.WalletValueHex,
                walletIncludes = d.WalletIncludes,
                m1Value = d.M1Value,
                m0Value = d.M0Value,
                m00AssignedAmount = d.M00AssignedAmount
            }).ToList();

            return Ok(response);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching recent UCC deeds");
            return StatusCode(500, new { error = "Failed to fetch recent deeds" });
        }
    }

    /// <summary>
    /// Get All Deeds.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet]
    public async Task<ActionResult<List<UCCDeedOfAssignment>>> GetAllDeeds()
    {
        try
        {
            var deeds = await _deedService.GetAllDeedsAsync();
            return Ok(deeds);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching all UCC deeds");
            return StatusCode(500, new { error = "Failed to fetch deeds" });
        }
    }

    /// <summary>
    /// Get Deed By Id.
    /// </summary>
    /// <param name="deedId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("{deedId}")]
    public async Task<ActionResult<UCCDeedOfAssignment>> GetDeedById(string deedId)
    {
        try
        {
            var deed = await _deedService.GetDeedByIdAsync(deedId);
            if (deed == null)
            {
                return NotFound(new { error = $"Deed {deedId} not found" });
            }
            return Ok(deed);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching deed {DeedId}", deedId);
            return StatusCode(500, new { error = "Failed to fetch deed" });
        }
    }

    /// <summary>
    /// Get Deed By Filing Number.
    /// </summary>
    /// <param name="filingNumber">The filingNumber parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("filing/{filingNumber}")]
    public async Task<ActionResult<UCCDeedOfAssignment>> GetDeedByFilingNumber(string filingNumber)
    {
        try
        {
            var deed = await _deedService.GetDeedByFilingNumberAsync(filingNumber);
            if (deed == null)
            {
                return NotFound(new { error = $"Deed with filing number {filingNumber} not found" });
            }
            return Ok(deed);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching deed by filing number {FilingNumber}", filingNumber);
            return StatusCode(500, new { error = "Failed to fetch deed" });
        }
    }

    /// <summary>
    /// Register Deed.
    /// </summary>
    /// <param name="deed">The deed parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost]
    public async Task<ActionResult<UCCDeedOfAssignment>> RegisterDeed([FromBody] UCCDeedOfAssignment deed)
    {
        try
        {
            var sentinelTrace = Request.Headers["x-sentinel-trace"].FirstOrDefault();
            await _structuredLogger.LogAsync("UCC.RegisterDeed", new 
            { 
                deed.DeedId,
                deed.UccFilingNumber,
                deed.AssignmentAmount,
                deed.Currency,
                sentinelTrace 
            }, LogLevel.Information);

            var registeredDeed = await _deedService.RegisterDeedAsync(deed);
            
            await _auditTrail.LogAsync("UCC.DeedRegistered", new 
            { 
                registeredDeed.DeedId,
                registeredDeed.UccFilingNumber,
                registeredDeed.AssigneeName
            });

            return CreatedAtAction(nameof(GetDeedById), new { deedId = registeredDeed.DeedId }, registeredDeed);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error registering UCC deed");
            return StatusCode(500, new { error = "Failed to register deed" });
        }
    }

    /// <summary>
    /// Update Validation Status.
    /// </summary>
    /// <param name="deedId">The unique identifier.</param>
    /// <param name="update">The date value.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPut("{deedId}/validation")]
    [Authorize(Policy = "InternalServiceOnly")] // Only KoreNet internal services may update validation
    public async Task<ActionResult> UpdateValidationStatus(
        string deedId,
        [FromBody] ValidationStatusUpdate update)
    {
        try
        {
            var success = await _deedService.UpdateDeedValidationStatusAsync(
                deedId,
                update.ValidationStatus,
                update.FundsValidated,
                update.TreasuryVerified);

            if (!success)
            {
                return NotFound(new { error = $"Deed {deedId} not found" });
            }

            await _auditTrail.LogAsync("UCC.ValidationStatusUpdated", new 
            { 
                deedId,
                update.ValidationStatus,
                update.FundsValidated
            });

            return Ok(new { message = "Validation status updated successfully" });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error updating validation status for deed {DeedId}", deedId);
            return StatusCode(500, new { error = "Failed to update validation status" });
        }
    }

    /// <summary>
    /// Update Broadcast Status.
    /// </summary>
    /// <param name="deedId">The unique identifier.</param>
    /// <param name="update">The date value.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPut("{deedId}/broadcast")]
    [Authorize(Policy = "InternalServiceOnly")] // Only KoreNet internal services may update broadcast
    public async Task<ActionResult> UpdateBroadcastStatus(
        string deedId,
        [FromBody] BroadcastStatusUpdate update)
    {
        try
        {
            var success = await _deedService.UpdateDeedBroadcastStatusAsync(
                deedId,
                update.UllBroadcasted,
                update.LedgerRecorded);

            if (!success)
            {
                return NotFound(new { error = $"Deed {deedId} not found" });
            }

            await _auditTrail.LogAsync("UCC.BroadcastStatusUpdated", new 
            { 
                deedId,
                update.UllBroadcasted,
                update.LedgerRecorded
            });

            return Ok(new { message = "Broadcast status updated successfully" });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error updating broadcast status for deed {DeedId}", deedId);
            return StatusCode(500, new { error = "Failed to update broadcast status" });
        }
    }
}

public record ValidationStatusUpdate(string ValidationStatus, bool FundsValidated, bool TreasuryVerified);
public record BroadcastStatusUpdate(bool UllBroadcasted, bool LedgerRecorded);
