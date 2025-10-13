using Fabric.Data.Data.Models;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface ITreasuryTransferService
    {
        Task<TreasuryTransfer> CreateTransferAsync(TreasuryTransfer transfer);
        Task<TreasuryTransfer?> GetTransferAsync(string transferId);
        Task<TreasuryTransfer> UpdateTransferStatusAsync(string transferId, string status, string? providerReference = null, string? errorMessage = null);
    }
}
