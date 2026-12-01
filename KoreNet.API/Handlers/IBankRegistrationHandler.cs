using System;

using System.Threading.Tasks;



namespace KoreNet.API.Handlers

{

    public interface IBankRegistrationHandler

    {

        Task<string> CreateInstitutionalVaultAsync(string ownerId, double initialBalance, string vaultType, string jurisdiction, int multiSigThreshold, string[] authorizedSigners, double weeklyLimit, string regulatoryComplianceLevel);

        Task<object> CreateSovereignVaultAsync(string ownerId, double initialBalance, string jurisdiction, int multiSigThreshold, string[] authorizedSigners, double weeklyLimit, bool generateCallableBond);

        Task<string> RegisterBankAccountAsync(string vaultId, string bankName, string swiftCode, string routingNumber, string iban, string accountNumber, string[] authorizedSigners, string jurisdiction);
        /// <summary>Records external bank-side acceptance for an internally provisioned pairing. Only a real bank confirmation may call this; IsActive alone is not bank acceptance.</summary>
        Task<bool> RecordBankAcceptanceAsync(string pairingId, string acceptanceEvidence);

        Task<object> ValidateJurisdictionComplianceAsync(string vaultId, string jurisdiction, string operationType, double amount);

        Task<object> GenerateCallableInsuranceBondAsync(string vaultId, string jurisdiction, double vaultBalance);

    }

}

