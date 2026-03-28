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
    /// IFICH Settlement Finality Service - Version 77777.7.7
    /// 
    /// THE SETTLEMENT FINALITY REGISTRY.
    /// 
    /// This service manages the irrevocable settlement finality records.
    /// Once a settlement is finalized, it cannot be reversed except through
    /// a new compensating transaction.
    /// 
    /// Settlement finality is the legal moment when:
    /// - The debtor's obligation is discharged
    /// - The creditor's claim is satisfied
    /// - The transaction becomes irrevocable
    /// </summary>
    public class SettlementFinalityService : ISettlementFinalityService
    {
        private readonly ILogger<SettlementFinalityService> _logger;
        private readonly IEvidenceRegistryService _evidenceRegistry;

        private static readonly ConcurrentDictionary<string, SettlementFinalityRecord> _recordsById = new();
        private static readonly ConcurrentDictionary<string, SettlementFinalityRecord> _recordsByKoreId = new();
        private static readonly ConcurrentDictionary<string, List<SettlementFinalityRecord>> _recordsByParticipant = new();
        private static long _finalitySequence = 0;

        public SettlementFinalityService(
            ILogger<SettlementFinalityService> logger,
            IEvidenceRegistryService evidenceRegistry)
        {
            _logger = logger;
            _evidenceRegistry = evidenceRegistry;
        }

        public async Task<SettlementFinalityRecord> RecordFinalityAsync(
            RecordFinalityRequest request,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "IFICH_FINALITY: Recording settlement finality for KoreId {KoreId}, Amount {Amount} {Currency}",
                request.KoreId, request.Amount, request.Currency);

            var sequence = Interlocked.Increment(ref _finalitySequence);
            var now = DateTime.UtcNow;

            var finalityHash = GenerateFinalityHash(request, now, sequence);
            var lickSignature = GenerateLickSignature(request.KoreId, finalityHash, now);

            using var rng = RandomNumberGenerator.Create();
            var idBytes = new byte[16];
            rng.GetBytes(idBytes);
            var recordId = new Guid(idBytes);

            var record = new SettlementFinalityRecord
            {
                Id = recordId,
                FinalityId = $"IFICH-FIN-{sequence:D12}",
                KoreId = request.KoreId,
                Uetr = request.Uetr,
                RecognitionEventId = request.RecognitionEventId,
                Amount = request.Amount,
                Currency = request.Currency,
                DebtorParticipantId = request.DebtorParticipantId,
                CreditorParticipantId = request.CreditorParticipantId,
                FinalizedAt = now,
                FinalityHash = finalityHash,
                LickSignature = lickSignature,
                IsIrrevocable = true,
                NettingBatchId = request.NettingBatchId,
                Metadata = request.Metadata
            };

            _recordsById[record.FinalityId] = record;
            _recordsByKoreId[request.KoreId] = record;

            AddToParticipantRecords(request.DebtorParticipantId, record);
            AddToParticipantRecords(request.CreditorParticipantId, record);

            var evidenceEntry = await _evidenceRegistry.RecordEvidenceAsync(new RecordEvidenceRequest
            {
                EvidenceType = EvidenceType.TRANSACTION,
                KoreId = request.KoreId,
                EvidencePayload = JsonSerializer.Serialize(new
                {
                    EventType = "SETTLEMENT_FINALITY_RECORDED",
                    record.Id,
                    record.FinalityId,
                    record.KoreId,
                    record.Uetr,
                    record.Amount,
                    record.Currency,
                    record.DebtorParticipantId,
                    record.CreditorParticipantId,
                    record.FinalityHash,
                    record.LickSignature,
                    record.IsIrrevocable,
                    record.FinalizedAt,
                    Statement = "SETTLEMENT FINALITY ACHIEVED - TRANSACTION IS NOW IRREVOCABLE"
                }),
                RecordedBy = "IFICH_SETTLEMENT_FINALITY",
                AnchorImmediately = true,
                AnchorChain = "KoreChain"
            }, ct);

            record.EvidenceRegistryId = evidenceEntry.EntryId;

            _logger.LogInformation(
                "IFICH_FINALITY: Settlement finality recorded. FinalityId: {FinalityId}, Hash: {Hash}, Evidence: {EvidenceId}",
                record.FinalityId, record.FinalityHash, evidenceEntry.EntryId);

            return record;
        }

        public Task<SettlementFinalityRecord?> GetFinalityRecordAsync(string finalityId, CancellationToken ct = default)
        {
            _recordsById.TryGetValue(finalityId, out var record);
            return Task.FromResult(record); // Production: sync result wrapped
        }

        public Task<SettlementFinalityRecord?> GetFinalityRecordByKoreIdAsync(string koreId, CancellationToken ct = default)
        {
            _recordsByKoreId.TryGetValue(koreId, out var record);
            return Task.FromResult(record); // Production: sync result wrapped
        }

        public async Task<bool> VerifyFinalityAsync(string finalityId, CancellationToken ct = default)
        {
            if (!_recordsById.TryGetValue(finalityId, out var record))
            {
                _logger.LogWarning("IFICH_FINALITY: Finality record {FinalityId} not found", finalityId);
                return false;
            }

            var recalculatedHash = GenerateFinalityHash(new RecordFinalityRequest
            {
                KoreId = record.KoreId,
                Uetr = record.Uetr,
                RecognitionEventId = record.RecognitionEventId,
                Amount = record.Amount,
                Currency = record.Currency,
                DebtorParticipantId = record.DebtorParticipantId,
                CreditorParticipantId = record.CreditorParticipantId,
                NettingBatchId = record.NettingBatchId
            }, record.FinalizedAt, ExtractSequenceFromFinalityId(record.FinalityId));

            if (recalculatedHash != record.FinalityHash)
            {
                _logger.LogWarning(
                    "IFICH_FINALITY: Hash mismatch for {FinalityId}. Expected: {Expected}, Actual: {Actual}",
                    finalityId, record.FinalityHash, recalculatedHash);
                return false;
            }

            if (!string.IsNullOrEmpty(record.EvidenceRegistryId))
            {
                var evidenceValid = await _evidenceRegistry.VerifyEntryIntegrityAsync(record.EvidenceRegistryId, ct);
                if (!evidenceValid)
                {
                    _logger.LogWarning(
                        "IFICH_FINALITY: Evidence integrity verification failed for {FinalityId}",
                        finalityId);
                    return false;
                }
            }

            _logger.LogInformation("IFICH_FINALITY: Finality verification passed for {FinalityId}", finalityId);
            return true;
        }

        public Task<List<SettlementFinalityRecord>> GetFinalityRecordsForParticipantAsync(
            string participantId,
            DateTime? fromDate,
            DateTime? toDate,
            CancellationToken ct = default)
        {
            if (!_recordsByParticipant.TryGetValue(participantId, out var records))
            {
                return Task.FromResult(new List<SettlementFinalityRecord>());
            }

            var filtered = records.AsEnumerable();

            if (fromDate.HasValue)
            {
                filtered = filtered.Where(r => r.FinalizedAt >= fromDate.Value);
            }

            if (toDate.HasValue)
            {
                filtered = filtered.Where(r => r.FinalizedAt <= toDate.Value);
            }

            return Task.FromResult(filtered.OrderByDescending(r => r.FinalizedAt).ToList());
        }

        #region Private Methods

        private static void AddToParticipantRecords(string participantId, SettlementFinalityRecord record)
        {
            if (!_recordsByParticipant.ContainsKey(participantId))
            {
                _recordsByParticipant[participantId] = new List<SettlementFinalityRecord>();
            }
            _recordsByParticipant[participantId].Add(record);
        }

        private static string GenerateFinalityHash(RecordFinalityRequest request, DateTime timestamp, long sequence)
        {
            var payload = $"{request.KoreId}|{request.Uetr}|{request.Amount}|{request.Currency}|" +
                         $"{request.DebtorParticipantId}|{request.CreditorParticipantId}|" +
                         $"{request.NettingBatchId}|{timestamp:O}|{sequence}";

            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(payload));
            return Convert.ToBase64String(hashBytes);
        }

        private static string GenerateLickSignature(string koreId, string finalityHash, DateTime timestamp)
        {
            var payload = $"IFICH_FINALITY|{koreId}|{finalityHash}|{timestamp:O}|sovereign";
            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes("IFICH_SOVEREIGN_KEY"));
            var signatureBytes = hmac.ComputeHash(Encoding.UTF8.GetBytes(payload));
            return Convert.ToBase64String(signatureBytes);
        }

        private static long ExtractSequenceFromFinalityId(string finalityId)
        {
            var parts = finalityId.Split('-');
            if (parts.Length >= 3 && long.TryParse(parts[2], out var sequence))
            {
                return sequence;
            }
            return 0;
        }

        #endregion
    }
}
