using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Payments.Adapters.Wise
{
    public interface IWisePaymentsPort
    {
        Task<PaymentResult> ExecuteWiseAsync(PaymentRequest request, CancellationToken ct = default);
    }
}
