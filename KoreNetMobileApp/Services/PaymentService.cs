using KoreNetMobileApp.Models;
using KoreNetMobileApp.Services.Api;

namespace KoreNetMobileApp.Services;

public class PaymentService : IPaymentService
{
    private readonly IKoreNetApiService _apiService;

    public PaymentService(IKoreNetApiService apiService)
    {
        _apiService = apiService;
    }

    public async Task<List<Payment>> GetAllPaymentsAsync(CancellationToken cancellationToken = default)
    {
        var result = await _apiService.GetPaymentsAsync(cancellationToken);
        if (!result.Success || result.Data is null)
            throw new InvalidOperationException(result.Error?.UserMessage ?? "Payments unavailable.");
        return result.Data;
    }

    public async Task<Payment?> GetPaymentByIdAsync(Guid paymentId, CancellationToken cancellationToken = default)
    {
        var result = await _apiService.GetPaymentByIdAsync(paymentId, cancellationToken);
        return result.Success ? result.Data : null;
    }

    /// <summary>
    /// Submits the draft with its stable idempotency scope. No client-side
    /// status is set on the instruction — the backend owns lifecycle. No
    /// client-generated "proof" is produced here: receipts are server-issued
    /// and downloaded via the document service.
    /// </summary>
    public Task<ApiResult<Payment>> CreatePaymentAsync(PaymentDraft draft, CancellationToken cancellationToken = default)
    {
        var payment = new Payment
        {
            KoreId = draft.DraftId,
            FromVaultId = draft.FromVaultId,
            ToAddress = draft.ToAddress,
            Amount = draft.Amount,
            Currency = draft.Currency,
            Type = draft.PaymentType
        };
        return _apiService.CreatePaymentAsync(payment, draft.IdempotencyScope, cancellationToken);
    }

    /// <summary>
    /// Approves via the dedicated decision endpoint with its own idempotency
    /// scope — the old code path simply PUT a client-mutated status string,
    /// which neither records an approver nor enforces maker/checker.
    /// </summary>
    public Task<ApiResult<object>> ApprovePaymentAsync(Guid paymentId, string idempotencyScope,
        CancellationToken cancellationToken = default) =>
        _apiService.ApprovePaymentAsync(paymentId, idempotencyScope, cancellationToken);
}
