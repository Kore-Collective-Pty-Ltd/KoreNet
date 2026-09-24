using System;
using System.Collections.Generic;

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
    
    public class FundCertification
    {
        public string CertificateId { get; set; }
        public string CertificateType { get; set; }
        public string ReferenceNumber { get; set; }
        public string IssuingAuthority { get; set; }
        public string IssuedDate { get; set; }
        public string ExpiryDate { get; set; }
        public string CertificationOfficer { get; set; }
        public string Status { get; set; }
        
        public FundCertification(
            string certificateId,
            string certificateType,
            string referenceNumber,
            string issuingAuthority,
            string issuedDate,
            string expiryDate,
            string certificationOfficer,
            string status = "ACTIVE")
        {
            CertificateId = certificateId;
            CertificateType = certificateType;
            ReferenceNumber = referenceNumber;
            IssuingAuthority = issuingAuthority;
            IssuedDate = issuedDate;
            ExpiryDate = expiryDate;
            CertificationOfficer = certificationOfficer;
            Status = status;
        }
    }
    
    public class LinkedFundCertificates
    {
        public List<FundCertification> AllCertifications { get; set; }
        
        public LinkedFundCertificates()
        {
            AllCertifications = new List<FundCertification>
            {
                new FundCertification(
                    "SARB-APPROVAL-001",
                    "Sarb Approval",
                    "SARB-APPROVED-A008DE7A",
                    "South African Reserve Bank",
                    "2025-09-09",
                    "2026-09-09",
                    "DR. LESETJA KGANYAGO - SARB Governor"
                ),
                new FundCertification(
                    "FIC-COMPLIANCE-001",
                    "FIC Compliance Certificate",
                    "FIC-COMPLIANT-FA9140A0",
                    "Financial Intelligence Centre",
                    "2025-09-09",
                    "2026-09-09",
                    "Murray Michell"
                ),
                new FundCertification(
                    "CBR-AUTH-001",
                    "Cross Border Authorization",
                    "CBR-AUTH-176E5E7D",
                    "National Treasury",
                    "2025-09-09",
                    "2026-09-09",
                    "Enoch Godongwana"
                ),
                new FundCertification(
                    "LVP-APPROVAL-001",
                    "Large Value Approval",
                    "LVP-APPROVED-5E389176",
                    "South African Reserve Bank",
                    "2025-09-09",
                    "2026-09-09",
                    "DR. LESETJA KGANYAGO - SARB Governor"
                ),
                new FundCertification(
                    "SARB-LVP-002302AB",
                    "SARB Large Value Payment Authorization",
                    "SARB-LVP-2025-002302AB",
                    "South African Reserve Bank",
                    "2025-09-09",
                    "2028-09-09",
                    "Dr. Lesetja Kganyago"
                ),
                new FundCertification(
                    "FIC-COMP-2064C07F",
                    "FIC Compliance Certificate",
                    "FIC-COMP-2025-2064C07F",
                    "Financial Intelligence Centre",
                    "2025-09-09",
                    "2028-09-09",
                    "Murray Michell"
                ),
                new FundCertification(
                    "CBP-AUTH-720F108E",
                    "Cross-Border Payment Authorization",
                    "CBP-AUTH-2025-720F108E",
                    "National Treasury",
                    "2025-09-09",
                    "2028-09-09",
                    "Enoch Godongwana"
                )
            };
        }
        
        public string GetAllCertificatesSection()
        {
            var section = "═══════════════════════════════════════════════════════════════\n";
            section += "                    REGULATORY CERTIFICATIONS\n";
            section += "          Linked to Fund Operations - Kore Collective Pty Ltd\n";
            section += "                     Registration: 2020/118214/07\n";
            section += "═══════════════════════════════════════════════════════════════\n\n";
            
            foreach (var cert in AllCertifications)
            {
                section += $"Certification Type: {cert.CertificateType}\n";
                section += $"Reference Number: {cert.ReferenceNumber}\n";
                section += $"Issuing Authority: {cert.IssuingAuthority}\n";
                section += $"Issued Date: {cert.IssuedDate}\n";
                section += $"Expiry Date: {cert.ExpiryDate}\n";
                section += $"Certification Officer: {cert.CertificationOfficer}\n";
                section += $"Status: {cert.Status}\n";
                section += "-----------------------------------------------------------\n\n";
            }
            
            section += "═══════════════════════════════════════════════════════════════\n";
            section += $"Generated: {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC\n";
            section += "These certifications are linked to all fund operations and\n";
            section += "financial documentation issued by Kore Collective Pty Ltd\n";
            section += "═══════════════════════════════════════════════════════════════\n";
            
            return section;
        }
        
        public string GetMt103CertificatesSection()
        {
            var section = "/REGULATORY CERTIFICATIONS\n";
            
            foreach (var cert in AllCertifications)
            {
                section += $"/{cert.ReferenceNumber}\n";
            }
            
            section += "/ISSUING BODY/SARB/FIC/NATIONAL TREASURY\n";
            section += "/APPROVAL OFFICER/DR. LESETJA KGANYAGO\n";
            section += "/FIC OFFICER/Murray Michell\n";
            section += "/TREASURY OFFICER/Enoch Godongwana\n";
            section += "/VALIDITY/365DAYS\n";
            section += "/STATUS/ACTIVE\n";
            section += "/COMPLIANCE/FULL REGULATORY COMPLIANCE\n";
            
            return section;
        }
    }
    
    public class SSIReport
    {
        public string SSIReferenceNumber { get; set; }
        public DateTime GenerationDate { get; set; }
        public string ValidityPeriod { get; set; }
        public string AuthorizationLevel { get; set; }
        public string BeneficiaryName { get; set; }
        public string AccountNumber { get; set; }
        public string BankName { get; set; }
        public string BranchCode { get; set; }
        public string SwiftCode { get; set; }
        public decimal TransferAmount { get; set; }
        public string Currency { get; set; }
        public string DigitalSignature { get; set; }
        public string CertificationId { get; set; }
        
        public SSIReport(
            string ssiReferenceNumber,
            DateTime generationDate,
            string beneficiaryName,
            string accountNumber,
            string bankName,
            string branchCode,
            string swiftCode,
            decimal transferAmount,
            string currency,
            string digitalSignature,
            string certificationId)
        {
            SSIReferenceNumber = ssiReferenceNumber;
            GenerationDate = generationDate;
            ValidityPeriod = "PERMANENT (Until Revoked)";
            AuthorizationLevel = "SOVEREIGN_GRADE";
            BeneficiaryName = beneficiaryName;
            AccountNumber = accountNumber;
            BankName = bankName;
            BranchCode = branchCode;
            SwiftCode = swiftCode;
            TransferAmount = transferAmount;
            Currency = currency;
            DigitalSignature = digitalSignature;
            CertificationId = certificationId;
        }
    }
    
    public class LinkedSSIReports
    {
        public List<SSIReport> AllSSIReports { get; set; }
        
        public LinkedSSIReports()
        {
            AllSSIReports = new List<SSIReport>
            {
                new SSIReport(
                    "SSI-CAPITEC-10B-1759084119",
                    new DateTime(2025, 9, 28, 18, 28, 39, DateTimeKind.Utc),
                    "BW MAIDEN",
                    "1560706447",
                    "CAPITEC BANK",
                    "250655",
                    "CABLZAJJ",
                    10000000000m,
                    "ZAR",
                    "eeebf6c03cc29924cebfa3b28910fbffdcc2335cccce469eddfaf12aab515636",
                    "SSI_CERT_CAPITEC_10B_1759084119"
                ),
                new SSIReport(
                    "SSI-MAIDEN-4B-1759083267",
                    new DateTime(2025, 9, 28, 18, 14, 27, DateTimeKind.Utc),
                    "BW MAIDEN",
                    "63143136273",
                    "FIRST NATIONAL BANK",
                    "250655",
                    "FIRNZAJJ",
                    4000000000m,
                    "ZAR",
                    "3d3f78804205420e3f2db40abc1ce23486a92a76bd79535f59795860879cf2fc",
                    "SSI_CERT_MAIDEN_4B_1759083267"
                ),
                new SSIReport(
                    "SSI-DIXON-5B-1759082186",
                    new DateTime(2025, 9, 28, 17, 56, 26, DateTimeKind.Utc),
                    "DIXON ATTORNEYS",
                    "6304 2640 359",
                    "FIRST NATIONAL BANK - HATFIELD",
                    "250 655",
                    "FIRNZAJJ",
                    5000000000m,
                    "ZAR",
                    "2aa6de6ce057868fbbb5140b416141e5563241e0cefc8f8bcfbca6a5e7513de1",
                    "SSI_CERT_DIXON_5B_1759082186"
                )
            };
        }
        
        public string GetAllSSIReportsSection()
        {
            var section = "═══════════════════════════════════════════════════════════════\n";
            section += "            STANDING SETTLEMENT INSTRUCTIONS (SSI)\n";
            section += "          Linked to Fund Operations - Kore Collective Pty Ltd\n";
            section += "═══════════════════════════════════════════════════════════════\n\n";
            
            foreach (var ssi in AllSSIReports)
            {
                section += $"SSI Reference: {ssi.SSIReferenceNumber}\n";
                section += $"Beneficiary: {ssi.BeneficiaryName}\n";
                section += $"Bank: {ssi.BankName}\n";
                section += $"Account: {ssi.AccountNumber}\n";
                section += $"Branch Code: {ssi.BranchCode}\n";
                section += $"SWIFT: {ssi.SwiftCode}\n";
                section += $"Transfer Amount: {ssi.TransferAmount:N0} {ssi.Currency}\n";
                section += $"Authorization: {ssi.AuthorizationLevel}\n";
                section += $"Certification ID: {ssi.CertificationId}\n";
                section += $"Digital Signature: {ssi.DigitalSignature}\n";
                section += "-----------------------------------------------------------\n\n";
            }
            
            section += $"Total SSI Reports: {AllSSIReports.Count}\n";
            section += $"Total Authorized Amount: {AllSSIReports.Sum(s => s.TransferAmount):N0} ZAR\n";
            section += "═══════════════════════════════════════════════════════════════\n";
            
            return section;
        }
    }
}
