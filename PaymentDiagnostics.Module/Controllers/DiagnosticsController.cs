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

        var endpoints = new[]
        {
            (Name: "route_validation",       Url: _configuration["ULL_API_ENDPOINT"]      ?? Environment.GetEnvironmentVariable("ULL_API_ENDPOINT")      ?? "http://ull-service/health"),
            (Name: "balance_check",          Url: _configuration["VAULT_API_ENDPOINT"]    ?? Environment.GetEnvironmentVariable("VAULT_API_ENDPOINT")    ?? "http://vault-service/health"),
            (Name: "compliance_check",       Url: _configuration["LICK_SERVICE_ENDPOINT"] ?? Environment.GetEnvironmentVariable("LICK_SERVICE_ENDPOINT") ?? "http://lick-service/health"),
            (Name: "beneficiary_validation", Url: _configuration["FABRIC_GRPC_ENDPOINT"]  ?? Environment.GetEnvironmentVariable("FABRIC_GRPC_ENDPOINT")  ?? "http://fabric-service/health"),
        };

        using var http = _httpClientFactory.CreateClient();

        var probeTasks = endpoints.Select(async ep =>
        {
            try
            {
                var res = await http.GetAsync(ep.Url);
                return new { name = ep.Name, status = res.IsSuccessStatusCode ? "PASS" : "FAIL" };
            }
            catch
            {
                return new { name = ep.Name, status = "FAIL" };
            }
        }).ToArray();

        var checks = await Task.WhenAll(probeTasks);
        var overallResult = checks.All(c => c.status == "PASS") ? "PASS" : "FAIL";

        return Ok(new
        {
            paymentReference = request.PaymentReference,
            checkTime = DateTimeOffset.UtcNow,
            result = overallResult,
            checks
        });
    }
}

public record DiagnosticCheckRequest(string PaymentReference, string? Currency, decimal? Amount);
