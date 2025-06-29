using System;
using System.Threading.Tasks;
using Fabric.Data.Data.Models;
namespace Fabric.Data.Repositories
{
    public interface IVaultRepository
    {
        Task<VaultRecord> GetAsync(Guid vaultId);
        Task UpdateAsync(VaultRecord vault);
        Task<VaultRecord> CreateAsync(VaultRecord vault);
        Task<bool> DeleteAsync(Guid vaultId);
    }
}
