using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Services;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
public class ChainMonitoringController : ControllerBase
{
    private readonly IChainMonitoringService _chainMonitoringService;
    private readonly ILogger<ChainMonitoringController> _logger;

    public ChainMonitoringController(
        IChainMonitoringService chainMonitoringService,
        ILogger<ChainMonitoringController> logger)
    {
        _chainMonitoringService = chainMonitoringService;
        _logger = logger;
    }

    /// <summary>
    /// Get Transactions.
    /// </summary>
    /// <param name="chainId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("transactions/{chainId}")]
    public async Task<IActionResult> GetTransactions(string chainId, [FromQuery] int limit = 100)
    {
        try
        {
            var transactions = await _chainMonitoringService.GetTransactionsAsync(chainId, limit);
            return Ok(transactions);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving transactions for chain {ChainId}", chainId);
            return StatusCode(500, new { error = "Internal server error" });
        }
    }

    /// <summary>
    /// Get Action Items.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("action-items")]
    public async Task<IActionResult> GetActionItems()
    {
        try
        {
            var actionItems = await _chainMonitoringService.GetActionItemsAsync();
            return Ok(actionItems);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving action items");
            return StatusCode(500, new { error = "Internal server error" });
        }
    }

    /// <summary>
    /// Create Action Item.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("action-items")]
    public async Task<IActionResult> CreateActionItem([FromBody] CreateActionItemRequest request)
    {
        try
        {
            var actionItem = await _chainMonitoringService.CreateActionItemAsync(
                request.Title, request.Description, request.Priority);
            return Ok(actionItem);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error creating action item");
            return StatusCode(500, new { error = "Internal server error" });
        }
    }

    /// <summary>
    /// Update Action Item Status.
    /// </summary>
    /// <param name="actionItemId">The unique identifier.</param>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPut("action-items/{actionItemId}/status")]
    public async Task<IActionResult> UpdateActionItemStatus(Guid actionItemId, [FromBody] UpdateStatusRequest request)
    {
        try
        {
            var success = await _chainMonitoringService.UpdateActionItemStatusAsync(actionItemId, request.Status);
            if (success)
                return Ok(new { message = "Action item status updated successfully" });
            else
                return BadRequest(new { error = "Failed to update action item status" });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error updating action item status");
            return StatusCode(500, new { error = "Internal server error" });
        }
    }

    /// <summary>
    /// Get Chain Metrics.
    /// </summary>
    /// <param name="chainId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("metrics/{chainId}")]
    public async Task<IActionResult> GetChainMetrics(string chainId)
    {
        try
        {
            var metrics = await _chainMonitoringService.GetChainMetricsAsync(chainId);
            return Ok(metrics);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving metrics for chain {ChainId}", chainId);
            return StatusCode(500, new { error = "Internal server error" });
        }
    }

    /// <summary>
    /// Start Monitoring.
    /// </summary>
    /// <param name="chainId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("start-monitoring/{chainId}")]
    public async Task<IActionResult> StartMonitoring(string chainId)
    {
        try
        {
            await _chainMonitoringService.StartMonitoringAsync(chainId);
            return Ok(new { message = $"Monitoring started for chain {chainId}" });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error starting monitoring for chain {ChainId}", chainId);
            return StatusCode(500, new { error = "Internal server error" });
        }
    }

    /// <summary>
    /// Stop Monitoring.
    /// </summary>
    /// <param name="chainId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("stop-monitoring/{chainId}")]
    public async Task<IActionResult> StopMonitoring(string chainId)
    {
        try
        {
            await _chainMonitoringService.StopMonitoringAsync(chainId);
            return Ok(new { message = $"Monitoring stopped for chain {chainId}" });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error stopping monitoring for chain {ChainId}", chainId);
            return StatusCode(500, new { error = "Internal server error" });
        }
    }
}

public class CreateActionItemRequest
{
    public string Title { get; set; } = "";
    public string Description { get; set; } = "";
    public string Priority { get; set; } = "";
}

public class UpdateStatusRequest
{
    public string Status { get; set; } = "";
}
