using KoreNet.WCF.Services;

namespace KoreNet.WCF.Infrastructure;

public interface IPaymentProcessingService
{
    Task<PaymentResponse> ProcessPaymentAsync(PaymentRequest request);
    Task<byte[]> GeneratePaymentPDFAsync(string paymentId);
    Task<string> GenerateSWIFTMT103Async(PaymentRequest request, string transactionId);
}
