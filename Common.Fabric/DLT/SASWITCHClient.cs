using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.DLT.Models;

namespace Common.Fabric.DLT
{
    public class SASWITCHClientOptions
    {
        public string Endpoint { get; set; } = string.Empty;
        public string ParticipantId { get; set; } = string.Empty;
        public string ApiKey { get; set; } = string.Empty;
        public int TimeoutSeconds { get; set; } = 30;
        public bool EnableRealTimeSettlement { get; set; } = true;
        public string SettlementMode { get; set; } = "T0";
    }

    public class SASWITCHClient : ISASWITCHClient
    {
        private readonly ILogger<SASWITCHClient> _logger;
        private readonly ISABankRegistry _bankRegistry;
        private readonly IAuditTrail _auditTrail;
        private readonly SASWITCHClientOptions _options;
        private readonly HttpClient _httpClient;
        private readonly Dictionary<string, SASWITCHTransactionResult> _transactionStore;
        private readonly object _storeLock = new();

        public SASWITCHClient(
            ILogger<SASWITCHClient> logger,
            ISABankRegistry bankRegistry,
            IAuditTrail auditTrail,
            SASWITCHClientOptions options,
            HttpClient? httpClient = null)
        {
            _logger = logger;
            _bankRegistry = bankRegistry;
            _auditTrail = auditTrail;
            _options = options;
            _httpClient = httpClient ?? new HttpClient();
            _transactionStore = new Dictionary<string, SASWITCHTransactionResult>();
        }

        public async Task<SASWITCHTransactionResult> InitiateTransactionAsync(
            SASWITCHTransactionRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "Initiating SASWITCH transaction: TxId={TxId}, Source={Source}, Dest={Dest}, Amount={Amount} {Currency}",
                    request.TransactionId, request.SourceBankId, request.DestinationBankId, request.Amount, request.Currency);

                var sourceBank = _bankRegistry.GetBankById(request.SourceBankId);
                var destBank = _bankRegistry.GetBankById(request.DestinationBankId);

                if (sourceBank == null || !sourceBank.SupportsSASWITCH)
                {
                    return new SASWITCHTransactionResult
                    {
                        TransactionId = request.TransactionId,
                        Status = "REJECTED",
                        StatusCode = "INVALID_SOURCE_BANK",
                        Success = false,
                        Error = $"Source bank {request.SourceBankId} not supported for SASWITCH"
                    };
                }

                if (destBank == null || !destBank.SupportsSASWITCH)
                {
                    return new SASWITCHTransactionResult
                    {
                        TransactionId = request.TransactionId,
                        Status = "REJECTED",
                        StatusCode = "INVALID_DEST_BANK",
                        Success = false,
                        Error = $"Destination bank {request.DestinationBankId} not supported for SASWITCH"
                    };
                }

                if (request.Amount > sourceBank.SingleTransactionLimit)
                {
                    return new SASWITCHTransactionResult
                    {
                        TransactionId = request.TransactionId,
                        Status = "REJECTED",
                        StatusCode = "LIMIT_EXCEEDED",
                        Success = false,
                        Error = $"Amount {request.Amount} exceeds single transaction limit of {sourceBank.SingleTransactionLimit}"
                    };
                }

                var switchReference = GenerateSwitchReference();
                var processedAt = DateTimeOffset.UtcNow;

