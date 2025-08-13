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

        public async Task<VaultRecord?> GetByIdAsync(Guid id)
        {
            return await _context.Vaults.FirstOrDefaultAsync(v => v.Id == id);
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

        public async Task<bool> ExistsAsync(Guid id)
        {
            return await _context.Vaults.AnyAsync(v => v.Id == id);
        }

        public async Task DeleteAsync(Guid id)
        {
            var vault = await GetByIdAsync(id);
            if (vault != null)
            {
                _context.Vaults.Remove(vault);
                await _context.SaveChangesAsync();
            }
        }
    }
}
