using System;
using System.Collections.Generic;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities
{
    public class ULLSnapshotEntity
    {
        public Guid Id { get; set; }

        [Column("VaultId")]
        [MaxLength(100)]
        public string? VaultId { get; set; }

        public decimal UllValue { get; set; }
        public decimal Aggregated { get; set; }

        [Column("SnapshotAt")]
        public DateTime SnapshotAt { get; set; }

        [Column("Metadata")]
        public string? Metadata { get; set; }
    }

    public class ULLComplianceBroadcastEntity
    {
        public Guid Id { get; set; }
        public Guid BroadcastId { get; set; }
        public DateTimeOffset Timestamp { get; set; }
        public string EntityId { get; set; } = string.Empty;
        public string EntityName { get; set; } = string.Empty;
        
        public string CISCorporationName { get; set; } = string.Empty;
        public string CISRegistrationNumber { get; set; } = string.Empty;
        public DateTime CISDateOfIncorporation { get; set; }
        public string CISJurisdiction { get; set; } = string.Empty;
        public string CISRegisteredAddress { get; set; } = string.Empty;
        public int CISBoardMemberCount { get; set; }
        public int CISNonExecutiveDirectorCount { get; set; }
        public string CISCertificationStatus { get; set; } = string.Empty;
        public DateTime CISCertificationDate { get; set; }
        public string CISCertifyingOfficer { get; set; } = string.Empty;
        
        public bool BiometricsEnabled { get; set; }
        public string BiometricVerificationStatus { get; set; } = string.Empty;
        public DateTime BiometricLastVerificationDate { get; set; }
        public double BiometricAverageVerificationScore { get; set; }
        public int BiometricRecordCount { get; set; }
        
        public string KYCStatus { get; set; } = string.Empty;
        public string AMLStatus { get; set; } = string.Empty;
        public string RiskLevel { get; set; } = string.Empty;
        public DateTime LastKYCVerification { get; set; }
        public DateTime LastAMLScreening { get; set; }
        public bool SARBCompliant { get; set; }
        public bool FICRegistered { get; set; }
        public bool FATFCompliant { get; set; }
        public double ComplianceScore { get; set; }
        public string ComplianceFlags { get; set; } = string.Empty; // JSON serialized
        
        public string OFACScreeningStatus { get; set; } = string.Empty;
        public bool OFACCleared { get; set; }
        public DateTime OFACLastScreeningDate { get; set; }
        public bool OFACSDNListMatch { get; set; }
        public bool OFACConsolidatedListMatch { get; set; }
        public bool OFACSanctionsMatch { get; set; }
        public string OFACRiskRating { get; set; } = string.Empty;
        public string OFACScreeningResults { get; set; } = string.Empty; // JSON serialized
        
        public string SovereigntyStatus { get; set; } = string.Empty;
        public bool SovereigntyIsCompliant { get; set; }
        public double SovereigntyComplianceScore { get; set; }
        public DateTime SovereigntyLastValidationDate { get; set; }
        public string SovereigntyRecognizedJurisdictions { get; set; } = string.Empty; // JSON serialized
        public string SovereigntyRegulatoryAuthorities { get; set; } = string.Empty; // JSON serialized
        public string SovereigntyCrossBorderPermissions { get; set; } = string.Empty; // JSON serialized
        public string SovereigntyInternationalTreaties { get; set; } = string.Empty; // JSON serialized
        public string SovereigntyEntityClassification { get; set; } = string.Empty;
        public bool SovereigntyMultiJurisdictionalCompliance { get; set; }
        public string SovereigntyJurisdictionScores { get; set; } = string.Empty; // JSON serialized
        
        public string ReservesAttestationStatus { get; set; } = string.Empty;
        public bool ReservesIsAttested { get; set; }
        public DateTime ReservesLastAuditDate { get; set; }
        public string ReservesAuditorName { get; set; } = string.Empty;
        public string ReservesAuditorFirm { get; set; } = string.Empty;
        public string ReservesAssetsList { get; set; } = string.Empty; // JSON serialized
        public decimal ReservesTotalReservesUSD { get; set; }
        public double ReservesReserveCoverageRatio { get; set; }
        public double ReservesCollateralizationLevel { get; set; }
        public string ReservesProofType { get; set; } = string.Empty;
        public string ReservesBlockchainProofHash { get; set; } = string.Empty;
        public DateTime ReservesNextAuditDate { get; set; }
        
        public string BroadcastStatus { get; set; } = string.Empty;
        public string Recipients { get; set; } = string.Empty; // JSON serialized
        public DateTime CreatedAt { get; set; }
    }
}