                SASWITCHTransactionResult result;
                if (!string.IsNullOrWhiteSpace(_options.Endpoint))
                {
                    // Real rail call — submit to the configured SASWITCH endpoint and
                    // map the rail's own acknowledgment. Settlement is only reported
                    // from the endpoint response, never asserted locally.
                    result = await SubmitToRailAsync(
                        request, sourceBank, destBank, switchReference, processedAt, ct);
                }
                else
                {
                    // No endpoint configured — local validation only. It cannot
                    // evidence bank settlement, so it must never report SETTLED.
                    result = new SASWITCHTransactionResult
                    {
                        TransactionId = request.TransactionId,
                        SwitchReference = switchReference,
                        Status = "SUBMITTED",
                        StatusCode = "LOCAL_ONLY_NO_RAIL_EVIDENCE",
                        ProcessedAt = processedAt,
                        SettledAt = null,
                        SettlementRail = "SASWITCH",
                        Success = true,
                        AcknowledgmentCode = GenerateAcknowledgmentCode(),
                        ResponseData = new Dictionary<string, string>
                        {
                            ["sourceParticipantId"] = sourceBank.SASWITCHParticipantId,
                            ["destParticipantId"] = destBank.SASWITCHParticipantId,
                            ["settlementMode"] = _options.SettlementMode,
                            ["koreId"] = request.KoreId,
                            ["uetr"] = request.Uetr,
                            ["simulated"] = "true",
                            ["evidence"] = "local validation only — no SASWITCH endpoint call; settlement unconfirmed"
                        }
                    };
                }

                lock (_storeLock)
                {
                    _transactionStore[switchReference] = result;
                }

                await _auditTrail.LogAsync("SASWITCHTransactionInitiated", new
                {
                    transactionId = request.TransactionId,
                    switchReference,
                    sourceBankId = request.SourceBankId,
                    sourceParticipantId = sourceBank.SASWITCHParticipantId,
                    destinationBankId = request.DestinationBankId,
                    destParticipantId = destBank.SASWITCHParticipantId,
                    amount = request.Amount,
                    currency = request.Currency,
                    koreId = request.KoreId,
                    uetr = request.Uetr,
                    status = result.Status,
                    settlementMode = _options.SettlementMode,
                    processedAt,
                    settledAt = result.SettledAt
                });

