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

<<<<<<< HEAD
        public async Task<BankAccountPairing> GetByIdAsync(string koreId)
        {
            return await _context.BankAccountPairings
                .Include(b => b.Vault)
                .FirstOrDefaultAsync(b => b.Id == koreId);
        }

        public async Task<BankAccountPairing> GetByVaultIdAsync(string vaultKoreId)
        {
            return await _context.BankAccountPairings
                .Include(b => b.Vault)
                .FirstOrDefaultAsync(b => b.VaultId == vaultKoreId);
=======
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
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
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

<<<<<<< HEAD
        public async Task<bool> DeleteAsync(string koreId)
        {
            var pairing = await GetByIdAsync(koreId);
=======
        public async Task<bool> DeleteAsync(Guid id)
        {
            var pairing = await GetByIdAsync(id);
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
            if (pairing == null) return false;

            _context.BankAccountPairings.Remove(pairing);
            await _context.SaveChangesAsync();
            return true;
        }

        public async Task<bool> ValidateSwiftCodeAsync(string swiftCode)
        {
<<<<<<< HEAD
            return !string.IsNullOrEmpty(swiftCode) &&
                   swiftCode.Length >= 8 &&
=======
            return !string.IsNullOrEmpty(swiftCode) && 
                   swiftCode.Length >= 8 && 
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
                   swiftCode.Length <= 11 &&
                   swiftCode.All(char.IsLetterOrDigit);
        }

        public async Task<bool> ValidateRoutingNumberAsync(string routingNumber)
        {
<<<<<<< HEAD
            return !string.IsNullOrEmpty(routingNumber) &&
=======
            return !string.IsNullOrEmpty(routingNumber) && 
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
                   routingNumber.Length == 9 &&
                   routingNumber.All(char.IsDigit);
        }
    }
}
