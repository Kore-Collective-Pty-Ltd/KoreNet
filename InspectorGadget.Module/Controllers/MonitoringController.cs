using Microsoft.AspNetCore.Mvc;
using InspectorGadget.Module.Services;
using InspectorGadget.Module.Models;

namespace InspectorGadget.Module.Controllers;

[ApiController]
[Route("api/v1/[controller]")]
public class MonitoringController : ControllerBase
{
    private readonly IMonitoringService _monitoringService;
    private readonly ILogger<MonitoringController> _logger;

    public MonitoringController(
        IMonitoringService monitoringService,
        ILogger<MonitoringController> logger)
    {
        _monitoringService = monitoringService;
        _logger = logger;
    }

    [HttpGet("system")]
    public async Task<IActionResult> GetSystemMonitoring(
        [FromQuery] string? serviceFilter = null,
        [FromQuery] bool includeAPO = true,
        [FromQuery] bool includeLICK = true,
        [FromQuery] bool includeLedger = true,
        [FromQuery] bool includeUETR = true,
        [FromQuery] int metricsWindowMinutes = 60)
    {
        try
        {
            var request = new MonitoringQueryRequest
            {
                ServiceFilter = string.IsNullOrEmpty(serviceFilter)
                    ? Array.Empty<string>()
                    : serviceFilter.Split(',', StringSplitOptions.RemoveEmptyEntries),
                IncludeAPO = includeAPO,
                IncludeLICK = includeLICK,
                IncludeLedger = includeLedger,
                IncludeUETR = includeUETR,
                MetricsWindowMinutes = metricsWindowMinutes
            };

            var result = await _monitoringService.GetSystemMonitoringAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "System monitoring failed");
            return StatusCode(500, new { error = "System monitoring failed", details = ex.Message });
        }
    }

    [HttpGet("services")]
    public async Task<IActionResult> GetServicesHealth()
    {
        try
        {
            var result = await _monitoringService.CheckAllServicesHealthAsync();
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Service health check failed");
            return StatusCode(500, new { error = "Service health check failed", details = ex.Message });
        }
    }

    [HttpGet("apo-pipeline")]
    public async Task<IActionResult> GetAPOPipeline()
    {
        try
        {
            var result = await _monitoringService.GetAPOPipelineStatusAsync();
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "APO pipeline check failed");
            return StatusCode(500, new { error = "APO pipeline check failed", details = ex.Message });
        }
    }

    [HttpGet("ledger")]
    public async Task<IActionResult> GetLedgerStatus()
    {
        try
        {
            var result = await _monitoringService.GetLedgerStatusAsync();
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Ledger status check failed");
            return StatusCode(500, new { error = "Ledger status check failed", details = ex.Message });
        }
    }

    [HttpGet("uetr")]
    public async Task<IActionResult> GetUETRStatus()
    {
        try
        {
            var result = await _monitoringService.GetUETRStatusAsync();
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "UETR status check failed");
            return StatusCode(500, new { error = "UETR status check failed", details = ex.Message });
        }
    }
}
