using KoreNetMobileApp.Models;

namespace KoreNetMobileApp.Services;

public interface IPaymentService
{
    Task<List<Payment>> GetAllPaymentsAsync();
    Task<Payment?> CreatePaymentAsync(Guid fromVaultId, string toAddress, decimal amount, string currency, string type);
    Task<Payment?> GetPaymentByIdAsync(Guid paymentId);
    Task<string?> GeneratePaymentPdfAsync(Payment payment);
    Task<bool> ApprovePaymentAsync(Guid paymentId);
}
