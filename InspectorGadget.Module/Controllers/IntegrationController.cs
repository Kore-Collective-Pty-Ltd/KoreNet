using Microsoft.AspNetCore.Mvc;
using InspectorGadget.Module.Models;
using InspectorGadget.Module.Services;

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
    public async Task<ActionResult<SentinelStatusResult>> GetSentinelStatus([FromBody] SentinelStatusRequest request)
    {
        _logger.LogInformation("Sentinel status request received");
        var result = await _integrationService.GetSentinelStatusAsync(request);
        return Ok(result);
    }

    [HttpPost("koremesh/status")]
    public async Task<ActionResult<KoreMeshStatusResult>> GetKoreMeshStatus([FromBody] KoreMeshStatusRequest request)
    {
        _logger.LogInformation("KoreMesh status request received");
        var result = await _integrationService.GetKoreMeshStatusAsync(request);
        return Ok(result);
    }

    [HttpPost("quantum-satellite-mesh/status")]
    public async Task<ActionResult<QuantumSatelliteMeshResult>> GetQuantumSatelliteMeshStatus([FromBody] QuantumSatelliteMeshRequest request)
    {
        _logger.LogInformation("QuantumSatelliteMesh status request received");
        var result = await _integrationService.GetQuantumSatelliteMeshStatusAsync(request);
        return Ok(result);
    }

    [HttpPost("mass/status")]
    public async Task<ActionResult<MASSStatusResult>> GetMASSStatus([FromBody] MASSStatusRequest request)
    {
        _logger.LogInformation("MASS status request received");
        var result = await _integrationService.GetMASSStatusAsync(request);
        return Ok(result);
    }

    [HttpPost("benhii/execute")]
    public async Task<ActionResult<BenhiiStatusResult>> ExecuteBenhii([FromBody] BenhiiStatusRequest request)
    {
        _logger.LogInformation("Benhii execute request received");
        var result = await _integrationService.GetBenhiiStatusAsync(request);
        return Ok(result);
    }

    [HttpPost("admiral-togo/execute")]
    public async Task<ActionResult<AdmiralTogoResult>> ExecuteAdmiralTogo([FromBody] AdmiralTogoRequest request)
    {
        _logger.LogInformation("Admiral Togo execute request received");
        var result = await _integrationService.ExecuteAdmiralTogoAsync(request);
        return Ok(result);
    }

    [HttpPost("captain-benton/execute")]
    public async Task<ActionResult<CaptainBentonResult>> ExecuteCaptainBenton([FromBody] CaptainBentonRequest request)
    {
        _logger.LogInformation("Captain Benton execute request received");
        var result = await _integrationService.ExecuteCaptainBentonAsync(request);
        return Ok(result);
    }

    [HttpPost("king-kong/execute")]
    public async Task<ActionResult<KingKongResult>> ExecuteKingKong([FromBody] KingKongRequest request)
    {
        _logger.LogInformation("King Kong execute request received");
        var result = await _integrationService.ExecuteKingKongAsync(request);
        return Ok(result);
    }

    [HttpPost("general-benjii/execute")]
    public async Task<ActionResult<GeneralBenjiiResult>> ExecuteGeneralBenjii([FromBody] GeneralBenjiiRequest request)
    {
        _logger.LogInformation("General Benjii execute request received");
        var result = await _integrationService.ExecuteGeneralBenjiiAsync(request);
        return Ok(result);
    }

    [HttpPost("hachiko/execute")]
    public async Task<ActionResult<HachikoResult>> ExecuteHachiko([FromBody] HachikoRequest request)
    {
        _logger.LogInformation("Hachiko execute request received");
        var result = await _integrationService.ExecuteHachikoAsync(request);
        return Ok(result);
    }

    [HttpGet("status/all")]
    public async Task<ActionResult> GetAllIntegrationStatus()
    {
        _logger.LogInformation("All integration status request received");

        var sentinelTask = _integrationService.GetSentinelStatusAsync(new SentinelStatusRequest());
        var koreMeshTask = _integrationService.GetKoreMeshStatusAsync(new KoreMeshStatusRequest());
        var qsmTask = _integrationService.GetQuantumSatelliteMeshStatusAsync(new QuantumSatelliteMeshRequest());
        var massTask = _integrationService.GetMASSStatusAsync(new MASSStatusRequest());
        var benhiiTask = _integrationService.GetBenhiiStatusAsync(new BenhiiStatusRequest());
        var hachikoTask = _integrationService.ExecuteHachikoAsync(new HachikoRequest());

        await Task.WhenAll(sentinelTask, koreMeshTask, qsmTask, massTask, benhiiTask, hachikoTask);

        return Ok(new
        {
            sentinel = await sentinelTask,
            koreMesh = await koreMeshTask,
            quantumSatelliteMesh = await qsmTask,
            mass = await massTask,
            benhii = await benhiiTask,
            hachiko = await hachikoTask,
            timestamp = DateTime.UtcNow
        });
    }
}
