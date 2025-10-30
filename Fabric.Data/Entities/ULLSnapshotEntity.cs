using System;
using System.Collections.Generic;

namespace Fabric.Data.Entities
{
    public class ULLSnapshotEntity
    {
        public Guid Id { get; set; }
        public DateTimeOffset Timestamp { get; set; }
        public decimal UllValue { get; set; }
        public decimal Aggregated { get; set; }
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
        
        public string BroadcastStatus { get; set; } = string.Empty;
        public string Recipients { get; set; } = string.Empty; // JSON serialized
        public DateTime CreatedAt { get; set; }
    }
}
