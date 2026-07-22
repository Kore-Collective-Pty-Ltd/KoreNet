using System.Collections.Concurrent;
using System.Text.Json.Nodes;
using Microsoft.Extensions.Logging;
using KoreNet.Platform.Approvals;
using KoreNet.Platform.Audit;
using KoreNet.Platform.Contracts;
using KoreNet.Platform.Events;
using KoreNet.Platform.Governance;
using KoreNet.Platform.ToolHub;

namespace KoreNet.Platform.Orchestration;

/// <summary>
/// The single, centralized orchestration engine. It plans, resolves tools from the Tool Hub,
/// runs every step through governance and (when required) the approval gate, invokes tools,
/// applies retries and fallbacks, audits every action, and publishes workflow/tool events.
/// Tools never orchestrate; the orchestrator decides work.
/// </summary>
public interface IOrchestrationEngine
{
    /// <summary>Executes a plan. Returns a run that may be <see cref="OrchestrationStatus.AwaitingApproval"/>.</summary>
    Task<OrchestrationRun> RunAsync(OrchestrationPlan plan, CorrelationContext context, CancellationToken cancellationToken = default);

    /// <summary>Dry-run: evaluates governance for every step without invoking any tool.</summary>
    Task<OrchestrationRun> SimulateAsync(OrchestrationPlan plan, CorrelationContext context, CancellationToken cancellationToken = default);

    OrchestrationRun? Get(string runId);
    IReadOnlyList<OrchestrationRun> History(int limit = 100);
}

/// <summary>Default in-process orchestration engine.</summary>
public sealed class OrchestrationEngine : IOrchestrationEngine
{
    private readonly IToolRegistry _registry;
    private readonly IGovernanceEngine _governance;
    private readonly IApprovalEngine _approvals;
    private readonly IToolInvoker _invoker;
    private readonly IAuditSink _audit;
    private readonly IEventPublisher _events;
    private readonly ILogger<OrchestrationEngine> _logger;
    private readonly ConcurrentDictionary<string, OrchestrationRun> _runs = new();

    public OrchestrationEngine(
        IToolRegistry registry,
        IGovernanceEngine governance,
        IApprovalEngine approvals,
        IToolInvoker invoker,
        IAuditSink audit,
        IEventPublisher events,
        ILogger<OrchestrationEngine> logger)
    {
        _registry = registry;
        _governance = governance;
        _approvals = approvals;
        _invoker = invoker;
        _audit = audit;
        _events = events;
        _logger = logger;
    }

    /// <inheritdoc />
    public async Task<OrchestrationRun> RunAsync(OrchestrationPlan plan, CorrelationContext context, CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(plan);
        ArgumentNullException.ThrowIfNull(context);

        var run = new OrchestrationRun
        {
            PlanId = plan.Id,
            PlanName = plan.Name,
            CorrelationId = context.CorrelationId,
            TenantId = context.TenantId,
            Status = OrchestrationStatus.Running,
        };
        _runs[run.Id] = run;

        await _events.PublishAsync(new WorkflowStarted
        {
            CorrelationId = context.CorrelationId,
            CausationId = context.CausationId,
            TenantId = context.TenantId,
            OrchestrationId = run.Id,
            PlanName = plan.Name,
        }, cancellationToken).ConfigureAwait(false);

        foreach (var stage in plan.Stages)
        {
            var stepTasks = stage.Steps
                .Select(step => ExecuteStepAsync(step, context, cancellationToken))
                .ToArray();

            var results = await Task.WhenAll(stepTasks).ConfigureAwait(false);

            foreach (var r in results)
            {
                run.StepResults.Add(r);
                if (r.Outcome == "AwaitingApproval" && r.ApprovalId is not null)
                    run.PendingApprovals.Add(r.ApprovalId);
            }

            // Stop the run at the first stage that blocks (approval needed or hard failure).
            if (results.Any(r => r.Outcome == "AwaitingApproval"))
            {
                run.Status = OrchestrationStatus.AwaitingApproval;
                return await FinalizeAsync(run, context, cancellationToken).ConfigureAwait(false);
            }
            if (results.Any(r => r.Outcome is "Failed" or "Denied"))
            {
                run.Status = OrchestrationStatus.Failed;
                return await FinalizeAsync(run, context, cancellationToken).ConfigureAwait(false);
            }
        }

        run.Status = OrchestrationStatus.Completed;
        return await FinalizeAsync(run, context, cancellationToken).ConfigureAwait(false);
    }

