using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Models;
using Common.Fabric.Validators;
using Common.Fabric.Services;

namespace Common.Fabric.Compliance
{
    public class RegulatoryComplianceService : IRegulatoryComplianceService
    {
        private readonly IAuditTrail _auditTrail;
        private readonly RegulatoryComplianceCertificates _certificates;
        private readonly LinkedFundCertificates _linkedCertificates;
        private readonly LinkedSSIReports _linkedSSIReports;
        private readonly ICISVerificationService _cisVerificationService;
        private readonly IUccFilingVerificationService _uccFilingService;

        public RegulatoryComplianceService(
            IAuditTrail auditTrail, 
            ICISVerificationService cisVerificationService,
            IUccFilingVerificationService uccFilingService)
        {
            _auditTrail = auditTrail;
            _certificates = new RegulatoryComplianceCertificates();
            _linkedCertificates = new LinkedFundCertificates();
            _linkedSSIReports = new LinkedSSIReports();
            _cisVerificationService = cisVerificationService;
            _uccFilingService = uccFilingService;
        }

        public async Task<bool> ValidateJurisdictionComplianceAsync(JurisdictionType jurisdiction, string operationType, double amount, string vaultId)
        {
            var issues = await GetComplianceIssuesAsync(jurisdiction, operationType, amount, vaultId);
            var isCompliant = issues.Count == 0;

            await LogComplianceEventAsync(jurisdiction, operationType, new
            {
                vaultId,
                amount,
                isCompliant,
                issues,
                timestamp = DateTime.UtcNow
            });

            return isCompliant;
        }

        public async Task<List<string>> GetComplianceIssuesAsync(JurisdictionType jurisdiction, string operationType, double amount, string vaultId)
        {
            var issues = new List<string>();

            switch (jurisdiction)
            {
                case JurisdictionType.SARB:
                    var sarbLimit = operationType == "bond_creation" ? 1000000000000.0 : 500000000.0;
                    if (!await ValidateSARBComplianceAsync(amount, sarbLimit))
                        issues.Add("SARB weekly limit exceeded");
                    break;

                case JurisdictionType.Ithala:
                    if (!await ValidateIthalaBankComplianceAsync(amount, 500000000))
                        issues.Add("Ithala Bank weekly limit exceeded");
                    break;

                case JurisdictionType.Barclays:
                    if (!await ValidateBarclaysComplianceAsync(operationType, amount))
                        issues.Add("Barclays institutional compliance requirements not met");
                    break;

                case JurisdictionType.Oman:
                case JurisdictionType.Philippines:
                case JurisdictionType.HongKong:
                    if (!await ValidateInternationalComplianceAsync(jurisdiction, amount))
                        issues.Add($"{jurisdiction} international compliance requirements not met");
                    break;
            }

            return issues;
        }

        public async Task<bool> ValidateSARBComplianceAsync(double amount, double weeklyLimit)
        {
            return amount <= weeklyLimit;
        }

        public async Task<bool> ValidateIthalaBankComplianceAsync(double amount, double weeklyLimit)
        {
            return amount <= weeklyLimit;
        }

        public async Task<bool> ValidateBarclaysComplianceAsync(string operationType, double amount)
        {
            if (operationType == "transfer" && amount > 150000000)
                return false;
            return true;
        }

        public async Task<bool> ValidateInternationalComplianceAsync(JurisdictionType jurisdiction, double amount)
        {
            return amount <= 1000000000;
        }

        public async Task<bool> ValidateTreasuryPidCodeAsync(string pidCode, string operation, double amount, string currency)
        {
            var validPidCodes = new HashSet<string>
            {
                "HSBC345689879",
                "HB-34568-W-6173-37588",
                "IJ 64584-68433",
                "436257B890",
                "8K BARC GB 22",
                "BARCGB57772141840/875567843255445",
                "52727Y2788",
                "0U7095",
                "3547N65682T25",
                "G942-5640-1834-G9424-4676-505",
                "AMPTN4421/AG20200512A256",
                "B14561.1771.V16436"
            };

            if (!validPidCodes.Contains(pidCode))
                return false;

            if (operation == "SASFIN_DISSOLUTION" && currency == "EUR" && amount > 500000000000.0)
                return false;

            await LogComplianceEventAsync(JurisdictionType.SARB, "PID_CODE_VALIDATION", new
            {
                pidCode,
                operation,
                amount,
                currency,
                isValid = true,
                timestamp = DateTime.UtcNow
            });

            return true;
        }

