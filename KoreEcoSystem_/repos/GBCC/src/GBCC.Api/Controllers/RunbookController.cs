using GBCC.Core.Services;
using Microsoft.AspNetCore.Mvc;

namespace GBCC.Api.Controllers;

[ApiController]
[Route("api/v1/gbcc/runbooks")]
public class RunbookController : ControllerBase
{
    private readonly RunbookService _runbooks;
    private readonly ILogger<RunbookController> _logger;

    public RunbookController(RunbookService runbooks, ILogger<RunbookController> logger)
    {
        _runbooks = runbooks;
        _logger = logger;
    }

    /// <summary>Execute a named runbook with specified steps.</summary>
    [HttpPost("execute")]
    public IActionResult Execute([FromBody] RunbookExecuteRequest request)
    {
        if (string.IsNullOrEmpty(request.RunbookName))
            return BadRequest(new { error = "runbookName is required" });
        if (string.IsNullOrEmpty(request.TriggeredBy))
            return BadRequest(new { error = "triggeredBy is required" });
        if (request.Steps == null || request.Steps.Length == 0)
            return BadRequest(new { error = "At least one step is required" });
        try
        {
            var result = _runbooks.Execute(request.RunbookName, request.TriggeredBy, request.Steps);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Runbook execution failed: {RunbookName}", request.RunbookName);
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Complete a step within a runbook execution.</summary>
    [HttpPost("{executionId}/steps/{stepName}/complete")]
    public IActionResult CompleteStep(string executionId, string stepName, [FromBody] CompleteStepRequest request)
    {
        if (string.IsNullOrEmpty(executionId))
            return BadRequest(new { error = "executionId is required" });
        if (string.IsNullOrEmpty(stepName))
            return BadRequest(new { error = "stepName is required" });
        try
        {
            var result = _runbooks.CompleteStep(executionId, stepName, request.Output ?? string.Empty);
            if (result == null)
                return NotFound(new { error = $"Execution {executionId} not found" });
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "CompleteStep failed for execution {ExecutionId}, step {StepName}", executionId, stepName);
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Get a specific runbook execution.</summary>
    [HttpGet("{executionId}")]
    public IActionResult Get(string executionId)
    {
        var result = _runbooks.Get(executionId);
        if (result == null)
            return NotFound(new { error = $"Execution {executionId} not found" });
        return Ok(result);
    }

    /// <summary>Get all runbook executions.</summary>
    [HttpGet]
    public IActionResult GetAll()
    {
        return Ok(_runbooks.GetAll());
    }
}

public class RunbookExecuteRequest
{
    public string? RunbookName { get; set; }
    public string? TriggeredBy { get; set; }
    public string[]? Steps { get; set; }
}

public class CompleteStepRequest
{
    public string? Output { get; set; }
}
