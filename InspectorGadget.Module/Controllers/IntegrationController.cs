using Microsoft.AspNetCore.Mvc;
using InspectorGadget.Module.Models;
using InspectorGadget.Module.Services;
using InspectorGadget.Module.Security;

namespace InspectorGadget.Module.Controllers;

[ApiController]
[Route("api/v1/integration")]
public class IntegrationController : ControllerBase
{
    private readonly IIntegrationService _integrationService;
    private readonly ILogger<IntegrationController> _logger;

    public IntegrationController(IIntegrationService integrationService, ILogger<IntegrationController> logger)
    {
        _integrationService = integrationService;
        _logger = logger;
    }

    [HttpPost("sentinel/status")]
    [RequireLickSecurity]
    public async Task<ActionResult<SentinelStatusResult>> GetSentinelStatus([FromBody] SentinelStatusRequest request)
    {
        try
        {
            _logger.LogInformation("Sentinel status request received");
            var result = await _integrationService.GetSentinelStatusAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Sentinel status check failed");
            return StatusCode(500, new { error = "Sentinel status check failed", details = ex.Message });
        }
    }

    [HttpPost("koremesh/status")]
    [RequireLickSecurity]
    public async Task<ActionResult<KoreMeshStatusResult>> GetKoreMeshStatus([FromBody] KoreMeshStatusRequest request)
    {
        try
        {
            _logger.LogInformation("KoreMesh status request received");
            var result = await _integrationService.GetKoreMeshStatusAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreMesh status check failed");
            return StatusCode(500, new { error = "KoreMesh status check failed", details = ex.Message });
        }
    }

    [HttpPost("quantum-satellite-mesh/status")]
    [RequireLickSecurity]
    public async Task<ActionResult<QuantumSatelliteMeshResult>> GetQuantumSatelliteMeshStatus([FromBody] QuantumSatelliteMeshRequest request)
    {
        try
        {
            _logger.LogInformation("QuantumSatelliteMesh status request received");
            var result = await _integrationService.GetQuantumSatelliteMeshStatusAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "QuantumSatelliteMesh status check failed");
            return StatusCode(500, new { error = "QuantumSatelliteMesh status check failed", details = ex.Message });
        }
    }

    [HttpPost("mass/status")]
    [RequireLickSecurity]
    public async Task<ActionResult<MASSStatusResult>> GetMASSStatus([FromBody] MASSStatusRequest request)
    {
        try
        {
            _logger.LogInformation("MASS status request received");
            var result = await _integrationService.GetMASSStatusAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "MASS status check failed");
            return StatusCode(500, new { error = "MASS status check failed", details = ex.Message });
        }
    }

    [HttpPost("benhii/execute")]
    [RequireLickSecurity]
    public async Task<ActionResult<BenhiiStatusResult>> ExecuteBenhii([FromBody] BenhiiStatusRequest request)
    {
        try
        {
            _logger.LogInformation("Benhii execute request received");
            var result = await _integrationService.GetBenhiiStatusAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Benhii execution failed");
            return StatusCode(500, new { error = "Benhii execution failed", details = ex.Message });
        }
    }

    [HttpPost("admiral-togo/execute")]
    [RequireLickSecurity]
    public async Task<ActionResult<AdmiralTogoResult>> ExecuteAdmiralTogo([FromBody] AdmiralTogoRequest request)
    {
        try
        {
            _logger.LogInformation("Admiral Togo execute request received");
            var result = await _integrationService.ExecuteAdmiralTogoAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Admiral Togo execution failed");
            return StatusCode(500, new { error = "Admiral Togo execution failed", details = ex.Message });
        }
    }

    [HttpPost("captain-benton/execute")]
    [RequireLickSecurity]
    public async Task<ActionResult<CaptainBentonResult>> ExecuteCaptainBenton([FromBody] CaptainBentonRequest request)
    {
        try
        {
            _logger.LogInformation("Captain Benton execute request received");
            var result = await _integrationService.ExecuteCaptainBentonAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Captain Benton execution failed");
            return StatusCode(500, new { error = "Captain Benton execution failed", details = ex.Message });
        }
    }

    [HttpPost("king-kong/execute")]
    [RequireLickSecurity]
    public async Task<ActionResult<KingKongResult>> ExecuteKingKong([FromBody] KingKongRequest request)
    {
        try
        {
            _logger.LogInformation("King Kong execute request received");
            var result = await _integrationService.ExecuteKingKongAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "King Kong execution failed");
            return StatusCode(500, new { error = "King Kong execution failed", details = ex.Message });
        }
    }

    [HttpPost("general-benjii/execute")]
    [RequireLickSecurity]
    public async Task<ActionResult<GeneralBenjiiResult>> ExecuteGeneralBenjii([FromBody] GeneralBenjiiRequest request)
    {
        try
        {
            _logger.LogInformation("General Benjii execute request received");
            var result = await _integrationService.ExecuteGeneralBenjiiAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "General Benjii execution failed");
            return StatusCode(500, new { error = "General Benjii execution failed", details = ex.Message });
        }
    }

    [HttpPost("hachiko/execute")]
    [RequireLickSecurity]
    public async Task<ActionResult<HachikoResult>> ExecuteHachiko([FromBody] HachikoRequest request)
    {
        try
        {
            _logger.LogInformation("Hachiko execute request received");
            var result = await _integrationService.ExecuteHachikoAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Hachiko execution failed");
            return StatusCode(500, new { error = "Hachiko execution failed", details = ex.Message });
        }
    }

    [HttpGet("status/all")]
    [RequireLickSecurity]
    public async Task<ActionResult> GetAllIntegrationStatus()
    {
        try
        {
            _logger.LogInformation("All integration status request received");

            var sentinelTask = _integrationService.GetSentinelStatusAsync(new SentinelStatusRequest());
            var koreMeshTask = _integrationService.GetKoreMeshStatusAsync(new KoreMeshStatusRequest());
            var qsmTask = _integrationService.GetQuantumSatelliteMeshStatusAsync(new QuantumSatelliteMeshRequest());
            var massTask = _integrationService.GetMASSStatusAsync(new MASSStatusRequest());
            var benhiiTask = _integrationService.GetBenhiiStatusAsync(new BenhiiStatusRequest());
            var admiralTogoTask = _integrationService.ExecuteAdmiralTogoAsync(new AdmiralTogoRequest());
            var captainBentonTask = _integrationService.ExecuteCaptainBentonAsync(new CaptainBentonRequest());
            var kingKongTask = _integrationService.ExecuteKingKongAsync(new KingKongRequest());
            var generalBenjiiTask = _integrationService.ExecuteGeneralBenjiiAsync(new GeneralBenjiiRequest());
            var hachikoTask = _integrationService.ExecuteHachikoAsync(new HachikoRequest());

            await Task.WhenAll(sentinelTask, koreMeshTask, qsmTask, massTask, benhiiTask, admiralTogoTask, captainBentonTask, kingKongTask, generalBenjiiTask, hachikoTask);

            return Ok(new
            {
                sentinel = await sentinelTask,
                koreMesh = await koreMeshTask,
                quantumSatelliteMesh = await qsmTask,
                mass = await massTask,
                benhii = await benhiiTask,
                admiralTogo = await admiralTogoTask,
                captainBenton = await captainBentonTask,
                kingKong = await kingKongTask,
                generalBenjii = await generalBenjiiTask,
                hachiko = await hachikoTask,
                timestamp = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "All integration status check failed");
            return StatusCode(500, new { error = "All integration status check failed", details = ex.Message });
        }
    }
}