    /// <inheritdoc />
    public Task<OrchestrationRun> SimulateAsync(OrchestrationPlan plan, CorrelationContext context, CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(plan);
        var run = new OrchestrationRun
        {
            PlanId = plan.Id,
            PlanName = plan.Name,
            CorrelationId = context.CorrelationId,
            TenantId = context.TenantId,
            Status = OrchestrationStatus.Running,
        };

        foreach (var step in plan.Stages.SelectMany(s => s.Steps))
        {
            var tool = _registry.Get(step.Tool);
            if (tool is null)
            {
                run.StepResults.Add(new StepResult
                {
                    StepId = step.Id, Tool = step.Tool, Outcome = "Failed",
                    ErrorCode = "TOOL_NOT_FOUND", ErrorMessage = $"tool '{step.Tool}' is not registered",
                });
                continue;
            }

            var decision = _governance.Evaluate(new GovernanceRequest
            {
                Tool = tool, Context = context, EstimatedCost = step.EstimatedCost,
            });

            run.StepResults.Add(new StepResult
            {
                StepId = step.Id,
                Tool = step.Tool,
                Outcome = decision.Effect switch
                {
                    GovernanceEffect.Allow => "Executed",
                    GovernanceEffect.RequireApproval => "AwaitingApproval",
                    _ => "Denied",
                },
                RiskScore = decision.RiskScore,
                ErrorMessage = string.Join("; ", decision.Reasons),
            });
        }

        run.Status = run.StepResults.Any(r => r.Outcome is "Denied" or "Failed")
            ? OrchestrationStatus.Failed
            : run.StepResults.Any(r => r.Outcome == "AwaitingApproval")
                ? OrchestrationStatus.AwaitingApproval
                : OrchestrationStatus.Completed;
        return Task.FromResult(run);
    }

    /// <inheritdoc />
    public OrchestrationRun? Get(string runId) => _runs.GetValueOrDefault(runId);

    /// <inheritdoc />
    public IReadOnlyList<OrchestrationRun> History(int limit = 100) =>
        _runs.Values.OrderByDescending(r => r.StartedUtc).Take(Math.Clamp(limit, 1, 1000)).ToList();

    private async Task<StepResult> ExecuteStepAsync(OrchestrationStep step, CorrelationContext context, CancellationToken cancellationToken)
    {
        var tool = _registry.Get(step.Tool);
        if (tool is null)
        {
            return new StepResult
            {
                StepId = step.Id, Tool = step.Tool, Outcome = "Failed",
                ErrorCode = "TOOL_NOT_FOUND", ErrorMessage = $"tool '{step.Tool}' is not registered",
            };
        }

        var decision = _governance.Evaluate(new GovernanceRequest
        {
            Tool = tool, Context = context, EstimatedCost = step.EstimatedCost,
        });

        if (decision.Effect == GovernanceEffect.Deny)
        {
            await _events.PublishAsync(new PolicyViolation
            {
                CorrelationId = context.CorrelationId, CausationId = context.CausationId, TenantId = context.TenantId,
                Tool = tool.Tool, Policy = decision.DecidingPolicy ?? "unknown", Detail = string.Join("; ", decision.Reasons),
            }, cancellationToken).ConfigureAwait(false);

            await AuditAsync(tool, context, decision, "Denied", "Denied", 0, cancellationToken).ConfigureAwait(false);
            return new StepResult
            {
                StepId = step.Id, Tool = step.Tool, Outcome = "Denied",
                RiskScore = decision.RiskScore, ErrorCode = "GOVERNANCE_DENIED",
                ErrorMessage = string.Join("; ", decision.Reasons),
            };
        }

        if (decision.Effect == GovernanceEffect.RequireApproval)
        {
            var approval = await _approvals.RequestAsync(new ApprovalRequest
            {
                Tool = tool.Tool,
                CorrelationId = context.CorrelationId,
                CausationId = context.CausationId,
                TenantId = context.TenantId,
                RequestedBy = context.Principal.Id,
                Reason = string.Join("; ", decision.Reasons),
                RiskScore = decision.RiskScore,
            }, cancellationToken).ConfigureAwait(false);

            await AuditAsync(tool, context, decision, "Pending", "RequireApproval", 0, cancellationToken).ConfigureAwait(false);
            return new StepResult
            {
                StepId = step.Id, Tool = step.Tool, Outcome = "AwaitingApproval",
                ApprovalId = approval.Id, RiskScore = decision.RiskScore,
                ErrorMessage = string.Join("; ", decision.Reasons),
            };
        }

        // Allowed: invoke with retries, then fallback.
        var result = await InvokeWithRetriesAsync(tool, step, context, cancellationToken).ConfigureAwait(false);
        var usedFallback = false;

        if (!result.Success && step.FallbackTool is not null)
        {
            var fallback = _registry.Get(step.FallbackTool);
            if (fallback is not null)
            {
                var fbDecision = _governance.Evaluate(new GovernanceRequest { Tool = fallback, Context = context });
                if (fbDecision.Effect == GovernanceEffect.Allow)
                {
                    result = await InvokeWithRetriesAsync(fallback, step, context, cancellationToken).ConfigureAwait(false);
                    usedFallback = true;
                    tool = fallback;
                }
            }
        }

        if (result.Success)
        {
            await _events.PublishAsync(new ToolExecuted
            {
                CorrelationId = context.CorrelationId, CausationId = context.CausationId, TenantId = context.TenantId,
                Tool = tool.Tool, Version = tool.Version, DurationMs = result.Duration.TotalMilliseconds, RiskScore = decision.RiskScore,
            }, cancellationToken).ConfigureAwait(false);
            await AuditAsync(tool, context, decision, "NotRequired", "Allow", result.Duration.TotalMilliseconds, cancellationToken).ConfigureAwait(false);

            return new StepResult
            {
                StepId = step.Id, Tool = tool.Tool, Outcome = "Executed",
                RiskScore = decision.RiskScore, Output = result.Output,
                DurationMs = result.Duration.TotalMilliseconds, UsedFallback = usedFallback,
            };
        }

        await _events.PublishAsync(new ToolExecutionFailed
        {
            CorrelationId = context.CorrelationId, CausationId = context.CausationId, TenantId = context.TenantId,
            Tool = tool.Tool, Version = tool.Version, ErrorCode = result.ErrorCode ?? "ERROR", ErrorMessage = result.ErrorMessage ?? "unknown",
        }, cancellationToken).ConfigureAwait(false);
        await AuditAsync(tool, context, decision, "NotRequired", "Allow", result.Duration.TotalMilliseconds, cancellationToken).ConfigureAwait(false);

        return new StepResult
        {
            StepId = step.Id, Tool = tool.Tool, Outcome = "Failed",
            RiskScore = decision.RiskScore, ErrorCode = result.ErrorCode, ErrorMessage = result.ErrorMessage,
            DurationMs = result.Duration.TotalMilliseconds, UsedFallback = usedFallback,
        };
    }

