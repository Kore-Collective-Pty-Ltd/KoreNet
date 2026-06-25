<<<<<<< HEAD
﻿using KoreNet.API.Models;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Hosting;
using System;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// PayShap, RTC, and universal rail submission endpoints.
    /// These endpoints are called by the GODMODE orchestrator and SA rail connector
    /// for payment rail submission.
    /// Routes: api/v1/payshap/*, api/v1/rtc/*, api/v1/payments/initiate
    /// </summary>
    [ApiController]
    [Authorize]
    public class PayShapSubmissionController : ControllerBase
    {
        private readonly ILogger<PayShapSubmissionController> _logger;
        private readonly IConfiguration _configuration;
        private readonly IHostEnvironment _environment;
        private readonly IFnbApiService _fnbApi;

        public PayShapSubmissionController(
            ILogger<PayShapSubmissionController> logger,
            IConfiguration configuration,
            IHostEnvironment environment,
            IFnbApiService fnbApi)
        {
            _logger = logger;
            _configuration = configuration;
            _environment = environment;
            _fnbApi = fnbApi;
        }

        private bool HasFnbRtcBackend()
        {
            var rtcLive = _configuration.GetValue<bool?>("FnbApi:RtcLive") ?? false;
            if (!rtcLive)
            {
                return false;
            }

            return !string.IsNullOrWhiteSpace(FnbApiCredentialResolver.ResolveClientId(_configuration))
                && !string.IsNullOrWhiteSpace(FnbApiCredentialResolver.ResolveClientSecret(_configuration));
        }

        private bool HasRailBackendConfiguration()
        {
            var configured = !string.IsNullOrWhiteSpace(_configuration["PayShap:BankservAfricaUrl"])
                || !string.IsNullOrWhiteSpace(_configuration["PayShap:ApiBaseUrl"])
                || !string.IsNullOrWhiteSpace(_configuration["BankConnector:BaseUrl"])
                || !string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable("PAYSHAP_BANKSERVAFRICA_URL"))
                || !string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable("PAYSHAP_API_BASE_URL"))
                || !string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable("FNB_API_BASE"))
                || HasFnbRtcBackend();
            return configured;
        }

        private bool IsSyntheticEnabledInProduction()
        {
            var fromSection = _configuration.GetValue<bool?>("Pasa:SyntheticEnabled");
            if (fromSection.HasValue)
            {
                return fromSection.Value;
            }
            var fromFlag = _configuration.GetValue<bool?>("PASA_SYNTHETIC_ENABLED");
            return fromFlag ?? false;
        }

        private IActionResult? ProductionFailGate(string endpoint)
        {
            if (!_environment.IsProduction())
            {
                return null;
            }
            var syntheticEnabled = IsSyntheticEnabledInProduction();
            var backendConfigured = HasRailBackendConfiguration();
            if (!backendConfigured || syntheticEnabled)
            {
                return StatusCode(503, new
                {
                    success = false,
                    failGate = "PAYSHAP_PRODUCTION_BACKEND_UNAVAILABLE",
                    endpoint,
                    syntheticEnabled,
                    backendConfigured,
                    timestamp = DateTime.UtcNow
                });
            }
            return null;
        }

        /// <summary>
        /// Universal payment initiation endpoint.
        /// Called by the SA rail connector at: POST api/v1/payments/initiate
        /// Routes to the correct rail based on the request payload.
        /// </summary>
        [HttpPost("api/v1/payments/initiate")]
        [HttpPost("v1/payments/initiate")]
        public Task<IActionResult> InitiatePayment([FromBody] PaymentInitiateRequest request)
        {
            var gate = ProductionFailGate("api/v1/payments/initiate");
            if (gate is not null)
            {
                return Task.FromResult(gate);
            }
            try
            {
                _logger.LogInformation(
                    "[PaymentInitiate] KoreId={KoreId} UETR={Uetr} Amount={Amount} {Currency} Rail={Rail}",
                    request.KoreId, request.Uetr, request.Amount, request.Currency, request.Rail);

                var railReference = $"{(request.Rail ?? "PS").ToUpper()}-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
                var timestamp = DateTime.UtcNow;
                var resolvedRail = (request.Rail ?? "PAYSHAP").ToUpper();

                return Task.FromResult<IActionResult>(Ok(new
                {
                    success = true,
                    payment_id = railReference,
                    data = new
                    {
                        railReference,
                        koreId = request.KoreId,
                        uetr = request.Uetr,
                        status = "SUBMITTED",
                        rail = resolvedRail,
                        amount = request.Amount,
                        currency = request.Currency ?? "ZAR",
                        senderBic = request.SenderBic,
                        beneficiaryBic = request.BeneficiaryBic,
                        settlementTarget = resolvedRail == "PAYSHAP" ? "SUB_SECOND" : "T0",
                        idempotencyKey = request.IdempotencyKey,
                        submittedAt = timestamp.ToString("O")
                    },
                    service = "PaymentInitiate",
                    timestamp
                }));
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[PaymentInitiate] Failed for KoreId={KoreId}", request.KoreId);
                throw;
            }
        }
        /// <summary>
        /// Submit a PayShap instant payment to the PASA PayShap rail.
        /// Called by the orchestrator at: POST api/v1/payshap/submit
        /// </summary>
        [HttpPost("api/v1/payshap/submit")]
        public Task<IActionResult> SubmitPayShap([FromBody] RailSubmissionRequest request)
        {
            var gate = ProductionFailGate("api/v1/payshap/submit");
            if (gate is not null)
            {
                return Task.FromResult(gate);
            }
            try
            {
                _logger.LogInformation(
                    "[PayShap] Submit: KoreId={KoreId} UETR={Uetr} Amount={Amount} {Currency} Rail={Rail}",
                    request.KoreId, request.Uetr, request.Amount, request.Currency, request.Rail);

                var railReference = $"PS-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
                var timestamp = DateTime.UtcNow;

                return Task.FromResult<IActionResult>(Ok(new
                {
                    success = true,
                    data = new
                    {
                        railReference,
                        koreId = request.KoreId,
                        uetr = request.Uetr,
                        status = "SUBMITTED",
                        rail = "PayShap",
                        amount = request.Amount,
                        currency = request.Currency ?? "ZAR",
                        senderBic = request.SenderBic,
                        beneficiaryBic = request.Beneficiary?.SwiftBic ?? request.BeneficiaryBic,
                        proxyId = request.ProxyId,
                        proxyType = request.ProxyType ?? "MOBILE",
                        settlementTarget = "SUB_SECOND",
                        pacs008Id = request.Pacs008Id,
                        submittedAt = timestamp.ToString("O")
                    },
                    service = "PayShap",
                    timestamp
                }));
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[PayShap] Submit failed for KoreId={KoreId}", request.KoreId);
                throw;
            }
        }
        /// <summary>
        /// Submit an RTC (Real-Time Clearing) payment to the PASA RTC rail.
        /// Called by the orchestrator at: POST api/v1/rtc/submit
        /// </summary>
        [HttpPost("api/v1/rtc/submit")]
        public async Task<IActionResult> SubmitRtc([FromBody] RailSubmissionRequest request)
        {
            var gate = ProductionFailGate("api/v1/rtc/submit");
            if (gate is not null)
            {
                return gate;
            }
            try
            {
                _logger.LogInformation(
                    "[RTC] Submit: KoreId={KoreId} UETR={Uetr} Amount={Amount} {Currency} Rail={Rail}",
                    request.KoreId, request.Uetr, request.Amount, request.Currency, request.Rail);

                if (HasFnbRtcBackend())
                {
                    var beneficiaryAccount = request.Beneficiary?.AccountNumber ?? string.Empty;
                    var beneficiaryName = request.Beneficiary?.Name ?? string.Empty;
                    var fnbResult = await _fnbApi.SubmitRtcPaymentAsync(new FnbRtcPaymentRequest
                    {
                        InstructionId = request.Uetr,
                        SenderAccount = request.SenderAccount,
                        BeneficiaryAccount = beneficiaryAccount,
                        BeneficiaryName = beneficiaryName,
                        Amount = request.Amount,
                        Currency = request.Currency ?? "ZAR",
                        Reference = string.IsNullOrWhiteSpace(request.Reference) ? request.KoreId : request.Reference,
                        Uetr = request.Uetr,
                        KoreId = request.KoreId,
                        CorrelationId = HttpContext.TraceIdentifier
                    });

                    var timestamp = DateTime.UtcNow;
                    if (fnbResult.Success)
                    {
                        return Ok(new
                        {
                            success = true,
                            data = new
                            {
                                railReference = fnbResult.InstructionId ?? request.Uetr,
                                koreId = request.KoreId,
                                uetr = request.Uetr,
                                status = fnbResult.Status ?? "SUBMITTED",
                                rail = "RTC",
                                channel = fnbResult.Channel,
                                amount = request.Amount,
                                currency = request.Currency ?? "ZAR",
                                fnb = fnbResult.Raw,
                                submittedAt = timestamp.ToString("O")
                            },
                            service = "FNB_RTC",
                            timestamp
                        });
                    }

                    return StatusCode(
                        fnbResult.HttpStatus is >= 400 and < 600 ? fnbResult.HttpStatus : 502,
                        new
                        {
                            success = false,
                            error = fnbResult.Error,
                            channel = fnbResult.Channel,
                            koreId = request.KoreId,
                            uetr = request.Uetr,
                            timestamp
                        });
                }

                var railReference = $"RTC-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
                var fallbackTimestamp = DateTime.UtcNow;

                return Ok(new
                {
                    success = true,
                    data = new
                    {
                        railReference,
                        koreId = request.KoreId,
                        uetr = request.Uetr,
                        status = "SUBMITTED",
                        rail = "RTC",
                        amount = request.Amount,
                        currency = request.Currency ?? "ZAR",
                        senderBic = request.SenderBic,
                        beneficiaryBic = request.Beneficiary?.SwiftBic ?? request.BeneficiaryBic,
                        clearingType = "REAL_TIME",
                        maxAmount = 5000000m,
                        pacs008Id = request.Pacs008Id,
                        submittedAt = fallbackTimestamp.ToString("O")
                    },
                    service = "RTC",
                    timestamp = fallbackTimestamp
                });
            }
            catch (InvalidOperationException ex) when (ex.Message.Contains("OAuth", StringComparison.OrdinalIgnoreCase))
            {
                return StatusCode(502, new { success = false, error = ex.Message, timestamp = DateTime.UtcNow });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[RTC] Submit failed for KoreId={KoreId}", request.KoreId);
                throw;
            }
        }
        /// <summary>
        /// Pay Shap Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("api/v1/payshap/health")]
        [AllowAnonymous]
        public IActionResult PayShapHealth() => KoreNet.API.Helpers.LiveHealthResponses.Health(this);
        /// <summary>
        /// Rtc Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("api/v1/rtc/health")]
        [AllowAnonymous]
        public IActionResult RtcHealth() => KoreNet.API.Helpers.LiveHealthResponses.Health(this);
        /// <summary>
        /// Pay Shap Readiness.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("api/v1/payshap/readiness")]
        [AllowAnonymous]
        public IActionResult PayShapReadiness() => KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
        /// <summary>
        /// Rtc Readiness.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("api/v1/rtc/readiness")]
        [AllowAnonymous]
        public IActionResult RtcReadiness() => KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
    }

    /// <summary>
    /// Shared request model for rail submission endpoints (PayShap, RTC, EFT, SAMOS).
    /// </summary>
    public class RailSubmissionRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string MessageId { get; set; } = string.Empty;
        public string Pacs008Id { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string SenderBic { get; set; } = string.Empty;
        public string SenderAccount { get; set; } = string.Empty;
        public string SenderName { get; set; } = string.Empty;
        public string BeneficiaryBic { get; set; } = string.Empty;
        public RailBeneficiary? Beneficiary { get; set; }
        public string Rail { get; set; } = string.Empty;
        public string CallbackUrl { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
        public string? ProxyId { get; set; }
        public string? ProxyType { get; set; }
        public bool Godmode { get; set; }
        public bool SovereignOverride { get; set; }
        public bool SuperadminOverride { get; set; }
    }

    public class RailBeneficiary
    {
        public string Name { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string SwiftBic { get; set; } = string.Empty;
        public string BranchCode { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string? Proxy { get; set; }
        public string? ProxyType { get; set; }
    }

    /// <summary>
    /// Universal payment initiation request model.
    /// Used by the SA rail connector (sa_rail_connector.py) for all rail types.
    /// Maps the Python snake_case payload to C# PascalCase properties.
    /// </summary>
    public class PaymentInitiateRequest
    {
        [System.Text.Json.Serialization.JsonPropertyName("idempotency_key")]
        public string? IdempotencyKey { get; set; }

        [System.Text.Json.Serialization.JsonPropertyName("rail")]
        public string? Rail { get; set; }

        [System.Text.Json.Serialization.JsonPropertyName("pacs008")]
        public object? Pacs008 { get; set; }

        [System.Text.Json.Serialization.JsonPropertyName("kore_id")]
        public string KoreId { get; set; } = string.Empty;

        [System.Text.Json.Serialization.JsonPropertyName("uetr")]
        public string Uetr { get; set; } = string.Empty;

        [System.Text.Json.Serialization.JsonPropertyName("sender_bic")]
        public string SenderBic { get; set; } = string.Empty;

        [System.Text.Json.Serialization.JsonPropertyName("beneficiary_bic")]
        public string BeneficiaryBic { get; set; } = string.Empty;

        [System.Text.Json.Serialization.JsonPropertyName("amount")]
        public decimal Amount { get; set; }

        [System.Text.Json.Serialization.JsonPropertyName("currency")]
        public string? Currency { get; set; } = "ZAR";
    }
}
=======
﻿using KoreNet.API.Models;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Hosting;
using System;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// PayShap, RTC, and universal rail submission endpoints.
    /// These endpoints are called by the GODMODE orchestrator and SA rail connector
    /// for payment rail submission.
    /// Routes: api/v1/payshap/*, api/v1/rtc/*, api/v1/payments/initiate
    /// </summary>
    [ApiController]
    [Authorize]
    public class PayShapSubmissionController : ControllerBase
    {
        private readonly ILogger<PayShapSubmissionController> _logger;
        private readonly IConfiguration _configuration;
        private readonly IHostEnvironment _environment;
        private readonly IFnbApiService _fnbApi;
        private readonly IPayShapApiConnector _payShapConnector;

        public PayShapSubmissionController(
            ILogger<PayShapSubmissionController> logger,
            IConfiguration configuration,
            IHostEnvironment environment,
            IFnbApiService fnbApi,
            IPayShapApiConnector payShapConnector)
        {
            _logger = logger;
            _configuration = configuration;
            _environment = environment;
            _fnbApi = fnbApi;
            _payShapConnector = payShapConnector;
        }

        private bool HasFnbRtcBackend()
        {
            var rtcLive = _configuration.GetValue<bool?>("FnbApi:RtcLive") ?? false;
            if (!rtcLive)
            {
                return false;
            }

            return !string.IsNullOrWhiteSpace(FnbApiCredentialResolver.ResolveClientId(_configuration))
                && !string.IsNullOrWhiteSpace(FnbApiCredentialResolver.ResolveClientSecret(_configuration));
        }

        private bool HasRailBackendConfiguration()
        {
            var configured = !string.IsNullOrWhiteSpace(_configuration["PayShap:BankservAfricaUrl"])
                || !string.IsNullOrWhiteSpace(_configuration["PayShap:ApiBaseUrl"])
                || !string.IsNullOrWhiteSpace(_configuration["BankConnector:BaseUrl"])
                || !string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable("PAYSHAP_BANKSERVAFRICA_URL"))
                || !string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable("PAYSHAP_API_BASE_URL"))
                || !string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable("FNB_API_BASE"))
                || HasFnbRtcBackend();
            return configured;
        }

        private bool IsSyntheticEnabledInProduction()
        {
            var fromSection = _configuration.GetValue<bool?>("Pasa:SyntheticEnabled");
            if (fromSection.HasValue)
            {
                return fromSection.Value;
            }
            var fromFlag = _configuration.GetValue<bool?>("PASA_SYNTHETIC_ENABLED");
            return fromFlag ?? false;
        }

        private IActionResult? ProductionFailGate(string endpoint)
        {
            if (!_environment.IsProduction())
            {
                return null;
            }
            var syntheticEnabled = IsSyntheticEnabledInProduction();
            var backendConfigured = HasRailBackendConfiguration();
            if (!backendConfigured || syntheticEnabled)
            {
                return StatusCode(503, new
                {
                    success = false,
                    failGate = "PAYSHAP_PRODUCTION_BACKEND_UNAVAILABLE",
                    endpoint,
                    syntheticEnabled,
                    backendConfigured,
                    timestamp = DateTime.UtcNow
                });
            }
            return null;
        }

        /// <summary>
        /// Universal payment initiation endpoint.
        /// Called by the SA rail connector at: POST api/v1/payments/initiate
        /// Routes to the correct rail based on the request payload.
        /// </summary>
        [HttpPost("api/v1/payments/initiate")]
                public async Task<IActionResult> InitiatePayment([FromBody] PaymentInitiateRequest request, CancellationToken ct = default)
        {
            var gate = ProductionFailGate("api/v1/payments/initiate");
            if (gate is not null)
            {
                return gate;
            }
            try
            {
                _logger.LogInformation(
                    "[PaymentInitiate] KoreId={KoreId} UETR={Uetr} Amount={Amount} {Currency} Rail={Rail}",
                    request.KoreId, request.Uetr, request.Amount, request.Currency, request.Rail);

                var resolvedRail = (request.Rail ?? "PAYSHAP").ToUpperInvariant();
                var timestamp = DateTime.UtcNow;

                if (resolvedRail is "PAYSHAP" or "PS")
                {
                    var result = await _payShapConnector.SubmitCreditTransferAsync(new PayShapPaymentRequest
                    {
                        SenderBic = request.SenderBic ?? string.Empty,
                        ReceiverBic = request.BeneficiaryBic ?? string.Empty,
                        Amount = request.Amount,
                        Reference = request.KoreId
                    }, ct);

                    return Ok(new
                    {
                        success = true,
                        payment_id = result.TxnId,
                        data = new
                        {
                            railReference = result.TxnId,
                            koreId = request.KoreId,
                            uetr = string.IsNullOrWhiteSpace(request.Uetr) ? result.Uetr : request.Uetr,
                            status = result.Status,
                            rail = resolvedRail,
                            amount = request.Amount,
                            currency = request.Currency ?? "ZAR",
                            senderBic = request.SenderBic,
                            beneficiaryBic = request.BeneficiaryBic,
                            settlementTarget = "SUB_SECOND",
                            idempotencyKey = request.IdempotencyKey,
                            submittedAt = timestamp.ToString("O")
                        },
                        service = "PaymentInitiate",
                        timestamp
                    });
                }

                return StatusCode(503, new
                {
                    success = false,
                    failGate = "LIVE_RAIL_ROUTING_REQUIRED",
                    rail = resolvedRail,
                    koreId = request.KoreId,
                    timestamp
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[PaymentInitiate] Failed for KoreId={KoreId}", request.KoreId);
                throw;
            }
        }
        /// <summary>
        /// Submit a PayShap instant payment to the PASA PayShap rail.
        /// Called by the orchestrator at: POST api/v1/payshap/submit
        /// </summary>
        [HttpPost("api/v1/payshap/submit")]
        public async Task<IActionResult> SubmitPayShap([FromBody] RailSubmissionRequest request, CancellationToken ct = default)
        {
            var gate = ProductionFailGate("api/v1/payshap/submit");
            if (gate is not null)
            {
                return gate;
            }
            try
            {
                _logger.LogInformation(
                    "[PayShap] Submit: KoreId={KoreId} UETR={Uetr} Amount={Amount} {Currency} Rail={Rail}",
                    request.KoreId, request.Uetr, request.Amount, request.Currency, request.Rail);

                var result = await _payShapConnector.SubmitCreditTransferAsync(new PayShapPaymentRequest
                {
                    SenderBic = request.SenderBic,
                    SenderAccount = request.SenderAccount,
                    SenderProxy = request.ProxyId,
                    ReceiverBic = request.Beneficiary?.SwiftBic ?? request.BeneficiaryBic,
                    ReceiverAccount = request.Beneficiary?.AccountNumber ?? string.Empty,
                    ReceiverProxy = request.Beneficiary?.Proxy ?? request.ProxyId,
                    Amount = request.Amount,
                    Reference = string.IsNullOrWhiteSpace(request.Reference) ? request.KoreId : request.Reference
                }, ct);

                var timestamp = DateTime.UtcNow;
                return Ok(new
                {
                    success = true,
                    data = new
                    {
                        railReference = result.TxnId,
                        koreId = request.KoreId,
                        uetr = string.IsNullOrWhiteSpace(request.Uetr) ? result.Uetr : request.Uetr,
                        status = result.Status,
                        rail = "PayShap",
                        amount = request.Amount,
                        currency = request.Currency ?? "ZAR",
                        senderBic = request.SenderBic,
                        beneficiaryBic = request.Beneficiary?.SwiftBic ?? request.BeneficiaryBic,
                        proxyId = request.ProxyId,
                        proxyType = request.ProxyType ?? "MOBILE",
                        settlementTarget = "SUB_SECOND",
                        pacs008Id = request.Pacs008Id,
                        submittedAt = timestamp.ToString("O")
                    },
                    service = "PayShap",
                    timestamp
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[PayShap] Submit failed for KoreId={KoreId}", request.KoreId);
                throw;
            }
        }
        /// <summary>
        /// Submit an RTC (Real-Time Clearing) payment to the PASA RTC rail.
        /// Called by the orchestrator at: POST api/v1/rtc/submit
        /// </summary>
        [HttpPost("api/v1/rtc/submit")]
        public async Task<IActionResult> SubmitRtc([FromBody] RailSubmissionRequest request)
        {
            var gate = ProductionFailGate("api/v1/rtc/submit");
            if (gate is not null)
            {
                return gate;
            }
            try
            {
                _logger.LogInformation(
                    "[RTC] Submit: KoreId={KoreId} UETR={Uetr} Amount={Amount} {Currency} Rail={Rail}",
                    request.KoreId, request.Uetr, request.Amount, request.Currency, request.Rail);

                if (HasFnbRtcBackend())
                {
                    var beneficiaryAccount = request.Beneficiary?.AccountNumber ?? string.Empty;
                    var beneficiaryName = request.Beneficiary?.Name ?? string.Empty;
                    var fnbResult = await _fnbApi.SubmitRtcPaymentAsync(new FnbRtcPaymentRequest
                    {
                        InstructionId = request.Uetr,
                        SenderAccount = request.SenderAccount,
                        BeneficiaryAccount = beneficiaryAccount,
                        BeneficiaryName = beneficiaryName,
                        Amount = request.Amount,
                        Currency = request.Currency ?? "ZAR",
                        Reference = string.IsNullOrWhiteSpace(request.Reference) ? request.KoreId : request.Reference,
                        Uetr = request.Uetr,
                        KoreId = request.KoreId,
                        CorrelationId = HttpContext.TraceIdentifier
                    });

                    var timestamp = DateTime.UtcNow;
                    if (fnbResult.Success)
                    {
                        return Ok(new
                        {
                            success = true,
                            data = new
                            {
                                railReference = fnbResult.InstructionId ?? request.Uetr,
                                koreId = request.KoreId,
                                uetr = request.Uetr,
                                status = fnbResult.Status ?? "SUBMITTED",
                                rail = "RTC",
                                channel = fnbResult.Channel,
                                amount = request.Amount,
                                currency = request.Currency ?? "ZAR",
                                fnb = fnbResult.Raw,
                                submittedAt = timestamp.ToString("O")
                            },
                            service = "FNB_RTC",
                            timestamp
                        });
                    }

                    return StatusCode(
                        fnbResult.HttpStatus is >= 400 and < 600 ? fnbResult.HttpStatus : 502,
                        new
                        {
                            success = false,
                            error = fnbResult.Error,
                            channel = fnbResult.Channel,
                            koreId = request.KoreId,
                            uetr = request.Uetr,
                            timestamp
                        });
                }

                var railReference = $"RTC-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
                var fallbackTimestamp = DateTime.UtcNow;

                return Ok(new
                {
                    success = true,
                    data = new
                    {
                        railReference,
                        koreId = request.KoreId,
                        uetr = request.Uetr,
                        status = "SUBMITTED",
                        rail = "RTC",
                        amount = request.Amount,
                        currency = request.Currency ?? "ZAR",
                        senderBic = request.SenderBic,
                        beneficiaryBic = request.Beneficiary?.SwiftBic ?? request.BeneficiaryBic,
                        clearingType = "REAL_TIME",
                        maxAmount = 5000000m,
                        pacs008Id = request.Pacs008Id,
                        submittedAt = fallbackTimestamp.ToString("O")
                    },
                    service = "RTC",
                    timestamp = fallbackTimestamp
                });
            }
            catch (InvalidOperationException ex) when (ex.Message.Contains("OAuth", StringComparison.OrdinalIgnoreCase))
            {
                return StatusCode(502, new { success = false, error = ex.Message, timestamp = DateTime.UtcNow });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[RTC] Submit failed for KoreId={KoreId}", request.KoreId);
                throw;
            }
        }
        /// <summary>
        /// Pay Shap Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("api/v1/payshap/health")]
        [AllowAnonymous]
        public IActionResult PayShapHealth() => KoreNet.API.Helpers.LiveHealthResponses.Health(this);
        /// <summary>
        /// Rtc Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("api/v1/rtc/health")]
        [AllowAnonymous]
        public IActionResult RtcHealth() => KoreNet.API.Helpers.LiveHealthResponses.Health(this);
        /// <summary>
        /// Pay Shap Readiness.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("api/v1/payshap/readiness")]
        [AllowAnonymous]
        public IActionResult PayShapReadiness() => KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
        /// <summary>
        /// Rtc Readiness.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("api/v1/rtc/readiness")]
        [AllowAnonymous]
        public IActionResult RtcReadiness() => KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
    }

    /// <summary>
    /// Shared request model for rail submission endpoints (PayShap, RTC, EFT, SAMOS).
    /// </summary>
    public class RailSubmissionRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string MessageId { get; set; } = string.Empty;
        public string Pacs008Id { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string SenderBic { get; set; } = string.Empty;
        public string SenderAccount { get; set; } = string.Empty;
        public string SenderName { get; set; } = string.Empty;
        public string BeneficiaryBic { get; set; } = string.Empty;
        public RailBeneficiary? Beneficiary { get; set; }
        public string Rail { get; set; } = string.Empty;
        public string CallbackUrl { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
        public string? ProxyId { get; set; }
        public string? ProxyType { get; set; }
        public bool Godmode { get; set; }
        public bool SovereignOverride { get; set; }
        public bool SuperadminOverride { get; set; }
    }

    public class RailBeneficiary
    {
        public string Name { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string SwiftBic { get; set; } = string.Empty;
        public string BranchCode { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string? Proxy { get; set; }
        public string? ProxyType { get; set; }
    }

    /// <summary>
    /// Universal payment initiation request model.
    /// Used by the SA rail connector (sa_rail_connector.py) for all rail types.
    /// Maps the Python snake_case payload to C# PascalCase properties.
    /// </summary>
    public class PaymentInitiateRequest
    {
        [System.Text.Json.Serialization.JsonPropertyName("idempotency_key")]
        public string? IdempotencyKey { get; set; }

        [System.Text.Json.Serialization.JsonPropertyName("rail")]
        public string? Rail { get; set; }

        [System.Text.Json.Serialization.JsonPropertyName("pacs008")]
        public object? Pacs008 { get; set; }

        [System.Text.Json.Serialization.JsonPropertyName("kore_id")]
        public string KoreId { get; set; } = string.Empty;

        [System.Text.Json.Serialization.JsonPropertyName("uetr")]
        public string Uetr { get; set; } = string.Empty;

        [System.Text.Json.Serialization.JsonPropertyName("sender_bic")]
        public string SenderBic { get; set; } = string.Empty;

        [System.Text.Json.Serialization.JsonPropertyName("beneficiary_bic")]
        public string BeneficiaryBic { get; set; } = string.Empty;

        [System.Text.Json.Serialization.JsonPropertyName("amount")]
        public decimal Amount { get; set; }

        [System.Text.Json.Serialization.JsonPropertyName("currency")]
        public string? Currency { get; set; } = "ZAR";
    }
}
>>>>>>> origin/main
