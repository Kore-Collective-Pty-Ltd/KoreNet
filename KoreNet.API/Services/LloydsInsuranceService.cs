using KoreNet.API.Models;
using global::Common.Fabric.Services;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Services
{
    public interface ILloydsInsuranceService
    {
        Task<LloydsInsurancePolicy> CreateInsurancePolicyAsync(string bondId, decimal bondAmount, string bondType, string currency, decimal payoutMultiplier = 2.0m);
        Task<string> GeneratePolicyDraftAsync(LloydsInsurancePolicy policy, string beneficiaryName, string counterpartyName);
        Task<bool> ValidateCoverageAsync(string policyId, decimal claimAmount);
        Task<string> ProcessClaimAsync(string policyId, decimal claimAmount, string claimReason);
    }

    public class LloydsInsuranceService : ILloydsInsuranceService
    {
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<LloydsInsuranceService> _logger;

        public LloydsInsuranceService(
            IAuditTrail auditTrail,
            ILogger<LloydsInsuranceService> logger)
        {
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task<LloydsInsurancePolicy> CreateInsurancePolicyAsync(string bondId, decimal bondAmount, string bondType, string currency, decimal payoutMultiplier = 2.0m)
        {
            var policyId = $"POL-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            try
            {
                var coverageAmount = bondAmount * payoutMultiplier;
                var coveragePercentage = payoutMultiplier * 100m;
                var issuedAt = DateTime.UtcNow;
                var expiresAt = issuedAt.AddYears(10);

                var policy = new LloydsInsurancePolicy
                {
                    PolicyId = policyId,
                    SyndicateNumber = "4472",
                    CoverageAmount = coverageAmount,
                    CoveragePercentage = coveragePercentage,
                    PolicyType = "callable_bond_comprehensive",
                    IssuedAt = issuedAt,
                    ExpiresAt = expiresAt,
                    Underwriter = "Lloyd's of London",
                    // Draft record only - no Lloyd's submission has occurred, so the
                    // policy is NOT active and endorsement is pending.
                    Status = "draft_pending_underwriting",
                    ComplianceEndorsement = "PENDING",
                    ContactName = "To be assigned by underwriter",
                    ContactEmail = "pending@korenet.cloud",
                    ContactPhone = "pending",
                    Currency = currency
                };

                await _auditTrail.LogAsync("lloyds_insurance_policy_created", new
                {
                    policyId,
                    bondId,
                    bondAmount,
                    coverageAmount,
                    coveragePercentage,
                    bondType,
                    currency,
                    payoutMultiplier
                });

                _logger.LogInformation("Lloyd's insurance policy {PolicyId} created for bond {BondId} with {Coverage}% coverage ({CoverageAmount} {Currency})", 
                    policyId, bondId, coveragePercentage, coverageAmount, currency);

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
**Coverage Amount:** {policy.CoverageAmount:C} {policy.Currency}
**Coverage Percentage:** {policy.CoveragePercentage}% of Principal Bond Value
**Status:** {policy.Status.ToUpper()}

## INSURED PARTIES

**Primary Beneficiary:** {beneficiaryName}
**Counterparty:** {counterpartyName}
**Joint Guarantee:** Kore Society and Lloyd's of London

## COVERAGE TERMS

**Principal Coverage:** Full bond principal amount
**Additional Coverage:** {policy.CoveragePercentage}% wrapper providing comprehensive protection
**Total Insured Value:** {policy.CoverageAmount:C} {policy.Currency}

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
**Maximum Liability:** {policy.CoverageAmount:C} {policy.Currency} per occurrence

## CALLING & CLAIMING PROCEDURES

### How to Call the Bond

**Step 1: Eligibility Verification**
- Verify you are an authorized attorney with active access to the bond
- Confirm the bond is within the callable window period
- Ensure all required documentation is prepared

**Step 2: Submit Call Notice**
- Email call notice to: {policy.ContactEmail}
- Include: Bond ID, Policy ID, Call amount (full or partial), Justification
- Attach: Purchase agreement (if applicable), Attorney authorization, LICK signature

**Step 3: Documentation Review**
- Lloyd's will review within 5 business days
- May request additional documentation
- Compliance verification performed

**Step 4: Call Execution**
- Upon approval, funds released within 10 business days
- Payment via SWIFT transfer to designated account
- Confirmation sent to all authorized parties

### How to Submit an Insurance Claim

**Step 1: Claim Notification**
- Submit claim within 30 days of covered event
- Contact: {policy.ContactName} at {policy.ContactEmail} or {policy.ContactPhone}
- Provide: Bond ID, Policy ID, Claim type, Claim amount

**Step 2: Required Documentation**
- Proof of loss or damage
- Independent assayer report (where applicable)
- Legal documentation of default or breach
- Evidence of compliance with policy terms
- All supporting contracts and agreements

**Step 3: Claims Assessment**
- Lloyd's assigns claims adjuster within 3 business days
- Investigation and verification period: 30-45 days
- May require additional documentation or site visits
- Compliance with policy terms verified

**Step 4: Claims Settlement**
- Decision communicated within 60 days of complete documentation
- Payment via direct transfer to beneficiary account
- Maximum payout: {policy.CoverageAmount:C} {policy.Currency} per occurrence
- Settlement includes interest from claim date

### Contact Information

**Primary Claims Contact:**
- Name: {policy.ContactName}
- Email: {policy.ContactEmail}
- Phone: {policy.ContactPhone}
- Hours: Monday-Friday, 9:00 AM - 5:00 PM GMT

**Emergency Claims Hotline:**
- Phone: +44 20 7327 5000 (24/7)
- For urgent claims requiring immediate attention

**Mailing Address:**
Lloyd's of London
One Lime Street
London EC3M 7HA
United Kingdom

### Service Level Agreements

- **Call Notice Acknowledgment:** Within 1 business day
- **Call Review Decision:** Within 5 business days
- **Call Execution:** Within 10 business days of approval
- **Claim Acknowledgment:** Within 1 business day
- **Claim Investigation:** 30-45 days
- **Claim Settlement:** Within 60 days of complete documentation
- **Payment Processing:** Within 5 business days of approval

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

**Kore Society Guarantee:** Proposed joint and several liability structure - subject to underwriting
**Digital Recording:** Registry recording pending - not yet executed
**Immutable Proof:** Blockchain-based policy verification pending - not yet anchored
**Quantum Security:** Post-quantum cryptographic protection

---

**POLICY ENDORSEMENTS**

⏳ **Lloyd's Compliance Seal:** PENDING - not submitted for underwriting
⏳ **Syndicate Authorization:** PENDING
⏳ **Regulatory Approval:** PENDING
⏳ **Digital Certification:** PENDING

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
                // No underwriter integration exists to confirm coverage - fail closed.
                await _auditTrail.LogAsync("lloyds_coverage_validation_unavailable", new { policyId, claimAmount });

                _logger.LogWarning("Coverage cannot be validated for policy {PolicyId} - no underwriter integration configured", policyId);

                return false;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to validate coverage for policy {PolicyId}", policyId);
                return false;
            }
        }

        public async Task<string> ProcessClaimAsync(string policyId, decimal claimAmount, string claimReason)
        {
            var claimId = $"CLAIM-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            try
            {
                // Internal claim reference only - no external underwriter submission
                // has occurred and no settlement is implied by this identifier.
                await _auditTrail.LogAsync("lloyds_claim_recorded_pending_submission", new
                {
                    claimId,
                    policyId,
                    claimAmount,
                    claimReason
                });

                _logger.LogInformation("Claim {ClaimId} recorded for policy {PolicyId} - external submission pending", claimId, policyId);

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
