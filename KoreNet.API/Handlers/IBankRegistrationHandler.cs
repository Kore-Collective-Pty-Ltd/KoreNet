using System;
using System.Threading.Tasks;

namespace KoreNet.API.Handlers
{
    public interface IBankRegistrationHandler
    {
        Task<string> CreateInstitutionalVaultAsync(string ownerId, double initialBalance, string vaultType, string jurisdiction, int multiSigThreshold, string[] authorizedSigners, double weeklyLimit, string regulatoryComplianceLevel);
        Task<object> CreateSovereignVaultAsync(string ownerId, double initialBalance, string jurisdiction, int multiSigThreshold, string[] authorizedSigners, double weeklyLimit, bool generateCallableBond);
<<<<<<< HEAD
        Task<string> RegisterBankAccountAsync(string vaultId, string bankName, string swiftCode, string routingNumber, string iban, string accountNumber, string[] authorizedSigners, string jurisdiction);
        Task<object> ValidateJurisdictionComplianceAsync(string vaultId, string jurisdiction, string operationType, double amount);
        Task<object> GenerateCallableInsuranceBondAsync(string vaultId, string jurisdiction, double vaultBalance);
=======
        Task<string> RegisterBankAccountAsync(Guid vaultId, string bankName, string swiftCode, string routingNumber, string iban, string accountNumber, string[] authorizedSigners, string jurisdiction);
        Task<object> ValidateJurisdictionComplianceAsync(Guid vaultId, string jurisdiction, string operationType, double amount);
        Task<object> GenerateCallableInsuranceBondAsync(Guid vaultId, string jurisdiction, double vaultBalance);
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
    }
}
