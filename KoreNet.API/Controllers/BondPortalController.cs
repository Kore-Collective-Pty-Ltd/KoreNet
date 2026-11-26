using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Models;
using KoreNet.API.Services;
using global::Common.Fabric.Audit;
using System.ComponentModel.DataAnnotations;
using System.Security.Cryptography;
using System.Text;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/bond-portal")]
    [AllowAnonymous] // Allow anonymous access for client portal
    public partial class BondPortalController : ControllerBase
    {
        private readonly IBondManagementService _bondManagementService;
        private readonly IPdfCertificateService _pdfCertificateService;
        private readonly IAuditTrail _auditTrail;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<BondPortalController> _logger;
        private readonly IConfiguration _configuration;

        public BondPortalController(
            IBondManagementService bondManagementService,
            IPdfCertificateService pdfCertificateService,
            IAuditTrail auditTrail,
            ILogger<BondPortalController> logger,
            IConfiguration configuration,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _bondManagementService = bondManagementService;
            _pdfCertificateService = pdfCertificateService;
            _auditTrail = auditTrail;
            _logger = logger;
            _configuration = configuration;
        }
        /// <summary>
        /// Authenticate Client.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("authenticate")]
        public async Task<ActionResult<ClientAuthResult>> AuthenticateClient([FromBody] ClientAuthRequest request)
        {
            try
            {
                _logger.LogInformation("Client authentication attempt for {Email}", request.Email);

                var korechainEmail = _configuration["ClientPortal:KoreChain:Email"] ?? "korechain@korenet.vip";
                var korechainPassword = _configuration["ClientPortal:KoreChain:Password"] ?? Environment.GetEnvironmentVariable("KORECHAIN_PASSWORD");
                if (string.IsNullOrWhiteSpace(korechainPassword))
                {
                    _logger.LogError("[KORECHAIN_AUTH_MISCONFIGURED] ClientPortal:KoreChain:Password is not configured and KORECHAIN_PASSWORD env var is not set.");
                    return StatusCode(503, new { error = "[KORECHAIN_AUTH_MISCONFIGURED] Authentication service is not configured." });
                }
                
                if (request.Email == korechainEmail && request.Password == korechainPassword)
                {
                    var authResult = new ClientAuthResult
                    {
                        Success = true,
                        ClientId = "korechain-client",
                        Email = request.Email,
                        AccessToken = GenerateClientAccessToken("korechain-client"),
                        ExpiresAt = DateTime.UtcNow.AddHours(24),
                        Permissions = new[]
                        {
                            "bond:search", "bond:view", "bond:call", "bond:claim", 
                            "bond:drawdown", "bond:cede", "bond:verify", "bond:tokenize", 
                            "bond:trade", "bond:return", "bond:print"
                        }
                    };

                    await _auditTrail.LogAsync("client_portal_authentication", new
                    {
                        clientId = authResult.ClientId,
                        email = request.Email,
                        success = true
                    });

                    return Ok(authResult);
                }

                return Unauthorized(new { success = false, error = "Invalid credentials" });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to authenticate client");
                throw;
            }
        }
        /// <summary>
        /// Search Bonds.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("bonds/search")]
        public async Task<ActionResult<BondSearchResult>> SearchBonds(
            [FromQuery] string? bondId = null,
            [FromQuery] string? beneficiary = null,
            [FromQuery] string? counterparty = null,
            [FromQuery] string? status = null,
            [FromQuery] decimal? minAmount = null,
            [FromQuery] decimal? maxAmount = null,
            [FromQuery] string? currency = null,
            [FromQuery] int page = 1,
            [FromQuery] int pageSize = 10)
        {
            try
            {
                _logger.LogInformation("Searching bonds with filters: bondId={BondId}, beneficiary={Beneficiary}", bondId, beneficiary);

                var searchCriteria = new BondSearchCriteria
                {
                    BondId = bondId,
                    Beneficiary = beneficiary,
                    Counterparty = counterparty,
                    Status = status,
                    MinAmount = minAmount,
                    MaxAmount = maxAmount,
                    Currency = currency,
                    Page = page,
                    PageSize = pageSize
                };

                var result = await _bondManagementService.SearchBondsAsync(searchCriteria);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to search bonds");
                throw;
            }
        }
        /// <summary>
        /// Get Bond Details.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("bonds/{bondId}")]
        public async Task<ActionResult<BondDetails>> GetBondDetails(string bondId)
        {
            try
            {
                _logger.LogInformation("Getting bond details for {BondId}", bondId);

                var bond = await _bondManagementService.GetBondDetailsAsync(bondId);
                if (bond == null)
                {
                    return NotFound(new { success = false, error = "Bond not found" });
                }

                return Ok(bond);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get bond details for {BondId}", bondId);
                throw;
            }
        }
        /// <summary>
        /// Call Bond.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("bonds/{bondId}/call")]
        public async Task<ActionResult<BondCallResult>> CallBond(string bondId, [FromBody] BondPortalCallRequest request)
        {
            try
            {
                var sessionError = ValidatePortalSession();
                if (sessionError != null) return sessionError;

                _logger.LogInformation("Processing bond call for {BondId}, amount: {Amount}", bondId, request.Amount);

                // Map BondPortalCallRequest to Models.BondCallRequest
                var bondCallRequest = new Models.BondCallRequest
                {
                    BondId = bondId,
                    CallAmount = request.Amount,
                    CallReason = request.Justification,
                    CalledBy = request.RequestedBy
                };
                var result = await _bondManagementService.CallBondAsync(bondCallRequest);

                if (!result.Success)
                {
                    return BadRequest(new { success = false, error = result.Error });
                }

                await _auditTrail.LogAsync("bond_call_executed", new
                {
                    bondId = bondId,
                    amount = request.Amount,
                    callType = request.CallType,
                    requestedBy = request.RequestedBy
                });

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to call bond {BondId}", bondId);
                throw;
            }
        }
        /// <summary>
        /// Claim Insurance.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("bonds/{bondId}/claim")]
        public async Task<ActionResult<InsuranceClaimResult>> ClaimInsurance(string bondId, [FromBody] InsuranceClaimRequest request)
        {
            try
            {
                var sessionError = ValidatePortalSession();
                if (sessionError != null) return sessionError;

                _logger.LogInformation("Processing insurance claim for {BondId}, amount: {Amount}", bondId, request.ClaimAmount);

                request.BondId = bondId;
                var result = await _bondManagementService.ClaimInsuranceAsync(request);

                if (!result.Success)
                {
                    return BadRequest(new { success = false, error = result.Error });
                }

                await _auditTrail.LogAsync("insurance_claim_submitted", new
                {
                    bondId = bondId,
                    claimAmount = request.ClaimAmount,
                    claimReason = request.ClaimReason,
                    claimantName = request.ClaimantName
                });

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to process insurance claim for bond {BondId}", bondId);
                throw;
            }
        }
        /// <summary>
        /// Drawdown Bond.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("bonds/{bondId}/drawdown")]
        public async Task<ActionResult<DrawdownResult>> DrawdownBond(string bondId, [FromBody] DrawdownRequest request)
        {
            try
            {
                var sessionError = ValidatePortalSession();
                if (sessionError != null) return sessionError;

                _logger.LogInformation("Processing drawdown for {BondId}, amount: {Amount}", bondId, request.Amount);

                request.BondId = bondId;
                var result = await _bondManagementService.DrawdownBondAsync(request);

                if (!result.Success)
                {
                    return BadRequest(new { success = false, error = result.Error });
                }

                await _auditTrail.LogAsync("bond_drawdown_executed", new
                {
                    bondId = bondId,
                    amount = request.Amount,
                    drawdownType = request.DrawdownType,
                    requestedBy = request.RequestedBy
                });

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to process drawdown for bond {BondId}", bondId);
                throw;
            }
        }
        /// <summary>
        /// Cede Bond.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("bonds/{bondId}/cede")]
        public async Task<ActionResult<CedeResult>> CedeBond(string bondId, [FromBody] CedeRequest request)
        {
            try
            {
                var sessionError = ValidatePortalSession();
                if (sessionError != null) return sessionError;

                _logger.LogInformation("Processing bond cede for {BondId} to {NewBeneficiary}", bondId, request.NewBeneficiary);

                request.BondId = bondId;
                var result = await _bondManagementService.CedeBondAsync(request);

                if (!result.Success)
                {
                    return BadRequest(new { success = false, error = result.Error });
                }

                await _auditTrail.LogAsync("bond_ceded", new
                {
                    bondId = bondId,
                    originalBeneficiary = request.CurrentBeneficiary,
                    newBeneficiary = request.NewBeneficiary,
                    cedeReason = request.CedeReason
                });

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to cede bond {BondId}", bondId);
                throw;
            }
        }
        /// <summary>
        /// Verify Bond.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("bonds/{bondId}/verify")]
        public async Task<ActionResult<VerificationResult>> VerifyBond(string bondId)
        {
            try
            {
                var sessionError = ValidatePortalSession();
                if (sessionError != null) return sessionError;

                _logger.LogInformation("Verifying bond {BondId}", bondId);

                var result = await _bondManagementService.VerifyBondAsync(bondId);

                await _auditTrail.LogAsync("bond_verification_performed", new
                {
                    bondId = bondId,
                    verificationResult = result.IsValid,
                    verificationTimestamp = DateTime.UtcNow
                });

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to verify bond {BondId}", bondId);
                throw;
            }
        }
        /// <summary>
        /// Tokenize Bond.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("bonds/{bondId}/tokenize")]
        public async Task<ActionResult<TokenizationResult>> TokenizeBond(string bondId, [FromBody] TokenizationRequest request)
        {
            try
            {
                var sessionError = ValidatePortalSession();
                if (sessionError != null) return sessionError;

                _logger.LogInformation("Tokenizing bond {BondId}", bondId);

                request.BondId = bondId;
                var result = await _bondManagementService.TokenizeBondAsync(request);

                if (!result.Success)
                {
                    return BadRequest(new { success = false, error = result.Error });
                }

                await _auditTrail.LogAsync("bond_tokenized", new
                {
                    bondId = bondId,
                    tokenSymbol = result.TokenSymbol,
                    tokenSupply = result.TokenSupply,
                    blockchainNetwork = request.BlockchainNetwork
                });

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to tokenize bond {BondId}", bondId);
                throw;
            }
        }
        /// <summary>
        /// Trade Bond Tokens.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("bonds/{bondId}/trade")]
        public async Task<ActionResult<TradeResult>> TradeBondTokens(string bondId, [FromBody] TradeRequest request)
        {
            try
            {
                var sessionError = ValidatePortalSession();
                if (sessionError != null) return sessionError;

                _logger.LogInformation("Processing trade for bond {BondId}, type: {TradeType}", bondId, request.TradeType);

                request.BondId = bondId;
                var result = await _bondManagementService.TradeBondTokensAsync(request);

                if (!result.Success)
                {
                    return BadRequest(new { success = false, error = result.Error });
                }

                await _auditTrail.LogAsync("bond_tokens_traded", new
                {
                    bondId = bondId,
                    tradeType = request.TradeType,
                    amount = request.Amount,
                    price = request.Price,
                    exchange = request.Exchange
                });

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to trade bond tokens for {BondId}", bondId);
                throw;
            }
        }
        /// <summary>
        /// Return Bond.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("bonds/{bondId}/return")]
        public async Task<ActionResult<ReturnResult>> ReturnBond(string bondId, [FromBody] ReturnRequest request)
        {
            try
            {
                var sessionError = ValidatePortalSession();
                if (sessionError != null) return sessionError;

                _logger.LogInformation("Processing bond return for {BondId}", bondId);

                request.BondId = bondId;
                var result = await _bondManagementService.ReturnBondAsync(request);

                if (!result.Success)
                {
                    return BadRequest(new { success = false, error = result.Error });
                }

                await _auditTrail.LogAsync("bond_returned", new
                {
                    bondId = bondId,
                    returnReason = request.ReturnReason,
                    returnType = request.ReturnType,
                    requestedBy = request.RequestedBy
                });

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to return bond {BondId}", bondId);
                throw;
            }
        }
        /// <summary>
        /// Get Bond Documents.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("bonds/{bondId}/documents")]
        public async Task<ActionResult<DocumentListResult>> GetBondDocuments(string bondId)
        {
            try
            {
                _logger.LogInformation("Getting documents for bond {BondId}", bondId);

                var documents = await _bondManagementService.GetBondDocumentsAsync(bondId);
                return Ok(documents);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get documents for bond {BondId}", bondId);
                throw;
            }
        }
        /// <summary>
        /// Download Bond Document.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <param name="documentType">The type classification.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("bonds/{bondId}/documents/{documentType}/pdf")]
        public async Task<ActionResult> DownloadBondDocument(string bondId, string documentType)
        {
            try
            {
                _logger.LogInformation("Downloading {DocumentType} for bond {BondId}", documentType, bondId);

                byte[] pdfBytes = documentType.ToLower() switch
                {
                    "certificate" => await _pdfCertificateService.GenerateBondCertificatePdfAsync(bondId, "acquisition"),
                    "overview" => await _pdfCertificateService.GenerateBondOverviewPdfAsync(bondId),
                    "lloyds-policy" => await _pdfCertificateService.GenerateLloydsWrapCertificatePdfAsync(bondId),
                    "production-record" => await _pdfCertificateService.GenerateProductionRecordPdfAsync(bondId),
                    _ => throw new ArgumentException($"Unknown document type: {documentType}")
                };

                if (pdfBytes == null || pdfBytes.Length == 0)
                {
                    return NotFound(new { success = false, error = "Document not found" });
                }

                var fileName = $"{documentType}-{bondId[..8]}.pdf";
                return File(pdfBytes, "application/pdf", fileName);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to download {DocumentType} for bond {BondId}", documentType, bondId);
                throw;
            }
        }
        /// <summary>
        /// Cash Out Tokens.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("bonds/{bondId}/cash-out")]
        public async Task<ActionResult<CashOutResult>> CashOutTokens(string bondId, [FromBody] CashOutRequest request)
        {
            try
            {
                var sessionError = ValidatePortalSession();
                if (sessionError != null) return sessionError;

                _logger.LogInformation("Processing cash out for bond {BondId}, amount: {Amount}", bondId, request.TokenAmount);

                request.BondId = bondId;
                var result = await _bondManagementService.CashOutTokensAsync(request);

                if (!result.Success)
                {
                    return BadRequest(new { success = false, error = result.Error });
                }

                await _auditTrail.LogAsync("bond_tokens_cashed_out", new
                {
                    bondId = bondId,
                    tokenAmount = request.TokenAmount,
                    cashAmount = result.CashAmount,
                    currency = request.Currency,
                    destinationAccount = request.DestinationAccount
                });

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to cash out tokens for bond {BondId}", bondId);
                throw;
            }
        }
        /// <summary>
        /// Create Kore Chain Acquisition Bond.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("create-korechain-acquisition-bond")]
        public async Task<ActionResult<BondCreationResult>> CreateKoreChainAcquisitionBond()
        {
            try
            {
                var sessionError = ValidatePortalSession();
                if (sessionError != null) return sessionError;

                _logger.LogInformation("Creating KoreChain/KoreConX acquisition bond");

                var bondRequest = new AcquisitionBondRequest
                {
                    BondId = "AB_" + DateTimeOffset.UtcNow.ToUnixTimeSeconds() + "_USD_225000.0",
                    FaceValue = 225000m,
                    Currency = "USD",
                    CounterpartyName = "Kore Collective Pty Ltd",
                    CounterpartyRegistration = "2020/118214/07",
                    Beneficiaries = new[]
                    {
                        new BeneficiaryInfo { Name = "KoreChain", OwnershipPercentage = 50.0m, Email = "korechain@korenet.vip" },
                        new BeneficiaryInfo { Name = "KoreConX", OwnershipPercentage = 50.0m, Email = "koreconx@korenet.vip" }
                    },
                    LloydsInsurance = new LloydsInsuranceConfig
                    {
                        CoverageAmount = 450000m,
                        CoverageMultiplier = "2x",
                        MaxValue = 450000m,
                        Premium = 2250m,
                        LeadSyndicate = "2987 (Hiscox Syndicate 33)",
                        LeadUnderwriter = "James Morrison",
                        ClaimsContact = "Sarah Chen",
                        ClaimsEmail = "claims.bonds@lloyds.com",
                        ClaimsPhone = "+44 20 7327 5693"
                    },
                    BinanceRegistration = new BinanceRegistrationConfig
                    {
                        TradingSymbol = "ABKCKX225",
                        TradingPair = "ABKCKX225/USDT",
                        InitialLiquidity = 11250m
                    },
                    EnableAutoApproval = true // Use auto approval for internal operations
                };

                var result = await _bondManagementService.CreateAcquisitionBondAsync(bondRequest);

                if (!result.Success)
                {
                    return BadRequest(new { success = false, error = result.Error });
                }

                await _auditTrail.LogAsync("korechain_acquisition_bond_created", new
                {
                    bondId = result.BondId,
                    faceValue = bondRequest.FaceValue,
                    currency = bondRequest.Currency,
                    counterparty = bondRequest.CounterpartyName,
                    beneficiaries = bondRequest.Beneficiaries.Select(b => b.Name).ToArray()
                });

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to create KoreChain acquisition bond");
                throw;
            }
        }

        private string GenerateClientAccessToken(string clientId)
        {
            // Signed portal session token: base64url(payload).base64url(hmac-sha256)
            // where payload = "clientId|expiryUnixSeconds". External portal users
            // present this via X-Portal-Session or Authorization: Bearer.
            var expiresAt = DateTimeOffset.UtcNow.AddHours(24).ToUnixTimeSeconds();
            var payload = $"{clientId}|{expiresAt}";
            var payloadBytes = Encoding.UTF8.GetBytes(payload);
            var signature = SignSessionPayload(payloadBytes);
            return Base64UrlEncode(payloadBytes) + "." + Base64UrlEncode(signature);
        }

        private string GetSessionSigningKey()
        {
            return _configuration["BondPortal:SessionKey"]
                ?? Environment.GetEnvironmentVariable("BOND_PORTAL_SESSION_KEY")
                ?? _configuration["Lick:HmacKey"]
                ?? _configuration["LICK__HmacKey"]
                ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY")
                ?? Environment.GetEnvironmentVariable("LICK_HMAC_KEY")
                ?? string.Empty;
        }

        private byte[] SignSessionPayload(byte[] payloadBytes)
        {
            var key = GetSessionSigningKey();
            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(key));
            return hmac.ComputeHash(payloadBytes);
        }

        /// <summary>
        /// Validates the portal session token on money-moving/mutating endpoints.
        /// Returns null when the session is valid; otherwise an IActionResult to return.
        /// </summary>
        private ActionResult? ValidatePortalSession()
        {
            var key = GetSessionSigningKey();
            if (string.IsNullOrEmpty(key))
            {
                _logger.LogError("[BOND_PORTAL_SESSION_MISCONFIGURED] BondPortal:SessionKey / BOND_PORTAL_SESSION_KEY and LICK HMAC key are not configured.");
                return StatusCode(503, new { error = "[BOND_PORTAL_SESSION_MISCONFIGURED] Portal session service is not configured." });
            }

            var token = Request.Headers["X-Portal-Session"].FirstOrDefault();
            if (string.IsNullOrEmpty(token))
            {
                var authHeader = Request.Headers.Authorization.ToString();
                const string bearerPrefix = "Bearer ";
                if (authHeader.StartsWith(bearerPrefix, StringComparison.OrdinalIgnoreCase))
                {
                    token = authHeader[bearerPrefix.Length..].Trim();
                }
            }

            if (string.IsNullOrEmpty(token))
            {
                return Unauthorized(new { success = false, error = "Portal session token required" });
            }

            var parts = token.Split('.');
            if (parts.Length != 2)
            {
                return Unauthorized(new { success = false, error = "Invalid portal session token" });
            }

            byte[] payloadBytes;
            byte[] providedSignature;
            try
            {
                payloadBytes = Base64UrlDecode(parts[0]);
                providedSignature = Base64UrlDecode(parts[1]);
            }
            catch (FormatException)
            {
                return Unauthorized(new { success = false, error = "Invalid portal session token" });
            }

            var expectedSignature = SignSessionPayload(payloadBytes);
            if (providedSignature.Length != expectedSignature.Length ||
                !CryptographicOperations.FixedTimeEquals(providedSignature, expectedSignature))
            {
                return Unauthorized(new { success = false, error = "Invalid portal session token" });
            }

            string payload;
            try
            {
                payload = Encoding.UTF8.GetString(payloadBytes);
            }
            catch
            {
                return Unauthorized(new { success = false, error = "Invalid portal session token" });
            }

            var segments = payload.Split('|');
            if (segments.Length != 2 || !long.TryParse(segments[1], out var expiryUnix))
            {
                return Unauthorized(new { success = false, error = "Invalid portal session token" });
            }

            if (DateTimeOffset.UtcNow.ToUnixTimeSeconds() > expiryUnix)
            {
                return Unauthorized(new { success = false, error = "Portal session expired" });
            }

            return null;
        }

        private static string Base64UrlEncode(byte[] data)
        {
            return Convert.ToBase64String(data).TrimEnd('=').Replace('+', '-').Replace('/', '_');
        }

        private static byte[] Base64UrlDecode(string data)
        {
            var base64 = data.Replace('-', '+').Replace('_', '/');
            switch (base64.Length % 4)
            {
                case 2: base64 += "=="; break;
                case 3: base64 += "="; break;
                case 0: break;
                default: throw new FormatException("Invalid base64url length");
            }
            return Convert.FromBase64String(base64);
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
        public IActionResult Health() => KoreNet.API.Helpers.LiveHealthResponses.Health(this);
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
        public IActionResult Readiness() => KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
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
        public IActionResult Metrics() => Ok(new { service = "BondPortal", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "BondPortal-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("BondPortal", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "BondPortal",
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
                service = "BondPortal",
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
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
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
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);

    }

    public class ClientAuthRequest
    {
        [Required]
        public string Email { get; set; } = string.Empty;
        
        [Required]
        public string Password { get; set; } = string.Empty;
    }

    public class ClientAuthResult
    {
        public bool Success { get; set; }
        public string ClientId { get; set; } = string.Empty;
        public string Email { get; set; } = string.Empty;
        public string AccessToken { get; set; } = string.Empty;
        public DateTime ExpiresAt { get; set; }
        public string[] Permissions { get; set; } = Array.Empty<string>();
    }

    public class BondSearchCriteria
    {
        public string? BondId { get; set; }
        public string? Beneficiary { get; set; }
        public string? Counterparty { get; set; }
        public string? Status { get; set; }
        public string? BondType { get; set; }
        public decimal? MinAmount { get; set; }
        public decimal? MaxAmount { get; set; }
        public string? Currency { get; set; }
        public int Page { get; set; } = 1;
        public int PageSize { get; set; } = 10;
    }

    public class BondPortalCallRequest
    {
        public string BondId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string CallType { get; set; } = "FULL"; // FULL or PARTIAL
        public string RequestedBy { get; set; } = string.Empty;
        public string Justification { get; set; } = string.Empty;
    }

    public class InsuranceClaimRequest
    {
        public string BondId { get; set; } = string.Empty;
        public decimal ClaimAmount { get; set; }
        public string ClaimReason { get; set; } = string.Empty;
        public string ClaimantName { get; set; } = string.Empty;
        public string SupportingDocuments { get; set; } = string.Empty;
    }

    public class DrawdownRequest
    {
        public string BondId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string DrawdownType { get; set; } = "FULL"; // FULL or PARTIAL
        public string RequestedBy { get; set; } = string.Empty;
        public string Purpose { get; set; } = string.Empty;
    }

    public class CedeRequest
    {
        public string BondId { get; set; } = string.Empty;
        public string CurrentBeneficiary { get; set; } = string.Empty;
        public string NewBeneficiary { get; set; } = string.Empty;
        public string CedeReason { get; set; } = string.Empty;
        public decimal CedePercentage { get; set; } = 100m;
    }

    public class TokenizationRequest
    {
        public string BondId { get; set; } = string.Empty;
        public string BlockchainNetwork { get; set; } = "Binance Smart Chain";
        public decimal TokenSupply { get; set; }
        public string TokenSymbol { get; set; } = string.Empty;
    }

    public class TradeRequest
    {
        public string BondId { get; set; } = string.Empty;
        public string TradeType { get; set; } = "BUY"; // BUY or SELL
        public decimal Amount { get; set; }
        public decimal Price { get; set; }
        public string Exchange { get; set; } = "Binance";
    }

    public class ReturnRequest
    {
        public string BondId { get; set; } = string.Empty;
        public string ReturnReason { get; set; } = string.Empty;
        public string ReturnType { get; set; } = "CANCEL"; // CANCEL or RETURN
        public string RequestedBy { get; set; } = string.Empty;
    }

    public class CashOutRequest
    {
        public string BondId { get; set; } = string.Empty;
        public decimal TokenAmount { get; set; }
        public string Currency { get; set; } = "USD";
        public string DestinationAccount { get; set; } = string.Empty;
    }

    public class AcquisitionBondRequest
    {
        public string BondId { get; set; } = string.Empty;
        public decimal FaceValue { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string CounterpartyName { get; set; } = string.Empty;
        public string CounterpartyRegistration { get; set; } = string.Empty;
        public BeneficiaryInfo[] Beneficiaries { get; set; } = Array.Empty<BeneficiaryInfo>();
        public LloydsInsuranceConfig LloydsInsurance { get; set; } = new();
        public BinanceRegistrationConfig BinanceRegistration { get; set; } = new();
        public bool EnableAutoApproval { get; set; } = true;
    }

    public class BeneficiaryInfo
    {
        public string Name { get; set; } = string.Empty;
        public decimal OwnershipPercentage { get; set; }
        public string Email { get; set; } = string.Empty;
    }

    public class LloydsInsuranceConfig
    {
        public decimal CoverageAmount { get; set; }
        public string CoverageMultiplier { get; set; } = string.Empty;
        public decimal MaxValue { get; set; }
        public decimal Premium { get; set; }
        public string LeadSyndicate { get; set; } = string.Empty;
        public string LeadUnderwriter { get; set; } = string.Empty;
        public string ClaimsContact { get; set; } = string.Empty;
        public string ClaimsEmail { get; set; } = string.Empty;
        public string ClaimsPhone { get; set; } = string.Empty;
    }

    public class BinanceRegistrationConfig
    {
        public string TradingSymbol { get; set; } = string.Empty;
        public string TradingPair { get; set; } = string.Empty;
        public decimal InitialLiquidity { get; set; }
    }

    public class BondCallResult
    {
        public bool Success { get; set; }
        public string? Error { get; set; }
        public string CallId { get; set; } = string.Empty;
        public decimal AmountCalled { get; set; }
        public DateTime CallTimestamp { get; set; }
        public string SettlementStatus { get; set; } = string.Empty;
    }

    public class InsuranceClaimResult
    {
        public bool Success { get; set; }
        public string? Error { get; set; }
        public string ClaimId { get; set; } = string.Empty;
        public decimal ClaimAmount { get; set; }
        public string ClaimStatus { get; set; } = string.Empty;
        public DateTime SubmissionTimestamp { get; set; }
    }

    public class DrawdownResult
    {
        public bool Success { get; set; }
        public string? Error { get; set; }
        public string DrawdownId { get; set; } = string.Empty;
        public decimal AmountDrawn { get; set; }
        public DateTime DrawdownTimestamp { get; set; }
    }

    public class CedeResult
    {
        public bool Success { get; set; }
        public string? Error { get; set; }
        public string CedeId { get; set; } = string.Empty;
        public string NewBeneficiary { get; set; } = string.Empty;
        public decimal CedePercentage { get; set; }
        public DateTime CedeTimestamp { get; set; }
    }

    public class VerificationResult
    {
        public bool IsValid { get; set; }
        public string VerificationId { get; set; } = string.Empty;
        public DateTime VerificationTimestamp { get; set; }
        public string[] VerificationChecks { get; set; } = Array.Empty<string>();
        public string BlockchainAnchor { get; set; } = string.Empty;
    }

    public class TokenizationResult
    {
        public bool Success { get; set; }
        public string? Error { get; set; }
        public string TokenSymbol { get; set; } = string.Empty;
        public decimal TokenSupply { get; set; }
        public string ContractAddress { get; set; } = string.Empty;
        public string BlockchainNetwork { get; set; } = string.Empty;
    }

    public class TradeResult
    {
        public bool Success { get; set; }
        public string? Error { get; set; }
        public string TradeId { get; set; } = string.Empty;
        public decimal ExecutedAmount { get; set; }
        public decimal ExecutedPrice { get; set; }
        public DateTime TradeTimestamp { get; set; }
    }

    public class ReturnResult
    {
        public bool Success { get; set; }
        public string? Error { get; set; }
        public string ReturnId { get; set; } = string.Empty;
        public string ReturnStatus { get; set; } = string.Empty;
        public DateTime ReturnTimestamp { get; set; }
    }

    public class CashOutResult
    {
        public bool Success { get; set; }
        public string? Error { get; set; }
        public decimal CashAmount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public DateTime CashOutTimestamp { get; set; }
    }

    public class BondSearchResult
    {
        public BondSummary[] Bonds { get; set; } = Array.Empty<BondSummary>();
        public int TotalCount { get; set; }
        public int Page { get; set; }
        public int PageSize { get; set; }
    }

    public class BondSummary
    {
        public string BondId { get; set; } = string.Empty;
        public string BondType { get; set; } = string.Empty;
        public decimal FaceValue { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Beneficiary { get; set; } = string.Empty;
        public string Counterparty { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime IssueDate { get; set; }
        public DateTime MaturityDate { get; set; }
    }

    public class BondDetails
    {
        public string BondId { get; set; } = string.Empty;
        public string BondType { get; set; } = string.Empty;
        public decimal FaceValue { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Beneficiary { get; set; } = string.Empty;
        public string Counterparty { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime IssueDate { get; set; }
        public DateTime MaturityDate { get; set; }
        public LloydsInsuranceInfo LloydsInsurance { get; set; } = new();
        public BinanceRegistrationInfo BinanceRegistration { get; set; } = new();
        public string[] AvailableActions { get; set; } = Array.Empty<string>();
    }

    public class LloydsInsuranceInfo
    {
        public string PolicyId { get; set; } = string.Empty;
        public decimal CoverageAmount { get; set; }
        public decimal MaxValue { get; set; }
        public string ClaimsContact { get; set; } = string.Empty;
        public string ClaimsEmail { get; set; } = string.Empty;
        public string ClaimsPhone { get; set; } = string.Empty;
    }

    public class BinanceRegistrationInfo
    {
        public string TradingSymbol { get; set; } = string.Empty;
        public string TradingPair { get; set; } = string.Empty;
        public decimal CurrentPrice { get; set; }
        public decimal Volume24h { get; set; }
    }

    public class DocumentListResult
    {
        public DocumentInfo[] Documents { get; set; } = Array.Empty<DocumentInfo>();
    }

    public class DocumentInfo
    {
        public string DocumentType { get; set; } = string.Empty;
        public string DocumentName { get; set; } = string.Empty;
        public string DownloadUrl { get; set; } = string.Empty;
        public DateTime GeneratedDate { get; set; }
        public long FileSizeBytes { get; set; }
    }

    public class BondCreationResult
    {
        public bool Success { get; set; }
        public string? Error { get; set; }
        public string BondId { get; set; } = string.Empty;
        public decimal FaceValue { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string CertificateHash { get; set; } = string.Empty;
        public DateTime CreationTimestamp { get; set; }
    }
}
