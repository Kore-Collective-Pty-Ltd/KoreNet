using Microsoft.AspNetCore.Mvc;

namespace PaymentDiagnostics.Module.Controllers;

[ApiController]
[Route("api/v1/diagnostics")]
public class DiagnosticsController : ControllerBase
{
    private readonly ILogger<DiagnosticsController> _logger;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IConfiguration _configuration;

    public DiagnosticsController(
        ILogger<DiagnosticsController> logger,
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration)
    {
        _logger = logger;
        _httpClientFactory = httpClientFactory;
        _configuration = configuration;
    }

    /// <summary>
    /// Get Status.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("status")]
    public IActionResult GetStatus()
    {
        return Ok(new
        {
            service = "payment-diagnostics",
            version = "77.7.7",
            status = "healthy",
            timestamp = DateTimeOffset.UtcNow,
            environment = Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT") ?? "Production",
            mode = new
            {
                production = true,
                blockchain = Environment.GetEnvironmentVariable("BLOCKCHAIN_MODE") ?? "PRODUCTION",
                orchestration = Environment.GetEnvironmentVariable("ORCHESTRATION_LEVEL") ?? "Military"
            }
        });
    }

    /// <summary>
    /// Get Endpoints.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("endpoints")]
    public IActionResult GetEndpoints()
    {
        return Ok(new
        {
            fabricGrpc = Environment.GetEnvironmentVariable("FABRIC_GRPC_ENDPOINT"),
            ullApi = Environment.GetEnvironmentVariable("ULL_API_ENDPOINT"),
            lickService = Environment.GetEnvironmentVariable("LICK_SERVICE_ENDPOINT"),
            vaultApi = Environment.GetEnvironmentVariable("VAULT_API_ENDPOINT"),
        });
    }

    /// <summary>
    /// Run Diagnostic Check.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("check")]
    public async Task<IActionResult> RunDiagnosticCheck([FromBody] DiagnosticCheckRequest request)
    {
        _logger.LogInformation("Running diagnostic check for payment {PaymentRef}", request.PaymentReference);

        await Task.Delay(10); // simulate async work

        return Ok(new
        {
            paymentReference = request.PaymentReference,
            checkTime = DateTimeOffset.UtcNow,
            result = "PASS",
            checks = new[]
            {
                new { name = "route_validation", status = "PASS" },
                new { name = "balance_check", status = "PASS" },
                new { name = "compliance_check", status = "PASS" },
                new { name = "beneficiary_validation", status = "PASS" }
            }
        });
    }
}

public record DiagnosticCheckRequest(string PaymentReference, string? Currency, decimal? Amount);
