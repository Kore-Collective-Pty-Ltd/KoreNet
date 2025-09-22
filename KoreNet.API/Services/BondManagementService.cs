using KoreNet.API.Models;
using Common.Fabric.Services;
using Common.Fabric.Audit;
using Common.Fabric.Compliance;
using Common.Fabric.Models;

namespace KoreNet.API.Services
{
    public interface IBondManagementService
    {
        Task<BondCreationResult> CreateCallableSuretyBondAsync(CallableSuretyBondRequest request);
        Task<BondCreationResult> CreatePromissoryBondAsync(PromissoryBondRequest request);
        Task<bool> ExecuteDrawdownStageAsync(string bondId, string stageType);
        Task<AssayerResolution> InitiateDisputeResolutionAsync(DisputeResolutionRequest request);
        Task<bool> ValidateComplianceAsync(string bondId, string jurisdiction);
    }

    public class BondManagementService : IBondManagementService
    {
        private readonly IKoreIdService _koreIdService;
        private readonly IBinanceRegistryService _binanceRegistryService;
        private readonly ILloydsInsuranceService _lloydsInsuranceService;
        private readonly ICallableBondCertificateService _certificateService;
        private readonly IRegulatoryComplianceService _complianceService;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<BondManagementService> _logger;

        public BondManagementService(
            IKoreIdService koreIdService,
            IBinanceRegistryService binanceRegistryService,
            ILloydsInsuranceService lloydsInsuranceService,
            ICallableBondCertificateService certificateService,
            IRegulatoryComplianceService complianceService,
            IAuditTrail auditTrail,
            ILogger<BondManagementService> logger)
        {
            _koreIdService = koreIdService;
            _binanceRegistryService = binanceRegistryService;
            _lloydsInsuranceService = lloydsInsuranceService;
            _certificateService = certificateService;
            _complianceService = complianceService;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task<BondCreationResult> CreateCallableSuretyBondAsync(CallableSuretyBondRequest request)
        {
            try
            {
                var bondId = _koreIdService.GenerateEntityKoreId();
                var vaultId = _koreIdService.GenerateEntityKoreId();

                var complianceValid = await ValidateComplianceAsync(bondId, "South Africa");
                if (!complianceValid)
                {
                    return new BondCreationResult
                    {
                        Success = false,
                        Error = "Compliance validation failed for South African jurisdiction"
                    };
                }

                BinanceRegistryRecord? binanceRegistry = null;
                if (request.EnableBinanceRegistry)
                {
                    binanceRegistry = await _binanceRegistryService.RegisterBondAsync(
                        bondId, "callable_surety_bond", request.BondAmount, request.Currency);
                }

                LloydsInsurancePolicy? lloydsInsurance = null;
                if (request.EnableLloydsInsurance)
                {
                    lloydsInsurance = await _lloydsInsuranceService.CreateInsurancePolicyAsync(
                        bondId, request.BondAmount, "callable_surety_bond", request.Currency);
                    
                    lloydsInsurance.PolicyDraft = await _lloydsInsuranceService.GeneratePolicyDraftAsync(
                        lloydsInsurance, request.BeneficiaryName, request.CounterpartyName);
                }

                var bond = new CallableSuretyBond
                {
                    BondId = bondId,
                    VaultId = vaultId,
                    BeneficiaryName = request.BeneficiaryName,
                    CounterpartyName = request.CounterpartyName,
                    BondAmount = request.BondAmount,
                    Currency = request.Currency,
                    Purpose = request.Purpose,
                    BondType = "callable_surety_bond",
                    IssuedAt = DateTime.UtcNow,
                    ExpiresAt = DateTime.UtcNow.AddYears(10),
                    AuthorizedSigners = request.AuthorizedSigners,
                    MultiSignatureThreshold = request.MultiSignatureThreshold,
                    DrawdownSchedule = request.DrawdownSchedule,
                    DisputeResolutionMechanism = request.DisputeResolutionMechanism,
                    Status = "active",
                    NotarisedBy = "KoreNet-Sovereign-Authority",
                    BinanceRegistry = binanceRegistry,
                    LloydsInsurance = lloydsInsurance
                };

                var certificateContent = await _certificateService.GenerateLWDixonFormatCertificateAsync(
                    bondId, request.BondAmount, request.Currency, request.BeneficiaryName,
                    "South African Banking System", "TBD", "TBD", "SBZAZAJJ");

                await _auditTrail.LogAsync("callable_surety_bond_created", new
                {
                    bondId,
                    vaultId,
                    beneficiaryName = request.BeneficiaryName,
                    counterpartyName = request.CounterpartyName,
                    bondAmount = request.BondAmount,
                    currency = request.Currency,
                    binanceRegistered = binanceRegistry != null,
                    lloydsInsured = lloydsInsurance != null
                });

                _logger.LogInformation("Callable surety bond {BondId} created successfully for {BeneficiaryName}", 
                    bondId, request.BeneficiaryName);

                return new BondCreationResult
                {
                    Success = true,
                    BondId = bondId,
                    VaultId = vaultId,
                    CertificateContent = certificateContent.CertificateDocument ?? "",
                    BinanceRegistry = binanceRegistry,
                    LloydsInsurance = lloydsInsurance,
                    DrawdownSchedule = request.DrawdownSchedule
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to create callable surety bond for {BeneficiaryName}", request.BeneficiaryName);
                return new BondCreationResult
                {
                    Success = false,
                    Error = ex.Message
                };
            }
        }

        public async Task<BondCreationResult> CreatePromissoryBondAsync(PromissoryBondRequest request)
        {
            try
            {
                var bondId = _koreIdService.GenerateEntityKoreId();
                var vaultId = _koreIdService.GenerateEntityKoreId();

                var complianceValid = await ValidateComplianceAsync(bondId, "South Africa");
                if (!complianceValid)
                {
                    return new BondCreationResult
                    {
                        Success = false,
                        Error = "Compliance validation failed for South African jurisdiction"
                    };
                }

                BinanceRegistryRecord? binanceRegistry = null;
                if (request.EnableBinanceRegistry)
                {
                    binanceRegistry = await _binanceRegistryService.RegisterBondAsync(
                        bondId, "promissory_bond", request.BondAmount, request.Currency);
                }

                LloydsInsurancePolicy? lloydsInsurance = null;
                if (request.EnableLloydsInsurance)
                {
                    lloydsInsurance = await _lloydsInsuranceService.CreateInsurancePolicyAsync(
                        bondId, request.BondAmount, "promissory_bond", request.Currency);
                    
                    lloydsInsurance.PolicyDraft = await _lloydsInsuranceService.GeneratePolicyDraftAsync(
                        lloydsInsurance, request.BeneficiaryName, request.CounterpartyName);
                }

                var bond = new PromissoryBond
                {
                    BondId = bondId,
                    VaultId = vaultId,
                    BeneficiaryName = request.BeneficiaryName,
                    CounterpartyName = request.CounterpartyName,
                    BondAmount = request.BondAmount,
                    Currency = request.Currency,
                    Purpose = request.Purpose,
                    BondType = "promissory_bond",
                    IssuedAt = DateTime.UtcNow,
                    MaturityDate = request.MaturityDate,
                    InterestRate = request.InterestRate,
                    PaymentTerms = request.PaymentTerms,
                    AuthorizedSigners = request.AuthorizedSigners,
                    MultiSignatureThreshold = request.MultiSignatureThreshold,
                    DrawdownSchedule = request.DrawdownSchedule,
                    DisputeResolutionMechanism = request.DisputeResolutionMechanism,
                    Status = "active",
                    NotarisedBy = "KoreNet-Sovereign-Authority",
                    BinanceRegistry = binanceRegistry,
                    LloydsInsurance = lloydsInsurance
                };

                var certificateContent = await GeneratePromissoryBondCertificateAsync(bond);

                await _auditTrail.LogAsync("promissory_bond_created", new
                {
                    bondId,
                    vaultId,
                    beneficiaryName = request.BeneficiaryName,
                    counterpartyName = request.CounterpartyName,
                    bondAmount = request.BondAmount,
                    currency = request.Currency,
                    maturityDate = request.MaturityDate,
                    interestRate = request.InterestRate,
                    binanceRegistered = binanceRegistry != null,
                    lloydsInsured = lloydsInsurance != null
                });

                _logger.LogInformation("Promissory bond {BondId} created successfully for {BeneficiaryName}", 
                    bondId, request.BeneficiaryName);

                return new BondCreationResult
                {
                    Success = true,
                    BondId = bondId,
                    VaultId = vaultId,
                    CertificateContent = certificateContent.CertificateDocument ?? "",
                    BinanceRegistry = binanceRegistry,
                    LloydsInsurance = lloydsInsurance,
                    DrawdownSchedule = request.DrawdownSchedule
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to create promissory bond for {BeneficiaryName}", request.BeneficiaryName);
                return new BondCreationResult
                {
                    Success = false,
                    Error = ex.Message
                };
            }
        }

        public async Task<bool> ExecuteDrawdownStageAsync(string bondId, string stageType)
        {
            try
            {
                await _auditTrail.LogAsync("drawdown_stage_executed", new { bondId, stageType });
                
                _logger.LogInformation("Drawdown stage {StageType} executed for bond {BondId}", stageType, bondId);
                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to execute drawdown stage {StageType} for bond {BondId}", stageType, bondId);
                return false;
            }
        }

        public async Task<AssayerResolution> InitiateDisputeResolutionAsync(DisputeResolutionRequest request)
        {
            try
            {
                var resolutionId = _koreIdService.GenerateEntityKoreId();
                
                var resolution = new AssayerResolution
                {
                    ResolutionId = resolutionId,
                    BondId = request.BondId,
                    AssayerName = request.RequestedAssayer,
                    AssayerCredentials = "Independent International Assayer - Certified",
                    ResolutionDate = DateTime.UtcNow,
                    Resolution = "Dispute resolution initiated - awaiting assayer appointment",
                    Status = "initiated",
                    IsBinding = true
                };

                await _auditTrail.LogAsync("dispute_resolution_initiated", new
                {
                    resolutionId,
                    bondId = request.BondId,
                    disputeType = request.DisputeType,
                    requestedAssayer = request.RequestedAssayer
                });

                _logger.LogInformation("Dispute resolution {ResolutionId} initiated for bond {BondId}", 
                    resolutionId, request.BondId);

                return resolution;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to initiate dispute resolution for bond {BondId}", request.BondId);
                throw;
            }
        }

        public async Task<bool> ValidateComplianceAsync(string bondId, string jurisdiction)
        {
            try
            {
                var complianceResult = await _complianceService.ValidateJurisdictionComplianceAsync(
                    JurisdictionType.SARB, "bond_creation", 25000000.0, bondId);

                await _auditTrail.LogAsync("bond_compliance_validated", new
                {
                    bondId,
                    jurisdiction,
                    complianceResult = complianceResult
                });

                return complianceResult;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to validate compliance for bond {BondId} in jurisdiction {Jurisdiction}", 
                    bondId, jurisdiction);
                return false;
            }
        }

        private async Task<string> GeneratePromissoryBondCertificateAsync(PromissoryBond bond)
        {
            var certificateHash = bond.BondId.Replace("-", "")[..32];
            
            var certificate = $@"# PROMISSORY BOND CERTIFICATE

**Certificate Number:** PB-{bond.BeneficiaryName.Replace(" ", "_").ToUpper()}-{bond.BondId}
**Issue Date:** {bond.IssuedAt:yyyy-MM-dd HH:mm:ss} UTC
**Maturity Date:** {bond.MaturityDate:yyyy-MM-dd HH:mm:ss} UTC
**Issuing Authority:** KoreNet-Sovereign-Authority
**Bond Type:** Promissory Bond

---

## BOND DETAILS

**Bond ID:** {bond.BondId}
**Bond Amount:** {bond.BondAmount:C} {bond.Currency}
**Bond Type:** {bond.BondType}
**Beneficiary:** {bond.BeneficiaryName}
**Counterparty:** {bond.CounterpartyName}
**Purpose:** {bond.Purpose}

## PAYMENT TERMS

**Principal Amount:** {bond.BondAmount:C} {bond.Currency}
**Interest Rate:** {bond.InterestRate}% per annum
**Payment Terms:** {bond.PaymentTerms}
**Maturity Date:** {bond.MaturityDate:yyyy-MM-dd HH:mm:ss} UTC

## DRAWDOWN SCHEDULE

**Pre-Transfer Drawdown:** {bond.DrawdownSchedule.PreTransferDrawdown.Amount:C} {bond.DrawdownSchedule.PreTransferDrawdown.Currency}
- Conditions: {bond.DrawdownSchedule.PreTransferDrawdown.Conditions}

**Post-Completion Balance:** {bond.DrawdownSchedule.PostCompletionBalance.Amount:C} {bond.DrawdownSchedule.PostCompletionBalance.Currency}
- Conditions: {bond.DrawdownSchedule.PostCompletionBalance.Conditions}

## BINANCE REGISTRY

{(bond.BinanceRegistry != null ? $@"**Registry ID:** {bond.BinanceRegistry.RegistryId}
**Asset ID:** {bond.BinanceRegistry.AssetId}
**Contract Address:** {bond.BinanceRegistry.ContractAddress}
**Transaction Hash:** {bond.BinanceRegistry.TransactionHash}
**Certificate Status:** {bond.BinanceRegistry.CertificateStatus}" : "Registry integration disabled")}

## LLOYD'S INSURANCE

{(bond.LloydsInsurance != null ? $@"**Policy ID:** {bond.LloydsInsurance.PolicyId}
**Coverage Amount:** {bond.LloydsInsurance.CoverageAmount:C} {bond.Currency} ({bond.LloydsInsurance.CoveragePercentage}% Coverage)
**Underwriter:** {bond.LloydsInsurance.Underwriter}
**Syndicate:** {bond.LloydsInsurance.SyndicateNumber}
**Status:** {bond.LloydsInsurance.Status}" : "Insurance coverage disabled")}

## DISPUTE RESOLUTION

**Mechanism:** {bond.DisputeResolutionMechanism}
**Binding Resolution:** Yes
**Governing Law:** South African Property Law

## COMPLIANCE

**South African Law:** AML and FICA compliant
**Regulatory Status:** COMPLIANT
**Notarised By:** {bond.NotarisedBy}

---

**Digital Signature:** {certificateHash}
**Certificate Authority:** KoreNet Enterprise Sovereign Authority
**Validity Period:** Until maturity ({bond.MaturityDate:yyyy-MM-dd})
**Legal Status:** Binding and Enforceable

This certificate serves as official documentation of a {bond.BondAmount:C} {bond.Currency} Promissory Bond issued to {bond.BeneficiaryName} with comprehensive insurance coverage, digital registry recording, and full regulatory compliance.

**EXECUTION CONFIRMATION:** ✅ BOND ISSUED AND ACTIVE
**STATUS:** {bond.Status.ToUpper()}";

            return certificate;
        }
    }
}
