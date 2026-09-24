using Fabric.Data.Protos.Omniversal;

namespace KoreOrchestrator.Module.Services;

public interface IOmniversalOrchestrationService
{
    Task<E2EPaymentResponse> ExecuteE2EPaymentAsync(E2EPaymentRequest request, CancellationToken ct = default);
    Task<PaymentStatusResponse> GetPaymentStatusAsync(PaymentStatusRequest request, CancellationToken ct = default);
    Task<KIPResyncResponse> ExecuteKIPResyncAsync(KIPResyncRequest request, CancellationToken ct = default);
    Task<ReportPackResponse> GenerateComprehensiveReportPackAsync(ReportPackRequest request, CancellationToken ct = default);
    Task<PersonaValidationResponse> ValidatePersonaAccessAsync(PersonaValidationRequest request, CancellationToken ct = default);
}

public interface IRouterIntegrationService
{
    Task<RouterDecisionResponse> GetOptimalRouteAsync(RouterDecisionRequest request, CancellationToken ct = default);
}

public interface IOracleIntegrationService
{
    Task<OracleEnrichmentResponse> EnrichEntityDataAsync(OracleEnrichmentRequest request, CancellationToken ct = default);
}

public interface ISettlementIntegrationService
{
    Task<SettlementOrderResponse> ExecuteSettlementAsync(SettlementOrderRequest request, CancellationToken ct = default);
}

public interface IEscrowIntegrationService
{
    Task<EscrowLockResponse> LockFundsAsync(EscrowLockRequest request, CancellationToken ct = default);
    Task<EscrowReleaseResponse> ReleaseFundsAsync(EscrowReleaseRequest request, CancellationToken ct = default);
}

public interface IULLIntegrationService
{
    Task<ULLBroadcastResponse> BroadcastEventAsync(ULLBroadcastRequest request, CancellationToken ct = default);
}

public interface IAIIntegrationService
{
    Task<AIAnalysisResponse> AnalyzeTransactionAsync(AIAnalysisRequest request, CancellationToken ct = default);
}

public interface IPersonaValidationService
{
    Task<PersonaValidationResponse> ValidatePersonaAsync(PersonaValidationRequest request, CancellationToken ct = default);
}

public interface IKIPWorkflowService
{
    Task<KIPResyncResponse> ExecuteKIPResyncAsync(KIPResyncRequest request, CancellationToken ct = default);
}

public interface IReportPackGenerationService
{
    Task<ReportPackResponse> GenerateReportPackAsync(ReportPackRequest request, CancellationToken ct = default);
}
