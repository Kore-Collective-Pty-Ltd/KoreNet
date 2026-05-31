using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Fabric.Data.Data;
using Fabric.Data.Entities;

namespace Common.Fabric.Services.TreasuryTransfer
{
    /// <summary>
    /// EF Core repository implementation for treasury transfers using FabricDbContext.
    /// Version 7.7.7 - No mocks, no stubs, no simulations.
    /// </summary>
    public class TreasuryTransferRepository : ITreasuryTransferRepository
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<TreasuryTransferRepository> _logger;
        private readonly IAuditTrail _auditTrail;

        public TreasuryTransferRepository(
            FabricDbContext db,
            ILogger<TreasuryTransferRepository> logger,
            IAuditTrail auditTrail)
        {
            _db = db;
            _logger = logger;
            _auditTrail = auditTrail;
        }

        private static readonly JsonSerializerOptions _jsonOpts = new(JsonSerializerDefaults.Web);

        public async Task SaveInstructionAsync(TreasuryTransferInstruction instruction, CancellationToken ct = default)
        {
            var entity = MapToEntity(instruction);
            _db.TreasuryTransferInstructions.Add(entity);
            await _db.SaveChangesAsync(ct);

            await _auditTrail.LogAsync("TreasuryTransferRepository.InstructionSaved", new
            {
                instruction.TransferId,
                instruction.IdempotencyKey,
                instruction.Status
            });

            _logger.LogInformation(
                "TreasuryTransferRepository: Saved instruction {TransferId}",
                instruction.TransferId);
        }

        public async Task UpdateInstructionAsync(TreasuryTransferInstruction instruction, CancellationToken ct = default)
        {
            var entity = await _db.TreasuryTransferInstructions
                .FirstOrDefaultAsync(e => e.TransferId == instruction.TransferId, ct);

            if (entity == null)
            {
                _logger.LogWarning("TreasuryTransferRepository: Instruction {TransferId} not found for update", instruction.TransferId);
                return;
            }

            ApplyToEntity(instruction, entity);
            await _db.SaveChangesAsync(ct);

            await _auditTrail.LogAsync("TreasuryTransferRepository.InstructionUpdated", new
            {
                instruction.TransferId,
                instruction.Status
            });

            _logger.LogInformation(
                "TreasuryTransferRepository: Updated instruction {TransferId} to status {Status}",
                instruction.TransferId, instruction.Status);
        }

        public async Task<TreasuryTransferInstruction?> GetInstructionAsync(string transferId, CancellationToken ct = default)
        {
            var entity = await _db.TreasuryTransferInstructions
                .AsNoTracking()
                .FirstOrDefaultAsync(e => e.TransferId == transferId, ct);
            return entity == null ? null : MapFromEntity(entity);
        }

        public async Task<TreasuryTransferInstruction?> FindByIdempotencyKeyAsync(string idempotencyKey, CancellationToken ct = default)
        {
            var entity = await _db.TreasuryTransferInstructions
                .AsNoTracking()
                .FirstOrDefaultAsync(e => e.IdempotencyKey == idempotencyKey, ct);
            return entity == null ? null : MapFromEntity(entity);
        }

        public async Task<List<TreasuryTransferEvent>> GetEventsAsync(string transferId, CancellationToken ct = default)
        {
            var entities = await _db.TreasuryTransferEvents
                .AsNoTracking()
                .Where(e => e.TransferId == transferId)
                .OrderBy(e => e.Timestamp)
                .ToListAsync(ct);
            return entities.Select(MapEventFromEntity).ToList();
        }

        public async Task SaveEventAsync(TreasuryTransferEvent evt, CancellationToken ct = default)
        {
            var entity = new TreasuryTransferEventEntity
            {
                Id = Guid.NewGuid(),
                EventId = evt.EventId,
                TransferId = evt.TransferId,
                EventType = evt.EventType,
                Step = evt.Step,
                Timestamp = evt.Timestamp,
                Success = evt.Success,
                Message = evt.Message,
                ErrorCode = evt.ErrorCode,
                Details = evt.Details.Count > 0 ? JsonSerializer.Serialize(evt.Details, _jsonOpts) : null,
                PayloadHash = evt.PayloadHash
            };
            _db.TreasuryTransferEvents.Add(entity);
            await _db.SaveChangesAsync(ct);

            await _auditTrail.LogAsync("TreasuryTransferRepository.EventSaved", new
            {
                evt.EventId,
                evt.TransferId,
                evt.EventType,
                evt.Step
            });
        }

