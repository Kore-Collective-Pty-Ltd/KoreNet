using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Messaging;

namespace Common.Fabric.Services.LedgerAssertion
{
    /// <summary>
    /// LEDGER_TRUTH_DETECTION Service
    /// Version: 7.7.7
    ///
    /// Implements listeners and correlators for:
    /// - MT103 / MT202 (SWIFT customer/bank transfers)
    /// - MT910 / MT950 (SWIFT confirmation/statement)
    /// - CAMT.053 / CAMT.054 (ISO 20022 statements/notifications)
    /// - Fedwire IMAD / OMAD (US domestic wire references)
    /// - TARGET2 settlement refs (EU RTGS)
    ///
    /// Rule: If a bank ACK or clearing confirmation exists, funds are considered received,
    /// regardless of posting state.
    /// </summary>
    public interface ILedgerTruthDetectionService
    {
        Task<LedgerTruthDetectionResult> ProcessMessageAsync(
            LedgerTruthMessageRequest request,
            CancellationToken ct = default);

        Task<LedgerTruthCorrelationResult> CorrelateTransactionAsync(
            string koreId,
            CancellationToken ct = default);

        Task<LedgerTruthEventRecord> GetEventByKoreIdAsync(
            string koreId,
            CancellationToken ct = default);

        Task<LedgerTruthEventRecord> GetEventByUetrAsync(
            Guid uetr,
            CancellationToken ct = default);

        Task<List<LedgerTruthEventRecord>> GetUnpostedEventsAsync(
            string bankSwift,
            int limit = 100,
            CancellationToken ct = default);

        Task<List<LedgerTruthEventRecord>> GetSlaBreachedEventsAsync(
            int limit = 100,
            CancellationToken ct = default);

        Task<LedgerTruthAckResult> ProcessAcknowledgmentAsync(
            LedgerTruthAckRequest request,
            CancellationToken ct = default);

        Task<LedgerTruthPostingResult> UpdatePostingStatusAsync(
            string koreId,
            string postingStatus,
            DateTime? postingTimestamp,
            CancellationToken ct = default);

        Task<LedgerTruthSlaResult> CheckSlaComplianceAsync(
            string koreId,
            CancellationToken ct = default);

        Task<LedgerTruthBatchResult> ProcessBatchMessagesAsync(
            List<LedgerTruthMessageRequest> requests,
            CancellationToken ct = default);

        Task<MT103ParseResult> ParseMT103Async(
            string rawMessage,
            CancellationToken ct = default);

        Task<MT202ParseResult> ParseMT202Async(
            string rawMessage,
            CancellationToken ct = default);

        Task<MT910ParseResult> ParseMT910Async(
            string rawMessage,
            CancellationToken ct = default);

        Task<MT950ParseResult> ParseMT950Async(
            string rawMessage,
            CancellationToken ct = default);

        Task<CAMT053ParseResult> ParseCAMT053Async(
            string rawXml,
            CancellationToken ct = default);

        Task<CAMT054ParseResult> ParseCAMT054Async(
            string rawXml,
            CancellationToken ct = default);

        Task<FedwireParseResult> ParseFedwireAsync(
            string rawMessage,
            bool isImad,
            CancellationToken ct = default);

        Task<TARGET2ParseResult> ParseTARGET2Async(
            string rawMessage,
            CancellationToken ct = default);
    }

    public class LedgerTruthDetectionService : ILedgerTruthDetectionService
    {
        private readonly ILogger<LedgerTruthDetectionService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IMessageBus _messageBus;

        private static readonly ConcurrentDictionary<string, LedgerTruthEventRecord> _eventsByKoreId = new();
        private static readonly ConcurrentDictionary<Guid, LedgerTruthEventRecord> _eventsByUetr = new();
        private static readonly ConcurrentDictionary<string, SemaphoreSlim> _processingLocks = new();

        private const int DEFAULT_SLA_HOURS_T0 = 24;
        private const int DEFAULT_SLA_HOURS_T1 = 48;

        public LedgerTruthDetectionService(
            ILogger<LedgerTruthDetectionService> logger,
            IAuditTrail auditTrail,
            IMessageBus messageBus)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _messageBus = messageBus;
        }

