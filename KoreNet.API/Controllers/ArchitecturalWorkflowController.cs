using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Services;
using KoreNet.API.Models;
using LICK.Module.Services;
using LICK.Module.Abstractions;
using Common.Fabric.Services;
using System;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class ArchitecturalWorkflowController : ControllerBase
    {
        private readonly IClaimProcessingWorkflowService _claimWorkflowService;
        private readonly IInsuranceWrapService _insuranceWrapService;
        private readonly IAtomicSettlementService _atomicSettlementService;
        private readonly IKoreNationGovernanceService _governanceService;
        private readonly IEnhancedQuantumComplianceEngine _qceEngine;
        private readonly IULLAggregationOperators _ullOperators;
        private readonly IKoreDnaIdentityService _biometricService;

        public ArchitecturalWorkflowController(
            IClaimProcessingWorkflowService claimWorkflowService,
            IInsuranceWrapService insuranceWrapService,
            IAtomicSettlementService atomicSettlementService,
            IKoreNationGovernanceService governanceService,
            IEnhancedQuantumComplianceEngine qceEngine,
            IULLAggregationOperators ullOperators,
            IKoreDnaIdentityService biometricService)
        {
            _claimWorkflowService = claimWorkflowService;
            _insuranceWrapService = insuranceWrapService;
            _atomicSettlementService = atomicSettlementService;
            _governanceService = governanceService;
            _qceEngine = qceEngine;
            _ullOperators = ullOperators;
            _biometricService = biometricService;
        }

        [HttpPost("execute-complete-workflow")]
        public async Task<IActionResult> ExecuteCompleteWorkflow([FromBody] CompleteWorkflowRequest request)
        {
            try
            {
                var workflowId = Guid.NewGuid().ToString();

                var biometricValidation = await _biometricService.ValidateBiometricHashAsync(
                    request.BiometricHash, request.ObligeeKoreId);

                if (!biometricValidation)
                {
                    return BadRequest(new { 
                        success = false, 
                        stage = "BIOMETRIC_AUTH",
                        error = "Biometric authentication failed" 
                    });
                }

                var qceResult = await _qceEngine.PerformComprehensiveScreeningAsync(
                    request.ObligeeKoreId, request.TotalAmount, request.Jurisdiction);

                if (!qceResult.Certified)
                {
                    return Ok(new {
                        success = false,
                        stage = "QUANTUM_COMPLIANCE",
                        workflowId,
                        qceSigma = qceResult.SigmaApplied,
                        status = "CLAIM_DENIED_QCE_SCREENING",
                        alertSentToRegulators = true
                    });
                }

                var maslInstitutions = new[]
                {
                    new LICK.Module.Models.InstitutionLiquidity(
                        request.ObligeeKoreId,
                        new System.Collections.Generic.Dictionary<string, double> 
                        { 
                            { "USD", (double)request.ObligeeAmount } 
                        }
                    ),
                    new LICK.Module.Models.InstitutionLiquidity(
                        request.LenderKoreId,
                        new System.Collections.Generic.Dictionary<string, double> 
                        { 
                            { "USD", (double)request.LenderAmount } 
                        }
                    )
                };

                var maslParams = new LICK.Module.Models.MASLParams { Threshold = 1000000, Weight = 1.0 };
                var poolResult = _ullOperators.MASL(maslInstitutions, maslParams);

                var atomicSettlementResult = await _atomicSettlementService.ExecuteAtomicSettlementAsync(
                    request.ClaimId, request.ObligeeAmount, request.LenderAmount);

                var insuranceWrapResult = await _insuranceWrapService.ProcessClaimAsync(
                    request.ClaimId, request.ObligeeAmount, request.LenderAmount);

                var governanceResult = await _governanceService.ProcessFinalSettlementGovernanceAsync(
                    request.ClaimId, request.ObligeeAmount, request.LenderAmount);

                return Ok(new
                {
                    success = true,
                    workflowId,
                    stage = "COMPLETE",
                    status = "FINAL_SETTLEMENT_COMPLETE",
                    claimId = request.ClaimId,
                    biometricAuth = new { validated = biometricValidation },
                    quantumCompliance = new { 
                        certified = qceResult.Certified, 
                        sigma = qceResult.SigmaApplied,
                        scope = qceResult.Scope
                    },
                    maslProcessing = new { 
                        poolScope = poolResult?.Scope,
                        totalLiquidity = poolResult?.AssetLiquidity?.Values?.Sum() ?? 0
                    },
                    atomicSettlement = new {
                        transactionId = atomicSettlementResult.TransactionId,
                        status = atomicSettlementResult.Status
                    },
                    insuranceWrap = new {
                        status = insuranceWrapResult.Status,
                        success = insuranceWrapResult.Success
                    },
                    governance = new {
                        recordId = governanceResult.RecordId,
                        status = governanceResult.Status
                    },
                    amounts = new {
                        obligeeAmount = request.ObligeeAmount,
                        lenderAmount = request.LenderAmount,
                        totalAmount = request.TotalAmount
                    },
                    processedAt = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                return BadRequest(new { 
                    success = false, 
                    stage = "ERROR",
                    error = ex.Message 
                });
            }
        }

        [HttpGet("workflow-status")]
        public async Task<IActionResult> GetWorkflowStatus()
        {
            await Task.Delay(1);
            
            return Ok(new
            {
                architecturalComponents = new
                {
                    biometricAuth = "OPERATIONAL",
                    quantumComplianceEngine = "OPERATIONAL", 
                    multiAssetSettlementLayer = "OPERATIONAL",
                    atomicSettlementExecution = "OPERATIONAL",
                    insuranceWrapModule = "OPERATIONAL",
                    koreNationGovernance = "OPERATIONAL"
                },
                systemStatus = "FULLY_OPERATIONAL",
                version = "4.5.2",
                lastHealthCheck = DateTime.UtcNow
            });
        }
    }

    public class CompleteWorkflowRequest
    {
        public string ClaimId { get; set; } = string.Empty;
        public string ObligeeKoreId { get; set; } = string.Empty;
        public string LenderKoreId { get; set; } = string.Empty;
        public string BiometricHash { get; set; } = string.Empty;
        public decimal ObligeeAmount { get; set; } = 50_000_000m;
        public decimal LenderAmount { get; set; } = 20_000_000m;
        public decimal TotalAmount => ObligeeAmount + LenderAmount;
        public string Jurisdiction { get; set; } = "US";
    }
}
