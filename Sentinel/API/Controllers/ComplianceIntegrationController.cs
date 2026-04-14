using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Services.Compliance;
using Sentinel.Core.Models;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/v1/compliance/integration")]
public class ComplianceIntegrationController : ControllerBase
{
    private readonly IComplianceIntegrationService _complianceIntegration;
    private readonly ILogger<ComplianceIntegrationController> _logger;

    public ComplianceIntegrationController(
        IComplianceIntegrationService complianceIntegration,
        ILogger<ComplianceIntegrationController> logger)
    {
        _complianceIntegration = complianceIntegration;
        _logger = logger;
    }

    /// <summary>
    /// Screen Comply Advantage.
    /// </summary>
    /// <param name="transaction">The transaction parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("screen/comply-advantage")]
    public async Task<IActionResult> ScreenComplyAdvantage([FromBody] TransactionData transaction)
    {
        try
        {
            var result = await _complianceIntegration.ScreenWithComplyAdvantageAsync(transaction);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error screening with ComplyAdvantage");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Screen Refinitiv.
    /// </summary>
    /// <param name="transaction">The transaction parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("screen/refinitiv")]
    public async Task<IActionResult> ScreenRefinitiv([FromBody] TransactionData transaction)
    {
        try
        {
            var result = await _complianceIntegration.ScreenWithRefinitivAsync(transaction);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error screening with Refinitiv");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Screen Lexis Nexis.
    /// </summary>
    /// <param name="transaction">The transaction parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("screen/lexisnexis")]
    public async Task<IActionResult> ScreenLexisNexis([FromBody] TransactionData transaction)
    {
        try
        {
            var result = await _complianceIntegration.ScreenWithLexisNexisAsync(transaction);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error screening with LexisNexis");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Screen Accuity.
    /// </summary>
    /// <param name="transaction">The transaction parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("screen/accuity")]
    public async Task<IActionResult> ScreenAccuity([FromBody] TransactionData transaction)
    {
        try
        {
            var result = await _complianceIntegration.ScreenWithAccuityAsync(transaction);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error screening with Accuity");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Check Mi CA.
    /// </summary>
    /// <param name="transaction">The transaction parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("check/mica")]
    public async Task<IActionResult> CheckMiCA([FromBody] TransactionData transaction)
    {
        try
        {
            var result = await _complianceIntegration.CheckMiCAComplianceAsync(transaction);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error checking MiCA compliance");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Check Fin CEN.
    /// </summary>
    /// <param name="transaction">The transaction parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("check/fincen")]
    public async Task<IActionResult> CheckFinCEN([FromBody] TransactionData transaction)
    {
        try
        {
            var result = await _complianceIntegration.CheckFinCENComplianceAsync(transaction);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error checking FinCEN compliance");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Check POPIA.
    /// </summary>
    /// <param name="transaction">The transaction parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("check/popia")]
    public async Task<IActionResult> CheckPOPIA([FromBody] TransactionData transaction)
    {
        try
        {
            var result = await _complianceIntegration.CheckPOPIAComplianceAsync(transaction);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error checking POPIA compliance");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Check PDPA.
    /// </summary>
    /// <param name="transaction">The transaction parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("check/pdpa")]
    public async Task<IActionResult> CheckPDPA([FromBody] TransactionData transaction)
    {
        try
        {
            var result = await _complianceIntegration.CheckPDPAComplianceAsync(transaction);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error checking PDPA compliance");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Check OFAC.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("sanctions/ofac")]
    public async Task<IActionResult> CheckOFAC([FromBody] SanctionsCheckRequest request)
    {
        try
        {
            var result = await _complianceIntegration.CheckOFACSanctionsAsync(request.EntityName, request.Country);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error checking OFAC sanctions");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Screen PEP.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("pep/screen")]
    public async Task<IActionResult> ScreenPEP([FromBody] PEPScreenRequest request)
    {
        try
        {
            var result = await _complianceIntegration.ScreenPoliticallyExposedPersonAsync(request.PersonName, request.Country);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error screening PEP");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Validate Travel Rule.
    /// </summary>
    /// <param name="transaction">The transaction parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("travel-rule/validate")]
    public async Task<IActionResult> ValidateTravelRule([FromBody] TransactionData transaction)
    {
        try
        {
            var result = await _complianceIntegration.ValidateFATFTravelRuleAsync(transaction);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating travel rule");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// File SAR.
    /// </summary>
    /// <param name="sar">The sar parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("sar/file")]
    public async Task<IActionResult> FileSAR([FromBody] SuspiciousActivityReport sar)
    {
        try
        {
            var result = await _complianceIntegration.FileAutomatedSARAsync(sar);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error filing SAR");
            return StatusCode(500, new { error = ex.Message });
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
    public IActionResult Health()
    {
        return Ok(new { status = "healthy", service = "compliance-integration", timestamp = DateTime.UtcNow });
    }
}

public class SanctionsCheckRequest
{
    public string EntityName { get; set; } = string.Empty;
    public string Country { get; set; } = string.Empty;
}

public class PEPScreenRequest
{
    public string PersonName { get; set; } = string.Empty;
    public string Country { get; set; } = string.Empty;
}
