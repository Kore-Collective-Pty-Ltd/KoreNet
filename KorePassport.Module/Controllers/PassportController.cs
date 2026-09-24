using Microsoft.AspNetCore.Mvc;
using KorePassport.Module.Services;

namespace KorePassport.Module.Controllers;

[ApiController]
[Route("api/[controller]")]
public class PassportController : ControllerBase
{
    private readonly ILogger<PassportController> _logger;
    private readonly IKorePassportService _passportService;
    
    public PassportController(
        ILogger<PassportController> logger,
        IKorePassportService passportService)
    {
        _logger = logger;
        _passportService = passportService;
    }
    
    /// <summary>
    /// Create Passport.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("create")]
    public async Task<ActionResult<PassportCreationResult>> CreatePassport([FromBody] PassportRequest request)
    {
        _logger.LogInformation("Creating passport for entity");
        var result = await _passportService.CreatePassportAsync(request);
        
        if (!result.Success)
            return BadRequest(result);
        
        return Ok(result);
    }
    
    /// <summary>
    /// Validate Passport.
    /// </summary>
    /// <param name="passportId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("validate")]
    public async Task<ActionResult<PassportValidationResult>> ValidatePassport(
        [FromQuery] string passportId,
        [FromHeader(Name = "Authorization")] string authorization)
    {
        var jwtToken = authorization.Replace("Bearer ", "");
        _logger.LogInformation("Validating passport {PassportId}", passportId);
        
        var result = await _passportService.ValidatePassportAsync(passportId, jwtToken);
        
        if (!result.IsValid)
            return Unauthorized(result);
        
        return Ok(result);
    }
    
    /// <summary>
    /// Enrich Passport.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("enrich")]
    public async Task<ActionResult<PassportEnrichmentResult>> EnrichPassport(
        [FromHeader(Name = "Authorization")] string authorization)
    {
        var jwtToken = authorization.Replace("Bearer ", "");
        var headers = Request.Headers.ToDictionary(h => h.Key, h => h.Value.ToString());
        
        _logger.LogInformation("Enriching passport from headers");
        var result = await _passportService.EnrichPassportAsync(jwtToken, headers);
        
        if (!result.Success)
            return BadRequest(result);
        
        return Ok(result);
    }
}
