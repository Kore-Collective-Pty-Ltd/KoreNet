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

        public async Task<ComplianceValidationResult> ValidateTransactionAsync(string transactionId, decimal amount, string currency, string jurisdiction)
        {
            var result = new ComplianceValidationResult
            {
                Region = jurisdiction,
                IsCompliant = true,
                ComplianceLevel = "STANDARD",
                ValidatedAt = DateTime.UtcNow,
                NextValidationDate = DateTime.UtcNow.AddDays(30)
            };

            if (amount > 1000000m)
            {
                result.IsCompliant = false;
                result.ComplianceLevel = "HIGH_RISK";
                result.ComplianceChecks.Add(new ComplianceCheck
                {
                    RuleName = "HIGH_VALUE_TRANSACTION",
                    RuleType = "AMOUNT_LIMIT",
                    IsCompliant = false,
                    Description = "Transaction amount exceeds $1M limit",
                    ValidatedAt = DateTime.UtcNow
                });
            }

            await LogComplianceEventAsync(JurisdictionType.SARB, "transaction_validation", new
            {
                transactionId,
                amount,
                currency,
                jurisdiction,
                isCompliant = result.IsCompliant
            });

            return result;
        }

        public async Task LogComplianceEventAsync(JurisdictionType jurisdiction, string operationType, object details)
        {
            await _auditTrail.LogComplianceEventAsync($"{jurisdiction}_COMPLIANCE", details);
        }
    }
}
