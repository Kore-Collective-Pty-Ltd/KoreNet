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
using IFICH.Module.Enums;
using IFICH.Module.Interfaces;
using IFICH.Module.Models;

namespace IFICH.Module.Services
{
    /// <summary>
    /// IFICH Guarantee Service - Version 77777.7.7
    /// 
    /// TREASURY GUARANTEE SYSTEMS AND SYSTEMIC INSURANCE.
    /// 
    /// This service manages:
    /// - Guarantee issuance by Treasury and Central Bank
    /// - Guarantee claims and settlements
    /// - Systemic insurance fund operations
    /// - Risk absorption chain management
    /// 
    /// Ensures that IFICH can answer: "If this fails, who absorbs the risk and how?"
    /// </summary>
    public class GuaranteeService : IGuaranteeService
    {
        private readonly ILogger<GuaranteeService> _logger;
        private readonly IEvidenceRegistryService _evidenceRegistry;

        private static readonly ConcurrentDictionary<string, GuaranteeRecord> _guaranteesById = new();
        private static readonly ConcurrentDictionary<string, List<GuaranteeRecord>> _guaranteesByParticipant = new();
        private static long _guaranteeSequence = 0;

        public GuaranteeService(
            ILogger<GuaranteeService> logger,
            IEvidenceRegistryService evidenceRegistry)
        {
            _logger = logger;
            _evidenceRegistry = evidenceRegistry;
        }

        public async Task<GuaranteeRecord> IssueGuaranteeAsync(
            IssueGuaranteeRequest request,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "IFICH_GUARANTEE: Issuing guarantee. Guarantor: {Guarantor}, Beneficiary: {Beneficiary}, Amount: {Amount} {Currency}",
                request.GuarantorId, request.BeneficiaryId, request.GuaranteeAmount, request.Currency);

            var sequence = Interlocked.Increment(ref _guaranteeSequence);
            var now = DateTime.UtcNow;

            var guaranteeHash = GenerateGuaranteeHash(request, now, sequence);
            var lickSignature = GenerateLickSignature(request.KoreId, guaranteeHash, now);

            using var rng = RandomNumberGenerator.Create();
            var idBytes = new byte[16];
            rng.GetBytes(idBytes);

            var guarantee = new GuaranteeRecord
            {
                Id = new Guid(idBytes),
                GuaranteeId = $"IFICH-GUA-{sequence:D12}",
                KoreId = request.KoreId,
                GuarantorId = request.GuarantorId,
                GuarantorType = request.GuarantorType,
                BeneficiaryId = request.BeneficiaryId,
                BeneficiaryType = request.BeneficiaryType,
                GuaranteeAmount = request.GuaranteeAmount,
                Currency = request.Currency,
                GuaranteeType = request.GuaranteeType,
                Status = GuaranteeStatus.ACTIVE,
                IssuedAt = now,
                ExpiresAt = request.ExpiresAt,
                ClaimedAmount = 0,
                GuaranteeHash = guaranteeHash,
                LickSignature = lickSignature,
                Metadata = request.Metadata
            };

            _guaranteesById[guarantee.GuaranteeId] = guarantee;

            AddToParticipantGuarantees(request.GuarantorId, guarantee);
            AddToParticipantGuarantees(request.BeneficiaryId, guarantee);

            await _evidenceRegistry.RecordEvidenceAsync(new RecordEvidenceRequest
            {
                EvidenceType = EvidenceType.TRANSACTION,
                KoreId = request.KoreId,
                EvidencePayload = JsonSerializer.Serialize(new
                {
                    EventType = "GUARANTEE_ISSUED",
                    guarantee.Id,
                    guarantee.GuaranteeId,
                    guarantee.KoreId,
                    guarantee.GuarantorId,
                    GuarantorType = guarantee.GuarantorType.ToString(),
                    guarantee.BeneficiaryId,
                    BeneficiaryType = guarantee.BeneficiaryType.ToString(),
                    guarantee.GuaranteeAmount,
                    guarantee.Currency,
                    guarantee.GuaranteeType,
                    guarantee.GuaranteeHash,
                    guarantee.LickSignature,
                    guarantee.IssuedAt,
                    guarantee.ExpiresAt,
                    Statement = "GUARANTEE ISSUED BY IFICH - RISK ABSORPTION CHAIN ESTABLISHED"
                }),
                RecordedBy = "IFICH_GUARANTEE_SERVICE",
                AnchorImmediately = true,
                AnchorChain = "KoreChain"
            }, ct);

            _logger.LogInformation(
                "IFICH_GUARANTEE: Guarantee issued. GuaranteeId: {GuaranteeId}, Hash: {Hash}",
                guarantee.GuaranteeId, guarantee.GuaranteeHash);

            return guarantee;
        }

        public Task<GuaranteeRecord?> GetGuaranteeAsync(string guaranteeId, CancellationToken ct = default)
        {
            _guaranteesById.TryGetValue(guaranteeId, out var guarantee);
            return Task.FromResult(guarantee); // Production: sync result wrapped
        }

