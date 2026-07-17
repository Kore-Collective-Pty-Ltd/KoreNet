using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers;

[ApiController]
[Route("api/[controller]")]
[Authorize]
public class QuantumSovereignSystemController : ControllerBase
{
    private readonly IQuantumSovereignSystemLauncher _launcher;
    private readonly ILogger<QuantumSovereignSystemController> _logger;

    public QuantumSovereignSystemController(
        IQuantumSovereignSystemLauncher launcher,
        ILogger<QuantumSovereignSystemController> logger)
    {
        _launcher = launcher;
        _logger = logger;
    }
    [HttpPost("launch")]
    [AllowAnonymous]
    public async Task<IActionResult> Launch([FromBody] LaunchQuantumSovereignSystemRequest request, CancellationToken ct)
    {
        try
        {
            _logger.LogInformation("QUANTUM_SOVEREIGN_LAUNCH: Initiated — Actor={Actor}", request.Actor);
            var result = await _launcher.LaunchQuantumSovereignSystemAsync(request.Actor, ct);
            if (!result.FullyLaunched)
            {
                _logger.LogError(
                    "QUANTUM_SOVEREIGN_LAUNCH: Failed — StagesFailed={StagesFailed} StagesExecuted={StagesExecuted}",
                    result.StagesFailed, result.StagesExecuted);
                return StatusCode(500, new { success = false, result });
            }
            _logger.LogInformation(
                "QUANTUM_SOVEREIGN_LAUNCH: Success — StagesExecuted={StagesExecuted} Sovereign={Sovereign} Duration={Duration}",
                result.StagesExecuted, result.QuantumSovereignStateAchieved, result.TotalDuration);
            return Ok(new { success = true, result });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "QUANTUM_SOVEREIGN_LAUNCH: Unhandled exception — Actor={Actor}", request.Actor);
            return StatusCode(500, new { success = false, errorMessage = ex.Message });
        }
    }
    [HttpGet("state")]
    public async Task<IActionResult> State(CancellationToken ct)
    {
        try
        {
            _logger.LogInformation("QUANTUM_SOVEREIGN_STATE: Querying system state");
            var state = await _launcher.GetSystemStateAsync(ct);
            return Ok(new { success = true, state });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "QUANTUM_SOVEREIGN_STATE: Unhandled exception");
            return StatusCode(500, new { success = false, errorMessage = ex.Message });
        }
    }
    [HttpPost("assert")]
    public async Task<IActionResult> Assert([FromBody] AssertQuantumSovereigntyRequest request, CancellationToken ct)
    {
        try
        {
            _logger.LogInformation("QUANTUM_SOVEREIGN_ASSERT: Asserting sovereignty — Actor={Actor}", request.Actor);
            var result = await _launcher.AssertQuantumSovereigntyAsync(request.Actor, ct);
            if (!result.Asserted)
            {
                _logger.LogWarning(
                    "QUANTUM_SOVEREIGN_ASSERT: Assertion failed — Actor={Actor} SovereigntyId={SovereigntyId}",
                    request.Actor, result.SovereigntyId);
                return BadRequest(new { success = false, result });
            }
            _logger.LogInformation(
                "QUANTUM_SOVEREIGN_ASSERT: Asserted — SovereigntyId={SovereigntyId} Hash={Hash}",
                result.SovereigntyId, result.SovereigntyHash);
            return Ok(new { success = true, result });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "QUANTUM_SOVEREIGN_ASSERT: Unhandled exception — Actor={Actor}", request.Actor);
            return StatusCode(500, new { success = false, errorMessage = ex.Message });
        }
    }
    [HttpPost("boot/{stageNumber:int}")]
    public async Task<IActionResult> BootStage(int stageNumber, [FromQuery] string stageName, CancellationToken ct)
    {
        try
        {
            _logger.LogInformation(
                "QUANTUM_SOVEREIGN_BOOT: Executing stage {StageNumber} — {StageName}", stageNumber, stageName);
            var result = await _launcher.ExecuteBootStageAsync(stageNumber, stageName, ct);
            if (!result.Success)
            {
                _logger.LogError(
                    "QUANTUM_SOVEREIGN_BOOT: Stage {StageNumber} failed — {StageName}", stageNumber, stageName);
                return StatusCode(500, new { success = false, result });
            }
            _logger.LogInformation(
                "QUANTUM_SOVEREIGN_BOOT: Stage {StageNumber} complete — Services={Count} Duration={Duration}",
                stageNumber, result.ServicesBootStrapped.Length, result.Duration);
            return Ok(new { success = true, result });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "QUANTUM_SOVEREIGN_BOOT: Unhandled exception — Stage={StageNumber}", stageNumber);
            return StatusCode(500, new { success = false, errorMessage = ex.Message });
        }
    }
}

public sealed record LaunchQuantumSovereignSystemRequest(string Actor);
public sealed record AssertQuantumSovereigntyRequest(string Actor);
