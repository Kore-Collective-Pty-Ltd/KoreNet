using MessagingRail.Adapters.Module.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace MessagingRail.Adapters.Module.Controllers;

/// <summary>
/// Vendor-neutral messaging rail gateway surface expected by rail adapter clients.
/// Base URL per rail: /api/v1/gateway/messaging-rail/{railKey}
/// </summary>
[ApiController]
[AllowAnonymous]
[Route("api/v1/gateway/messaging-rail/{railKey}")]
public class MessagingRailObApiGatewayController : ControllerBase
{
    private readonly IMessagingRailObApiGatewayService _gateway;

    public MessagingRailObApiGatewayController(IMessagingRailObApiGatewayService gateway)
    {
        _gateway = gateway;
    }

    [HttpGet("health")]
    public Task<IActionResult> Health(string railKey, CancellationToken ct) =>
        ProxyGet(railKey, "health", ct);

    [HttpGet("api/v1/messages")]
    public Task<IActionResult> QueryMessages(string railKey, CancellationToken ct) =>
        ProxyGet(railKey, $"api/v1/messages{Request.QueryString}", ct);

    [HttpGet("api/v1/messages/{messageId}/settlement")]
    public Task<IActionResult> GetSettlement(string railKey, string messageId, CancellationToken ct) =>
        ProxyGet(railKey, $"api/v1/messages/{Uri.EscapeDataString(messageId)}/settlement", ct);

    [HttpGet("api/v1/messages/{messageId}/artifacts")]
    public Task<IActionResult> GetArtifacts(string railKey, string messageId, CancellationToken ct) =>
        ProxyGet(railKey, $"api/v1/messages/{Uri.EscapeDataString(messageId)}/artifacts", ct);

    [HttpGet("api/v1/correlation/uetr/{uetr}")]
    public Task<IActionResult> CorrelateByUetr(string railKey, string uetr, CancellationToken ct) =>
        ProxyGet(railKey, $"api/v1/correlation/uetr/{Uri.EscapeDataString(uetr)}", ct);

    [HttpPost("api/v1/messages/ingest")]
    public async Task<IActionResult> IngestMessage(string railKey, CancellationToken ct)
    {
        using var reader = new StreamReader(Request.Body);
        var body = await reader.ReadToEndAsync(ct);
        var (status, payload, contentType) = await _gateway.ProxyPostAsync(
            railKey, "api/v1/messages/ingest", body, ct);
        return new ContentResult
        {
            StatusCode = (int)status,
            Content = payload,
            ContentType = contentType
        };
    }

    private async Task<IActionResult> ProxyGet(string railKey, string relativePathAndQuery, CancellationToken ct)
    {
        var (status, payload, contentType) = await _gateway.ProxyGetAsync(railKey, relativePathAndQuery, ct);
        return new ContentResult
        {
            StatusCode = (int)status,
            Content = payload,
            ContentType = contentType
        };
    }
}