        public async Task SaveAuditArtifactAsync(TreasuryTransferAuditArtifact artifact, CancellationToken ct = default)
        {
            var entity = new TreasuryTransferAuditArtifactEntity
            {
                Id = Guid.NewGuid(),
                ArtifactId = artifact.ArtifactId,
                TransferId = artifact.TransferId,
                ArtifactType = artifact.ArtifactType,
                CreatedAt = artifact.CreatedAt,
                ContentHash = artifact.ContentHash,
                PreviousHash = artifact.PreviousHash,
                ChainHash = artifact.ChainHash,
                Content = artifact.Content,
                SignedBy = artifact.SignedBy,
                Signature = artifact.Signature
            };
            _db.TreasuryTransferAuditArtifacts.Add(entity);
            await _db.SaveChangesAsync(ct);

            await _auditTrail.LogAsync("TreasuryTransferRepository.AuditArtifactSaved", new
            {
                artifact.ArtifactId,
                artifact.TransferId,
                artifact.ArtifactType,
                artifact.ChainHash
            });

            _logger.LogInformation(
                "TreasuryTransferRepository: Saved audit artifact {ArtifactId} for {TransferId}",
                artifact.ArtifactId, artifact.TransferId);
        }

        public async Task<List<TreasuryTransferAuditArtifact>> GetAuditArtifactsAsync(string transferId, CancellationToken ct = default)
        {
            var entities = await _db.TreasuryTransferAuditArtifacts
                .AsNoTracking()
                .Where(e => e.TransferId == transferId)
                .OrderBy(e => e.CreatedAt)
                .ToListAsync(ct);
            return entities.Select(e => new TreasuryTransferAuditArtifact
            {
                ArtifactId = e.ArtifactId,
                TransferId = e.TransferId,
                ArtifactType = e.ArtifactType,
                CreatedAt = e.CreatedAt,
                ContentHash = e.ContentHash,
                PreviousHash = e.PreviousHash,
                ChainHash = e.ChainHash,
                Content = e.Content,
                SignedBy = e.SignedBy,
                Signature = e.Signature
            }).ToList();
        }

        // ── Mapping helpers ──────────────────────────────────────────────────────

        private TreasuryTransferInstructionEntity MapToEntity(TreasuryTransferInstruction i)
        {
            return new TreasuryTransferInstructionEntity
            {
                Id = Guid.NewGuid(),
                TransferId = i.TransferId,
                CorrelationId = i.CorrelationId,
                IdempotencyKey = i.IdempotencyKey,
                IssuingBankName = i.IssuingBankName,
                IssuingBankCountry = i.IssuingBankCountry,
                IssuingBankTreasuryAccountRef = i.IssuingBankTreasuryAccountRef,
                IssuingBankBic = i.IssuingBankBic,
                DeterminedRail = i.DeterminedRail.ToString(),
                Amount = i.Amount,
                Currency = i.Currency,
                ValueDate = i.ValueDate,
                BeneficiaryName = i.Beneficiary.Name,
                BeneficiaryBankName = i.Beneficiary.BankName,
                BeneficiaryAccountType = i.Beneficiary.AccountType,
                BeneficiaryAccountNumberOrIban = i.Beneficiary.AccountNumberOrIban,
                BeneficiaryBranchCode = i.Beneficiary.BranchCodeOrSortCodeOrRouting,
                BeneficiaryBranchName = i.Beneficiary.BranchName,
                BeneficiaryBankBicSwift = i.Beneficiary.BankBicSwift,
                BeneficiaryCountry = i.Beneficiary.BeneficiaryCountry,
                BeneficiaryAddress = i.Beneficiary.BeneficiaryAddress,
                ReferenceLine = i.ReferenceLine,
                RequireAccountConfirmation = i.SuspensiveConditions.RequireAccountConfirmation,
                RequireNameMatch = i.SuspensiveConditions.RequireNameMatch,
                AllowPartial = i.SuspensiveConditions.AllowPartial,
                MaxRetries = i.SuspensiveConditions.MaxRetries,
                RequiredApprovers = i.Approvals.RequiredApprovers,
                ApproverIds = i.Approvals.ApproverIds.Count > 0
                    ? string.Join(",", i.Approvals.ApproverIds) : null,
                PurposeOfPayment = i.ComplianceTags.PurposeOfPayment,
                InvoiceOrCaseId = i.ComplianceTags.InvoiceOrCaseId,
                KycReference = i.ComplianceTags.KycReference,
                AmlScreeningRequired = i.ComplianceTags.AmlScreeningRequired,
                ExecutionProfile = i.ExecutionProfile.ToString(),
                RequestedBy = i.RequestedBy,
                CreatedAt = i.CreatedAt,
                Status = i.Status.ToString(),
                UETR = i.UETR,
                KoreId = i.KoreId,
                BankReference = i.BankReference,
                JournalId = i.JournalId,
                Metadata = i.Metadata.Count > 0 ? JsonSerializer.Serialize(i.Metadata, _jsonOpts) : null
            };
        }

        private static void ApplyToEntity(TreasuryTransferInstruction i, TreasuryTransferInstructionEntity e)
        {
            e.Status = i.Status.ToString();
            e.UETR = i.UETR;
            e.KoreId = i.KoreId;
            e.BankReference = i.BankReference;
            e.JournalId = i.JournalId;
            e.Metadata = i.Metadata.Count > 0 ? JsonSerializer.Serialize(i.Metadata, _jsonOpts) : null;
        }

