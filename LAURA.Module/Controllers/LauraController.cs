using LAURA.Module.Models;
using LAURA.Module.Services;
using Microsoft.AspNetCore.Mvc;

namespace LAURA.Module.Controllers;

[ApiController]
[Route("laura")]
[Produces("application/json")]
public sealed class LauraController : ControllerBase
{
    private readonly IWorkflowEngineService _workflows;
    private readonly IAutomationService _automation;
    private readonly INotificationService _notifications;
    private readonly ILogger<LauraController> _logger;

    public LauraController(
        IWorkflowEngineService workflows,
        IAutomationService automation,
        INotificationService notifications,
        ILogger<LauraController> logger)
    {
        _workflows = workflows;
        _automation = automation;
        _notifications = notifications;
        _logger = logger;
    }

    /// <summary>POST /laura/workflow — Register a workflow definition.</summary>
    [HttpPost("workflow")]
    [ProducesResponseType(typeof(WorkflowDefinition), 201)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> RegisterWorkflow([FromBody] WorkflowDefinition definition, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);
        var result = await _workflows.RegisterWorkflowAsync(definition, ct);
        return CreatedAtAction(nameof(GetWorkflows), result);
    }

    /// <summary>GET /laura/workflow — Get all registered workflows.</summary>
    [HttpGet("workflow")]
    [ProducesResponseType(typeof(IReadOnlyList<WorkflowDefinition>), 200)]
    public async Task<IActionResult> GetWorkflows(CancellationToken ct) =>
        Ok(await _workflows.GetWorkflowsAsync(ct));

    /// <summary>POST /laura/workflow/execute — Execute a workflow.</summary>
    [HttpPost("workflow/execute")]
    [ProducesResponseType(typeof(WorkflowExecutionResult), 202)]
    [ProducesResponseType(400)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> ExecuteWorkflow([FromBody] WorkflowExecutionRequest request, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);
        try
        {
            var result = await _workflows.ExecuteAsync(request, ct);
            return Accepted(result);
        }
        catch (KeyNotFoundException ex)
        {
            return NotFound(new { error = "WORKFLOW_NOT_FOUND", message = ex.Message });
        }
    }

    /// <summary>GET /laura/workflow/execution/{id} — Get workflow execution result.</summary>
    [HttpGet("workflow/execution/{id}")]
    [ProducesResponseType(typeof(WorkflowExecutionResult), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> GetExecution(string id, CancellationToken ct)
    {
        var result = await _workflows.GetExecutionAsync(id, ct);
        return result is null ? NotFound() : Ok(result);
    }

    /// <summary>POST /laura/automation/rule — Register an automation rule.</summary>
    [HttpPost("automation/rule")]
    [ProducesResponseType(typeof(AutomationRule), 201)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> RegisterRule([FromBody] AutomationRule rule, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);
        var result = await _automation.RegisterRuleAsync(rule, ct);
        return CreatedAtAction(nameof(GetActiveRules), result);
    }

    /// <summary>GET /laura/automation/rules — Get active automation rules.</summary>
    [HttpGet("automation/rules")]
    [ProducesResponseType(typeof(IReadOnlyList<AutomationRule>), 200)]
    public async Task<IActionResult> GetActiveRules(CancellationToken ct) =>
        Ok(await _automation.GetActiveRulesAsync(ct));

    /// <summary>POST /laura/notification — Dispatch a notification.</summary>
    [HttpPost("notification")]
    [ProducesResponseType(typeof(NotificationEvent), 202)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> Notify([FromBody] NotificationEvent notification, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);
        var result = await _notifications.DispatchAsync(notification, ct);
        return Accepted(result);
    }

    /// <summary>GET /laura/notification/{recipientId} — Get recent notifications for recipient.</summary>
    [HttpGet("notification/{recipientId}")]
    [ProducesResponseType(typeof(IReadOnlyList<NotificationEvent>), 200)]
    public async Task<IActionResult> GetNotifications(string recipientId, CancellationToken ct) =>
        Ok(await _notifications.GetRecentAsync(recipientId, ct));

    /// <summary>GET /health</summary>
    [HttpGet("/health")]
    public IActionResult Health() => Ok(new { status = "healthy", service = "LAURA" });
}
