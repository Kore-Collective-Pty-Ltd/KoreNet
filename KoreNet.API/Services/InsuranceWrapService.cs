using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Services;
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
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
            
            await _auditTrail.LogAsync("InsuranceSubrogationTriggered", new 
            { 
                subrogationId,
                claimId = request.ClaimId, 
                amount = request.Amount,
                policyNumber = request.PolicyNumber,
                beneficiaryId = request.BeneficiaryId,
                obligeeId = request.ObligeeId,
                lenderId = request.LenderId
            });

            _logger.LogInformation("Insurance subrogation process triggered for claim {ClaimId} with subrogation ID {SubrogationId}", 
                request.ClaimId, subrogationId);

            return new InsuranceWrapResult 
            { 
                Success = true, 
                SubrogationId = subrogationId,
                Status = "SUBROGATION_INITIATED"
            };
        }

        public async Task<InsuranceWrapResult> ValidateInsuranceCoverageAsync(string claimId, decimal amount)
        {
            await _auditTrail.LogAsync("InsuranceCoverageValidation", new { claimId, amount });

            _logger.LogInformation("Validating insurance coverage for claim {ClaimId} with amount {Amount}", claimId, amount);

            var coverageValid = amount <= 50_000_000m;
            
            return new InsuranceWrapResult 
            { 
                Success = coverageValid, 
                Status = coverageValid ? "COVERAGE_VALIDATED" : "COVERAGE_INSUFFICIENT",
                ErrorMessage = coverageValid ? string.Empty : "Amount exceeds maximum coverage limit"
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
                Success = true, 
                Status = "RISK_MITIGATED" 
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
                Success = true, 
                Status = "CLAIM_PROCESSED" 
            };
        }
    }
}
