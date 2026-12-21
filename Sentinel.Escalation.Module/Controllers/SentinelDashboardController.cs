using KoreNet.Sentinel.Contracts.DTOs;
using KoreNet.Sentinel.Contracts.Enums;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using Sentinel.Escalation.Module.Dashboard;

namespace Sentinel.Escalation.Module.Controllers;

/// <summary>
/// API controller for Sentinel dashboard views.
/// Implements GET /sentinel/dashboard/v1/view/{viewName}
/// and POST /sentinel/export/v1/view/{viewName}
/// </summary>
[ApiController]
public class SentinelDashboardController : ControllerBase
{
    private readonly ILogger<SentinelDashboardController> _logger;
    private readonly SentinelDashboardService _dashboardService;

    public SentinelDashboardController(
        ILogger<SentinelDashboardController> logger,
        SentinelDashboardService dashboardService)
    {
        _logger = logger;
        _dashboardService = dashboardService;
    }

    /// <summary>
    /// Get dashboard view data.
    /// RegulatorView is export-only and returns empty rows.
    /// </summary>
    [HttpGet("sentinel/dashboard/v1/view/{viewName}")]
    [ProducesResponseType(typeof(DashboardViewResponseDto), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> GetDashboardView(
        [FromRoute] string viewName,
        [FromQuery] int page = 1,
        [FromQuery] int pageSize = 50,
        CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Getting dashboard view: {ViewName}, Page: {Page}, PageSize: {PageSize}",
            viewName, page, pageSize);

        // Validate view name
        if (!IsValidViewName(viewName))
        {
            return BadRequest(new ErrorResponseDto
            {
                Error = "Invalid view name",
                Details = new List<string> { $"View must be one of: OpsCockpit, BoardView, RegulatorView" }
            });
        }

        // Validate pagination
        if (page < 1)
        {
            page = 1;
        }
        if (pageSize < 1 || pageSize > 500)
        {
            pageSize = 50;
        }

        try
        {
            var response = await _dashboardService.GetViewAsync(viewName, page, pageSize, null, cancellationToken);
            return Ok(response);
        }
        catch (ArgumentException ex)
        {
            return BadRequest(new ErrorResponseDto
            {
                Error = ex.Message
            });
        }
    }

    /// <summary>
    /// Export dashboard view to PDF or CSV.
    /// </summary>
    [HttpPost("sentinel/export/v1/view/{viewName}")]
    [ProducesResponseType(typeof(ExportResponseDto), 200)]
    [ProducesResponseType(typeof(ErrorResponseDto), 400)]
    [ProducesResponseType(403)]
    public async Task<IActionResult> ExportDashboardView(
        [FromRoute] string viewName,
        [FromBody] ExportRequestDto request,
        CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Exporting dashboard view: {ViewName}, Format: {Format}",
            viewName, request.Format);

        // Validate view name
        if (!IsValidViewName(viewName))
        {
            return BadRequest(new ErrorResponseDto
            {
                Error = "Invalid view name",
                Details = new List<string> { $"View must be one of: OpsCockpit, BoardView, RegulatorView" }
            });
        }

        // RegulatorView requires export permission (checked by authorization middleware)
        // For now, we allow export for all views

        try
        {
            var response = await _dashboardService.ExportViewAsync(
                viewName, request.Format, request.Filters, cancellationToken);
            return Ok(response);
        }
        catch (ArgumentException ex)
        {
            return BadRequest(new ErrorResponseDto
            {
                Error = ex.Message
            });
        }
    }

    private static bool IsValidViewName(string viewName)
    {
        return viewName == "OpsCockpit" || viewName == "BoardView" || viewName == "RegulatorView";
    }
}
