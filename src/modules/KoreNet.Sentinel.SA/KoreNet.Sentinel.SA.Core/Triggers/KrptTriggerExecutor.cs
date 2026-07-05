using Microsoft.Extensions.Logging;

namespace KoreNet.Sentinel.SA.Core.Triggers;

public interface IKrptTriggerExecutor
{
    Task<KrptTriggerResult> ExecuteAsync(KrptTriggerRequest request, CancellationToken ct = default);
}

public sealed class KrptTriggerExecutor : IKrptTriggerExecutor
{
    private readonly ILogger<KrptTriggerExecutor> _logger;

    public KrptTriggerExecutor(ILogger<KrptTriggerExecutor> logger)
    {
        _logger = logger;
    }

    public async Task<KrptTriggerResult> ExecuteAsync(KrptTriggerRequest request, CancellationToken ct = default)
    {
        var correlationId = string.IsNullOrEmpty(request.CorrelationId)
            ? Guid.CreateVersion7().ToString() : request.CorrelationId;

        _logger.LogInformation(
            "KRPT trigger executing: {TriggerId}, actor={Actor}, correlation={CorrelationId}, requiresApproval={RequiresApproval}",
            request.TriggerId, request.Actor, correlationId, request.RequiresApproval);

        if (request.RequiresApproval)
        {
            _logger.LogInformation("KRPT trigger {TriggerId} requires approval (policy: {PolicyKey})",
                request.TriggerId, request.ApprovalPolicyKey);
        }

        var result = request.TriggerId switch
        {
            KrptTriggerDefinitions.RunTransaction => await ExecuteRunTransaction(request, correlationId, ct),
            KrptTriggerDefinitions.RunSweep => await ExecuteRunSweep(request, correlationId, ct),
            KrptTriggerDefinitions.CaseOpen => await ExecuteCaseOpen(request, correlationId, ct),
            KrptTriggerDefinitions.CaseEscalateBankPosting => await ExecuteCaseEscalate(request, correlationId, ct),
            KrptTriggerDefinitions.HoldClassifyCompliance => await ExecuteHoldClassify(request, correlationId, ct),
            KrptTriggerDefinitions.ChannelRefreshInternal => await ExecuteChannelRefresh(request, correlationId, ct),
            _ => new KrptTriggerResult
            {
                TriggerId = request.TriggerId, Success = false,
                Status = "UNKNOWN_TRIGGER", Details = $"Unknown trigger: {request.TriggerId}",
                CorrelationId = correlationId
            }
        };

        _logger.LogInformation("KRPT trigger {TriggerId} completed: status={Status}, success={Success}",
            request.TriggerId, result.Status, result.Success);

        return result;
    }

    private Task<KrptTriggerResult> ExecuteRunTransaction(KrptTriggerRequest req, string correlationId, CancellationToken ct)
    {
        var txnId = req.Parameters.GetValueOrDefault("transactionId", "");
        return Task.FromResult(new KrptTriggerResult
        {
            TriggerId = req.TriggerId, Success = true,
            Status = "DISPATCHED",
            Details = $"Remediation dispatched for transaction {txnId}",
            OutputLinks = new Dictionary<string, string>
            {
                ["api_endpoint"] = $"/sa/remediation/run",
                ["transaction_id"] = txnId
            },
            CorrelationId = correlationId
        });
    }

    private Task<KrptTriggerResult> ExecuteRunSweep(KrptTriggerRequest req, string correlationId, CancellationToken ct)
    {
        var scope = req.Parameters.GetValueOrDefault("scope", "all_time");
        return Task.FromResult(new KrptTriggerResult
        {
            TriggerId = req.TriggerId, Success = true,
            Status = "DISPATCHED",
            Details = $"Sweep dispatched with scope={scope}",
            OutputLinks = new Dictionary<string, string>
            {
                ["api_endpoint"] = "/sa/remediation/sweep",
                ["scope"] = scope
            },
            CorrelationId = correlationId
        });
    }

    private Task<KrptTriggerResult> ExecuteCaseOpen(KrptTriggerRequest req, string correlationId, CancellationToken ct)
    {
        return Task.FromResult(new KrptTriggerResult
        {
            TriggerId = req.TriggerId, Success = true,
            Status = "DISPATCHED",
            Details = "Case creation dispatched",
            OutputLinks = new Dictionary<string, string> { ["api_endpoint"] = "/cases/create" },
            CorrelationId = correlationId
        });
    }

    private Task<KrptTriggerResult> ExecuteCaseEscalate(KrptTriggerRequest req, string correlationId, CancellationToken ct)
    {
        var caseId = req.Parameters.GetValueOrDefault("caseId", "");
        return Task.FromResult(new KrptTriggerResult
        {
            TriggerId = req.TriggerId, Success = true,
            Status = "APPROVAL_REQUIRED",
            Details = $"Bank posting escalation for case {caseId} requires approval",
            OutputLinks = new Dictionary<string, string>
            {
                ["api_endpoint"] = $"/cases/{caseId}/escalate/bank-posting",
                ["approval_required"] = "true"
            },
            CorrelationId = correlationId
        });
    }

    private Task<KrptTriggerResult> ExecuteHoldClassify(KrptTriggerRequest req, string correlationId, CancellationToken ct)
    {
        return Task.FromResult(new KrptTriggerResult
        {
            TriggerId = req.TriggerId, Success = true,
            Status = "DISPATCHED",
            Details = "Compliance hold classification dispatched",
            OutputLinks = new Dictionary<string, string> { ["api_endpoint"] = "/compliance/holds/classify" },
            CorrelationId = correlationId
        });
    }

    private Task<KrptTriggerResult> ExecuteChannelRefresh(KrptTriggerRequest req, string correlationId, CancellationToken ct)
    {
        return Task.FromResult(new KrptTriggerResult
        {
            TriggerId = req.TriggerId, Success = true,
            Status = "APPROVAL_REQUIRED",
            Details = "Internal channel refresh requires approval (safe internal operation only)",
            OutputLinks = new Dictionary<string, string>
            {
                ["api_endpoint"] = "/channel/refresh",
                ["approval_required"] = "true",
                ["note"] = "Internal cache only - no bank mutation"
            },
            CorrelationId = correlationId
        });
    }
}