        public async Task<bool> ValidateSasfinTreasuryDissolutionAsync(double amount, string currency, string[] pidCodes)
        {
            if (currency != "EUR" || amount > 500000000000.0)
                return false;

            if (pidCodes == null || pidCodes.Length == 0)
                return false;

            foreach (var pidCode in pidCodes)
            {
                if (!await ValidateTreasuryPidCodeAsync(pidCode, "SASFIN_DISSOLUTION", amount, currency))
                    return false;
            }

            await LogComplianceEventAsync(JurisdictionType.SARB, "SASFIN_TREASURY_DISSOLUTION", new
            {
                amount,
                currency,
                pidCodes,
                pidCodeCount = pidCodes.Length,
                complianceStatus = "VALIDATED",
                timestamp = DateTime.UtcNow
            });

            return true;
        }
        public async Task LogComplianceEventAsync(JurisdictionType jurisdiction, string operationType, object details)
        {
            await _auditTrail.LogComplianceEventAsync($"{jurisdiction}_COMPLIANCE", details);
        }

        public RegulatoryComplianceCertificates GetRegulatoryComplianceCertificates()
        {
            return _certificates;
        }

        public string GetCertificateSection()
        {
            return $"SARB APPROVAL: {_certificates.SarbApproval}\n" +
                   $"FIC COMPLIANCE: {_certificates.FicCompliance}\n" +
                   $"CROSS BORDER AUTH: {_certificates.CrossBorderAuth}\n" +
                   $"LARGE VALUE APPROVAL: {_certificates.LargeValueApproval}\n" +
                   $"REGULATORY REF: {_certificates.RegulatoryReference}\n" +
                   $"APPROVAL AUTHORITY: {_certificates.ApprovalAuthority}\n" +
                   $"APPROVAL OFFICER: {_certificates.ApprovalOfficer}\n" +
                   $"APPROVAL TIMESTAMP: {_certificates.ApprovalTimestamp:yyyy-MM-ddTHH:mm:ssZ}\n" +
                   $"VALIDITY PERIOD: {_certificates.ValidityDays} days from approval\n" +
                   $"SARB LVP CERT: {_certificates.SarbLvpCertification}\n" +
                   $"FIC COMP CERT: {_certificates.FicCompCertification}\n" +
                   $"CBP AUTH CERT: {_certificates.CbpAuthCertification}\n" +
                   $"ISSUED DATE: {_certificates.IssuedDate}\n" +
                   $"EXPIRY DATE: {_certificates.ExpiryDate}\n" +
                   $"FIC OFFICER: {_certificates.FicOfficer}\n" +
                   $"TREASURY OFFICER: {_certificates.TreasuryOfficer}\n" +
                   $"STATUS: {_certificates.Status}";
        }

        public string GetMt103CertificateSection()
        {
            return $"/ORDERRES/ZA/SARB COMPLIANCE\n" +
                   $"/BENEFRES/ZA/FIC VERIFICATION\n" +
                   $"/SARB/{_certificates.SarbApproval}\n" +
                   $"/FIC/{_certificates.FicCompliance}\n" +
                   $"/CBR/{_certificates.CrossBorderAuth}\n" +
                   $"/LVP/{_certificates.LargeValueApproval}\n" +
                   $"/REF/{_certificates.RegulatoryReference}\n" +
                   $"/AUTH/{_certificates.ApprovalAuthority}\n" +
                   $"/OFFICER/{_certificates.ApprovalOfficer}\n" +
                   $"/TIMESTAMP/{_certificates.ApprovalTimestamp:yyyyMMddHHmmss}\n" +
                   $"/VALIDITY/{_certificates.ValidityDays}DAYS\n" +
                   $"/SARBCERT/{_certificates.SarbLvpCertification}\n" +
                   $"/FICCERT/{_certificates.FicCompCertification}\n" +
                   $"/CBPCERT/{_certificates.CbpAuthCertification}\n" +
                   $"/STATUS/{_certificates.Status}";
        }
        
        public LinkedFundCertificates GetLinkedFundCertificates()
        {
            return _linkedCertificates;
        }
        
        public LinkedSSIReports GetLinkedSSIReports()
        {
            return _linkedSSIReports;
        }
        
        public string GetComprehensiveCertificateSection()
        {
            return _linkedCertificates.GetAllCertificatesSection();
        }
        
