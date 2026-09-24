using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Fabric.Data.Repositories;

namespace Fabric.Data.Repositories.Impl
{
    public class VaultRepository : IVaultRepository
    {
        private readonly FabricDbContext _context;

        public VaultRepository(FabricDbContext context)
        {
            _context = context;
        }

        public async Task<VaultRecord?> GetByIdAsync(string koreId)
        {
            return await _context.Vaults.FirstOrDefaultAsync(v => v.Id == koreId);
        }

        public async Task<VaultRecord?> GetByNameAsync(string vaultName)
        {
            return await _context.Vaults.FirstOrDefaultAsync(v => 
                v.VaultName != null && v.VaultName.ToLower() == vaultName.ToLower());
        }

        public async Task<VaultRecord?> GetByIdOrNameAsync(string identifier)
        {
            if (string.IsNullOrWhiteSpace(identifier))
                return null;

            var vault = await _context.Vaults.FirstOrDefaultAsync(v => v.Id == identifier);
            if (vault != null)
                return vault;

            return await _context.Vaults.FirstOrDefaultAsync(v => 
                v.VaultName != null && v.VaultName.ToLower() == identifier.ToLower());
        }

        public async Task<VaultRecord> CreateAsync(VaultRecord vault)
        {
            _context.Vaults.Add(vault);
            await _context.SaveChangesAsync();
            return vault;
        }

        public async Task UpdateAsync(VaultRecord vault)
        {
            _context.Vaults.Update(vault);
            await _context.SaveChangesAsync();
        }

        public async Task<List<VaultRecord>> GetAllAsync()
        {
            return await _context.Vaults.ToListAsync();
        }

        public async Task<List<VaultRecord>> GetByOwnerIdAsync(string encryptedOwnerId)
        {
            return await _context.Vaults
                .Where(v => v.EncryptedOwnerId == encryptedOwnerId)
                .ToListAsync();
        }

        public async Task<bool> ExistsAsync(string koreId)
        {
            return await _context.Vaults.AnyAsync(v => v.Id == koreId);
        }

        public async Task DeleteAsync(string koreId)
        {
            var vault = await GetByIdAsync(koreId);
            if (vault != null)
            {
                _context.Vaults.Remove(vault);
                await _context.SaveChangesAsync();
            }
        }
    }
}
