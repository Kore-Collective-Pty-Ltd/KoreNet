using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Microsoft.Extensions.Logging;

namespace KoreSettlement.Module.Services;

public class KoreSettlementService : IKoreSettlementService
{
    private readonly ILogger<KoreSettlementService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;

    public KoreSettlementService(
        ILogger<KoreSettlementService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
    }

    public async Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default)
    {
        await _structuredLogger.LogInformationAsync("KoreSettlement.ProcessAsync", new { request.Operation });
        
        try
        {
            // TRUTH CONTROL: this entrypoint previously returned "Operation completed
            // successfully" for ANY operation with no processing having occurred — a
            // canned success. A completion claim requires a settlement-truth decision
            // record; none can exist here because no execution channel is wired.
            // Fail closed and report the missing dependency truthfully.
            var decision = Common.Fabric.SettlementTruth.PaymentTruthControls.EvaluateCompletionClaim(
                scope: "CompletionClaim",
                paymentIdentity: request.Operation ?? "unknown",
                evidenceRef: string.Empty,
                decider: "KORE_SETTLEMENT_MODULE",
                suppliedDecision: null);

            await _auditTrail.LogAsync("KoreSettlement.Operation.Blocked", new
            {
                request.Operation,
                Success = false,
                decision.DecisionRecordId,
                Decision = decision.Decision.ToString(),
                decision.RuleId,
                decision.RuleVersion,
                decision.Reason
            });

            var result = new Dictionary<string, object>
            {
                ["decisionRecordId"] = decision.DecisionRecordId,
                ["decision"] = decision.Decision.ToString(),
                ["ruleId"] = decision.RuleId,
                ["ruleVersion"] = decision.RuleVersion,
                ["nextAuthorisedAction"] = decision.NextAuthorisedAction,
                ["timestamp"] = DateTime.UtcNow
            };

            return new ServiceResult(false,
                $"blocked: settlement-execution-pipeline — operation '{request.Operation}' has no execution channel or decision record; it is not claimed complete. Next authorised action: {decision.NextAuthorisedAction}.",
                result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing operation {Operation}", request.Operation);
            await _auditTrail.LogAsync("KoreSettlement.Error", new { request.Operation, Error = ex.Message });
            return new ServiceResult(false, ex.Message, new Dictionary<string, object>());
        }
    }

    public Task<HealthCheckResult> GetHealthAsync()
    {
        return Task.FromResult(new HealthCheckResult(true, "7.7.7", DateTime.UtcNow));
    }
}
