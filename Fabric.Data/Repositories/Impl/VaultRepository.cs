using System;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
namespace Fabric.Data.Repositories.Impl
{
    public class VaultRepository : IVaultRepository
    {
        private readonly FabricDbContext _db;
        public VaultRepository(FabricDbContext db) => _db = db;
        
        public async Task<VaultRecord> GetAsync(Guid vaultId) => await _db.Vaults.FindAsync(vaultId);
        
        public async Task UpdateAsync(VaultRecord vault)
        {
            _db.Vaults.Update(vault);
            await _db.SaveChangesAsync();
        }

        public async Task<VaultRecord> CreateAsync(VaultRecord vault)
        {
            _db.Vaults.Add(vault);
            await _db.SaveChangesAsync();
            return vault;
        }

        public async Task<bool> DeleteAsync(Guid vaultId)
        {
            var vault = await _db.Vaults.FindAsync(vaultId);
            if (vault == null) return false;
            
            _db.Vaults.Remove(vault);
            await _db.SaveChangesAsync();
            return true;
        }
    }
}