        public string GetComprehensiveSSISection()
        {
            return _linkedSSIReports.GetAllSSIReportsSection();
        }
        
        public string GetMt103LinkedCertificatesSection()
        {
            return _linkedCertificates.GetMt103CertificatesSection();
        }

        public async Task<KYCVerificationResult> VerifyEntityKYCAsync(string entityId)
        {
            return await _cisVerificationService.VerifyKYCAsync(entityId);
        }

        public async Task<AMLScreeningResult> PerformEntityAMLScreeningAsync(string entityId)
        {
            return await _cisVerificationService.PerformAMLScreeningAsync(entityId);
        }

        public async Task<bool> ValidateCorporateInformationAsync(string registrationNumber)
        {
            return await _cisVerificationService.ValidateCorporateInformationAsync(registrationNumber);
        }

        public async Task<CorporateInformationSheet> GetCISDataAsync(string registrationNumber)
        {
            return await _cisVerificationService.GetCISDataAsync(registrationNumber);
        }

        public async Task<string> GenerateCISCertificateAsync(string registrationNumber)
        {
            return await _cisVerificationService.GenerateCISCertificateAsync(registrationNumber);
        }

        public async Task<bool> ValidateUccFilingComplianceAsync(string vaultId, decimal transactionAmount, string transactionCurrency, string sourceOfFunds)
        {
            if (sourceOfFunds != "UCC_COLLATERAL")
            {
                return true;
            }

            var filings = await _uccFilingService.GetUccFilingsByVaultIdAsync(vaultId);
            
            if (filings == null || filings.Count == 0)
            {
                await LogComplianceEventAsync(JurisdictionType.SARB, "UCC_FILING_VALIDATION", new
                {
                    vaultId,
                    transactionAmount,
                    transactionCurrency,
                    sourceOfFunds,
                    isCompliant = false,
                    reason = "No UCC filings found for vault",
                    timestamp = DateTime.UtcNow
                });
                return false;
            }

            var activeFilings = filings.Where(f => f.Status == "ACTIVE").ToList();
            
            if (activeFilings.Count == 0)
            {
                await LogComplianceEventAsync(JurisdictionType.SARB, "UCC_FILING_VALIDATION", new
                {
                    vaultId,
                    transactionAmount,
                    transactionCurrency,
                    sourceOfFunds,
                    isCompliant = false,
                    reason = "No active UCC filings found for vault",
                    timestamp = DateTime.UtcNow
                });
                return false;
            }

            foreach (var filing in activeFilings)
            {
                var validationResult = await _uccFilingService.ValidateUccFilingAsync(filing.Id);
                
                if (!validationResult.IsValid)
                {
                    await LogComplianceEventAsync(JurisdictionType.SARB, "UCC_FILING_VALIDATION", new
                    {
                        vaultId,
                        filingId = filing.Id,
                        filingNumber = filing.FilingNumber,
                        transactionAmount,
                        transactionCurrency,
                        sourceOfFunds,
                        isCompliant = false,
                        validationStatus = validationResult.ValidationStatus,
                        validationIssues = validationResult.ValidationIssues,
                        timestamp = DateTime.UtcNow
                    });
                    continue;
                }

                var relevanceResult = await _uccFilingService.VerifyCollateralRelevanceAsync(
                    filing.Id, 
                    transactionAmount, 
                    transactionCurrency);
                
                if (relevanceResult.IsRelevant && relevanceResult.CoverageRatio >= 1.0m)
                {
                    await LogComplianceEventAsync(JurisdictionType.SARB, "UCC_FILING_VALIDATION", new
                    {
                        vaultId,
                        filingId = filing.Id,
                        filingNumber = filing.FilingNumber,
                        transactionAmount,
                        transactionCurrency,
                        sourceOfFunds,
                        isCompliant = true,
                        coverageRatio = relevanceResult.CoverageRatio,
                        collateralValue = filing.CollateralValue,
                        timestamp = DateTime.UtcNow
                    });
                    return true;
                }
            }

            await LogComplianceEventAsync(JurisdictionType.SARB, "UCC_FILING_VALIDATION", new
            {
                vaultId,
                transactionAmount,
                transactionCurrency,
                sourceOfFunds,
                isCompliant = false,
                reason = "No UCC filing provides sufficient collateral coverage",
                activeFilingsCount = activeFilings.Count,
                timestamp = DateTime.UtcNow
            });
            
            return false;
        }
    }
}
