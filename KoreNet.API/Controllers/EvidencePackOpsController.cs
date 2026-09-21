using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

/// <summary>
/// Evidence pack operations \x97 forwards to FastAPI live generators (payroll audit, deal finality, employment contracts).
/// </summary>
[ApiController]
[Route("api/v1/ops/evidence")]
public sealed class EvidencePackOpsController : ControllerBase
{
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IConfiguration _configuration;
    private readonly ILogger<EvidencePackOpsController> _logger;

    public EvidencePackOpsController(
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration,
        ILogger<EvidencePackOpsController> logger)
    {
        _httpClientFactory = httpClientFactory;
        _configuration = configuration;
        _logger = logger;
    }

    private string FastApiUpstream =>
        (_configuration["KoreNet:FastApiUpstream"]
         ?? Environment.GetEnvironmentVariable("KORENET_FASTAPI_UPSTREAM")
         ?? "http://korenet-infrastructure-fastapi.default.svc.cluster.local:8000").TrimEnd('/');

    private string CorrelationId =>
        Request.Headers["X-Correlation-ID"].FirstOrDefault()
        ?? Request.Headers["X-Correlation-Id"].FirstOrDefault()
        ?? Guid.NewGuid().ToString();

    [HttpGet("health")]
    [AllowAnonymous]
    public Task<IActionResult> Health(CancellationToken ct) =>
        ForwardAsync(HttpMethod.Get, "/api/v1/ops/evidence/health", null, ct);

    [HttpPost("payroll-audit-pack/generate")]
    [Authorize]
    public Task<IActionResult> GeneratePayrollAuditPack(
        [FromBody] JsonElement? body,
        CancellationToken ct) =>
        ForwardAsync(HttpMethod.Post, "/api/v1/ops/evidence/payroll-audit-pack/generate", body, ct);

    [HttpPost("deal-finality-pack/generate")]
    [Authorize]
    public Task<IActionResult> GenerateDealFinalityPack(
        [FromBody] JsonElement? body,
        CancellationToken ct) =>
        ForwardAsync(HttpMethod.Post, "/api/v1/ops/evidence/deal-finality-pack/generate", body, ct);

    [HttpPost("employment-contracts/generate")]
    [Authorize]
    public Task<IActionResult> GenerateEmploymentContracts(
        [FromBody] JsonElement? body,
        CancellationToken ct) =>
        ForwardAsync(HttpMethod.Post, "/api/v1/ops/evidence/employment-contracts/generate", body, ct);

    [HttpGet("jobs/{jobId}")]
    [Authorize]
    public Task<IActionResult> GetJob(string jobId, CancellationToken ct) =>
        ForwardAsync(HttpMethod.Get, $"/api/v1/ops/evidence/jobs/{jobId}", null, ct);

    [HttpGet("status")]
    [Authorize]
    public Task<IActionResult> GetStatus(
        [FromQuery] string packType,
        [FromQuery] string outputDir,
        CancellationToken ct)
    {
        var path = $"/api/v1/ops/evidence/status?pack_type={Uri.EscapeDataString(packType)}&outputDir={Uri.EscapeDataString(outputDir)}";
        return ForwardAsync(HttpMethod.Get, path, null, ct);
    }

    private async Task<IActionResult> ForwardAsync(
        HttpMethod method,
        string pathAndQuery,
        JsonElement? body,
        CancellationToken ct)
    {
        var correlationId = CorrelationId;
        var client = _httpClientFactory.CreateClient("KoreNetInternal");
        client.Timeout = TimeSpan.FromHours(4);

        var request = new HttpRequestMessage(method, $"{FastApiUpstream}{pathAndQuery}");
        request.Headers.TryAddWithoutValidation("X-Correlation-ID", correlationId);

        if (body is not null)
        {
            var json = body.Value.GetRawText();
            request.Content = new StringContent(json, Encoding.UTF8, "application/json");
        }

        foreach (var header in Request.Headers)
        {
            if (string.Equals(header.Key, "Host", StringComparison.OrdinalIgnoreCase))
                continue;
            request.Headers.TryAddWithoutValidation(header.Key, header.Value.ToArray());
        }

        try
        {
            using var response = await client.SendAsync(request, HttpCompletionOption.ResponseHeadersRead, ct);
            var payload = await response.Content.ReadAsStringAsync(ct);
            Response.Headers["X-Correlation-ID"] = correlationId;
            return new ContentResult
            {
                StatusCode = (int)response.StatusCode,
                Content = payload,
                ContentType = response.Content.Headers.ContentType?.ToString() ?? "application/json",
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "{CorrelationId} evidence pack forward failed path={Path}", correlationId, pathAndQuery);
            return StatusCode(503, new
            {
                success = false,
                error = "evidence_pack_upstream_unavailable",
                correlationId,
                upstream = FastApiUpstream,
                path = pathAndQuery,
                detail = ex.GetType().Name,
            });
        }
    }
}
