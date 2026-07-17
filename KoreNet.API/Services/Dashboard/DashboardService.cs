using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Fabric.Data.Entities.Dashboard;
using Fabric.Data.Repositories.Dashboard;

namespace KoreNet.API.Services.Dashboard
{
    public class DashboardService : IDashboardService
    {
        private readonly ITransactionCaseRepository _transactionCaseRepository;
        private readonly IEscalationEventRepository _escalationEventRepository;
        private readonly ILogger<DashboardService> _logger;

        public DashboardService(
            ITransactionCaseRepository transactionCaseRepository,
            IEscalationEventRepository escalationEventRepository,
            ILogger<DashboardService> logger)
        {
            _transactionCaseRepository = transactionCaseRepository;
            _escalationEventRepository = escalationEventRepository;
            _logger = logger;
        }

        public async Task<TransactionCaseDto> CreateTransactionCaseAsync(CreateTransactionCaseRequest request)
        {
            _logger.LogInformation("Creating transaction case for KoreId: {KoreId}", request.KoreId);

            var entity = new TransactionCaseEntity
            {
                KoreId = request.KoreId,
                CorrelationId = request.CorrelationId,
                Uetr = request.Uetr,
                Bank = request.Bank,
                Channel = request.Channel,
                Amount = request.Amount,
                Currency = request.Currency,
                ValueDate = request.ValueDate,
                PostedAt = request.PostedAt,
                LedgerHash = request.LedgerHash,
                AckStatus = request.AckStatus ?? AckStatuses.ACK_MISSING,
                AckTypesSeen = request.AckTypesSeen ?? Array.Empty<string>(),
                Tier = request.Tier ?? 0,
                Materiality = request.Materiality ?? CalculateMateriality(request.Amount, request.Currency),
                RiskFlags = request.RiskFlags ?? Array.Empty<string>(),
                NextAction = request.NextAction ?? DetermineNextAction(0, AckStatuses.ACK_MISSING),
                Owner = request.Owner
            };

            var created = await _transactionCaseRepository.CreateAsync(entity);

            await CreateEscalationEventAsync(new CreateEscalationEventRequest
            {
                KoreId = created.KoreId,
                Tier = created.Tier,
                Action = EscalationActions.TIER_UPGRADE,
                Outcome = EscalationOutcomes.SUCCESS
            });

            _logger.LogInformation("Transaction case created successfully: {KoreId}", created.KoreId);
            return MapToDto(created);
        }

        public async Task<TransactionCaseDto?> GetTransactionCaseAsync(string koreId)
        {
            var entity = await _transactionCaseRepository.GetByKoreIdAsync(koreId);
            return entity != null ? MapToDto(entity) : null;
        }

        public async Task<TransactionCaseDto?> GetTransactionCaseByIdAsync(Guid id)
        {
            var entity = await _transactionCaseRepository.GetByIdAsync(id);
            return entity != null ? MapToDto(entity) : null;
        }

