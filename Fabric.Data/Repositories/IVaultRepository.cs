using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Fabric.Data.Data.Models;

namespace Fabric.Data.Repositories
{
    public interface IVaultRepository
    {
        Task<VaultRecord?> GetByIdAsync(string koreId);
        Task<VaultRecord?> GetByNameAsync(string vaultName);
        Task<VaultRecord?> GetByIdOrNameAsync(string identifier);
        Task<VaultRecord> CreateAsync(VaultRecord vault);
        Task UpdateAsync(VaultRecord vault);
        Task<List<VaultRecord>> GetAllAsync();
        Task<List<VaultRecord>> GetByOwnerIdAsync(string encryptedOwnerId);
        Task<bool> ExistsAsync(string koreId);
        Task DeleteAsync(string koreId);
    }
}