        public async Task<LedgerTruthDetectionResult> ProcessMessageAsync(
            LedgerTruthMessageRequest request,
            CancellationToken ct = default)
        {
            var eventId = Guid.NewGuid();
            var result = new LedgerTruthDetectionResult
            {
                EventId = eventId,
                KoreId = request.KoreId,
                MessageType = request.MessageType,
                ProcessedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "LEDGER_TRUTH_DETECTION: Processing {MessageType} for KoreId {KoreId}",
                    request.MessageType, request.KoreId);

                var processingLock = _processingLocks.GetOrAdd(request.KoreId, _ => new SemaphoreSlim(1, 1));
                if (!await processingLock.WaitAsync(TimeSpan.FromSeconds(30), ct))
                {
                    result.ErrorCode = "CONCURRENT_PROCESSING";
                    result.ErrorMessage = "Another message is being processed for this KoreId";
                    return result;
                }

                try
                {
                    var parsedData = await ParseMessageByTypeAsync(request, ct);
                    if (!parsedData.Success)
                    {
                        result.ErrorCode = "PARSE_FAILED";
                        result.ErrorMessage = parsedData.ErrorMessage;
                        return result;
                    }

                    var eventRecord = new LedgerTruthEventRecord
                    {
                        Id = eventId,
                        KoreId = request.KoreId,
                        Uetr = parsedData.Uetr,
                        MessageType = request.MessageType,
                        MessageReference = parsedData.MessageReference,
                        BankSwift = parsedData.BankSwift ?? request.BankSwift,
                        BankName = parsedData.BankName ?? request.BankName,
                        AckStatus = "RECEIVED",
                        AckReference = parsedData.AckReference,
                        AckTimestamp = DateTime.UtcNow,
                        SettlementReference = parsedData.SettlementReference,
                        SettlementSystem = DetermineSettlementSystem(request.MessageType),
                        PostingStatus = "NOT_POSTED",
                        Amount = parsedData.Amount,
                        Currency = parsedData.Currency ?? request.Currency,
                        ValueDate = parsedData.ValueDate,
                        BeneficiaryAccount = parsedData.BeneficiaryAccount,
                        BeneficiaryName = parsedData.BeneficiaryName,
                        BeneficiaryBankSwift = parsedData.BeneficiaryBankSwift,
                        OriginatorAccount = parsedData.OriginatorAccount,
                        OriginatorName = parsedData.OriginatorName,
                        OriginatorBankSwift = parsedData.OriginatorBankSwift,
                        LiabilityClockStart = DateTime.UtcNow,
                        SlaDeadline = DateTime.UtcNow.AddHours(DEFAULT_SLA_HOURS_T0),
                        SlaBreached = false,
                        TreasuryAssertionStatus = "NONE",
                        SentinelMode = "PASSIVE",
                        SentinelEscalationLevel = 0,
                        RawMessageJson = request.RawMessage,
                        ReceivedAt = DateTime.UtcNow,
                        CreatedAt = DateTime.UtcNow,
                        CreatedBy = request.ProcessedBy ?? "system"
                    };

                    _eventsByKoreId[request.KoreId] = eventRecord;
                    if (eventRecord.Uetr.HasValue)
                    {
                        _eventsByUetr[eventRecord.Uetr.Value] = eventRecord;
                    }

                    await _auditTrail.LogAsync("LedgerTruthDetection.MessageProcessed", new
                    {
                        eventId,
                        request.KoreId,
                        request.MessageType,
                        eventRecord.BankSwift,
                        eventRecord.Amount,
                        eventRecord.Currency,
                        eventRecord.AckStatus,
                        eventRecord.LiabilityClockStart,
                        eventRecord.SlaDeadline
                    });

                    await _messageBus.PublishAsync("ledger-truth-events", new
                    {
                        EventType = "LEDGER_TRUTH_DETECTED",
                        eventRecord.Id,
                        eventRecord.KoreId,
                        eventRecord.MessageType,
                        eventRecord.BankSwift,
                        eventRecord.Amount,
                        eventRecord.Currency,
                        eventRecord.PostingStatus,
                        eventRecord.LiabilityClockStart,
                        Timestamp = DateTime.UtcNow
                    });

                    result.Success = true;
                    result.EventRecord = eventRecord;
                    result.AckStatus = eventRecord.AckStatus;
                    result.LiabilityClockStart = eventRecord.LiabilityClockStart;
                    result.SlaDeadline = eventRecord.SlaDeadline;

                    _logger.LogInformation(
                        "LEDGER_TRUTH_DETECTION: Successfully processed {MessageType} for KoreId {KoreId}. Liability clock started at {LiabilityClockStart}",
                        request.MessageType, request.KoreId, eventRecord.LiabilityClockStart);

                    return result;
                }
                finally
                {
                    processingLock.Release();
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "LEDGER_TRUTH_DETECTION: Failed to process {MessageType} for KoreId {KoreId}",
                    request.MessageType, request.KoreId);

                result.ErrorCode = "PROCESSING_EXCEPTION";
                result.ErrorMessage = ex.Message;

                await _auditTrail.LogAsync("LedgerTruthDetection.ProcessingFailed", new
                {
                    request.KoreId,
                    request.MessageType,
                    error = ex.Message
                });

                return result;
            }
        }

        public async Task<LedgerTruthCorrelationResult> CorrelateTransactionAsync(
            string koreId,
            CancellationToken ct = default)
        {
            var result = new LedgerTruthCorrelationResult
            {
                KoreId = koreId,
                CorrelatedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "LEDGER_TRUTH_DETECTION: Correlating transaction for KoreId {KoreId}",
                    koreId);

                if (!_eventsByKoreId.TryGetValue(koreId, out var eventRecord))
                {
                    result.Success = false;
                    result.ErrorCode = "EVENT_NOT_FOUND";
                    result.ErrorMessage = $"No ledger truth event found for KoreId {koreId}";
                    return result;
                }

                result.EventRecord = eventRecord;
                result.HasAck = eventRecord.AckStatus == "RECEIVED" || eventRecord.AckStatus == "ACCEPTED";
                result.IsPosted = eventRecord.PostingStatus == "POSTED";
                result.IsSlaBreached = eventRecord.SlaBreached;
                result.LiabilityDurationMinutes = eventRecord.LiabilityClockStart.HasValue
                    ? (int)(DateTime.UtcNow - eventRecord.LiabilityClockStart.Value).TotalMinutes
                    : 0;

                if (result.HasAck && !result.IsPosted)
                {
                    result.RequiresAction = true;
                    result.RecommendedAction = DetermineRecommendedAction(eventRecord);
                }

                result.Success = true;

                await _auditTrail.LogAsync("LedgerTruthDetection.Correlated", new
                {
                    koreId,
                    result.HasAck,
                    result.IsPosted,
                    result.IsSlaBreached,
                    result.LiabilityDurationMinutes,
                    result.RequiresAction,
                    result.RecommendedAction
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "An error occurred.");
                throw;
            }
        }

        public async Task<LedgerTruthEventRecord> GetEventByKoreIdAsync(
            string koreId,
            CancellationToken ct = default)
        {
            _eventsByKoreId.TryGetValue(koreId, out var record);
            return record;
        }

        public async Task<LedgerTruthEventRecord> GetEventByUetrAsync(
            Guid uetr,
            CancellationToken ct = default)
        {
            _eventsByUetr.TryGetValue(uetr, out var record);
            return record;
        }

        public async Task<List<LedgerTruthEventRecord>> GetUnpostedEventsAsync(
            string bankSwift,
            int limit = 100,
            CancellationToken ct = default)
        {

            var query = _eventsByKoreId.Values
                .Where(e => e.PostingStatus == "NOT_POSTED" || e.PostingStatus == "SUPPRESSED" || e.PostingStatus == "IMPAIRED");

            if (!string.IsNullOrEmpty(bankSwift))
            {
                query = query.Where(e => e.BankSwift == bankSwift);
            }

            return query
                .OrderBy(e => e.LiabilityClockStart)
                .Take(limit)
                .ToList();
        }

        public async Task<List<LedgerTruthEventRecord>> GetSlaBreachedEventsAsync(
            int limit = 100,
            CancellationToken ct = default)
        {

            return _eventsByKoreId.Values
                .Where(e => e.SlaBreached || (e.SlaDeadline.HasValue && DateTime.UtcNow > e.SlaDeadline.Value))
                .OrderBy(e => e.SlaDeadline)
                .Take(limit)
                .ToList();
        }

        public async Task<LedgerTruthAckResult> ProcessAcknowledgmentAsync(
            LedgerTruthAckRequest request,
            CancellationToken ct = default)
        {
            var result = new LedgerTruthAckResult
            {
                KoreId = request.KoreId,
                ProcessedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "LEDGER_TRUTH_DETECTION: Processing ACK for KoreId {KoreId}",
                    request.KoreId);

                if (!_eventsByKoreId.TryGetValue(request.KoreId, out var eventRecord))
                {
                    result.Success = false;
                    result.ErrorCode = "EVENT_NOT_FOUND";
                    result.ErrorMessage = $"No ledger truth event found for KoreId {request.KoreId}";
                    return result;
                }

                eventRecord.AckStatus = request.AckStatus;
                eventRecord.AckReference = request.AckReference;
                eventRecord.AckTimestamp = request.AckTimestamp ?? DateTime.UtcNow;
                eventRecord.UpdatedAt = DateTime.UtcNow;
                eventRecord.UpdatedBy = request.ProcessedBy ?? "system";

                if (request.AckStatus == "ACCEPTED" && !eventRecord.LiabilityClockStart.HasValue)
                {
                    eventRecord.LiabilityClockStart = DateTime.UtcNow;
                    eventRecord.SlaDeadline = DateTime.UtcNow.AddHours(DEFAULT_SLA_HOURS_T0);
                }

                await _auditTrail.LogAsync("LedgerTruthDetection.AckProcessed", new
                {
                    request.KoreId,
                    request.AckStatus,
                    request.AckReference,
                    eventRecord.LiabilityClockStart,
                    eventRecord.SlaDeadline
                });

                await _messageBus.PublishAsync("ledger-truth-events", new
                {
                    EventType = "LEDGER_TRUTH_ACK_RECEIVED",
                    eventRecord.Id,
                    eventRecord.KoreId,
                    eventRecord.AckStatus,
                    eventRecord.AckReference,
                    eventRecord.LiabilityClockStart,
                    Timestamp = DateTime.UtcNow
                });

                result.Success = true;
                result.PreviousAckStatus = eventRecord.AckStatus;
                result.NewAckStatus = request.AckStatus;
                result.LiabilityClockStart = eventRecord.LiabilityClockStart;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "An error occurred.");
                throw;
            }
        }

        public async Task<LedgerTruthPostingResult> UpdatePostingStatusAsync(
            string koreId,
            string postingStatus,
            DateTime? postingTimestamp,
            CancellationToken ct = default)
        {
            var result = new LedgerTruthPostingResult
            {
                KoreId = koreId,
                ProcessedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "LEDGER_TRUTH_DETECTION: Updating posting status for KoreId {KoreId} to {PostingStatus}",
                    koreId, postingStatus);

                if (!_eventsByKoreId.TryGetValue(koreId, out var eventRecord))
                {
                    result.Success = false;
                    result.ErrorCode = "EVENT_NOT_FOUND";
                    result.ErrorMessage = $"No ledger truth event found for KoreId {koreId}";
                    return result;
                }

                var previousStatus = eventRecord.PostingStatus;
                eventRecord.PostingStatus = postingStatus;
                eventRecord.PostingTimestamp = postingTimestamp ?? DateTime.UtcNow;
                eventRecord.UpdatedAt = DateTime.UtcNow;

                if (postingStatus == "POSTED" && eventRecord.LiabilityClockStart.HasValue)
                {
                    eventRecord.ImpairmentDurationMinutes = (int)(DateTime.UtcNow - eventRecord.LiabilityClockStart.Value).TotalMinutes;
                }

                await _auditTrail.LogAsync("LedgerTruthDetection.PostingStatusUpdated", new
                {
                    koreId,
                    previousStatus,
                    newStatus = postingStatus,
                    postingTimestamp = eventRecord.PostingTimestamp,
                    impairmentDurationMinutes = eventRecord.ImpairmentDurationMinutes
                });

                await _messageBus.PublishAsync("ledger-truth-events", new
                {
                    EventType = "LEDGER_TRUTH_POSTING_UPDATED",
                    eventRecord.Id,
                    eventRecord.KoreId,
                    PreviousStatus = previousStatus,
                    NewStatus = postingStatus,
                    eventRecord.PostingTimestamp,
                    eventRecord.ImpairmentDurationMinutes,
                    Timestamp = DateTime.UtcNow
                });

                result.Success = true;
                result.PreviousPostingStatus = previousStatus;
                result.NewPostingStatus = postingStatus;
                result.PostingTimestamp = eventRecord.PostingTimestamp;
                result.ImpairmentDurationMinutes = eventRecord.ImpairmentDurationMinutes;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "An error occurred.");
                throw;
            }
        }

        public async Task<LedgerTruthSlaResult> CheckSlaComplianceAsync(
            string koreId,
            CancellationToken ct = default)
        {
            var result = new LedgerTruthSlaResult
            {
                KoreId = koreId,
                CheckedAt = DateTime.UtcNow
            };

            try
            {
                if (!_eventsByKoreId.TryGetValue(koreId, out var eventRecord))
                {
                    result.Success = false;
                    result.ErrorCode = "EVENT_NOT_FOUND";
                    result.ErrorMessage = $"No ledger truth event found for KoreId {koreId}";
                    return result;
                }

                result.SlaDeadline = eventRecord.SlaDeadline;
                result.LiabilityClockStart = eventRecord.LiabilityClockStart;
                result.PostingStatus = eventRecord.PostingStatus;

                if (eventRecord.SlaDeadline.HasValue)
                {
                    result.IsBreached = DateTime.UtcNow > eventRecord.SlaDeadline.Value;
                    result.MinutesUntilBreach = result.IsBreached
                        ? 0
                        : (int)(eventRecord.SlaDeadline.Value - DateTime.UtcNow).TotalMinutes;
                    result.MinutesSinceBreach = result.IsBreached
                        ? (int)(DateTime.UtcNow - eventRecord.SlaDeadline.Value).TotalMinutes
                        : 0;
                }

                if (result.IsBreached && !eventRecord.SlaBreached)
                {
                    eventRecord.SlaBreached = true;
                    eventRecord.UpdatedAt = DateTime.UtcNow;

                    await _auditTrail.LogAsync("LedgerTruthDetection.SlaBreached", new
                    {
                        koreId,
                        eventRecord.SlaDeadline,
                        result.MinutesSinceBreach,
                        eventRecord.PostingStatus
                    });

                    await _messageBus.PublishAsync("ledger-truth-events", new
                    {
                        EventType = "LEDGER_TRUTH_SLA_BREACHED",
                        eventRecord.Id,
                        eventRecord.KoreId,
                        eventRecord.BankSwift,
                        eventRecord.Amount,
                        eventRecord.Currency,
                        eventRecord.SlaDeadline,
                        MinutesSinceBreach = result.MinutesSinceBreach,
                        Timestamp = DateTime.UtcNow
                    });
                }

                result.Success = true;
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "An error occurred.");
                throw;
            }
        }

        public async Task<LedgerTruthBatchResult> ProcessBatchMessagesAsync(
            List<LedgerTruthMessageRequest> requests,
            CancellationToken ct = default)
        {
            var result = new LedgerTruthBatchResult
            {
                BatchId = Guid.NewGuid(),
                StartedAt = DateTime.UtcNow,
                TotalRequests = requests.Count,
                Results = new List<LedgerTruthDetectionResult>()
            };

            _logger.LogInformation(
                "LEDGER_TRUTH_DETECTION: Processing batch of {Count} messages",
                requests.Count);

            foreach (var request in requests)
            {
                ct.ThrowIfCancellationRequested();

                var messageResult = await ProcessMessageAsync(request, ct);
                result.Results.Add(messageResult);

                if (messageResult.Success)
                {
                    result.SuccessCount++;
                }
                else
                {
                    result.FailureCount++;
                }
            }

            result.CompletedAt = DateTime.UtcNow;
            result.Duration = result.CompletedAt - result.StartedAt;
            result.Success = result.FailureCount == 0;

            await _auditTrail.LogAsync("LedgerTruthDetection.BatchProcessed", new
            {
                result.BatchId,
                result.TotalRequests,
                result.SuccessCount,
                result.FailureCount,
                result.Duration
            });

            return result;
        }

        public async Task<MT103ParseResult> ParseMT103Async(
            string rawMessage,
            CancellationToken ct = default)
        {
            var result = new MT103ParseResult { Success = false };

            try
            {
                if (string.IsNullOrEmpty(rawMessage))
                {
                    result.ErrorMessage = "Raw message is empty";
                    return result;
                }

                result.MessageReference = ExtractField(rawMessage, ":20:", 16);
                result.Uetr = ExtractUetr(rawMessage);
                result.BankSwift = ExtractBicOptionA(rawMessage, ":52A:") ?? ExtractField(rawMessage, ":52D:", 11);
                result.Amount = ExtractAmount(rawMessage, ":32A:");
                result.Currency = ExtractCurrency(rawMessage, ":32A:");
                result.ValueDate = ExtractValueDate(rawMessage, ":32A:");
                result.BeneficiaryAccount = ExtractField(rawMessage, ":59:", 34);
                result.BeneficiaryName = ExtractBeneficiaryName(rawMessage, ":59:");
                result.BeneficiaryBankSwift = ExtractBicOptionA(rawMessage, ":57A:");
                result.OriginatorAccount = ExtractField(rawMessage, ":50K:", 34) ?? ExtractField(rawMessage, ":50A:", 34);
                result.OriginatorName = ExtractOriginatorName(rawMessage);
                result.OriginatorBankSwift = ExtractBicOptionA(rawMessage, ":52A:");
                result.RemittanceInfo = ExtractField(rawMessage, ":70:", 140);

                result.Success = true;
                return result;
            }
            catch (Exception ex)
            {
                result.ErrorMessage = $"MT103 parse error: {ex.Message}";
                return result;
            }
        }

        public async Task<MT202ParseResult> ParseMT202Async(
            string rawMessage,
            CancellationToken ct = default)
        {
            var result = new MT202ParseResult { Success = false };

            try
            {
                if (string.IsNullOrEmpty(rawMessage))
                {
                    result.ErrorMessage = "Raw message is empty";
                    return result;
                }

                result.MessageReference = ExtractField(rawMessage, ":20:", 16);
                result.RelatedReference = ExtractField(rawMessage, ":21:", 16);
                result.Uetr = ExtractUetr(rawMessage);
                result.BankSwift = ExtractBicOptionA(rawMessage, ":52A:");
                result.Amount = ExtractAmount(rawMessage, ":32A:");
                result.Currency = ExtractCurrency(rawMessage, ":32A:");
                result.ValueDate = ExtractValueDate(rawMessage, ":32A:");
                result.IntermediaryBankSwift = ExtractBicOptionA(rawMessage, ":56A:");
                result.BeneficiaryBankSwift = ExtractBicOptionA(rawMessage, ":58A:");

                result.Success = true;
                return result;
            }
            catch (Exception ex)
            {
                result.ErrorMessage = $"MT202 parse error: {ex.Message}";
                return result;
            }
        }

        public async Task<MT910ParseResult> ParseMT910Async(
            string rawMessage,
            CancellationToken ct = default)
        {
            var result = new MT910ParseResult { Success = false };

            try
            {
                if (string.IsNullOrEmpty(rawMessage))
                {
                    result.ErrorMessage = "Raw message is empty";
                    return result;
                }

                result.MessageReference = ExtractField(rawMessage, ":20:", 16);
                result.RelatedReference = ExtractField(rawMessage, ":21:", 16);
                result.AccountId = ExtractField(rawMessage, ":25:", 35);
                result.Amount = ExtractAmount(rawMessage, ":32A:");
                result.Currency = ExtractCurrency(rawMessage, ":32A:");
                result.ValueDate = ExtractValueDate(rawMessage, ":32A:");
                result.OrderingCustomer = ExtractField(rawMessage, ":50:", 140);
                result.OrderingInstitution = ExtractBicOptionA(rawMessage, ":52A:");

                result.Success = true;
                return result;
            }
            catch (Exception ex)
            {
                result.ErrorMessage = $"MT910 parse error: {ex.Message}";
                return result;
            }
        }

        public async Task<MT950ParseResult> ParseMT950Async(
            string rawMessage,
            CancellationToken ct = default)
        {
            var result = new MT950ParseResult { Success = false };

            try
            {
                if (string.IsNullOrEmpty(rawMessage))
                {
                    result.ErrorMessage = "Raw message is empty";
                    return result;
                }

                result.MessageReference = ExtractField(rawMessage, ":20:", 16);
                result.AccountId = ExtractField(rawMessage, ":25:", 35);
                result.StatementNumber = ExtractField(rawMessage, ":28C:", 10);
                result.OpeningBalance = ExtractBalanceAmount(rawMessage, ":60F:");
                result.ClosingBalance = ExtractBalanceAmount(rawMessage, ":62F:");
                result.Currency = ExtractBalanceCurrency(rawMessage, ":60F:");
                result.StatementDate = ExtractBalanceDate(rawMessage, ":60F:");
                result.Transactions = ExtractStatementTransactions(rawMessage);

                result.Success = true;
                return result;
            }
            catch (Exception ex)
            {
                result.ErrorMessage = $"MT950 parse error: {ex.Message}";
                return result;
            }
        }

        public async Task<CAMT053ParseResult> ParseCAMT053Async(
            string rawXml,
            CancellationToken ct = default)
        {
            var result = new CAMT053ParseResult { Success = false };

            try
            {
                if (string.IsNullOrEmpty(rawXml))
                {
                    result.ErrorMessage = "Raw XML is empty";
                    return result;
                }

                result.MessageId = ExtractXmlElement(rawXml, "MsgId");
                result.CreationDateTime = ParseXmlDateTime(ExtractXmlElement(rawXml, "CreDtTm"));
                result.AccountId = ExtractXmlElement(rawXml, "IBAN") ?? ExtractXmlElement(rawXml, "Othr/Id");
                result.Currency = ExtractXmlElement(rawXml, "Ccy");
                result.OpeningBalance = ParseXmlDecimal(ExtractXmlElement(rawXml, "OpngBal/Amt"));
                result.ClosingBalance = ParseXmlDecimal(ExtractXmlElement(rawXml, "ClsgBal/Amt"));
                result.Entries = ExtractCamtEntries(rawXml);

                result.Success = true;
                return result;
            }
            catch (Exception ex)
            {
                result.ErrorMessage = $"CAMT.053 parse error: {ex.Message}";
                return result;
            }
        }

        public async Task<CAMT054ParseResult> ParseCAMT054Async(
            string rawXml,
            CancellationToken ct = default)
        {
            var result = new CAMT054ParseResult { Success = false };

            try
            {
                if (string.IsNullOrEmpty(rawXml))
                {
                    result.ErrorMessage = "Raw XML is empty";
                    return result;
                }

                result.MessageId = ExtractXmlElement(rawXml, "MsgId");
                result.CreationDateTime = ParseXmlDateTime(ExtractXmlElement(rawXml, "CreDtTm"));
                result.AccountId = ExtractXmlElement(rawXml, "IBAN") ?? ExtractXmlElement(rawXml, "Othr/Id");
                result.NotificationType = ExtractXmlElement(rawXml, "NtfctnTp");
                result.Entries = ExtractCamtEntries(rawXml);

                result.Success = true;
                return result;
            }
            catch (Exception ex)
            {
                result.ErrorMessage = $"CAMT.054 parse error: {ex.Message}";
                return result;
            }
        }

        public async Task<FedwireParseResult> ParseFedwireAsync(
            string rawMessage,
            bool isImad,
            CancellationToken ct = default)
        {
            var result = new FedwireParseResult { Success = false, IsImad = isImad };

            try
            {
                if (string.IsNullOrEmpty(rawMessage))
                {
                    result.ErrorMessage = "Raw message is empty";
                    return result;
                }

                if (isImad)
                {
                    result.Imad = ExtractFedwireField(rawMessage, "IMAD");
                    result.SenderAba = ExtractFedwireField(rawMessage, "SenderABA");
                }
                else
                {
                    result.Omad = ExtractFedwireField(rawMessage, "OMAD");
                    result.ReceiverAba = ExtractFedwireField(rawMessage, "ReceiverABA");
                }

                result.Amount = ParseFedwireAmount(ExtractFedwireField(rawMessage, "Amount"));
                result.BusinessFunctionCode = ExtractFedwireField(rawMessage, "TypeCode");
                result.SenderReference = ExtractFedwireField(rawMessage, "SenderRef");
                result.BeneficiaryName = ExtractFedwireField(rawMessage, "BeneficiaryName");
                result.BeneficiaryAccount = ExtractFedwireField(rawMessage, "BeneficiaryAccount");
                result.OriginatorName = ExtractFedwireField(rawMessage, "OriginatorName");
                result.OriginatorAccount = ExtractFedwireField(rawMessage, "OriginatorAccount");

                result.Success = true;
                return result;
            }
            catch (Exception ex)
            {
                result.ErrorMessage = $"Fedwire parse error: {ex.Message}";
                return result;
            }
        }

        public async Task<TARGET2ParseResult> ParseTARGET2Async(
            string rawMessage,
            CancellationToken ct = default)
        {
            var result = new TARGET2ParseResult { Success = false };

            try
            {
                if (string.IsNullOrEmpty(rawMessage))
                {
                    result.ErrorMessage = "Raw message is empty";
                    return result;
                }

                result.SettlementReference = ExtractTarget2Field(rawMessage, "TRN");
                result.InstructionId = ExtractTarget2Field(rawMessage, "InstrId");
                result.EndToEndId = ExtractTarget2Field(rawMessage, "EndToEndId");
                result.Amount = ParseTarget2Amount(ExtractTarget2Field(rawMessage, "IntrBkSttlmAmt"));
                result.Currency = ExtractTarget2Field(rawMessage, "Ccy") ?? "EUR";
                result.SettlementDate = ParseTarget2Date(ExtractTarget2Field(rawMessage, "IntrBkSttlmDt"));
                result.DebtorBic = ExtractTarget2Field(rawMessage, "DbtrAgt/FinInstnId/BIC");
                result.CreditorBic = ExtractTarget2Field(rawMessage, "CdtrAgt/FinInstnId/BIC");
                result.SettlementStatus = ExtractTarget2Field(rawMessage, "SttlmSts");

                result.Success = true;
                return result;
            }
            catch (Exception ex)
            {
                result.ErrorMessage = $"TARGET2 parse error: {ex.Message}";
                return result;
            }
        }

        private async Task<ParsedMessageData> ParseMessageByTypeAsync(
            LedgerTruthMessageRequest request,
            CancellationToken ct)
        {
            var data = new ParsedMessageData();

            switch (request.MessageType.ToUpperInvariant())
            {
                case "MT103":
                    var mt103 = await ParseMT103Async(request.RawMessage, ct);
                    data.Success = mt103.Success;
                    data.ErrorMessage = mt103.ErrorMessage;
                    data.MessageReference = mt103.MessageReference;
                    data.Uetr = mt103.Uetr;
                    data.BankSwift = mt103.BankSwift;
                    data.Amount = mt103.Amount;
                    data.Currency = mt103.Currency;
                    data.ValueDate = mt103.ValueDate;
                    data.BeneficiaryAccount = mt103.BeneficiaryAccount;
                    data.BeneficiaryName = mt103.BeneficiaryName;
                    data.BeneficiaryBankSwift = mt103.BeneficiaryBankSwift;
                    data.OriginatorAccount = mt103.OriginatorAccount;
                    data.OriginatorName = mt103.OriginatorName;
                    data.OriginatorBankSwift = mt103.OriginatorBankSwift;
                    break;

                case "MT202":
                    var mt202 = await ParseMT202Async(request.RawMessage, ct);
                    data.Success = mt202.Success;
                    data.ErrorMessage = mt202.ErrorMessage;
                    data.MessageReference = mt202.MessageReference;
                    data.Uetr = mt202.Uetr;
                    data.BankSwift = mt202.BankSwift;
                    data.Amount = mt202.Amount;
                    data.Currency = mt202.Currency;
                    data.ValueDate = mt202.ValueDate;
                    data.BeneficiaryBankSwift = mt202.BeneficiaryBankSwift;
                    break;

                case "MT910":
                    var mt910 = await ParseMT910Async(request.RawMessage, ct);
                    data.Success = mt910.Success;
                    data.ErrorMessage = mt910.ErrorMessage;
                    data.MessageReference = mt910.MessageReference;
                    data.BankSwift = mt910.OrderingInstitution;
                    data.Amount = mt910.Amount;
                    data.Currency = mt910.Currency;
                    data.ValueDate = mt910.ValueDate;
                    data.BeneficiaryAccount = mt910.AccountId;
                    data.OriginatorName = mt910.OrderingCustomer;
                    break;

                case "MT950":
                    var mt950 = await ParseMT950Async(request.RawMessage, ct);
                    data.Success = mt950.Success;
                    data.ErrorMessage = mt950.ErrorMessage;
                    data.MessageReference = mt950.MessageReference;
                    data.BeneficiaryAccount = mt950.AccountId;
                    data.Currency = mt950.Currency;
                    data.Amount = mt950.ClosingBalance;
                    break;

                case "CAMT053":
                    var camt053 = await ParseCAMT053Async(request.RawMessage, ct);
                    data.Success = camt053.Success;
                    data.ErrorMessage = camt053.ErrorMessage;
                    data.MessageReference = camt053.MessageId;
                    data.BeneficiaryAccount = camt053.AccountId;
                    data.Currency = camt053.Currency;
                    data.Amount = camt053.ClosingBalance;
                    break;

                case "CAMT054":
                    var camt054 = await ParseCAMT054Async(request.RawMessage, ct);
                    data.Success = camt054.Success;
                    data.ErrorMessage = camt054.ErrorMessage;
                    data.MessageReference = camt054.MessageId;
                    data.BeneficiaryAccount = camt054.AccountId;
                    break;

                case "FEDWIRE_IMAD":
                    var fedwireImad = await ParseFedwireAsync(request.RawMessage, true, ct);
                    data.Success = fedwireImad.Success;
                    data.ErrorMessage = fedwireImad.ErrorMessage;
                    data.SettlementReference = fedwireImad.Imad;
                    data.Amount = fedwireImad.Amount;
                    data.Currency = "USD";
                    data.BeneficiaryAccount = fedwireImad.BeneficiaryAccount;
                    data.BeneficiaryName = fedwireImad.BeneficiaryName;
                    data.OriginatorAccount = fedwireImad.OriginatorAccount;
                    data.OriginatorName = fedwireImad.OriginatorName;
                    break;

                case "FEDWIRE_OMAD":
                    var fedwireOmad = await ParseFedwireAsync(request.RawMessage, false, ct);
                    data.Success = fedwireOmad.Success;
                    data.ErrorMessage = fedwireOmad.ErrorMessage;
                    data.SettlementReference = fedwireOmad.Omad;
                    data.Amount = fedwireOmad.Amount;
                    data.Currency = "USD";
                    data.BeneficiaryAccount = fedwireOmad.BeneficiaryAccount;
                    data.BeneficiaryName = fedwireOmad.BeneficiaryName;
                    data.OriginatorAccount = fedwireOmad.OriginatorAccount;
                    data.OriginatorName = fedwireOmad.OriginatorName;
                    break;

                case "TARGET2":
                    var target2 = await ParseTARGET2Async(request.RawMessage, ct);
                    data.Success = target2.Success;
                    data.ErrorMessage = target2.ErrorMessage;
                    data.SettlementReference = target2.SettlementReference;
                    data.Amount = target2.Amount;
                    data.Currency = target2.Currency;
                    data.ValueDate = target2.SettlementDate;
                    data.BankSwift = target2.DebtorBic;
                    data.BeneficiaryBankSwift = target2.CreditorBic;
                    break;

                default:
                    data.Success = true;
                    data.Amount = request.Amount;
                    break;
            }

            return data;
        }

        private string DetermineSettlementSystem(string messageType)
        {
            return messageType.ToUpperInvariant() switch
            {
                "MT103" or "MT202" or "MT910" or "MT950" => "SWIFT",
                "CAMT053" or "CAMT054" => "ISO20022",
                "FEDWIRE_IMAD" or "FEDWIRE_OMAD" => "FEDWIRE",
                "TARGET2" => "TARGET2",
                _ => "UNKNOWN"
            };
        }

        private string DetermineRecommendedAction(LedgerTruthEventRecord eventRecord)
        {
            if (eventRecord.SlaBreached)
            {
                return "ESCALATE_TO_ENFORCEMENT";
            }

            if (eventRecord.SlaDeadline.HasValue)
            {
                var minutesUntilBreach = (eventRecord.SlaDeadline.Value - DateTime.UtcNow).TotalMinutes;
                if (minutesUntilBreach < 60)
                {
                    return "ISSUE_POSTING_DEMAND";
                }
                if (minutesUntilBreach < 240)
                {
                    return "SEND_TECHNICAL_NUDGE";
                }
            }

            return "CONTINUE_MONITORING";
        }

        private string ExtractField(string message, string tag, int maxLength)
        {
            if (string.IsNullOrEmpty(message) || string.IsNullOrEmpty(tag))
                return null;

            var startIndex = message.IndexOf(tag, StringComparison.OrdinalIgnoreCase);
            if (startIndex < 0)
                return null;

            startIndex += tag.Length;
            var endIndex = message.IndexOf('\n', startIndex);
            if (endIndex < 0)
                endIndex = message.Length;

            var value = message.Substring(startIndex, Math.Min(endIndex - startIndex, maxLength)).Trim();
            return string.IsNullOrEmpty(value) ? null : value;
        }

        /// <summary>
        /// Extract a BIC from a SWIFT FIN option A field (:52A:, :56A:, :57A:, :58A:).
        /// Option A format per SWIFT User Handbook Category 2:
        ///   Line 1: optional [/1!a][/34x] party identifier (account) with leading '/'
        ///   Line 2: 4!a2!a2!c[3!c] BIC (BIC8 or BIC11)
        /// If the first line after the tag starts with '/', it is an account identifier
        /// and the BIC is on the next line. Otherwise the first line IS the BIC.
        /// </summary>
        private string ExtractBicOptionA(string message, string tag)
        {
            if (string.IsNullOrEmpty(message) || string.IsNullOrEmpty(tag))
                return null;

            var startIndex = message.IndexOf(tag, StringComparison.OrdinalIgnoreCase);
            if (startIndex < 0)
                return null;

            startIndex += tag.Length;
            var end1 = message.IndexOf('\n', startIndex);
            if (end1 < 0)
                end1 = message.Length;

            var line1 = message.Substring(startIndex, end1 - startIndex).TrimEnd('\r').Trim();
            if (string.IsNullOrEmpty(line1))
                return null;

            // First line is the BIC (no leading party identifier).
            if (!line1.StartsWith("/"))
                return line1.Length > 11 ? line1.Substring(0, 11) : line1;

            // First line is the party identifier; BIC is on line 2.
            if (end1 >= message.Length)
                return null;

            var line2Start = end1 + 1;
            var end2 = message.IndexOf('\n', line2Start);
            if (end2 < 0)
                end2 = message.Length;

            var line2 = message.Substring(line2Start, end2 - line2Start).TrimEnd('\r').Trim();
            if (string.IsNullOrEmpty(line2))
                return null;

            // Safety: a BIC must not itself start with a SWIFT tag marker.
            if (line2.StartsWith(":"))
                return null;

            return line2.Length > 11 ? line2.Substring(0, 11) : line2;
        }

        private Guid? ExtractUetr(string message)
        {
            var uetrField = ExtractField(message, "{121:", 36);
            if (uetrField != null && Guid.TryParse(uetrField.TrimEnd('}'), out var uetr))
            {
                return uetr;
            }
            return null;
        }

        private decimal ExtractAmount(string message, string tag)
        {
            var field = ExtractField(message, tag, 50);
            if (string.IsNullOrEmpty(field) || field.Length < 10)
                return 0;

            var amountPart = field.Substring(9).Replace(",", ".");
            if (decimal.TryParse(amountPart, System.Globalization.NumberStyles.Any,
                System.Globalization.CultureInfo.InvariantCulture, out var amount))
            {
                return amount;
            }
            return 0;
        }

        private string ExtractCurrency(string message, string tag)
        {
            var field = ExtractField(message, tag, 50);
            if (string.IsNullOrEmpty(field) || field.Length < 9)
                return null;

            return field.Substring(6, 3);
        }

        private DateTime? ExtractValueDate(string message, string tag)
        {
            var field = ExtractField(message, tag, 50);
            if (string.IsNullOrEmpty(field) || field.Length < 6)
                return null;

            var datePart = field.Substring(0, 6);
            if (DateTime.TryParseExact(datePart, "yyMMdd",
                System.Globalization.CultureInfo.InvariantCulture,
                System.Globalization.DateTimeStyles.None, out var date))
            {
                return date;
            }
            return null;
        }

        private string ExtractBeneficiaryName(string message, string tag)
        {
            var startIndex = message.IndexOf(tag, StringComparison.OrdinalIgnoreCase);
            if (startIndex < 0)
                return null;

            startIndex += tag.Length;
            var lines = message.Substring(startIndex).Split('\n');
            if (lines.Length > 1)
            {
                return lines[1].Trim();
            }
            return null;
        }

        private string ExtractOriginatorName(string message)
        {
            var name = ExtractBeneficiaryName(message, ":50K:");
            if (name == null)
            {
                name = ExtractBeneficiaryName(message, ":50A:");
            }
            return name;
        }

        private decimal ExtractBalanceAmount(string message, string tag)
        {
            var field = ExtractField(message, tag, 50);
            if (string.IsNullOrEmpty(field) || field.Length < 15)
                return 0;

            var amountPart = field.Substring(10).Replace(",", ".");
            if (decimal.TryParse(amountPart, System.Globalization.NumberStyles.Any,
                System.Globalization.CultureInfo.InvariantCulture, out var amount))
            {
                return amount;
            }
            return 0;
        }

        private string ExtractBalanceCurrency(string message, string tag)
        {
            var field = ExtractField(message, tag, 50);
            if (string.IsNullOrEmpty(field) || field.Length < 10)
                return null;

            return field.Substring(7, 3);
        }

        private DateTime? ExtractBalanceDate(string message, string tag)
        {
            var field = ExtractField(message, tag, 50);
            if (string.IsNullOrEmpty(field) || field.Length < 7)
                return null;

            var datePart = field.Substring(1, 6);
            if (DateTime.TryParseExact(datePart, "yyMMdd",
                System.Globalization.CultureInfo.InvariantCulture,
                System.Globalization.DateTimeStyles.None, out var date))
            {
                return date;
            }
            return null;
        }

        private List<MT950Transaction> ExtractStatementTransactions(string message)
        {
            var transactions = new List<MT950Transaction>();
            var lines = message.Split('\n');
            MT950Transaction currentTxn = null;

            foreach (var line in lines)
            {
                if (line.StartsWith(":61:"))
                {
                    if (currentTxn != null)
                    {
                        transactions.Add(currentTxn);
                    }
                    currentTxn = new MT950Transaction
                    {
                        RawLine = line.Substring(4)
                    };
                }
                else if (line.StartsWith(":86:") && currentTxn != null)
                {
                    currentTxn.Details = line.Substring(4);
                }
            }

            if (currentTxn != null)
            {
                transactions.Add(currentTxn);
            }

            return transactions;
        }

        private string ExtractXmlElement(string xml, string elementName)
        {
            var startTag = $"<{elementName}>";
            var endTag = $"</{elementName}>";

            var startIndex = xml.IndexOf(startTag, StringComparison.OrdinalIgnoreCase);
            if (startIndex < 0)
            {
                startTag = $"<{elementName} ";
                startIndex = xml.IndexOf(startTag, StringComparison.OrdinalIgnoreCase);
                if (startIndex < 0)
                    return null;

                var closeIndex = xml.IndexOf('>', startIndex);
                if (closeIndex < 0)
                    return null;

                startIndex = closeIndex + 1;
            }
            else
            {
                startIndex += startTag.Length;
            }

            var endIndex = xml.IndexOf(endTag, startIndex, StringComparison.OrdinalIgnoreCase);
            if (endIndex < 0)
            {
                endIndex = xml.IndexOf("</", startIndex);
                if (endIndex < 0)
                    return null;
            }

            return xml.Substring(startIndex, endIndex - startIndex).Trim();
        }

        private DateTime? ParseXmlDateTime(string value)
        {
            if (string.IsNullOrEmpty(value))
                return null;

            if (DateTime.TryParse(value, out var date))
                return date;

            return null;
        }

        private decimal ParseXmlDecimal(string value)
        {
            if (string.IsNullOrEmpty(value))
                return 0;

            if (decimal.TryParse(value, System.Globalization.NumberStyles.Any,
                System.Globalization.CultureInfo.InvariantCulture, out var amount))
            {
                return amount;
            }
            return 0;
        }

        private List<CamtEntry> ExtractCamtEntries(string xml)
        {
            var entries = new List<CamtEntry>();
            var entryStart = 0;

            while ((entryStart = xml.IndexOf("<Ntry>", entryStart, StringComparison.OrdinalIgnoreCase)) >= 0)
            {
                var entryEnd = xml.IndexOf("</Ntry>", entryStart, StringComparison.OrdinalIgnoreCase);
                if (entryEnd < 0)
                    break;

                var entryXml = xml.Substring(entryStart, entryEnd - entryStart + 7);
                entries.Add(new CamtEntry
                {
                    Amount = ParseXmlDecimal(ExtractXmlElement(entryXml, "Amt")),
                    CreditDebitIndicator = ExtractXmlElement(entryXml, "CdtDbtInd"),
                    Status = ExtractXmlElement(entryXml, "Sts"),
                    BookingDate = ParseXmlDateTime(ExtractXmlElement(entryXml, "BookgDt/Dt")),
                    ValueDate = ParseXmlDateTime(ExtractXmlElement(entryXml, "ValDt/Dt")),
                    Reference = ExtractXmlElement(entryXml, "AcctSvcrRef")
                });

                entryStart = entryEnd + 7;
            }

            return entries;
        }

        private string ExtractFedwireField(string message, string fieldName)
        {
            var pattern = $"{fieldName}:";
            var startIndex = message.IndexOf(pattern, StringComparison.OrdinalIgnoreCase);
            if (startIndex < 0)
                return null;

            startIndex += pattern.Length;
            var endIndex = message.IndexOfAny(new[] { '\n', '\r', '|' }, startIndex);
            if (endIndex < 0)
                endIndex = message.Length;

            return message.Substring(startIndex, endIndex - startIndex).Trim();
        }

        private decimal ParseFedwireAmount(string value)
        {
            if (string.IsNullOrEmpty(value))
                return 0;

            value = value.Replace(",", "").Replace("$", "");
            if (decimal.TryParse(value, System.Globalization.NumberStyles.Any,
                System.Globalization.CultureInfo.InvariantCulture, out var amount))
            {
                return amount;
            }
            return 0;
        }

        private string ExtractTarget2Field(string message, string fieldPath)
        {
            return ExtractXmlElement(message, fieldPath.Split('/').Last());
        }

        private decimal ParseTarget2Amount(string value)
        {
            return ParseXmlDecimal(value);
        }

        private DateTime? ParseTarget2Date(string value)
        {
            return ParseXmlDateTime(value);
        }
    }

    #region Request/Response Models

    public class LedgerTruthMessageRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string MessageType { get; set; } = string.Empty;
        public string RawMessage { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string ProcessedBy { get; set; } = string.Empty;
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class LedgerTruthDetectionResult
    {
        public Guid EventId { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public string MessageType { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string ErrorCode { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public DateTime ProcessedAt { get; set; }
        public LedgerTruthEventRecord EventRecord { get; set; }
        public string AckStatus { get; set; } = string.Empty;
        public DateTime? LiabilityClockStart { get; set; }
        public DateTime? SlaDeadline { get; set; }
    }

    public class LedgerTruthEventRecord
    {
        public Guid Id { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public Guid? Uetr { get; set; }
        public string MessageType { get; set; } = string.Empty;
        public string MessageReference { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string AckStatus { get; set; } = string.Empty;
        public string AckReference { get; set; } = string.Empty;
        public DateTime? AckTimestamp { get; set; }
        public string SettlementReference { get; set; } = string.Empty;
        public string SettlementSystem { get; set; } = string.Empty;
        public string PostingStatus { get; set; } = string.Empty;
        public DateTime? PostingTimestamp { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime? ValueDate { get; set; }
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string BeneficiaryBankSwift { get; set; } = string.Empty;
        public string OriginatorAccount { get; set; } = string.Empty;
        public string OriginatorName { get; set; } = string.Empty;
        public string OriginatorBankSwift { get; set; } = string.Empty;
        public DateTime? LiabilityClockStart { get; set; }
        public DateTime? SlaDeadline { get; set; }
        public bool SlaBreached { get; set; }
        public string ImpairmentType { get; set; } = string.Empty;
        public int? ImpairmentDurationMinutes { get; set; }
        public string ShadowLedgerAccount { get; set; } = string.Empty;
        public string ShadowLedgerType { get; set; } = string.Empty;
        public string TreasuryAssertionStatus { get; set; } = string.Empty;
        public DateTime? TreasuryAssertionAt { get; set; }
        public string TreasuryAssertionReference { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public DateTime? LickTimestamp { get; set; }
        public string SentinelMode { get; set; } = string.Empty;
        public int SentinelEscalationLevel { get; set; }
        public bool ForensicPackGenerated { get; set; }
        public string ForensicPackReference { get; set; } = string.Empty;
        public string RawMessageJson { get; set; } = string.Empty;
        public string MetadataJson { get; set; } = string.Empty;
        public DateTime ReceivedAt { get; set; }
        public DateTime CreatedAt { get; set; }
        public string CreatedBy { get; set; } = string.Empty;
        public DateTime? UpdatedAt { get; set; }
        public string UpdatedBy { get; set; } = string.Empty;
    }

    public class LedgerTruthCorrelationResult
    {
        public string KoreId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string ErrorCode { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public DateTime CorrelatedAt { get; set; }
        public LedgerTruthEventRecord EventRecord { get; set; }
        public bool HasAck { get; set; }
        public bool IsPosted { get; set; }
        public bool IsSlaBreached { get; set; }
        public int LiabilityDurationMinutes { get; set; }
        public bool RequiresAction { get; set; }
        public string RecommendedAction { get; set; } = string.Empty;
    }

    public class LedgerTruthAckRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string AckStatus { get; set; } = string.Empty;
        public string AckReference { get; set; } = string.Empty;
        public DateTime? AckTimestamp { get; set; }
        public string ProcessedBy { get; set; } = string.Empty;
    }

    public class LedgerTruthAckResult
    {
        public string KoreId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string ErrorCode { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public DateTime ProcessedAt { get; set; }
        public string PreviousAckStatus { get; set; } = string.Empty;
        public string NewAckStatus { get; set; } = string.Empty;
        public DateTime? LiabilityClockStart { get; set; }
    }

    public class LedgerTruthPostingResult
    {
        public string KoreId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string ErrorCode { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public DateTime ProcessedAt { get; set; }
        public string PreviousPostingStatus { get; set; } = string.Empty;
        public string NewPostingStatus { get; set; } = string.Empty;
        public DateTime? PostingTimestamp { get; set; }
        public int? ImpairmentDurationMinutes { get; set; }
    }

    public class LedgerTruthSlaResult
    {
        public string KoreId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string ErrorCode { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public DateTime CheckedAt { get; set; }
        public DateTime? SlaDeadline { get; set; }
        public DateTime? LiabilityClockStart { get; set; }
        public string PostingStatus { get; set; } = string.Empty;
        public bool IsBreached { get; set; }
        public int MinutesUntilBreach { get; set; }
        public int MinutesSinceBreach { get; set; }
    }

    public class LedgerTruthBatchResult
    {
        public Guid BatchId { get; set; }
        public bool Success { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan Duration { get; set; }
        public int TotalRequests { get; set; }
        public int SuccessCount { get; set; }
        public int FailureCount { get; set; }
        public List<LedgerTruthDetectionResult> Results { get; set; } = new();
    }

    public class ParsedMessageData
    {
        public bool Success { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
        public string MessageReference { get; set; } = string.Empty;
        public Guid? Uetr { get; set; }
        public string AckReference { get; set; } = string.Empty;
        public string SettlementReference { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime? ValueDate { get; set; }
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string BeneficiaryBankSwift { get; set; } = string.Empty;
        public string OriginatorAccount { get; set; } = string.Empty;
        public string OriginatorName { get; set; } = string.Empty;
        public string OriginatorBankSwift { get; set; } = string.Empty;
    }

    public class MT103ParseResult
    {
        public bool Success { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
        public string MessageReference { get; set; } = string.Empty;
        public Guid? Uetr { get; set; }
        public string BankSwift { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime? ValueDate { get; set; }
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string BeneficiaryBankSwift { get; set; } = string.Empty;
        public string OriginatorAccount { get; set; } = string.Empty;
        public string OriginatorName { get; set; } = string.Empty;
        public string OriginatorBankSwift { get; set; } = string.Empty;
        public string RemittanceInfo { get; set; } = string.Empty;
    }

    public class MT202ParseResult
    {
        public bool Success { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
        public string MessageReference { get; set; } = string.Empty;
        public string RelatedReference { get; set; } = string.Empty;
        public Guid? Uetr { get; set; }
        public string BankSwift { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime? ValueDate { get; set; }
        public string IntermediaryBankSwift { get; set; } = string.Empty;
        public string BeneficiaryBankSwift { get; set; } = string.Empty;
    }

    public class MT910ParseResult
    {
        public bool Success { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
        public string MessageReference { get; set; } = string.Empty;
        public string RelatedReference { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime? ValueDate { get; set; }
        public string OrderingCustomer { get; set; } = string.Empty;
        public string OrderingInstitution { get; set; } = string.Empty;
    }

    public class MT950ParseResult
    {
        public bool Success { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
        public string MessageReference { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public string StatementNumber { get; set; } = string.Empty;
        public decimal OpeningBalance { get; set; }
        public decimal ClosingBalance { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime? StatementDate { get; set; }
        public List<MT950Transaction> Transactions { get; set; } = new();
    }

    public class MT950Transaction
    {
        public string RawLine { get; set; } = string.Empty;
        public string Details { get; set; } = string.Empty;
    }

    public class CAMT053ParseResult
    {
        public bool Success { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
        public string MessageId { get; set; } = string.Empty;
        public DateTime? CreationDateTime { get; set; }
        public string AccountId { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public decimal OpeningBalance { get; set; }
        public decimal ClosingBalance { get; set; }
        public List<CamtEntry> Entries { get; set; } = new();
    }

    public class CAMT054ParseResult
    {
        public bool Success { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
        public string MessageId { get; set; } = string.Empty;
        public DateTime? CreationDateTime { get; set; }
        public string AccountId { get; set; } = string.Empty;
        public string NotificationType { get; set; } = string.Empty;
        public List<CamtEntry> Entries { get; set; } = new();
    }

    public class CamtEntry
    {
        public decimal Amount { get; set; }
        public string CreditDebitIndicator { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime? BookingDate { get; set; }
        public DateTime? ValueDate { get; set; }
        public string Reference { get; set; } = string.Empty;
    }

    public class FedwireParseResult
    {
        public bool Success { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
        public bool IsImad { get; set; }
        public string Imad { get; set; } = string.Empty;
        public string Omad { get; set; } = string.Empty;
        public string SenderAba { get; set; } = string.Empty;
        public string ReceiverAba { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string BusinessFunctionCode { get; set; } = string.Empty;
        public string SenderReference { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string OriginatorName { get; set; } = string.Empty;
        public string OriginatorAccount { get; set; } = string.Empty;
    }

    public class TARGET2ParseResult
    {
        public bool Success { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
        public string SettlementReference { get; set; } = string.Empty;
        public string InstructionId { get; set; } = string.Empty;
        public string EndToEndId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime? SettlementDate { get; set; }
        public string DebtorBic { get; set; } = string.Empty;
        public string CreditorBic { get; set; } = string.Empty;
        public string SettlementStatus { get; set; } = string.Empty;
    }

    #endregion
}
