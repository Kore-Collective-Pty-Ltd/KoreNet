using System.Threading;
using System.Threading.Tasks;

namespace LICK.Module.Abstractions
{
    public interface IQuantumComplianceSigmaProvider
    {
        Task<double> GetSigmaAsync(CancellationToken ct = default);
    }
}
