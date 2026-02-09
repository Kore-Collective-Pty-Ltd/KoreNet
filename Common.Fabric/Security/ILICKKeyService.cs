using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Security
{
    public interface ILickKeyService
    {
        Task<string> GetLickKeyAsync(string signerId, CancellationToken ct = default);
    }
}
