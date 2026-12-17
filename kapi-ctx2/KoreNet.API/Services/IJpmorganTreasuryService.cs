using System.Threading.Tasks;
using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    public interface IJpmorganTreasuryService
    {
        Task<JpmorganTreasuryPaymentOrderResult> SubmitPaymentOrderAsync(
            JpmorganTreasuryPaymentOrderRequest request);
    }
}
