using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Services;
using Sentinel.Core.Models;
using System.Collections.Generic;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
public class BondController : ControllerBase
{
    private readonly ILogger<BondController> _logger;
    private readonly IBondCallService _bondService;
    private readonly IBondIssuanceService _bondIssuanceService;

    public BondController(ILogger<BondController> logger, IBondCallService bondService, IBondIssuanceService bondIssuanceService)
    {
        _logger = logger;
        _bondService = bondService;
        _bondIssuanceService = bondIssuanceService;
    }

    /// <summary>
    /// Force Bond Call.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("force-call")]
    public async Task<IActionResult> ForceBondCall([FromBody] BondCallRequest request)
    {
        try
        {
            var callId = await _bondService.ForceBondCall(request);
            return Ok(new { CallId = callId, Status = "Executed", BondId = request.BondId });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error forcing bond call");
            return StatusCode(500, new { error = "Bond call failed" });
        }
    }

    /// <summary>
    /// Get Active Bonds.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("active")]
    public async Task<IActionResult> GetActiveBonds()
    {
        try
        {
            var bonds = await _bondService.GetActiveBonds();
            return Ok(new { ActiveBonds = bonds, Count = bonds.Count });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving active bonds");
            return StatusCode(500, new { error = "Failed to retrieve bonds" });
        }
    }

    /// <summary>
    /// Validate Bond.
    /// </summary>
    /// <param name="bondId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("validate/{bondId}")]
    public async Task<IActionResult> ValidateBond(Guid bondId)
    {
        try
        {
            var isValid = await _bondService.ValidateBondCall(bondId);
            return Ok(new { BondId = bondId, IsValid = isValid });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating bond");
            return StatusCode(500, new { error = "Bond validation failed" });
        }
    }

    /// <summary>
    /// Issue Bond.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("issue-bond")]
    public async Task<IActionResult> IssueBond([FromBody] BondIssuanceRequest request)
    {
        try
        {
            _logger.LogInformation("Processing bond issuance: {BondType} for {Value}", request.BondType, request.Value);

            var bondId = await _bondService.IssueBond(request);
            
            return Ok(new
            {
                success = true,
                bondId = bondId,
                bondType = request.BondType,
                value = request.Value,
                maturityDate = request.MaturityDate,
                message = "Bond issued successfully with dual signature validation",
                issuedAt = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error issuing bond");
            return StatusCode(500, new { error = "Failed to issue bond" });
        }
    }

    /// <summary>
    /// Create Callable Bond.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("create-callable-bond")]
    public async Task<IActionResult> CreateCallableBond([FromBody] CallableBondRequest request)
    {
        try
        {
            _logger.LogInformation("Creating callable bond with insurance: {BondType} for {Value}", request.BondType, request.Value);

            var bondId = await _bondService.CreateCallableBond(request);
            
            return Ok(new
            {
                success = true,
                bondId = bondId,
                bondType = request.BondType,
                value = request.Value,
                autoInsurance = request.AutoInsurance,
                notarizedSurety = request.NotarizedSurety,
                custodianId = request.CustodianId,
                message = "Callable bond created with automatic insurance wrapper and notarized surety",
                createdAt = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error creating callable bond");
            return StatusCode(500, new { error = "Failed to create callable bond" });
        }
    }

    /// <summary>
    /// Create Sovereign Surety Bonds.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("create-sovereign-surety-bonds")]
    public async Task<IActionResult> CreateSovereignSuretyBonds()
    {
        try
        {
            var userId = User.Identity?.Name ?? "unknown";
            var bonds = new List<object>();
            
            var bond1Request = new CallableBondRequest
            {
                BondType = "sovereign_surety",
                Value = 60_000_000m,
                BeneficiaryId = Guid.Empty,
                GuarantorId = Guid.Empty,
                CustodianId = Guid.Empty,
                AutoInsurance = true,
                NotarizedSurety = true
            };
            var bond1Id = await _bondService.CreateCallableBond(bond1Request);
            bonds.Add(new { bondId = bond1Id, recipient = "Star Fresh Exports", amount = "60M ZAR", account = "63021459705" });
            
            var bond2Request = new CallableBondRequest
            {
                BondType = "sovereign_surety",
                Value = 60_000_000m,
                BeneficiaryId = Guid.Empty,
                GuarantorId = Guid.Empty, 
                CustodianId = Guid.Empty,
                AutoInsurance = true,
                NotarizedSurety = true
            };
            var bond2Id = await _bondService.CreateCallableBond(bond2Request);
            bonds.Add(new { bondId = bond2Id, recipient = "Awan Property", amount = "60M ZAR", account = "331436965" });
            
            var bond3Request = new CallableBondRequest
            {
                BondType = "sovereign_surety", 
                Value = 180_000_000m,
                BeneficiaryId = Guid.Empty,
                GuarantorId = Guid.Empty,
                CustodianId = Guid.Empty,
                AutoInsurance = true,
                NotarizedSurety = true
            };
            var bond3Id = await _bondService.CreateCallableBond(bond3Request);
            bonds.Add(new { bondId = bond3Id, recipient = "Lance Brogden", amount = "180M ZAR", account = "4001262282" });
            
            var bond4Request = new CallableBondRequest
            {
                BondType = "sovereign_surety",
                Value = 150_000_000m, 
                BeneficiaryId = Guid.Empty,
                GuarantorId = Guid.Empty,
                CustodianId = Guid.Empty,
                AutoInsurance = true,
                NotarizedSurety = true
            };
            var bond4Id = await _bondService.CreateCallableBond(bond4Request);
            bonds.Add(new { bondId = bond4Id, recipient = "Muzisat Pty Ltd", amount = "150M ZAR", account = "62653962889" });
            
            return Ok(new
            {
                success = true,
                message = "4 sovereign surety bonds created successfully with insurance wrapping",
                bonds = bonds,
                totalValue = "450M ZAR",
                sourceVault = "KCSA 500B EUR",
                createdBy = userId,
                createdAt = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error creating sovereign surety bonds");
            return StatusCode(500, new { error = "Failed to create sovereign surety bonds" });
        }
    }

    /// <summary>
    /// Execute Sovereign Bond Drawdowns.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("execute-sovereign-drawdowns")]
    public async Task<IActionResult> ExecuteSovereignBondDrawdowns()
    {
        try
        {
            var userId = User.Identity?.Name ?? "unknown";
            var withdrawalService = HttpContext.RequestServices.GetRequiredService<IVaultBankWithdrawalService>();
            
            var withdrawalIds = await withdrawalService.ExecuteSovereignBondDrawdowns();
            
            return Ok(new
            {
                success = true,
                message = "4 sovereign bond drawdowns executed successfully",
                withdrawalIds = withdrawalIds,
                totalAmount = "450M ZAR equivalent from KCSA 500B EUR vault",
                executedBy = userId,
                executedAt = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing sovereign bond drawdowns");
            return StatusCode(500, new { error = "Failed to execute bond drawdowns" });
        }
    }
}
