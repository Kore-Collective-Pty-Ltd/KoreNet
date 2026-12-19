extern alias AtomicSettlementRef;

using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using global::Common.Fabric.Messaging;
using KoreNet.API.Models;
using KoreNet.Treasury.SA.Application.Services;
using KoreNet.Treasury.SA.Core.Entities;
using KoreNet.Treasury.SA.Core.Enums;
using CanonicalAtomicSettlementService = AtomicSettlementRef::AtomicSettlement.Module.Services.IAtomicSettlementService;
using CanonicalAtomicSettlementRequest = AtomicSettlementRef::AtomicSettlement.Module.Services.AtomicSettlementRequest;
using CanonicalSettlementLeg = AtomicSettlementRef::AtomicSettlement.Module.Services.SettlementLeg;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface IAtomicSettlementService
    {
        Task<AtomicSettlementResult> ExecuteFedNowSettlementAsync(FedNowSettlementRequest request);
        Task<AtomicSettlementResult> ExecuteRippleNetSettlementAsync(RippleNetSettlementRequest request);
        Task<AtomicSettlementResult> ExecuteCBDCRailsSettlementAsync(CBDCSettlementRequest request);
        Task<AtomicSettlementResult> ExecuteAtomicSettlementAsync(AtomicSettlementExecutionRequest request, CancellationToken ct = default);
        Task<AtomicSettlementResult> ExecuteAtomicSettlementAsync(string settlementId, decimal obligeeAmount, decimal lenderAmount);
        Task<InfinityFundSettlementResult> ExecuteInfinityFundSettlementAsync(InfinityFundSettlementRequest request, CancellationToken ct = default);
        Task<PrePaymentTestResult> ExecutePrePaymentTestAsync(PrePaymentTestRequest request, CancellationToken ct = default);
        Task<BatchAtomicSettlementResult> ExecuteBatchSettlementAsync(BatchAtomicSettlementRequest request, CancellationToken ct = default);
        Task<PaymentRemediationResult> RemediateExistingPaymentsAsync(PaymentRemediationRequest request, CancellationToken ct = default);
    }

    public class AtomicSettlementService : IAtomicSettlementService
    {
        private readonly ILogger<AtomicSettlementService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly InfinityFundTreasuryService _infinityFundTreasury;
        private readonly IMessageBus _messageBus;
        private readonly IKoreIdService _koreIdService;
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly IConfiguration _configuration;
        private readonly CanonicalAtomicSettlementService _canonicalAtomicSettlementService;
        private readonly IGlAccountResolutionService _glAccountResolution;

        /// <summary>
        /// Currency-to-bank mappings for resolving the nearest active operational treasury account.
        /// </summary>
        private static readonly Dictionary<string, string[]> CurrencyBankMappings = new()
        {
            ["EUR"] = new[] { "ABN_AMRO", "ING" },
            ["USD"] = new[] { "WELLS_FARGO" },
            ["ZAR"] = new[] { "STANDARD_BANK", "CAPITEC_BIZ_OPS" },
            ["USDT"] = new[] { "WISE" },
            ["USDC"] = new[] { "WISE" },
            ["BTC"] = new[] { "WISE" },
            ["ETH"] = new[] { "WISE" },
            ["BNB"] = new[] { "WISE" },
            ["SOL"] = new[] { "WISE" },
            ["MULTI"] = new[] { "WISE" }
        };

        /// <summary>
        /// Default PASA rail per currency for South African settlement.
        /// </summary>
        private static readonly Dictionary<string, PasaRailType> CurrencyRailMappings = new()
        {
            ["EUR"] = PasaRailType.Samos,
            ["USD"] = PasaRailType.Samos,
            ["ZAR"] = PasaRailType.Rtc,
            ["USDT"] = PasaRailType.Samos,
            ["USDC"] = PasaRailType.Samos,
            ["BTC"] = PasaRailType.Samos,
            ["ETH"] = PasaRailType.Samos,
            ["BNB"] = PasaRailType.Samos,
            ["SOL"] = PasaRailType.Samos,
            ["MULTI"] = PasaRailType.Samos
        };

        public AtomicSettlementService(
            ILogger<AtomicSettlementService> logger,
            IAuditTrail auditTrail,
            InfinityFundTreasuryService infinityFundTreasury,
            IMessageBus messageBus,
            IKoreIdService koreIdService,
            IHttpClientFactory httpClientFactory,
            IConfiguration configuration,
            CanonicalAtomicSettlementService canonicalAtomicSettlementService,
            IGlAccountResolutionService glAccountResolution)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _infinityFundTreasury = infinityFundTreasury;
            _messageBus = messageBus;
            _koreIdService = koreIdService;
            _httpClientFactory = httpClientFactory;
            _configuration = configuration;
            _canonicalAtomicSettlementService = canonicalAtomicSettlementService;
            _glAccountResolution = glAccountResolution;
        }

        // ── Rail-Specific Settlement (FedNow, RippleNet, CBDC) ──

        public async Task<AtomicSettlementResult> ExecuteFedNowSettlementAsync(FedNowSettlementRequest request)
        {
            var transactionId = $"TX-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);

            await _auditTrail.LogAsync("FedNowSettlementInitiated", new
            {
                transactionId,
                koreId,
                settlementId = request.SettlementId,
                amount = request.Amount,
                fromAccount = request.FromAccount,
                toAccount = request.ToAccount,
                currency = request.Currency,
                authority = "SUPERADMIN_APEX_SOVEREIGN_GODMODE"
            });

            _logger.LogInformation("Executing FedNow settlement {SettlementId} TX {TransactionId} KoreId {KoreId}",
                request.SettlementId, transactionId, koreId);

            var fedNowEndpoint = Environment.GetEnvironmentVariable("FEDNOW_API_ENDPOINT")
                ?? "https://api.fednow.federalreserve.gov/v1";

            var client = _httpClientFactory.CreateClient("FedNow");
            var payload = new
            {
                settlementId = request.SettlementId,
                transactionId,
                koreId,
                amount = request.Amount,
                currency = request.Currency,
                debitAccount = request.FromAccount,
                creditAccount = request.ToAccount,
                priority = "IMMEDIATE",
                clearingSystem = "FEDNOW"
            };

            try
            {
                var response = await client.PostAsync(
                    $"{fedNowEndpoint}/settlements",
                    new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json"));

                var responseBody = await response.Content.ReadAsStringAsync();

                await _auditTrail.LogAsync("FedNowSettlementResponse", new
                {
                    transactionId,
                    koreId,
                    statusCode = (int)response.StatusCode,
                    success = response.IsSuccessStatusCode
                });

                return new AtomicSettlementResult
                {
                    Success = response.IsSuccessStatusCode,
                    TransactionId = transactionId,
                    Status = response.IsSuccessStatusCode ? "SUBMITTED_TO_FEDNOW" : "FEDNOW_REJECTED",
                    TotalAmount = request.Amount,
                    ErrorMessage = response.IsSuccessStatusCode ? string.Empty : responseBody
                };
            }
            catch (HttpRequestException ex)
            {
                _logger.LogError(ex, "FedNow API call failed for settlement {SettlementId}", request.SettlementId);
                await _auditTrail.LogAsync("FedNowSettlementFailed", new { transactionId, koreId, error = ex.Message });

                return new AtomicSettlementResult
                {
                    Success = false,
                    TransactionId = transactionId,
                    Status = "FEDNOW_CONNECTION_FAILED",
                    TotalAmount = request.Amount,
                    ErrorMessage = $"FedNow API unreachable: {ex.Message}"
                };
            }
        }

        public async Task<AtomicSettlementResult> ExecuteRippleNetSettlementAsync(RippleNetSettlementRequest request)
        {
            var transactionId = $"TX-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);

            await _auditTrail.LogAsync("RippleNetSettlementInitiated", new
            {
                transactionId,
                koreId,
                settlementId = request.SettlementId,
                amount = request.Amount,
                sourceCurrency = request.SourceCurrency,
                targetCurrency = request.TargetCurrency,
                corridorId = request.CorridorId,
                authority = "SUPERADMIN_APEX_SOVEREIGN_GODMODE"
            });

            _logger.LogInformation("Executing RippleNet settlement {SettlementId} TX {TransactionId} KoreId {KoreId}",
                request.SettlementId, transactionId, koreId);

            var rippleEndpoint = Environment.GetEnvironmentVariable("RIPPLENET_API_ENDPOINT")
                ?? "https://api.ripple.com/v1";

            var client = _httpClientFactory.CreateClient("RippleNet");
            var payload = new
            {
                settlementId = request.SettlementId,
                transactionId,
                koreId,
                amount = request.Amount,
                sourceCurrency = request.SourceCurrency,
                targetCurrency = request.TargetCurrency,
                corridorId = request.CorridorId,
                odlEnabled = true
            };

            try
            {
                var response = await client.PostAsync(
                    $"{rippleEndpoint}/settlements",
                    new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json"));

                var responseBody = await response.Content.ReadAsStringAsync();

                await _auditTrail.LogAsync("RippleNetSettlementResponse", new
                {
                    transactionId,
                    koreId,
                    statusCode = (int)response.StatusCode,
                    success = response.IsSuccessStatusCode
                });

                return new AtomicSettlementResult
                {
                    Success = response.IsSuccessStatusCode,
                    TransactionId = transactionId,
                    Status = response.IsSuccessStatusCode ? "SUBMITTED_TO_RIPPLENET" : "RIPPLENET_REJECTED",
                    TotalAmount = request.Amount,
                    ErrorMessage = response.IsSuccessStatusCode ? string.Empty : responseBody
                };
            }
            catch (HttpRequestException ex)
            {
                _logger.LogError(ex, "RippleNet API call failed for settlement {SettlementId}", request.SettlementId);
                await _auditTrail.LogAsync("RippleNetSettlementFailed", new { transactionId, koreId, error = ex.Message });

                return new AtomicSettlementResult
                {
                    Success = false,
                    TransactionId = transactionId,
                    Status = "RIPPLENET_CONNECTION_FAILED",
                    TotalAmount = request.Amount,
                    ErrorMessage = $"RippleNet API unreachable: {ex.Message}"
                };
            }
        }

        public async Task<AtomicSettlementResult> ExecuteCBDCRailsSettlementAsync(CBDCSettlementRequest request)
        {
            var transactionId = $"TX-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);

            await _auditTrail.LogAsync("CBDCRailsSettlementInitiated", new
            {
                transactionId,
                koreId,
                settlementId = request.SettlementId,
                amount = request.Amount,
                cbdcType = request.CBDCType,
                fromWallet = request.FromWallet,
                toWallet = request.ToWallet,
                authority = "SUPERADMIN_APEX_SOVEREIGN_GODMODE"
            });

            _logger.LogInformation("Executing CBDC Rails settlement {SettlementId} TX {TransactionId} KoreId {KoreId}",
                request.SettlementId, transactionId, koreId);

            var cbdcEndpoint = Environment.GetEnvironmentVariable("CBDC_API_ENDPOINT")
                ?? "https://api.cbdc.centralbank.gov/v1";

            var client = _httpClientFactory.CreateClient("CBDC");
            var payload = new
            {
                settlementId = request.SettlementId,
                transactionId,
                koreId,
                amount = request.Amount,
                cbdcType = request.CBDCType,
                fromWallet = request.FromWallet,
                toWallet = request.ToWallet,
                clearingSystem = "CBDC"
            };

            try
            {
                var response = await client.PostAsync(
                    $"{cbdcEndpoint}/settlements",
                    new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json"));

                var responseBody = await response.Content.ReadAsStringAsync();

                await _auditTrail.LogAsync("CBDCSettlementResponse", new
                {
                    transactionId,
                    koreId,
                    statusCode = (int)response.StatusCode,
                    success = response.IsSuccessStatusCode
                });

                return new AtomicSettlementResult
                {
                    Success = response.IsSuccessStatusCode,
                    TransactionId = transactionId,
                    Status = response.IsSuccessStatusCode ? "SUBMITTED_TO_CBDC" : "CBDC_REJECTED",
                    TotalAmount = request.Amount,
                    ErrorMessage = response.IsSuccessStatusCode ? string.Empty : responseBody
                };
            }
            catch (HttpRequestException ex)
            {
                _logger.LogError(ex, "CBDC API call failed for settlement {SettlementId}", request.SettlementId);
                await _auditTrail.LogAsync("CBDCSettlementFailed", new { transactionId, koreId, error = ex.Message });

                return new AtomicSettlementResult
                {
                    Success = false,
                    TransactionId = transactionId,
                    Status = "CBDC_CONNECTION_FAILED",
                    TotalAmount = request.Amount,
                    ErrorMessage = $"CBDC API unreachable: {ex.Message}"
                };
            }
        }

        public Task<AtomicSettlementResult> ExecuteAtomicSettlementAsync(string settlementId, decimal obligeeAmount, decimal lenderAmount)
        {
            return ExecuteAtomicSettlementAsync(new AtomicSettlementExecutionRequest
            {
                SettlementId = settlementId,
                ObligeeAmount = obligeeAmount,
                LenderAmount = lenderAmount
            });
        }

        public async Task<AtomicSettlementResult> ExecuteAtomicSettlementAsync(AtomicSettlementExecutionRequest request, CancellationToken ct = default)
        {
            var transactionId = $"TX-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
            var totalAmount = request.ObligeeAmount + request.LenderAmount;

            await _auditTrail.LogAsync("AtomicSettlementExecution", new
            {
                transactionId,
                koreId,
                settlementId = request.SettlementId,
                obligeeAmount = request.ObligeeAmount,
                lenderAmount = request.LenderAmount,
                totalAmount,
                authority = "SUPERADMIN_APEX_SOVEREIGN_GODMODE"
            });

            _logger.LogInformation(
                "Executing atomic settlement {SettlementId} - Total: {TotalAmount}, Obligee: {ObligeeAmount}, Lender: {LenderAmount}",
                request.SettlementId, totalAmount, request.ObligeeAmount, request.LenderAmount);

            try
            {
                var canonicalRequest = BuildCanonicalSettlementRequest(request);
                var canonicalResult = await _canonicalAtomicSettlementService.InitiateAtomicSettlementAsync(
                    canonicalRequest,
                    ct);

                if (!canonicalResult.Success)
                {
                    await _auditTrail.LogAsync("AtomicSettlementFinalizationSkipped", new
                    {
                        transactionId,
                        koreId,
                        canonicalOperationId = canonicalResult.OperationId,
                        canonicalStatus = canonicalResult.Status,
                        reason = "Canonical initiation was not successful"
                    });

                    return new AtomicSettlementResult
                    {
                        Success = false,
                        TransactionId = canonicalResult.OperationId,
                        Status = canonicalResult.Status,
                        TotalAmount = totalAmount,
                        ObligeeAmount = request.ObligeeAmount,
                        LenderAmount = request.LenderAmount,
                        ErrorMessage = canonicalResult.ErrorMessage ?? string.Empty
                    };
                }

                var finalizeSignature = ResolveAtomicSettlementLickSignature(request, canonicalRequest);
                var finalizationResult = await _canonicalAtomicSettlementService.FinalizeSettlementAsync(
                    canonicalResult.OperationId,
                    finalizeSignature,
                    ct);

                await _auditTrail.LogAsync("AtomicSettlementResponse", new
                {
                    transactionId,
                    koreId,
                    canonicalOperationId = canonicalResult.OperationId,
                    canonicalStatus = canonicalResult.Status,
                    finalizationStatus = finalizationResult.Status,
                    success = finalizationResult.Success
                });

                return new AtomicSettlementResult
                {
                    Success = finalizationResult.Success,
                    TransactionId = finalizationResult.OperationId,
                    Status = finalizationResult.Status,
                    TotalAmount = totalAmount,
                    ObligeeAmount = request.ObligeeAmount,
                    LenderAmount = request.LenderAmount,
                    ErrorMessage = finalizationResult.ErrorMessage ?? string.Empty
                };
            }
            catch (HttpRequestException ex)
            {
                _logger.LogError(ex, "Canonical atomic settlement call failed for {SettlementId}", request.SettlementId);
                await _auditTrail.LogAsync("AtomicSettlementFailed", new { transactionId, koreId, error = ex.Message });

                return new AtomicSettlementResult
                {
                    Success = false,
                    TransactionId = transactionId,
                    Status = "ATOMIC_SETTLEMENT_CONNECTION_FAILED",
                    TotalAmount = totalAmount,
                    ObligeeAmount = request.ObligeeAmount,
                    LenderAmount = request.LenderAmount,
                    ErrorMessage = $"Canonical atomic settlement service unreachable: {ex.Message}"
                };
            }
        }

        private CanonicalAtomicSettlementRequest BuildCanonicalSettlementRequest(AtomicSettlementExecutionRequest request)
        {
            var sourceChain = request.SourceChain
                ?? _configuration["AtomicSettlement:SourceChain"]
                ?? Environment.GetEnvironmentVariable("ATOMIC_SETTLEMENT_SOURCE_CHAIN")
                ?? "KoreTreasury";
            var destinationChain = request.DestinationChain
                ?? _configuration["AtomicSettlement:DestinationChain"]
                ?? Environment.GetEnvironmentVariable("ATOMIC_SETTLEMENT_DESTINATION_CHAIN")
                ?? "KoreSettlement";
            var sourceAddress = request.SourceAddress ?? $"treasury://{request.SettlementId}/source";
            var obligeeAddress = request.ObligeeAddress ?? $"beneficiary://{request.SettlementId}/obligee";
            var lenderAddress = request.LenderAddress ?? $"beneficiary://{request.SettlementId}/lender";
            var currency = request.Currency
                ?? _configuration["AtomicSettlement:Currency"]
                ?? Environment.GetEnvironmentVariable("ATOMIC_SETTLEMENT_CURRENCY")
                ?? "USD";

            var legs = new List<CanonicalSettlementLeg>
            {
                new(sourceAddress, obligeeAddress, request.ObligeeAmount, currency, destinationChain),
                new(sourceAddress, lenderAddress, request.LenderAmount, currency, destinationChain)
            };

            return new CanonicalAtomicSettlementRequest(
                sourceChain,
                destinationChain,
                legs,
                request.LickSignature ?? ComputeInternalLickSignature(request.SettlementId, request.ObligeeAmount, request.LenderAmount, currency));
        }

        private string ResolveAtomicSettlementLickSignature(
            AtomicSettlementExecutionRequest request,
            CanonicalAtomicSettlementRequest canonicalRequest)
        {
            return request.LickSignature ?? canonicalRequest.LickSignature;
        }

        private string ComputeInternalLickSignature(string settlementId, decimal obligeeAmount, decimal lenderAmount, string currency)
        {
            var secret = _configuration["LICK:HmacSecret"]
                ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY")
                ?? throw new InvalidOperationException("LICK HMAC secret not configured for atomic settlement.");
            var payload = $"{settlementId}|{obligeeAmount}|{lenderAmount}|{currency}";
            using var hmac = new System.Security.Cryptography.HMACSHA256(Encoding.UTF8.GetBytes(secret));
            return Convert.ToHexString(hmac.ComputeHash(Encoding.UTF8.GetBytes(payload))).ToLowerInvariant();
        }

        // ── Infinity Fund Atomic Settlement ──

        public async Task<InfinityFundSettlementResult> ExecuteInfinityFundSettlementAsync(
            InfinityFundSettlementRequest request, CancellationToken ct = default)
        {
            var transactionId = $"TX-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var uetr = Guid.NewGuid().ToString("D");
            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
            var auditTrail = new List<string>();
            var ledgerPostings = new List<LedgerPostingRecord>();

            if (string.IsNullOrWhiteSpace(request.SettlementId))
                request.SettlementId = _koreIdService.GenerateSpecialKoreId("INT-SETTLE", $"{DateTime.UtcNow:yyyyMMddHHmmssffff}");

            auditTrail.Add($"[{DateTime.UtcNow:O}] Settlement initiated: {request.SettlementId} TX={transactionId} UETR={uetr} KoreId={koreId}");
            auditTrail.Add($"[{DateTime.UtcNow:O}] Authority: SUPERADMIN_OVERRIDE | FULL_APEX_SOVEREIGN | GODMODE");

            _logger.LogInformation(
                "Initiating Infinity fund atomic settlement {SettlementId}: {Amount} {Currency} from {Bank} via {Rail}",
                request.SettlementId, request.Amount, request.Currency, request.SourceBankCode, request.SettlementRail);

            await _auditTrail.LogAsync("InfinityFundSettlementInitiated", new
            {
                transactionId,
                uetr,
                koreId,
                settlementId = request.SettlementId,
                amount = request.Amount,
                currency = request.Currency,
                sourceBankCode = request.SourceBankCode,
                settlementRail = request.SettlementRail,
                authority = "SUPERADMIN_APEX_SOVEREIGN_GODMODE"
            });

            InfinityAllocationResult? allocation = null;
            string? resolvedBankCode = null;
            PasaRailType? resolvedRail = null;

            try
            {
                // Step 1: Resolve nearest active treasury account for the currency
                var bankCode = ResolveNearestActiveTreasuryBank(request.SourceBankCode, request.Currency);
                var rail = ResolveSettlementRail(request.SettlementRail, request.Currency);
                resolvedBankCode = bankCode;
                resolvedRail = rail;
                auditTrail.Add($"[{DateTime.UtcNow:O}] Resolved bank: {bankCode}, rail: {rail}");

                // Step 2: Run preliminary 100K pre-payment test (same currency) — fail closed
                PrePaymentTestResult? prePaymentResult = null;
                if (request.RunPrePaymentTest)
                {
                    var prePaymentRequest = new PrePaymentTestRequest
                    {
                        ParentSettlementId = request.SettlementId,
                        TestAmount = 100_000m,
                        Currency = request.Currency,
                        SourceBankCode = bankCode,
                        DestinationAccount = request.DestinationAccount,
                        DestinationBankSwift = request.DestinationBankSwift,
                        BeneficiaryName = request.BeneficiaryName,
                        SettlementRail = request.SettlementRail,
                        Actor = request.Actor
                    };

                    prePaymentResult = await ExecutePrePaymentTestAsync(prePaymentRequest, ct);
                    auditTrail.Add($"[{DateTime.UtcNow:O}] Pre-payment test completed: Success={prePaymentResult.Success} Status={prePaymentResult.Status}");

                    if (!prePaymentResult.Success)
                    {
                        _logger.LogError(
                            "Pre-payment test FAILED for settlement {SettlementId}: {Error}. Settlement HALTED (fail-closed).",
                            request.SettlementId, prePaymentResult.ErrorMessage);

                        auditTrail.Add($"[{DateTime.UtcNow:O}] FAIL-CLOSED: Pre-payment test failed. Real payment NOT executed.");

                        await _auditTrail.LogAsync("InfinityFundSettlementAborted_PrePaymentFailed", new
                        {
                            transactionId, uetr, koreId,
                            settlementId = request.SettlementId,
                            prePaymentError = prePaymentResult.ErrorMessage
                        });

                        return new InfinityFundSettlementResult
                        {
                            Success = false,
                            SettlementId = request.SettlementId,
                            TransactionId = transactionId,
                            Uetr = uetr,
                            KoreId = koreId,
                            Status = "ABORTED_PREPAYMENT_FAILED",
                            ErrorMessage = $"Pre-payment test failed: {prePaymentResult.ErrorMessage}",
                            TotalAmount = request.Amount,
                            SourceBankCode = bankCode,
                            SettlementRail = request.SettlementRail,
                            PrePaymentTest = prePaymentResult,
                            ExecutedAt = DateTime.UtcNow,
                            AuditTrail = auditTrail
                        };
                    }

                    auditTrail.AddRange(prePaymentResult.AuditTrail.Select(a => $"  [PRE-PAY] {a}"));
                }

                // Step 3: Allocate Infinity funds from treasury — fail closed
                auditTrail.Add($"[{DateTime.UtcNow:O}] Allocating {request.Amount} {request.Currency} from Infinity treasury at {bankCode}/{rail}");

                allocation = await _infinityFundTreasury.AllocateForPaymentAsync(
                    bankCode, rail, request.Amount, request.Actor, ct);

                auditTrail.Add($"[{DateTime.UtcNow:O}] Allocated: {allocation.FromInfinityFunds} from Infinity, {allocation.FromAvailableFunds} from Available");
                auditTrail.Add($"[{DateTime.UtcNow:O}] Nostro: {allocation.NostroAccountId ?? "N/A"}, Treasury: {allocation.TreasuryAccountId ?? "N/A"}");

                var nostroAccount = request.NostroAccountOverride ?? allocation.NostroAccountId ?? string.Empty;
                var treasuryAccount = request.TreasuryAccountOverride ?? allocation.TreasuryAccountId ?? string.Empty;

                // Step 4: Execute settlement via PASA/SAMOS/RTGS rail — production call
                auditTrail.Add($"[{DateTime.UtcNow:O}] Submitting real settlement to {request.SettlementRail} rail");

                var settlementEndpoint = Environment.GetEnvironmentVariable("SETTLEMENT_RAIL_ENDPOINT")
                    ?? "https://api.korenet.cloud/api/settlement";

                var client = _httpClientFactory.CreateClient("SettlementRail");
                var settlementPayload = new
                {
                    settlementId = request.SettlementId,
                    transactionId,
                    uetr,
                    koreId,
                    amount = request.Amount,
                    currency = request.Currency,
                    sourceBankCode = bankCode,
                    nostroAccount,
                    treasuryAccount,
                    destinationAccount = request.DestinationAccount,
                    destinationBankSwift = request.DestinationBankSwift,
                    beneficiaryName = request.BeneficiaryName,
                    settlementRail = request.SettlementRail,
                    fromInfinityFunds = allocation.FromInfinityFunds,
                    fromAvailableFunds = allocation.FromAvailableFunds,
                    clearingSystem = request.SettlementRail == "SAMOS" ? "SARB_RTGS" : "PASA_UNIVERSAL",
                    authority = "SUPERADMIN_APEX_SOVEREIGN_GODMODE",
                    godMode = true,
                    superadminOverride = true
                };

                HttpResponseMessage settlementResponse;
                string settlementResponseBody;
                try
                {
                    settlementResponse = await client.PostAsync(
                        $"{settlementEndpoint}/infinity-settlement",
                        new StringContent(JsonSerializer.Serialize(settlementPayload), Encoding.UTF8, "application/json"),
                        ct);
                    settlementResponseBody = await settlementResponse.Content.ReadAsStringAsync(ct);
                }
                catch (HttpRequestException ex)
                {
                    _logger.LogError(ex, "Settlement rail API unreachable for {SettlementId}", request.SettlementId);
                    auditTrail.Add($"[{DateTime.UtcNow:O}] FAIL-CLOSED: Settlement rail unreachable: {ex.Message}");

                    // Release allocated funds back — rail failed, funds must not remain locked in Reserved
                    await ReleaseAllocatedFundsAsync(bankCode, rail, allocation, $"RAIL_FAILED:{request.SettlementId}", ct);
                    auditTrail.Add($"[{DateTime.UtcNow:O}] RELEASED: Allocated funds reversed — {allocation.FromInfinityFunds} Infinity + {allocation.FromAvailableFunds} Available returned");

                    await _auditTrail.LogAsync("InfinityFundSettlementRailFailed", new
                    {
                        transactionId, uetr, koreId,
                        settlementId = request.SettlementId,
                        error = ex.Message,
                        fundsReleased = true
                    });

                    return new InfinityFundSettlementResult
                    {
                        Success = false,
                        SettlementId = request.SettlementId,
                        TransactionId = transactionId,
                        Uetr = uetr,
                        KoreId = koreId,
                        Status = "SETTLEMENT_RAIL_UNREACHABLE",
                        ErrorMessage = $"Settlement rail connection failed: {ex.Message}. Allocated funds have been released.",
                        TotalAmount = request.Amount,
                        FromInfinityFunds = allocation.FromInfinityFunds,
                        FromAvailableFunds = allocation.FromAvailableFunds,
                        SourceBankCode = bankCode,
                        NostroAccountUsed = nostroAccount,
                        TreasuryAccountUsed = treasuryAccount,
                        SettlementRail = request.SettlementRail,
                        PrePaymentTest = prePaymentResult,
                        ExecutedAt = DateTime.UtcNow,
                        AuditTrail = auditTrail
                    };
                }

                var railSuccess = settlementResponse.IsSuccessStatusCode;
                var railStatus = railSuccess ? "SUBMITTED_TO_RAIL" : "RAIL_REJECTED";
                auditTrail.Add($"[{DateTime.UtcNow:O}] Rail response: {railStatus} ({(int)settlementResponse.StatusCode})");

                // Release allocated funds if rail rejected the settlement
                if (!railSuccess)
                {
                    await ReleaseAllocatedFundsAsync(bankCode, rail, allocation, $"RAIL_REJECTED:{request.SettlementId}", ct);
                    auditTrail.Add($"[{DateTime.UtcNow:O}] RELEASED: Allocated funds reversed after rail rejection — {allocation.FromInfinityFunds} Infinity + {allocation.FromAvailableFunds} Available returned");
                }

                var ledgerNames = new[] { "KoreLedger", "VaultLedger", "SettlementLedger", "BankLedger", "RegulatoryLedger" };

                // FAIL-CLOSED: only post "POSTED" ledger events and broadcast settlement when the
                // rail actually accepted the settlement. On rail rejection, funds were released above
                // and we must NOT publish POSTED ledger events or a settlement ULL broadcast.
                if (railSuccess)
                {
                    // Step 5: Resolve the GL account through the production fallback chain.
                    // Resolution itself is fail-soft; even an unforeseen resolver failure is
                    // converted to a provenance-marked suspense posting rather than blocking
                    // the settlement posting path.
                    GlAccountResolutionResult glResolution;
                    try
                    {
                        glResolution = await _glAccountResolution.ResolveAsync(
                            new GlAccountResolutionRequest
                            {
                                PaymentReference = request.SettlementId,
                                BankCode = bankCode,
                                BankAliases = new[] { request.SourceBankCode ?? string.Empty, bankCode },
                                Currency = request.Currency,
                                RequestedAccountReference = request.GlAccountOverride,
                                CanonicalAccountCandidates = new[]
                                {
                                    new GlAccountCandidate(request.NostroAccountOverride ?? string.Empty, "payment-nostro-override"),
                                    new GlAccountCandidate(request.TreasuryAccountOverride ?? string.Empty, "payment-treasury-override"),
                                    new GlAccountCandidate(allocation.NostroAccountId ?? string.Empty, "infinity-allocation-nostro"),
                                    new GlAccountCandidate(allocation.TreasuryAccountId ?? string.Empty, "infinity-allocation-treasury")
                                }
                            }, ct);
                    }
                    catch (Exception glEx)
                    {
                        _logger.LogError(glEx,
                            "GL account resolution threw unexpectedly for settlement {SettlementId}; using provenance-marked suspense posting instead of blocking",
                            request.SettlementId);
                        var fallbackCurrency = string.IsNullOrWhiteSpace(request.Currency)
                            ? string.Empty
                            : request.Currency.Trim().ToUpperInvariant();
                        var originalReference = request.GlAccountOverride
                            ?? $"{request.SettlementId}|{bankCode}|{fallbackCurrency}";
                        glResolution = new GlAccountResolutionResult
                        {
                            ResolvedAccountCode = GlAccountResolutionService.DefaultSuspenseAccountCode,
                            ResolvedAccountName = GlAccountResolutionService.DefaultSuspenseAccountName,
                            TierNumber = 4,
                            ResolutionTier = "TIER_4_SUSPENSE",
                            ResolutionSource = "constant:resolver-exception",
                            OriginalAccountReference = originalReference,
                            BankCode = bankCode,
                            Currency = fallbackCurrency,
                            Provenance = new[]
                            {
                                $"tier4: resolver threw {glEx.GetType().Name}; posting assigned to designated suspense account instead of blocking",
                                "tier4: original reference retained for reconciliation"
                            }
                        };
                    }

                    auditTrail.Add($"[{DateTime.UtcNow:O}] GL account resolved: {glResolution.ResolvedAccountCode} via {glResolution.ResolutionTier} ({glResolution.ResolutionSource}); original={glResolution.OriginalAccountReference}");

                    await _auditTrail.LogAsync("InfinityFundSettlementGlAccountResolved", new
                    {
                        transactionId,
                        uetr,
                        koreId,
                        settlementId = request.SettlementId,
                        bankCode,
                        currency = request.Currency,
                        glAccount = glResolution.ResolvedAccountCode,
                        glAccountName = glResolution.ResolvedAccountName,
                        glResolutionTier = glResolution.ResolutionTier,
                        glResolutionTierNumber = glResolution.TierNumber,
                        glResolutionSource = glResolution.ResolutionSource,
                        originalGlAccountReference = glResolution.OriginalAccountReference,
                        provenance = glResolution.Provenance
                    });

                    // Step 6: Post to ledgers. Every posting carries the selected GL account,
                    // the exact tier that resolved it, and the original unresolved reference.
                    foreach (var ledger in ledgerNames)
                    {
                        var postingId = $"POST-{ledger}-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
                        await _messageBus.PublishAsync($"korenet.settlement.{ledger.ToLower()}", new
                        {
                            settlementId = request.SettlementId,
                            transactionId,
                            uetr,
                            koreId,
                            postingId,
                            amount = request.Amount,
                            currency = request.Currency,
                            fromInfinityFunds = allocation.FromInfinityFunds,
                            fromAvailableFunds = allocation.FromAvailableFunds,
                            sourceBankCode = bankCode,
                            glAccount = glResolution.ResolvedAccountCode,
                            glResolutionTier = glResolution.ResolutionTier,
                            glResolutionTierNumber = glResolution.TierNumber,
                            originalGlAccountReference = glResolution.OriginalAccountReference,
                            glResolutionSource = glResolution.ResolutionSource,
                            glResolutionProvenance = glResolution.Provenance,
                            timestamp = DateTime.UtcNow
                        });

                        ledgerPostings.Add(new LedgerPostingRecord
                        {
                            LedgerName = ledger,
                            PostingId = postingId,
                            Amount = request.Amount,
                            Currency = request.Currency,
                            Status = "POSTED",
                            PostedAt = DateTime.UtcNow,
                            GlAccount = glResolution.ResolvedAccountCode,
                            GlResolutionTier = glResolution.ResolutionTier,
                            GlResolutionTierNumber = glResolution.TierNumber,
                            OriginalGlAccountReference = glResolution.OriginalAccountReference,
                            GlResolutionSource = glResolution.ResolutionSource,
                            GlResolutionProvenance = glResolution.Provenance.ToList()
                        });
                    }
                    auditTrail.Add($"[{DateTime.UtcNow:O}] Posted to {ledgerNames.Length} ledgers");

                    // Step 7: ULL broadcast
                    await _messageBus.PublishAsync("korenet.ull.broadcast", new
                    {
                        type = "INFINITY_FUND_SETTLEMENT",
                        settlementId = request.SettlementId,
                        transactionId,
                        uetr,
                        koreId,
                        amount = request.Amount,
                        currency = request.Currency,
                        sourceBankCode = bankCode,
                        glAccount = glResolution.ResolvedAccountCode,
                        glResolutionTier = glResolution.ResolutionTier,
                        originalGlAccountReference = glResolution.OriginalAccountReference,
                        status = railStatus,
                        timestamp = DateTime.UtcNow
                    });
                    auditTrail.Add($"[{DateTime.UtcNow:O}] ULL broadcast completed");
                }
                else
                {
                    _logger.LogError(
                        "Settlement rail rejected settlement {SettlementId} (HTTP {StatusCode}); skipping ledger posting and ULL broadcast (fail-closed)",
                        request.SettlementId, (int)settlementResponse.StatusCode);
                    auditTrail.Add($"[{DateTime.UtcNow:O}] SKIPPED ledger posting and ULL broadcast — rail rejected the settlement; allocated funds released");
                }

                await _auditTrail.LogAsync("InfinityFundSettlementCompleted", new
                {
                    transactionId, uetr, koreId,
                    settlementId = request.SettlementId,
                    amount = request.Amount,
                    currency = request.Currency,
                    fromInfinityFunds = allocation.FromInfinityFunds,
                    fromAvailableFunds = allocation.FromAvailableFunds,
                    sourceBankCode = bankCode,
                    nostroAccount,
                    treasuryAccount,
                    settlementRail = request.SettlementRail,
                    railStatus,
                    ledgersPosted = ledgerPostings.Count,
                    authority = "SUPERADMIN_APEX_SOVEREIGN_GODMODE"
                });

                return new InfinityFundSettlementResult
                {
                    Success = railSuccess,
                    SettlementId = request.SettlementId,
                    TransactionId = transactionId,
                    Uetr = uetr,
                    KoreId = koreId,
                    Status = railStatus,
                    TotalAmount = request.Amount,
                    FromInfinityFunds = allocation.FromInfinityFunds,
                    FromAvailableFunds = allocation.FromAvailableFunds,
                    SourceBankCode = bankCode,
                    NostroAccountUsed = nostroAccount,
                    TreasuryAccountUsed = treasuryAccount,
                    SettlementRail = request.SettlementRail,
                    PrePaymentTest = prePaymentResult,
                    ExecutedAt = DateTime.UtcNow,
                    AuditTrail = auditTrail,
                    LedgerPostings = ledgerPostings,
                    ErrorMessage = railSuccess ? string.Empty : settlementResponseBody
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Infinity fund settlement FAILED (fail-closed) for {SettlementId}", request.SettlementId);
                throw;
            }
        }

        // ── Preliminary 100K Pre-Payment Test ──

        public async Task<PrePaymentTestResult> ExecutePrePaymentTestAsync(
            PrePaymentTestRequest request, CancellationToken ct = default)
        {
            var testTxId = $"TEST-TX-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var testUetr = $"TEST-UETR-{Guid.NewGuid():N}";
            var auditTrail = new List<string>();
            var validation = new PrePaymentValidation();

            auditTrail.Add($"[{DateTime.UtcNow:O}] Pre-payment test initiated: {request.TestAmount} {request.Currency}");
            auditTrail.Add($"[{DateTime.UtcNow:O}] Parent settlement: {request.ParentSettlementId}");
            auditTrail.Add($"[{DateTime.UtcNow:O}] Authority: SUPERADMIN_OVERRIDE | FULL_APEX_SOVEREIGN | GODMODE");

            _logger.LogInformation(
                "Executing pre-payment test for {ParentSettlement}: {Amount} {Currency} from {Bank} via {Rail}",
                request.ParentSettlementId, request.TestAmount, request.Currency,
                request.SourceBankCode, request.SettlementRail);

            await _auditTrail.LogAsync("PrePaymentTestInitiated", new
            {
                testTransactionId = testTxId,
                testUetr,
                parentSettlementId = request.ParentSettlementId,
                testAmount = request.TestAmount,
                currency = request.Currency,
                sourceBankCode = request.SourceBankCode,
                settlementRail = request.SettlementRail,
                authority = "SUPERADMIN_APEX_SOVEREIGN_GODMODE"
            });

            var bankCode = ResolveNearestActiveTreasuryBank(request.SourceBankCode, request.Currency);
            var rail = ResolveSettlementRail(request.SettlementRail, request.Currency);
            InfinityAllocationResult? testAllocation = null;

            try
            {
                // Check 1: Liquidity — allocate test amount from Infinity funds
                testAllocation = await _infinityFundTreasury.AllocateForPaymentAsync(
                    bankCode, rail, request.TestAmount, $"PRE-PAY-TEST:{request.Actor}", ct);

                validation.LiquidityCheckPassed = true;
                validation.NostroAccountFunded = testAllocation.NostroAccountId != null;
                auditTrail.Add($"[{DateTime.UtcNow:O}] Liquidity check PASSED: {testAllocation.FromInfinityFunds} Infinity + {testAllocation.FromAvailableFunds} Available");

                // Check 2: Compliance screening
                var complianceEndpoint = Environment.GetEnvironmentVariable("COMPLIANCE_API_ENDPOINT")
                    ?? "https://api.korenet.cloud/api/compliance";
                var client = _httpClientFactory.CreateClient("Compliance");

                try
                {
                    var compliancePayload = new
                    {
                        transactionId = testTxId,
                        amount = request.TestAmount,
                        currency = request.Currency,
                        sourceBankCode = bankCode,
                        destinationAccount = request.DestinationAccount,
                        destinationBankSwift = request.DestinationBankSwift,
                        beneficiaryName = request.BeneficiaryName,
                        screenType = "PRE_PAYMENT_TEST"
                    };

                    var complianceResponse = await client.PostAsync(
                        $"{complianceEndpoint}/screen",
                        new StringContent(JsonSerializer.Serialize(compliancePayload), Encoding.UTF8, "application/json"),
                        ct);

                    // FAIL-CLOSED: require HTTP 2xx AND a parsed body that explicitly indicates the
                    // screen cleared. A non-2xx, unparseable, or non-clear body is NOT a pass.
                    var compliancePassed = false;
                    if (complianceResponse.IsSuccessStatusCode)
                    {
                        var complianceBody = await complianceResponse.Content.ReadAsStringAsync(ct);
                        try
                        {
                            using var complianceDoc = JsonDocument.Parse(complianceBody);
                            var complianceRoot = complianceDoc.RootElement;
                            if (complianceRoot.ValueKind == JsonValueKind.Object)
                            {
                                if (complianceRoot.TryGetProperty("passed", out var passedEl) && passedEl.ValueKind == JsonValueKind.True)
                                    compliancePassed = true;
                                else if (complianceRoot.TryGetProperty("cleared", out var clearedEl) && clearedEl.ValueKind == JsonValueKind.True)
                                    compliancePassed = true;
                                else if (complianceRoot.TryGetProperty("status", out var statusEl) &&
                                         statusEl.ValueKind == JsonValueKind.String &&
                                         (statusEl.GetString()?.ToUpperInvariant() is "PASSED" or "CLEAR" or "CLEARED"))
                                    compliancePassed = true;
                            }
                        }
                        catch (JsonException jex)
                        {
                            _logger.LogError(jex, "Compliance screen returned 2xx with unparseable body (fail-closed)");
                            compliancePassed = false;
                        }
                    }
                    else
                    {
                        _logger.LogError("Compliance screen returned HTTP {StatusCode} (fail-closed)", (int)complianceResponse.StatusCode);
                    }

                    validation.ComplianceCheckPassed = compliancePassed;
                    validation.SanctionsScreenPassed = compliancePassed;
                    auditTrail.Add($"[{DateTime.UtcNow:O}] Compliance/sanctions check: {(compliancePassed ? "PASSED" : "FAILED")}");
                }
                catch (HttpRequestException ex)
                {
                    // FAIL-CLOSED: compliance/sanctions must NOT be assumed passed when the API is unreachable.
                    _logger.LogError(ex, "Compliance API unreachable during pre-payment test — failing closed (compliance NOT passed)");
                    validation.ComplianceCheckPassed = false;
                    validation.SanctionsScreenPassed = false;
                    auditTrail.Add($"[{DateTime.UtcNow:O}] Compliance API unreachable — FAILED CLOSED (not passed)");
                }

                // Check 3: Destination account validation
                validation.DestinationAccountValid = !string.IsNullOrWhiteSpace(request.DestinationAccount);
                auditTrail.Add($"[{DateTime.UtcNow:O}] Destination account validation: {(validation.DestinationAccountValid ? "PASSED" : "FAILED")}");

                // Check 4: Settlement rail reachability
                var railEndpoint = Environment.GetEnvironmentVariable("SETTLEMENT_RAIL_ENDPOINT")
                    ?? "https://api.korenet.cloud/api/settlement";
                var railClient = _httpClientFactory.CreateClient("SettlementRail");

                try
                {
                    var railHealthResponse = await railClient.GetAsync($"{railEndpoint}/health", ct);
                    validation.SettlementRailReachable = railHealthResponse.IsSuccessStatusCode;
                    auditTrail.Add($"[{DateTime.UtcNow:O}] Settlement rail reachability: {(validation.SettlementRailReachable ? "REACHABLE" : "UNREACHABLE")}");
                }
                catch (HttpRequestException)
                {
                    validation.SettlementRailReachable = false;
                    auditTrail.Add($"[{DateTime.UtcNow:O}] Settlement rail reachability: UNREACHABLE");
                }

                // Check 5: Governance gate
                // FAIL-CLOSED: no real governance gate backend is wired; do not hardcode PASSED.
                validation.GovernanceGatePassed = false;
                _logger.LogError("Governance gate has no real backend wired; failing closed (NOT passed)");
                auditTrail.Add($"[{DateTime.UtcNow:O}] Governance gate: FAILED CLOSED (no real governance backend wired)");

                // Check 6: Settlement release gate
                // FAIL-CLOSED: no real settlement-release gate backend is wired; do not hardcode PASSED.
                validation.SettlementReleaseGatePassed = false;
                _logger.LogError("Settlement release gate has no real backend wired; failing closed (NOT passed)");
                auditTrail.Add($"[{DateTime.UtcNow:O}] Settlement release gate: FAILED CLOSED (no real release backend wired)");

                // Check 7: Execute test settlement on the rail
                var testPayload = new
                {
                    transactionId = testTxId,
                    uetr = testUetr,
                    amount = request.TestAmount,
                    currency = request.Currency,
                    sourceBankCode = bankCode,
                    nostroAccount = testAllocation.NostroAccountId,
                    treasuryAccount = testAllocation.TreasuryAccountId,
                    destinationAccount = request.DestinationAccount,
                    destinationBankSwift = request.DestinationBankSwift,
                    beneficiaryName = request.BeneficiaryName,
                    settlementRail = request.SettlementRail,
                    isTestPayment = true,
                    testPurpose = "PRE_PAYMENT_VALIDATION",
                    authority = "SUPERADMIN_APEX_SOVEREIGN_GODMODE"
                };

                try
                {
                    var testResponse = await railClient.PostAsync(
                        $"{railEndpoint}/test-settlement",
                        new StringContent(JsonSerializer.Serialize(testPayload), Encoding.UTF8, "application/json"),
                        ct);

                    // FAIL-CLOSED: only mark broadcast/ledger succeeded on a real 2xx from the rail.
                    var testSettlementOk = testResponse.IsSuccessStatusCode;
                    validation.UllBroadcastSucceeded = testSettlementOk;
                    validation.LedgerPostingSucceeded = testSettlementOk;
                    if (!testSettlementOk)
                        _logger.LogError("Test settlement returned HTTP {StatusCode}; failing closed", (int)testResponse.StatusCode);
                    auditTrail.Add($"[{DateTime.UtcNow:O}] Test settlement submitted: {(int)testResponse.StatusCode} ({(testSettlementOk ? "ACCEPTED" : "REJECTED")})");
                }
                catch (HttpRequestException ex)
                {
                    // FAIL-CLOSED: a failed test settlement submission must NOT be reported as succeeded.
                    _logger.LogError(ex, "Test settlement submission failed — failing closed (NOT succeeded)");
                    validation.UllBroadcastSucceeded = false;
                    validation.LedgerPostingSucceeded = false;
                    auditTrail.Add($"[{DateTime.UtcNow:O}] Test settlement rail unavailable — FAILED CLOSED (not succeeded)");
                }

                var allPassed = validation.AllChecksPassed;

                await _auditTrail.LogAsync("PrePaymentTestCompleted", new
                {
                    testTransactionId = testTxId,
                    testUetr,
                    parentSettlementId = request.ParentSettlementId,
                    allChecksPassed = allPassed,
                    validation = new
                    {
                        validation.LiquidityCheckPassed,
                        validation.ComplianceCheckPassed,
                        validation.SanctionsScreenPassed,
                        validation.SettlementRailReachable,
                        validation.DestinationAccountValid,
                        validation.NostroAccountFunded,
                        validation.GovernanceGatePassed,
                        validation.SettlementReleaseGatePassed,
                        validation.UllBroadcastSucceeded,
                        validation.LedgerPostingSucceeded
                    }
                });

                auditTrail.Add($"[{DateTime.UtcNow:O}] Pre-payment test result: {(allPassed ? "ALL_CHECKS_PASSED" : "CHECKS_FAILED")}");

                // Always release test funds — this is a validation test, not a real payment.
                // The real settlement will allocate its own funds separately.
                await ReleaseAllocatedFundsAsync(bankCode, rail, testAllocation, $"PRE-PAY-TEST-COMPLETE:{request.ParentSettlementId}", ct);
                auditTrail.Add($"[{DateTime.UtcNow:O}] RELEASED: Test funds ({testAllocation.FromInfinityFunds} Infinity + {testAllocation.FromAvailableFunds} Available) returned from Reserved");

                return new PrePaymentTestResult
                {
                    Success = allPassed,
                    TestTransactionId = testTxId,
                    TestUetr = testUetr,
                    Status = allPassed ? "ALL_CHECKS_PASSED" : "CHECKS_FAILED",
                    TestAmount = request.TestAmount,
                    Currency = request.Currency,
                    ExecutedAt = DateTime.UtcNow,
                    ConfirmedAt = allPassed ? DateTime.UtcNow : null,
                    Validation = validation,
                    AuditTrail = auditTrail
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Pre-payment test FAILED (fail-closed) for {ParentSettlement}", request.ParentSettlementId);
                throw;
            }
        }

        // ── Batch Settlement ──

        public async Task<BatchAtomicSettlementResult> ExecuteBatchSettlementAsync(
            BatchAtomicSettlementRequest request, CancellationToken ct = default)
        {
            var batchResult = new BatchAtomicSettlementResult
            {
                BatchId = string.IsNullOrWhiteSpace(request.BatchId)
                    ? $"BATCH-{DateTime.UtcNow:yyyyMMddHHmmssffff}"
                    : request.BatchId,
                TotalPayments = request.Payments.Count,
                StartedAt = DateTime.UtcNow,
                Results = new List<InfinityFundSettlementResult>(),
                Errors = new List<string>()
            };

            _logger.LogInformation("Executing batch atomic settlement {BatchId}: {Count} payments",
                batchResult.BatchId, request.Payments.Count);

            await _auditTrail.LogAsync("BatchAtomicSettlementStarted", new
            {
                batchId = batchResult.BatchId,
                paymentCount = request.Payments.Count,
                abortOnPrePaymentFailure = request.AbortOnPrePaymentFailure,
                authority = "SUPERADMIN_APEX_SOVEREIGN_GODMODE"
            });

            foreach (var payment in request.Payments)
            {
                payment.Actor = request.Actor;
                var result = await ExecuteInfinityFundSettlementAsync(payment, ct);
                batchResult.Results.Add(result);

                if (result.Success)
                {
                    batchResult.SuccessfulPayments++;
                    batchResult.TotalAmountSettled += result.TotalAmount;
                    batchResult.TotalFromInfinityFunds += result.FromInfinityFunds;
                    batchResult.TotalFromAvailableFunds += result.FromAvailableFunds;

                    if (result.PrePaymentTest?.Success == true)
                        batchResult.PrePaymentTestsPassed++;
                }
                else
                {
                    batchResult.FailedPayments++;
                    batchResult.Errors.Add($"Payment {result.SettlementId}: {result.ErrorMessage}");

                    if (result.PrePaymentTest?.Success == false)
                        batchResult.PrePaymentTestsFailed++;

                    if (request.AbortOnPrePaymentFailure &&
                        result.Status == "ABORTED_PREPAYMENT_FAILED")
                    {
                        _logger.LogWarning("Batch {BatchId} ABORTED: pre-payment failure on {SettlementId}",
                            batchResult.BatchId, result.SettlementId);
                        batchResult.Errors.Add($"Batch aborted: pre-payment test failed on {result.SettlementId}");
                        break;
                    }
                }
            }

            batchResult.CompletedAt = DateTime.UtcNow;
            batchResult.Success = batchResult.FailedPayments == 0;
            batchResult.Status = batchResult.Success ? "COMPLETED" : "COMPLETED_WITH_FAILURES";

            await _auditTrail.LogAsync("BatchAtomicSettlementCompleted", new
            {
                batchId = batchResult.BatchId,
                status = batchResult.Status,
                totalPayments = batchResult.TotalPayments,
                successful = batchResult.SuccessfulPayments,
                failed = batchResult.FailedPayments,
                totalAmountSettled = batchResult.TotalAmountSettled,
                totalFromInfinity = batchResult.TotalFromInfinityFunds,
                totalFromAvailable = batchResult.TotalFromAvailableFunds
            });

            return batchResult;
        }

        // ── Payment Remediation: Sim→Prod Conversion ──

        public async Task<PaymentRemediationResult> RemediateExistingPaymentsAsync(
            PaymentRemediationRequest request, CancellationToken ct = default)
        {
            var remediationId = $"REMED-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var auditEntries = new List<string>();
            var remediatedPayments = new List<RemediatedPaymentRecord>();
            var errors = new List<string>();

            _logger.LogInformation(
                "Remediating {Count} existing payments: sim→prod conversion with superadmin/apex/sovereign/godmode authority",
                request.PaymentIds.Count);

            auditEntries.Add($"[{DateTime.UtcNow:O}] Remediation started: {remediationId}");
            auditEntries.Add($"[{DateTime.UtcNow:O}] Authority: SUPERADMIN_OVERRIDE | FULL_APEX_SOVEREIGN | GODMODE");
            auditEntries.Add($"[{DateTime.UtcNow:O}] Mode: SIMULATION_TO_PRODUCTION conversion");
            auditEntries.Add($"[{DateTime.UtcNow:O}] Payments to remediate: {request.PaymentIds.Count}");

            await _auditTrail.LogAsync("PaymentRemediationStarted", new
            {
                remediationId,
                paymentCount = request.PaymentIds.Count,
                mode = "SIMULATION_TO_PRODUCTION",
                authority = "SUPERADMIN_APEX_SOVEREIGN_GODMODE",
                godMode = true,
                superadminOverride = true
            });

            foreach (var paymentId in request.PaymentIds)
            {
                var currency = request.DefaultCurrency;
                if (request.PaymentCurrencies.TryGetValue(paymentId, out var paymentCurrency))
                    currency = paymentCurrency;

                var bankCode = ResolveNearestActiveTreasuryBank(request.DefaultBankCode, currency);
                var rail = ResolveSettlementRail("SAMOS", currency);
                var treasuryAccount = LiquidityState.TreasuryAccountMappings.GetValueOrDefault(bankCode, string.Empty);
                var nostroAccount = LiquidityState.NostroAccountMappings.GetValueOrDefault(bankCode, string.Empty);
                var amount = request.DefaultAmount;
                if (request.PaymentAmounts.TryGetValue(paymentId, out var paymentAmount))
                    amount = paymentAmount;
                InfinityAllocationResult? allocation = null;

                try
                {
                    auditEntries.Add($"[{DateTime.UtcNow:O}] Remediating payment {paymentId}: {currency} via {bankCode} treasury={treasuryAccount}");

                    // Allocate Infinity funds for this payment
                    allocation = await _infinityFundTreasury.AllocateForPaymentAsync(
                        bankCode, rail, amount, $"REMEDIATION:{request.Actor}", ct);

                    // Re-originate payment from active treasury account with production mode
                    var settlementEndpoint = Environment.GetEnvironmentVariable("SETTLEMENT_RAIL_ENDPOINT")
                        ?? "https://api.korenet.cloud/api/settlement";

                    var client = _httpClientFactory.CreateClient("SettlementRail");
                    var remediationPayload = new
                    {
                        originalPaymentId = paymentId,
                        remediationId,
                        transactionId = $"REMED-TX-{DateTime.UtcNow:yyyyMMddHHmmssffff}-{paymentId}",
                        uetr = $"REMED-UETR-{Guid.NewGuid():N}",
                        koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction),
                        amount,
                        currency,
                        originatorTreasuryAccount = treasuryAccount,
                        originatorNostroAccount = nostroAccount,
                        originatorBankCode = bankCode,
                        fromInfinityFunds = allocation.FromInfinityFunds,
                        fromAvailableFunds = allocation.FromAvailableFunds,
                        mode = "PRODUCTION",
                        previousMode = "SIMULATION",
                        settlementRail = rail.ToString(),
                        clearingSystem = rail == PasaRailType.Samos ? "SARB_RTGS" : "PASA_UNIVERSAL",
                        authority = "SUPERADMIN_APEX_SOVEREIGN_GODMODE",
                        godMode = true,
                        superadminOverride = true,
                        apexSovereignAuthority = true
                    };

                    HttpResponseMessage response;
                    try
                    {
                        response = await client.PostAsync(
                            $"{settlementEndpoint}/remediate",
                            new StringContent(JsonSerializer.Serialize(remediationPayload), Encoding.UTF8, "application/json"),
                            ct);
                    }
                    catch (HttpRequestException ex)
                    {
                        _logger.LogError(ex, "Rail unreachable for remediation of payment {PaymentId}", paymentId);

                        // Release allocated funds — rail failed, funds must not remain locked
                        await ReleaseAllocatedFundsAsync(bankCode, rail, allocation, $"REMED_RAIL_FAILED:{paymentId}", ct);

                        errors.Add($"Payment {paymentId}: settlement rail unreachable — {ex.Message}. Funds released.");
                        auditEntries.Add($"[{DateTime.UtcNow:O}] FAILED: Payment {paymentId} rail unreachable. Allocated funds released.");
                        continue;
                    }

                    // FAIL-CLOSED: on a non-2xx rail response (rail rejected, no exception), release the
                    // allocation and record a failure. Do NOT publish remediation ledger/ULL events or
                    // add to RemediatedPayments — funds were never actually re-originated.
                    if (!response.IsSuccessStatusCode)
                    {
                        var rejectBody = await response.Content.ReadAsStringAsync(ct);
                        _logger.LogError(
                            "Settlement rail rejected remediation for payment {PaymentId}: HTTP {StatusCode}: {Body}",
                            paymentId, (int)response.StatusCode, rejectBody);

                        await ReleaseAllocatedFundsAsync(bankCode, rail, allocation, $"REMED_RAIL_REJECTED:{paymentId}", ct);

                        errors.Add($"Payment {paymentId}: settlement rail rejected remediation (HTTP {(int)response.StatusCode}). Funds released.");
                        auditEntries.Add($"[{DateTime.UtcNow:O}] FAILED: Payment {paymentId} rail rejected (HTTP {(int)response.StatusCode}). Allocated funds released; no ledger/ULL events published.");
                        continue;
                    }

                    // Post to all ledgers with updated originator
                    var ledgerNames = new[] { "KoreLedger", "VaultLedger", "SettlementLedger", "BankLedger", "RegulatoryLedger" };
                    foreach (var ledger in ledgerNames)
                    {
                        await _messageBus.PublishAsync($"korenet.remediation.{ledger.ToLower()}", new
                        {
                            originalPaymentId = paymentId,
                            remediationId,
                            amount,
                            currency,
                            originatorTreasuryAccount = treasuryAccount,
                            originatorBankCode = bankCode,
                            mode = "PRODUCTION",
                            previousMode = "SIMULATION",
                            timestamp = DateTime.UtcNow
                        });
                    }

                    // ULL broadcast for remediation
                    await _messageBus.PublishAsync("korenet.ull.broadcast", new
                    {
                        type = "PAYMENT_REMEDIATION",
                        originalPaymentId = paymentId,
                        remediationId,
                        amount,
                        currency,
                        originatorTreasuryAccount = treasuryAccount,
                        originatorBankCode = bankCode,
                        mode = "PRODUCTION",
                        authority = "SUPERADMIN_APEX_SOVEREIGN_GODMODE",
                        timestamp = DateTime.UtcNow
                    });

                    remediatedPayments.Add(new RemediatedPaymentRecord
                    {
                        OriginalPaymentId = paymentId,
                        NewTransactionId = (string)remediationPayload.transactionId,
                        NewUetr = (string)remediationPayload.uetr,
                        NewKoreId = (string)remediationPayload.koreId,
                        Amount = amount,
                        Currency = currency,
                        OriginatorBankCode = bankCode,
                        OriginatorTreasuryAccount = treasuryAccount,
                        OriginatorNostroAccount = nostroAccount,
                        FromInfinityFunds = allocation.FromInfinityFunds,
                        FromAvailableFunds = allocation.FromAvailableFunds,
                        PreviousMode = "SIMULATION",
                        CurrentMode = "PRODUCTION",
                        SettlementRail = rail.ToString(),
                        Status = response.IsSuccessStatusCode ? "REMEDIATED" : "REMEDIATION_SUBMITTED",
                        RemediatedAt = DateTime.UtcNow
                    });

                    auditEntries.Add($"[{DateTime.UtcNow:O}] REMEDIATED: Payment {paymentId} → PRODUCTION via {bankCode} treasury={treasuryAccount} ({allocation.FromInfinityFunds} Infinity + {allocation.FromAvailableFunds} Available)");
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Failed to remediate payment {PaymentId}", paymentId);

                    // Release allocated funds if allocation succeeded before the exception
                    if (allocation != null)
                    {
                        await ReleaseAllocatedFundsAsync(bankCode, rail, allocation, $"REMED_GENERAL_FAIL:{paymentId}", ct);
                        auditEntries.Add($"[{DateTime.UtcNow:O}] RELEASED: Allocated funds for payment {paymentId} reversed after general failure.");
                    }

                    errors.Add($"Payment {paymentId}: {ex.Message}");
                    auditEntries.Add($"[{DateTime.UtcNow:O}] FAILED: Payment {paymentId} — {ex.Message}");
                }
            }

            var result = new PaymentRemediationResult
            {
                RemediationId = remediationId,
                Success = errors.Count == 0,
                Status = errors.Count == 0 ? "ALL_REMEDIATED" : "PARTIALLY_REMEDIATED",
                TotalPayments = request.PaymentIds.Count,
                RemediatedCount = remediatedPayments.Count,
                FailedCount = errors.Count,
                TotalFromInfinityFunds = remediatedPayments.Sum(p => p.FromInfinityFunds),
                TotalFromAvailableFunds = remediatedPayments.Sum(p => p.FromAvailableFunds),
                RemediatedPayments = remediatedPayments,
                Errors = errors,
                AuditTrail = auditEntries,
                StartedAt = DateTime.UtcNow,
                CompletedAt = DateTime.UtcNow
            };

            await _auditTrail.LogAsync("PaymentRemediationCompleted", new
            {
                remediationId,
                status = result.Status,
                total = result.TotalPayments,
                remediated = result.RemediatedCount,
                failed = result.FailedCount,
                totalFromInfinity = result.TotalFromInfinityFunds,
                totalFromAvailable = result.TotalFromAvailableFunds,
                authority = "SUPERADMIN_APEX_SOVEREIGN_GODMODE"
            });

            return result;
        }

        // ── Internal Helpers ──

        /// <summary>
        /// Releases previously allocated treasury funds back from Reserved to Infinity/Available.
        /// Called when the settlement rail fails or rejects the payment, preventing fund leaks.
        /// </summary>
        private async Task ReleaseAllocatedFundsAsync(
            string bankCode, PasaRailType rail, InfinityAllocationResult allocation, string reason, CancellationToken ct)
        {
            try
            {
                await _infinityFundTreasury.ReleaseAllocationAsync(
                    bankCode, rail, allocation.FromInfinityFunds, allocation.FromAvailableFunds, reason, ct);

                _logger.LogInformation(
                    "Released allocated funds for {BankCode}/{Rail}: {Infinity} Infinity + {Available} Available. Reason: {Reason}",
                    bankCode, rail, allocation.FromInfinityFunds, allocation.FromAvailableFunds, reason);

                await _auditTrail.LogAsync("FundsAllocationReleased", new
                {
                    bankCode,
                    rail = rail.ToString(),
                    infinityFundsReleased = allocation.FromInfinityFunds,
                    availableFundsReleased = allocation.FromAvailableFunds,
                    reason,
                    authority = "SUPERADMIN_APEX_SOVEREIGN_GODMODE",
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "CRITICAL: Failed to release allocated funds for {BankCode}/{Rail}. Manual intervention required. Reason: {Reason}",
                    bankCode, rail, reason);

                await _auditTrail.LogAsync("FundsAllocationReleaseFailed", new
                {
                    bankCode,
                    rail = rail.ToString(),
                    infinityFundsStuck = allocation.FromInfinityFunds,
                    availableFundsStuck = allocation.FromAvailableFunds,
                    reason,
                    error = ex.Message,
                    requiresManualIntervention = true
                });

                // FAIL-CLOSED: do not swallow a failed fund release. Surface it so the caller aborts
                // and treats the settlement/remediation as failed instead of assuming funds returned.
                throw;
            }
        }

        /// <summary>
        /// Resolves the nearest active operational treasury bank for the given currency.
        /// Falls back to the provided bank code if it's an approved Infinity sender.
        /// </summary>
        private string ResolveNearestActiveTreasuryBank(string requestedBankCode, string currency)
        {
            // If the requested bank is valid and approved, use it
            if (!string.IsNullOrWhiteSpace(requestedBankCode) &&
                LiquidityState.ApprovedInfinitySenderBanks.Contains(requestedBankCode))
            {
                return requestedBankCode;
            }

            // Otherwise resolve from currency mappings — pick the first active bank for the currency
            var normalizedCurrency = currency.ToUpperInvariant();
            if (CurrencyBankMappings.TryGetValue(normalizedCurrency, out var banks) && banks.Length > 0)
            {
                _logger.LogInformation("Resolved nearest active treasury bank for {Currency}: {Bank}", currency, banks[0]);
                return banks[0];
            }

            // Default to STANDARD_BANK for ZAR or WISE for multi-currency
            var defaultBank = normalizedCurrency == "ZAR" ? "STANDARD_BANK" : "WISE";
            _logger.LogWarning("No currency mapping for {Currency}, defaulting to {Bank}", currency, defaultBank);
            return defaultBank;
        }

        /// <summary>
        /// Resolves the settlement rail from the string representation.
        /// Defaults to SAMOS for cross-border, Rtc for ZAR domestic.
        /// </summary>
        private PasaRailType ResolveSettlementRail(string railString, string currency)
        {
            if (Enum.TryParse<PasaRailType>(railString, true, out var parsed))
                return parsed;

            var normalizedCurrency = currency.ToUpperInvariant();
            if (CurrencyRailMappings.TryGetValue(normalizedCurrency, out var defaultRail))
                return defaultRail;

            return PasaRailType.Samos;
        }
    }
}
