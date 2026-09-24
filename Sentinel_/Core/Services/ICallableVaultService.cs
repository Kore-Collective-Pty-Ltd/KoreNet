using Sentinel.Core.Models;

namespace Sentinel.Core.Services
{
    public interface ICallableVaultService
    {
        Task<CallableVault> CreateCallableVaultAsync(VIPVaultCreationRequest request);
        Task<CallableInsuranceBond> IssueCallableInsuranceBondAsync(string vaultId, decimal amount, string custodian);
        Task<string> GenerateVaultManagementUrlAsync(string vaultId, string vipEmail);
        Task<bool> ValidateVIPOwnershipAsync(string vaultId, string vipEmail);
        Task<VaultLedger> GenerateVaultLedgerAsync(decimal amount, string purpose);
        
        Task<KESFEscrowResult> InitializeKESFEscrowAsync(KESFEscrowRequest request);
        Task<KESFEscrowResult> ValidateEscrowConditionsAsync(string escrowId, List<EscrowCondition> conditions);
        Task<KESFEscrowResult> ProcessEscrowReleaseAsync(string escrowId, List<ReleaseSignature> releaseSignatures);
        
        Task<PromissoryBond> IssuePromissoryBondAsync(PromissoryBondRequest request);
        Task<string> GeneratePromissoryBondCertificateAsync(PromissoryBond bond);
    }
}
