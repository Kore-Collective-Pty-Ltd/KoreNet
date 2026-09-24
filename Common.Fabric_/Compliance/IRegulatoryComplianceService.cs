using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Common.Fabric.Models;

namespace Common.Fabric.Compliance
{
    public interface IRegulatoryComplianceService
    {
        Task<bool> ValidateJurisdictionComplianceAsync(JurisdictionType jurisdiction, string operationType, double amount, string vaultId);
        Task<List<string>> GetComplianceIssuesAsync(JurisdictionType jurisdiction, string operationType, double amount, string vaultId);
        Task<bool> ValidateSARBComplianceAsync(double amount, double weeklyLimit);
        Task<bool> ValidateIthalaBankComplianceAsync(double amount, double weeklyLimit);
        Task<bool> ValidateBarclaysComplianceAsync(string operationType, double amount);
        Task<bool> ValidateInternationalComplianceAsync(JurisdictionType jurisdiction, double amount);
        Task<bool> ValidateTreasuryPidCodeAsync(string pidCode, string operation, double amount, string currency);
        Task<bool> ValidateSasfinTreasuryDissolutionAsync(double amount, string currency, string[] pidCodes);
        Task LogComplianceEventAsync(JurisdictionType jurisdiction, string operationType, object details);
        RegulatoryComplianceCertificates GetRegulatoryComplianceCertificates();
        string GetCertificateSection();
        string GetMt103CertificateSection();
        LinkedFundCertificates GetLinkedFundCertificates();
        LinkedSSIReports GetLinkedSSIReports();
        string GetComprehensiveCertificateSection();
        string GetComprehensiveSSISection();
        string GetMt103LinkedCertificatesSection();
        Task<KYCVerificationResult> VerifyEntityKYCAsync(string entityId);
        Task<AMLScreeningResult> PerformEntityAMLScreeningAsync(string entityId);
        Task<bool> ValidateCorporateInformationAsync(string registrationNumber);
        Task<CorporateInformationSheet> GetCISDataAsync(string registrationNumber);
        Task<string> GenerateCISCertificateAsync(string registrationNumber);
    }
}
