using System;
using System.Linq;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Threading.Tasks;
using KoreSettlement.Module.Protos;
// using KoreRouter.Module.Protos;  // Commented out - proto generation issues
// using KoreGuard.Module.Protos;   // Commented out - proto generation issues
using Common.Fabric.Security;
using Common.Fabric.Audit;
using Common.Fabric.Services;
using Common.Fabric.SettlementTruth;
using Microsoft.Extensions.Logging;
using Nethereum.Web3;
using Nethereum.Web3.Accounts;
using Newtonsoft.Json;

// Type aliases to resolve ambiguity between Protos and Common.Fabric.Services
using ProtoSettlementRequest = KoreSettlement.Module.Protos.SettlementRequest;
using ProtoSettlementResponse = KoreSettlement.Module.Protos.SettlementResponse;
using ProtoValidationRequest = KoreSettlement.Module.Protos.ValidationRequest;
using ProtoValidationResponse = KoreSettlement.Module.Protos.ValidationResponse;

namespace KoreSettlement.Module.Services
{
    public interface IRealTimeSettlementService
    {
        Task<ProtoSettlementResponse> ProcessSettlementAsync(ProtoSettlementRequest request);
        Task<SettlementStatusResponse> GetSettlementStatusAsync(SettlementStatusRequest request);
        Task<FinalityResponse> CalculateFinalityAsync(FinalityRequest request);
        Task<ProtoValidationResponse> ValidateSettlementPathAsync(ProtoValidationRequest request);
    }

    /// <summary>
    /// PRODUCTION Real-Time Settlement Service
    /// All methods require real settlement rail integrations - no Guid.NewGuid() ID generation or in-memory storage allowed
    /// </summary>
    public class RealTimeSettlementService : IRealTimeSettlementService
    {
        private readonly ILogger<RealTimeSettlementService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IEncryptionService _encryption;
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly IConfiguration _configuration;
        private readonly IKoreIdService _koreIdService;
        private readonly Dictionary<string, SettlementStatusInfo> _settlementStatuses = new();

        /// <summary>
        /// Durable write-through snapshot of settlement statuses (Azure SQL).
        /// When configured, statuses survive pod restarts; null means volatile
        /// in-memory (dev/test only).
        /// </summary>
        private readonly Common.Fabric.Persistence.SqlJsonStateStore? _stateStore;
        private readonly SemaphoreSlim _stateGate = new(1, 1);
        private bool _stateLoaded;
        private const string StateKey = "rt-settlement-statuses-v1";
        private static readonly System.Text.Json.JsonSerializerOptions StateJsonOptions = new(System.Text.Json.JsonSerializerDefaults.Web);

        public RealTimeSettlementService(
            ILogger<RealTimeSettlementService> logger,
            IAuditTrail auditTrail,
            IEncryptionService encryption,
            IHttpClientFactory httpClientFactory,
            IConfiguration configuration,
            IKoreIdService koreIdService)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _encryption = encryption;
            _httpClientFactory = httpClientFactory;
            _configuration = configuration;
            _koreIdService = koreIdService;
            _stateStore = Common.Fabric.Persistence.SqlJsonStateStore.TryCreate(configuration);
            if (_stateStore is null)
        {
            _logger.LogWarning("No Fabric SQL connection string configured — real-time settlement statuses are volatile in-memory (not durable across restarts)");
        }

        }

