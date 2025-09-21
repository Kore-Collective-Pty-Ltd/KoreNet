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
    public class BankAccountPairingRepository : IBankAccountPairingRepository
    {
        private readonly FabricDbContext _context;

        public BankAccountPairingRepository(FabricDbContext context)
        {
            _context = context;
        }

        public async Task<BankAccountPairing> CreateAsync(BankAccountPairing pairing)
        {
            _context.BankAccountPairings.Add(pairing);
            await _context.SaveChangesAsync();
            return pairing;
        }

        public async Task<BankAccountPairing> GetByIdAsync(string koreId)
        {
            if (Guid.TryParse(koreId, out var guidId))
            {
                return await _context.BankAccountPairings
                    .Include(b => b.Vault)
                    .FirstOrDefaultAsync(b => b.Id == guidId);
            }
            return null;
        }

        public async Task<BankAccountPairing> GetByVaultIdAsync(string vaultKoreId)
        {
            if (Guid.TryParse(vaultKoreId, out var guidVaultId))
            {
                return await _context.BankAccountPairings
                    .Include(b => b.Vault)
                    .FirstOrDefaultAsync(b => b.VaultId == guidVaultId);
            }
            return null;
        }

        public async Task<BankAccountPairing> GetByIdAsync(Guid id)
        {
            return await _context.BankAccountPairings
                .Include(b => b.Vault)
                .FirstOrDefaultAsync(b => b.Id == id);
        }

        public async Task<BankAccountPairing> GetByVaultIdAsync(Guid vaultId)
        {
            return await _context.BankAccountPairings
                .Include(b => b.Vault)
                .FirstOrDefaultAsync(b => b.VaultId == vaultId);
        }

        public async Task<List<BankAccountPairing>> GetByJurisdictionAsync(JurisdictionType jurisdiction)
        {
            return await _context.BankAccountPairings
                .Include(b => b.Vault)
                .Where(b => b.Jurisdiction == jurisdiction)
                .ToListAsync();
        }

        public async Task<BankAccountPairing> UpdateAsync(BankAccountPairing pairing)
        {
            pairing.LastModified = DateTime.UtcNow;
            _context.BankAccountPairings.Update(pairing);
            await _context.SaveChangesAsync();
            return pairing;
        }

        public async Task<bool> DeleteAsync(string koreId)
        {
            var pairing = await GetByIdAsync(koreId);
            if (pairing == null) return false;

            _context.BankAccountPairings.Remove(pairing);
            await _context.SaveChangesAsync();
            return true;
        }

        public async Task<bool> DeleteAsync(Guid id)
        {
            var pairing = await GetByIdAsync(id);
            if (pairing == null) return false;

            _context.BankAccountPairings.Remove(pairing);
            await _context.SaveChangesAsync();
            return true;
        }

        public async Task<bool> ValidateSwiftCodeAsync(string swiftCode)
        {
            return !string.IsNullOrEmpty(swiftCode) && 
                   swiftCode.Length >= 8 && 
                   swiftCode.Length <= 11 &&
                   swiftCode.All(char.IsLetterOrDigit);
        }

        public async Task<bool> ValidateRoutingNumberAsync(string routingNumber)
        {
            return !string.IsNullOrEmpty(routingNumber) && 
                   routingNumber.Length == 9 &&
                   routingNumber.All(char.IsDigit);
        }
    }
}
