using System;
using System.Collections.Generic;

namespace Common.Fabric.ULL
{
    public class AssetLiquidity
    {
        public string AssetId { get; set; } = string.Empty;
        public decimal AmountUsd { get; set; }
        public decimal Beta { get; set; }
        public decimal Lambda { get; set; }
    }

    public class LiquiditySourceSnapshot
    {
        public DateTimeOffset Timestamp { get; set; }
        public List<AssetLiquidity> Assets { get; set; } = new();
        public decimal SigmaQce { get; set; }
        public decimal GammaConsensusIntegral { get; set; }
    }

    public class ULLSnapshot
    {
        public Guid Id { get; set; }
        public DateTimeOffset Timestamp { get; set; }
        public decimal UllLiquid { get; set; }
        public decimal AggregatedLiquidity { get; set; }
    }

    public class GyroRebalanceDirective
    {
        public string I { get; set; } = string.Empty;
        public string J { get; set; } = string.Empty;
        public string K { get; set; } = string.Empty;
        public decimal DeltaLiquidity { get; set; }
    }

    public class ULLComplianceBroadcast
    {
        public Guid BroadcastId { get; set; }
        public DateTimeOffset Timestamp { get; set; }
        public CISComplianceData CISData { get; set; } = new();
        public BiometricVerificationData BiometricData { get; set; } = new();
        public KYCAMLComplianceData KYCAMLData { get; set; } = new();
        public OFACScreeningData OFACData { get; set; } = new();
        public string BroadcastStatus { get; set; } = string.Empty;
        public List<string> Recipients { get; set; } = new();
    }

    public class CISComplianceData
    {
        public string CorporationName { get; set; } = string.Empty;
        public string RegistrationNumber { get; set; } = string.Empty;
        public DateTime DateOfIncorporation { get; set; }
        public string Jurisdiction { get; set; } = string.Empty;
        public string RegisteredAddress { get; set; } = string.Empty;
        public int BoardMemberCount { get; set; }
        public int NonExecutiveDirectorCount { get; set; }
        public string CertificationStatus { get; set; } = string.Empty;
        public DateTime CertificationDate { get; set; }
        public string CertifyingOfficer { get; set; } = string.Empty;
    }

    public class BiometricVerificationData
    {
        public bool BiometricsEnabled { get; set; }
        public List<BiometricRecord> Records { get; set; } = new();
        public string VerificationStatus { get; set; } = string.Empty;
        public DateTime LastVerificationDate { get; set; }
        public double AverageVerificationScore { get; set; }
    }

    public class BiometricRecord
    {
        public string OfficerId { get; set; } = string.Empty;
        public string OfficerName { get; set; } = string.Empty;
        public string BiometricType { get; set; } = string.Empty;
        public bool IsVerified { get; set; }
        public double VerificationScore { get; set; }
        public DateTime CaptureDate { get; set; }
    }

    public class KYCAMLComplianceData
    {
        public string KYCStatus { get; set; } = string.Empty;
        public string AMLStatus { get; set; } = string.Empty;
        public string RiskLevel { get; set; } = string.Empty;
        public DateTime LastKYCVerification { get; set; }
        public DateTime LastAMLScreening { get; set; }
        public List<string> ComplianceFlags { get; set; } = new();
        public bool SARBCompliant { get; set; }
        public bool FICRegistered { get; set; }
        public bool FATFCompliant { get; set; }
        public double ComplianceScore { get; set; }
    }

    public class OFACScreeningData
    {
        public string ScreeningStatus { get; set; } = string.Empty;
        public bool Cleared { get; set; }
        public DateTime LastScreeningDate { get; set; }
        public List<string> ScreeningResults { get; set; } = new();
        public bool SDNListMatch { get; set; }
        public bool ConsolidatedListMatch { get; set; }
        public bool SanctionsMatch { get; set; }
        public string RiskRating { get; set; } = string.Empty;
    }
}
