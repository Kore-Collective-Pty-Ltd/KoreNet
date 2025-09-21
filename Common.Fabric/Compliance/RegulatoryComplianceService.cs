using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Models;
using Common.Fabric.Validators;

namespace Common.Fabric.Compliance
{
    public class RegulatoryComplianceService : IRegulatoryComplianceService
    {
        private readonly IAuditTrail _auditTrail;

        public RegulatoryComplianceService(IAuditTrail auditTrail)
        {
            _auditTrail = auditTrail;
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
                    if (!await ValidateSARBComplianceAsync(amount, 500000000))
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
            await Task.CompletedTask;
            return amount <= weeklyLimit;
        }

        public async Task<bool> ValidateIthalaBankComplianceAsync(double amount, double weeklyLimit)
        {
            await Task.CompletedTask;
            return amount <= weeklyLimit;
        }

        public async Task<bool> ValidateBarclaysComplianceAsync(string operationType, double amount)
        {
            await Task.CompletedTask;
            if (operationType == "transfer" && amount > 150000000)
                return false;
            return true;
        }

        public async Task<bool> ValidateInternationalComplianceAsync(JurisdictionType jurisdiction, double amount)
        {
            await Task.CompletedTask;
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
    }
}
||||||| 4d74ae1c
using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Models;
using Common.Fabric.Validators;

namespace Common.Fabric.Compliance
{
    public class RegulatoryComplianceService : IRegulatoryComplianceService
    {
        private readonly IAuditTrail _auditTrail;

        public RegulatoryComplianceService(IAuditTrail auditTrail)
        {
            _auditTrail = auditTrail;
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
                    if (!await ValidateSARBComplianceAsync(amount, 500000000))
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
    }
}
=======
using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Models;
using Common.Fabric.Validators;

namespace Common.Fabric.Compliance
{
    public class RegulatoryComplianceService : IRegulatoryComplianceService
    {
        private readonly IAuditTrail _auditTrail;

        public RegulatoryComplianceService(IAuditTrail auditTrail)
        {
            _auditTrail = auditTrail;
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
                    if (!await ValidateSARBComplianceAsync(amount, 500000000))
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
    }
}
>>>>>>> 0f1d9987b39847efb63d760d523de84f57f956dd
