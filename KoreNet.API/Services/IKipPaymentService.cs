using System.Collections.Generic;
using System.Threading.Tasks;
using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    public interface IKipPaymentService
    {
        Task<KipPaymentExecutionResult> ExecutePaymentAsync(KipPaymentExecutionRequest request);
        Task<PaymentStatusResponse> GetPaymentStatusAsync(string paymentId);
        Task<GlobalKipResyncResult> ExecuteGlobalResyncAsync();
        Task<List<PaymentStatusResponse>> GetAllPaymentsAsync();
    }
}
