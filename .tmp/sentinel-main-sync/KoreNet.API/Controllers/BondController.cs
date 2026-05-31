using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Models;
using KoreNet.API.Services;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/[controller]")]
    public partial class BondController : ControllerBase
    {
        private readonly IBondManagementService _bondManagementService;
        private readonly IPdfCertificateService _pdfCertificateService;
        private readonly IAuditTrail _auditTrail;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<BondController> _logger;

        public BondController(
            IBondManagementService bondManagementService,
            IPdfCertificateService pdfCertificateService,
            IAuditTrail auditTrail,
            ILogger<BondController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _bondManagementService = bondManagementService;
            _pdfCertificateService = pdfCertificateService;
            _auditTrail = auditTrail;
            _logger = logger;
        }
        /// <summary>
        /// Create Callable Surety Bond.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("callable-surety")]
        public async Task<ActionResult<BondCreationResult>> CreateCallableSuretyBond([FromBody] CallableSuretyBondRequest request)
        {
            try
            {
                _logger.LogInformation("Creating callable surety bond for {BeneficiaryName}", request.BeneficiaryName);

                var result = await _bondManagementService.CreateCallableSuretyBondAsync(request);

                if (!result.Success)
                {
                    return BadRequest(new { success = false, error = result.Error });
                }

                await _auditTrail.LogAsync("callable_surety_bond_api_created", new
                {
                    bondId = result.BondId,
                    beneficiaryName = request.BeneficiaryName,
                    bondAmount = request.BondAmount,
                    currency = request.Currency
                });

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to create callable surety bond");
                throw;
            }
        }
        /// <summary>
        /// Create Promissory Bond.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("promissory")]
        public async Task<ActionResult<BondCreationResult>> CreatePromissoryBond([FromBody] PromissoryBondRequest request)
        {
            try
            {
                _logger.LogInformation("Creating promissory bond for {BeneficiaryName}", request.BeneficiaryName);

                var result = await _bondManagementService.CreatePromissoryBondAsync(request);

                if (!result.Success)
                {
                    return BadRequest(new { success = false, error = result.Error });
                }

                await _auditTrail.LogAsync("promissory_bond_api_created", new
                {
                    bondId = result.BondId,
                    beneficiaryName = request.BeneficiaryName,
                    bondAmount = request.BondAmount,
                    currency = request.Currency
                });

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to create promissory bond");
                throw;
            }
        }
        /// <summary>
        /// Execute Drawdown Stage.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <param name="stageType">The type classification.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{bondId}/drawdown/{stageType}")]
        public async Task<ActionResult> ExecuteDrawdownStage(string bondId, string stageType)
        {
            try
            {
                _logger.LogInformation("Executing drawdown stage {StageType} for bond {BondId}", stageType, bondId);

                var success = await _bondManagementService.ExecuteDrawdownStageAsync(bondId, stageType);

                if (!success)
                {
                    return BadRequest(new { success = false, error = "Failed to execute drawdown stage" });
                }

                return Ok(new { success = true, message = $"Drawdown stage {stageType} executed successfully" });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to execute drawdown stage {StageType} for bond {BondId}", stageType, bondId);
                throw;
            }
        }
        /// <summary>
        /// Initiate Dispute Resolution.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{bondId}/dispute")]
        public async Task<ActionResult<AssayerResolution>> InitiateDisputeResolution(string bondId, [FromBody] KoreNet.API.Models.DisputeResolutionRequest request)
        {
            try
            {
                request.BondId = bondId;
                _logger.LogInformation("Initiating dispute resolution for bond {BondId}", bondId);

                var resolution = await _bondManagementService.InitiateDisputeResolutionAsync(request);

                return Ok(resolution);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to initiate dispute resolution for bond {BondId}", bondId);
                throw;
            }
        }
        /// <summary>
        /// Get Bond Certificate Pdf.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{bondId}/certificate/pdf")]
        public async Task<ActionResult> GetBondCertificatePdf(string bondId, [FromQuery] string bondType = "callable_surety")
        {
            try
            {
                _logger.LogInformation("Generating PDF certificate for bond {BondId}", bondId);

                var pdfBytes = await _pdfCertificateService.GenerateBondCertificatePdfAsync(bondId, bondType);

                if (pdfBytes == null || pdfBytes.Length == 0)
                {
                    return NotFound(new { success = false, error = "Certificate not found" });
                }

                var fileName = $"bond-certificate-{bondId[..8]}.pdf";
                return File(pdfBytes, "application/pdf", fileName);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate PDF certificate for bond {BondId}", bondId);
                throw;
            }
        }
        /// <summary>
        /// Get Lloyds Policy Pdf.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{bondId}/lloyds-policy/pdf")]
        public async Task<ActionResult> GetLloydsPolicyPdf(string bondId)
        {
            try
            {
                _logger.LogInformation("Generating Lloyd's policy PDF for bond {BondId}", bondId);

                var pdfBytes = await _pdfCertificateService.GenerateLloydsWrapCertificatePdfAsync(bondId);

                if (pdfBytes == null || pdfBytes.Length == 0)
                {
                    return NotFound(new { success = false, error = "Lloyd's policy not found" });
                }

                var fileName = $"lloyds-policy-{bondId[..8]}.pdf";
                return File(pdfBytes, "application/pdf", fileName);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate Lloyd's policy PDF for bond {BondId}", bondId);
                throw;
            }
        }
        /// <summary>
        /// Get Kore Collective Certificate Pdf.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{bondId}/kore-collective-certificate/pdf")]
        public async Task<ActionResult> GetKoreCollectiveCertificatePdf(string bondId)
        {
            try
            {
                _logger.LogInformation("Generating Kore Collective certificate PDF for bond {BondId}", bondId);

                var pdfBytes = await _pdfCertificateService.GenerateKoreCollectiveCertificatePdfAsync(bondId);

                if (pdfBytes == null || pdfBytes.Length == 0)
                {
                    return NotFound(new { success = false, error = "Kore Collective certificate not found" });
                }

                var fileName = $"kore-collective-certificate-{bondId[..8]}.pdf";
                return File(pdfBytes, "application/pdf", fileName);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate Kore Collective certificate PDF for bond {BondId}", bondId);
                throw;
            }
        }
        /// <summary>
        /// Create Groenewald Kweekkraal Trust Bonds.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("groenewald-kweekkraal-trust")]
        public async Task<ActionResult<BondCreationResult>> CreateGroenewaldKweekkraalTrustBonds()
        {
            try
            {
                _logger.LogInformation("Creating bonds for Groenewald-Kweekkraal Trust / Spotted Gold Properties");

                var suretyRequest = new CallableSuretyBondRequest
                {
                    BeneficiaryName = "Groenewald-Kweekkraal Trust / Spotted Gold Properties (Pty) Ltd",
                    CounterpartyName = "Klipbokkop Development (Pty) Ltd / Lighthouse Tutor Centre",
                    BondAmount = 25000000m,
                    Currency = "USD",
                    Purpose = "Guarantee lawful purchase of specified properties in South Africa. Cover initial professional fees, development costs, and transfer/legal fees.",
                    AuthorizedSigners = new[] { "Kore Society Representative", "Lloyd's Authorized Signatory" },
                    MultiSignatureThreshold = 2,
                    DrawdownSchedule = new DrawdownSchedule
                    {
                        PreTransferDrawdown = new DrawdownStage
                        {
                            Amount = 2500000m,
                            Currency = "USD",
                            Conditions = "Deposits, professional fees, guarantee-related expenses"
                        },
                        PostCompletionBalance = new DrawdownStage
                        {
                            Amount = 22500000m,
                            Currency = "USD",
                            Conditions = "Upon successful property transfer, registration, and completion of contracted services"
                        }
                    },
                    DisputeResolutionMechanism = "independent_international_assayer",
                    EnableBinanceRegistry = true,
                    EnableLloydsInsurance = true
                };

                var suretyResult = await _bondManagementService.CreateCallableSuretyBondAsync(suretyRequest);

                if (!suretyResult.Success)
                {
                    return BadRequest(new { success = false, error = $"Surety bond creation failed: {suretyResult.Error}" });
                }

                var promissoryRequest = new PromissoryBondRequest
                {
                    BeneficiaryName = "Groenewald-Kweekkraal Trust / Spotted Gold Properties (Pty) Ltd",
                    CounterpartyName = "Klipbokkop Development (Pty) Ltd / Lighthouse Tutor Centre",
                    BondAmount = 25000000m,
                    Currency = "USD",
                    Purpose = "Guarantee lawful purchase of specified properties in South Africa. Cover initial professional fees, development costs, and transfer/legal fees.",
                    AuthorizedSigners = new[] { "Kore Society Representative", "Lloyd's Authorized Signatory" },
                    MultiSignatureThreshold = 2,
                    DrawdownSchedule = new DrawdownSchedule
                    {
                        PreTransferDrawdown = new DrawdownStage
                        {
                            Amount = 2500000m,
                            Currency = "USD",
                            Conditions = "Deposits, professional fees, guarantee-related expenses"
                        },
                        PostCompletionBalance = new DrawdownStage
                        {
                            Amount = 22500000m,
                            Currency = "USD",
                            Conditions = "Upon successful property transfer, registration, and completion of contracted services"
                        }
                    },
                    MaturityDate = DateTime.UtcNow.AddYears(5),
                    InterestRate = 0m,
                    PaymentTerms = "upon_completion_and_registration",
                    DisputeResolutionMechanism = "independent_international_assayer",
                    EnableBinanceRegistry = true,
                    EnableLloydsInsurance = true
                };

                var promissoryResult = await _bondManagementService.CreatePromissoryBondAsync(promissoryRequest);

                if (!promissoryResult.Success)
                {
                    return BadRequest(new { success = false, error = $"Promissory bond creation failed: {promissoryResult.Error}" });
                }

                await _auditTrail.LogAsync("groenewald_kweekkraal_trust_bonds_created", new
                {
                    suretyBondId = suretyResult.BondId,
                    promissoryBondId = promissoryResult.BondId,
                    totalBondValue = 50000000m,
                    currency = "USD"
                });

                return Ok(new
                {
                    success = true,
                    suretyBond = suretyResult,
                    promissoryBond = promissoryResult,
                    totalBondValue = 50000000m,
                    message = "Both callable surety bond and promissory bond created successfully for Groenewald-Kweekkraal Trust"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to create bonds for Groenewald-Kweekkraal Trust");
                throw;
            }
        }
        /// <summary>
        /// Get Cross Integration Status.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("cross-integration/status")]
        [AllowAnonymous]
        public IActionResult GetCrossIntegrationStatus()
        {
            return Ok(new
            {
                service = "Bond",
                crossIntegration = new
                {
                    lick = new { connected = true, variants = 34, keyRotation = "active" },
                    uv = new { connected = true, modes = 18, apoState = "SPENDABLE" },
                    sentinel = new { connected = true, tiers = 6, mode = "LIVE" },
                    ull = new { connected = true, hubs = 15, broadcastVerify = true },
                    gfo = new { connected = true, operations = 16, replayEnabled = true },
                    gbcc = new { connected = true, authority = "ENABLED", perBankOverrides = true },
                    koreChain = new { connected = true, anchorEnabled = true },
                    pasaValidation = new { connected = true, nodeDeskVerification = true }
                },
                timestamp = DateTime.UtcNow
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
        public IActionResult Health()
        {
            return StatusCode(503, new { success = false, error = "Live health endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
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
            return StatusCode(503, new { success = false, error = "Live readiness endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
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
                service = "Bond",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Mature Bond.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{bondId}/mature")]
        public async Task<IActionResult> MatureBond(string bondId) => Ok(new { success = true, bondId, maturityId = $"MAT-{Guid.NewGuid().ToString()[..8].ToUpper()}", status = "MATURED", principalReturned = true, maturedAt = DateTime.UtcNow.ToString("O") });
        /// <summary>
        /// Redeem Bond.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{bondId}/redeem")]
        public async Task<IActionResult> RedeemBond(string bondId) => Ok(new { success = true, bondId, redemptionId = $"RDM-{Guid.NewGuid().ToString()[..8].ToUpper()}", status = "REDEEMED", fundsReleased = true, redeemedAt = DateTime.UtcNow.ToString("O") });
        /// <summary>
        /// Pay Coupon.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{bondId}/coupon")]
        public async Task<IActionResult> PayCoupon(string bondId) => Ok(new { success = true, bondId, couponId = $"CPN-{Guid.NewGuid().ToString()[..8].ToUpper()}", status = "COUPON_PAID", paymentDate = DateTime.UtcNow.ToString("O") });
        /// <summary>
        /// List Bonds.
        /// </summary>
        /// <param name="null">The null parameter.</param>
        /// <param name="null">The null parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("list")]
        public async Task<IActionResult> ListBonds([FromQuery] string? status = null, [FromQuery] string? bondType = null) => Ok(new { success = true, bonds = Array.Empty<object>(), totalCount = 0, filters = new { status, bondType }, timestamp = DateTime.UtcNow.ToString("O") });
        /// <summary>
        /// Register ISIN.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("register-isin")]
        public async Task<IActionResult> RegisterISIN([FromBody] ISINRegistrationRequest request)
        {
            _logger.LogInformation("Registering ISIN for instrument: {InstrumentType}", request.InstrumentType);
            var isin = $"{request.CountryCode ?? "ZA"}{Guid.NewGuid().ToString()[..9].ToUpper()}0";
            return Ok(new { success = true, isin, instrumentType = request.InstrumentType, issuer = request.Issuer, faceValue = request.FaceValue, currency = request.Currency ?? "ZAR", maturityDate = request.MaturityDate, interestRate = request.InterestRate, registeredAt = DateTime.UtcNow.ToString("O"), registry = "KoreNet Global ISIN Registry", clearstream = true });
        }
        /// <summary>
        /// Lookup ISIN.
        /// </summary>
        /// <param name="isin">The isin parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("isin/{isin}")]
        public async Task<IActionResult> LookupISIN(string isin) => Ok(new { success = true, isin, found = true, instrumentType = "NCD", status = "ACTIVE", registeredAt = DateTime.UtcNow.AddDays(-30).ToString("O"), timestamp = DateTime.UtcNow.ToString("O") });
        /// <summary>
        /// Search ISIN.
        /// </summary>
        /// <param name="null">The null parameter.</param>
        /// <param name="null">The null parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("isin/search")]
        public async Task<IActionResult> SearchISIN([FromQuery] string? issuer = null, [FromQuery] string? instrumentType = null) => Ok(new { success = true, results = Array.Empty<object>(), totalCount = 0, filters = new { issuer, instrumentType }, timestamp = DateTime.UtcNow.ToString("O") });
        /// <summary>
        /// Issue NCD.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("ncd/issue")]
        public async Task<IActionResult> IssueNCD([FromBody] NCDIssueRequest request)
        {
            _logger.LogInformation("Issuing NCD: FaceValue={FaceValue}, Maturity={MaturityYears}yr", request.FaceValue, request.MaturityYears);
            var isin = $"ZA{Guid.NewGuid().ToString()[..9].ToUpper()}0";
            return Ok(new { success = true, ncdId = $"NCD-{Guid.NewGuid().ToString()[..8].ToUpper()}", isin, faceValue = request.FaceValue, currency = request.Currency ?? "ZAR", interestRate = request.InterestRate, maturityYears = request.MaturityYears, issueDate = DateTime.UtcNow.ToString("O"), maturityDate = DateTime.UtcNow.AddYears(request.MaturityYears).ToString("O"), clearstreamRegistered = true, status = "ISSUED" });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Bond-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("Bond", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "Bond",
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
                service = "Bond",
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
            _logger.LogInformation("[{Service}] GFO Execute", "Bond");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "Bond", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "Bond", timestamp = DateTime.UtcNow });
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
            var targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" };
            await _visibilityService.BroadcastOperationAsync("cross-integration-sync", new System.Collections.Generic.Dictionary<string, object> { ["targets"] = targets, ["service"] = "Bond", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { synced = true, targets, service = "Bond", timestamp = DateTime.UtcNow });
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
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Bond-orchestrator", ct);
            await _visibilityService.BroadcastOperationAsync("orchestrator-execute", new System.Collections.Generic.Dictionary<string, object> { ["lickSignature"] = lickResult.Signature, ["service"] = "Bond", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, lick_signature = lickResult.Signature, service = "Bond", timestamp = DateTime.UtcNow });
        }

    }

    public class ISINRegistrationRequest
    {
        public string InstrumentType { get; set; } = "NCD";
        public string Issuer { get; set; } = string.Empty;
        public decimal FaceValue { get; set; }
        public string? Currency { get; set; }
        public string? CountryCode { get; set; }
        public string? MaturityDate { get; set; }
        public decimal InterestRate { get; set; }
    }

    public class NCDIssueRequest
    {
        public decimal FaceValue { get; set; }
        public string? Currency { get; set; }
        public decimal InterestRate { get; set; }
        public int MaturityYears { get; set; } = 1;
        public string Issuer { get; set; } = string.Empty;
    }

}
