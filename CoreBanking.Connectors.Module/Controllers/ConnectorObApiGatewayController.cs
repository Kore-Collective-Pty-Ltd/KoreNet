using CoreBanking.Connectors.Module.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace CoreBanking.Connectors.Module.Controllers;

/// <summary>
/// Vendor-neutral OBAPI gateway surface expected by core-banking connector clients.
/// Base URL per connector: /api/v1/gateway/core-banking/{connectorId}
/// </summary>
[ApiController]
[AllowAnonymous]
[Route("api/v1/gateway/core-banking/{connectorId}")]
public class ConnectorObApiGatewayController : ControllerBase
{
    private readonly IConnectorObApiGatewayService _gateway;

    public ConnectorObApiGatewayController(IConnectorObApiGatewayService gateway)
    {
        _gateway = gateway;
    }

    [HttpGet("health")]
    public Task<IActionResult> Health(string connectorId, CancellationToken ct) =>
        ProxyGet(connectorId, "health", ct);

    [HttpGet("api/v1/accounts/discover")]
    public Task<IActionResult> DiscoverAccounts(string connectorId, CancellationToken ct) =>
        ProxyGet(connectorId, $"api/v1/accounts/discover{Request.QueryString}", ct);

    [HttpGet("api/v1/accounts/{accountId}/balance")]
    public Task<IActionResult> GetBalance(string connectorId, string accountId, CancellationToken ct) =>
        ProxyGet(connectorId, $"api/v1/accounts/{Uri.EscapeDataString(accountId)}/balance{Request.QueryString}", ct);

    [HttpGet("api/v1/accounts/{accountId}/transactions")]
    public Task<IActionResult> GetTransactions(string connectorId, string accountId, CancellationToken ct) =>
        ProxyGet(connectorId, $"api/v1/accounts/{Uri.EscapeDataString(accountId)}/transactions{Request.QueryString}", ct);

    [HttpGet("api/v1/transactions/{transactionId}/status")]
    public Task<IActionResult> GetPostingStatus(string connectorId, string transactionId, CancellationToken ct) =>
        ProxyGet(connectorId, $"api/v1/transactions/{Uri.EscapeDataString(transactionId)}/status{Request.QueryString}", ct);

    [HttpGet("api/v1/transactions/{transactionId}/artifacts")]
    public Task<IActionResult> GetArtifacts(string connectorId, string transactionId, CancellationToken ct) =>
        ProxyGet(connectorId, $"api/v1/transactions/{Uri.EscapeDataString(transactionId)}/artifacts{Request.QueryString}", ct);

    [HttpGet("api/v1/nostro/{nostroAccountId}")]
    public Task<IActionResult> GetNostro(string connectorId, string nostroAccountId, CancellationToken ct) =>
        ProxyGet(connectorId, $"api/v1/nostro/{Uri.EscapeDataString(nostroAccountId)}{Request.QueryString}", ct);

    [HttpPost("api/v1/postings/execute")]
    public async Task<IActionResult> ExecutePosting(string connectorId, CancellationToken ct)
    {
        using var reader = new StreamReader(Request.Body);
        var body = await reader.ReadToEndAsync(ct);
        var (status, payload, contentType) = await _gateway.ProxyPostAsync(
            connectorId, "api/v1/postings/execute", body, ct);
        return new ContentResult
        {
            StatusCode = (int)status,
            Content = payload,
            ContentType = contentType
        };
    }

    private async Task<IActionResult> ProxyGet(string connectorId, string relativePathAndQuery, CancellationToken ct)
    {
        var (status, payload, contentType) = await _gateway.ProxyGetAsync(connectorId, relativePathAndQuery, ct);
        return new ContentResult
        {
            StatusCode = (int)status,
            Content = payload,
            ContentType = contentType
        };
    }
}
