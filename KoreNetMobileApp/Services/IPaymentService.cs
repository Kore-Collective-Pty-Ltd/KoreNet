using KoreNetMobileApp.Models;
using KoreNetMobileApp.Services.Api;

namespace KoreNetMobileApp.Services;

public interface IPaymentService
{
    Task<List<Payment>> GetAllPaymentsAsync(CancellationToken cancellationToken = default);
    Task<Payment?> GetPaymentByIdAsync(Guid paymentId, CancellationToken cancellationToken = default);

    /// <summary>
    /// Submit a composed payment. The draft's stable idempotency scope makes
    /// resubmission safe; an Indeterminate result means "do not resubmit —
    /// refresh status", it is never safe to assume failure.
    /// </summary>
    Task<ApiResult<Payment>> CreatePaymentAsync(PaymentDraft draft, CancellationToken cancellationToken = default);

    /// <summary>Approval goes through the backend decision endpoint — never a client-side status write.</summary>
    Task<ApiResult<object>> ApprovePaymentAsync(Guid paymentId, string idempotencyScope,
        CancellationToken cancellationToken = default);
}