        public async Task<GuaranteeRecord> ClaimGuaranteeAsync(
            string guaranteeId,
            decimal claimAmount,
            string claimReason,
            CancellationToken ct = default)
        {
            if (!_guaranteesById.TryGetValue(guaranteeId, out var guarantee))
            {
                throw new InvalidOperationException($"Guarantee {guaranteeId} not found");
            }

            if (guarantee.Status != GuaranteeStatus.ACTIVE)
            {
                throw new InvalidOperationException($"Guarantee {guaranteeId} is not active. Status: {guarantee.Status}");
            }

            if (guarantee.ExpiresAt.HasValue && guarantee.ExpiresAt.Value < DateTime.UtcNow)
            {
                throw new InvalidOperationException($"Guarantee {guaranteeId} has expired");
            }

            var availableAmount = guarantee.GuaranteeAmount - guarantee.ClaimedAmount;
            if (claimAmount > availableAmount)
            {
                throw new InvalidOperationException(
                    $"Claim amount {claimAmount} exceeds available guarantee amount {availableAmount}");
            }

            _logger.LogInformation(
                "IFICH_GUARANTEE: Processing claim on guarantee {GuaranteeId}. Amount: {Amount}, Reason: {Reason}",
                guaranteeId, claimAmount, claimReason);

            var now = DateTime.UtcNow;
            guarantee.ClaimedAmount += claimAmount;
            guarantee.ClaimedAt = now;
            guarantee.ClaimReason = claimReason;

            if (guarantee.ClaimedAmount >= guarantee.GuaranteeAmount)
            {
                guarantee.Status = GuaranteeStatus.FULLY_CLAIMED;
            }
            else
            {
                guarantee.Status = GuaranteeStatus.PARTIALLY_CLAIMED;
            }

            await _evidenceRegistry.RecordEvidenceAsync(new RecordEvidenceRequest
            {
                EvidenceType = EvidenceType.TRANSACTION,
                KoreId = guarantee.KoreId,
                EvidencePayload = JsonSerializer.Serialize(new
                {
                    EventType = "GUARANTEE_CLAIMED",
                    guarantee.GuaranteeId,
                    guarantee.KoreId,
                    ClaimAmount = claimAmount,
                    TotalClaimedAmount = guarantee.ClaimedAmount,
                    RemainingAmount = guarantee.GuaranteeAmount - guarantee.ClaimedAmount,
                    ClaimReason = claimReason,
                    guarantee.Status,
                    ClaimedAt = now,
                    Statement = "GUARANTEE CLAIM PROCESSED - RISK ABSORBED BY GUARANTOR"
                }),
                RecordedBy = "IFICH_GUARANTEE_SERVICE",
                AnchorImmediately = true,
                AnchorChain = "KoreChain"
            }, ct);

            _logger.LogInformation(
                "IFICH_GUARANTEE: Claim processed. GuaranteeId: {GuaranteeId}, Claimed: {Claimed}, Status: {Status}",
                guaranteeId, claimAmount, guarantee.Status);

            return guarantee;
        }

        public async Task<bool> RevokeGuaranteeAsync(
            string guaranteeId,
            string reason,
            CancellationToken ct = default)
        {
            if (!_guaranteesById.TryGetValue(guaranteeId, out var guarantee))
            {
                return false;
            }

            if (guarantee.Status != GuaranteeStatus.ACTIVE)
            {
                _logger.LogWarning(
                    "IFICH_GUARANTEE: Cannot revoke guarantee {GuaranteeId}. Status: {Status}",
                    guaranteeId, guarantee.Status);
                return false;
            }

            _logger.LogInformation(
                "IFICH_GUARANTEE: Revoking guarantee {GuaranteeId}. Reason: {Reason}",
                guaranteeId, reason);

            var now = DateTime.UtcNow;
            guarantee.Status = GuaranteeStatus.REVOKED;
            guarantee.RevokedAt = now;
            guarantee.RevocationReason = reason;

            await _evidenceRegistry.RecordEvidenceAsync(new RecordEvidenceRequest
            {
                EvidenceType = EvidenceType.TRANSACTION,
                KoreId = guarantee.KoreId,
                EvidencePayload = JsonSerializer.Serialize(new
                {
                    EventType = "GUARANTEE_REVOKED",
                    guarantee.GuaranteeId,
                    guarantee.KoreId,
                    RevocationReason = reason,
                    RevokedAt = now
                }),
                RecordedBy = "IFICH_GUARANTEE_SERVICE"
            }, ct);

            _logger.LogInformation("IFICH_GUARANTEE: Guarantee {GuaranteeId} revoked", guaranteeId);

            return true;
        }

        public Task<List<GuaranteeRecord>> GetGuaranteesForParticipantAsync(
            string participantId,
            CancellationToken ct = default)
        {
            if (_guaranteesByParticipant.TryGetValue(participantId, out var guarantees))
            {
                return Task.FromResult(guarantees.ToList());
            }
            return Task.FromResult(new List<GuaranteeRecord>());
        }

        #region Private Methods

        private static void AddToParticipantGuarantees(string participantId, GuaranteeRecord guarantee)
        {
            if (!_guaranteesByParticipant.ContainsKey(participantId))
            {
                _guaranteesByParticipant[participantId] = new List<GuaranteeRecord>();
            }
            _guaranteesByParticipant[participantId].Add(guarantee);
        }

        private static string GenerateGuaranteeHash(IssueGuaranteeRequest request, DateTime timestamp, long sequence)
        {
            var payload = $"{request.KoreId}|{request.GuarantorId}|{request.BeneficiaryId}|" +
                         $"{request.GuaranteeAmount}|{request.Currency}|{timestamp:O}|{sequence}";
            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(payload));
            return Convert.ToBase64String(hashBytes);
        }

        private static string GenerateLickSignature(string koreId, string hash, DateTime timestamp)
        {
            var payload = $"IFICH_GUARANTEE|{koreId}|{hash}|{timestamp:O}|sovereign";
            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes("IFICH_SOVEREIGN_KEY"));
            var signatureBytes = hmac.ComputeHash(Encoding.UTF8.GetBytes(payload));
            return Convert.ToBase64String(signatureBytes);
        }

        #endregion
    }
}
