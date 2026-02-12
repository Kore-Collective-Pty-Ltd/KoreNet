using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.EntityFrameworkCore;
using Common.Fabric.Audit;
using Common.Fabric.Services;
using Fabric.Data.Data;
using Fabric.Data.Entities.SettlementAuthority;

namespace Fabric.Data.Services.SettlementAuthority
{
    public interface IDeterministicPostingEngineService
    {
        Task<PostingResult> ProcessBankAckAsync(BankAckInput input, CancellationToken ct = default);
        Task<PostingResult> PostInternallyAsync(string eventId, CancellationToken ct = default);
        Task<SyntheticMessageResult> GenerateSyntheticMt910Async(string eventId, CancellationToken ct = default);
        Task<SyntheticMessageResult> GenerateSyntheticCamtAsync(string eventId, CancellationToken ct = default);
        Task<PostingDemandResult> EmitPostingDemandAsync(string eventId, CancellationToken ct = default);
        Task<SettlementAuthorityEventEntity?> GetEventAsync(string eventId, CancellationToken ct = default);
        Task<List<SettlementAuthorityEventEntity>> GetPendingEventsAsync(CancellationToken ct = default);
        Task<DPESummary> GetEngineSummaryAsync(CancellationToken ct = default);
        Task<DeterministicPostingResult> ProcessMT103Async(MT103Input input, CancellationToken ct = default);
        Task<DeterministicPostingResult> ProcessFedwireAsync(FedwireInput input, CancellationToken ct = default);
        Task<DeterministicPostingResult> ProcessSEPAAsync(SEPAInput input, CancellationToken ct = default);
        Task<DeterministicPostingResult> ProcessTARGET2Async(TARGET2Input input, CancellationToken ct = default);
        Task<DeterministicPostingResult> GeneratePostingDemandAsync(string eventId, CancellationToken ct = default);
        Task<DeterministicPostingResult> GenerateSyntheticMT910Async(string eventId, CancellationToken ct = default);
        Task<List<SettlementAuthorityEventEntity>> GetPendingPostingsAsync(CancellationToken ct = default);
    }

    public class DeterministicPostingEngineService : IDeterministicPostingEngineService
    {
        private readonly ILogger<DeterministicPostingEngineService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;
        private readonly FabricDbContext _dbContext;

        public DeterministicPostingEngineService(ILogger<DeterministicPostingEngineService> logger, IAuditTrail auditTrail, IKoreIdService koreIdService, FabricDbContext dbContext)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
            _dbContext = dbContext;
        }

