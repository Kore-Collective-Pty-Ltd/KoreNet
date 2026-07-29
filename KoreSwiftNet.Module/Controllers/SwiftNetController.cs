<<<<<<< HEAD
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

    /// <summary>
    /// Process Payment.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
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

    /// <summary>
    /// Process Pain001.
    /// </summary>
    /// <param name="pain001Xml">The pain001Xml parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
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

    /// <summary>
    /// Endpoint: pacs008.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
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

    /// <summary>
    /// Transform Pain001To Pacs008.
    /// </summary>
    /// <param name="pain001Xml">The pain001Xml parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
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

    /// <summary>
    /// Validate Iban.
    /// </summary>
    /// <param name="iban">The iban parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("validate-iban/{iban}")]
    [ProducesResponseType(typeof(bool), 200)]
    public async Task<IActionResult> ValidateIban(string iban)
    {
        var isValid = await _swiftNetService.ValidateIbanAsync(iban);
        return Ok(new { iban, isValid });
    }

    /// <summary>
    /// Trace Transaction.
    /// </summary>
    /// <param name="uetr">The uetr parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("trace/{uetr}")]
    [ProducesResponseType(typeof(object), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> TraceTransaction(string uetr)
    {
        _logger.LogInformation("Tracing transaction: {Uetr}", uetr);

        try
        {
            var traceResult = await _swiftNetService.TraceTransactionAsync(uetr);
            if (traceResult == null)
                return NotFound(new { uetr, status = "not_found", message = $"No transaction found for UETR {uetr}" });

            return Ok(traceResult);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to trace transaction {Uetr}", uetr);
            return StatusCode(500, new { uetr, status = "error", message = "An internal error occurred while tracing the transaction." });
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
    [AllowAnonymous]
    public IActionResult Health()
    {
        return Ok(new
        {
            status = "healthy",
            service = "KoreSwiftNet.Module",
            version = "7.7.7",
            timestamp = DateTime.UtcNow
        });
    }

    /// <summary>
    /// Transmit a NON-VALUE-BEARING status-request / acknowledgment nudge (MT199 or
    /// ISO 20022 pacs.028) for a UETR whose confirmation is missing. Carries no funds
    /// instruction and NEVER fabricates a messageId. Fail-closed: only transmits when
    /// the dedicated SWIFT status-request outbound gate is armed, timestamped LICK
    /// authorization verifies, and the channel is configured; otherwise reports
    /// NOT_SENT or REJECTED. The value-bearing SWIFT live-outbound gate is independent.
    /// </summary>
    /// <param name="request">The status-request payload (sender/receiver BIC, UETR, messageType, LICK signature).</param>
    /// <response code="200">Transmitted (real messageId returned)</response>
    /// <response code="400">Not sent / rejected / not confirmed (fail-closed)</response>
    [HttpPost("status-request")]
    [AllowAnonymous]
    [ProducesResponseType(typeof(SwiftNetResponse), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> SendStatusRequest([FromBody] SwiftNetStatusRequest request)
    {
        _logger.LogInformation("Received SWIFT status-request nudge: {MessageType} UETR={Uetr}", request.MessageType, request.Uetr);

        var result = await _swiftNetService.SendStatusRequestAsync(request);

        if (result.Success)
            return Ok(result);
        else
            return BadRequest(result);
    }
}
=======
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

    /// <summary>
    /// Process Payment.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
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

    /// <summary>
    /// Process Pain001.
    /// </summary>
    /// <param name="pain001Xml">The pain001Xml parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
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

    /// <summary>
    /// Endpoint: pacs008.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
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

    /// <summary>
    /// Transform Pain001To Pacs008.
    /// </summary>
    /// <param name="pain001Xml">The pain001Xml parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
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

    /// <summary>
    /// Validate Iban.
    /// </summary>
    /// <param name="iban">The iban parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("validate-iban/{iban}")]
    [ProducesResponseType(typeof(bool), 200)]
    public async Task<IActionResult> ValidateIban(string iban)
    {
        var isValid = await _swiftNetService.ValidateIbanAsync(iban);
        return Ok(new { iban, isValid });
    }

    /// <summary>
    /// Trace Transaction.
    /// </summary>
    /// <param name="uetr">The uetr parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("trace/{uetr}")]
    [ProducesResponseType(typeof(object), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> TraceTransaction(string uetr)
    {
        _logger.LogInformation("Tracing transaction: {Uetr}", uetr);

        try
        {
            var traceResult = await _swiftNetService.TraceTransactionAsync(uetr);
            if (traceResult == null)
                return NotFound(new { uetr, status = "not_found", message = $"No transaction found for UETR {uetr}" });

            return Ok(traceResult);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to trace transaction {Uetr}", uetr);
            return StatusCode(500, new { uetr, status = "error", message = "An internal error occurred while tracing the transaction." });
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
    [AllowAnonymous]
    public IActionResult Health()
    {
        return Ok(new
        {
            status = "healthy",
            service = "KoreSwiftNet.Module",
            version = "7.7.7",
            timestamp = DateTime.UtcNow
        });
    }

    /// <summary>
    /// Transmit a NON-VALUE-BEARING status-request / acknowledgment nudge (MT199 or
    /// ISO 20022 pacs.028) for a UETR whose confirmation is missing. Carries no funds
    /// instruction and NEVER fabricates a messageId. Fail-closed: only transmits when
    /// SWIFT live outbound is armed and the channel is configured, otherwise reports
    /// NOT_SENT. Internal, LICK-signed (matching the pacs008 internal-op posture).
    /// </summary>
    /// <param name="request">The status-request payload (sender/receiver BIC, UETR, messageType, LICK signature).</param>
    /// <response code="200">Transmitted (real messageId returned)</response>
    /// <response code="400">Not sent / rejected / not confirmed (fail-closed)</response>
    [HttpPost("status-request")]
    [AllowAnonymous]
    [ProducesResponseType(typeof(SwiftNetResponse), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> SendStatusRequest([FromBody] SwiftNetStatusRequest request)
    {
        _logger.LogInformation("Received SWIFT status-request nudge: {MessageType} UETR={Uetr}", request.MessageType, request.Uetr);

        var result = await _swiftNetService.SendStatusRequestAsync(request);

        if (result.Success)
            return Ok(result);
        else
            return BadRequest(result);
    }
}
>>>>>>> origin/main
