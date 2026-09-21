namespace PaymentReconciliation.Module.Services;

public sealed class PaymentReconciliationUnavailableException : InvalidOperationException
{
    public PaymentReconciliationUnavailableException()
        : base("Payment reconciliation backend is unavailable.")
    {
    }
}