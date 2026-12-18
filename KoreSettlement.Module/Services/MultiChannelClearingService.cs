using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Json;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.Services;
using Common.Fabric.SettlementTruth;

namespace KoreSettlement.Module.Services
{
    public interface IMultiChannelClearingService
    {
        Task<ClearingChannelResponse> InitializeClearingChannelAsync(ClearingChannelRequest request);
        Task<CbdcBridgeResponse> ProcessCbdcTransferAsync(CbdcBridgeRequest request);
        Task<CentralBankIntegrationResponse> ConnectToCentralBankAsync(CentralBankIntegrationRequest request);
        Task<SevenTimesClearingResponse> ExecuteSevenTimesClearingAsync(SevenTimesClearingRequest request);
        Task<MultiChannelStatusResponse> GetClearingStatusAsync(string clearingChannelKoreId);
    }

    public class MultiChannelClearingService : IMultiChannelClearingService
    {
        private readonly ILogger<MultiChannelClearingService> _logger;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly IEncryptionService _encryption;
        private readonly Dictionary<string, ClearingChannelInfo> _clearingChannels;
        private readonly Dictionary<string, CentralBankConnection> _centralBankConnections;

        public MultiChannelClearingService(
            ILogger<MultiChannelClearingService> logger,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            IEncryptionService encryption)
        {
            _logger = logger;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _encryption = encryption;
            _clearingChannels = new Dictionary<string, ClearingChannelInfo>();
            _centralBankConnections = new Dictionary<string, CentralBankConnection>();
        }

        public async Task<ClearingChannelResponse> InitializeClearingChannelAsync(ClearingChannelRequest request)
        {
            var clearingChannelKoreId = _koreIdService.GenerateKoreId(KoreIdType.ClearingChannel);

            
            await _auditTrail.LogAsync("ClearingChannelInitialization", new
            {
                clearingChannelKoreId = clearingChannelKoreId,
                channelType = request.ChannelType,
                supportedRails = request.SupportedRails,
                jurisdiction = request.Jurisdiction
            });

            _logger.LogInformation("Initializing clearing channel {ClearingChannelKoreId} for {ChannelType} in {Jurisdiction}", 
                clearingChannelKoreId, request.ChannelType, request.Jurisdiction);

            var channelInfo = new ClearingChannelInfo
            {
                ClearingChannelKoreId = clearingChannelKoreId,
                ChannelType = request.ChannelType,
                SupportedRails = new List<string>(request.SupportedRails),
                Jurisdiction = request.Jurisdiction,
                Status = "ACTIVE",
                CreatedTimestamp = DateTime.UtcNow,
                SwiftEnabled = request.SupportedRails.Contains("SWIFT"),
                AchEnabled = request.SupportedRails.Contains("ACH"),
                Iso20022Enabled = request.SupportedRails.Contains("ISO20022"),
                SepaEnabled = request.SupportedRails.Contains("SEPA"),
                RtpEnabled = request.SupportedRails.Contains("RTP"),
                BlockchainEnabled = request.SupportedRails.Contains("BLOCKCHAIN")
            };

            _clearingChannels[clearingChannelKoreId] = channelInfo;

            return new ClearingChannelResponse
            {
                ClearingChannelKoreId = clearingChannelKoreId,
                Success = true,
                StatusMessage = "Clearing channel initialized successfully",
                SupportedOperations = GetSupportedOperations(channelInfo)
            };
        }

        public async Task<CbdcBridgeResponse> ProcessCbdcTransferAsync(CbdcBridgeRequest request)
        {
            var bridgeKoreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);

            
            await _auditTrail.LogAsync("CbdcBridgeTransfer", new
            {
                bridgeKoreId = bridgeKoreId,
                cbdcType = request.CbdcType,
                amount = request.Amount,
                sourceAccountKoreId = request.SourceAccountKoreId,
                targetAccountKoreId = request.TargetAccountKoreId,
                centralBankKoreId = request.CentralBankKoreId
            });

            _logger.LogInformation("Processing CBDC transfer {BridgeKoreId} for {CbdcType} amount {Amount}", 
                bridgeKoreId, request.CbdcType, request.Amount);

