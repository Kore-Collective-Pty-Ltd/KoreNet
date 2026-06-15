using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    public interface IWalletService
    {
        Task<WalletResponse> CreateAsync(WalletCreateRequest req, string? idempotencyKey, CancellationToken ct);
        Task<PaginatedResponse<WalletResponse>> ListAsync(int page, int perPage, WalletChain? chain, WalletStatus? status, CancellationToken ct);
        Task<WalletResponse?> GetAsync(Guid walletId, CancellationToken ct);
        Task<WalletResponse?> PatchAsync(Guid walletId, WalletPatchRequest req, CancellationToken ct);
    }
}