        public async Task<PostingResult> ProcessBankAckAsync(BankAckInput input, CancellationToken ct = default)
        {
            var operationId = $"DPE-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..32];
            _logger.LogInformation("DPE_V7.7.7: Processing bank ACK - EventId={EventId}, AckType={AckType}", input.EventId, input.AckType);

            try
            {
                var settlementEvent = await _dbContext.SettlementAuthorityEvents.FirstOrDefaultAsync(e => e.EventId == input.EventId, ct);
                if (settlementEvent == null)
                {
                    var koreId = _koreIdService.GenerateSettlementKoreId();
                    settlementEvent = new SettlementAuthorityEventEntity
                    {
                        EventId = input.EventId ?? new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
                        KoreId = koreId,
                        UETR = input.UETR,
                        EventType = "BANK_ACK_RECEIVED",
                        MessageType = input.MessageType ?? "MT103",
                        Rail = input.Rail ?? "SWIFT",
                        SourceBank = input.BankName ?? "UNKNOWN",
                        SourceBankSwift = input.BankSwift,
                        TargetBank = "KORENET",
                        Amount = input.Amount,
                        Currency = input.Currency ?? "ZAR",
                        Status = "ACK_RECEIVED",
                        PostingStatus = "PENDING",
                        BankAckReceived = true,
                        BankAckReceivedAt = DateTime.UtcNow,
                        CreatedAt = DateTime.UtcNow,
                        CreatedBy = "DPE_V7.7.7"
                    };
                    _dbContext.SettlementAuthorityEvents.Add(settlementEvent);
                }
                else
                {
                    settlementEvent.BankAckReceived = true;
                    settlementEvent.BankAckReceivedAt = DateTime.UtcNow;
                    settlementEvent.Status = "ACK_RECEIVED";
                    settlementEvent.UpdatedAt = DateTime.UtcNow;
                }

                var bankAck = new SettlementAuthorityBankAckEntity
                {
                    AckId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
                    EventId = settlementEvent.EventId,
                    KoreId = settlementEvent.KoreId,
                    UETR = input.UETR,
                    AckType = input.AckType ?? "POSITIVE",
                    BankName = input.BankName ?? "UNKNOWN",
                    BankSwift = input.BankSwift,
                    AckStatus = "RECEIVED",
                    AckReference = input.AckReference,
                    Rail = input.Rail ?? "SWIFT",
                    MessageType = input.MessageType ?? "MT103",
                    Amount = input.Amount,
                    Currency = input.Currency,
                    AckReceivedAt = DateTime.UtcNow,
                    IsPositiveAck = input.AckType?.ToUpperInvariant() == "POSITIVE",
                    IsSettlementFinal = true,
                    TriggersDeterministicPosting = true,
                    RawAckPayload = input.RawPayload,
                    CreatedAt = DateTime.UtcNow,
                    CreatedBy = "DPE_V7.7.7"
                };
                bankAck.AckHash = ComputeHash($"{bankAck.AckId}|{bankAck.EventId}|{bankAck.Amount}|{DateTime.UtcNow:O}");
                _dbContext.SettlementAuthorityBankAcks.Add(bankAck);

                await _dbContext.SaveChangesAsync(ct);
                await _auditTrail.LogAsync("DPE_BankAckProcessed", new { operationId, eventId = settlementEvent.EventId, ackId = bankAck.AckId, timestamp = DateTime.UtcNow });

                if (bankAck.TriggersDeterministicPosting)
                {
                    await PostInternallyAsync(settlementEvent.EventId, ct);
                    await GenerateSyntheticMt910Async(settlementEvent.EventId, ct);
                    await EmitPostingDemandAsync(settlementEvent.EventId, ct);
                }

                return new PostingResult { OperationId = operationId, EventId = settlementEvent.EventId, Success = true, PostingStatus = settlementEvent.PostingStatus, Message = "Bank ACK processed and deterministic posting triggered" };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "DPE_V7.7.7: Failed to process bank ACK");
                return new PostingResult { OperationId = operationId, Success = false, Error = ex.Message };
            }
        }

        public async Task<PostingResult> PostInternallyAsync(string eventId, CancellationToken ct = default)
        {
            var operationId = $"DPE-POST-{DateTime.UtcNow:yyyyMMddHHmmss}";
            try
            {
                var settlementEvent = await _dbContext.SettlementAuthorityEvents.FirstOrDefaultAsync(e => e.EventId == eventId, ct);
                if (settlementEvent == null) return new PostingResult { OperationId = operationId, Success = false, Error = $"Event not found: {eventId}" };

                settlementEvent.InternallyPosted = true;
                settlementEvent.InternallyPostedAt = DateTime.UtcNow;
                settlementEvent.PostingStatus = "POSTED";
                settlementEvent.Status = "INTERNALLY_POSTED";
                settlementEvent.UpdatedAt = DateTime.UtcNow;
                await _dbContext.SaveChangesAsync(ct);

                await _auditTrail.LogAsync("DPE_InternalPosting", new { operationId, eventId, amount = settlementEvent.Amount, timestamp = DateTime.UtcNow });
                return new PostingResult { OperationId = operationId, EventId = eventId, Success = true, PostingStatus = "POSTED", Message = "Internal posting completed" };
            }
            catch (Exception ex) { return new PostingResult { OperationId = operationId, Success = false, Error = ex.Message }; }
        }

        public async Task<SyntheticMessageResult> GenerateSyntheticMt910Async(string eventId, CancellationToken ct = default)
        {
            var operationId = $"DPE-MT910-{DateTime.UtcNow:yyyyMMddHHmmss}";
            try
            {
                var settlementEvent = await _dbContext.SettlementAuthorityEvents.FirstOrDefaultAsync(e => e.EventId == eventId, ct);
                if (settlementEvent == null) return new SyntheticMessageResult { OperationId = operationId, Success = false, Error = $"Event not found: {eventId}" };

                var mt910 = new { messageId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(), messageType = "MT910", eventId, koreId = settlementEvent.KoreId, amount = settlementEvent.Amount, currency = settlementEvent.Currency, generatedAt = DateTime.UtcNow, authority = "KORENET_DPE", status = "SYNTHETIC" };
                settlementEvent.SyntheticMt910Generated = true;
                settlementEvent.SyntheticMt910GeneratedAt = DateTime.UtcNow;
                settlementEvent.SyntheticMt910Json = JsonSerializer.Serialize(mt910);
                settlementEvent.UpdatedAt = DateTime.UtcNow;
                await _dbContext.SaveChangesAsync(ct);

                await _auditTrail.LogAsync("DPE_SyntheticMT910", new { operationId, eventId, timestamp = DateTime.UtcNow });
                return new SyntheticMessageResult { OperationId = operationId, EventId = eventId, Success = true, MessageType = "MT910", MessageJson = settlementEvent.SyntheticMt910Json };
            }
            catch (Exception ex) { return new SyntheticMessageResult { OperationId = operationId, Success = false, Error = ex.Message }; }
        }

        public async Task<SyntheticMessageResult> GenerateSyntheticCamtAsync(string eventId, CancellationToken ct = default)
        {
            var operationId = $"DPE-CAMT-{DateTime.UtcNow:yyyyMMddHHmmss}";
            try
            {
                var settlementEvent = await _dbContext.SettlementAuthorityEvents.FirstOrDefaultAsync(e => e.EventId == eventId, ct);
                if (settlementEvent == null) return new SyntheticMessageResult { OperationId = operationId, Success = false, Error = $"Event not found: {eventId}" };

                var camt = new { messageId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(), messageType = "CAMT.054", eventId, koreId = settlementEvent.KoreId, amount = settlementEvent.Amount, currency = settlementEvent.Currency, generatedAt = DateTime.UtcNow, authority = "KORENET_DPE", status = "SYNTHETIC" };
                settlementEvent.SyntheticCamtGenerated = true;
                settlementEvent.SyntheticCamtGeneratedAt = DateTime.UtcNow;
                settlementEvent.SyntheticCamtJson = JsonSerializer.Serialize(camt);
                settlementEvent.UpdatedAt = DateTime.UtcNow;
                await _dbContext.SaveChangesAsync(ct);

                await _auditTrail.LogAsync("DPE_SyntheticCAMT", new { operationId, eventId, timestamp = DateTime.UtcNow });
                return new SyntheticMessageResult { OperationId = operationId, EventId = eventId, Success = true, MessageType = "CAMT.054", MessageJson = settlementEvent.SyntheticCamtJson };
            }
            catch (Exception ex) { return new SyntheticMessageResult { OperationId = operationId, Success = false, Error = ex.Message }; }
        }

        public async Task<PostingDemandResult> EmitPostingDemandAsync(string eventId, CancellationToken ct = default)
        {
            var operationId = $"DPE-DEMAND-{DateTime.UtcNow:yyyyMMddHHmmss}";
            try
            {
                var settlementEvent = await _dbContext.SettlementAuthorityEvents.FirstOrDefaultAsync(e => e.EventId == eventId, ct);
                if (settlementEvent == null) return new PostingDemandResult { OperationId = operationId, Success = false, Error = $"Event not found: {eventId}" };

                var demand = new { demandId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(), eventId, koreId = settlementEvent.KoreId, amount = settlementEvent.Amount, currency = settlementEvent.Currency, bank = settlementEvent.SourceBank, emittedAt = DateTime.UtcNow, authority = "KORENET_DPE", demandType = "POSTING_DEMAND", deadline = DateTime.UtcNow.AddHours(24) };
                settlementEvent.PostingDemandEmitted = true;
                settlementEvent.PostingDemandEmittedAt = DateTime.UtcNow;
                settlementEvent.PostingDemandJson = JsonSerializer.Serialize(demand);
                settlementEvent.UpdatedAt = DateTime.UtcNow;
                await _dbContext.SaveChangesAsync(ct);

                await _auditTrail.LogAsync("DPE_PostingDemand", new { operationId, eventId, timestamp = DateTime.UtcNow });
                return new PostingDemandResult { OperationId = operationId, EventId = eventId, Success = true, DemandJson = settlementEvent.PostingDemandJson };
            }
            catch (Exception ex) { return new PostingDemandResult { OperationId = operationId, Success = false, Error = ex.Message }; }
        }

        public async Task<SettlementAuthorityEventEntity?> GetEventAsync(string eventId, CancellationToken ct = default)
        {
            return await _dbContext.SettlementAuthorityEvents.FirstOrDefaultAsync(e => e.EventId == eventId, ct);
        }

        public async Task<List<SettlementAuthorityEventEntity>> GetPendingEventsAsync(CancellationToken ct = default)
        {
            return await _dbContext.SettlementAuthorityEvents.Where(e => e.PostingStatus == "PENDING" || e.PostingStatus == "NOT_POSTED").OrderBy(e => e.CreatedAt).ToListAsync(ct);
        }

        public async Task<DPESummary> GetEngineSummaryAsync(CancellationToken ct = default)
        {
            try
            {
                var events = await _dbContext.SettlementAuthorityEvents.ToListAsync(ct);
                return new DPESummary
                {
                    GeneratedAt = DateTime.UtcNow,
                    TotalEvents = events.Count,
                    AckReceivedCount = events.Count(e => e.BankAckReceived),
                    InternallyPostedCount = events.Count(e => e.InternallyPosted),
                    PendingCount = events.Count(e => !e.InternallyPosted),
                    SyntheticMt910Count = events.Count(e => e.SyntheticMt910Generated),
                    PostingDemandCount = events.Count(e => e.PostingDemandEmitted),
                    TotalAmount = events.Sum(e => e.Amount),
                    PostedAmount = events.Where(e => e.InternallyPosted).Sum(e => e.Amount)
                };
            }
            catch (Exception ex) { return new DPESummary { Error = ex.Message }; }
        }

        public async Task<DeterministicPostingResult> ProcessMT103Async(MT103Input input, CancellationToken ct = default)
        {
            var operationId = $"DPE-MT103-{DateTime.UtcNow:yyyyMMddHHmmss}";
            try
            {
                var result = await ProcessBankAckAsync(new BankAckInput
                {
                    EventId = input.EventId,
                    UETR = input.UETR,
                    AckType = "POSITIVE",
                    BankName = input.SenderBIC,
                    BankSwift = input.SenderBIC,
                    Rail = "SWIFT",
                    MessageType = "MT103",
                    Amount = input.Amount,
                    Currency = input.Currency,
                    RawPayload = input.RawMessage
                }, ct);

                return new DeterministicPostingResult
                {
                    OperationId = operationId,
                    EventId = result.EventId,
                    Success = result.Success,
                    SettlementAsserted = result.Success,
                    PostingStatus = result.PostingStatus,
                    AssertionReference = $"MT103-{operationId}",
                    AssertedAt = DateTime.UtcNow,
                    Message = result.Message,
                    Error = result.Error
                };
            }
            catch (Exception ex) { return new DeterministicPostingResult { OperationId = operationId, Success = false, Error = ex.Message }; }
        }

        public async Task<DeterministicPostingResult> ProcessFedwireAsync(FedwireInput input, CancellationToken ct = default)
        {
            var operationId = $"DPE-FEDWIRE-{DateTime.UtcNow:yyyyMMddHHmmss}";
            try
            {
                var result = await ProcessBankAckAsync(new BankAckInput
                {
                    EventId = input.EventId,
                    UETR = input.IMAD,
                    AckType = "POSITIVE",
                    BankName = input.SenderABA,
                    BankSwift = input.SenderABA,
                    Rail = "FEDWIRE",
                    MessageType = "FEDWIRE",
                    Amount = input.Amount,
                    Currency = input.Currency ?? "USD",
                    RawPayload = input.RawMessage
                }, ct);

                return new DeterministicPostingResult
                {
                    OperationId = operationId,
                    EventId = result.EventId,
                    Success = result.Success,
                    SettlementAsserted = result.Success,
                    PostingStatus = result.PostingStatus,
                    AssertionReference = $"FEDWIRE-{operationId}",
                    AssertedAt = DateTime.UtcNow,
                    Message = result.Message,
                    Error = result.Error
                };
            }
            catch (Exception ex) { return new DeterministicPostingResult { OperationId = operationId, Success = false, Error = ex.Message }; }
        }

        public async Task<DeterministicPostingResult> ProcessSEPAAsync(SEPAInput input, CancellationToken ct = default)
        {
            var operationId = $"DPE-SEPA-{DateTime.UtcNow:yyyyMMddHHmmss}";
            try
            {
                var result = await ProcessBankAckAsync(new BankAckInput
                {
                    EventId = input.EventId,
                    UETR = input.UETR ?? input.EndToEndId,
                    AckType = "POSITIVE",
                    BankName = input.DebtorBIC,
                    BankSwift = input.DebtorBIC,
                    Rail = "SEPA",
                    MessageType = "PACS.008",
                    Amount = input.Amount,
                    Currency = input.Currency ?? "EUR",
                    RawPayload = input.RawMessage
                }, ct);

                return new DeterministicPostingResult
                {
                    OperationId = operationId,
                    EventId = result.EventId,
                    Success = result.Success,
                    SettlementAsserted = result.Success,
                    PostingStatus = result.PostingStatus,
                    AssertionReference = $"SEPA-{operationId}",
                    AssertedAt = DateTime.UtcNow,
                    Message = result.Message,
                    Error = result.Error
                };
            }
            catch (Exception ex) { return new DeterministicPostingResult { OperationId = operationId, Success = false, Error = ex.Message }; }
        }

        public async Task<DeterministicPostingResult> ProcessTARGET2Async(TARGET2Input input, CancellationToken ct = default)
        {
            var operationId = $"DPE-TARGET2-{DateTime.UtcNow:yyyyMMddHHmmss}";
            try
            {
                var result = await ProcessBankAckAsync(new BankAckInput
                {
                    EventId = input.EventId,
                    UETR = input.UETR ?? input.InstructionId,
                    AckType = "POSITIVE",
                    BankName = input.SenderBIC,
                    BankSwift = input.SenderBIC,
                    Rail = "TARGET2",
                    MessageType = "TARGET2",
                    Amount = input.Amount,
                    Currency = input.Currency ?? "EUR",
                    RawPayload = input.RawMessage
                }, ct);

                return new DeterministicPostingResult
                {
                    OperationId = operationId,
                    EventId = result.EventId,
                    Success = result.Success,
                    SettlementAsserted = result.Success,
                    PostingStatus = result.PostingStatus,
                    AssertionReference = $"TARGET2-{operationId}",
                    AssertedAt = DateTime.UtcNow,
                    Message = result.Message,
                    Error = result.Error
                };
            }
            catch (Exception ex) { return new DeterministicPostingResult { OperationId = operationId, Success = false, Error = ex.Message }; }
        }

        public async Task<DeterministicPostingResult> GeneratePostingDemandAsync(string eventId, CancellationToken ct = default)
        {
            var operationId = $"DPE-DEMAND-{DateTime.UtcNow:yyyyMMddHHmmss}";
            try
            {
                var result = await EmitPostingDemandAsync(eventId, ct);
                return new DeterministicPostingResult
                {
                    OperationId = operationId,
                    EventId = eventId,
                    Success = result.Success,
                    SettlementAsserted = result.Success,
                    PostingStatus = "DEMAND_EMITTED",
                    PostingDemandReference = result.DemandJson,
                    AssertedAt = DateTime.UtcNow,
                    Message = "Posting demand generated",
                    Error = result.Error
                };
            }
            catch (Exception ex) { return new DeterministicPostingResult { OperationId = operationId, Success = false, Error = ex.Message }; }
        }

        public async Task<DeterministicPostingResult> GenerateSyntheticMT910Async(string eventId, CancellationToken ct = default)
        {
            var operationId = $"DPE-MT910-{DateTime.UtcNow:yyyyMMddHHmmss}";
            try
            {
                var result = await GenerateSyntheticMt910Async(eventId, ct);
                return new DeterministicPostingResult
                {
                    OperationId = operationId,
                    EventId = eventId,
                    Success = result.Success,
                    SettlementAsserted = result.Success,
                    PostingStatus = "MT910_GENERATED",
                    SyntheticMt910Reference = result.MessageJson,
                    AssertedAt = DateTime.UtcNow,
                    Message = "Synthetic MT910 generated",
                    Error = result.Error
                };
            }
            catch (Exception ex) { return new DeterministicPostingResult { OperationId = operationId, Success = false, Error = ex.Message }; }
        }

        public async Task<List<SettlementAuthorityEventEntity>> GetPendingPostingsAsync(CancellationToken ct = default)
        {
            return await GetPendingEventsAsync(ct);
        }

        private string ComputeHash(string content) { using var sha256 = SHA256.Create(); return Convert.ToHexString(sha256.ComputeHash(Encoding.UTF8.GetBytes(content))); }
    }

    public class BankAckInput { public string? EventId { get; set; } public string? UETR { get; set; } public string? AckType { get; set; } public string? BankName { get; set; } public string? BankSwift { get; set; } public string? AckReference { get; set; } public string? Rail { get; set; } public string? MessageType { get; set; } public decimal Amount { get; set; } public string? Currency { get; set; } public string? RawPayload { get; set; } public string? SourceBank { get; set; } }
    public class PostingResult { public string? OperationId { get; set; } public string? EventId { get; set; } public bool Success { get; set; } public string? PostingStatus { get; set; } public string? Message { get; set; } public string? Error { get; set; } public bool SettlementAsserted { get; set; } }
    public class SyntheticMessageResult { public string? OperationId { get; set; } public string? EventId { get; set; } public bool Success { get; set; } public string? MessageType { get; set; } public string? MessageJson { get; set; } public string? Error { get; set; } }
    public class PostingDemandResult { public string? OperationId { get; set; } public string? EventId { get; set; } public bool Success { get; set; } public string? DemandJson { get; set; } public string? Error { get; set; } }
    public class DPESummary { public DateTime GeneratedAt { get; set; } public int TotalEvents { get; set; } public int AckReceivedCount { get; set; } public int InternallyPostedCount { get; set; } public int PendingCount { get; set; } public int SyntheticMt910Count { get; set; } public int PostingDemandCount { get; set; } public decimal TotalAmount { get; set; } public decimal PostedAmount { get; set; } public string? Error { get; set; } }
}
