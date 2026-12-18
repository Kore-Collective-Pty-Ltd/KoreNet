using KoreNet.API.Models;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface ICreditLineActivationService
    {
        Task<CreditLineActivationResult> ActivateCreditLineAsync(CreditLineActivationRequest request);
        Task<BulkCreditLineActivationResult> ActivateMultipleCreditLinesAsync(BulkCreditLineActivationRequest request);
        Task<CreditLineStatusResult> GetCreditLineStatusAsync(CreditLineStatusRequest request);
        Task<byte[]> GenerateActivationCertificatePdfAsync(CreditLineActivationResult result);
    }
}
