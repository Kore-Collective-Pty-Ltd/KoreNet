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

    /// <summary>
    /// Check All Health.
    /// </summary>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("health")]
    public async Task<IActionResult> CheckAllHealth(CancellationToken ct)
    {
        var results = await _registry.CheckAllHealthAsync(ct);
        if (results.Count == 0)
        {
            return StatusCode(503, new { isHealthy = false, code = "NO_CONFIGURED_CONNECTORS" });
        }

        var allHealthy = results.All(r => r.Value.IsHealthy);
        return allHealthy ? Ok(results) : StatusCode(503, results);
    }

    /// <summary>
    /// List Connectors.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet]
    public IActionResult ListConnectors()
    {
        var connectors = _registry.GetAllConnectors()
            .Select(c => new { c.ConnectorId, c.SystemName, c.Version });
        return Ok(connectors);
    }

    /// <summary>
    /// Check Health.
    /// </summary>
    /// <param name="connectorId">The unique identifier.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("{connectorId}/health")]
    public async Task<IActionResult> CheckHealth(string connectorId, CancellationToken ct)
    {
        var connector = _registry.GetConnector(connectorId);
        if (connector == null) return NotFound($"Connector '{connectorId}' not found");
        var result = await connector.CheckHealthAsync(ct);
        return result.IsHealthy ? Ok(result) : StatusCode(503, result);
    }

    /// <summary>
    /// Discover Accounts.
    /// </summary>
    /// <param name="connectorId">The unique identifier.</param>
    /// <param name="request">The request payload.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("{connectorId}/accounts/discover")]
    public async Task<IActionResult> DiscoverAccounts(
        string connectorId, [FromBody] AccountDiscoveryRequest request, CancellationToken ct)
    {
        var connector = _registry.GetConnector(connectorId);
        if (connector == null) return NotFound($"Connector '{connectorId}' not found");
        var result = await connector.DiscoverAccountsAsync(request, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    /// <summary>
    /// Query Ledger State.
    /// </summary>
    /// <param name="connectorId">The unique identifier.</param>
    /// <param name="request">The request payload.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("{connectorId}/ledger/state")]
    public async Task<IActionResult> QueryLedgerState(
        string connectorId, [FromBody] LedgerStateRequest request, CancellationToken ct)
    {
        var connector = _registry.GetConnector(connectorId);
        if (connector == null) return NotFound($"Connector '{connectorId}' not found");
        var result = await connector.QueryLedgerStateAsync(request, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    /// <summary>
    /// Retrieve Transactions.
    /// </summary>
    /// <param name="connectorId">The unique identifier.</param>
    /// <param name="request">The request payload.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("{connectorId}/transactions")]
    public async Task<IActionResult> RetrieveTransactions(
        string connectorId, [FromBody] TransactionRetrievalRequest request, CancellationToken ct)
    {
        var connector = _registry.GetConnector(connectorId);
        if (connector == null) return NotFound($"Connector '{connectorId}' not found");
        var result = await connector.RetrieveTransactionsAsync(request, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    /// <summary>
    /// Query Posting Status.
    /// </summary>
    /// <param name="connectorId">The unique identifier.</param>
    /// <param name="request">The request payload.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("{connectorId}/posting/status")]
    public async Task<IActionResult> QueryPostingStatus(
        string connectorId, [FromBody] PostingStatusRequest request, CancellationToken ct)
    {
        var connector = _registry.GetConnector(connectorId);
        if (connector == null) return NotFound($"Connector '{connectorId}' not found");
        var result = await connector.QueryPostingStatusAsync(request, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    /// <summary>
    /// Retrieve Artifacts.
    /// </summary>
    /// <param name="connectorId">The unique identifier.</param>
    /// <param name="request">The request payload.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("{connectorId}/artifacts")]
    public async Task<IActionResult> RetrieveArtifacts(
        string connectorId, [FromBody] ArtifactRetrievalRequest request, CancellationToken ct)
    {
        var connector = _registry.GetConnector(connectorId);
        if (connector == null) return NotFound($"Connector '{connectorId}' not found");
        var result = await connector.RetrieveArtifactsAsync(request, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    /// <summary>
    /// Execute Posting.
    /// </summary>
    /// <param name="connectorId">The unique identifier.</param>
    /// <param name="request">The request payload.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("{connectorId}/posting/execute")]
    public async Task<IActionResult> ExecutePosting(
        string connectorId, [FromBody] PostingExecutionRequest request, CancellationToken ct)
    {
        var connector = _registry.GetConnector(connectorId);
        if (connector == null) return NotFound($"Connector '{connectorId}' not found");
        var result = await connector.ExecutePostingAsync(request, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    /// <summary>
    /// Query Nostro.
    /// </summary>
    /// <param name="connectorId">The unique identifier.</param>
    /// <param name="request">The request payload.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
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
