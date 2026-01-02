using System;
using System.ComponentModel.DataAnnotations;

namespace Fabric.Data.Data.Models
{
    public class UccFilingRecord
    {
        [Key]
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        
        [MaxLength(34)]
        public string VaultId { get; set; } = string.Empty;
        
        [Required]
        [MaxLength(100)]
        public string FilingNumber { get; set; } = string.Empty;
        
        public DateTime FilingDate { get; set; }
        
        [Required]
        [MaxLength(200)]
        public string Jurisdiction { get; set; } = string.Empty;
        
        [MaxLength(10)]
        public string StateCode { get; set; } = string.Empty;
        
        [Required]
        [MaxLength(500)]
        public string DebtorName { get; set; } = string.Empty;
        
        [MaxLength(1000)]
        public string DebtorAddress { get; set; } = string.Empty;
        
        [Required]
        [MaxLength(500)]
        public string SecuredPartyName { get; set; } = string.Empty;
        
        [MaxLength(1000)]
        public string SecuredPartyAddress { get; set; } = string.Empty;
        
        [MaxLength(500)]
        public string AssigneeName { get; set; } = string.Empty;
        
        [Required]
        public string CollateralDescription { get; set; } = string.Empty;
        
        public decimal CollateralValue { get; set; }
        
        [MaxLength(10)]
        public string Currency { get; set; } = "EUR";
        
        public decimal? M1Value { get; set; }
        
        public decimal? M0Value { get; set; }
        
        public decimal? M00Value { get; set; }
        
        [Required]
        [MaxLength(64)]
        public string PdfDocumentHash { get; set; } = string.Empty;
        
        [MaxLength(1000)]
        public string PdfDocumentPath { get; set; } = string.Empty;
        
        [Required]
        [MaxLength(50)]
        public string Status { get; set; } = "ACTIVE";
        
        public DateTime? ExpiryDate { get; set; }
        
        [MaxLength(1000)]
        public string VerificationUrl { get; set; } = string.Empty;
        
        [MaxLength(200)]
        public string ContactName { get; set; } = string.Empty;
        
        [MaxLength(200)]
        public string ContactEmail { get; set; } = string.Empty;
        
        [MaxLength(50)]
        public string ContactPhone { get; set; } = string.Empty;
        
        [MaxLength(1000)]
        public string Purpose { get; set; } = string.Empty;
        
        [MaxLength(100)]
        public string FilingType { get; set; } = string.Empty;
        
        [MaxLength(50)]
        public string VerificationStatus { get; set; } = "SELF_DECLARED";
        
        public double? CisNameMatchScore { get; set; }
        
        public string ComplianceNotes { get; set; } = string.Empty;
        
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
        
        [MaxLength(200)]
        public string CreatedBy { get; set; } = string.Empty;
        
        public VaultRecord? Vault { get; set; }
    }
}
