using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Models;

namespace KoreNet.API.Services;

/// <summary>
/// </summary>
public interface IEscrowSmartContractService
{
    Task<EscrowLockResponse> LockFundsAsync(EscrowLockRequest request, CancellationToken ct = default);
    Task<EscrowReleaseResponse> ReleaseFundsAsync(EscrowReleaseRequest request, CancellationToken ct = default);
    Task<EscrowLockResponse> CreateEscrowAsync(global::Common.Fabric.Services.CreateEscrowRequest request, CancellationToken ct = default);
    Task<EscrowReleaseResponse> ReleaseEscrowAsync(string escrowId, CancellationToken ct = default);
    Task<bool> HealthCheckAsync(CancellationToken ct = default);
}