        public async Task<TransactionCaseDto> UpdateTransactionCaseAsync(string koreId, UpdateTransactionCaseRequest request)
        {
            var entity = await _transactionCaseRepository.GetByKoreIdAsync(koreId);
            if (entity == null)
                throw new InvalidOperationException($"Transaction case not found: {koreId}");

            var previousTier = entity.Tier;

            if (request.AckStatus != null)
                entity.AckStatus = request.AckStatus;
            if (request.AckTypesSeen != null)
                entity.AckTypesSeen = request.AckTypesSeen;
            if (request.Tier.HasValue)
            {
                if (request.Tier.Value != entity.Tier)
                {
                    entity.Tier = request.Tier.Value;
                    entity.TierEnteredAt = DateTime.UtcNow;
                }
            }
            if (request.SlaDeadlineAt.HasValue)
                entity.SlaDeadlineAt = request.SlaDeadlineAt;
            if (request.Materiality != null)
                entity.Materiality = request.Materiality;
            if (request.RiskFlags != null)
                entity.RiskFlags = request.RiskFlags;
            if (request.NextAction != null)
                entity.NextAction = request.NextAction;
            if (request.Owner != null)
                entity.Owner = request.Owner;
            if (request.LastContactAt.HasValue)
                entity.LastContactAt = request.LastContactAt;
            if (request.LastResponseClassification != null)
                entity.LastResponseClassification = request.LastResponseClassification;
            if (request.EvidencePackUris != null)
                entity.EvidencePackUris = request.EvidencePackUris;
            if (request.AuditHashManifestUri != null)
                entity.AuditHashManifestUri = request.AuditHashManifestUri;

            await _transactionCaseRepository.UpdateAsync(entity);

            if (request.Tier.HasValue && request.Tier.Value != previousTier)
            {
                await CreateEscalationEventAsync(new CreateEscalationEventRequest
                {
                    KoreId = entity.KoreId,
                    Tier = entity.Tier,
                    Action = EscalationActions.TIER_UPGRADE,
                    Outcome = EscalationOutcomes.SUCCESS
                });
            }

            _logger.LogInformation("Transaction case updated: {KoreId}", koreId);
            return MapToDto(entity);
        }

        public async Task DeleteTransactionCaseAsync(string koreId)
        {
            var entity = await _transactionCaseRepository.GetByKoreIdAsync(koreId);
            if (entity != null)
            {
                await _transactionCaseRepository.DeleteAsync(entity.Id);
                _logger.LogInformation("Transaction case deleted: {KoreId}", koreId);
            }
        }

        public async Task<bool> TransactionCaseExistsAsync(string koreId)
        {
            return await _transactionCaseRepository.ExistsAsync(koreId);
        }

        public async Task<PaginatedResponse<TransactionCaseDto>> GetTransactionCasesAsync(TransactionCaseQueryParams queryParams)
        {
            var (items, totalCount) = await _transactionCaseRepository.GetPagedAsync(queryParams);
            return new PaginatedResponse<TransactionCaseDto>
            {
                Items = items.Select(MapToDto).ToList(),
                TotalCount = totalCount,
                PageNumber = queryParams.PageNumber,
                PageSize = queryParams.PageSize
            };
        }

        public async Task<List<BoardViewDto>> GetBoardViewAsync()
        {
            return await _transactionCaseRepository.GetBoardViewAsync();
        }

        public async Task<List<RegulatorViewDto>> GetRegulatorViewAsync()
        {
            return await _transactionCaseRepository.GetRegulatorViewAsync();
        }

        public async Task<List<OpsCockpitViewDto>> GetOpsCockpitViewAsync()
        {
            return await _transactionCaseRepository.GetOpsCockpitViewAsync();
        }

        public async Task<DashboardSummaryDto> GetDashboardSummaryAsync()
        {
            return await _transactionCaseRepository.GetSummaryAsync();
        }

        public async Task<EscalationEventDto> CreateEscalationEventAsync(CreateEscalationEventRequest request)
        {
            _logger.LogInformation("Creating escalation event for KoreId: {KoreId}, Tier: {Tier}, Action: {Action}",
                request.KoreId, request.Tier, request.Action);

            var entity = new EscalationEventEntity
            {
                KoreId = request.KoreId,
                Tier = request.Tier,
                Action = request.Action,
                Outcome = request.Outcome,
                ArtifactUri = request.ArtifactUri,
                Hash = request.Hash
            };

            var created = await _escalationEventRepository.CreateAsync(entity);
            _logger.LogInformation("Escalation event created: {EventId}", created.EventId);
            return MapToEventDto(created);
        }

        public async Task<List<EscalationEventDto>> GetEscalationEventsForCaseAsync(string koreId)
        {
            var events = await _escalationEventRepository.GetByKoreIdAsync(koreId);
            return events.Select(MapToEventDto).ToList();
        }

