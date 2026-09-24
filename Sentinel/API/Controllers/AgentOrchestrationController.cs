using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Services;
using System;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
[Authorize]
public class AgentOrchestrationController : ControllerBase
{
    private readonly IMultiAgentOrchestrator _orchestrator;
    private readonly IKoreAIService _koreAI;

    public AgentOrchestrationController(IMultiAgentOrchestrator orchestrator, IKoreAIService koreAI)
    {
        _orchestrator = orchestrator;
        _koreAI = koreAI;
    }

    // ════════ Multi-Agent Orchestrator ════════

    /// <summary>Deploy sub-agents for given specializations.</summary>
    [HttpPost("agents/deploy")]
    public async Task<IActionResult> DeploySubAgents([FromBody] DeployAgentsRequest request)
    {
        if (request?.Specializations == null || request.Specializations.Length == 0)
            return BadRequest(new { error = "Specializations array is required" });
        try
        {
            var result = await _orchestrator.DeploySubAgents(request.Specializations);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Coordinate a set of agents on a task type.</summary>
    [HttpPost("agents/coordinate")]
    public async Task<IActionResult> CoordinateAgents([FromBody] CoordinateAgentsRequest request)
    {
        if (request?.AgentIds == null || request.AgentIds.Length == 0)
            return BadRequest(new { error = "AgentIds array is required" });
        if (string.IsNullOrEmpty(request.TaskType))
            return BadRequest(new { error = "TaskType is required" });
        try
        {
            var result = await _orchestrator.CoordinateAgents(request.AgentIds, request.TaskType);
            return Ok(new { coordinated = result, taskType = request.TaskType });
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Collect results from a coordination run.</summary>
    [HttpGet("agents/results/{coordinationId}")]
    public async Task<IActionResult> CollectResults(Guid coordinationId)
    {
        if (coordinationId == Guid.Empty)
            return BadRequest(new { error = "coordinationId is required" });
        try
        {
            var result = await _orchestrator.CollectResults(coordinationId);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    // ════════ KoreAI ════════

    /// <summary>Process a chat prompt through the KoreAI engine.</summary>
    [HttpPost("koreai/chat")]
    public async Task<IActionResult> ProcessChat([FromBody] KoreAIChatRequest request, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(request?.Model))
            return BadRequest(new { error = "Model is required" });
        if (string.IsNullOrEmpty(request.Prompt))
            return BadRequest(new { error = "Prompt is required" });
        try
        {
            var result = await _koreAI.ProcessChatAsync(request.Model, request.Prompt);
            return Ok(new { response = result });
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Generate an image from a prompt.</summary>
    [HttpPost("koreai/image")]
    public async Task<IActionResult> GenerateImage([FromBody] KoreAIPromptRequest request, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(request?.Prompt))
            return BadRequest(new { error = "Prompt is required" });
        try
        {
            var result = await _koreAI.GenerateImageAsync(request.Prompt);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Generate a video from a prompt.</summary>
    [HttpPost("koreai/video")]
    public async Task<IActionResult> GenerateVideo([FromBody] KoreAIPromptRequest request, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(request?.Prompt))
            return BadRequest(new { error = "Prompt is required" });
        try
        {
            var result = await _koreAI.GenerateVideoAsync(request.Prompt);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Analyze telemetry data using KoreAI.</summary>
    [HttpPost("koreai/analyze-telemetry")]
    public async Task<IActionResult> AnalyzeTelemetry([FromBody] JsonElement telemetryData, CancellationToken ct)
    {
        if (telemetryData.ValueKind == JsonValueKind.Undefined || telemetryData.ValueKind == JsonValueKind.Null)
            return BadRequest(new { error = "telemetryData is required" });
        try
        {
            var result = await _koreAI.AnalyzeTelemetryAsync(telemetryData);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }
}

public class DeployAgentsRequest { public string[] Specializations { get; set; } = Array.Empty<string>(); }
public class CoordinateAgentsRequest { public Guid[] AgentIds { get; set; } = Array.Empty<Guid>(); public string TaskType { get; set; } = string.Empty; }
public class KoreAIChatRequest { public string Model { get; set; } = string.Empty; public string Prompt { get; set; } = string.Empty; }
public class KoreAIPromptRequest { public string Prompt { get; set; } = string.Empty; }
