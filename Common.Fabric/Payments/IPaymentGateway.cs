using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Payments
{
    public interface IPaymentGateway
    {
        Task<PaymentResult> ExecutePaymentAsync(PaymentRequest request, CancellationToken ct = default);
    }
}
