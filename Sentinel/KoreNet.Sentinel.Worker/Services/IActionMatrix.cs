namespace KoreNet.Sentinel.Worker.Services;

/// <summary>
/// Interface for the Sentinel action matrix.
/// Defines what actions Sentinel MAY and MAY NOT take per Section C of the specification.
/// </summary>
public interface IActionMatrix
{
    /// <summary>
    /// Executes actions for a state transition.
    /// </summary>
    /// <param name="context">Action execution context.</param>
    /// <returns>Results of executed actions.</returns>
    Task<ActionResults> ExecuteActionsAsync(ActionContext context);

    /// <summary>
    /// Gets the actions that should be triggered for a given event.
    /// </summary>
    /// <param name="eventType">Event type.</param>
    /// <param name="currentState">Current state.</param>
    /// <param name="newState">New state after transition.</param>
    /// <returns>List of actions to execute.</returns>
    IReadOnlyList<SentinelAction> GetActionsForTransition(string eventType, string currentState, string newState);
}

/// <summary>
/// Context for action execution.
/// </summary>
public class ActionContext
{
    public string KoreId { get; set; } = string.Empty;
    public string CorrelationId { get; set; } = string.Empty;
    public string EventType { get; set; } = string.Empty;
    public string CurrentState { get; set; } = string.Empty;
    public string NewState { get; set; } = string.Empty;
    public string? BankCode { get; set; }
    public string? ProviderId { get; set; }
    public decimal? Amount { get; set; }
    public string? Currency { get; set; }
    public int EscalationLevel { get; set; }
    public SlaBreachInfo? SlaBreachInfo { get; set; }
    public Dictionary<string, string> Metadata { get; set; } = new();
}

/// <summary>
/// Results of action execution.
/// </summary>
public class ActionResults
{
    public bool Success { get; set; }
    public List<ActionResult> Results { get; set; } = new();
    public List<string> Errors { get; set; } = new();
}

/// <summary>
/// Result of a single action.
/// </summary>
public class ActionResult
{
    public string ActionType { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string? Message { get; set; }
    public string? ReferenceId { get; set; }
}

/// <summary>
/// Sentinel action definition.
/// </summary>
public class SentinelAction
{
    public string ActionType { get; set; } = string.Empty;
    public int Priority { get; set; }
    public Dictionary<string, string> Parameters { get; set; } = new();
}

/// <summary>
/// Action types that Sentinel MAY perform.
/// </summary>
public static class ActionTypes
{
    public const string CREATE_CRM_CASE = "CREATE_CRM_CASE";
    public const string UPDATE_CRM_CASE = "UPDATE_CRM_CASE";
    public const string ESCALATE_SEVERITY = "ESCALATE_SEVERITY";
    public const string NOTIFY_TEAMS = "NOTIFY_TEAMS";
    public const string NOTIFY_EMAIL = "NOTIFY_EMAIL";
    public const string NOTIFY_SMS = "NOTIFY_SMS";
    public const string REQUEST_EVIDENCE_PACK = "REQUEST_EVIDENCE_PACK";
    public const string REQUEST_APPROVAL = "REQUEST_APPROVAL";
    public const string TRIGGER_LOGIC_APP = "TRIGGER_LOGIC_APP";
    public const string QUEUE_NOTIFICATION = "QUEUE_NOTIFICATION";
}

/// <summary>
/// Implementation of the action matrix.
/// </summary>
public class ActionMatrix : IActionMatrix
{
    private readonly IOpsControlPlaneClient _opsClient;
    private readonly ILogger<ActionMatrix> _logger;

    public ActionMatrix(IOpsControlPlaneClient opsClient, ILogger<ActionMatrix> logger)
    {
        _opsClient = opsClient;
        _logger = logger;
    }

    public async Task<ActionResults> ExecuteActionsAsync(ActionContext context)
    {
        var results = new ActionResults { Success = true };
        var actions = GetActionsForTransition(context.EventType, context.CurrentState, context.NewState);

        foreach (var action in actions.OrderBy(a => a.Priority))
        {
            try
            {
                var result = await ExecuteActionAsync(action, context);
                results.Results.Add(result);

                if (!result.Success)
                {
                    _logger.LogWarning("Action {ActionType} failed for KoreId {KoreId}: {Message}",
                        action.ActionType, context.KoreId, result.Message);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing action {ActionType} for KoreId {KoreId}",
                    action.ActionType, context.KoreId);
                results.Errors.Add($"{action.ActionType}: {ex.Message}");
                results.Success = false;
            }
        }

        return results;
    }

