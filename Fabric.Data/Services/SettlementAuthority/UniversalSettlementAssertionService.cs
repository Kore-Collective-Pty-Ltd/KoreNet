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
    public interface IUniversalSettlementAssertionService
    {
        Task<SettlementAssertionResult> GenerateSettlementAssertionAsync(SettlementAssertionRequest request, CancellationToken ct = default);
        Task<WithdrawalReadyResult> GenerateWithdrawalReadyConfirmationAsync(string eventId, CancellationToken ct = default);
        Task<WithdrawalReadyResult> GenerateWithdrawalReadyConfirmationAsync(Guid eventId, CancellationToken ct = default);
        Task<TreasuryBookingResult> GenerateTreasuryBookingInstructionAsync(string eventId, CancellationToken ct = default);
        Task<TreasuryBookingResult> GenerateTreasuryBookingInstructionAsync(Guid eventId, CancellationToken ct = default);
        Task<SettlementAuthorityPostingAssertionEntity?> GetAssertionAsync(string assertionId, CancellationToken ct = default);
        Task<List<SettlementAuthorityPostingAssertionEntity>> GetAssertionsByEventAsync(string eventId, CancellationToken ct = default);
        Task<AssertionSummary> GetAssertionSummaryAsync(CancellationToken ct = default);
        Task<SettlementAssertionResult> AssertSettlementFinalityAsync(string eventId, CancellationToken ct = default);
        Task<SettlementAssertionResult> AssertSettlementFinalityAsync(Guid eventId, CancellationToken ct = default);
        Task<List<SettlementAuthorityPostingAssertionEntity>> GetAssertionsAsync(string? eventId, CancellationToken ct = default);
        Task<SettlementAssertionSummary> GetSettlementAssertionSummaryAsync(CancellationToken ct = default);
    }

    public class UniversalSettlementAssertionService : IUniversalSettlementAssertionService
    {
        private readonly ILogger<UniversalSettlementAssertionService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;
        private readonly FabricDbContext _dbContext;

        public UniversalSettlementAssertionService(ILogger<UniversalSettlementAssertionService> logger, IAuditTrail auditTrail, IKoreIdService koreIdService, FabricDbContext dbContext)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
            _dbContext = dbContext;
        }

        public async Task<SettlementAssertionResult> GenerateSettlementAssertionAsync(SettlementAssertionRequest request, CancellationToken ct = default)
        {
            var operationId = $"USA-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..32];
            _logger.LogInformation("USA_V7.7.7: Generating settlement assertion - EventId={EventId}, Amount={Amount}", request.EventId, request.Amount);

            try
            {
                var assertionId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString();
                var koreId = _koreIdService.GenerateSettlementKoreId();

                var assertion = new SettlementAuthorityPostingAssertionEntity
                {
                    AssertionId = assertionId,
                    EventId = request.EventId,
                    KoreId = koreId,
                    UETR = request.UETR,
                    AssertionType = request.AssertionType ?? "SETTLEMENT",
                    AssertionStatus = "ASSERTED",
                    Amount = request.Amount,
                    Currency = request.Currency ?? "ZAR",
                    BeneficiaryLedger = request.BeneficiaryLedger ?? "KORENET_BENEFICIARY",
                    TreasuryLedger = request.TreasuryLedger ?? "KORENET_TREASURY",
                    AssertedAt = DateTime.UtcNow,
                    IsWithdrawalReady = true,
                    WithdrawalReadyAt = DateTime.UtcNow,
                    BankAckId = request.BankAckId,
                    BankAckTimestamp = request.BankAckTimestamp,
                    BankPostedCredit = false,
                    SlaThresholdMinutes = 60,
                    SlaBreached = false,
                    CreatedAt = DateTime.UtcNow,
                    CreatedBy = "USA_V7.7.7"
                };

                var settlementCertificate = new
                {
                    certificateId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
                    assertionId,
                    eventId = request.EventId,
                    amount = request.Amount,
                    currency = request.Currency ?? "ZAR",
                    assertedAt = DateTime.UtcNow,
                    settlementAuthority = "KORENET",
                    legalBasis = "ACK_EQUALS_SETTLEMENT",
                    jurisdiction = request.Jurisdiction ?? "ZA"
                };

                assertion.PostingDemandJson = JsonSerializer.Serialize(new { demandId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(), eventId = request.EventId, amount = request.Amount, currency = request.Currency ?? "ZAR", demandedAt = DateTime.UtcNow, authority = "KORENET_DPE" });
                assertion.SyntheticMt910Json = JsonSerializer.Serialize(new { mt910Id = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(), eventId = request.EventId, amount = request.Amount, currency = request.Currency ?? "ZAR", generatedAt = DateTime.UtcNow, messageType = "MT910_SYNTHETIC" });
                assertion.TreasuryBookingInstructionJson = JsonSerializer.Serialize(new { instructionId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(), eventId = request.EventId, amount = request.Amount, currency = request.Currency ?? "ZAR", issuedAt = DateTime.UtcNow, bookingType = "TREASURY_CREDIT" });
                assertion.AssertionHash = ComputeAssertionHash(assertion);
                assertion.LickSignature = await GenerateLickSignatureAsync(assertion, ct);

                _dbContext.SettlementAuthorityPostingAssertions.Add(assertion);
                await _dbContext.SaveChangesAsync(ct);

                await _auditTrail.LogAsync("USA_AssertionGenerated", new { operationId, assertionId, eventId = request.EventId, amount = request.Amount, timestamp = DateTime.UtcNow });

                return new SettlementAssertionResult
                {
                    OperationId = operationId,
                    AssertionId = assertionId,
                    Success = true,
                    AssertionType = assertion.AssertionType,
                    AssertionStatus = assertion.AssertionStatus,
                    Amount = assertion.Amount,
                    Currency = assertion.Currency,
                    IsWithdrawalReady = assertion.IsWithdrawalReady,
                    SettlementCertificateJson = JsonSerializer.Serialize(settlementCertificate),
                    AssertionHash = assertion.AssertionHash,
                    LickSignature = assertion.LickSignature
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "USA_V7.7.7: Failed to generate settlement assertion");
                await _auditTrail.LogAsync("USA_AssertionFailed", new { operationId, error = ex.Message, timestamp = DateTime.UtcNow });
                return new SettlementAssertionResult { OperationId = operationId, Success = false, Error = ex.Message };
            }
        }

        public async Task<WithdrawalReadyResult> GenerateWithdrawalReadyConfirmationAsync(string eventId, CancellationToken ct = default)
        {
            var operationId = $"USA-WRC-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..32];
            try
            {
                var assertion = await _dbContext.SettlementAuthorityPostingAssertions.FirstOrDefaultAsync(a => a.EventId == eventId, ct);
                if (assertion == null) return new WithdrawalReadyResult { OperationId = operationId, Success = false, Error = $"No assertion found for event: {eventId}" };

                assertion.IsWithdrawalReady = true;
                assertion.WithdrawalReadyAt = DateTime.UtcNow;
                assertion.UpdatedAt = DateTime.UtcNow;
                await _dbContext.SaveChangesAsync(ct);

                var confirmation = new { confirmationId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(), assertionId = assertion.AssertionId, eventId, amount = assertion.Amount, currency = assertion.Currency, confirmedAt = DateTime.UtcNow, authority = "KORENET_USA" };

                await _auditTrail.LogAsync("USA_WithdrawalReady", new { operationId, assertionId = assertion.AssertionId, eventId, timestamp = DateTime.UtcNow });

                return new WithdrawalReadyResult { OperationId = operationId, AssertionId = assertion.AssertionId, Success = true, IsWithdrawalReady = true, WithdrawalReadyAt = assertion.WithdrawalReadyAt, ConfirmationJson = JsonSerializer.Serialize(confirmation) };
            }
            catch (Exception ex) { return new WithdrawalReadyResult { OperationId = operationId, Success = false, Error = ex.Message }; }
        }

        public async Task<TreasuryBookingResult> GenerateTreasuryBookingInstructionAsync(string eventId, CancellationToken ct = default)
        {
            var operationId = $"USA-TBI-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..32];
            try
            {
                var assertion = await _dbContext.SettlementAuthorityPostingAssertions.FirstOrDefaultAsync(a => a.EventId == eventId, ct);
                if (assertion == null) return new TreasuryBookingResult { OperationId = operationId, Success = false, Error = $"No assertion found for event: {eventId}" };

                var instruction = new { instructionId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(), assertionId = assertion.AssertionId, eventId, amount = assertion.Amount, currency = assertion.Currency, beneficiaryLedger = assertion.BeneficiaryLedger, treasuryLedger = assertion.TreasuryLedger, issuedAt = DateTime.UtcNow, bookingType = "TREASURY_CREDIT", authority = "KORENET_USA" };

                assertion.TreasuryBookingInstructionJson = JsonSerializer.Serialize(instruction);
                assertion.UpdatedAt = DateTime.UtcNow;
                await _dbContext.SaveChangesAsync(ct);

                await _auditTrail.LogAsync("USA_TreasuryBookingIssued", new { operationId, assertionId = assertion.AssertionId, eventId, timestamp = DateTime.UtcNow });

                return new TreasuryBookingResult { OperationId = operationId, AssertionId = assertion.AssertionId, Success = true, InstructionJson = JsonSerializer.Serialize(instruction) };
            }
            catch (Exception ex) { return new TreasuryBookingResult { OperationId = operationId, Success = false, Error = ex.Message }; }
        }

        public async Task<SettlementAuthorityPostingAssertionEntity?> GetAssertionAsync(string assertionId, CancellationToken ct = default)
        {
            return await _dbContext.SettlementAuthorityPostingAssertions.FirstOrDefaultAsync(a => a.AssertionId == assertionId, ct);
        }

        public async Task<List<SettlementAuthorityPostingAssertionEntity>> GetAssertionsByEventAsync(string eventId, CancellationToken ct = default)
        {
            return await _dbContext.SettlementAuthorityPostingAssertions.Where(a => a.EventId == eventId).OrderByDescending(a => a.CreatedAt).ToListAsync(ct);
        }

        public async Task<AssertionSummary> GetAssertionSummaryAsync(CancellationToken ct = default)
        {
            try
            {
                var assertions = await _dbContext.SettlementAuthorityPostingAssertions.ToListAsync(ct);
                return new AssertionSummary
                {
                    GeneratedAt = DateTime.UtcNow,
                    TotalAssertions = assertions.Count,
                    WithdrawalReadyCount = assertions.Count(a => a.IsWithdrawalReady),
                    SlaBreachedCount = assertions.Count(a => a.SlaBreached),
                    TotalAmountAsserted = assertions.Sum(a => a.Amount),
                    AssertionsByType = assertions.GroupBy(a => a.AssertionType).ToDictionary(g => g.Key, g => g.Count()),
                    RecentAssertions = assertions.OrderByDescending(a => a.CreatedAt).Take(10).Select(a => new RecentAssertionSummary { AssertionId = a.AssertionId, EventId = a.EventId, Amount = a.Amount, Currency = a.Currency, AssertionType = a.AssertionType, IsWithdrawalReady = a.IsWithdrawalReady, CreatedAt = a.CreatedAt }).ToList()
                };
            }
            catch (Exception ex) { return new AssertionSummary { Error = ex.Message }; }
        }

        public async Task<SettlementAssertionResult> AssertSettlementFinalityAsync(string eventId, CancellationToken ct = default)
        {
            var operationId = $"USA-FINALITY-{DateTime.UtcNow:yyyyMMddHHmmss}";
            try
            {
                var settlementEvent = await _dbContext.SettlementAuthorityEvents.FirstOrDefaultAsync(e => e.EventId == eventId, ct);
                if (settlementEvent == null) return new SettlementAssertionResult { OperationId = operationId, Success = false, Error = $"Event not found: {eventId}" };

                return await GenerateSettlementAssertionAsync(new SettlementAssertionRequest
                {
                    EventId = eventId,
                    UETR = settlementEvent.UETR,
                    Amount = settlementEvent.Amount,
                    Currency = settlementEvent.Currency,
                    BankName = settlementEvent.SourceBank,
                    AssertionType = "FINALITY"
                }, ct);
            }
            catch (Exception ex) { return new SettlementAssertionResult { OperationId = operationId, Success = false, Error = ex.Message }; }
        }

        public async Task<List<SettlementAuthorityPostingAssertionEntity>> GetAssertionsAsync(string? eventId, CancellationToken ct = default)
        {
            var query = _dbContext.SettlementAuthorityPostingAssertions.AsQueryable();
            if (!string.IsNullOrEmpty(eventId))
                query = query.Where(a => a.EventId == eventId);
            return await query.OrderByDescending(a => a.CreatedAt).ToListAsync(ct);
        }

        public async Task<SettlementAssertionSummary> GetSettlementAssertionSummaryAsync(CancellationToken ct = default)
        {
            try
            {
                var assertions = await _dbContext.SettlementAuthorityPostingAssertions.ToListAsync(ct);
                return new SettlementAssertionSummary
                {
                    GeneratedAt = DateTime.UtcNow,
                    TotalAssertions = assertions.Count,
                    WithdrawalReadyCount = assertions.Count(a => a.IsWithdrawalReady),
                    PendingCount = assertions.Count(a => !a.IsWithdrawalReady),
                    SlaBreachedCount = assertions.Count(a => a.SlaBreached),
                    TotalAssertedAmount = assertions.Sum(a => a.Amount),
                    WithdrawalReadyAmount = assertions.Where(a => a.IsWithdrawalReady).Sum(a => a.Amount),
                    Currency = "ZAR",
                    AssertionsByType = assertions.GroupBy(a => a.AssertionType).Select(g => new AssertionSummaryItem { Category = g.Key, Count = g.Count(), TotalAmount = g.Sum(a => a.Amount) }).ToList(),
                    AssertionsByBank = new List<AssertionSummaryItem>()
                };
            }
            catch (Exception ex) { return new SettlementAssertionSummary { Error = ex.Message }; }
        }

        public async Task<WithdrawalReadyResult> GenerateWithdrawalReadyConfirmationAsync(Guid eventId, CancellationToken ct = default)
        {
            return await GenerateWithdrawalReadyConfirmationAsync(eventId.ToString(), ct);
        }

        public async Task<TreasuryBookingResult> GenerateTreasuryBookingInstructionAsync(Guid eventId, CancellationToken ct = default)
        {
            return await GenerateTreasuryBookingInstructionAsync(eventId.ToString(), ct);
        }

        public async Task<SettlementAssertionResult> AssertSettlementFinalityAsync(Guid eventId, CancellationToken ct = default)
        {
            return await AssertSettlementFinalityAsync(eventId.ToString(), ct);
        }

        private string ComputeAssertionHash(SettlementAuthorityPostingAssertionEntity assertion) { var content = $"{assertion.AssertionId}|{assertion.EventId}|{assertion.Amount}|{assertion.Currency}|{assertion.AssertedAt:O}"; using var sha256 = SHA256.Create(); return Convert.ToHexString(sha256.ComputeHash(Encoding.UTF8.GetBytes(content))); }
        private async Task<string> GenerateLickSignatureAsync(SettlementAuthorityPostingAssertionEntity assertion, CancellationToken ct) { var content = $"USA|{assertion.AssertionId}|{assertion.EventId}|{assertion.Amount}|{DateTime.UtcNow:O}"; using var sha256 = SHA256.Create(); return await Task.FromResult($"LICK-USA-{Convert.ToHexString(sha256.ComputeHash(Encoding.UTF8.GetBytes(content)))[..32]}"); }
    }

    public class SettlementAssertionRequest { public string EventId { get; set; } = string.Empty; public string? UETR { get; set; } public decimal Amount { get; set; } public string? Currency { get; set; } public string? BankName { get; set; } public string? BankBIC { get; set; } public string? AssertionType { get; set; } public string? BeneficiaryLedger { get; set; } public string? TreasuryLedger { get; set; } public string? BankAckId { get; set; } public DateTime? BankAckTimestamp { get; set; } public string? Jurisdiction { get; set; } }
    public class SettlementAssertionResult { public string? OperationId { get; set; } public string? AssertionId { get; set; } public bool Success { get; set; } public string? AssertionType { get; set; } public string? AssertionStatus { get; set; } public decimal Amount { get; set; } public string? Currency { get; set; } public bool IsWithdrawalReady { get; set; } public string? SettlementCertificateJson { get; set; } public string? AssertionHash { get; set; } public string? LickSignature { get; set; } public string? Error { get; set; } }
    public class WithdrawalReadyResult { public string? OperationId { get; set; } public string? AssertionId { get; set; } public bool Success { get; set; } public bool IsWithdrawalReady { get; set; } public DateTime? WithdrawalReadyAt { get; set; } public string? ConfirmationJson { get; set; } public string? Error { get; set; } }
    public class TreasuryBookingResult { public string? OperationId { get; set; } public string? AssertionId { get; set; } public bool Success { get; set; } public string? InstructionJson { get; set; } public string? Error { get; set; } }
    public class AssertionSummary { public DateTime GeneratedAt { get; set; } public int TotalAssertions { get; set; } public int WithdrawalReadyCount { get; set; } public int SlaBreachedCount { get; set; } public decimal TotalAmountAsserted { get; set; } public Dictionary<string, int> AssertionsByType { get; set; } = new(); public List<RecentAssertionSummary> RecentAssertions { get; set; } = new(); public string? Error { get; set; } }
    public class RecentAssertionSummary { public string AssertionId { get; set; } = string.Empty; public string EventId { get; set; } = string.Empty; public decimal Amount { get; set; } public string? Currency { get; set; } public string? AssertionType { get; set; } public bool IsWithdrawalReady { get; set; } public DateTime CreatedAt { get; set; } }
}
