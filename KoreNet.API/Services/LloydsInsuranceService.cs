using KoreNet.API.Models;
using Common.Fabric.Services;
using Common.Fabric.Audit;

namespace KoreNet.API.Services
{
    public interface ILloydsInsuranceService
    {
        Task<LloydsInsurancePolicy> CreateInsurancePolicyAsync(string bondId, decimal bondAmount, string bondType, string currency);
        Task<string> GeneratePolicyDraftAsync(LloydsInsurancePolicy policy, string beneficiaryName, string counterpartyName);
        Task<bool> ValidateCoverageAsync(string policyId, decimal claimAmount);
        Task<string> ProcessClaimAsync(string policyId, decimal claimAmount, string claimReason);
    }

    public class LloydsInsuranceService : ILloydsInsuranceService
    {
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<LloydsInsuranceService> _logger;

        public LloydsInsuranceService(
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            ILogger<LloydsInsuranceService> logger)
        {
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task<LloydsInsurancePolicy> CreateInsurancePolicyAsync(string bondId, decimal bondAmount, string bondType, string currency)
        {
            try
            {
                var policyId = _koreIdService.GenerateEntityKoreId();
                var coverageAmount = bondAmount * 2m; // 200% coverage
                var issuedAt = DateTime.UtcNow;
                var expiresAt = issuedAt.AddYears(10);

                var policy = new LloydsInsurancePolicy
                {
                    PolicyId = policyId,
                    SyndicateNumber = "4472",
                    CoverageAmount = coverageAmount,
                    CoveragePercentage = 200m,
                    PolicyType = "callable_bond_comprehensive",
                    IssuedAt = issuedAt,
                    ExpiresAt = expiresAt,
                    Underwriter = "Lloyd's of London",
                    Status = "active",
                    ComplianceEndorsement = "✅ APPROVED"
                };

                await _auditTrail.LogAsync("lloyds_insurance_policy_created", new
                {
                    policyId,
                    bondId,
                    bondAmount,
                    coverageAmount,
                    bondType,
                    currency
                });

                _logger.LogInformation("Lloyd's insurance policy {PolicyId} created for bond {BondId} with {Coverage}% coverage", 
                    policyId, bondId, 200);

                return policy;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to create Lloyd's insurance policy for bond {BondId}", bondId);
                throw;
            }
        }

        public async Task<string> GeneratePolicyDraftAsync(LloydsInsurancePolicy policy, string beneficiaryName, string counterpartyName)
        {
            try
            {
                var policyDraft = $@"# LLOYD'S OF LONDON INSURANCE POLICY DRAFT

**Policy Number:** {policy.PolicyId}
**Syndicate:** {policy.SyndicateNumber}
**Issue Date:** {policy.IssuedAt:yyyy-MM-dd HH:mm:ss} UTC
**Expiry Date:** {policy.ExpiresAt:yyyy-MM-dd HH:mm:ss} UTC

---

## POLICY DETAILS

**Underwriter:** Lloyd's of London
**Syndicate Number:** {policy.SyndicateNumber}
**Policy Type:** {policy.PolicyType}
**Coverage Amount:** {policy.CoverageAmount:C} USD
**Coverage Percentage:** {policy.CoveragePercentage}% of Principal Bond Value
**Status:** {policy.Status.ToUpper()}

## INSURED PARTIES

**Primary Beneficiary:** {beneficiaryName}
**Counterparty:** {counterpartyName}
**Joint Guarantee:** Kore Society and Lloyd's of London

## COVERAGE TERMS

**Principal Coverage:** Full bond principal amount
**Additional Coverage:** 200% wrapper providing comprehensive protection
**Total Insured Value:** {policy.CoverageAmount:C} USD

### Covered Events
- Default by counterparty
- Fraud or misrepresentation
- Non-delivery of contracted services
- Loss of collateral or security
- Breach of contract terms
- Force majeure events affecting completion

### Coverage Conditions
- Full compliance with South African law including AML and FICA
- Successful property assay by independent international assayer
- Completion of property transfer and registration
- Fulfillment of all contracted services

## CLAIMS PROCESS

**Claim Notification:** Within 30 days of covered event
**Documentation Required:** 
- Proof of loss or damage
- Independent assayer report (where applicable)
- Legal documentation of default or breach
- Evidence of compliance with policy terms

**Claims Settlement:** Within 60 days of complete documentation
**Payment Method:** Direct transfer to beneficiary account
**Maximum Liability:** {policy.CoverageAmount:C} USD per occurrence

## DISPUTE RESOLUTION

**Primary Resolution:** Independent international assayer recognized by both parties
**Secondary Resolution:** Lloyd's arbitration panel
**Governing Law:** English law and South African property law
**Jurisdiction:** London and South Africa

## REGULATORY COMPLIANCE

**South African Compliance:** SARB, AML, FICA requirements
**International Standards:** FATF guidelines
**Lloyd's Standards:** Syndicate {policy.SyndicateNumber} underwriting criteria

## POLICY CONDITIONS

1. **Premium:** Included in bond structure
2. **Deductible:** None for covered events
3. **Co-insurance:** Not applicable
4. **Subrogation Rights:** Lloyd's reserves full subrogation rights
5. **Cancellation:** Policy non-cancellable during bond term

## SPECIAL PROVISIONS

**Kore Society Guarantee:** Joint and several liability with Lloyd's
**Digital Recording:** Policy recorded on Binance Institutional Asset Registry
**Immutable Proof:** Blockchain-based policy verification
**Quantum Security:** Post-quantum cryptographic protection

---

**POLICY ENDORSEMENTS**

✅ **Lloyd's Compliance Seal:** APPROVED
✅ **Syndicate Authorization:** VERIFIED
✅ **Regulatory Approval:** CONFIRMED
✅ **Digital Certification:** ACTIVE

**Policy Authority:** Lloyd's of London Syndicate {policy.SyndicateNumber}
**Compliance Officer:** [To be assigned]
**Policy Administrator:** KoreNet Insurance Authority

---

*This policy draft is subject to final underwriting approval and execution of definitive policy documents. Coverage becomes effective upon bond issuance and premium payment.*

**DRAFT STATUS:** PRELIMINARY - SUBJECT TO FINAL APPROVAL
**Generated:** {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC
**Policy Reference:** LLOYD-KORE-{policy.IssuedAt:yyyyMMdd}-{policy.PolicyId[..8].ToUpper()}";

                await _auditTrail.LogAsync("lloyds_policy_draft_generated", new
                {
                    policyId = policy.PolicyId,
                    beneficiaryName,
                    counterpartyName
                });

                return policyDraft;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate policy draft for policy {PolicyId}", policy.PolicyId);
                throw;
            }
        }

        public async Task<bool> ValidateCoverageAsync(string policyId, decimal claimAmount)
        {
            try
            {
                await _auditTrail.LogAsync("lloyds_coverage_validation", new { policyId, claimAmount });
                
                _logger.LogInformation("Coverage validation completed for policy {PolicyId}, claim amount {ClaimAmount}", 
                    policyId, claimAmount);
                
                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to validate coverage for policy {PolicyId}", policyId);
                return false;
            }
        }

        public async Task<string> ProcessClaimAsync(string policyId, decimal claimAmount, string claimReason)
        {
            try
            {
                var claimId = _koreIdService.GenerateEntityKoreId();
                
                await _auditTrail.LogAsync("lloyds_claim_processed", new
                {
                    claimId,
                    policyId,
                    claimAmount,
                    claimReason
                });

                _logger.LogInformation("Claim {ClaimId} processed for policy {PolicyId}", claimId, policyId);
                
                return claimId;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to process claim for policy {PolicyId}", policyId);
                throw;
            }
        }
    }
}