        public async Task<EscalationEventDto?> GetEscalationEventAsync(string eventId)
        {
            var entity = await _escalationEventRepository.GetByEventIdAsync(eventId);
            return entity != null ? MapToEventDto(entity) : null;
        }

        public async Task<TransactionCaseDto> EscalateTierAsync(string koreId, string action, string outcome)
        {
            var entity = await _transactionCaseRepository.GetByKoreIdAsync(koreId);
            if (entity == null)
                throw new InvalidOperationException($"Transaction case not found: {koreId}");

            var previousTier = entity.Tier;
            entity.Tier = Math.Min(entity.Tier + 1, 5);
            entity.TierEnteredAt = DateTime.UtcNow;
            entity.NextAction = DetermineNextAction(entity.Tier, entity.AckStatus);
            entity.SlaDeadlineAt = CalculateSlaDeadline(entity.Tier);

            await _transactionCaseRepository.UpdateAsync(entity);

            await CreateEscalationEventAsync(new CreateEscalationEventRequest
            {
                KoreId = entity.KoreId,
                Tier = entity.Tier,
                Action = action,
                Outcome = outcome
            });

            _logger.LogInformation("Transaction case escalated from Tier {PreviousTier} to Tier {NewTier}: {KoreId}",
                previousTier, entity.Tier, koreId);

            return MapToDto(entity);
        }

        public async Task<TransactionCaseDto> UpdateAckStatusAsync(string koreId, string ackStatus, string[]? ackTypesSeen = null)
        {
            var entity = await _transactionCaseRepository.GetByKoreIdAsync(koreId);
            if (entity == null)
                throw new InvalidOperationException($"Transaction case not found: {koreId}");

            entity.AckStatus = ackStatus;
            if (ackTypesSeen != null)
            {
                var combined = entity.AckTypesSeen.Union(ackTypesSeen).Distinct().ToArray();
                entity.AckTypesSeen = combined;
            }
            entity.NextAction = DetermineNextAction(entity.Tier, entity.AckStatus);

            await _transactionCaseRepository.UpdateAsync(entity);

            _logger.LogInformation("Transaction case ACK status updated to {AckStatus}: {KoreId}", ackStatus, koreId);
            return MapToDto(entity);
        }

        public async Task<TransactionCaseDto> UpdateLastContactAsync(string koreId, DateTime contactAt, string? responseClassification)
        {
            var entity = await _transactionCaseRepository.GetByKoreIdAsync(koreId);
            if (entity == null)
                throw new InvalidOperationException($"Transaction case not found: {koreId}");

            entity.LastContactAt = contactAt;
            if (responseClassification != null)
                entity.LastResponseClassification = responseClassification;

            await _transactionCaseRepository.UpdateAsync(entity);

            _logger.LogInformation("Transaction case last contact updated: {KoreId}", koreId);
            return MapToDto(entity);
        }

        public async Task<TransactionCaseDto> AddEvidencePackAsync(string koreId, string evidencePackUri)
        {
            var entity = await _transactionCaseRepository.GetByKoreIdAsync(koreId);
            if (entity == null)
                throw new InvalidOperationException($"Transaction case not found: {koreId}");

            var uris = entity.EvidencePackUris.ToList();
            if (!uris.Contains(evidencePackUri))
            {
                uris.Add(evidencePackUri);
                entity.EvidencePackUris = uris.ToArray();
                await _transactionCaseRepository.UpdateAsync(entity);
            }

            await CreateEscalationEventAsync(new CreateEscalationEventRequest
            {
                KoreId = entity.KoreId,
                Tier = entity.Tier,
                Action = EscalationActions.EVIDENCE_PACK_GENERATED,
                Outcome = EscalationOutcomes.SUCCESS,
                ArtifactUri = evidencePackUri
            });

            _logger.LogInformation("Evidence pack added to transaction case: {KoreId}", koreId);
            return MapToDto(entity);
        }