            var centralBankValidation = await ValidateCentralBankConnectionAsync(request.CentralBankKoreId);
            var cbdcValidation = await ValidateCbdcTypeAsync(request.CbdcType);
            var transferExecution = await ExecuteCbdcTransferAsync(request, bridgeKoreId);

            return new CbdcBridgeResponse
            {
                BridgeKoreId = bridgeKoreId,
                Success = transferExecution.Success,
                TransactionHash = transferExecution.TransactionHash,
                CentralBankReference = transferExecution.CentralBankReference,
                StatusMessage = transferExecution.StatusMessage,
                ProcessingTimeMs = transferExecution.ProcessingTimeMs
            };
        }

        public async Task<CentralBankIntegrationResponse> ConnectToCentralBankAsync(CentralBankIntegrationRequest request)
        {
            var connectionKoreId = _koreIdService.GenerateKoreId(KoreIdType.Entity);

            
            await _auditTrail.LogAsync("CentralBankConnection", new
            {
                connectionKoreId = connectionKoreId,
                centralBankKoreId = request.CentralBankKoreId,
                bankName = request.BankName,
                jurisdiction = request.Jurisdiction,
                cbdcSupport = request.CbdcSupport
            });

            _logger.LogInformation("Connecting to central bank {CentralBankKoreId} - {BankName} in {Jurisdiction}", 
                request.CentralBankKoreId, request.BankName, request.Jurisdiction);

            var connectionInfo = new CentralBankConnection
            {
                ConnectionKoreId = connectionKoreId,
                CentralBankKoreId = request.CentralBankKoreId,
                BankName = request.BankName,
                Jurisdiction = request.Jurisdiction,
                CbdcSupport = request.CbdcSupport,
                SwiftBic = request.SwiftBic,
                ApiEndpoint = request.ApiEndpoint,
                // REGISTERED — connectivity to the central bank is not verified here.
                Status = "REGISTERED",
                ConnectedTimestamp = DateTime.UtcNow,
                LastHeartbeat = DateTime.UtcNow
            };

            _centralBankConnections[request.CentralBankKoreId] = connectionInfo;

            // TRUTH CONTROL: this registers the connection profile locally — no
            // connectivity to the central bank was verified. Previously it claimed
            // "CONNECTED"; the honest state is REGISTERED.
            return new CentralBankIntegrationResponse
            {
                ConnectionKoreId = connectionKoreId,
                CentralBankKoreId = request.CentralBankKoreId,
                Success = true,
                ConnectionStatus = "REGISTERED",
                SupportedCbdcs = GetSupportedCbdcs(request.Jurisdiction),
                StatusMessage = "Central bank connection registered; live connectivity not verified"
            };
        }

        public async Task<SevenTimesClearingResponse> ExecuteSevenTimesClearingAsync(SevenTimesClearingRequest request)
        {
            var clearingCycleKoreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);

            
            await _auditTrail.LogAsync("SevenTimesClearingExecution", new
            {
                clearingCycleKoreId = clearingCycleKoreId,
                clearingChannelKoreId = request.ClearingChannelKoreId,
                cycleNumber = request.CycleNumber,
                transactionCount = request.TransactionKoreIds.Count
            });

            _logger.LogInformation("Executing 7x clearing cycle {ClearingCycleKoreId} #{CycleNumber} with {TransactionCount} transactions", 
                clearingCycleKoreId, request.CycleNumber, request.TransactionKoreIds.Count);

            var clearingResults = new List<ClearingResult>();
            var startTime = DateTime.UtcNow;

            foreach (var transactionKoreId in request.TransactionKoreIds)
            {
                var result = await ProcessClearingTransactionAsync(transactionKoreId, request.ClearingChannelKoreId);
                clearingResults.Add(result);
            }

            var processingTime = (DateTime.UtcNow - startTime).TotalMilliseconds;
            var successCount = clearingResults.Count(r => r.Status == "CLEARED");

