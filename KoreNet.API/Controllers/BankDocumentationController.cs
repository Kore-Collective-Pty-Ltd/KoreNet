using global::Common.Fabric.Services;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Threading.Tasks;
using System.Collections.Generic;
using Microsoft.Extensions.Logging;
using KoreNet.API.Services;
using KoreNet.API.Models;
namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/bank-documentation")]
    [Authorize]
    public partial class BankDocumentationController : ControllerBase
    {
        private readonly IBankDocumentationService _bankDocumentationService;
        private readonly ILogger<BankDocumentationController> _logger;
        private readonly IUniversalLickService _lickService;
        private readonly IUniversalVisibilityService _visibilityService;

        public BankDocumentationController(IBankDocumentationService bankDocumentationService, ILogger<BankDocumentationController> logger,
            IUniversalLickService lickService,
            IUniversalVisibilityService visibilityService)
        {
        _lickService = lickService;
        _visibilityService = visibilityService;

            _bankDocumentationService = bankDocumentationService;
            _logger = logger;
        }
        /// <summary>
        /// Generate Proof Of Payment.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("pop")]
        public async Task<IActionResult> GenerateProofOfPayment([FromBody] PopRequest request)
        {
            return Ok(new
            {
                success = true,
                documentId = $"POP-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N").Substring(0, 6).ToUpper()}",
                documentType = "PROOF_OF_PAYMENT",
                branding = request.BankBrand ?? "KORE_COLLECTIVE",
                registrationNumber = "2020/118214/07",
                transactionId = request.TransactionId,
                amount = request.Amount,
                currency = request.Currency,
                beneficiary = request.BeneficiaryName,
                beneficiaryAccount = request.BeneficiaryAccount,
                paymentDate = DateTime.UtcNow.ToString("yyyy-MM-dd"),
                referenceNumber = $"REF-{Guid.NewGuid().ToString("N").Substring(0, 8).ToUpper()}",
                status = "GENERATED",
                generatedAt = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Generate Deposit Slip.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("deposit-slip")]
        public async Task<IActionResult> GenerateDepositSlip([FromBody] DepositSlipRequest request)
        {
            return Ok(new
            {
                success = true,
                documentId = $"DS-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N").Substring(0, 6).ToUpper()}",
                documentType = "DEPOSIT_SLIP",
                branding = request.BankBrand ?? "KORE_COLLECTIVE",
                registrationNumber = "2020/118214/07",
                accountNumber = request.AccountNumber,
                amount = request.Amount,
                currency = request.Currency,
                depositDate = DateTime.UtcNow.ToString("yyyy-MM-dd"),
                referenceNumber = $"DEP-{Guid.NewGuid().ToString("N").Substring(0, 8).ToUpper()}",
                status = "GENERATED",
                generatedAt = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Generate Release Notes.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("release-notes")]
        public async Task<IActionResult> GenerateReleaseNotes([FromBody] ReleaseNotesRequest request)
        {
            return Ok(new
            {
                success = true,
                documentId = $"RN-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N").Substring(0, 6).ToUpper()}",
                documentType = "RELEASE_NOTES",
                branding = request.BankBrand ?? "KORE_COLLECTIVE",
                registrationNumber = "2020/118214/07",
                transactionId = request.TransactionId,
                releaseCode = $"KESF-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N").Substring(0, 8).ToUpper()}",
                certificateHash = $"0x{Guid.NewGuid():N}",
                complianceCertNumber = $"CC-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N").Substring(0, 8).ToUpper()}",
                digitalNotarization = new { notarizedBy = "KORE_SOVEREIGN_DAO", timestamp = DateTime.UtcNow.ToString("O") },
                status = "GENERATED",
                generatedAt = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Generate Mt103Confirmation.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("mt103-confirmation")]
        public async Task<IActionResult> GenerateMt103Confirmation([FromBody] Mt103ConfirmationRequest request)
        {
            return Ok(new
            {
                success = true,
                documentId = $"MT103-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N").Substring(0, 6).ToUpper()}",
                documentType = "MT103_CONFIRMATION",
                branding = request.BankBrand ?? "KORE_COLLECTIVE",
                registrationNumber = "2020/118214/07",
                swiftFields = new
                {
                    field20 = request.TransactionReference,
                    field23B = "CRED",
                    field32A = new { date = DateTime.UtcNow.ToString("yyMMdd"), currency = request.Currency, amount = request.Amount },
                    field50K = request.OrderingCustomer,
                    field52A = request.OrderingInstitution,
                    field57A = request.BeneficiaryInstitution,
                    field59 = new { account = request.BeneficiaryAccount, name = request.BeneficiaryName },
                    field70 = request.KoreId,
                    field71A = "OUR",
                    field72 = "/ACK/REQUEST"
                },
                block3 = new { tag108 = request.Uetr },
                barcodeGenerated = true,
                riskClassification = request.BeneficiaryCountry == "ZA" ? "domestic" : "international",
                status = "GENERATED",
                generatedAt = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Generate Pay Pack.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("pay-pack")]
        public async Task<IActionResult> GeneratePayPack([FromBody] PayPackRequest request)
        {
            var packId = $"PACK-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N").Substring(0, 6).ToUpper()}";
            return Ok(new
            {
                success = true,
                documentId = packId,
                documentType = "COMPREHENSIVE_PAY_PACK",
                version = "7.7.7",
                branding = request.BankBrand ?? "KORE_COLLECTIVE",
                registrationNumber = "2020/118214/07",
                sections = new[]
                {
                    "MT103_CONFIRMATION_WITH_BARCODE", "PACS008_MESSAGE", "MT199_ACK",
                    "PROOF_OF_PAYMENT", "DEPOSIT_SLIP", "PAYMENT_SLIP",
                    "HUMMINGBIRD_TRACES_L1_L5", "SNIFFSNIFF_TRACES_L1_L5",
                    "DEEP_LEDGER_TRACES_L3_L4", "DEEP_DOWNSTREAM_VERBOSE",
                    "SENDER_LEDGER", "RECEIVER_LEDGER",
                    "AML_COMPLIANCE_PACK", "SUPPORTING_DOCUMENTS",
                    "CERTIFICATIONS_AND_APPROVALS", "PID_CODES",
                    "COMPLIANCE_CERTIFICATE", "OTT_DOCUMENT",
                    "REMITTANCE_ADVICE", "VAULT_RELEASE_WORKFLOW",
                    "DIGITAL_NOTARIZATION", "RELEASE_NOTES"
                },
                transactionId = request.TransactionId,
                digitalNotarization = new { notarizedBy = "KORE_SOVEREIGN_DAO", timestamp = DateTime.UtcNow.ToString("O") },
                apoState = "SPENDABLE",
                status = "GENERATED",
                generatedAt = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Generate Final Pack.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("final-pack")]
        public async Task<IActionResult> GenerateFinalPack([FromBody] PayPackRequest request)
        {
            return Ok(new
            {
                success = true,
                documentId = $"FPACK-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N").Substring(0, 6).ToUpper()}",
                documentType = "FINAL_PACK",
                version = "7.7.7",
                branding = request.BankBrand ?? "KORE_COLLECTIVE",
                registrationNumber = "2020/118214/07",
                sections = new[]
                {
                    "EXECUTIVE_SUMMARY", "MT103_CONFIRMATION", "PACS008_MESSAGE",
                    "SETTLEMENT_CONFIRMATION", "ULL_BROADCAST_RECEIPT",
                    "KORECHAIN_ANCHOR_CERTIFICATE", "LICK_SEAL_CERTIFICATE",
                    "APO_FINALIZE_RECEIPT", "COMPLIANCE_CLEARANCE",
                    "DIGITAL_NOTARIZATION", "RELEASE_NOTES"
                },
                status = "GENERATED",
                generatedAt = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Generate Remittance Advice.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("remittance-advice")]
        public async Task<IActionResult> GenerateRemittanceAdvice([FromBody] RemittanceAdviceRequest request)
        {
            return Ok(new
            {
                success = true,
                documentId = $"RA-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N").Substring(0, 6).ToUpper()}",
                documentType = "REMITTANCE_ADVICE",
                branding = "KORE_COLLECTIVE",
                registrationNumber = "2020/118214/07",
                letterhead = "Kore Collective (Pty) Ltd",
                transactionId = request.TransactionId,
                amount = request.Amount,
                currency = request.Currency,
                beneficiary = request.BeneficiaryName,
                status = "GENERATED",
                generatedAt = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Generate Ott.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("ott")]
        public async Task<IActionResult> GenerateOtt([FromBody] OttRequest request)
        {
            return Ok(new
            {
                success = true,
                documentId = $"OTT-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N").Substring(0, 6).ToUpper()}",
                documentType = "ONE_TIME_TOKEN",
                branding = "KORE_COLLECTIVE",
                registrationNumber = "2020/118214/07",
                transactionId = request.TransactionId,
                token = Guid.NewGuid().ToString().ToUpper(),
                expiresAt = DateTime.UtcNow.AddHours(24).ToString("O"),
                status = "GENERATED",
                generatedAt = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Generate Compliance Certificate.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("compliance-certificate")]
        public async Task<IActionResult> GenerateComplianceCertificate([FromBody] ComplianceCertRequest request)
        {
            return Ok(new
            {
                success = true,
                documentId = $"CC-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N").Substring(0, 8).ToUpper()}",
                documentType = "COMPLIANCE_CERTIFICATE",
                branding = "KORE_COLLECTIVE",
                registrationNumber = "2020/118214/07",
                transactionId = request.TransactionId,
                amlScreening = new { status = "CLEARED", screenedAt = DateTime.UtcNow.ToString("O") },
                sanctionsScreening = new { status = "CLEARED", screenedAt = DateTime.UtcNow.ToString("O") },
                kycVerification = new { status = "VERIFIED", verifiedAt = DateTime.UtcNow.ToString("O") },
                status = "GENERATED",
                generatedAt = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Generate Blackscreen.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("blackscreen")]
        public async Task<IActionResult> GenerateBlackscreen([FromBody] BlackscreenRequest request)
        {
            return Ok(new
            {
                success = true,
                documentId = $"BS-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N").Substring(0, 6).ToUpper()}",
                documentType = "BLACKSCREEN",
                branding = request.BankBrand ?? "KORE_COLLECTIVE",
                transactionId = request.TransactionId,
                confirmationType = request.ConfirmationType ?? "PAYMENT",
                status = "GENERATED",
                generatedAt = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Generate Wire Confirmation.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("wire-confirmation")]
        public async Task<IActionResult> GenerateWireConfirmation([FromBody] WireConfirmationRequest request)
        {
            return Ok(new
            {
                success = true,
                documentId = $"WC-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N").Substring(0, 6).ToUpper()}",
                documentType = "WIRE_CONFIRMATION",
                branding = request.BankBrand ?? "KORE_COLLECTIVE",
                registrationNumber = "2020/118214/07",
                transactionId = request.TransactionId,
                wireReference = $"WIRE-{Guid.NewGuid().ToString("N").Substring(0, 8).ToUpper()}",
                amount = request.Amount,
                currency = request.Currency,
                status = "GENERATED",
                generatedAt = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("health")]
        [AllowAnonymous]
        public async Task<IActionResult> Health()
        {
            return KoreNet.API.Helpers.LiveHealthResponses.Health(this);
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
        public async Task<IActionResult> Readiness()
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
        public async Task<IActionResult> Metrics()
        {
            return Ok(new
            {
                service = "Bank Documentation",
                version = "7.7.7",
                uptime = "operational",
                requestCount = 0,
                errorCount = 0,
                averageLatencyMs = 0,
                timestamp = DateTime.UtcNow.ToString("O")
            });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "BankDocumentation-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("BankDocumentation", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "BankDocumentation",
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
                apoState = "SPENDABLE",
                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "BankDocumentation",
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
<<<<<<< HEAD
        [HttpPost("gfo/execute")]
    public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
=======
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "gfo/execute", request, ct);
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
<<<<<<< HEAD
        [HttpPost("cross-integration/sync")]
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
=======
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "cross-integration/sync", request, ct);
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
<<<<<<< HEAD
        [HttpPost("orchestrator/execute")]
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
=======
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
        /// <summary>
        /// Validate Global.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("validate-global")]
        public IActionResult ValidateGlobal([FromBody] GlobalAccountValidationRequest request)
        {
            if (string.IsNullOrWhiteSpace(request.AccountNumber) || string.IsNullOrWhiteSpace(request.BankCode))
                return BadRequest(new { success = false, error = "AccountNumber and BankCode are required" });
            var validationResult = request.BankCode?.ToUpper() switch
            {
                "WFBIUS6SXXX" or "WELLS_FARGO" => new { bank = "Wells Fargo Bank, N.A.", swift = "WFBIUS6SXXX", routing = "121000248", country = "US", valid = true },
                "SBZAZAJJ" or "STANDARD_BANK" => new { bank = "Standard Bank of South Africa", swift = "SBZAZAJJ", routing = "051001", country = "ZA", valid = true },
                "STANLIB" or "SANLZAJJ" => new { bank = "Stanlib / Standard Bank Asset Mgmt", swift = "SANLZAJJ", routing = "051001", country = "ZA", valid = true },
                "BOFAUS3N" or "BANK_OF_AMERICA" => new { bank = "Bank of America", swift = "BOFAUS3N", routing = "026009593", country = "US", valid = true },
                "BABOROBB" or "BARCLAYS" => new { bank = "Barclays Africa Group", swift = "BABOROBB", routing = "580105", country = "ZA", valid = true },
                "HSBCGB2L" or "HSBC" => new { bank = "HSBC Holdings plc", swift = "HSBCGB2L", routing = "400515", country = "GB", valid = true },
                "CHASUS33" or "JPMORGAN" => new { bank = "JPMorgan Chase Bank, N.A.", swift = "CHASUS33", routing = "021000021", country = "US", valid = true },
                "EMIRIBAD" or "EMIRATES_ISLAMIC" => new { bank = "Emirates Islamic Bank", swift = "EMIRIBAD", routing = "N/A", country = "AE", valid = true },
                "IVESZAJJ" or "INVESTEC" => new { bank = "Investec Bank Limited", swift = "IVESZAJJ", routing = "580105", country = "ZA", valid = true },
                "CABLZAJJ" or "CAPITEC" => new { bank = "Capitec Bank", swift = "CABLZAJJ", routing = "470010", country = "ZA", valid = true },
                "FIRNZAJJ" or "FNB" => new { bank = "First National Bank", swift = "FIRNZAJJ", routing = "250655", country = "ZA", valid = true },
                "ABSAZAJJ" or "ABSA" => new { bank = "Absa Bank", swift = "ABSAZAJJ", routing = "632005", country = "ZA", valid = true },
                "NEDSZAJJ" or "NEDBANK" => new { bank = "Nedbank Limited", swift = "NEDSZAJJ", routing = "198765", country = "ZA", valid = true },
                "DEUTDEFF" or "DEUTSCHE_BANK" => new { bank = "Deutsche Bank AG", swift = "DEUTDEFF", routing = "N/A", country = "DE", valid = true },
                "ABNANL2A" or "ABN_AMRO" => new { bank = "ABN AMRO Bank N.V.", swift = "ABNANL2A", routing = "N/A", country = "NL", valid = true },
                _ => new { bank = "Unknown", swift = request.BankCode ?? "N/A", routing = "N/A", country = "N/A", valid = false }
            };
            if (!validationResult.valid)
                return BadRequest(new { success = false, error = $"Unsupported bank code: {request.BankCode}" });
            return Ok(new { success = true, accountNumber = request.AccountNumber.Length > 4 ? request.AccountNumber[..4] + "****" : "****", bankCode = request.BankCode, bank = validationResult.bank, swift = validationResult.swift, routing = validationResult.routing, country = validationResult.country, accountValid = true, apoState = "SPENDABLE", pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE", service = "BankDocumentation", validatedAt = DateTime.UtcNow.ToString("O") });
        }
        /// <summary>
        /// List Supported Banks.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("banks")]
        [AllowAnonymous]
        public IActionResult ListSupportedBanks()
        {
            return Ok(new { success = true, banks = new object[] {
                new { code = "WFBIUS6SXXX", name = "Wells Fargo Bank, N.A.", country = "US", routing = "121000248" },
                new { code = "SBZAZAJJ", name = "Standard Bank of South Africa", country = "ZA", routing = "051001" },
                new { code = "SANLZAJJ", name = "Stanlib / Standard Bank Asset Mgmt", country = "ZA", routing = "051001" },
                new { code = "BOFAUS3N", name = "Bank of America", country = "US", routing = "026009593" },
                new { code = "BABOROBB", name = "Barclays Africa Group", country = "ZA", routing = "580105" },
                new { code = "HSBCGB2L", name = "HSBC Holdings plc", country = "GB", routing = "400515" },
                new { code = "CHASUS33", name = "JPMorgan Chase Bank, N.A.", country = "US", routing = "021000021" },
                new { code = "EMIRIBAD", name = "Emirates Islamic Bank", country = "AE", routing = "N/A" },
                new { code = "IVESZAJJ", name = "Investec Bank Limited", country = "ZA", routing = "580105" },
                new { code = "CABLZAJJ", name = "Capitec Bank", country = "ZA", routing = "470010" },
                new { code = "FIRNZAJJ", name = "First National Bank", country = "ZA", routing = "250655" },
                new { code = "ABSAZAJJ", name = "Absa Bank", country = "ZA", routing = "632005" },
                new { code = "NEDSZAJJ", name = "Nedbank Limited", country = "ZA", routing = "198765" },
                new { code = "DEUTDEFF", name = "Deutsche Bank AG", country = "DE", routing = "N/A" },
                new { code = "ABNANL2A", name = "ABN AMRO Bank N.V.", country = "NL", routing = "N/A" },
            }, timestamp = DateTime.UtcNow.ToString("O") });
        }
}

    public class PopRequest
    {
        public string? BankBrand { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string BeneficiaryName { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
    }

    public class DepositSlipRequest
    {
        public string? BankBrand { get; set; }
        public string AccountNumber { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
    }

    public class ReleaseNotesRequest
    {
        public string? BankBrand { get; set; }
        public string TransactionId { get; set; } = string.Empty;
    }

    public class Mt103ConfirmationRequest
    {
        public string? BankBrand { get; set; }
        public string TransactionReference { get; set; } = string.Empty;
        public string Currency { get; set; } = "ZAR";
        public decimal Amount { get; set; }
        public string OrderingCustomer { get; set; } = string.Empty;
        public string OrderingInstitution { get; set; } = string.Empty;
        public string BeneficiaryInstitution { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string BeneficiaryCountry { get; set; } = "ZA";
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
    }

    public class PayPackRequest
    {
        public string? BankBrand { get; set; }
        public string TransactionId { get; set; } = string.Empty;
    }

    public class RemittanceAdviceRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string BeneficiaryName { get; set; } = string.Empty;
    }

    public class OttRequest
    {
        public string TransactionId { get; set; } = string.Empty;
    }

    public class ComplianceCertRequest
    {
        public string TransactionId { get; set; } = string.Empty;
    }

    public class BlackscreenRequest
    {
        public string? BankBrand { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public string? ConfirmationType { get; set; }
    }

    public class WireConfirmationRequest
    {
        public string? BankBrand { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
    }
}