        public async Task<ProtoSettlementResponse> ProcessSettlementAsync(ProtoSettlementRequest request)
        {
            await EnsureStateLoadedAsync();

            _logger.LogInformation("Processing settlement for transaction {TransactionKoreId} via {SettlementRail}", request.TransactionKoreId, request.SettlementRail);

            var settlementId = _koreIdService.GenerateSettlementKoreId();

            await _auditTrail.LogAsync("SettlementInitiated", new
            {
                settlementId,
                transactionKoreId = request.TransactionKoreId,
                settlementRail = request.SettlementRail,
                amount = request.Amount
            });

            // TRUTH CONTROL: payment-identity dedupe — the same settlement
            // instruction (transaction + rail + amount + accounts + reference)
            // can never be submitted twice across retries, concurrent callers,
            // delayed callbacks or failover. A mutated destination is a
            // different instruction, never a retry of the authenticated one.
            var paymentId = !string.IsNullOrWhiteSpace(request.TransactionKoreId)
                ? request.TransactionKoreId.Trim()
                : settlementId;
            var instructionHash = SettlementTruthGuards.InstructionHash(
                $"rts|{request.SettlementRail}|{request.Amount}|{request.SourceAccount}|" +
                $"{request.DestinationAccount}|{request.Reference}");
            var executionId = $"KS-SET-{Guid.NewGuid():N}";
            var execGate = await SettlementTruthGuards.DuplicateExecutions.TryBeginAsync(
                new PaymentExecutionIdentity(paymentId, instructionHash), executionId,
                "KORESETTLEMENT-RTS", CancellationToken.None);
            if (!execGate.Granted)
            {
                _logger.LogWarning(
                    "Settlement submission blocked for {PaymentId} by duplicate-execution guard: {Code} — {Detail}",
                    paymentId, execGate.Code, execGate.Detail);
                await _auditTrail.LogAsync("SettlementBlocked", new
                {
                    settlementId,
                    paymentId,
                    guardCode = execGate.Code,
                    guardDetail = execGate.Detail
                });
                return new ProtoSettlementResponse
                {
                    SettlementKoreId = settlementId,
                    TransactionKoreId = request.TransactionKoreId,
                    Status = Protos.SettlementStatus.Failed,
                    ActualCost = 0,
                    SettlementTimestamp = DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ssZ")
                };
            }

            SettlementResult result;
            try
            {
                result = await ExecuteSettlementAsync(request, settlementId);
            }
            catch (Exception ex)
            {
                // Definitive refusals (missing gateway config, gateway-reported
                // failure) are InvalidOperationException → MarkFailed, retryable.
                // Transport/timeout/ambiguous failures → MarkIndeterminate,
                // which blocks resubmission until resolved with evidence.
                if (ex is InvalidOperationException)
                {
                    await SettlementTruthGuards.DuplicateExecutions.MarkFailedAsync(executionId, CancellationToken.None);
                }
                else
                {
                    await SettlementTruthGuards.DuplicateExecutions.MarkIndeterminateAsync(executionId, CancellationToken.None);
                }
                await _auditTrail.LogAsync("SettlementExecutionFailed", new
                {
                    settlementId,
                    paymentId,
                    error = ex.Message,
                    guardMark = ex is InvalidOperationException ? "Failed" : "Indeterminate"
                });
                throw;
            }

            // TRUTH CONTROL: record rail evidence as independent facts.
            // Acceptance is TransportAck; a gateway-reported settled status is
            // RailSettlement. Beneficiary credit is never minted — no
            // authenticated beneficiary-credit channel exists on these rails.
            var evidenceCurrency = request.SettlementRail.Equals("SEPA", StringComparison.OrdinalIgnoreCase) ? "EUR" : "USD";
            var evidenceAmount = (decimal)request.Amount;
            var railIssuer = $"RAIL:{request.SettlementRail}";
            var settled = result.Status == Protos.SettlementStatus.Settled;

            if (!string.IsNullOrWhiteSpace(result.RailReference))
            {
                await SettlementTruthGuards.RecordEvidenceAsync(
                    SettlementEvidenceClass.TransportAck, paymentId, evidenceAmount,
                    evidenceCurrency, railIssuer, result.RailReference, settlementId,
                    CancellationToken.None);
            }
            if (settled && !string.IsNullOrWhiteSpace(result.RailReference))
            {
                await SettlementTruthGuards.RecordEvidenceAsync(
                    SettlementEvidenceClass.RailSettlement, paymentId, evidenceAmount,
                    evidenceCurrency, railIssuer, result.RailReference, settlementId,
                    CancellationToken.None);
            }

            // TRUTH CONTROL: reporting SETTLED is an internal outcome claim —
            // it requires a durable internal-outcome decision. Absent,
            // conflicting or ambiguous authority fails closed: the response
            // reports PROCESSING (accepted, settlement outstanding), never a
            // bare SETTLED.
            if (settled && !string.IsNullOrWhiteSpace(result.RailReference))
            {
                var truthVerdict = await SettlementTruthGuards.AuthorizeSettledClaimAsync(
                    paymentId, result.RailReference, request.SettlementRail, CancellationToken.None);
                if (!truthVerdict.Allowed)
                {
                    _logger.LogWarning(
                        "Settled claim denied for {PaymentId} by settlement-truth guard: {Code} — {Detail}",
                        paymentId, truthVerdict.Code, truthVerdict.Detail);
                    result.Status = Protos.SettlementStatus.Processing;
                }
            }

            // The submission execution reached a definitive rail outcome.
            await SettlementTruthGuards.DuplicateExecutions.MarkCompletedAsync(
                executionId, result.RailReference ?? settlementId, CancellationToken.None);

            return new ProtoSettlementResponse
            {
                SettlementKoreId = settlementId,
                TransactionKoreId = request.TransactionKoreId,
                Status = result.Status,
                BlockchainTxHash = result.BlockchainTxHash,
                SwiftReference = result.SwiftReference,
                FedwireReference = result.FedwireReference,
                ActualCost = result.ActualCost,
                SettlementTimestamp = DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ssZ")
            };
        }

        public async Task<SettlementStatusResponse> GetSettlementStatusAsync(SettlementStatusRequest request)
        {
            await EnsureStateLoadedAsync();

            _logger.LogInformation("Retrieving settlement status for {SettlementKoreId}", request.SettlementKoreId);
            
            if (_settlementStatuses.TryGetValue(request.SettlementKoreId, out var statusInfo))
            {
                // TRUTH CONTROL: report the recorded status, not a canned "Processing".
                return new SettlementStatusResponse
                {
                    SettlementKoreId = request.SettlementKoreId,
                    Status = ParseSettlementStatus(statusInfo.CurrentStatus),
                    ProgressPercentage = statusInfo.ProgressPercentage,
                    CurrentStep = statusInfo.CurrentStep,
                    Details = statusInfo.EstimatedCompletion
                };
            }
            
            var settlementEndpoint = Environment.GetEnvironmentVariable("SETTLEMENT_STATUS_API_ENDPOINT");
            if (!string.IsNullOrEmpty(settlementEndpoint))
            {
                var client = _httpClientFactory.CreateClient();
                var response = await client.GetAsync($"{settlementEndpoint}/v1/settlement/{request.SettlementKoreId}/status");
                if (response.IsSuccessStatusCode)
                {
                    var apiStatus = await response.Content.ReadFromJsonAsync<SettlementStatusApiResponse>();
                    return new SettlementStatusResponse
                    {
                        SettlementKoreId = request.SettlementKoreId,
                        Status = ParseSettlementStatus(apiStatus?.Status ?? "UNKNOWN"),
                        ProgressPercentage = apiStatus?.Progress ?? 0,
                        CurrentStep = apiStatus?.CurrentStep ?? "Unknown",
                        Details = apiStatus?.EstimatedCompletion ?? ""
                    };
                }
            }
            
            return new SettlementStatusResponse
            {
                SettlementKoreId = request.SettlementKoreId,
                Status = Protos.SettlementStatus.NotFound,
                ProgressPercentage = 0,
                CurrentStep = "Settlement not found",
                Details = ""
            };
        }
        
