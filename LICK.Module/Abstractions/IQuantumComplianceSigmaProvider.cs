using System.Threading;
using System.Threading.Tasks;

namespace LICK.Module.Abstractions
{
    public interface IQuantumComplianceSigmaProvider
    {
        double GetSigma(string scope);

        Task<double> GetSigmaAsync(CancellationToken ct = default);
    }
}