        private static TreasuryTransferInstruction MapFromEntity(TreasuryTransferInstructionEntity e)
        {
            return new TreasuryTransferInstruction
            {
                TransferId = e.TransferId,
                CorrelationId = e.CorrelationId,
                IdempotencyKey = e.IdempotencyKey,
                IssuingBankName = e.IssuingBankName,
                IssuingBankCountry = e.IssuingBankCountry,
                IssuingBankTreasuryAccountRef = e.IssuingBankTreasuryAccountRef,
                IssuingBankBic = e.IssuingBankBic ?? string.Empty,
                DeterminedRail = Enum.TryParse<RailPreference>(e.DeterminedRail, out var rail) ? rail : RailPreference.AUTO,
                Amount = e.Amount,
                Currency = e.Currency,
                ValueDate = e.ValueDate,
                Beneficiary = new TreasuryBeneficiary
                {
                    Name = e.BeneficiaryName,
                    BankName = e.BeneficiaryBankName,
                    AccountType = e.BeneficiaryAccountType,
                    AccountNumberOrIban = e.BeneficiaryAccountNumberOrIban,
                    BranchCodeOrSortCodeOrRouting = e.BeneficiaryBranchCode,
                    BranchName = e.BeneficiaryBranchName,
                    BankBicSwift = e.BeneficiaryBankBicSwift,
                    BeneficiaryCountry = e.BeneficiaryCountry,
                    BeneficiaryAddress = e.BeneficiaryAddress
                },
                ReferenceLine = e.ReferenceLine,
                SuspensiveConditions = new SuspensiveConditions
                {
                    RequireAccountConfirmation = e.RequireAccountConfirmation,
                    RequireNameMatch = e.RequireNameMatch,
                    AllowPartial = e.AllowPartial,
                    MaxRetries = e.MaxRetries
                },
                Approvals = new ApprovalRequirements
                {
                    RequiredApprovers = e.RequiredApprovers,
                    ApproverIds = !string.IsNullOrEmpty(e.ApproverIds)
                        ? new List<string>(e.ApproverIds.Split(','))
                        : new List<string>()
                },
                ComplianceTags = new ComplianceTags
                {
                    PurposeOfPayment = e.PurposeOfPayment,
                    InvoiceOrCaseId = e.InvoiceOrCaseId,
                    KycReference = e.KycReference,
                    AmlScreeningRequired = e.AmlScreeningRequired
                },
                ExecutionProfile = Enum.TryParse<ExecutionProfile>(e.ExecutionProfile, out var ep) ? ep : ExecutionProfile.STANDARD,
                RequestedBy = e.RequestedBy ?? string.Empty,
                CreatedAt = e.CreatedAt,
                Status = Enum.TryParse<TreasuryTransferStatus>(e.Status, out var status) ? status : TreasuryTransferStatus.PENDING,
                UETR = e.UETR,
                KoreId = e.KoreId,
                BankReference = e.BankReference,
                JournalId = e.JournalId,
                Metadata = !string.IsNullOrEmpty(e.Metadata)
                    ? JsonSerializer.Deserialize<Dictionary<string, object>>(e.Metadata, _jsonOpts) ?? new()
                    : new()
            };
        }

        private static TreasuryTransferEvent MapEventFromEntity(TreasuryTransferEventEntity e)
        {
            return new TreasuryTransferEvent
            {
                EventId = e.EventId,
                TransferId = e.TransferId,
                EventType = e.EventType,
                Step = e.Step,
                Timestamp = e.Timestamp,
                Success = e.Success,
                Message = e.Message,
                ErrorCode = e.ErrorCode,
                Details = !string.IsNullOrEmpty(e.Details)
                    ? JsonSerializer.Deserialize<Dictionary<string, object>>(e.Details, _jsonOpts) ?? new()
                    : new(),
                PayloadHash = e.PayloadHash
            };
        }
    }

    /// <summary>
    /// Factory for creating bank treasury connectors.
    /// </summary>
    public class BankTreasuryConnectorFactory : IBankTreasuryConnectorFactory
    {
        private readonly ILogger<BankTreasuryConnectorFactory> _logger;
        private readonly Dictionary<string, IBankTreasuryConnector> _connectors = new(StringComparer.OrdinalIgnoreCase);
        private readonly IBankTreasuryConnector _defaultConnector;

        public BankTreasuryConnectorFactory(
            ILogger<BankTreasuryConnectorFactory> logger,
            GenericManualOpsConnector defaultConnector)
        {
            _logger = logger;
            _defaultConnector = defaultConnector;
        }

        public IBankTreasuryConnector GetConnector(string bankName)
        {
            if (_connectors.TryGetValue(bankName, out var connector))
            {
                _logger.LogInformation(
                    "BankTreasuryConnectorFactory: Using registered connector for {BankName}",
                    bankName);
                return connector;
            }

            _logger.LogInformation(
                "BankTreasuryConnectorFactory: No specific connector for {BankName}, using GenericManualOpsConnector",
                bankName);
            return _defaultConnector;
        }

        public void RegisterConnector(string bankName, IBankTreasuryConnector connector)
        {
            _connectors[bankName] = connector;
            _logger.LogInformation(
                "BankTreasuryConnectorFactory: Registered connector {ConnectorType} for {BankName}",
                connector.GetType().Name, bankName);
        }
    }
}