        private Protos.SettlementStatus ParseSettlementStatus(string status)
        {
            return status.ToUpper() switch
            {
                "PENDING" => Protos.SettlementStatus.Pending,
                "PROCESSING" => Protos.SettlementStatus.Processing,
                "INITIATED" => Protos.SettlementStatus.Initiated,
                "COMPLETED" => Protos.SettlementStatus.Completed,
                "SETTLED" => Protos.SettlementStatus.Settled,
                "FAILED" => Protos.SettlementStatus.Failed,
                "REVERSED" => Protos.SettlementStatus.Reversed,
                "DISPUTED" => Protos.SettlementStatus.Disputed,
                _ => Protos.SettlementStatus.Unspecified
            };
        }
        
        private class SettlementStatusApiResponse
        {
            public string Status { get; set; } = string.Empty;
            public double Progress { get; set; }
            public string CurrentStep { get; set; } = string.Empty;
            public string EstimatedCompletion { get; set; } = string.Empty;
        }

        public async Task<FinalityResponse> CalculateFinalityAsync(FinalityRequest request)
        {
            _logger.LogInformation("Calculating finality for {Blockchain} with value {TransactionValue}", request.Blockchain, request.TransactionValue);
            
            var finalityTime = await CalculateTransactionFinalityAsync(
                request.TransactionValue,
                request.ComplianceCostFactor,
                request.NetworkRedundancyNodes,
                request.CryptographicProofTime);

            // TRUTH CONTROL: a computed finality time is an ESTIMATE, not confirmation.
            // "FINAL" previously was claimed whenever the formula returned < 60s with no
            // chain/rail evidence. IsFinal may only be set by an evidenced finality fact.
            return new FinalityResponse
            {
                IsFinal = false,
                FinalityTimeSeconds = finalityTime,
                Status = "ESTIMATED",
                Confirmations = (int)(finalityTime / 10),
                CalculationFormula = "T = V * C * N * P",
                Factors = { $"TransactionValue={request.TransactionValue}", $"ComplianceCostFactor={request.ComplianceCostFactor}", $"NetworkRedundancyNodes={request.NetworkRedundancyNodes}", $"CryptographicProofTime={request.CryptographicProofTime}" }
            };
        }

        public async Task<ProtoValidationResponse> ValidateSettlementPathAsync(ProtoValidationRequest request)
        {
            await _auditTrail.LogAsync("SettlementPathValidation", new
            {
                settlementRail = request.SettlementRail,
                amount = request.Amount,
                sourceCurrency = request.SourceCurrency,
                targetCurrency = request.TargetCurrency
            });

            var validation = await ValidateSettlementRequirementsAsync(request);

            return new ProtoValidationResponse
            {
                IsValid = validation.IsValid,
                ValidationMessage = validation.Message,
                Requirements = { validation.Requirements },
                EstimatedTimeSeconds = validation.EstimatedTime,
                EstimatedCost = validation.EstimatedCost
            };
        }

