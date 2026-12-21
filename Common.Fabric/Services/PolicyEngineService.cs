using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Services
{
    public class PolicyEngineService : IPolicyEngineService
    {
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<PolicyEngineService> _logger;
        private readonly IConfiguration _configuration;
        private readonly List<PolicyRule> _policies;

        public PolicyEngineService(
            IAuditTrail auditTrail,
            ILogger<PolicyEngineService> logger,
            IConfiguration configuration)
        {
            _auditTrail = auditTrail;
            _logger = logger;
            _configuration = configuration;
            _policies = InitializeDefaultPolicies();
        }

        public async Task<PolicyValidationResult> ValidateTransferAsync(TransferPolicyRequest request)
        {
            try
            {
                await _auditTrail.LogAsync("policy_transfer_validation", new
                {
                    request.FromVaultId,
                    request.ToVaultId,
                    request.Amount,
                    request.Currency,
                    request.TransferType
                });

                var result = new PolicyValidationResult { IsValid = true };
                var transferPolicies = _policies.Where(p => p.Type == "transfer" && p.IsActive).OrderBy(p => p.Priority);

                foreach (var policy in transferPolicies)
                {
                    var violation = await EvaluateTransferPolicy(policy, request);
                    if (!string.IsNullOrEmpty(violation))
                    {
                        if (policy.Action == "block")
                        {
                            result.IsValid = false;
                            result.Violations.Add(violation);
                        }
                        else if (policy.Action == "warn")
                        {
                            result.Warnings.Add(violation);
                        }
                    }
                }

                if (request.Amount > 1000000)
                {
                    result.Warnings.Add("High-value transfer requires additional approval");
                }

                if (request.TransferType == "international" && request.Amount > 50000)
                {
                    result.Warnings.Add("International transfer above threshold - enhanced due diligence required");
                }

                _logger.LogInformation("Transfer policy validation completed: {IsValid} for amount {Amount}",
                    result.IsValid, request.Amount);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating transfer policy");
                return new PolicyValidationResult
                {
                    IsValid = false,
                    Violations = new List<string> { "Policy validation failed due to system error" }
                };
            }
        }

        public async Task<PolicyValidationResult> ValidateVaultOperationAsync(VaultPolicyRequest request)
        {
            try
            {
                await _auditTrail.LogAsync("policy_vault_validation", new
                {
                    request.VaultId,
                    request.Operation,
                    request.UserId
                });

                var result = new PolicyValidationResult { IsValid = true };
                var vaultPolicies = _policies.Where(p => p.Type == "vault" && p.IsActive).OrderBy(p => p.Priority);

                foreach (var policy in vaultPolicies)
                {
                    var violation = await EvaluateVaultPolicy(policy, request);
                    if (!string.IsNullOrEmpty(violation))
                    {
                        if (policy.Action == "block")
                        {
                            result.IsValid = false;
                            result.Violations.Add(violation);
                        }
                        else if (policy.Action == "warn")
                        {
                            result.Warnings.Add(violation);
                        }
                    }
                }

                if (request.Operation == "delete" || request.Operation == "destroy")
                {
                    result.Warnings.Add("Destructive vault operation requires multi-signature approval");
                }

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating vault policy");
                return new PolicyValidationResult
                {
                    IsValid = false,
                    Violations = new List<string> { "Vault policy validation failed" }
                };
            }
        }

        public async Task<ComplianceResult> CheckComplianceAsync(ComplianceRequest request)
        {
            try
            {
                await _auditTrail.LogAsync("compliance_check", new
                {
                    request.TransactionId,
                    request.Region,
                    request.Amount,
                    request.Currency
                });

                var result = new ComplianceResult { IsCompliant = true };

                if (request.Amount > 10000 && request.Currency == "USD")
                {
                    result.RequiredActions.Add("CTR filing required for USD transactions over $10,000");
                    result.RegulationStatus["BSA"] = "CTR_REQUIRED";
                }

                if (request.Region == "EU" && request.Amount > 1000)
                {
                    result.RequiredActions.Add("PSD2 strong customer authentication required");
                    result.RegulationStatus["PSD2"] = "SCA_REQUIRED";
                }

                if (request.CounterpartyType == "high_risk")
                {
                    result.RequiredActions.Add("Enhanced due diligence required for high-risk counterparty");
                    result.RegulationStatus["AML"] = "EDD_REQUIRED";
                }

                result.ComplianceLevel = result.RequiredActions.Any() ? "conditional" : "compliant";

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error checking compliance");
                return new ComplianceResult
                {
                    IsCompliant = false,
                    RequiredActions = new List<string> { "Compliance check failed - manual review required" }
                };
            }
        }

        public async Task<RiskAssessmentResult> AssessRiskAsync(RiskAssessmentRequest request)
        {
            try
            {
                await _auditTrail.LogAsync("risk_assessment", new
                {
                    request.UserId,
                    request.TransactionType,
                    request.Amount,
                    request.Currency
                });

                var riskScore = CalculateRiskScore(request);
                var riskFactors = new List<string>();

                if (request.Amount > 100000)
                {
                    riskFactors.Add("High transaction amount");
                    riskScore += 20;
                }

                if (request.TransactionType == "crypto")
                {
                    riskFactors.Add("Cryptocurrency transaction");
                    riskScore += 15;
                }

                if (request.Destination.Contains("high_risk_country"))
                {
                    riskFactors.Add("High-risk destination country");
                    riskScore += 25;
                }

                var riskLevel = riskScore switch
                {
                    <= 20 => "low",
                    <= 50 => "medium",
                    <= 80 => "high",
                    _ => "critical"
                };

                var requiresApproval = riskScore > 50;
                var recommendedAction = riskLevel switch
                {
                    "low" => "proceed",
                    "medium" => "enhanced_monitoring",
                    "high" => "manual_review",
                    "critical" => "block_pending_investigation",
                    _ => "proceed"
                };

                return new RiskAssessmentResult
                {
                    RiskLevel = riskLevel,
                    RiskScore = riskScore,
                    RiskFactors = riskFactors,
                    RequiresApproval = requiresApproval,
                    RecommendedAction = recommendedAction
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error assessing risk");
                return new RiskAssessmentResult
                {
                    RiskLevel = "unknown",
                    RiskScore = 100,
                    RiskFactors = new List<string> { "Risk assessment failed" },
                    RequiresApproval = true,
                    RecommendedAction = "manual_review"
                };
            }
        }

        public async Task<List<PolicyRule>> GetActivePoliciesAsync(string policyType)
        {
            await _auditTrail.LogAsync("policy_retrieval", new { policyType });
            return _policies.Where(p => p.IsActive && (string.IsNullOrEmpty(policyType) || p.Type == policyType)).ToList();
        }

        public async Task<bool> UpdatePolicyAsync(PolicyRule policy)
        {
            try
            {
                await _auditTrail.LogAsync("policy_update", new { policy.Id, policy.Name, policy.Type });

                var existingPolicy = _policies.FirstOrDefault(p => p.Id == policy.Id);
                if (existingPolicy != null)
                {
                    _policies.Remove(existingPolicy);
                }

                policy.UpdatedAt = DateTime.UtcNow;
                _policies.Add(policy);

                _logger.LogInformation("Policy updated: {PolicyId} - {PolicyName}", policy.Id, policy.Name);
                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error updating policy");
                return false;
            }
        }

        private async Task<string> EvaluateTransferPolicy(PolicyRule policy, TransferPolicyRequest request)
        {
            return policy.Name switch
            {
                "MaxTransferAmount" => string.Empty,
                "SameVaultTransfer" => request.FromVaultId == request.ToVaultId ? "Same vault transfers not allowed" : string.Empty,
                "BusinessHours" => !IsBusinessHours() ? "Transfers outside business hours require approval" : string.Empty,
                _ => string.Empty
            };
        }

        private async Task<string> EvaluateVaultPolicy(PolicyRule policy, VaultPolicyRequest request)
        {
            return policy.Name switch
            {
                "VaultDeletion" => request.Operation == "delete" ? "Vault deletion requires multi-signature approval" : string.Empty,
                "AdminOperations" => IsAdminOperation(request.Operation) && !IsAuthorizedAdmin(request.UserId) ? "Admin operation requires elevated privileges" : string.Empty,
                _ => string.Empty
            };
        }

        private decimal CalculateRiskScore(RiskAssessmentRequest request)
        {
            decimal baseScore = 10;

            if (request.Amount > 50000) baseScore += 15;
            if (request.TransactionType == "crypto") baseScore += 10;
            if (request.Currency != "USD" && request.Currency != "EUR") baseScore += 5;

            return baseScore;
        }

        private bool IsBusinessHours()
        {
            var now = DateTime.UtcNow;
            return now.DayOfWeek != DayOfWeek.Saturday && now.DayOfWeek != DayOfWeek.Sunday &&
                   now.Hour >= 8 && now.Hour <= 18;
        }

        private bool IsAdminOperation(string operation)
        {
            var adminOps = new[] { "delete", "destroy", "configure", "admin_transfer" };
            return adminOps.Contains(operation);
        }

        private bool IsAuthorizedAdmin(string userId)
        {
            return !string.IsNullOrEmpty(userId) && userId.Contains("admin");
        }

        private List<PolicyRule> InitializeDefaultPolicies()
        {
            return new List<PolicyRule>
            {
                new PolicyRule
                {
                    Id = "POL001",
                    Name = "MaxTransferAmount",
                    Type = "transfer",
                    Condition = "amount > 5000000",
                    Action = "block",
                    IsActive = true,
                    Priority = 1,
                    CreatedAt = DateTime.UtcNow
                },
                new PolicyRule
                {
                    Id = "POL002",
                    Name = "SameVaultTransfer",
                    Type = "transfer",
                    Condition = "fromVault == toVault",
                    Action = "block",
                    IsActive = true,
                    Priority = 2,
                    CreatedAt = DateTime.UtcNow
                },
                new PolicyRule
                {
                    Id = "POL003",
                    Name = "BusinessHours",
                    Type = "transfer",
                    Condition = "time outside business hours",
                    Action = "warn",
                    IsActive = true,
                    Priority = 3,
                    CreatedAt = DateTime.UtcNow
                },
                new PolicyRule
                {
                    Id = "POL004",
                    Name = "VaultDeletion",
                    Type = "vault",
                    Condition = "operation == delete",
                    Action = "warn",
                    IsActive = true,
                    Priority = 1,
                    CreatedAt = DateTime.UtcNow
                }
            };
        }
    }
}
