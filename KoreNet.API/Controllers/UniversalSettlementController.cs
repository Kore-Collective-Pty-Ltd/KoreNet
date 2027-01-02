using global::Common.Fabric.Services;
using KoreNet.API.Models;
using KoreNet.API.Services;
using ComprehensiveSettlementRequestModel = KoreNet.API.Models.ComprehensiveSettlementRequest;
using ComprehensiveSettlementResultModel = KoreNet.API.Models.ComprehensiveSettlementResult;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using System.Collections.Generic;
using System.Threading.Tasks;
using System.Threading;
using System;
namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Universal Settlement Controller - Provides unified settlement processing
    /// for all payment types including wire transfers, SWIFT, SEPA, and escrow settlements
    /// </summary>
    [ApiController]
    [Route("api/universal")]
    [Authorize]
    public partial class UniversalSettlementController : ControllerBase
    {
        private readonly ILogger<UniversalSettlementController> _logger;
        private readonly IUniversalLickService _lickService;
        private readonly IUniversalVisibilityService _visibilityService;
        private readonly IEscrowSettlementService _escrowService;
        private readonly IKoreIdService _koreIdService;
        private readonly ISettlementOrchestrator _settlementOrchestrator;
        public UniversalSettlementController(ILogger<UniversalSettlementController> logger,
            IEscrowSettlementService escrowService,
            IKoreIdService koreIdService,
            IUniversalLickService lickService,
            IUniversalVisibilityService visibilityService,
            ISettlementOrchestrator settlementOrchestrator)
        {
        _lickService = lickService;
        _visibilityService = visibilityService;
            _logger = logger;
            _escrowService = escrowService;
            _koreIdService = koreIdService;
            _settlementOrchestrator = settlementOrchestrator;
        }
        private IActionResult ProductionEndpointUnavailable(string operation) =>
            KoreNet.API.Helpers.ProductionEndpointHelper.Resolve(this, operation);
        /// <summary>
        /// Execute universal settlement with full orchestration workflow
        /// Supports T+0 settlements, forced operations, and comprehensive documentation
        /// </summary>
        [HttpPost("settlement")]
        [ProducesResponseType(typeof(UniversalSettlementResponse), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ExecuteUniversalSettlement(
            [FromBody] UniversalSettlementRequest request,
            CancellationToken ct = default)
        {
            // An omitted or test mode must never enter the production escrow path.
            if (request is null || !string.Equals(request.Mode, "PRODUCTION", System.StringComparison.Ordinal))
                return BadRequest(new { success = false, error = "explicit_production_mode_required" });

            var escrowId = $"ESC-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var uetr = Guid.NewGuid().ToString("D");
            try
            {
                _logger.LogInformation("[UNIVERSAL-SETTLEMENT] Processing settlement: {Amount} {Currency} via {Workflow}",
                    request.Amount, request.Currency, request.Workflow ?? "STANDARD");
                // Validate request
                if (request.Amount <= 0)
                {
                    return BadRequest(new { success = false, error = "Amount must be greater than zero" });
                }
                if (string.IsNullOrEmpty(request.Currency))
                {
                    return BadRequest(new { success = false, error = "Currency is required" });
                }
                if (request.ForcedOperations?.Any(operation => operation.Value) == true)
                {
                    return BadRequest(new
                    {
                        success = false,
                        error = "forced_operations_not_supported",
                        detail = "Use the authenticated, governed forced-operations API for explicitly supported operations."
                    });
                }
                // Generate identifiers
                var koreId = request.KoreId ?? _koreIdService.GenerateKoreId(KoreIdType.Transaction);
                var isPayroll = !string.IsNullOrWhiteSpace(request.Purpose)
                    && request.Purpose.TrimStart().StartsWith("PAYROLL", StringComparison.OrdinalIgnoreCase);

                var escrowRequest = new EscrowSettlementRequest
                {
                    Amount = request.Amount,
                    Currency = request.Currency,
                    Purpose = request.Purpose ?? "Universal Settlement",
                    ValueDate = DateTime.UtcNow,
                    Beneficiary = request.Beneficiary ?? new BeneficiaryDetails(),
                    Environment = "production",
                    Priority = "Critical",
                    SourceVaultId = request.SourceVaultId,
                    PreExecutionChecks = request.PreExecutionChecks ?? new PreExecutionChecks(),
                    AutoApproval = !isPayroll,
                    EscrowContract = new EscrowContractSpec
                    {
                        Platform = request.EscrowConfig?.Platform ?? "KoreNet Escrow Framework",
                        ContractType = request.EscrowConfig?.ContractType ?? "Multisig Escrow with on-chain anchor + off-chain bank settlement",
                        Multisig = new MultisigConfig
                        {
                            RequiredSigners = request.EscrowConfig?.MultisigRequired ?? 2,
                            SignerRoles = request.EscrowConfig?.SignerRoles ?? new List<string> { "Treasury_Signer", "Legal_Signer" }
                        },
                        ReleaseConditions = request.EscrowConfig?.ReleaseConditions ?? new List<string>()
                    }
                };
                // Execute escrow settlement
                var escrowResult = await _escrowService.InitiateEscrowSettlementAsync(escrowRequest, ct);
                if (!escrowResult.Success)
                {
                    return StatusCode(StatusCodes.Status502BadGateway, new
                    {
                        success = false,
                        error = escrowResult.ErrorMessage,
                        escrow = escrowResult
                    });
                }
                var settlementEscrowId = !string.IsNullOrWhiteSpace(escrowResult.EscrowId)
                    ? escrowResult.EscrowId
                    : escrowId;
                var comprehensiveResult = await _settlementOrchestrator.ExecuteAsync(
                        new ComprehensiveSettlementRequestModel
                        {
                            SettlementId = settlementEscrowId,
                            Uetr = escrowResult.Uetr,
                            TotalAmount = request.Amount,
                            Currency = request.Currency,
                            SettlementType = request.Workflow ?? "T+0",
                            RequireAtomicSettlement = false,
                            TransactionReferences = new List<string> { settlementEscrowId },
                            RunReconciliation = true,
                            GenerateReports = true,
                            IncludeProofOfReserves = true,
                            IncludeCertificates = true,
                            BeneficiaryAccount = request.Beneficiary?.AccountNumber,
                            BeneficiaryName = request.Beneficiary?.AccountName,
                            DebtorAgentBic = request.OrderingCustomer?.Swift,
                            CreditorAgentBic = request.Beneficiary?.SwiftCode
                        }, ct);
                if (comprehensiveResult?.Errors?.Count > 0)
                {
                    return StatusCode(StatusCodes.Status502BadGateway, new
                    {
                        success = false,
                        escrow = escrowResult,
                        settlement = comprehensiveResult
                    });
                }
                if (isPayroll)
                {
                    var presettlement = comprehensiveResult?.BankSideSettlement;
                    var hasPresettlementEvidence = presettlement is not null
                        && (!string.IsNullOrWhiteSpace(presettlement.PresettlementPostingId)
                            || !string.IsNullOrWhiteSpace(presettlement.PresettlementReference));
                    if (!hasPresettlementEvidence)
                    {
                        return StatusCode(StatusCodes.Status502BadGateway, new
                        {
                            success = false,
                            error = "PAYROLL_PRESETTLEMENT_REQUIRED",
                            detail = "Payroll universal settlement cannot be accepted without bank-side pre-settlement posting evidence correlated to the escrow UETR.",
                            escrow = escrowResult,
                            settlement = comprehensiveResult
                        });
                    }
                }
                return Ok(new
                {
                    success = true,
                    koreId,
                    paymentState = isPayroll
                        ? "PRESETTLED_PENDING_DUAL_SIGNOFF_AND_BANK_CREDIT_POSTING"
                        : comprehensiveResult?.Status,
                    escrow = escrowResult,
                    settlement = comprehensiveResult
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[UNIVERSAL-SETTLEMENT] Error processing settlement");
                throw;
            }
        }
        /// <summary>
        /// Get universal settlement health status
        /// </summary>
        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            var caps = new[] { "t0_settlement", "forced_operations", "escrow_settlement", "wire_transfer", "swift_payment", "sepa_instant", "mt103_generation", "pacs008_generation" };
            return KoreNet.API.Helpers.LiveHealthResponses.Health(this);
        }
        private string GenerateMt103Message(UniversalSettlementRequest request, string uetr, UniversalPidCodes pidCodes)
        {
            var valueDate = DateTime.UtcNow.ToString("yyMMdd");
            var amountStr = request.Amount.ToString("F2").Replace(",", "");
            var beneficiary = request.Beneficiary ?? new BeneficiaryDetails();
            var ordering = request.OrderingCustomer ?? new OrderingCustomerDetails();
            return $@"{{1:F01BOFAUS3NAXXX0000000000}}{{2:I103KORENETVXXXN}}{{3:{{108:{pidCodes.PrimaryPid}}}}}{{4:
:20:PAY-{DateTime.UtcNow:yyyyMMdd}-{Guid.Empty.ToString("N").Substring(0, 4).ToUpper()}
:23B:CRED
:32A:{valueDate}{request.Currency}{amountStr}
:33B:{request.Currency}{amountStr}
:50K:/{ordering.Account}
{ordering.Name}
{ordering.Address}
:52A:{ordering.Swift}
:53A:{ordering.Swift}
:57A:{beneficiary.SwiftCode}
:59:/{beneficiary.AccountNumber}
{beneficiary.AccountName}
{beneficiary.BankAddress}
:70:/KORE/{pidCodes.KoreId}
/UETR/{uetr}
/PID/{pidCodes.PrimaryPid}
:71A:OUR
:72:/ACK/REQUEST ACKNOWLEDGMENT
/INS/FORCED SETTLEMENT T+0
-}}{{5:{{MAC:00000000}}{{CHK:000000000000}}{{TNG:}}}}";
        }
        private string GeneratePacs008Message(UniversalSettlementRequest request, string uetr, UniversalPidCodes pidCodes)
        {
            var msgId = $"MSG-{DateTime.UtcNow:yyyyMMddHHmmss}";
            var creationDt = DateTime.UtcNow.ToString("o");
            var beneficiary = request.Beneficiary ?? new BeneficiaryDetails();
            var ordering = request.OrderingCustomer ?? new OrderingCustomerDetails();
            return $@"<?xml version=""1.0"" encoding=""UTF-8""?>
<Document xmlns=""urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08"">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>{msgId}</MsgId>
      <CreDtTm>{creationDt}</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <SttlmInf>
        <SttlmMtd>INDA</SttlmMtd>
      </SttlmInf>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>{pidCodes.PrimaryPid}</InstrId>
        <EndToEndId>{pidCodes.KoreId}</EndToEndId>
        <UETR>{uetr}</UETR>
      </PmtId>
      <IntrBkSttlmAmt Ccy=""{request.Currency}"">{request.Amount:F2}</IntrBkSttlmAmt>
      <IntrBkSttlmDt>{DateTime.UtcNow:yyyy-MM-dd}</IntrBkSttlmDt>
      <ChrgBr>DEBT</ChrgBr>
      <Dbtr>
        <Nm>{ordering.Name}</Nm>
      </Dbtr>
      <DbtrAcct>
        <Id>
          <Othr>
            <Id>{ordering.Account}</Id>
          </Othr>
        </Id>
      </DbtrAcct>
      <DbtrAgt>
        <FinInstnId>
          <BICFI>{ordering.Swift}</BICFI>
        </FinInstnId>
      </DbtrAgt>
      <CdtrAgt>
        <FinInstnId>
          <BICFI>{beneficiary.SwiftCode}</BICFI>
        </FinInstnId>
      </CdtrAgt>
      <Cdtr>
        <Nm>{beneficiary.AccountName}</Nm>
      </Cdtr>
      <CdtrAcct>
        <Id>
          <Othr>
            <Id>{beneficiary.AccountNumber}</Id>
          </Othr>
        </Id>
      </CdtrAcct>
      <RmtInf>
        <Ustrd>/KORE/{pidCodes.KoreId}/UETR/{uetr}</Ustrd>
      </RmtInf>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>";
        }
        /// <summary>
        /// Lick Authenticate.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lick/authenticate")]
        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "UniversalSettlement-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("UniversalSettlement", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "UniversalSettlement",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Uv Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("uv/visibility")]
        public async Task<IActionResult> UvVisibility([FromBody] object request, CancellationToken ct = default)
        {
            var dashboard = await _visibilityService.GetSystemDashboardAsync(ct);
            return Ok(new
            {
                visible = true,
                modes = global::Common.Fabric.Services.UniversalVisibilityService.SupportedModes.Count,
                apoState = "UNVERIFIED",
                pipeline = "UNVERIFIED",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "UniversalSettlement",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Gfo Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("gfo/execute")]
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
        {
            return ProductionEndpointUnavailable("gfo/execute");
        }
        /// <summary>
        /// Cross Integration Sync.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cross-integration/sync")]
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
        {
            return ProductionEndpointUnavailable("cross-integration/sync");
        }
        /// <summary>
        /// Read-only cross-integration dependency status for Universal Settlement.
        /// Returns the live dependency probe (lick, visibility, tenant, sentinel,
        /// ecosystem, module probes) — the same checks the health endpoint exposes —
        /// so fleet consumers can inspect integration state without parsing health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="503">One or more integrations unhealthy</response>
        [HttpGet("cross-integration/status")]
        [AllowAnonymous]
        public async Task<IActionResult> GetCrossIntegrationStatus(
            [FromServices] KoreNet.API.Services.ILiveDependencyHealthService liveHealth,
            CancellationToken ct = default)
        {
            var result = await liveHealth.ProbeHealthAsync("UniversalSettlement", ct);
            return StatusCode(
                result.Healthy ? StatusCodes.Status200OK : StatusCodes.Status503ServiceUnavailable,
                result.Payload);
        }
        /// <summary>
        /// Orchestrator Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("orchestrator/execute")]
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
        {
            return ProductionEndpointUnavailable("orchestrator/execute");
        }
        /// <summary>
        /// Readiness.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness()
        {
            return KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
        }
        /// <summary>
        /// Metrics.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics()
        {
            return Ok(new
            {
                service = "UniversalSettlement",
                version = "7.7.7",
                uptime = "operational",
                requestCount = 0,
                errorCount = 0,
                averageLatencyMs = 0,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Inbound RTN evidence callbacks are handled by
        /// <see cref="SettlementCallbacksController.RtnEvidence"/> at
        /// POST /api/settlement/callback/rtn — evidence is correlated,
        /// projected into the unified PaymentFinality boundary, and audited.
        /// This controller intentionally does not register a duplicate route.
        /// </summary>
    }
    #region Request/Response Models
    public class UniversalSettlementRequest
    {
        public string? TransactionType { get; set; } = "ESCROW_SETTLEMENT";
        public string? Mode { get; set; }
        public string? Workflow { get; set; } = "FORCED_RELEASE_T0";
        public string? KoreId { get; set; }
        public string? Uetr { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string? Purpose { get; set; }
        public string? ValueDate { get; set; }
        public string? SettlementPolicy { get; set; } = "T+0";
        public string? ChargeDetails { get; set; } = "OUR";
        public string? RiskClassification { get; set; } = "international";
        public BeneficiaryDetails? Beneficiary { get; set; }
        public OrderingCustomerDetails? OrderingCustomer { get; set; }
        public UniversalEscrowConfig? EscrowConfig { get; set; }
        public PreExecutionChecks? PreExecutionChecks { get; set; }
        public string? SourceVaultId { get; set; }
        public Dictionary<string, bool>? ForcedOperations { get; set; }
        public UniversalCreditLine? CreditLine { get; set; }
    }
    public class OrderingCustomerDetails
    {
        public string Name { get; set; } = "Kore Collective Treasury";
        public string Account { get; set; } = "KORE-TREASURY-PRIMARY";
        public string Bank { get; set; } = "Bank of America";
        public string Swift { get; set; } = "BOFAUS3N";
        public string Address { get; set; } = "Kore Collective Pty Ltd, Treasury Operations";
    }
    public class UniversalEscrowConfig
    {
        public string? EscrowId { get; set; }
        public string? EscrowAddress { get; set; }
        public string? ContractHash { get; set; }
        public string Platform { get; set; } = "KoreNet Escrow Framework";
        public string ContractType { get; set; } = "Multisig Escrow with on-chain anchor + off-chain bank settlement";
        public int MultisigRequired { get; set; } = 2;
        public List<string> SignerRoles { get; set; } = new() { "Treasury_Signer", "Legal_Signer" };
        public List<string> ReleaseConditions { get; set; } = new();
    }
    public class UniversalCreditLine
    {
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string BackedBy { get; set; } = string.Empty;
        public string Type { get; set; } = "CREDIT_LINE_BROADCAST";
    }
    public class UniversalSettlementResponse
    {
        public bool Success { get; set; }
        public string Method { get; set; } = "universal_settlement";
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string EscrowId { get; set; } = string.Empty;
        public string EscrowAddress { get; set; } = string.Empty;
        public string ContractHash { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public BeneficiaryDetails Beneficiary { get; set; } = new();
        public OrderingCustomerDetails OrderingCustomer { get; set; } = new();
        public string SettlementStatus { get; set; } = string.Empty;
        public DateTime ProcessedAt { get; set; }
        public Dictionary<string, bool> ForcedOperations { get; set; } = new();
        public UniversalComplianceResult? Compliance { get; set; }
        public UniversalPidCodes? PidCodes { get; set; }
        public UniversalReleaseCodes? ReleaseCodes { get; set; }
        public UniversalCreditLine? CreditLine { get; set; }
        public string? Mt103Message { get; set; }
        public string? Pacs008Message { get; set; }
        public string? ErrorMessage { get; set; }
    }
    public class UniversalComplianceResult
    {
        public bool KycCleared { get; set; }
        public bool AmlCleared { get; set; }
        public bool SanctionsCleared { get; set; }
        public bool SourceOfFundsVerified { get; set; }
        public bool Ucc1FilingVerified { get; set; }
        public bool PidCodesValidated { get; set; }
        public bool DeedVerified { get; set; }
        public bool BaselIiiCompliant { get; set; }
        public bool FatfTravelRuleCompliant { get; set; }
        public bool OfacScreeningPassed { get; set; }
    }
    public class UniversalPidCodes
    {
        public string PrimaryPid { get; set; } = string.Empty;
        public string SecondaryPid { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
    }
    public class UniversalReleaseCodes
    {
        public string CertificateHash { get; set; } = string.Empty;
        public string SettlementTxId { get; set; } = string.Empty;
        public string ReleaseId { get; set; } = string.Empty;
        public string ComplianceCertificate { get; set; } = string.Empty;
        public string VerificationHash { get; set; } = string.Empty;
    }
#endregion
}
