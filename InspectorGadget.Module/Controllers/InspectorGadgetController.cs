using Microsoft.AspNetCore.Mvc;
using InspectorGadget.Module.Services;
using InspectorGadget.Module.Models;

namespace InspectorGadget.Module.Controllers;

[ApiController]
[Route("api/v1/[controller]")]
public class InspectorGadgetController : ControllerBase
{
    private readonly IInspectorGadgetService _service;
    private readonly ILogger<InspectorGadgetController> _logger;

    public InspectorGadgetController(
        IInspectorGadgetService service,
        ILogger<InspectorGadgetController> logger)
    {
        _service = service;
        _logger = logger;
    }

    [HttpGet("health")]
    public IActionResult GetHealth()
    {
        return Ok(new
        {
            status = "healthy",
            module = "InspectorGadget",
            version = "7.7.7",
            capabilities = new[]
            {
                "SS7 Exploitation",
                "Cellular Geolocation",
                "OSINT Profiling",
                "Multi-Blockchain Tracking",
                "Network Penetration",
                "Advanced Forensics"
            }
        });
    }

    [HttpPost("ss7/exploit")]
    public async Task<IActionResult> ExploitSS7([FromBody] SS7OperationRequest request)
    {
        try
        {
            var result = await _service.ExecuteSS7ExploitationAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "SS7 exploitation failed");
            return StatusCode(500, new { error = "SS7 exploitation failed", details = ex.Message });
        }
    }

    [HttpPost("cellular/track")]
    public async Task<IActionResult> TrackCellular([FromBody] CellularTrackingRequest request)
    {
        try
        {
            var result = await _service.TrackCellularDeviceAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Cellular tracking failed");
            return StatusCode(500, new { error = "Cellular tracking failed", details = ex.Message });
        }
    }

    [HttpPost("osint/profile")]
    public async Task<IActionResult> GatherOSINT([FromBody] OSINTRequest request)
    {
        try
        {
            var result = await _service.GatherOSINTAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "OSINT gathering failed");
            return StatusCode(500, new { error = "OSINT gathering failed", details = ex.Message });
        }
    }

    [HttpPost("blockchain/track")]
    public async Task<IActionResult> TrackBlockchain([FromBody] BlockchainTrackingRequest request)
    {
        try
        {
            var result = await _service.TrackBlockchainTransactionAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Blockchain tracking failed");
            return StatusCode(500, new { error = "Blockchain tracking failed", details = ex.Message });
        }
    }

    [HttpPost("training/execute")]
    public async Task<IActionResult> ExecuteTraining([FromBody] TrainingExecutionRequest request)
    {
        try
        {
            var result = await _service.ExecuteTrainingModuleAsync(request.ModuleName);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Training execution failed");
            return StatusCode(500, new { error = "Training execution failed", details = ex.Message });
        }
    }

    [HttpGet("persona/status")]
    public async Task<IActionResult> GetPersonaStatus()
    {
        try
        {
            var result = await _service.GetPersonaStatusAsync();
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to get persona status");
            return StatusCode(500, new { error = "Failed to get persona status", details = ex.Message });
        }
    }

    [HttpPost("communications/intercept")]
    public async Task<IActionResult> InterceptCommunications([FromBody] InterceptionRequest request)
    {
        try
        {
            var result = await _service.InterceptCommunicationsAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Communication interception failed");
            return StatusCode(500, new { error = "Communication interception failed", details = ex.Message });
        }
    }

    [HttpPost("financial/analyze")]
    public async Task<IActionResult> AnalyzeFinancialIntelligence([FromBody] FinancialIntelRequest request)
    {
        try
        {
            var result = await _service.AnalyzeFinancialIntelligenceAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Financial intelligence analysis failed");
            return StatusCode(500, new { error = "Financial intelligence analysis failed", details = ex.Message });
        }
    }
}

public class TrainingExecutionRequest
{
    public string ModuleName { get; set; } = string.Empty;
}
