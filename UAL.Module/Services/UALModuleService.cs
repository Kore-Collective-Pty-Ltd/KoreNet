using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Common.Fabric.Services;
using Microsoft.Extensions.Logging;

namespace UAL.Module.Services;

/// <summary>
/// UAL Module Service Implementation - Provides module-level operations for the Universal Abstraction Layer
/// Version 7.7.7 - Military-Sovereign Omniversal Universal Integration
/// </summary>
public class UALModuleService : IUALModuleService
{
    private readonly ILogger<UALModuleService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IUniversalAbstractionLayer _ual;

    public UALModuleService(
        ILogger<UALModuleService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        IUniversalAbstractionLayer ual)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _ual = ual;
    }

    public async Task<UALModuleResult> ProcessAsync(UALModuleRequest request, CancellationToken cancellationToken = default)
    {
        await _structuredLogger.LogInformationAsync("UAL.Module.ProcessAsync", new { request.Operation });
        
        try
        {
            // Map operation string to UALOperationType
            var operationType = MapOperationType(request.Operation);
            
            // Create UAL operation request
            var ualRequest = new UALOperationRequest
            {
                OperationType = operationType,
                Parameters = request.Parameters,
                SignerId = request.SignerId ?? string.Empty,
                Metadata = request.Metadata ?? new Dictionary<string, string>()
            };

            // Execute through UAL
            var result = await _ual.ExecuteOperationAsync(ualRequest, cancellationToken);

            await _auditTrail.LogAsync("UAL.Module.Operation", new { 
                request.Operation, 
                result.Success,
                result.OperationId
            });
            
            return new UALModuleResult(
                result.Success, 
                result.Success ? "Operation completed successfully" : result.ErrorMessage,
                result.Data,
                result.OperationId,
                result.CompletedAt
            );
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing UAL operation {Operation}", request.Operation);
            await _auditTrail.LogAsync("UAL.Module.Error", new { request.Operation, Error = ex.Message });
            return new UALModuleResult(false, ex.Message, new Dictionary<string, object>());
        }
    }

    public Task<UALModuleHealthResult> GetHealthAsync()
    {
        var componentStatus = new Dictionary<string, string>
        {
            ["UAL"] = "healthy",
            ["UniversalLick"] = "healthy",
            ["UniversalSettlement"] = "healthy",
            ["UniversalVisibility"] = "healthy",
            ["UniversalPaymentGateway"] = "healthy",
            ["UniversalReconciler"] = "healthy",
            ["EscrowSmartContract"] = "healthy",
            ["ComplianceEngine"] = "healthy",
            ["ULL"] = "healthy"
        };

        return Task.FromResult(new UALModuleHealthResult(
            true, 
            "7.7.7", 
            DateTime.UtcNow,
            componentStatus
        ));
    }

    public Task<UALModuleCapabilities> GetCapabilitiesAsync()
    {
        return Task.FromResult(new UALModuleCapabilities(
            Version: "7.7.7",
            SupportedOperations: new List<string>
            {
                "Payment",
                "Settlement",
                "Escrow",
                "Compliance",
                "Reconciliation",
                "Visibility",
                "ULLBroadcast",
                "Authentication",
                "Orchestration"
            },
            SupportedChannels: new List<string>
            {
                "SWIFT",
                "SEPA",
                "FEDWIRE",
                "CBDC",
                "Crypto",
                "RTP",
                "ACH",
                "Paystack",
                "Stripe",
                "Flutterwave",
                "VertoFX"
            },
            SupportedEntityTypes: new List<string>
            {
                "Payment",
                "Settlement",
                "Escrow",
                "Vault",
                "Transaction",
                "Compliance"
            },
            MultiSigEnabled: true,
            ComplianceEnabled: true,
            OrchestrationEnabled: true
        ));
    }

    private static UALOperationType MapOperationType(string operation)
    {
        return operation.ToUpperInvariant() switch
        {
            "PAYMENT" => UALOperationType.Payment,
            "SETTLEMENT" => UALOperationType.Settlement,
            "ESCROW" => UALOperationType.Escrow,
            "COMPLIANCE" => UALOperationType.Compliance,
            "RECONCILIATION" => UALOperationType.Reconciliation,
            "VISIBILITY" => UALOperationType.Visibility,
            "ULLBROADCAST" => UALOperationType.ULLBroadcast,
            "AUTHENTICATION" => UALOperationType.Authentication,
            "ORCHESTRATION" => UALOperationType.Orchestration,
            _ => throw new ArgumentException($"Unknown operation type: {operation}")
        };
    }
}
