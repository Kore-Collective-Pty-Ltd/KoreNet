using CoreBanking.Connectors.Module.Abstractions;
using CoreBanking.Connectors.Module.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace CoreBanking.Connectors.Module.Controllers;

[ApiController]
[Route("api/v1/connectors")]
[Authorize]
public class ConnectorController : ControllerBase
{
    private readonly IConnectorRegistryService _registry;

    public ConnectorController(IConnectorRegistryService registry)
    {
        _registry = registry;
    }

    [HttpGet("health")]
    public async Task<IActionResult> CheckAllHealth(CancellationToken ct)
    {
        var results = await _registry.CheckAllHealthAsync(ct);
        var allHealthy = results.All(r => r.Value.IsHealthy);
        return allHealthy ? Ok(results) : StatusCode(503, results);
    }

    [HttpGet]
    public IActionResult ListConnectors()
    {
        var connectors = _registry.GetAllConnectors()
            .Select(c => new { c.ConnectorId, c.SystemName, c.Version });
        return Ok(connectors);
    }

    [HttpGet("{connectorId}/health")]
    public async Task<IActionResult> CheckHealth(string connectorId, CancellationToken ct)
    {
        var connector = _registry.GetConnector(connectorId);
        if (connector == null) return NotFound($"Connector '{connectorId}' not found");
        var result = await connector.CheckHealthAsync(ct);
        return result.IsHealthy ? Ok(result) : StatusCode(503, result);
    }

    [HttpPost("{connectorId}/accounts/discover")]
    public async Task<IActionResult> DiscoverAccounts(
        string connectorId, [FromBody] AccountDiscoveryRequest request, CancellationToken ct)
    {
        var connector = _registry.GetConnector(connectorId);
        if (connector == null) return NotFound($"Connector '{connectorId}' not found");
        var result = await connector.DiscoverAccountsAsync(request, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    [HttpPost("{connectorId}/ledger/state")]
    public async Task<IActionResult> QueryLedgerState(
        string connectorId, [FromBody] LedgerStateRequest request, CancellationToken ct)
    {
        var connector = _registry.GetConnector(connectorId);
        if (connector == null) return NotFound($"Connector '{connectorId}' not found");
        var result = await connector.QueryLedgerStateAsync(request, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    [HttpPost("{connectorId}/transactions")]
    public async Task<IActionResult> RetrieveTransactions(
        string connectorId, [FromBody] TransactionRetrievalRequest request, CancellationToken ct)
    {
        var connector = _registry.GetConnector(connectorId);
        if (connector == null) return NotFound($"Connector '{connectorId}' not found");
        var result = await connector.RetrieveTransactionsAsync(request, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    [HttpPost("{connectorId}/posting/status")]
    public async Task<IActionResult> QueryPostingStatus(
        string connectorId, [FromBody] PostingStatusRequest request, CancellationToken ct)
    {
        var connector = _registry.GetConnector(connectorId);
        if (connector == null) return NotFound($"Connector '{connectorId}' not found");
        var result = await connector.QueryPostingStatusAsync(request, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    [HttpPost("{connectorId}/artifacts")]
    public async Task<IActionResult> RetrieveArtifacts(
        string connectorId, [FromBody] ArtifactRetrievalRequest request, CancellationToken ct)
    {
        var connector = _registry.GetConnector(connectorId);
        if (connector == null) return NotFound($"Connector '{connectorId}' not found");
        var result = await connector.RetrieveArtifactsAsync(request, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    [HttpPost("{connectorId}/posting/execute")]
    public async Task<IActionResult> ExecutePosting(
        string connectorId, [FromBody] PostingExecutionRequest request, CancellationToken ct)
    {
        var connector = _registry.GetConnector(connectorId);
        if (connector == null) return NotFound($"Connector '{connectorId}' not found");
        var result = await connector.ExecutePostingAsync(request, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    [HttpPost("{connectorId}/nostro")]
    public async Task<IActionResult> QueryNostro(
        string connectorId, [FromBody] NostroQueryRequest request, CancellationToken ct)
    {
        var connector = _registry.GetConnector(connectorId);
        if (connector == null) return NotFound($"Connector '{connectorId}' not found");
        var result = await connector.QueryNostroAsync(request, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }
}
