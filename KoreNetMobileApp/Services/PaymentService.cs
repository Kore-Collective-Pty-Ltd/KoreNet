using KoreNetMobileApp.Models;

namespace KoreNetMobileApp.Services;

public class PaymentService : IPaymentService
{
    private readonly IKoreNetApiService _apiService;
    private readonly IPdfGenerationService _pdfService;

    public PaymentService(IKoreNetApiService apiService, IPdfGenerationService pdfService)
    {
        _apiService = apiService;
        _pdfService = pdfService;
    }

    public async Task<List<Payment>> GetAllPaymentsAsync()
    {
        var response = await _apiService.GetPaymentsAsync();
        return response.Success && response.Data != null ? response.Data : new List<Payment>();
    }

    public async Task<Payment?> CreatePaymentAsync(Guid fromVaultId, string toAddress, decimal amount, string currency, string type)
    {
        var payment = new Payment
        {
            FromVaultId = fromVaultId,
            ToAddress = toAddress,
            Amount = amount,
            Currency = currency,
            Type = type,
            Status = "Pending",
            CreatedAt = DateTime.UtcNow
        };

        var response = await _apiService.CreatePaymentAsync(payment);
        
        if (response.Success && response.Data != null)
        {
            var pdfUrl = await GeneratePaymentPdfAsync(response.Data);
            if (!string.IsNullOrEmpty(pdfUrl))
            {
                response.Data.PdfUrl = pdfUrl;
            }
            return response.Data;
        }
        
        return null;
    }

    public async Task<Payment?> GetPaymentByIdAsync(Guid paymentId)
    {
        var payments = await GetAllPaymentsAsync();
        return payments.FirstOrDefault(p => p.Id == paymentId);
    }

    public async Task<string?> GeneratePaymentPdfAsync(Payment payment)
    {
        try
        {
            return await _pdfService.GeneratePaymentProofPdfAsync(payment);
        }
        catch
        {
            return null;
        }
    }

    public async Task<bool> ApprovePaymentAsync(Guid paymentId)
    {
        var payment = await GetPaymentByIdAsync(paymentId);
        if (payment == null) return false;

        payment.Status = "Approved";
        var response = await _apiService.UpdatePaymentAsync(payment);
        return response.Success;
    }
}
