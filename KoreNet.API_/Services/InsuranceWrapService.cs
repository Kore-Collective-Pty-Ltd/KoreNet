using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using KoreNet.API.Models;
using System;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface IInsuranceWrapService
    {
        Task<InsuranceWrapResult> TriggerSubrogationProcessAsync(SubrogationRequest request);
        Task<InsuranceWrapResult> ValidateInsuranceCoverageAsync(string claimId, decimal amount);
        Task<InsuranceWrapResult> ProcessRiskMitigationAsync(RiskMitigationRequest request);
        Task<InsuranceWrapResult> ProcessClaimAsync(string claimId, decimal obligeeAmount, decimal lenderAmount);
    }

    public class InsuranceWrapService : IInsuranceWrapService
    {
        private readonly ILogger<InsuranceWrapService> _logger;
        private readonly IAuditTrail _auditTrail;

        public InsuranceWrapService(
            ILogger<InsuranceWrapService> logger, 
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _auditTrail = auditTrail;
        }

        public async Task<InsuranceWrapResult> TriggerSubrogationProcessAsync(SubrogationRequest request)
        {
            await _auditTrail.LogAsync("InsuranceSubrogationEvidenceRequired", new
            { 
                claimId = request.ClaimId, 
                amount = request.Amount,
                policyNumber = request.PolicyNumber,
                beneficiaryId = request.BeneficiaryId,
                obligeeId = request.ObligeeId,
                lenderId = request.LenderId
            });

            _logger.LogWarning("Insurance subrogation requires an authoritative case and recovery receipt");

            return new InsuranceWrapResult 
            { 
                Success = false,
                Status = "SUBROGATION_EVIDENCE_REQUIRED",
                ErrorMessage = "Audit recording does not initiate subrogation; an authoritative recovery workflow is required."
            };
        }

        public async Task<InsuranceWrapResult> ValidateInsuranceCoverageAsync(string claimId, decimal amount)
        {
            await _auditTrail.LogAsync("InsuranceCoverageValidation", new { claimId, amount });

            _logger.LogInformation("Validating insurance coverage for claim {ClaimId} with amount {Amount}", claimId, amount);

            return new InsuranceWrapResult 
            { 
                Success = false,
                Status = "COVERAGE_EVIDENCE_REQUIRED",
                ErrorMessage = "Claim-linked policy, effective dates, currency, limits and exclusions must be verified."
            };
        }

        public async Task<InsuranceWrapResult> ProcessRiskMitigationAsync(RiskMitigationRequest request)
        {
            await _auditTrail.LogAsync("RiskMitigationProcessing", new 
            { 
                claimId = request.ClaimId,
                riskType = request.RiskType,
                exposureAmount = request.ExposureAmount,
                entityId = request.EntityId
            });

            _logger.LogInformation("Processing risk mitigation for claim {ClaimId} with risk type {RiskType}", 
                request.ClaimId, request.RiskType);

            return new InsuranceWrapResult 
            { 
                Success = false,
                Status = "MITIGATION_EVIDENCE_REQUIRED",
                ErrorMessage = "Audit recording does not establish risk mitigation."
            };
        }

        public async Task<InsuranceWrapResult> ProcessClaimAsync(string claimId, decimal obligeeAmount, decimal lenderAmount)
        {
            await _auditTrail.LogAsync("InsuranceClaimProcessing", new 
            { 
                claimId, 
                obligeeAmount, 
                lenderAmount,
                totalAmount = obligeeAmount + lenderAmount
            });

            _logger.LogInformation("Processing insurance claim {ClaimId} - Obligee: {ObligeeAmount}, Lender: {LenderAmount}", 
                claimId, obligeeAmount, lenderAmount);

            return new InsuranceWrapResult 
            { 
                Success = false,
                Status = "CLAIM_PROCESSING_EVIDENCE_REQUIRED",
                ErrorMessage = "Claim approval and authoritative reimbursement evidence are required. No claim was processed."
            };
        }
    }
}
