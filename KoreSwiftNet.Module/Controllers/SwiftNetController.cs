using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreSwiftNet.Module.Services;

namespace KoreSwiftNet.Module.Controllers;

[ApiController]
[Route("api/[controller]")]
[Authorize]
public class SwiftNetController : ControllerBase
{
    private readonly ILogger<SwiftNetController> _logger;
    private readonly ISwiftNetGatewayService _swiftNetService;

    public SwiftNetController(
        ILogger<SwiftNetController> logger,
        ISwiftNetGatewayService swiftNetService)
    {
        _logger = logger;
        _swiftNetService = swiftNetService;
    }

    [HttpPost("payment")]
    [ProducesResponseType(typeof(SwiftNetResponse), 200)]
    [ProducesResponseType(400)]
    [ProducesResponseType(401)]
    public async Task<IActionResult> ProcessPayment([FromBody] SwiftNetPaymentRequest request)
    {
        _logger.LogInformation("Received SwiftNet payment request: {Amount} {Currency}", 
            request.Amount, request.Currency);

        var result = await _swiftNetService.ProcessPaymentAsync(request);

        if (result.Success)
            return Ok(result);
        else
            return BadRequest(result);
    }

    [HttpPost("pain001")]
    [Consumes("application/xml", "text/xml")]
    [ProducesResponseType(typeof(SwiftNetResponse), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> ProcessPain001([FromBody] string pain001Xml)
    {
        _logger.LogInformation("Received pain.001 message");

        var result = await _swiftNetService.ProcessPain001Async(pain001Xml);

        if (result.Success)
            return Ok(result);
        else
            return BadRequest(result);
    }

    [HttpPost("pacs008")]
    [AllowAnonymous] // Allow internal operations without authentication
    [Consumes("application/xml", "text/xml")]
    [ProducesResponseType(typeof(SwiftNetResponse), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> ProcessPacs008()
    {
        using var reader = new StreamReader(Request.Body);
        var pacs008Xml = await reader.ReadToEndAsync();
        
        _logger.LogInformation("Received pacs.008 message");

        var result = await _swiftNetService.ProcessPacs008Async(pacs008Xml);

        if (result.Success)
            return Ok(result);
        else
            return BadRequest(result);
    }

    [HttpPost("transform")]
    [Consumes("application/xml", "text/xml")]
    [Produces("application/xml")]
    [ProducesResponseType(typeof(string), 200)]
    public async Task<IActionResult> TransformPain001ToPacs008([FromBody] string pain001Xml)
    {
        _logger.LogInformation("Transforming pain.001 to pacs.008");

        var pacs008Xml = await _swiftNetService.TransformPain001ToPacs008Async(pain001Xml);

        return Content(pacs008Xml, "application/xml");
    }

    [HttpGet("validate-iban/{iban}")]
    [ProducesResponseType(typeof(bool), 200)]
    public async Task<IActionResult> ValidateIban(string iban)
    {
        var isValid = await _swiftNetService.ValidateIbanAsync(iban);
        return Ok(new { iban, isValid });
    }

    [HttpGet("trace/{uetr}")]
    [ProducesResponseType(typeof(object), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> TraceTransaction(string uetr)
    {
        _logger.LogInformation("Tracing transaction: {Uetr}", uetr);

        return Ok(new { uetr, status = "tracing_not_implemented" });
    }

    [HttpGet("health")]
    [AllowAnonymous]
    public IActionResult Health()
    {
        return Ok(new
        {
            status = "healthy",
            service = "KoreSwiftNet.Module",
            version = "77777.7.7",
            timestamp = DateTime.UtcNow
        });
    }
}