    private async Task<ToolExecutionResult> InvokeWithRetriesAsync(ToolDescriptor tool, OrchestrationStep step, CorrelationContext context, CancellationToken cancellationToken)
    {
        var attempts = Math.Max(0, step.MaxRetries) + 1;
        ToolExecutionResult result = null!;
        for (var i = 0; i < attempts; i++)
        {
            var childContext = context.Derive();
            var request = new ToolExecutionRequest
            {
                CorrelationId = childContext.CorrelationId,
                CausationId = childContext.CausationId,
                Parameters = (JsonObject)(step.Parameters.DeepClone()),
            };
            result = await _invoker.InvokeAsync(tool, request, cancellationToken).ConfigureAwait(false);
            if (result.Success) return result;

            // Only retry transient transport/timeout failures.
            if (result.ErrorCode is not ("TIMEOUT" or "TRANSPORT_ERROR")) return result;
        }
        return result;
    }

    private async Task AuditAsync(ToolDescriptor tool, CorrelationContext context, GovernanceDecision decision, string approvalStatus, string policyOutcome, double ms, CancellationToken cancellationToken)
    {
        await _audit.WriteAsync(new AuditRecord
        {
            User = context.Principal.IsAgent ? null : context.Principal.Id,
            Agent = context.Principal.IsAgent ? context.Principal.AgentId : null,
            TenantId = context.TenantId,
            Tool = tool.Tool,
            ToolVersion = tool.Version,
            CorrelationId = context.CorrelationId,
            CausationId = context.CausationId,
            ExecutionMs = ms,
            RiskScore = decision.RiskScore,
            ApprovalStatus = approvalStatus,
            PolicyOutcome = policyOutcome,
        }, cancellationToken).ConfigureAwait(false);
    }

    private async Task<OrchestrationRun> FinalizeAsync(OrchestrationRun run, CorrelationContext context, CancellationToken cancellationToken)
    {
        if (run.Status is OrchestrationStatus.Completed or OrchestrationStatus.Failed)
        {
            run.CompletedUtc = DateTimeOffset.UtcNow;
            await _events.PublishAsync(new WorkflowCompleted
            {
                CorrelationId = context.CorrelationId, CausationId = context.CausationId, TenantId = context.TenantId,
                OrchestrationId = run.Id, Status = run.Status.ToString(),
            }, cancellationToken).ConfigureAwait(false);
        }
        return run;
    }
}