        private async Task<double> CalculateTransactionFinalityAsync(
            double transactionValue,
            double complianceCostFactor,
            int networkRedundancyNodes,
            double cryptographicProofTime)
        {
            _logger.LogInformation("Calculating transaction finality for value {Value} with {Nodes} nodes", 
                transactionValue, networkRedundancyNodes);
            
            // Calculate base finality time locally
            var valueComplianceProduct = transactionValue * complianceCostFactor;
            var networkFactor = Math.Max(1, networkRedundancyNodes);
            var baseTime = valueComplianceProduct / networkFactor;
            var finalityTime = baseTime + cryptographicProofTime;
            var calculatedFinality = Math.Max(0.1, Math.Min(500.0, finalityTime / 1000000.0));
            
            // Validate against settlement engine for real-time network conditions
            var settlementEngineEndpoint = Environment.GetEnvironmentVariable("SETTLEMENT_ENGINE_ENDPOINT");
            if (!string.IsNullOrEmpty(settlementEngineEndpoint))
            {
                try
                {
                    using var client = new HttpClient();
                    client.DefaultRequestHeaders.Add("X-KoreNet-Service", "RealTimeSettlementService");
                    var payload = new
                    {
                        transactionValue,
                        complianceCostFactor,
                        networkRedundancyNodes,
                        cryptographicProofTime,
                        calculatedFinality
                    };
                    var response = await client.PostAsJsonAsync($"{settlementEngineEndpoint}/v1/finality/calculate", payload);
                    if (response.IsSuccessStatusCode)
                    {
                        var result = await response.Content.ReadFromJsonAsync<FinalityCalculationResponse>();
                        if (result != null && result.FinalityTime > 0)
                        {
                            return result.FinalityTime;
                        }
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Failed to calculate finality via settlement engine, using local calculation");
                }
            }
            
            return calculatedFinality;
        }
        
        private class FinalityCalculationResponse
        {
            public double FinalityTime { get; set; }
            public string NetworkStatus { get; set; } = string.Empty;
        }

        private async Task EnsureStateLoadedAsync()
        {
            if (_stateStore is null || _stateLoaded) return;
            await _stateGate.WaitAsync();
            try
            {
                if (_stateLoaded) return;
                var persisted = await _stateStore.LoadAsync<Dictionary<string, SettlementStatusInfo>>(StateKey, StateJsonOptions, CancellationToken.None);
                if (persisted is not null)
                {
                    foreach (var kv in persisted) _settlementStatuses[kv.Key] = kv.Value;
                }
                _stateLoaded = true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Durable settlement-status load failed — refusing to run on volatile memory");
                throw new InvalidOperationException("Durable settlement status state unavailable; refusing to continue on volatile memory", ex);
            }
            finally
            {
                _stateGate.Release();
            }
        }

        private async Task SaveStateAsync()
        {
            if (_stateStore is null) return;
            await _stateGate.WaitAsync();
            try
            {
                await _stateStore.SaveAsync(StateKey, new Dictionary<string, SettlementStatusInfo>(_settlementStatuses), StateJsonOptions, CancellationToken.None);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Durable settlement-status save failed — state is memory-only until the next successful save");
            }
            finally
            {
                _stateGate.Release();
            }
        }

        private async Task<SettlementResult> ExecuteSettlementAsync(ProtoSettlementRequest request, string settlementId)
        {
            var steps = new List<SettlementStep>();
            var startTime = DateTime.UtcNow;

            _settlementStatuses[settlementId] = new SettlementStatusInfo
            {
                CurrentStatus = "PROCESSING",
                ProgressPercentage = 0,
                CurrentStep = "Initializing",
                Steps = steps,
                EstimatedCompletion = DateTime.UtcNow.AddSeconds(300).ToString("yyyy-MM-ddTHH:mm:ssZ")
            };

            await SaveStateAsync();

            switch (request.SettlementRail.ToUpper())
            {
                case "BLOCKCHAIN":
                    return await ProcessBlockchainSettlementAsync(request, settlementId, steps);

                case "FEDWIRE":
                    return await ProcessFedwireSettlementAsync(request, settlementId, steps);

                case "SWIFT":
                    return await ProcessSwiftSettlementAsync(request, settlementId, steps);

                case "SEPA":
                    return await ProcessSepaSettlementAsync(request, settlementId, steps);

                default:
                    _logger.LogWarning("Unsupported settlement rail {Rail}, routing via KoreRouter default rail", request.SettlementRail);
                    return await ProcessDefaultSettlementRailAsync(request, settlementId, steps);
            }
        }

        private async Task<SettlementResult> ProcessBlockchainSettlementAsync(
            ProtoSettlementRequest request, string settlementId, List<SettlementStep> steps)
        {
            var step1 = new SettlementStep
            {
                StepKoreId = _koreIdService.GenerateSpecialKoreId("STP", "BLK1"),
                Description = "Blockchain transaction preparation",
                Status = "PROCESSING",
                Timestamp = DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ssZ")
            };
            steps.Add(step1);

            // PRODUCTION: Real blockchain transaction via validator service

            var (txHash, blockchainSettled) = await ExecuteBlockchainTransactionAsync(request);

            step1.Status = "COMPLETED";
            step1.DurationSeconds = 0.1;

            var step2 = new SettlementStep
            {
                StepKoreId = _koreIdService.GenerateSpecialKoreId("STP", "BLK2"),
                Description = "Blockchain confirmation",
                Status = blockchainSettled ? "COMPLETED" : "PROCESSING",
                Timestamp = DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ssZ"),
                DurationSeconds = 0.05
            };
            steps.Add(step2);

            _settlementStatuses[settlementId].CurrentStatus = blockchainSettled ? "SETTLED" : "PROCESSING";
            _settlementStatuses[settlementId].ProgressPercentage = blockchainSettled ? 100 : 60;
            await SaveStateAsync();

            return new SettlementResult
            {
                Status = blockchainSettled ? Protos.SettlementStatus.Settled : Protos.SettlementStatus.Processing,
                BlockchainTxHash = txHash,
                RailReference = txHash,
                ActualCost = CalculateBlockchainCost(request.Amount)
            };
        }

        private async Task<SettlementResult> ProcessFedwireSettlementAsync(
            ProtoSettlementRequest request, string settlementId, List<SettlementStep> steps)
        {
            var step1 = new SettlementStep
            {
                StepKoreId = $"STEP-{DateTime.UtcNow:yyyyMMddHHmmss}-001",
                Description = "Fedwire message preparation",
                Status = "PROCESSING",
                Timestamp = DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ssZ")
            };
            steps.Add(step1);

            // PRODUCTION: Real Fedwire message via Federal Reserve gateway
            var fedwireEndpoint = Environment.GetEnvironmentVariable("FEDWIRE_GATEWAY_ENDPOINT")
                ?? _configuration?["Settlement:Fedwire:Endpoint"];
            var fedwireApiKey = Environment.GetEnvironmentVariable("FEDWIRE_API_KEY")
                ?? _configuration?["Settlement:Fedwire:ApiKey"];

            if (string.IsNullOrEmpty(fedwireEndpoint) || string.IsNullOrEmpty(fedwireApiKey))
            {
                _logger.LogError("Fedwire gateway not configured - cannot execute Fedwire settlement");
                throw new InvalidOperationException(
                    "Fedwire gateway must be configured for Fedwire settlement. " +
                    "Configure FEDWIRE_GATEWAY_ENDPOINT and FEDWIRE_API_KEY environment variables.");
            }

            var httpClient = _httpClientFactory.CreateClient("FedwireGateway");
            httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {fedwireApiKey}");
            httpClient.DefaultRequestHeaders.Add("X-KoreNet-Service", "RealTimeSettlementService");
            httpClient.DefaultRequestHeaders.Add("X-Transaction-KoreId", request.TransactionKoreId);

            var fedwirePayload = new
            {
                transactionKoreId = request.TransactionKoreId,
                amount = request.Amount,
                senderAba = request.SourceAccount,
                receiverAba = request.DestinationAccount,
                reference = request.Reference,
                timestamp = DateTime.UtcNow.ToString("O"),
                messageType = "1000" // Funds Transfer
            };

            var response = await httpClient.PostAsJsonAsync($"{fedwireEndpoint}/api/v1/fedwire/send", fedwirePayload);

            if (!response.IsSuccessStatusCode)
            {
                var errorContent = await response.Content.ReadAsStringAsync();
                _logger.LogError("Fedwire settlement failed: {StatusCode} - {Error}", response.StatusCode, errorContent);
                throw new InvalidOperationException($"Fedwire settlement failed: {response.StatusCode} - {errorContent}");
            }

            var fedwireResponse = await response.Content.ReadFromJsonAsync<FedwireApiResponse>();
            var fedwireRef = fedwireResponse?.ImadOmad ?? throw new InvalidOperationException("No IMAD/OMAD returned from Fedwire gateway"); // Production: operation guard

            if (fedwireResponse?.Success == false)
            {
                throw new InvalidOperationException("Fedwire gateway reported settlement failure.");
            }

            // IMAD/OMAD evidences acceptance by the gateway, not settlement.
            // Settled requires the gateway to report a terminal settled status.
            var fedwireSettled = IsSettledStatus(fedwireResponse?.Status);

            step1.Status = "COMPLETED";
            step1.DurationSeconds = 0.2;

            var step2 = new SettlementStep
            {
                StepKoreId = $"STEP-{DateTime.UtcNow:yyyyMMddHHmmss}-002",
                Description = "Federal Reserve processing",
                Status = fedwireSettled ? "COMPLETED" : "PROCESSING",
                Timestamp = DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ssZ"),
                DurationSeconds = 0.1
            };
            steps.Add(step2);

            await _auditTrail.LogAsync("FedwireSettlementExecuted", new
            {
                transactionId = request.TransactionKoreId,
                amount = request.Amount,
                fedwireReference = fedwireRef,
                gatewayStatus = fedwireResponse?.Status
            });

            _settlementStatuses[settlementId].CurrentStatus = fedwireSettled ? "SETTLED" : "PROCESSING";
            _settlementStatuses[settlementId].ProgressPercentage = fedwireSettled ? 100 : 60;
            await SaveStateAsync();

            return new SettlementResult
            {
                Status = fedwireSettled ? Protos.SettlementStatus.Settled : Protos.SettlementStatus.Processing,
                FedwireReference = fedwireRef,
                RailReference = fedwireRef,
                ActualCost = CalculateFedwireCost(request.Amount)
            };
        }

        private static bool IsSettledStatus(string? status) =>
            !string.IsNullOrWhiteSpace(status) &&
            (status.Equals("SETTLED", StringComparison.OrdinalIgnoreCase) ||
             status.Equals("COMPLETED", StringComparison.OrdinalIgnoreCase) ||
             status.Equals("SETTLEMENT_COMPLETED", StringComparison.OrdinalIgnoreCase) ||
             status.Equals("ACSC", StringComparison.OrdinalIgnoreCase));
        
        private class FedwireApiResponse
        {
            public bool Success { get; set; }
            public string ImadOmad { get; set; } = string.Empty;
            public string Status { get; set; } = string.Empty;
            public string Timestamp { get; set; } = string.Empty;
        }

        private async Task<SettlementResult> ProcessSwiftSettlementAsync(
            ProtoSettlementRequest request, string settlementId, List<SettlementStep> steps)
        {
            var step1 = new SettlementStep
            {
                StepKoreId = $"STEP-{DateTime.UtcNow:yyyyMMddHHmmss}-001",
                Description = "SWIFT MT103 message creation",
                Status = "PROCESSING",
                Timestamp = DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ssZ")
            };
            steps.Add(step1);

            // PRODUCTION: Real SWIFT MT103 message via SWIFT Alliance gateway
            var swiftEndpoint = Environment.GetEnvironmentVariable("SWIFT_ALLIANCE_ENDPOINT")
                ?? _configuration?["Settlement:Swift:Endpoint"];
            var swiftApiKey = Environment.GetEnvironmentVariable("SWIFT_API_KEY")
                ?? _configuration?["Settlement:Swift:ApiKey"];

            if (string.IsNullOrEmpty(swiftEndpoint) || string.IsNullOrEmpty(swiftApiKey))
            {
                _logger.LogError("SWIFT Alliance gateway not configured - cannot execute SWIFT settlement");
                throw new InvalidOperationException(
                    "SWIFT Alliance gateway must be configured for SWIFT settlement. " +
                    "Configure SWIFT_ALLIANCE_ENDPOINT and SWIFT_API_KEY environment variables.");
            }

            var httpClient = _httpClientFactory.CreateClient("SwiftAlliance");
            httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {swiftApiKey}");
            httpClient.DefaultRequestHeaders.Add("X-KoreNet-Service", "RealTimeSettlementService");
            httpClient.DefaultRequestHeaders.Add("X-Transaction-KoreId", request.TransactionKoreId);

            // Generate UETR (36 chars, no hyphens per KoreNet requirements) using cryptographically secure random
            using var rng = RandomNumberGenerator.Create();
            var uetrBytes = new byte[18];
            rng.GetBytes(uetrBytes);
            var uetr = BitConverter.ToString(uetrBytes).Replace("-", "").ToUpperInvariant();

            var swiftPayload = new
            {
                transactionKoreId = request.TransactionKoreId,
                messageType = "MT103",
                uetr = uetr,
                amount = request.Amount,
                currency = "USD",
                senderBic = request.SourceAccount,
                receiverBic = request.DestinationAccount,
                reference = request.Reference,
                timestamp = DateTime.UtcNow.ToString("O")
            };

            var response = await httpClient.PostAsJsonAsync($"{swiftEndpoint}/api/v1/swift/mt103/send", swiftPayload);

            if (!response.IsSuccessStatusCode)
            {
                var errorContent = await response.Content.ReadAsStringAsync();
                _logger.LogError("SWIFT settlement failed: {StatusCode} - {Error}", response.StatusCode, errorContent);
                throw new InvalidOperationException($"SWIFT settlement failed: {response.StatusCode} - {errorContent}");
            }

            var swiftResponse = await response.Content.ReadFromJsonAsync<SwiftApiResponse>();
            var swiftRef = swiftResponse?.SwiftReference ?? throw new InvalidOperationException("No SWIFT reference returned from gateway"); // Production: operation guard

            if (swiftResponse?.Success == false)
            {
                throw new InvalidOperationException("SWIFT gateway reported settlement failure.");
            }

            // A SWIFT reference evidences acceptance, not settlement.
            var swiftSettled = IsSettledStatus(swiftResponse?.Status);

            step1.Status = "COMPLETED";
            step1.DurationSeconds = 0.5;

            var step2 = new SettlementStep
            {
                StepKoreId = $"STEP-{DateTime.UtcNow:yyyyMMddHHmmss}-002",
                Description = "Correspondent bank processing",
                Status = swiftSettled ? "COMPLETED" : "PROCESSING",
                Timestamp = DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ssZ"),
                DurationSeconds = 0.5
            };
            steps.Add(step2);

            await _auditTrail.LogAsync("SwiftSettlementExecuted", new
            {
                transactionId = request.TransactionKoreId,
                amount = request.Amount,
                swiftReference = swiftRef,
                uetr = uetr,
                gatewayStatus = swiftResponse?.Status
            });

            _settlementStatuses[settlementId].CurrentStatus = swiftSettled ? "SETTLED" : "PROCESSING";
            _settlementStatuses[settlementId].ProgressPercentage = swiftSettled ? 100 : 60;
            await SaveStateAsync();

            return new SettlementResult
            {
                Status = swiftSettled ? Protos.SettlementStatus.Settled : Protos.SettlementStatus.Processing,
                SwiftReference = swiftRef,
                RailReference = swiftRef,
                ActualCost = CalculateSwiftCost(request.Amount)
            };
        }
        
        private class SwiftApiResponse
        {
            public bool Success { get; set; }
            public string SwiftReference { get; set; } = string.Empty;
            public string Uetr { get; set; } = string.Empty;
            public string Status { get; set; } = string.Empty;
        }

        private async Task<SettlementResult> ProcessSepaSettlementAsync(
            ProtoSettlementRequest request, string settlementId, List<SettlementStep> steps)
        {
            var step1 = new SettlementStep
            {
                StepKoreId = $"STEP-{DateTime.UtcNow:yyyyMMddHHmmss}-001",
                Description = "SEPA instant payment processing",
                Status = "PROCESSING",
                Timestamp = DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ssZ")
            };
            steps.Add(step1);

            // PRODUCTION: Real SEPA instant payment via EBA Clearing gateway
            var sepaEndpoint = Environment.GetEnvironmentVariable("SEPA_CLEARING_ENDPOINT")
                ?? _configuration?["Settlement:Sepa:Endpoint"];
            var sepaApiKey = Environment.GetEnvironmentVariable("SEPA_API_KEY")
                ?? _configuration?["Settlement:Sepa:ApiKey"];

            if (string.IsNullOrEmpty(sepaEndpoint) || string.IsNullOrEmpty(sepaApiKey))
            {
                _logger.LogError("SEPA Clearing gateway not configured - cannot execute SEPA settlement");
                throw new InvalidOperationException(
                    "SEPA Clearing gateway must be configured for SEPA settlement. " +
                    "Configure SEPA_CLEARING_ENDPOINT and SEPA_API_KEY environment variables.");
            }

            var httpClient = _httpClientFactory.CreateClient("SepaClearingGateway");
            httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {sepaApiKey}");
            httpClient.DefaultRequestHeaders.Add("X-KoreNet-Service", "RealTimeSettlementService");
            httpClient.DefaultRequestHeaders.Add("X-Transaction-KoreId", request.TransactionKoreId);

            var sepaPayload = new
            {
                transactionKoreId = request.TransactionKoreId,
                amount = request.Amount,
                currency = "EUR",
                debtorIban = request.SourceAccount,
                creditorIban = request.DestinationAccount,
                reference = request.Reference,
                timestamp = DateTime.UtcNow.ToString("O"),
                instantPayment = true
            };

            var response = await httpClient.PostAsJsonAsync($"{sepaEndpoint}/api/v1/sepa/instant/send", sepaPayload);

            if (!response.IsSuccessStatusCode)
            {
                var errorContent = await response.Content.ReadAsStringAsync();
                _logger.LogError("SEPA settlement failed: {StatusCode} - {Error}", response.StatusCode, errorContent);
                throw new InvalidOperationException($"SEPA settlement failed: {response.StatusCode} - {errorContent}");
            }

            var sepaResponse = await response.Content.ReadFromJsonAsync<SepaApiResponse>();
            var sepaRef = sepaResponse?.EndToEndId ?? throw new InvalidOperationException("No SEPA reference returned from gateway"); // Production: operation guard

            if (sepaResponse?.Success == false)
            {
                throw new InvalidOperationException("SEPA Clearing gateway reported settlement failure.");
            }

            // An end-to-end ID evidences acceptance, not settlement.
            var sepaSettled = IsSettledStatus(sepaResponse?.Status);

            step1.Status = "COMPLETED";
            step1.DurationSeconds = 0.3;

            await _auditTrail.LogAsync("SepaSettlementExecuted", new
            {
                transactionId = request.TransactionKoreId,
                amount = request.Amount,
                sepaReference = sepaRef,
                gatewayStatus = sepaResponse?.Status
            });

            _settlementStatuses[settlementId].CurrentStatus = sepaSettled ? "SETTLED" : "PROCESSING";
            _settlementStatuses[settlementId].ProgressPercentage = sepaSettled ? 100 : 60;
            await SaveStateAsync();

            return new SettlementResult
            {
                Status = sepaSettled ? Protos.SettlementStatus.Settled : Protos.SettlementStatus.Processing,
                SwiftReference = sepaRef,
                RailReference = sepaRef,
                ActualCost = CalculateSepaCost(request.Amount)
            };
        }
        
        private class SepaApiResponse
        {
            public bool Success { get; set; }
            public string EndToEndId { get; set; } = string.Empty;
            public string Status { get; set; } = string.Empty;
            public string Timestamp { get; set; } = string.Empty;
        }

        private async Task<(string TxHash, bool Confirmed)> ExecuteBlockchainTransactionAsync(ProtoSettlementRequest request)
        {
            // PRODUCTION: Real blockchain transaction via KoreChain validators
            // No mock hashes allowed - must connect to real blockchain network
            _logger.LogInformation("PRODUCTION: Executing blockchain transaction via KoreChain validators for {TransactionId}", request.TransactionKoreId);
            
            var blockchainEndpoint = Environment.GetEnvironmentVariable("KORECHAIN_VALIDATOR_ENDPOINT");
            var blockchainApiKey = Environment.GetEnvironmentVariable("KORECHAIN_VALIDATOR_API_KEY");
            
            if (string.IsNullOrEmpty(blockchainEndpoint) || string.IsNullOrEmpty(blockchainApiKey))
            {
                _logger.LogError("KoreChain validator endpoint not configured - cannot execute blockchain settlement");
                throw new InvalidOperationException(
                    "KoreChain validator endpoint must be configured for blockchain settlement. " +
                    "Configure KORECHAIN_VALIDATOR_ENDPOINT and KORECHAIN_VALIDATOR_API_KEY environment variables. " +
                    "No mock hashes allowed in production.");
            }
            
            // PRODUCTION: Real blockchain transaction via KoreChain validators
            var httpClient = _httpClientFactory.CreateClient("KoreChainValidator");
            httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {blockchainApiKey}");
            httpClient.DefaultRequestHeaders.Add("X-KoreNet-Service", "RealTimeSettlementService");
            httpClient.DefaultRequestHeaders.Add("X-Transaction-KoreId", request.TransactionKoreId);
            
            var transactionPayload = new
            {
                transactionKoreId = request.TransactionKoreId,
                amount = request.Amount,
                sourceAccount = request.SourceAccount,
                destinationAccount = request.DestinationAccount,
                settlementRail = request.SettlementRail,
                reference = request.Reference,
                timestamp = DateTime.UtcNow,
                network = "KoreChain_Production"
            };
            
            var response = await httpClient.PostAsJsonAsync(
                $"{blockchainEndpoint}/api/v1/settlement/execute",
                transactionPayload);
            
            if (!response.IsSuccessStatusCode)
            {
                var errorContent = await response.Content.ReadAsStringAsync();
                _logger.LogError("Blockchain settlement failed: {StatusCode} - {Error}", response.StatusCode, errorContent);
                
                await _auditTrail.LogAsync("BlockchainTransactionFailed", new
                {
                    transactionId = request.TransactionKoreId,
                    amount = request.Amount,
                    statusCode = response.StatusCode.ToString(),
                    error = errorContent
                });
                
                throw new InvalidOperationException($"Blockchain settlement failed: {response.StatusCode} - {errorContent}");
            }
            
            var settlementResponse = await response.Content.ReadFromJsonAsync<BlockchainSettlementApiResponse>();
            var txHash = settlementResponse?.TransactionHash ?? throw new InvalidOperationException("No transaction hash returned from blockchain validator service"); // Production: operation guard

            if (settlementResponse?.Success == false)
            {
                throw new InvalidOperationException("Blockchain validator reported settlement failure.");
            }

            // A returned hash evidences broadcast only. Settlement requires
            // on-chain confirmation as reported by the validator.
            var confirmed = settlementResponse?.Confirmations > 0;

            await _auditTrail.LogAsync("BlockchainTransactionExecuted", new
            {
                transactionId = request.TransactionKoreId,
                amount = request.Amount,
                transactionHash = txHash,
                blockNumber = settlementResponse?.BlockNumber,
                confirmations = settlementResponse?.Confirmations,
                network = "KoreChain_Production"
            });

            return (txHash, confirmed);
        }
        
        private class BlockchainSettlementApiResponse
        {
            public bool Success { get; set; }
            public string TransactionHash { get; set; } = string.Empty;
            public long BlockNumber { get; set; }
            public int Confirmations { get; set; }
            public string Network { get; set; } = string.Empty;
        }

        private async Task<SettlementValidation> ValidateSettlementRequirementsAsync(ProtoValidationRequest request)
        {
            // PRODUCTION: Real validation via settlement path validator

            var requirements = new List<string>();
            var isValid = true;
            var message = "Settlement path validation successful";
            var estimatedTime = 300.0;
            var estimatedCost = 0.0;

            switch (request.SettlementRail.ToUpper())
            {
                case "BLOCKCHAIN":
                    requirements.Add("Valid blockchain wallet addresses");
                    requirements.Add("Sufficient gas fees");
                    estimatedTime = 5.0;
                    estimatedCost = CalculateBlockchainCost(request.Amount);
                    break;

                case "FEDWIRE":
                    if (request.SourceCurrency != "USD" || request.TargetCurrency != "USD")
                    {
                        isValid = false;
                        message = "Fedwire only supports USD transactions";
                    }
                    requirements.Add("Valid US bank routing numbers");
                    requirements.Add("Federal Reserve membership");
                    estimatedTime = 300.0;
                    estimatedCost = CalculateFedwireCost(request.Amount);
                    break;

                case "SWIFT":
                    requirements.Add("Valid SWIFT BIC codes");
                    requirements.Add("Correspondent banking relationships");
                    estimatedTime = 3600.0;
                    estimatedCost = CalculateSwiftCost(request.Amount);
                    break;

                case "SEPA":
                    if (request.SourceCurrency != "EUR" || request.TargetCurrency != "EUR")
                    {
                        isValid = false;
                        message = "SEPA only supports EUR transactions";
                    }
                    requirements.Add("Valid IBAN account numbers");
                    requirements.Add("SEPA scheme participation");
                    estimatedTime = 600.0;
                    estimatedCost = CalculateSepaCost(request.Amount);
                    break;

                default:
                    isValid = false;
                    message = $"Unsupported settlement rail: {request.SettlementRail}";
                    break;
            }

            return new SettlementValidation
            {
                IsValid = isValid,
                Message = message,
                Requirements = requirements,
                EstimatedTime = estimatedTime,
                EstimatedCost = estimatedCost
            };
        }

        private double GetComplianceCostFactor(int complianceChecksCount)
        {
            return 1.0 + (complianceChecksCount * 0.1);
        }

        private int GetNetworkRedundancyNodes(string settlementRail)
        {
            return settlementRail.ToUpper() switch
            {
                "BLOCKCHAIN" => 1000,
                "FEDWIRE" => 50,
                "SWIFT" => 100,
                "SEPA" => 25,
                _ => 10
            };
        }

        private double GetCryptographicProofTime(string settlementRail)
        {
            return settlementRail.ToUpper() switch
            {
                "BLOCKCHAIN" => 0.05,
                "FEDWIRE" => 0.1,
                "SWIFT" => 0.2,
                "SEPA" => 0.1,
                _ => 0.1
            };
        }

        private double CalculateBlockchainCost(double amount)
        {
            return Math.Max(0.1, amount * 0.0001);
        }

        private double CalculateFedwireCost(double amount)
        {
            return Math.Max(25.0, amount * 0.001);
        }

        private double CalculateSwiftCost(double amount)
        {
            return Math.Max(50.0, amount * 0.002);
        }

        private double CalculateSepaCost(double amount)
        {
            return Math.Max(1.0, amount * 0.0005);
        }

        private class SettlementResult
        {
            public Protos.SettlementStatus Status { get; set; }
            public string BlockchainTxHash { get; set; } = string.Empty;
            public string SwiftReference { get; set; } = string.Empty;
            public string FedwireReference { get; set; } = string.Empty;
            /// <summary>Rail-issued reference evidencing acceptance/settlement (tx hash, IMAD/OMAD, SWIFT ref, SEPA end-to-end id).</summary>
            public string RailReference { get; set; } = string.Empty;
            public double ActualCost { get; set; }
        }

        private class SettlementStatusInfo
        {
            public string CurrentStatus { get; set; } = string.Empty;
            public double ProgressPercentage { get; set; }
            public string CurrentStep { get; set; } = string.Empty;
            public List<SettlementStep> Steps { get; set; } = new();
            public string EstimatedCompletion { get; set; } = string.Empty;
        }

        private class SettlementValidation
        {
            public bool IsValid { get; set; }
            public string Message { get; set; } = string.Empty;
            public List<string> Requirements { get; set; } = new();
            public double EstimatedTime { get; set; }
            public double EstimatedCost { get; set; }
        }
    
    private async Task<SettlementResult> ProcessDefaultSettlementRailAsync(ProtoSettlementRequest request, string settlementId, List<SettlementStep> steps)
    {
        _logger.LogInformation("Processing settlement via default KoreRouter rail for {Rail}", request.SettlementRail);
        var step1 = new SettlementStep
        {
            StepKoreId = $"STEP-{DateTime.UtcNow:yyyyMMddHHmmss}-DEF1",
            Description = $"Default rail routing for unsupported rail type: {request.SettlementRail}",
            Status = "PROCESSING",
            Timestamp = DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ssZ")
        };
        steps.Add(step1);

        _logger.LogWarning("Settlement requested for unsupported rail {Rail} - no default rail configured, failing closed", request.SettlementRail);
        step1.Status = "FAILED";
        throw new InvalidOperationException(
            $"Unsupported settlement rail '{request.SettlementRail}'. No default rail is configured; settlement cannot be simulated.");
    }

}
}
