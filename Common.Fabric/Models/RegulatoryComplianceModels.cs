using System;

namespace Common.Fabric.Models
{
    public class RegulatoryComplianceCertificates
    {
        public string SarbApproval { get; set; } = "SARB-APPROVED-A008DE7A";
        public string FicCompliance { get; set; } = "FIC-COMPLIANT-FA9140A0";
        public string CrossBorderAuth { get; set; } = "CBR-AUTH-176E5E7D";
        public string LargeValueApproval { get; set; } = "LVP-APPROVED-5E389176";
        public string RegulatoryReference { get; set; } = "REG-20250909-8EE29515";
        public string ApprovalAuthority { get; set; } = "South African Reserve Bank";
        public string ApprovalOfficer { get; set; } = "DR. LESETJA KGANYAGO - SARB Governor";
        public DateTime ApprovalTimestamp { get; set; } = new DateTime(2025, 9, 9, 22, 18, 30, DateTimeKind.Utc);
        public int ValidityDays { get; set; } = 365;
        
        public string SarbLvpCertification { get; set; } = "SARB-LVP-2025-002302AB";
        public string FicCompCertification { get; set; } = "FIC-COMP-2025-2064C07F";
        public string CbpAuthCertification { get; set; } = "CBP-AUTH-2025-720F106E";
        public string IssuedDate { get; set; } = "2025-09-09";
        public string ExpiryDate { get; set; } = "2026-09-09";
        public string FicOfficer { get; set; } = "Murray Michell";
        public string TreasuryOfficer { get; set; } = "Enoch Godongwana";
        public string Status { get; set; } = "ACTIVE";
    }
}
