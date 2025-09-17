using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Common.Fabric.Models;

namespace Common.Fabric.Compliance
{
    public interface IRegulatoryComplianceService
    {
<<<<<<< HEAD
        Task<bool> ValidateJurisdictionComplianceAsync(JurisdictionType jurisdiction, string operationType, double amount, string vaultId);
        Task<List<string>> GetComplianceIssuesAsync(JurisdictionType jurisdiction, string operationType, double amount, string vaultId);
=======
        Task<bool> ValidateJurisdictionComplianceAsync(JurisdictionType jurisdiction, string operationType, double amount, Guid vaultId);
        Task<List<string>> GetComplianceIssuesAsync(JurisdictionType jurisdiction, string operationType, double amount, Guid vaultId);
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
        Task<bool> ValidateSARBComplianceAsync(double amount, double weeklyLimit);
        Task<bool> ValidateIthalaBankComplianceAsync(double amount, double weeklyLimit);
        Task<bool> ValidateBarclaysComplianceAsync(string operationType, double amount);
        Task<bool> ValidateInternationalComplianceAsync(JurisdictionType jurisdiction, double amount);
<<<<<<< HEAD
        Task<bool> ValidateTreasuryPidCodeAsync(string pidCode, string operation, double amount, string currency);
        Task<bool> ValidateSasfinTreasuryDissolutionAsync(double amount, string currency, string[] pidCodes);
=======
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
        Task LogComplianceEventAsync(JurisdictionType jurisdiction, string operationType, object details);
    }
}
