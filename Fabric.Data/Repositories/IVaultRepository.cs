using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Fabric.Data.Data.Models;

namespace Fabric.Data.Repositories
{
    public interface IVaultRepository
    {
        Task<VaultRecord?> GetByIdAsync(Guid id);
        Task<VaultRecord> CreateAsync(VaultRecord vault);
        Task UpdateAsync(VaultRecord vault);
        Task<List<VaultRecord>> GetAllAsync();
        Task<List<VaultRecord>> GetByOwnerIdAsync(string encryptedOwnerId);
        Task<bool> ExistsAsync(Guid id);
        Task DeleteAsync(Guid id);
    }
}
