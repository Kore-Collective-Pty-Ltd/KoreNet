using System;
using System.Collections.Generic;
using System.Threading.Tasks;

namespace Common.Fabric.Compliance
{
    public interface IUccFilingVerificationService
    {
        Task<UccFilingValidationResult> ValidateUccFilingAsync(string filingId);
        
        Task<UccFilingDto> AttachUccFilingToVaultAsync(
            string vaultId, 
            UccFilingMetadata filingMetadata, 
            byte[] pdfContent, 
            string createdBy);
        
        Task<List<UccFilingDto>> GetUccFilingsByVaultIdAsync(string vaultId);
        
        Task<UccFilingDto?> GetUccFilingByIdAsync(string filingId);
        
        Task<CollateralRelevanceResult> VerifyCollateralRelevanceAsync(
            string filingId, 
            decimal transactionAmount, 
            string transactionCurrency);
        
        Task<FilingStatusResult> CheckFilingStatusAsync(string filingId);
        
        Task<NameMatchResult> PerformCisNameMatchingAsync(
            string filingId, 
            string entityRegistrationNumber);
        
        Task<UccFilingDto> UpdateVerificationStatusAsync(
            string filingId, 
            string verificationStatus, 
            string notes);
    }
    
    public class UccFilingDto
    {
        public string Id { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string FilingNumber { get; set; } = string.Empty;
        public DateTime FilingDate { get; set; }
        public string Jurisdiction { get; set; } = string.Empty;
        public string StateCode { get; set; } = string.Empty;
        public string DebtorName { get; set; } = string.Empty;
        public string DebtorAddress { get; set; } = string.Empty;
        public string SecuredPartyName { get; set; } = string.Empty;
        public string SecuredPartyAddress { get; set; } = string.Empty;
        public string AssigneeName { get; set; } = string.Empty;
        public string CollateralDescription { get; set; } = string.Empty;
        public decimal CollateralValue { get; set; }
        public string Currency { get; set; } = "EUR";
        public decimal? M1Value { get; set; }
        public decimal? M0Value { get; set; }
        public decimal? M00Value { get; set; }
        public string PdfDocumentHash { get; set; } = string.Empty;
        public string PdfDocumentPath { get; set; } = string.Empty;
        public string Status { get; set; } = "ACTIVE";
        public DateTime? ExpiryDate { get; set; }
        public string VerificationUrl { get; set; } = string.Empty;
        public string ContactName { get; set; } = string.Empty;
        public string ContactEmail { get; set; } = string.Empty;
        public string ContactPhone { get; set; } = string.Empty;
        public string Purpose { get; set; } = string.Empty;
        public string FilingType { get; set; } = string.Empty;
        public string VerificationStatus { get; set; } = "SELF_DECLARED";
        public double CisNameMatchScore { get; set; }
        public string ComplianceNotes { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public DateTime UpdatedAt { get; set; }
        public string CreatedBy { get; set; } = string.Empty;
    }
    
    public class UccFilingMetadata
    {
        public string FilingNumber { get; set; } = string.Empty;
        public DateTime FilingDate { get; set; }
        public string Jurisdiction { get; set; } = string.Empty;
        public string StateCode { get; set; } = string.Empty;
        public string DebtorName { get; set; } = string.Empty;
        public string DebtorAddress { get; set; } = string.Empty;
        public string SecuredPartyName { get; set; } = string.Empty;
        public string SecuredPartyAddress { get; set; } = string.Empty;
        public string AssigneeName { get; set; } = string.Empty;
        public string CollateralDescription { get; set; } = string.Empty;
        public decimal CollateralValue { get; set; }
        public string Currency { get; set; } = "EUR";
        public decimal? M1Value { get; set; }
        public decimal? M0Value { get; set; }
        public decimal? M00Value { get; set; }
        public DateTime? ExpiryDate { get; set; }
        public string VerificationUrl { get; set; } = string.Empty;
        public string ContactName { get; set; } = string.Empty;
        public string ContactEmail { get; set; } = string.Empty;
        public string ContactPhone { get; set; } = string.Empty;
        public string Purpose { get; set; } = string.Empty;
        public string FilingType { get; set; } = string.Empty;
    }
    
    public class UccFilingValidationResult
    {
        public bool IsValid { get; set; }
        public string ValidationStatus { get; set; } = string.Empty;
        public List<string> ValidationIssues { get; set; } = new List<string>();
        public bool IsActive { get; set; }
        public bool IsExpired { get; set; }
        public bool CisNameMatched { get; set; }
        public double? CisNameMatchScore { get; set; }
        public string RecommendedAction { get; set; } = string.Empty;
        public DateTime ValidationTimestamp { get; set; } = DateTime.UtcNow;
    }
    
    public class CollateralRelevanceResult
    {
        public bool IsRelevant { get; set; }
        public string RelevanceStatus { get; set; } = string.Empty;
        public bool CoverageAdequate { get; set; }
        public decimal CoverageRatio { get; set; }
        public List<string> RelevanceNotes { get; set; } = new List<string>();
        public string RecommendedAction { get; set; } = string.Empty;
    }
    
    public class FilingStatusResult
    {
        public string Status { get; set; } = string.Empty;
        public bool IsActive { get; set; }
        public bool IsExpired { get; set; }
        public DateTime? ExpiryDate { get; set; }
        public int DaysUntilExpiry { get; set; }
        public List<string> StatusNotes { get; set; } = new List<string>();
    }
    
    public class NameMatchResult
    {
        public bool IsMatch { get; set; }
        public double MatchScore { get; set; }
        public string MatchStatus { get; set; } = string.Empty;
        public string UccName { get; set; } = string.Empty;
        public string CisName { get; set; } = string.Empty;
        public string RecommendedAction { get; set; } = string.Empty;
        public List<string> MatchNotes { get; set; } = new List<string>();
    }
}
