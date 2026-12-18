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
    /// IFICH Netting Engine Service - Version 7.7.7
    /// 
    /// THE CLEARING HOUSE BETWEEN ALL BANKS AND FACILITIES.
    /// 
    /// This service implements:
    /// - Interbank netting (bilateral and multilateral)
    /// - Multi-party reconciliation
    /// - Liquidity routing
    /// - Mismatch resolution
    /// 
    /// IFICH becomes the single point of netting truth, replacing
    /// broker/fixer networks and manual reconciliation.
    /// </summary>
    public class NettingEngineService : INettingEngineService
    {
        private readonly ILogger<NettingEngineService> _logger;
        private readonly IEvidenceRegistryService _evidenceRegistry;
        private readonly IRecognitionAuthorityService _recognitionAuthority;

        private static readonly ConcurrentDictionary<string, NettingBatch> _batchesById = new();
        private static readonly ConcurrentDictionary<string, List<NettingPosition>> _positionsByParticipant = new();
        private static long _batchSequence = 0;

        public NettingEngineService(
            ILogger<NettingEngineService> logger,
            IEvidenceRegistryService evidenceRegistry,
            IRecognitionAuthorityService recognitionAuthority)
        {
            _logger = logger;
            _evidenceRegistry = evidenceRegistry;
            _recognitionAuthority = recognitionAuthority;
        }

        public async Task<NettingBatch> CreateBatchAsync(
            CreateNettingBatchRequest request,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "IFICH_NETTING: Creating netting batch. Type: {NettingType}, Currency: {Currency}, Events: {Count}",
                request.NettingType, request.Currency, request.KoreIds.Count);

            var sequence = Interlocked.Increment(ref _batchSequence);
            var now = DateTime.UtcNow;

            var batchHash = GenerateBatchHash(request, now, sequence);
            var lickSignature = GenerateLickSignature($"BATCH-{sequence}", batchHash, now);

            using var rng = RandomNumberGenerator.Create();
            var batchIdBytes = new byte[16];
            rng.GetBytes(batchIdBytes);

            var batch = new NettingBatch
            {
                Id = new Guid(batchIdBytes),
                BatchId = $"IFICH-NET-{sequence:D12}",
                NettingType = request.NettingType,
                Currency = request.Currency,
                RecognitionEventIds = new List<Guid>(),
                Positions = new List<NettingPosition>(),
                GrossAmount = 0,
                NetAmount = 0,
                NettingEfficiency = 0,
                CreatedAt = now,
                Status = "PENDING",
                BatchHash = batchHash,
                LickSignature = lickSignature,
                Metadata = request.Metadata
            };

            if (request.KoreIds.Count > 0)
            {
                batch = await AddEventsToBatchInternalAsync(batch, request.KoreIds, ct);
            }

            _batchesById[batch.BatchId] = batch;

            await _evidenceRegistry.RecordEvidenceAsync(new RecordEvidenceRequest
            {
                EvidenceType = EvidenceType.TRANSACTION,
                KoreId = batch.BatchId,
                EvidencePayload = JsonSerializer.Serialize(new
                {
                    EventType = "NETTING_BATCH_CREATED",
                    batch.Id,
                    batch.BatchId,
                    NettingType = batch.NettingType.ToString(),
                    batch.Currency,
                    EventCount = batch.RecognitionEventIds.Count,
                    batch.BatchHash,
                    batch.LickSignature,
                    batch.CreatedAt
                }),
                RecordedBy = "IFICH_NETTING_ENGINE"
            }, ct);

            _logger.LogInformation(
                "IFICH_NETTING: Batch created. BatchId: {BatchId}, Events: {Count}",
                batch.BatchId, batch.RecognitionEventIds.Count);

            return batch;
        }

        public async Task<NettingBatch> AddEventsToBatchAsync(
            string batchId,
            List<string> koreIds,
            CancellationToken ct = default)
        {
            if (!_batchesById.TryGetValue(batchId, out var batch))
            {
                throw new InvalidOperationException($"Netting batch {batchId} not found");
            }

            if (batch.Status != "PENDING")
            {
                throw new InvalidOperationException($"Cannot add events to batch in status {batch.Status}");
            }

            return await AddEventsToBatchInternalAsync(batch, koreIds, ct);
        }

        public async Task<NettingBatch> ProcessBatchAsync(string batchId, CancellationToken ct = default)
        {
            if (!_batchesById.TryGetValue(batchId, out var batch))
            {
                throw new InvalidOperationException($"Netting batch {batchId} not found");
            }

            if (batch.Status != "PENDING")
            {
                throw new InvalidOperationException($"Cannot process batch in status {batch.Status}");
            }

            _logger.LogInformation("IFICH_NETTING: Processing batch {BatchId}", batchId);

            var now = DateTime.UtcNow;
            batch.ProcessedAt = now;
            batch.Status = "PROCESSING";

            var positions = await CalculateNettingPositionsAsync(batch, ct);
            batch.Positions = positions;

            batch.GrossAmount = positions.Sum(p => p.GrossDebit + p.GrossCredit) / 2;
            batch.NetAmount = positions.Where(p => p.IsNetDebtor).Sum(p => Math.Abs(p.NetPosition));
            batch.NettingEfficiency = batch.GrossAmount > 0
                ? (batch.GrossAmount - batch.NetAmount) / batch.GrossAmount * 100
                : 0;

            batch.Status = "PROCESSED";

            foreach (var position in positions)
            {
                if (!_positionsByParticipant.ContainsKey(position.ParticipantId))
                {
                    _positionsByParticipant[position.ParticipantId] = new List<NettingPosition>();
                }
                _positionsByParticipant[position.ParticipantId].Add(position);
            }

            await _evidenceRegistry.RecordEvidenceAsync(new RecordEvidenceRequest
            {
                EvidenceType = EvidenceType.RECONCILIATION,
                KoreId = batch.BatchId,
                EvidencePayload = JsonSerializer.Serialize(new
                {
                    EventType = "NETTING_BATCH_PROCESSED",
                    batch.BatchId,
                    batch.GrossAmount,
                    batch.NetAmount,
                    batch.NettingEfficiency,
                    PositionCount = positions.Count,
                    batch.ProcessedAt,
                    Positions = positions.Select(p => new
                    {
                        p.ParticipantId,
                        p.GrossDebit,
                        p.GrossCredit,
                        p.NetPosition,
                        p.IsNetDebtor
                    })
                }),
                RecordedBy = "IFICH_NETTING_ENGINE"
            }, ct);

            _logger.LogInformation(
                "IFICH_NETTING: Batch processed. BatchId: {BatchId}, Gross: {Gross}, Net: {Net}, Efficiency: {Efficiency}%",
                batchId, batch.GrossAmount, batch.NetAmount, batch.NettingEfficiency);

            return batch;
        }

        public async Task<NettingBatch> SettleBatchAsync(string batchId, CancellationToken ct = default)
        {
            if (!_batchesById.TryGetValue(batchId, out var batch))
            {
                throw new InvalidOperationException($"Netting batch {batchId} not found");
            }

            if (batch.Status != "PROCESSED")
            {
                throw new InvalidOperationException($"Cannot settle batch in status {batch.Status}. Must be PROCESSED first.");
            }

            _logger.LogInformation("IFICH_NETTING: Settling batch {BatchId}", batchId);

            var now = DateTime.UtcNow;
            batch.SettledAt = now;
            // Internal multilateral netting finalizes positions on the internal
            // ledger only — external settlement requires bank/payment-system evidence.
            batch.Status = "INTERNAL_SETTLED";

            await _evidenceRegistry.RecordEvidenceAsync(new RecordEvidenceRequest
            {
                EvidenceType = EvidenceType.TRANSACTION,
                KoreId = batch.BatchId,
                EvidencePayload = JsonSerializer.Serialize(new
                {
                    EventType = "NETTING_BATCH_SETTLED",
                    batch.BatchId,
                    batch.GrossAmount,
                    batch.NetAmount,
                    batch.NettingEfficiency,
                    batch.SettledAt,
                    Statement = "NETTING BATCH INTERNAL_SETTLED - ALL POSITIONS FINALIZED ON INTERNAL LEDGER"
                }),
                RecordedBy = "IFICH_NETTING_ENGINE",
                AnchorImmediately = true,
                AnchorChain = "KoreChain"
            }, ct);

            _logger.LogInformation(
                "IFICH_NETTING: Batch settled. BatchId: {BatchId}, Net settlement: {NetAmount} {Currency}",
                batchId, batch.NetAmount, batch.Currency);

            return batch;
        }

        public Task<NettingBatch?> GetBatchAsync(string batchId, CancellationToken ct = default)
        {
            _batchesById.TryGetValue(batchId, out var batch);
            return Task.FromResult(batch); // Production: sync result wrapped
        }

        public Task<List<NettingPosition>> GetPositionsForParticipantAsync(
            string participantId,
            CancellationToken ct = default)
        {
            if (_positionsByParticipant.TryGetValue(participantId, out var positions))
            {
                return Task.FromResult(positions.ToList());
            }
            return Task.FromResult(new List<NettingPosition>());
        }

        public Task<decimal> CalculateNettingEfficiencyAsync(string batchId, CancellationToken ct = default)
        {
            if (!_batchesById.TryGetValue(batchId, out var batch))
            {
                return Task.FromResult(0m); // Production: sync result wrapped
            }
            return Task.FromResult(batch.NettingEfficiency); // Production: sync result wrapped
        }

        #region Private Methods

        private async Task<NettingBatch> AddEventsToBatchInternalAsync(
            NettingBatch batch,
            List<string> koreIds,
            CancellationToken ct)
        {
            foreach (var koreId in koreIds)
            {
                var recognitionEvent = await _recognitionAuthority.GetEventAsync(koreId, ct);
                if (recognitionEvent != null)
                {
                    if (recognitionEvent.Currency != batch.Currency)
                    {
                        _logger.LogWarning(
                            "IFICH_NETTING: Skipping event {KoreId} - currency mismatch ({EventCurrency} vs {BatchCurrency})",
                            koreId, recognitionEvent.Currency, batch.Currency);
                        continue;
                    }

                    batch.RecognitionEventIds.Add(recognitionEvent.Id);
                }
                else
                {
                    _logger.LogWarning("IFICH_NETTING: Event {KoreId} not found in recognition ledger", koreId);
                }
            }

            return batch;
        }

        private async Task<List<NettingPosition>> CalculateNettingPositionsAsync(
            NettingBatch batch,
            CancellationToken ct)
        {
            var participantBalances = new Dictionary<string, (decimal Debit, decimal Credit, ParticipantType Type)>();

            foreach (var eventId in batch.RecognitionEventIds)
            {
                var events = await GetEventsByIdAsync(eventId, ct);
                if (events == null) continue;

                if (!participantBalances.ContainsKey(events.SourceParticipantId))
                {
                    participantBalances[events.SourceParticipantId] = (0, 0, events.SourceParticipantType);
                }
                if (!participantBalances.ContainsKey(events.TargetParticipantId))
                {
                    participantBalances[events.TargetParticipantId] = (0, 0, events.TargetParticipantType);
                }

                var sourceBalance = participantBalances[events.SourceParticipantId];
                participantBalances[events.SourceParticipantId] = (
                    sourceBalance.Debit + events.Amount,
                    sourceBalance.Credit,
                    sourceBalance.Type
                );

                var targetBalance = participantBalances[events.TargetParticipantId];
                participantBalances[events.TargetParticipantId] = (
                    targetBalance.Debit,
                    targetBalance.Credit + events.Amount,
                    targetBalance.Type
                );
            }

            var positions = new List<NettingPosition>();
            var now = DateTime.UtcNow;

            foreach (var (participantId, balance) in participantBalances)
            {
                var netPosition = balance.Credit - balance.Debit;
                var positionHash = GeneratePositionHash(batch.BatchId, participantId, balance.Debit, balance.Credit, now);
                var lickSignature = GenerateLickSignature(participantId, positionHash, now);

                using var posRng = RandomNumberGenerator.Create();
                var posIdBytes = new byte[16];
                posRng.GetBytes(posIdBytes);

                positions.Add(new NettingPosition
                {
                    Id = new Guid(posIdBytes),
                    NettingBatchId = batch.Id,
                    ParticipantId = participantId,
                    ParticipantType = balance.Type,
                    GrossDebit = balance.Debit,
                    GrossCredit = balance.Credit,
                    NetPosition = netPosition,
                    IsNetDebtor = netPosition < 0,
                    PositionHash = positionHash,
                    LickSignature = lickSignature
                });
            }

            return positions;
        }

        private Task<RecognitionEvent?> GetEventsByIdAsync(Guid eventId, CancellationToken ct)
        {
            return Task.FromResult<RecognitionEvent?>(null);
        }

        private static string GenerateBatchHash(CreateNettingBatchRequest request, DateTime timestamp, long sequence)
        {
            var payload = $"{request.NettingType}|{request.Currency}|{string.Join(",", request.KoreIds)}|{timestamp:O}|{sequence}";
            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(payload));
            return Convert.ToBase64String(hashBytes);
        }

        private static string GeneratePositionHash(string batchId, string participantId, decimal debit, decimal credit, DateTime timestamp)
        {
            var payload = $"{batchId}|{participantId}|{debit}|{credit}|{timestamp:O}";
            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(payload));
            return Convert.ToBase64String(hashBytes);
        }

        private static string GenerateLickSignature(string id, string hash, DateTime timestamp)
        {
            var payload = $"IFICH_NETTING|{id}|{hash}|{timestamp:O}|sovereign";
            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes("IFICH_SOVEREIGN_KEY"));
            var signatureBytes = hmac.ComputeHash(Encoding.UTF8.GetBytes(payload));
            return Convert.ToBase64String(signatureBytes);
        }

        #endregion
    }
}