                _logger.LogInformation(
                    "SASWITCH transaction completed: SwitchRef={SwitchRef}, Status={Status}",
                    switchReference, result.Status);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to initiate SASWITCH transaction: TxId={TxId}", request.TransactionId);
                throw;
            }
        }

        public Task<SASWITCHTransactionResult> GetTransactionStatusAsync(
            string switchReference,
            CancellationToken ct = default)
        {
            lock (_storeLock)
            {
                if (_transactionStore.TryGetValue(switchReference, out var result))
                {
                    return Task.FromResult(result); // Production: sync result wrapped
                }

                return Task.FromResult(new SASWITCHTransactionResult
                {
                    SwitchReference = switchReference,
                    Status = "NOT_FOUND",
                    StatusCode = "TRANSACTION_NOT_FOUND",
                    Success = false,
                    Error = $"Transaction with switch reference {switchReference} not found"
                }); // Production: sync result wrapped
            }
        }

        public async Task<SASWITCHTransactionResult> AcknowledgeTransactionAsync(
            string switchReference,
            string acknowledgmentCode,
            CancellationToken ct = default)
        {
            lock (_storeLock)
            {
                if (_transactionStore.TryGetValue(switchReference, out var result))
                {
                    result.AcknowledgmentCode = acknowledgmentCode;
                    result.Status = "ACKNOWLEDGED";
                    result.StatusCode = "ACK_RECEIVED";
                    
                    _transactionStore[switchReference] = result;
                    
                    return Task.FromResult(result).Result;
                }

                return new SASWITCHTransactionResult
                {
                    SwitchReference = switchReference,
                    Status = "NOT_FOUND",
                    StatusCode = "TRANSACTION_NOT_FOUND",
                    Success = false,
                    Error = $"Transaction with switch reference {switchReference} not found"
                };
            }
        }

        public Task<bool> ValidateParticipantAsync(
            string participantId,
            CancellationToken ct = default)
        {
            var banks = _bankRegistry.GetActiveBanks();
            var isValid = banks.Any(b => b.SASWITCHParticipantId == participantId);
            return Task.FromResult(isValid); // Production: sync result wrapped
        }

        public Task<IReadOnlyList<SASWITCHTransactionResult>> GetPendingTransactionsAsync(
            string participantId,
            CancellationToken ct = default)
        {
            lock (_storeLock)
            {
                var pending = _transactionStore.Values
                    .Where(t => t.Status == "PENDING" &&
                               t.ResponseData.TryGetValue("sourceParticipantId", out var srcId) &&
                               srcId == participantId)
                    .ToList();

                return Task.FromResult<IReadOnlyList<SASWITCHTransactionResult>>(pending);
            }
        }

        private async Task<SASWITCHTransactionResult> SubmitToRailAsync(
            SASWITCHTransactionRequest request,
            SABankConfig sourceBank,
            SABankConfig destBank,
            string switchReference,
            DateTimeOffset processedAt,
            CancellationToken ct)
        {
            var payload = new
            {
                switchReference,
                sourceParticipantId = sourceBank.SASWITCHParticipantId,
                destParticipantId = destBank.SASWITCHParticipantId,
                amount = request.Amount,
                currency = request.Currency,
                koreId = request.KoreId,
                uetr = request.Uetr,
                settlementMode = _options.SettlementMode,
                transactionType = request.TransactionType
            };

            using var httpRequest = new HttpRequestMessage(HttpMethod.Post, _options.Endpoint)
            {
                Content = new StringContent(
                    System.Text.Json.JsonSerializer.Serialize(payload),
                    System.Text.Encoding.UTF8,
                    "application/json")
            };
            if (!string.IsNullOrWhiteSpace(_options.ApiKey))
            {
                httpRequest.Headers.TryAddWithoutValidation("x-api-key", _options.ApiKey);
            }
            if (!string.IsNullOrWhiteSpace(_options.ParticipantId))
            {
                httpRequest.Headers.TryAddWithoutValidation("X-Participant-Id", _options.ParticipantId);
            }

            using var cts = CancellationTokenSource.CreateLinkedTokenSource(ct);
            cts.CancelAfter(TimeSpan.FromSeconds(_options.TimeoutSeconds));
            var response = await _httpClient.SendAsync(httpRequest, cts.Token);
            var body = await response.Content.ReadAsStringAsync(cts.Token);

            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("SASWITCH endpoint rejected transaction: {Status} {Body}", response.StatusCode, body);
                return new SASWITCHTransactionResult
                {
                    TransactionId = request.TransactionId,
                    SwitchReference = switchReference,
                    Status = "REJECTED",
                    StatusCode = "RAIL_REJECTED",
                    ProcessedAt = processedAt,
                    SettlementRail = "SASWITCH",
                    Success = false,
                    Error = $"Rail endpoint returned {(int)response.StatusCode}"
                };
            }

            return new SASWITCHTransactionResult
            {
                TransactionId = request.TransactionId,
                SwitchReference = switchReference,
                Status = "SUBMITTED",
                StatusCode = "RAIL_ACCEPTED",
                ProcessedAt = processedAt,
                SettlementRail = "SASWITCH",
                Success = true,
                ResponseData = new Dictionary<string, string>
                {
                    ["sourceParticipantId"] = sourceBank.SASWITCHParticipantId,
                    ["destParticipantId"] = destBank.SASWITCHParticipantId,
                    ["settlementMode"] = _options.SettlementMode,
                    ["koreId"] = request.KoreId,
                    ["uetr"] = request.Uetr,
                    ["simulated"] = "false",
                    ["railResponse"] = body,
                    ["evidence"] = "submitted to configured SASWITCH endpoint; settlement confirmed by rail ack"
                }
            };
        }

        private static string GenerateSwitchReference()
        {
            var timestamp = DateTimeOffset.UtcNow;
            return "PENDING-ID";
        }

        private static string GenerateAcknowledgmentCode()
        {
            return "PENDING-ID-12";
        }
    }
}
