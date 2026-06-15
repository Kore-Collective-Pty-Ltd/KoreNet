using System.Threading.Tasks;
using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    public interface IWellsFargoAchService
    {
        Task<WellsFargoAchDirectDebitResult> SubmitDirectDebitAsync(WellsFargoAchDirectDebitRequest request);
        Task<WellsFargoAchPaymentStatusResult> GetPaymentStatusAsync(WellsFargoAchPaymentStatusRequest request);
        Task<WellsFargoAchBatchResult> SubmitBatchPaymentAsync(WellsFargoAchBatchRequest request);
        Task<WellsFargoVaultToAccountResult> TransferVaultToAccountAsync(WellsFargoVaultToAccountRequest request);
        Task HandleWebhookAsync(WellsFargoAchWebhookPayload payload);
        Task<bool> ValidateAccountAsync(string accountNumber, string routingNumber);
        Task<bool> ReturnPaymentAsync(string paymentId, string returnReasonCode);
    }
}
