namespace PaymentReconciliation.Module.Services;

public interface IPaymentReconciliationBackendReadiness
{
    Task<BackendReadinessResult> CheckAsync(CancellationToken cancellationToken = default);
}

public sealed record BackendReadinessResult(bool IsReady, string Reason);