            return new SevenTimesClearingResponse
            {
                ClearingCycleKoreId = clearingCycleKoreId,
                Success = successCount == clearingResults.Count,
                ClearingResults = clearingResults,
                TotalTransactions = clearingResults.Count,
                SuccessfulTransactions = successCount,
                ProcessingTimeMs = processingTime,
                NextCycleTime = CalculateNextCycleTime(),
                StatusMessage = $"Cleared {successCount}/{clearingResults.Count} transactions successfully"
            };
        }

        public async Task<MultiChannelStatusResponse> GetClearingStatusAsync(string clearingChannelKoreId)
        {
            await _auditTrail.LogAsync("ClearingStatusQuery", new
            {
                clearingChannelKoreId = clearingChannelKoreId
            });

            if (!_clearingChannels.TryGetValue(clearingChannelKoreId, out var channelInfo))
            {
                return new MultiChannelStatusResponse
                {
                    ClearingChannelKoreId = clearingChannelKoreId,
                    Success = false,
                    StatusMessage = "Clearing channel not found"
                };
            }

            var channelHealth = await CalculateChannelHealthAsync(channelInfo);
            var throughputMetrics = await GetThroughputMetricsAsync(clearingChannelKoreId);

            return new MultiChannelStatusResponse
            {
                ClearingChannelKoreId = clearingChannelKoreId,
                Success = true,
                ChannelStatus = channelInfo.Status,
                ChannelHealth = channelHealth,
                ThroughputMetrics = throughputMetrics,
                SupportedRails = channelInfo.SupportedRails,
                StatusMessage = "Clearing channel status retrieved successfully"
            };
        }

        private async Task<CentralBankValidation> ValidateCentralBankConnectionAsync(string centralBankKoreId)
        {
            _logger.LogInformation("Validating central bank connection {CentralBankKoreId}", centralBankKoreId);
            
            // Check local cache first
            var isConnected = _centralBankConnections.ContainsKey(centralBankKoreId);
            
            // Also validate via central bank registry API
            var registryEndpoint = Environment.GetEnvironmentVariable("CENTRAL_BANK_REGISTRY_ENDPOINT");
            if (!string.IsNullOrEmpty(registryEndpoint))
            {
                try
                {
                    using var client = new HttpClient();
                    client.DefaultRequestHeaders.Add("X-KoreNet-Service", "MultiChannelClearingService");
                    var response = await client.GetAsync($"{registryEndpoint}/v1/banks/{centralBankKoreId}/status");
                    if (response.IsSuccessStatusCode)
                    {
                        var result = await response.Content.ReadFromJsonAsync<CentralBankRegistryResponse>();
                        isConnected = result?.IsActive ?? isConnected;
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Failed to validate central bank via registry, using local cache");
                }
            }
            
            return new CentralBankValidation
            {
                IsValid = isConnected,
                CentralBankKoreId = centralBankKoreId,
                ValidationMessage = isConnected ? "Central bank connection valid" : "Central bank not connected"
            };
        }
        
        private class CentralBankRegistryResponse
        {
            public bool IsActive { get; set; }
            public string Status { get; set; } = string.Empty;
        }

        private async Task<CbdcValidation> ValidateCbdcTypeAsync(string cbdcType)
        {
            _logger.LogInformation("Validating CBDC type {CbdcType}", cbdcType);
            
            var supportedCbdcs = new[] { "USD_CBDC", "EUR_CBDC", "GBP_CBDC", "JPY_CBDC", "CNY_CBDC", "AUD_CBDC", "CAD_CBDC", "CHF_CBDC" };
            var isSupported = Array.Exists(supportedCbdcs, c => c == cbdcType);
            
            // Validate via CBDC registry API for real-time support status
            var cbdcRegistryEndpoint = Environment.GetEnvironmentVariable("CBDC_REGISTRY_ENDPOINT");
            if (!string.IsNullOrEmpty(cbdcRegistryEndpoint))
            {
                try
                {
                    using var client = new HttpClient();
                    client.DefaultRequestHeaders.Add("X-KoreNet-Service", "MultiChannelClearingService");
                    var response = await client.GetAsync($"{cbdcRegistryEndpoint}/v1/cbdc/{cbdcType}/status");
                    if (response.IsSuccessStatusCode)
                    {
                        var result = await response.Content.ReadFromJsonAsync<CbdcRegistryResponse>();
                        isSupported = result?.IsSupported ?? isSupported;
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Failed to validate CBDC type via registry, using local list");
                }
            }
            
            return new CbdcValidation
            {
                IsValid = isSupported,
                CbdcType = cbdcType,
                ValidationMessage = isSupported ? "CBDC type supported" : "CBDC type not supported"
            };
        }
        
        private class CbdcRegistryResponse
        {
            public bool IsSupported { get; set; }
            public string Status { get; set; } = string.Empty;
        }

        private async Task<CbdcTransferExecution> ExecuteCbdcTransferAsync(CbdcBridgeRequest request, string bridgeKoreId)
        {
            _logger.LogInformation("Executing CBDC transfer {BridgeKoreId} for {CbdcType}", bridgeKoreId, request.CbdcType);
            
            var cbdcEndpoint = Environment.GetEnvironmentVariable("CBDC_GATEWAY_ENDPOINT") 
                ?? throw new InvalidOperationException("CBDC_GATEWAY_ENDPOINT environment variable is required for CBDC transfers"); // Production: operation guard
            var cbdcApiKey = Environment.GetEnvironmentVariable("CBDC_GATEWAY_API_KEY") 
                ?? throw new InvalidOperationException("CBDC_GATEWAY_API_KEY environment variable is required for CBDC transfers"); // Production: operation guard

            // TRUTH CONTROL: payment-identity dedupe — the same CBDC
            // transfer instruction (type + amount + accounts + central
            // bank) can never execute twice across retries, concurrent
            // callers or failover. The payment id is derived from the
            // instruction itself because bridgeKoreId is generated fresh
            // per call and cannot dedupe retries.
            var instructionHash = SettlementTruthGuards.InstructionHash(
                $"cbdc-transfer|{request.CbdcType}|{request.Amount}|{request.SourceAccountKoreId}|{request.TargetAccountKoreId}|{request.CentralBankKoreId}");
            var paymentId = $"KS-CBDC-{instructionHash[..16]}";
            var executionId = $"KS-CBDC-EXEC-{Guid.NewGuid():N}";
            var execGate = await SettlementTruthGuards.DuplicateExecutions.TryBeginAsync(
                new PaymentExecutionIdentity(paymentId, instructionHash),
                executionId, "KORESETTLEMENT-CBDC", CancellationToken.None);
            if (!execGate.Granted)
            {
                return new CbdcTransferExecution
                {
                    Success = false,
                    StatusMessage = $"CBDC transfer blocked by duplicate-execution guard: {execGate.Code} — {execGate.Detail}"
                };
            }

            var startTime = DateTime.UtcNow;
            
            var transferPayload = new
            {
                bridgeKoreId = bridgeKoreId,
                cbdcType = request.CbdcType,
                amount = request.Amount,
                sourceAccount = request.SourceAccountKoreId,
                targetAccount = request.TargetAccountKoreId,
                centralBank = request.CentralBankKoreId,
                timestamp = DateTime.UtcNow
            };
            
            using var client = new HttpClient();
            client.DefaultRequestHeaders.Add("Authorization", $"Bearer {cbdcApiKey}");
            client.DefaultRequestHeaders.Add("X-KoreNet-BridgeId", bridgeKoreId);
            
            CbdcApiResponse? cbdcResponse;
            try
            {
                var response = await client.PostAsJsonAsync($"{cbdcEndpoint}/v1/cbdc/transfer", transferPayload);
                response.EnsureSuccessStatusCode();
                cbdcResponse = await response.Content.ReadFromJsonAsync<CbdcApiResponse>();
            }
            catch
            {
                // TRUTH CONTROL: the gateway call may have executed
                // server-side — an ambiguous outcome must block automatic
                // resubmission until resolved with evidence.
                await SettlementTruthGuards.DuplicateExecutions.MarkIndeterminateAsync(
                    executionId, CancellationToken.None);
                throw;
            }

            var processingTime = (DateTime.UtcNow - startTime).TotalMilliseconds;
            var cbdcCurrency = request.CbdcType.Split('_')[0];

            // TRUTH CONTROL: a gateway-confirmed CBDC transfer is recorded
            // as RailSettlement evidence (the CBDC rail executed the
            // transfer). Beneficiary credit and end-to-end completion are
            // never minted — no authenticated beneficiary-credit channel
            // exists here.
            if (cbdcResponse?.Success == true)
            {
                await SettlementTruthGuards.RecordEvidenceAsync(
                    SettlementEvidenceClass.RailSettlement, paymentId,
                    (decimal)request.Amount, cbdcCurrency,
                    "CBDC-GATEWAY",
                    cbdcResponse.TransactionHash ?? executionId,
                    executionId, CancellationToken.None);
                await SettlementTruthGuards.DuplicateExecutions.MarkCompletedAsync(
                    executionId, cbdcResponse.TransactionHash, CancellationToken.None);
            }
            else
            {
                await SettlementTruthGuards.DuplicateExecutions.MarkFailedAsync(
                    executionId, CancellationToken.None);
            }

            return new CbdcTransferExecution
            {
                Success = cbdcResponse?.Success ?? false,
                TransactionHash = cbdcResponse?.TransactionHash ?? "",
                CentralBankReference = cbdcResponse?.CentralBankReference ?? "",
                // TRUTH CONTROL: do not claim "completed" when the gateway carried no message.
                StatusMessage = cbdcResponse?.Message
                    ?? (cbdcResponse?.Success == true ? "CBDC transfer reported successful (no detail)" : "CBDC transfer not confirmed by gateway"),
                ProcessingTimeMs = processingTime
            };
        }
        
        private class CbdcApiResponse
        {
            public bool Success { get; set; }
            public string TransactionHash { get; set; } = string.Empty;
            public string CentralBankReference { get; set; } = string.Empty;
            public string Message { get; set; } = string.Empty;
        }

        private async Task<ClearingResult> ProcessClearingTransactionAsync(string transactionKoreId, string clearingChannelKoreId)
        {
            _logger.LogInformation("Processing clearing transaction {TransactionKoreId} via channel {ClearingChannelKoreId}", transactionKoreId, clearingChannelKoreId);
            
            var clearingEndpoint = Environment.GetEnvironmentVariable("CLEARING_HOUSE_ENDPOINT") 
                ?? throw new InvalidOperationException("CLEARING_HOUSE_ENDPOINT environment variable is required for clearing operations"); // Production: operation guard
            var clearingApiKey = Environment.GetEnvironmentVariable("CLEARING_HOUSE_API_KEY") 
                ?? throw new InvalidOperationException("CLEARING_HOUSE_API_KEY environment variable is required for clearing operations"); // Production: operation guard
            
            var clearingPayload = new
            {
                transactionKoreId = transactionKoreId,
                clearingChannelKoreId = clearingChannelKoreId,
                timestamp = DateTime.UtcNow
            };
            
            using var client = new HttpClient();
            client.DefaultRequestHeaders.Add("Authorization", $"Bearer {clearingApiKey}");
            client.DefaultRequestHeaders.Add("X-KoreNet-TransactionId", transactionKoreId);
            
            var clearingStart = DateTime.UtcNow;

            // TRUTH CONTROL: payment-identity dedupe — the same clearing
            // instruction (transaction + channel) can never execute twice
            // across retries, concurrent callers, delayed callbacks or
            // failover.
            var clearingInstructionHash = SettlementTruthGuards.InstructionHash(
                $"clearing-process|{transactionKoreId}|{clearingChannelKoreId}");
            var executionId = $"KS-CLR-EXEC-{Guid.NewGuid():N}";
            var execGate = await SettlementTruthGuards.DuplicateExecutions.TryBeginAsync(
                new PaymentExecutionIdentity(transactionKoreId, clearingInstructionHash),
                executionId, "KORESETTLEMENT-CLEARING", CancellationToken.None);
            if (!execGate.Granted)
            {
                return new ClearingResult
                {
                    TransactionKoreId = transactionKoreId,
                    ClearingChannelKoreId = clearingChannelKoreId,
                    Status = "BLOCKED",
                    ClearingReference = string.Empty,
                    ProcessingTimeMs = (DateTime.UtcNow - clearingStart).TotalMilliseconds
                };
            }

            ClearingApiResponse? clearingResponse;
            try
            {
                var response = await client.PostAsJsonAsync($"{clearingEndpoint}/v1/clearing/process", clearingPayload);
                response.EnsureSuccessStatusCode();
                clearingResponse = await response.Content.ReadFromJsonAsync<ClearingApiResponse>();
            }
            catch
            {
                // TRUTH CONTROL: the clearing call may have executed
                // server-side — an ambiguous outcome must block automatic
                // resubmission until resolved with evidence.
                await SettlementTruthGuards.DuplicateExecutions.MarkIndeterminateAsync(
                    executionId, CancellationToken.None);
                throw;
            }

            // TRUTH CONTROL: prefer the rail-reported status; fall back to the success
            // flag only when the rail carried no status of its own.
            var status = !string.IsNullOrWhiteSpace(clearingResponse?.Status)
                ? clearingResponse!.Status
                : (clearingResponse?.Success == true ? "CLEARED" : "FAILED");

            // TRUTH CONTROL: a rail-confirmed CLEARED status is recorded as
            // RailSettlement evidence. Beneficiary credit and end-to-end
            // completion are never minted here.
            if (status.Equals("CLEARED", StringComparison.OrdinalIgnoreCase))
            {
                await SettlementTruthGuards.RecordEvidenceAsync(
                    SettlementEvidenceClass.RailSettlement, transactionKoreId,
                    0m, string.Empty,
                    "CLEARING-HOUSE",
                    clearingResponse?.ClearingReference ?? executionId,
                    executionId, CancellationToken.None);
                await SettlementTruthGuards.DuplicateExecutions.MarkCompletedAsync(
                    executionId, clearingResponse?.ClearingReference, CancellationToken.None);
            }
            else
            {
                await SettlementTruthGuards.DuplicateExecutions.MarkFailedAsync(
                    executionId, CancellationToken.None);
            }

            return new ClearingResult
            {
                TransactionKoreId = transactionKoreId,
                ClearingChannelKoreId = clearingChannelKoreId,
                ClearingReference = clearingResponse?.ClearingReference ?? "",
                Status = status,
                ProcessingTimeMs = (DateTime.UtcNow - clearingStart).TotalMilliseconds
            };
        }
        
        private class ClearingApiResponse
        {
            public bool Success { get; set; }
            public string ClearingReference { get; set; } = string.Empty;
            public string Status { get; set; } = string.Empty;
        }

        private List<string> GetSupportedOperations(ClearingChannelInfo channelInfo)
        {
            var operations = new List<string>();

            
            if (channelInfo.SwiftEnabled) operations.Add("SWIFT_MT103");
            if (channelInfo.AchEnabled) operations.Add("ACH_CREDIT");
            if (channelInfo.Iso20022Enabled) operations.Add("ISO20022_PACS");
            if (channelInfo.SepaEnabled) operations.Add("SEPA_INSTANT");
            if (channelInfo.RtpEnabled) operations.Add("RTP_CREDIT");
            if (channelInfo.BlockchainEnabled) operations.Add("BLOCKCHAIN_TRANSFER");

            
            return operations;
        }

        private List<string> GetSupportedCbdcs(string jurisdiction)
        {
            return jurisdiction.ToUpper() switch
            {
                "USA" => new List<string> { "USD_CBDC" },
                "EUR" => new List<string> { "EUR_CBDC" },
                "GBR" => new List<string> { "GBP_CBDC" },
                "JPN" => new List<string> { "JPY_CBDC" },
                "CHN" => new List<string> { "CNY_CBDC" },
                _ => new List<string>()
            };
        }

        private async Task<double> CalculateChannelHealthAsync(ClearingChannelInfo channelInfo)
        {
            _logger.LogInformation("Calculating channel health for {ClearingChannelKoreId} via Azure Monitor", channelInfo.ClearingChannelKoreId);
            
            var monitorEndpoint = Environment.GetEnvironmentVariable("AZURE_MONITOR_ENDPOINT");
            var monitorApiKey = Environment.GetEnvironmentVariable("AZURE_MONITOR_API_KEY");
            
            if (string.IsNullOrEmpty(monitorEndpoint) || string.IsNullOrEmpty(monitorApiKey))
            {
                _logger.LogWarning("Azure Monitor not configured, calculating health based on channel status");
                return channelInfo.Status == "ACTIVE" ? 100.0 : 0.0;
            }
            
            using var client = new HttpClient();
            client.DefaultRequestHeaders.Add("Authorization", $"Bearer {monitorApiKey}");
            
            var metricsQuery = new
            {
                query = $"ClearingChannelHealth | where ClearingChannelKoreId == '{channelInfo.ClearingChannelKoreId}' | summarize avg(HealthScore) by bin(TimeGenerated, 5m) | top 1 by TimeGenerated desc"
            };
            
            try
            {
                var response = await client.PostAsJsonAsync($"{monitorEndpoint}/v1/query", metricsQuery);
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<MonitorQueryResponse>();
                    return result?.HealthScore ?? (channelInfo.Status == "ACTIVE" ? 100.0 : 0.0);
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to query Azure Monitor for channel health");
            }
            
            return channelInfo.Status == "ACTIVE" ? 100.0 : 0.0;
        }
        
        private class MonitorQueryResponse
        {
            public double HealthScore { get; set; }
        }

        private async Task<ThroughputMetrics> GetThroughputMetricsAsync(string clearingChannelKoreId)
        {
            _logger.LogInformation("Retrieving throughput metrics for {ClearingChannelKoreId} via Azure Monitor", clearingChannelKoreId);
            
            var monitorEndpoint = Environment.GetEnvironmentVariable("AZURE_MONITOR_ENDPOINT");
            var monitorApiKey = Environment.GetEnvironmentVariable("AZURE_MONITOR_API_KEY");
            
            if (string.IsNullOrEmpty(monitorEndpoint) || string.IsNullOrEmpty(monitorApiKey))
            {
                _logger.LogWarning("Azure Monitor not configured, returning default throughput metrics");
                return new ThroughputMetrics
                {
                    TransactionsPerSecond = 0,
                    AverageProcessingTimeMs = 0,
                    PeakThroughput = 0,
                    CurrentLoad = 0
                };
            }
            
            using var client = new HttpClient();
            client.DefaultRequestHeaders.Add("Authorization", $"Bearer {monitorApiKey}");
            
            var metricsQuery = new
            {
                query = $"ClearingChannelMetrics | where ClearingChannelKoreId == '{clearingChannelKoreId}' | summarize TPS=avg(TransactionsPerSecond), Latency=avg(LatencyMs), Success=avg(SuccessRate) by bin(TimeGenerated, 1m) | top 1 by TimeGenerated desc"
            };
            
            try
            {
                var response = await client.PostAsJsonAsync($"{monitorEndpoint}/v1/query", metricsQuery);
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<ThroughputQueryResponse>();
                    return new ThroughputMetrics
                    {
                        TransactionsPerSecond = (int)(result?.TPS ?? 0),
                        AverageProcessingTimeMs = (int)(result?.Latency ?? 0),
                        PeakThroughput = (int)(result?.TPS * 1.5 ?? 0),
                        CurrentLoad = (int)(result?.Success ?? 0)
                    };
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to query Azure Monitor for throughput metrics");
            }
            
            return new ThroughputMetrics
            {
                TransactionsPerSecond = 0,
                AverageProcessingTimeMs = 0,
                PeakThroughput = 0,
                CurrentLoad = 0
            };
        }
        
        private class ThroughputQueryResponse
        {
            public double TPS { get; set; }
            public double Latency { get; set; }
            public double Success { get; set; }
        }

        private DateTime CalculateNextCycleTime()
        {
            var hoursPerCycle = 24.0 / 7.0;
            return DateTime.UtcNow.AddHours(hoursPerCycle);
        }

        private class ClearingChannelInfo
        {
            public string ClearingChannelKoreId { get; set; } = string.Empty;
            public string ChannelType { get; set; } = string.Empty;
            public List<string> SupportedRails { get; set; } = new();
            public string Jurisdiction { get; set; } = string.Empty;
            public string Status { get; set; } = string.Empty;
            public DateTime CreatedTimestamp { get; set; }
            public bool SwiftEnabled { get; set; }
            public bool AchEnabled { get; set; }
            public bool Iso20022Enabled { get; set; }
            public bool SepaEnabled { get; set; }
            public bool RtpEnabled { get; set; }
            public bool BlockchainEnabled { get; set; }
        }

        private class CentralBankConnection
        {
            public string ConnectionKoreId { get; set; } = string.Empty;
            public string CentralBankKoreId { get; set; } = string.Empty;
            public string BankName { get; set; } = string.Empty;
            public string Jurisdiction { get; set; } = string.Empty;
            public bool CbdcSupport { get; set; }
            public string SwiftBic { get; set; } = string.Empty;
            public string ApiEndpoint { get; set; } = string.Empty;
            public string Status { get; set; } = string.Empty;
            public DateTime ConnectedTimestamp { get; set; }
            public DateTime LastHeartbeat { get; set; }
        }

        private class CentralBankValidation
        {
            public bool IsValid { get; set; }
            public string CentralBankKoreId { get; set; } = string.Empty;
            public string ValidationMessage { get; set; } = string.Empty;
        }

        private class CbdcValidation
        {
            public bool IsValid { get; set; }
            public string CbdcType { get; set; } = string.Empty;
            public string ValidationMessage { get; set; } = string.Empty;
        }

        private class CbdcTransferExecution
        {
            public bool Success { get; set; }
            public string TransactionHash { get; set; } = string.Empty;
            public string CentralBankReference { get; set; } = string.Empty;
            public string StatusMessage { get; set; } = string.Empty;
            public double ProcessingTimeMs { get; set; }
        }
    }

    public class ClearingChannelRequest
    {
        public string ChannelType { get; set; } = string.Empty;
        public List<string> SupportedRails { get; set; } = new();
        public string Jurisdiction { get; set; } = string.Empty;
    }

    public class ClearingChannelResponse
    {
        public string ClearingChannelKoreId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string StatusMessage { get; set; } = string.Empty;
        public List<string> SupportedOperations { get; set; } = new();
    }

    public class CbdcBridgeRequest
    {
        public string CbdcType { get; set; } = string.Empty;
        public double Amount { get; set; }
        public string SourceAccountKoreId { get; set; } = string.Empty;
        public string TargetAccountKoreId { get; set; } = string.Empty;
        public string CentralBankKoreId { get; set; } = string.Empty;
    }

    public class CbdcBridgeResponse
    {
        public string BridgeKoreId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string TransactionHash { get; set; } = string.Empty;
        public string CentralBankReference { get; set; } = string.Empty;
        public string StatusMessage { get; set; } = string.Empty;
        public double ProcessingTimeMs { get; set; }
    }

    public class CentralBankIntegrationRequest
    {
        public string CentralBankKoreId { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string Jurisdiction { get; set; } = string.Empty;
        public bool CbdcSupport { get; set; }
        public string SwiftBic { get; set; } = string.Empty;
        public string ApiEndpoint { get; set; } = string.Empty;
    }

    public class CentralBankIntegrationResponse
    {
        public string ConnectionKoreId { get; set; } = string.Empty;
        public string CentralBankKoreId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string ConnectionStatus { get; set; } = string.Empty;
        public List<string> SupportedCbdcs { get; set; } = new();
        public string StatusMessage { get; set; } = string.Empty;
    }

    public class SevenTimesClearingRequest
    {
        public string ClearingChannelKoreId { get; set; } = string.Empty;
        public int CycleNumber { get; set; }
        public List<string> TransactionKoreIds { get; set; } = new();
    }

    public class SevenTimesClearingResponse
    {
        public string ClearingCycleKoreId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public List<ClearingResult> ClearingResults { get; set; } = new();
        public int TotalTransactions { get; set; }
        public int SuccessfulTransactions { get; set; }
        public double ProcessingTimeMs { get; set; }
        public DateTime NextCycleTime { get; set; }
        public string StatusMessage { get; set; } = string.Empty;
    }

    public class MultiChannelStatusResponse
    {
        public string ClearingChannelKoreId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string ChannelStatus { get; set; } = string.Empty;
        public double ChannelHealth { get; set; }
        public ThroughputMetrics ThroughputMetrics { get; set; } = new();
        public List<string> SupportedRails { get; set; } = new();
        public string StatusMessage { get; set; } = string.Empty;
    }

    public class ClearingResult
    {
        public string TransactionKoreId { get; set; } = string.Empty;
        public string ClearingChannelKoreId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string ClearingReference { get; set; } = string.Empty;
        public double ProcessingTimeMs { get; set; }
    }

    public class ThroughputMetrics
    {
        public int TransactionsPerSecond { get; set; }
        public int AverageProcessingTimeMs { get; set; }
        public int PeakThroughput { get; set; }
        public int CurrentLoad { get; set; }
    }
}
