using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Fabric.Data.Data.Models;

namespace Fabric.Data.Repositories
{
    public interface IBankAccountPairingRepository
    {
        Task<BankAccountPairing> CreateAsync(BankAccountPairing pairing);
        Task<BankAccountPairing> GetByIdAsync(Guid id);
        Task<BankAccountPairing> GetByVaultIdAsync(Guid vaultId);
        Task<List<BankAccountPairing>> GetByJurisdictionAsync(JurisdictionType jurisdiction);
        Task<BankAccountPairing> UpdateAsync(BankAccountPairing pairing);
        Task<bool> DeleteAsync(Guid id);
        Task<bool> ValidateSwiftCodeAsync(string swiftCode);
        Task<bool> ValidateRoutingNumberAsync(string routingNumber);
    }
}
