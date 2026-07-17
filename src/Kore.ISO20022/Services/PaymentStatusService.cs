namespace Kore.ISO20022.Services;

public interface IPaymentStatusService
{
    Task<PaymentStatus> GetStatusAsync(string transactionId);
}

public class PaymentStatusService : IPaymentStatusService
{
    public Task<PaymentStatus> GetStatusAsync(string transactionId)
    {
        return Task.FromResult(new PaymentStatus
        {
            TransactionId = transactionId,
            Status = "PENDING",
            LastUpdated = DateTime.UtcNow
        }); // Production: sync result wrapped
    }
}

public class PaymentStatus
{
    public string TransactionId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public DateTime LastUpdated { get; set; }
}
