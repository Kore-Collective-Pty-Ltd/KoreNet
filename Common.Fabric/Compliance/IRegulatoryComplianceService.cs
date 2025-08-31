using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Common.Fabric.Models;
using Common.Fabric.Validators;

namespace Common.Fabric.Compliance
{
    public interface IRegulatoryComplianceService
    {
        Task<bool> ValidateJurisdictionComplianceAsync(JurisdictionType jurisdiction, string operationType, double amount, string vaultId);
        Task<List<string>> GetComplianceIssuesAsync(JurisdictionType jurisdiction, string operationType, double amount, string vaultId);
        Task<bool> ValidateSARBComplianceAsync(double amount, double weeklyLimit);
        Task<bool> ValidateIthalaBankComplianceAsync(double amount, double weeklyLimit);
        Task<bool> ValidateBarclaysComplianceAsync(string operationType, double amount);
en commit all
        Task<bool> ValidateInternationalComplianceAsync(JurisdictionType jurisdiction, double amount);
        Task<ComplianceValidationResult> ValidateTransactionAsync(string transactionId, decimal amount, string currency, string jurisdiction);
        Task LogComplianceEventAsync(JurisdictionType jurisdiction, string operationType, object details);
    }
}