        public async Task<TransactionCaseDto> SetAuditHashManifestAsync(string koreId, string auditHashManifestUri)
        {
            var entity = await _transactionCaseRepository.GetByKoreIdAsync(koreId);
            if (entity == null)
                throw new InvalidOperationException($"Transaction case not found: {koreId}");

            entity.AuditHashManifestUri = auditHashManifestUri;
            await _transactionCaseRepository.UpdateAsync(entity);

            _logger.LogInformation("Audit hash manifest set for transaction case: {KoreId}", koreId);
            return MapToDto(entity);
        }

        private static string CalculateMateriality(decimal amount, string currency)
        {
            var usdEquivalent = currency.ToUpper() switch
            {
                "USD" => amount,
                "EUR" => amount * 1.1m,
                "GBP" => amount * 1.25m,
                "ZAR" => amount / 18m,
                _ => amount
            };

            return usdEquivalent switch
            {
                >= 10_000_000 => MaterialityLevels.HIGH,
                >= 1_000_000 => MaterialityLevels.MEDIUM,
                _ => MaterialityLevels.LOW
            };
        }

        private static string DetermineNextAction(int tier, string ackStatus)
        {
            if (ackStatus == AckStatuses.ACK_RECEIVED)
                return "Monitor for settlement confirmation";

            return tier switch
            {
                0 => "Start ACK timer, correlate IDs, passive poll external",
                1 => "Generate technical inquiry pack, notify ops light",
                2 => "Compile ops evidence pack, request block classification",
                3 => "Generate compliance notice, log for audit",
                4 => "Generate executive brief, notify executive channel",
                5 => "Assemble regulatory pack, freeze replay actions (HUMAN GATE REQUIRED)",
                _ => "Review case status"
            };
        }

        private static DateTime CalculateSlaDeadline(int tier)
        {
            var hours = tier switch
            {
                0 => 24,
                1 => 48,
                2 => 72,
                3 => 120,
                4 => 168,
                5 => 336,
                _ => 24
            };
            return DateTime.UtcNow.AddHours(hours);
        }

        private static TransactionCaseDto MapToDto(TransactionCaseEntity entity)
        {
            return new TransactionCaseDto
            {
                Id = entity.Id,
                KoreId = entity.KoreId,
                CorrelationId = entity.CorrelationId,
                Uetr = entity.Uetr,
                Bank = entity.Bank,
                Channel = entity.Channel,
                Amount = entity.Amount,
                Currency = entity.Currency,
                ValueDate = entity.ValueDate,
                PostedAt = entity.PostedAt,
                LedgerHash = entity.LedgerHash,
                AckStatus = entity.AckStatus,
                AckTypesSeen = entity.AckTypesSeen,
                Tier = entity.Tier,
                TierEnteredAt = entity.TierEnteredAt,
                SlaDeadlineAt = entity.SlaDeadlineAt,
                Materiality = entity.Materiality,
                RiskFlags = entity.RiskFlags,
                NextAction = entity.NextAction,
                Owner = entity.Owner,
                LastContactAt = entity.LastContactAt,
                LastResponseClassification = entity.LastResponseClassification,
                EvidencePackUris = entity.EvidencePackUris,
                AuditHashManifestUri = entity.AuditHashManifestUri,
                CreatedAt = entity.CreatedAt,
                UpdatedAt = entity.UpdatedAt
            };
        }

        private static EscalationEventDto MapToEventDto(EscalationEventEntity entity)
        {
            return new EscalationEventDto
            {
                Id = entity.Id,
                EventId = entity.EventId,
                KoreId = entity.KoreId,
                Timestamp = entity.Timestamp,
                Tier = entity.Tier,
                Action = entity.Action,
                Outcome = entity.Outcome,
                ArtifactUri = entity.ArtifactUri,
                Hash = entity.Hash,
                CreatedAt = entity.CreatedAt,
                UpdatedAt = entity.UpdatedAt
            };
        }
    }
}