    public IReadOnlyList<SentinelAction> GetActionsForTransition(string eventType, string currentState, string newState)
    {
        var actions = new List<SentinelAction>();

        // Escalation actions
        if (newState == StateMachine.States.ESCALATED)
        {
            actions.Add(new SentinelAction
            {
                ActionType = ActionTypes.ESCALATE_SEVERITY,
                Priority = 1
            });
            actions.Add(new SentinelAction
            {
                ActionType = ActionTypes.CREATE_CRM_CASE,
                Priority = 2
            });
            actions.Add(new SentinelAction
            {
                ActionType = ActionTypes.NOTIFY_TEAMS,
                Priority = 3,
                Parameters = new Dictionary<string, string> { ["channel"] = "ops-escalations" }
            });
            actions.Add(new SentinelAction
            {
                ActionType = ActionTypes.REQUEST_EVIDENCE_PACK,
                Priority = 4
            });
        }

        // Freeze actions
        if (newState == StateMachine.States.FROZEN)
        {
            actions.Add(new SentinelAction
            {
                ActionType = ActionTypes.NOTIFY_TEAMS,
                Priority = 1,
                Parameters = new Dictionary<string, string> { ["channel"] = "ops-critical" }
            });
            actions.Add(new SentinelAction
            {
                ActionType = ActionTypes.NOTIFY_EMAIL,
                Priority = 2,
                Parameters = new Dictionary<string, string> { ["template"] = "freeze-notification" }
            });
            actions.Add(new SentinelAction
            {
                ActionType = ActionTypes.TRIGGER_LOGIC_APP,
                Priority = 3,
                Parameters = new Dictionary<string, string> { ["workflow"] = "freeze-control" }
            });
        }

        // Kill switch actions
        if (newState == StateMachine.States.KILL_SWITCHED)
        {
            actions.Add(new SentinelAction
            {
                ActionType = ActionTypes.NOTIFY_TEAMS,
                Priority = 1,
                Parameters = new Dictionary<string, string> { ["channel"] = "ops-critical" }
            });
            actions.Add(new SentinelAction
            {
                ActionType = ActionTypes.NOTIFY_SMS,
                Priority = 2,
                Parameters = new Dictionary<string, string> { ["template"] = "kill-switch-alert" }
            });
            actions.Add(new SentinelAction
            {
                ActionType = ActionTypes.TRIGGER_LOGIC_APP,
                Priority = 3,
                Parameters = new Dictionary<string, string> { ["workflow"] = "kill-switch-control" }
            });
        }

        // Mismatch actions
        if (newState == StateMachine.States.MISMATCH)
        {
            actions.Add(new SentinelAction
            {
                ActionType = ActionTypes.CREATE_CRM_CASE,
                Priority = 1
            });
            actions.Add(new SentinelAction
            {
                ActionType = ActionTypes.REQUEST_APPROVAL,
                Priority = 2,
                Parameters = new Dictionary<string, string> { ["type"] = "MISMATCH_RESOLUTION" }
            });
            actions.Add(new SentinelAction
            {
                ActionType = ActionTypes.TRIGGER_LOGIC_APP,
                Priority = 3,
                Parameters = new Dictionary<string, string> { ["workflow"] = "reconciliation-router" }
            });
        }

        // Resolution actions
        if (newState == StateMachine.States.RESOLVED)
        {
            actions.Add(new SentinelAction
            {
                ActionType = ActionTypes.UPDATE_CRM_CASE,
                Priority = 1,
                Parameters = new Dictionary<string, string> { ["status"] = "RESOLVED" }
            });
            actions.Add(new SentinelAction
            {
                ActionType = ActionTypes.NOTIFY_TEAMS,
                Priority = 2,
                Parameters = new Dictionary<string, string> { ["channel"] = "ops-resolved" }
            });
        }

        // Closure actions
        if (newState == StateMachine.States.CLOSED)
        {
            actions.Add(new SentinelAction
            {
                ActionType = ActionTypes.UPDATE_CRM_CASE,
                Priority = 1,
                Parameters = new Dictionary<string, string> { ["status"] = "CLOSED" }
            });
            actions.Add(new SentinelAction
            {
                ActionType = ActionTypes.REQUEST_EVIDENCE_PACK,
                Priority = 2,
                Parameters = new Dictionary<string, string> { ["type"] = "FINAL" }
            });
        }

        return actions;
    }

    private async Task<ActionResult> ExecuteActionAsync(SentinelAction action, ActionContext context)
    {
        return action.ActionType switch
        {
            ActionTypes.QUEUE_NOTIFICATION => await QueueNotificationAsync(action, context),
            ActionTypes.CREATE_CRM_CASE => await CreateCrmCaseAsync(action, context),
            ActionTypes.UPDATE_CRM_CASE => await UpdateCrmCaseAsync(action, context),
            ActionTypes.ESCALATE_SEVERITY => await EscalateSeverityAsync(action, context),
            ActionTypes.REQUEST_EVIDENCE_PACK => await RequestEvidencePackAsync(action, context),
            ActionTypes.REQUEST_APPROVAL => await RequestApprovalAsync(action, context),
            ActionTypes.NOTIFY_TEAMS or ActionTypes.NOTIFY_EMAIL or ActionTypes.NOTIFY_SMS => 
                await QueueNotificationAsync(action, context),
            ActionTypes.TRIGGER_LOGIC_APP => await TriggerLogicAppAsync(action, context),
            _ => new ActionResult
            {
                ActionType = action.ActionType,
                Success = false,
                Message = $"Unknown action type: {action.ActionType}"
            }
        };
    }

