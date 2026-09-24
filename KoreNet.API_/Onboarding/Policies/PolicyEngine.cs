using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Fabric.Data.Entities.UnifiedOnboarding;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Onboarding.Policies
{
    public class PolicyEvaluationResult
    {
        public bool Allowed { get; set; }
        public List<PolicyViolation> Violations { get; set; } = new();
        public List<string> AppliedPolicies { get; set; } = new();
        public bool RequiresHumanGate { get; set; }
        public string HumanGateActor { get; set; } = string.Empty;
    }

    public class PolicyViolation
    {
        public string PolicyPack { get; set; } = string.Empty;
        public string PolicyId { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string Severity { get; set; } = string.Empty;
        public bool IsBlocking { get; set; }
    }

    public interface IPolicyPack
    {
        string PackId { get; }
        string PackName { get; }
        bool AppliesToEntityType(OnboardingEntityType entityType);
        Task<List<PolicyViolation>> EvaluateAsync(OnboardingCaseEntity caseEntity, string action, Dictionary<string, object> context);
    }

    public interface IOnboardingPolicyEngine
    {
        Task<PolicyEvaluationResult> EvaluateAsync(OnboardingCaseEntity caseEntity, string action, Dictionary<string, object> context);
    }

    public sealed class OnboardingPolicyEngine : IOnboardingPolicyEngine
    {
        private readonly IEnumerable<IPolicyPack> _policyPacks;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<OnboardingPolicyEngine> _logger;

        public OnboardingPolicyEngine(
            IEnumerable<IPolicyPack> policyPacks,
            IAuditTrail auditTrail,
            ILogger<OnboardingPolicyEngine> logger)
        {
            _policyPacks = policyPacks;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task<PolicyEvaluationResult> EvaluateAsync(
            OnboardingCaseEntity caseEntity, string action, Dictionary<string, object> context)
        {
            var result = new PolicyEvaluationResult { Allowed = true };
            var applicablePacks = _policyPacks
                .Where(p => p.AppliesToEntityType(caseEntity.EntityType))
                .ToList();

            foreach (var pack in applicablePacks)
            {
                var violations = await pack.EvaluateAsync(caseEntity, action, context);
                result.Violations.AddRange(violations);
                result.AppliedPolicies.Add(pack.PackId);

                if (violations.Any(v => v.IsBlocking))
                    result.Allowed = false;
            }

            if (caseEntity.EntityType == OnboardingEntityType.KINGDOM
                || caseEntity.RiskTier == OnboardingRiskTier.CRITICAL)
            {
                result.RequiresHumanGate = true;
                result.HumanGateActor = "bryan@korenet.cloud";
            }

            await _auditTrail.LogAsync("policy_evaluation", new
            {
                caseId = caseEntity.CaseId,
                action,
                allowed = result.Allowed,
                violationCount = result.Violations.Count,
                appliedPacks = result.AppliedPolicies,
                requiresHumanGate = result.RequiresHumanGate
            });

            return result;
        }
    }

    public sealed class PlatformSecurityPolicyPack : IPolicyPack
    {
        public string PackId => "pack_a";
        public string PackName => "Platform Security Policy";

        public bool AppliesToEntityType(OnboardingEntityType entityType) => true;

        public Task<List<PolicyViolation>> EvaluateAsync(
            OnboardingCaseEntity caseEntity, string action, Dictionary<string, object> context)
        {
            var violations = new List<PolicyViolation>();

            if (action == "provision" || action == "activate")
            {
                if (string.IsNullOrEmpty(caseEntity.PayloadSignature))
                {
                    violations.Add(new PolicyViolation
                    {
                        PolicyPack = PackId,
                        PolicyId = "sec_001_signed_payload",
                        Description = "Signed payload enforcement: payload must be signed for provisioning/activation",
                        Severity = "HIGH",
                        IsBlocking = false
                    });
                }
            }

            if (caseEntity.RiskTier == OnboardingRiskTier.CRITICAL && action == "activate")
            {
                violations.Add(new PolicyViolation
                {
                    PolicyPack = PackId,
                    PolicyId = "sec_002_critical_risk_gate",
                    Description = "Critical risk entities require executive sign-off before activation",
                    Severity = "CRITICAL",
                    IsBlocking = true
                });
            }

            if (string.IsNullOrEmpty(caseEntity.SourceIp))
            {
                violations.Add(new PolicyViolation
                {
                    PolicyPack = PackId,
                    PolicyId = "sec_003_zero_trust",
                    Description = "Zero trust: source IP must be recorded for all operations",
                    Severity = "MEDIUM",
                    IsBlocking = false
                });
            }

            return Task.FromResult(violations);
        }
    }

    public sealed class GovernanceControlPolicyPack : IPolicyPack
    {
        public string PackId => "pack_b";
        public string PackName => "Governance & Control Policy";

        public bool AppliesToEntityType(OnboardingEntityType entityType) => true;

        public Task<List<PolicyViolation>> EvaluateAsync(
            OnboardingCaseEntity caseEntity, string action, Dictionary<string, object> context)
        {
            var violations = new List<PolicyViolation>();

            if (action == "provision" && caseEntity.State != OnboardingState.APPROVED)
            {
                violations.Add(new PolicyViolation
                {
                    PolicyPack = PackId,
                    PolicyId = "gov_001_approval_required",
                    Description = "Provisioning requires prior approval",
                    Severity = "CRITICAL",
                    IsBlocking = true
                });
            }

            if (action == "activate" && caseEntity.State != OnboardingState.VERIFYING)
            {
                violations.Add(new PolicyViolation
                {
                    PolicyPack = PackId,
                    PolicyId = "gov_002_verification_required",
                    Description = "Activation requires completed verification",
                    Severity = "CRITICAL",
                    IsBlocking = true
                });
            }

            if ((action == "provision" || action == "integrate" || action == "activate")
                && string.IsNullOrEmpty(caseEntity.AuditHash))
            {
                violations.Add(new PolicyViolation
                {
                    PolicyPack = PackId,
                    PolicyId = "gov_003_evidence_generation",
                    Description = "Evidence must be generated for privileged actions",
                    Severity = "HIGH",
                    IsBlocking = false
                });
            }

            return Task.FromResult(violations);
        }
    }

    public sealed class SovereignPolicyPack : IPolicyPack
    {
        public string PackId => "pack_c";
        public string PackName => "Sovereign Policy";

        public bool AppliesToEntityType(OnboardingEntityType entityType)
        {
            return entityType == OnboardingEntityType.COUNTRY
                || entityType == OnboardingEntityType.KINGDOM;
        }

        public Task<List<PolicyViolation>> EvaluateAsync(
            OnboardingCaseEntity caseEntity, string action, Dictionary<string, object> context)
        {
            var violations = new List<PolicyViolation>();

            if (caseEntity.EntityType == OnboardingEntityType.KINGDOM)
            {
                if (action == "provision" || action == "activate")
                {
                    var hasRoyalApproval = context.TryGetValue("royal_approval", out var approved)
                        && approved is bool b && b;

                    if (!hasRoyalApproval)
                    {
                        violations.Add(new PolicyViolation
                        {
                            PolicyPack = PackId,
                            PolicyId = "sov_001_dual_control",
                            Description = "Kingdom entities require dual control (government + royal) approval",
                            Severity = "CRITICAL",
                            IsBlocking = true
                        });
                    }
                }

                if (action == "issue_credentials")
                {
                    violations.Add(new PolicyViolation
                    {
                        PolicyPack = PackId,
                        PolicyId = "sov_002_dual_trust_root",
                        Description = "Kingdom credential issuance should consider dual trust roots (Gov CA + Royal CA)",
                        Severity = "MEDIUM",
                        IsBlocking = false
                    });
                }
            }

            if (action == "activate")
            {
                violations.Add(new PolicyViolation
                {
                    PolicyPack = PackId,
                    PolicyId = "sov_003_separate_audit",
                    Description = "Sovereign entities require separate audit stream verification before activation",
                    Severity = "HIGH",
                    IsBlocking = false
                });
            }

            return Task.FromResult(violations);
        }
    }
}
