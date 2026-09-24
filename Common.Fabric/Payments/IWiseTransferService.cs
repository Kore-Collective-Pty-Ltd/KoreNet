using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Payments
{
    public interface IWiseTransferService
    {
        Task<WiseTransferResult> ExecuteGbpAsync(WiseBeneficiaryRequest req, CancellationToken ct = default);
    }
}