    private async Task<ActionResult> QueueNotificationAsync(SentinelAction action, ActionContext context)
    {
        try
        {
            var channel = action.Parameters.GetValueOrDefault("channel", "default");
            var template = action.Parameters.GetValueOrDefault("template", "default");

            await _opsClient.QueueNotificationAsync(
                context.KoreId,
                action.ActionType,
                channel,
                template,
                context.Metadata);

            return new ActionResult
            {
                ActionType = action.ActionType,
                Success = true,
                Message = $"Notification queued to {channel}"
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Operation failed.");
            throw;
        }
    }

    private async Task<ActionResult> CreateCrmCaseAsync(SentinelAction action, ActionContext context)
    {
        // Queue a notification to trigger CRM case creation via Logic App
        await _opsClient.QueueNotificationAsync(
            context.KoreId,
            "CRM_CASE_CREATE",
            "crm-automation",
            "case-create",
            new Dictionary<string, string>
            {
                ["koreId"] = context.KoreId,
                ["state"] = context.NewState,
                ["escalationLevel"] = context.EscalationLevel.ToString()
            });

        return new ActionResult
        {
            ActionType = action.ActionType,
            Success = true,
            Message = "CRM case creation queued"
        };
    }

    private async Task<ActionResult> UpdateCrmCaseAsync(SentinelAction action, ActionContext context)
    {
        var status = action.Parameters.GetValueOrDefault("status", "UPDATED");

        await _opsClient.QueueNotificationAsync(
            context.KoreId,
            "CRM_CASE_UPDATE",
            "crm-automation",
            "case-update",
            new Dictionary<string, string>
            {
                ["koreId"] = context.KoreId,
                ["status"] = status
            });

        return new ActionResult
        {
            ActionType = action.ActionType,
            Success = true,
            Message = $"CRM case update queued with status {status}"
        };
    }

    private Task<ActionResult> EscalateSeverityAsync(SentinelAction action, ActionContext context)
    {
        // Escalation is handled by the state transition itself
        return Task.FromResult(new ActionResult
        {
            ActionType = action.ActionType,
            Success = true,
            Message = $"Escalation level increased to {context.EscalationLevel + 1}"
        }); // Production: sync result wrapped
    }

    private async Task<ActionResult> RequestEvidencePackAsync(SentinelAction action, ActionContext context)
    {
        var packType = action.Parameters.GetValueOrDefault("type", "STANDARD");

        await _opsClient.QueueNotificationAsync(
            context.KoreId,
            "EVIDENCE_PACK_REQUEST",
            "evidence-builder",
            packType,
            new Dictionary<string, string>
            {
                ["koreId"] = context.KoreId,
                ["correlationId"] = context.CorrelationId
            });

        return new ActionResult
        {
            ActionType = action.ActionType,
            Success = true,
            Message = $"Evidence pack request queued (type: {packType})"
        };
    }

    private async Task<ActionResult> RequestApprovalAsync(SentinelAction action, ActionContext context)
    {
        var approvalType = action.Parameters.GetValueOrDefault("type", "MANUAL_OVERRIDE");

        await _opsClient.QueueNotificationAsync(
            context.KoreId,
            "APPROVAL_REQUEST",
            "approval-orchestrator",
            approvalType,
            new Dictionary<string, string>
            {
                ["koreId"] = context.KoreId,
                ["approvalType"] = approvalType
            });

        return new ActionResult
        {
            ActionType = action.ActionType,
            Success = true,
            Message = $"Approval request queued (type: {approvalType})"
        };
    }

    private async Task<ActionResult> TriggerLogicAppAsync(SentinelAction action, ActionContext context)
    {
        var workflow = action.Parameters.GetValueOrDefault("workflow", "default");

        await _opsClient.QueueNotificationAsync(
            context.KoreId,
            "LOGIC_APP_TRIGGER",
            workflow,
            "trigger",
            new Dictionary<string, string>
            {
                ["koreId"] = context.KoreId,
                ["workflow"] = workflow,
                ["state"] = context.NewState
            });

        return new ActionResult
        {
            ActionType = action.ActionType,
            Success = true,
            Message = $"Logic App trigger queued (workflow: {workflow})"
        };
    }
}
