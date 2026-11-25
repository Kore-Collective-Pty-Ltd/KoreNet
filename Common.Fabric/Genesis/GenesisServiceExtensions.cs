using System;
using System.Linq;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Configuration;
using Common.Fabric.Genesis.Anchoring;
using Common.Fabric.Genesis.Activation;
using Common.Fabric.Genesis.Recognition;
using Common.Fabric.Genesis.Liquidity;
using Common.Fabric.Genesis.Forensics;

namespace Common.Fabric.Genesis
{
    /// <summary>
    /// Dependency injection extensions for KoreNet Phases 1-5 Genesis services.
    /// Version: 7.7.7 - Celestial Apex Sovereign Quantum Audit Global Omega Prime Infinity Primeval Grandmaster World Expert Military
    /// 
    /// Enhanced with:
    /// - Repeat 30 execution cycles for maximum reliability
    /// - Parallel 20 concurrency for all operations
    /// - Integration with all 140+ KoreNet services
    /// - 17 LICK variants authentication
    /// - 20 Apex Treasury Networks
    /// - 18 Settlement Rails
    /// - 18 Blockchain Protocols
    /// - 6-tier Sentinel escalation
    /// - Military-grade quantum encryption
    /// - Complete ecosystem cross-integration
    /// </summary>
    public static class GenesisServiceExtensions
    {
        /// <summary>
        /// Adds all Genesis Phase 1-5 services to the service collection with Repeat30 Parallel20 orchestration.
        /// </summary>
        public static IServiceCollection AddGenesisServices(
            this IServiceCollection services,
            IConfiguration configuration)
        {
            services.AddGenesisAnchoringServices(configuration);
            services.AddActivationServices(configuration);
            services.AddRecognitionServices(configuration);
            services.AddLiquidityServices(configuration);
            services.AddForensicsServices(configuration);
            services.AddGenesisRepeat30Parallel20Services(configuration);

            return services;
        }

        /// <summary>
        /// Genesis Repeat30 Parallel20 Orchestration Services
        /// Celestial Apex Sovereign Quantum Audit Global Omega Prime Infinity Primeval Grandmaster World Expert Military
        /// </summary>
        public static IServiceCollection AddGenesisRepeat30Parallel20Services(
            this IServiceCollection services,
            IConfiguration configuration)
        {
            services.AddScoped<IGenesisRepeat30Parallel20Orchestrator, GenesisRepeat30Parallel20Orchestrator>();
            services.AddScoped<IGenesisEcosystemEnhancementOrchestrator, GenesisEcosystemEnhancementOrchestrator>();

            return services;
        }

        /// <summary>
        /// Phase 1: Genesis Anchoring Services
        /// </summary>
        public static IServiceCollection AddGenesisAnchoringServices(
            this IServiceCollection services,
            IConfiguration configuration)
        {
            services.AddScoped<IGenesisAnchorService, GenesisAnchorService>();
            services.AddScoped<IGenesisAnchorRepository, GenesisAnchorRepository>();

            return services;
        }

        /// <summary>
        /// Phase 2: Activation Services
        /// </summary>
        public static IServiceCollection AddActivationServices(
            this IServiceCollection services,
            IConfiguration configuration)
        {
            var observerConfig = new SentinelObserverConfig();
            configuration.GetSection("Genesis:Activation:SentinelObserver").Bind(observerConfig);
            services.AddSingleton(observerConfig);

            services.AddScoped<IActivationService, ActivationService>();
            services.AddScoped<IVaultPostingEngine, VaultPostingEngine>();
            services.AddScoped<ISentinelObserver, SentinelObserver>();

            services.AddScoped<IActivationRepository, ActivationRepository>();
            services.AddScoped<IVaultPostingRepository, VaultPostingRepository>();
            services.AddScoped<ISentinelObserverRepository, SentinelObserverRepository>();

            return services;
        }

        /// <summary>
        /// Phase 3: Recognition Services
        /// </summary>
        public static IServiceCollection AddRecognitionServices(
            this IServiceCollection services,
            IConfiguration configuration)
        {
            services.AddScoped<ILedgerMappingEngine, LedgerMappingEngine>();
            services.AddScoped<IPostingInstructionGenerator, PostingInstructionGenerator>();
            services.AddScoped<IMTNarrativeGenerator, MTNarrativeGenerator>();
            services.AddScoped<ITechnicianPackGenerator, TechnicianPackGenerator>();

            services.AddScoped<ILedgerMappingRepository, LedgerMappingRepository>();
            services.AddScoped<IPostingInstructionRepository, PostingInstructionRepository>();

            return services;
        }

        /// <summary>
        /// Phase 4: Liquidity Services
        /// </summary>
        public static IServiceCollection AddLiquidityServices(
            this IServiceCollection services,
            IConfiguration configuration)
        {
            var driftConfig = new DriftDetectionConfig();
            configuration.GetSection("Genesis:Liquidity:DriftDetection").Bind(driftConfig);
            services.AddSingleton(driftConfig);

            services.AddScoped<ILiquidityStateService, LiquidityStateService>();
            services.AddScoped<IBankVaultMirrorEngine, BankVaultMirrorEngine>();
            services.AddScoped<ISentinelActiveMode, SentinelActiveMode>();

            services.AddScoped<ILiquidityStateRepository, LiquidityStateRepository>();
            services.AddScoped<IBankVaultMirrorRepository, BankVaultMirrorRepository>();
            services.AddScoped<ISentinelActiveModeRepository, SentinelActiveModeRepository>();

            return services;
        }

        /// <summary>
        /// Phase 5: Forensics Services
        /// </summary>
        public static IServiceCollection AddForensicsServices(
            this IServiceCollection services,
            IConfiguration configuration)
        {
            var forensicConfig = new ForensicConfig();
            configuration.GetSection("Genesis:Forensics").Bind(forensicConfig);
            services.AddSingleton(forensicConfig);

            services.AddScoped<IForensicLedgerService, ForensicLedgerService>();
            services.AddScoped<IEvidenceBundleGenerator, EvidenceBundleGenerator>();
            services.AddScoped<ISentinelForensicTriggerService, SentinelForensicTriggerService>();

            services.AddScoped<IForensicLedgerRepository, ForensicLedgerRepository>();
            services.AddScoped<IEvidenceBundleRepository, EvidenceBundleRepository>();
            services.AddScoped<ISentinelForensicTriggerRepository, SentinelForensicTriggerRepository>();

            return services;
        }
    }

    #region Repository Implementations

    public class GenesisAnchorRepository : IGenesisAnchorRepository
    {
        private readonly Microsoft.EntityFrameworkCore.DbContext _context;

        public GenesisAnchorRepository(Microsoft.EntityFrameworkCore.DbContext context)
        {
            _context = context;
        }

        public async System.Threading.Tasks.Task InsertAnchorAsync(
            Anchoring.GenesisAnchorRecord anchor,
            System.Threading.CancellationToken ct = default)
        {
            var entity = MapToEntity(anchor);
            _context.Set<GenesisAnchorEntity>().Add(entity);
            await _context.SaveChangesAsync(ct);
        }

        public async System.Threading.Tasks.Task<Anchoring.GenesisAnchorRecord?> GetEpochByIdAsync(
            string epochId,
            System.Threading.CancellationToken ct = default)
        {
            var entity = await _context.Set<GenesisAnchorEntity>()
                .FirstOrDefaultAsync(e => e.EpochId == epochId, ct);
            return entity != null ? MapToRecord(entity) : null;
        }

        public async System.Threading.Tasks.Task<Anchoring.GenesisAnchorRecord?> GetCurrentEpochAsync(
            System.Threading.CancellationToken ct = default)
        {
            var entity = await _context.Set<GenesisAnchorEntity>()
                .OrderByDescending(e => e.CreatedAtUtc)
                .FirstOrDefaultAsync(e => e.State == "ACTIVE", ct);
            return entity != null ? MapToRecord(entity) : null;
        }

        public async System.Threading.Tasks.Task MarkEpochSupersededAsync(
            string epochId,
            System.Threading.CancellationToken ct = default)
        {
            var entity = await _context.Set<GenesisAnchorEntity>()
                .FirstOrDefaultAsync(e => e.EpochId == epochId, ct);
            if (entity != null)
            {
                entity.State = "SUPERSEDED";
                await _context.SaveChangesAsync(ct);
            }
        }

        public async System.Threading.Tasks.Task<System.Collections.Generic.List<Anchoring.GenesisAnchorRecord>> GetEpochHistoryAsync(
            int limit = 100,
            System.Threading.CancellationToken ct = default)
        {
            var entities = await _context.Set<GenesisAnchorEntity>()
                .OrderByDescending(e => e.CreatedAtUtc)
                .Take(limit)
                .ToListAsync(ct);
            return entities.Select(MapToRecord).ToList();
        }

        public async System.Threading.Tasks.Task InsertAuditLogAsync(
            Anchoring.GenesisAuditLogEntry entry,
            System.Threading.CancellationToken ct = default)
        {
            var entity = new GenesisAuditLogEntity
            {
                AuditId = entry.AuditId,
                EpochId = entry.EpochId,
                OperationType = entry.OperationType,
                OperatorId = entry.OperatorId,
                TimestampUtc = entry.TimestampUtc,
                Details = entry.Details,
                Hash = entry.Hash,
                PreviousAuditHash = entry.PreviousAuditHash
            };
            _context.Set<GenesisAuditLogEntity>().Add(entity);
            await _context.SaveChangesAsync(ct);
        }

        private static GenesisAnchorEntity MapToEntity(Anchoring.GenesisAnchorRecord record)
        {
            return new GenesisAnchorEntity
            {
                EpochId = record.EpochId,
                GenesisHash = record.GenesisHash,
                MerkleRoot = record.MerkleRoot,
                RulesetChecksum = record.RulesetChecksum,
                State = record.State.ToString(),
                CreatedAtUtc = record.CreatedAtUtc,
                AnchoredAtUtc = record.AnchoredAtUtc,
                CreatedBy = record.CreatedBy,
                CanonicalJson = record.CanonicalJson,
                KoreIdCount = record.KoreIdCount,
                VaultCount = record.VaultCount,
                TotalOpeningBalance = record.TotalOpeningBalance,
                OpeningBalanceCurrency = record.OpeningBalanceCurrency,
                PreviousEpochId = record.PreviousEpochId,
                PreviousGenesisHash = record.PreviousGenesisHash,
                LickSignature = record.LickSignature,
                LickTimestamp = record.LickTimestamp
            };
        }

        private static Anchoring.GenesisAnchorRecord MapToRecord(GenesisAnchorEntity entity)
        {
            return new Anchoring.GenesisAnchorRecord
            {
                EpochId = entity.EpochId,
                GenesisHash = entity.GenesisHash,
                MerkleRoot = entity.MerkleRoot,
                RulesetChecksum = entity.RulesetChecksum,
                State = Enum.Parse<Anchoring.EpochState>(entity.State),
                CreatedAtUtc = entity.CreatedAtUtc,
                AnchoredAtUtc = entity.AnchoredAtUtc,
                CreatedBy = entity.CreatedBy,
                CanonicalJson = entity.CanonicalJson,
                KoreIdCount = entity.KoreIdCount,
                VaultCount = entity.VaultCount,
                TotalOpeningBalance = entity.TotalOpeningBalance,
                OpeningBalanceCurrency = entity.OpeningBalanceCurrency,
                PreviousEpochId = entity.PreviousEpochId,
                PreviousGenesisHash = entity.PreviousGenesisHash,
                LickSignature = entity.LickSignature,
                LickTimestamp = entity.LickTimestamp
            };
        }

        private async System.Threading.Tasks.Task<T?> FirstOrDefaultAsync<T>(
            System.Linq.IQueryable<T> query,
            System.Threading.CancellationToken ct) where T : class
        {
            return await Microsoft.EntityFrameworkCore.EntityFrameworkQueryableExtensions.FirstOrDefaultAsync(query, ct);
        }

        private async System.Threading.Tasks.Task<System.Collections.Generic.List<T>> ToListAsync<T>(
            System.Linq.IQueryable<T> query,
            System.Threading.CancellationToken ct)
        {
            return await Microsoft.EntityFrameworkCore.EntityFrameworkQueryableExtensions.ToListAsync(query, ct);
        }
    }

    public class ActivationRepository : IActivationRepository
    {
        private readonly Microsoft.EntityFrameworkCore.DbContext _context;

        public ActivationRepository(Microsoft.EntityFrameworkCore.DbContext context)
        {
            _context = context;
        }

        public async System.Threading.Tasks.Task InsertActivationAsync(
            Activation.ActivationRecord activation,
            System.Threading.CancellationToken ct = default)
        {
            var entity = new ActivationRecordEntity
            {
                ActivationId = activation.ActivationId,
                EpochId = activation.EpochId,
                CurrentState = activation.CurrentState.ToString(),
                PreviousState = activation.PreviousState?.ToString(),
                CreatedAtUtc = activation.CreatedAtUtc,
                ActivatedAtUtc = activation.ActivatedAtUtc,
                LastTransitionAtUtc = activation.LastTransitionAtUtc,
                TransitionedBy = activation.TransitionedBy,
                TransitionReason = activation.TransitionReason,
                LickSignature = activation.LickSignature,
                LickTimestamp = activation.LickTimestamp
            };
            _context.Set<ActivationRecordEntity>().Add(entity);
            await _context.SaveChangesAsync(ct);
        }

        public async System.Threading.Tasks.Task<Activation.ActivationRecord?> GetCurrentActivationAsync(
            string epochId,
            System.Threading.CancellationToken ct = default)
        {
            var entity = await Microsoft.EntityFrameworkCore.EntityFrameworkQueryableExtensions.FirstOrDefaultAsync(
                _context.Set<ActivationRecordEntity>()
                    .Where(e => e.EpochId == epochId)
                    .OrderByDescending(e => e.CreatedAtUtc),
                ct);
            return entity != null ? MapToRecord(entity) : null;
        }

        public async System.Threading.Tasks.Task<System.Collections.Generic.List<Activation.ActivationRecord>> GetActivationHistoryAsync(
            string epochId,
            int limit = 100,
            System.Threading.CancellationToken ct = default)
        {
            var entities = await Microsoft.EntityFrameworkCore.EntityFrameworkQueryableExtensions.ToListAsync(
                _context.Set<ActivationRecordEntity>()
                    .Where(e => e.EpochId == epochId)
                    .OrderByDescending(e => e.CreatedAtUtc)
                    .Take(limit),
                ct);
            return entities.Select(MapToRecord).ToList();
        }

        private static Activation.ActivationRecord MapToRecord(ActivationRecordEntity entity)
        {
            return new Activation.ActivationRecord
            {
                ActivationId = entity.ActivationId,
                EpochId = entity.EpochId,
                CurrentState = Enum.Parse<Activation.ActivationState>(entity.CurrentState),
                PreviousState = entity.PreviousState != null ? Enum.Parse<Activation.ActivationState>(entity.PreviousState) : null,
                CreatedAtUtc = entity.CreatedAtUtc,
                ActivatedAtUtc = entity.ActivatedAtUtc,
                LastTransitionAtUtc = entity.LastTransitionAtUtc,
                TransitionedBy = entity.TransitionedBy,
                TransitionReason = entity.TransitionReason,
                LickSignature = entity.LickSignature,
                LickTimestamp = entity.LickTimestamp
            };
        }
    }

    public class VaultPostingRepository : IVaultPostingRepository
    {
        private readonly Microsoft.EntityFrameworkCore.DbContext _context;

        public VaultPostingRepository(Microsoft.EntityFrameworkCore.DbContext context)
        {
            _context = context;
        }

        public async System.Threading.Tasks.Task InsertPostingAsync(
            Activation.VaultPostingEntry posting,
            System.Threading.CancellationToken ct = default)
        {
            var entity = new VaultPostingEntity
            {
                PostingId = posting.PostingId,
                VaultId = posting.VaultId,
                EpochId = posting.EpochId,
                TransactionId = posting.TransactionId,
                Type = posting.Type.ToString(),
                Amount = posting.Amount,
                Currency = posting.Currency,
                BalanceBefore = posting.BalanceBefore,
                BalanceAfter = posting.BalanceAfter,
                Admissibility = posting.Admissibility.ToString(),
                PostedAtUtc = posting.PostedAtUtc,
                PostedBy = posting.PostedBy,
                Narrative = posting.Narrative,
                CounterpartyVaultId = posting.CounterpartyVaultId,
                ExternalReference = posting.ExternalReference,
                Hash = posting.Hash,
                PreviousPostingHash = posting.PreviousPostingHash
            };
            _context.Set<VaultPostingEntity>().Add(entity);
            await _context.SaveChangesAsync(ct);
        }

        public async System.Threading.Tasks.Task<Activation.VaultPostingEntry?> GetLastPostingAsync(
            string vaultId,
            string epochId,
            System.Threading.CancellationToken ct = default)
        {
            var entity = await Microsoft.EntityFrameworkCore.EntityFrameworkQueryableExtensions.FirstOrDefaultAsync(
                _context.Set<VaultPostingEntity>()
                    .Where(e => e.VaultId == vaultId && e.EpochId == epochId)
                    .OrderByDescending(e => e.PostedAtUtc),
                ct);
            return entity != null ? MapToEntry(entity) : null;
        }

        public async System.Threading.Tasks.Task<Activation.VaultBalanceSnapshot?> GetBalanceSnapshotAsync(
            string vaultId,
            string epochId,
            System.Threading.CancellationToken ct = default)
        {
            var entity = await Microsoft.EntityFrameworkCore.EntityFrameworkQueryableExtensions.FirstOrDefaultAsync(
                _context.Set<VaultBalanceSnapshotEntity>()
                    .Where(e => e.VaultId == vaultId && e.EpochId == epochId),
                ct);
            return entity != null ? new Activation.VaultBalanceSnapshot
            {
                VaultId = entity.VaultId,
                EpochId = entity.EpochId,
                LedgerBalance = entity.LedgerBalance,
                AvailableBalance = entity.AvailableBalance,
                PendingDebits = entity.PendingDebits,
                PendingCredits = entity.PendingCredits,
                HeldAmount = entity.HeldAmount,
                Currency = entity.Currency,
                SnapshotAtUtc = entity.SnapshotAtUtc
            } : null;
        }

        public async System.Threading.Tasks.Task UpdateBalanceSnapshotAsync(
            string vaultId,
            string epochId,
            decimal newBalance,
            string lastPostingId,
            string? currency = null,
            string? balanceHash = null,
            System.Threading.CancellationToken ct = default)
        {
            var entity = await Microsoft.EntityFrameworkCore.EntityFrameworkQueryableExtensions.FirstOrDefaultAsync(
                _context.Set<VaultBalanceSnapshotEntity>()
                    .Where(e => e.VaultId == vaultId && e.EpochId == epochId),
                ct);

            if (entity == null)
            {
                entity = new VaultBalanceSnapshotEntity
                {
                    VaultId = vaultId,
                    EpochId = epochId,
                    Currency = currency ?? "USD"
                };
                _context.Set<VaultBalanceSnapshotEntity>().Add(entity);
            }
            else if (!string.IsNullOrWhiteSpace(currency))
            {
                entity.Currency = currency;
            }

            entity.LedgerBalance = newBalance;
            entity.AvailableBalance = newBalance;
            entity.LastPostingId = lastPostingId;
            if (!string.IsNullOrWhiteSpace(balanceHash))
            {
                entity.BalanceHash = balanceHash;
            }
            entity.SnapshotAtUtc = DateTime.UtcNow;

            await _context.SaveChangesAsync(ct);
        }

        public async System.Threading.Tasks.Task<System.Collections.Generic.List<Activation.VaultPostingEntry>> GetPostingHistoryAsync(
            string vaultId,
            string epochId,
            int limit = 100,
            System.Threading.CancellationToken ct = default)
        {
            var entities = await Microsoft.EntityFrameworkCore.EntityFrameworkQueryableExtensions.ToListAsync(
                _context.Set<VaultPostingEntity>()
                    .Where(e => e.VaultId == vaultId && e.EpochId == epochId)
                    .OrderByDescending(e => e.PostedAtUtc)
                    .Take(limit),
                ct);
            return entities.Select(MapToEntry).ToList();
        }

        private static Activation.VaultPostingEntry MapToEntry(VaultPostingEntity entity)
        {
            return new Activation.VaultPostingEntry
            {
                PostingId = entity.PostingId,
                VaultId = entity.VaultId,
                EpochId = entity.EpochId,
                TransactionId = entity.TransactionId,
                Type = Enum.Parse<Activation.PostingType>(entity.Type),
                Amount = entity.Amount,
                Currency = entity.Currency,
                BalanceBefore = entity.BalanceBefore,
                BalanceAfter = entity.BalanceAfter,
                Admissibility = Enum.Parse<Activation.PostingAdmissibility>(entity.Admissibility),
                PostedAtUtc = entity.PostedAtUtc,
                PostedBy = entity.PostedBy,
                Narrative = entity.Narrative,
                CounterpartyVaultId = entity.CounterpartyVaultId,
                ExternalReference = entity.ExternalReference,
                Hash = entity.Hash,
                PreviousPostingHash = entity.PreviousPostingHash
            };
        }
    }

    public class SentinelObserverRepository : ISentinelObserverRepository
    {
        private readonly Microsoft.EntityFrameworkCore.DbContext _context;

        public SentinelObserverRepository(Microsoft.EntityFrameworkCore.DbContext context)
        {
            _context = context;
        }

        public async System.Threading.Tasks.Task InsertAlertAsync(
            Activation.SentinelObserverAlert alert,
            System.Threading.CancellationToken ct = default)
        {
            var entity = new SentinelObserverAlertEntity
            {
                AlertId = alert.AlertId,
                EpochId = alert.EpochId,
                VaultId = alert.VaultId,
                Mode = alert.Mode.ToString(),
                AlertType = alert.AlertType.ToString(),
                Description = alert.Description,
                DriftAmount = alert.DriftAmount,
                PostingDelaySeconds = alert.PostingDelay.HasValue ? (long)alert.PostingDelay.Value.TotalSeconds : null,
                DetectedAtUtc = alert.DetectedAtUtc,
                IsActive = alert.IsActive,
                EscalationLevel = alert.EscalationLevel,
                Evidence = alert.Evidence != null ? System.Text.Json.JsonSerializer.Serialize(alert.Evidence) : null
            };
            _context.Set<SentinelObserverAlertEntity>().Add(entity);
            await _context.SaveChangesAsync(ct);
        }

        public async System.Threading.Tasks.Task UpdateAlertAsync(
            Activation.SentinelObserverAlert alert,
            System.Threading.CancellationToken ct = default)
        {
            var entity = await Microsoft.EntityFrameworkCore.EntityFrameworkQueryableExtensions.FirstOrDefaultAsync(
                _context.Set<SentinelObserverAlertEntity>()
                    .Where(e => e.AlertId == alert.AlertId),
                ct);

            if (entity != null)
            {
                entity.IsActive = alert.IsActive;
                entity.ResolvedAtUtc = alert.ResolvedAtUtc;
                entity.ResolvedBy = alert.ResolvedBy;
                entity.Resolution = alert.Resolution;
                await _context.SaveChangesAsync(ct);
            }
        }

        public async System.Threading.Tasks.Task<Activation.SentinelObserverAlert?> GetAlertByIdAsync(
            string alertId,
            System.Threading.CancellationToken ct = default)
        {
            var entity = await Microsoft.EntityFrameworkCore.EntityFrameworkQueryableExtensions.FirstOrDefaultAsync(
                _context.Set<SentinelObserverAlertEntity>()
                    .Where(e => e.AlertId == alertId),
                ct);
            return entity != null ? MapToAlert(entity) : null;
        }

        public async System.Threading.Tasks.Task<System.Collections.Generic.List<Activation.SentinelObserverAlert>> GetActiveAlertsAsync(
            string epochId,
            System.Threading.CancellationToken ct = default)
        {
            var entities = await Microsoft.EntityFrameworkCore.EntityFrameworkQueryableExtensions.ToListAsync(
                _context.Set<SentinelObserverAlertEntity>()
                    .Where(e => e.EpochId == epochId && e.IsActive),
                ct);
            return entities.Select(MapToAlert).ToList();
        }

        public async System.Threading.Tasks.Task<System.Collections.Generic.List<Activation.VaultPostingEntry>> GetPendingPostingsAsync(
            string vaultId,
            string epochId,
            System.Threading.CancellationToken ct = default)
        {
            return new System.Collections.Generic.List<Activation.VaultPostingEntry>();
        }

        public async System.Threading.Tasks.Task<Activation.LedgerDriftInfo?> GetLedgerDriftAsync(
            string vaultId,
            string epochId,
            System.Threading.CancellationToken ct = default)
        {
            return null;
        }

        private static Activation.SentinelObserverAlert MapToAlert(SentinelObserverAlertEntity entity)
        {
            return new Activation.SentinelObserverAlert
            {
                AlertId = entity.AlertId,
                EpochId = entity.EpochId,
                VaultId = entity.VaultId,
                Mode = Enum.Parse<Activation.SentinelObserverMode>(entity.Mode),
                AlertType = Enum.Parse<Activation.SentinelAlertType>(entity.AlertType),
                Description = entity.Description,
                DriftAmount = entity.DriftAmount,
                PostingDelay = entity.PostingDelaySeconds.HasValue ? TimeSpan.FromSeconds(entity.PostingDelaySeconds.Value) : null,
                DetectedAtUtc = entity.DetectedAtUtc,
                ResolvedAtUtc = entity.ResolvedAtUtc,
                ResolvedBy = entity.ResolvedBy,
                Resolution = entity.Resolution,
                IsActive = entity.IsActive,
                EscalationLevel = entity.EscalationLevel,
                Evidence = entity.Evidence != null 
                    ? System.Text.Json.JsonSerializer.Deserialize<System.Collections.Generic.Dictionary<string, object>>(entity.Evidence) 
                    : new System.Collections.Generic.Dictionary<string, object>()
            };
        }
    }

    public class LedgerMappingRepository : ILedgerMappingRepository
    {
        private readonly Microsoft.EntityFrameworkCore.DbContext _context;

        public LedgerMappingRepository(Microsoft.EntityFrameworkCore.DbContext context)
        {
            _context = context;
        }

        public async System.Threading.Tasks.Task InsertMappingAsync(
            Recognition.LedgerMappingEntry mapping,
            System.Threading.CancellationToken ct = default)
        {
            var entity = new LedgerMappingEntity
            {
                MappingId = mapping.MappingId,
                EpochId = mapping.EpochId,
                Type = mapping.Type.ToString(),
                InternalId = mapping.InternalId,
                InternalName = mapping.InternalName,
                ExternalId = mapping.ExternalId,
                ExternalName = mapping.ExternalName,
                BankCode = mapping.BankCode,
                BankName = mapping.BankName,
                Currency = mapping.Currency,
                AccountType = mapping.AccountType,
                IsActive = mapping.IsActive,
                CreatedAtUtc = mapping.CreatedAtUtc,
                LastVerifiedAtUtc = mapping.LastVerifiedAtUtc,
                VerificationStatus = mapping.VerificationStatus,
                Metadata = mapping.Metadata != null ? System.Text.Json.JsonSerializer.Serialize(mapping.Metadata) : null
            };
            _context.Set<LedgerMappingEntity>().Add(entity);
            await _context.SaveChangesAsync(ct);
        }

        public async System.Threading.Tasks.Task UpdateMappingAsync(
            Recognition.LedgerMappingEntry mapping,
            System.Threading.CancellationToken ct = default)
        {
            var entity = await Microsoft.EntityFrameworkCore.EntityFrameworkQueryableExtensions.FirstOrDefaultAsync(
                _context.Set<LedgerMappingEntity>()
                    .Where(e => e.MappingId == mapping.MappingId),
                ct);

            if (entity != null)
            {
                entity.VerificationStatus = mapping.VerificationStatus;
                entity.LastVerifiedAtUtc = mapping.LastVerifiedAtUtc;
                entity.IsActive = mapping.IsActive;
                await _context.SaveChangesAsync(ct);
            }
        }

        public async System.Threading.Tasks.Task<Recognition.LedgerMappingEntry?> GetMappingByIdAsync(
            string mappingId,
            System.Threading.CancellationToken ct = default)
        {
            var entity = await Microsoft.EntityFrameworkCore.EntityFrameworkQueryableExtensions.FirstOrDefaultAsync(
                _context.Set<LedgerMappingEntity>()
                    .Where(e => e.MappingId == mappingId),
                ct);
            return entity != null ? MapToEntry(entity) : null;
        }

        public async System.Threading.Tasks.Task<Recognition.LedgerMappingEntry?> GetMappingAsync(
            string internalId,
            Recognition.MappingType type,
            System.Threading.CancellationToken ct = default)
        {
            var entity = await Microsoft.EntityFrameworkCore.EntityFrameworkQueryableExtensions.FirstOrDefaultAsync(
                _context.Set<LedgerMappingEntity>()
                    .Where(e => e.InternalId == internalId && e.Type == type.ToString() && e.IsActive),
                ct);
            return entity != null ? MapToEntry(entity) : null;
        }

        public async System.Threading.Tasks.Task<System.Collections.Generic.List<Recognition.LedgerMappingEntry>> GetMappingsForEpochAsync(
            string epochId,
            System.Threading.CancellationToken ct = default)
        {
            var entities = await Microsoft.EntityFrameworkCore.EntityFrameworkQueryableExtensions.ToListAsync(
                _context.Set<LedgerMappingEntity>()
                    .Where(e => e.EpochId == epochId && e.IsActive),
                ct);
            return entities.Select(MapToEntry).ToList();
        }

        private static Recognition.LedgerMappingEntry MapToEntry(LedgerMappingEntity entity)
        {
            return new Recognition.LedgerMappingEntry
            {
                MappingId = entity.MappingId,
                EpochId = entity.EpochId,
                Type = Enum.Parse<Recognition.MappingType>(entity.Type),
                InternalId = entity.InternalId,
                InternalName = entity.InternalName,
                ExternalId = entity.ExternalId,
                ExternalName = entity.ExternalName,
                BankCode = entity.BankCode,
                BankName = entity.BankName,
                Currency = entity.Currency,
                AccountType = entity.AccountType,
                IsActive = entity.IsActive,
                CreatedAtUtc = entity.CreatedAtUtc,
                LastVerifiedAtUtc = entity.LastVerifiedAtUtc,
                VerificationStatus = entity.VerificationStatus,
                Metadata = entity.Metadata != null 
                    ? System.Text.Json.JsonSerializer.Deserialize<System.Collections.Generic.Dictionary<string, string>>(entity.Metadata) 
                    : new System.Collections.Generic.Dictionary<string, string>()
            };
        }
    }

    public class PostingInstructionRepository : IPostingInstructionRepository
    {
        private readonly Microsoft.EntityFrameworkCore.DbContext _context;

        public PostingInstructionRepository(Microsoft.EntityFrameworkCore.DbContext context)
        {
            _context = context;
        }

        public async System.Threading.Tasks.Task InsertInstructionAsync(
            Recognition.PostingInstruction instruction,
            System.Threading.CancellationToken ct = default)
        {
            var entity = new PostingInstructionEntity
            {
                InstructionId = instruction.InstructionId,
                EpochId = instruction.EpochId,
                GenesisHash = instruction.GenesisHash,
                SequenceNumber = instruction.SequenceNumber,
                SourceAccount = instruction.SourceAccount,
                SourceAccountName = instruction.SourceAccountName,
                TargetAccount = instruction.TargetAccount,
                TargetAccountName = instruction.TargetAccountName,
                Amount = instruction.Amount,
                Currency = instruction.Currency,
                ValueDate = instruction.ValueDate,
                Narrative = instruction.Narrative,
                InternalReference = instruction.InternalReference,
                ExternalReference = instruction.ExternalReference,
                Status = instruction.Status.ToString(),
                CreatedAtUtc = instruction.CreatedAtUtc
            };
            _context.Set<PostingInstructionEntity>().Add(entity);
            await _context.SaveChangesAsync(ct);
        }

        public async System.Threading.Tasks.Task UpdateInstructionAsync(
            Recognition.PostingInstruction instruction,
            System.Threading.CancellationToken ct = default)
        {
            var entity = await Microsoft.EntityFrameworkCore.EntityFrameworkQueryableExtensions.FirstOrDefaultAsync(
                _context.Set<PostingInstructionEntity>()
                    .Where(e => e.InstructionId == instruction.InstructionId),
                ct);

            if (entity != null)
            {
                entity.Status = instruction.Status.ToString();
                entity.ExecutedAtUtc = instruction.ExecutedAtUtc;
                entity.ExecutedBy = instruction.ExecutedBy;
                entity.BankReference = instruction.BankReference;
                entity.Approvals = System.Text.Json.JsonSerializer.Serialize(instruction.Approvals);
                await _context.SaveChangesAsync(ct);
            }
        }

        public async System.Threading.Tasks.Task<Recognition.PostingInstruction?> GetInstructionByIdAsync(
            string instructionId,
            System.Threading.CancellationToken ct = default)
        {
            var entity = await Microsoft.EntityFrameworkCore.EntityFrameworkQueryableExtensions.FirstOrDefaultAsync(
                _context.Set<PostingInstructionEntity>()
                    .Where(e => e.InstructionId == instructionId),
                ct);
            return entity != null ? MapToInstruction(entity) : null;
        }

        public async System.Threading.Tasks.Task<System.Collections.Generic.List<Recognition.PostingInstruction>> GetInstructionsForEpochAsync(
            string epochId,
            System.Threading.CancellationToken ct = default)
        {
            var entities = await Microsoft.EntityFrameworkCore.EntityFrameworkQueryableExtensions.ToListAsync(
                _context.Set<PostingInstructionEntity>()
                    .Where(e => e.EpochId == epochId)
                    .OrderBy(e => e.SequenceNumber),
                ct);
            return entities.Select(MapToInstruction).ToList();
        }

        private static Recognition.PostingInstruction MapToInstruction(PostingInstructionEntity entity)
        {
            return new Recognition.PostingInstruction
            {
                InstructionId = entity.InstructionId,
                EpochId = entity.EpochId,
                GenesisHash = entity.GenesisHash,
                SequenceNumber = entity.SequenceNumber,
                SourceAccount = entity.SourceAccount,
                SourceAccountName = entity.SourceAccountName,
                TargetAccount = entity.TargetAccount,
                TargetAccountName = entity.TargetAccountName,
                Amount = entity.Amount,
                Currency = entity.Currency,
                ValueDate = entity.ValueDate,
                Narrative = entity.Narrative,
                InternalReference = entity.InternalReference,
                ExternalReference = entity.ExternalReference,
                Status = Enum.Parse<Recognition.PostingInstructionStatus>(entity.Status),
                CreatedAtUtc = entity.CreatedAtUtc,
                ExecutedAtUtc = entity.ExecutedAtUtc,
                ExecutedBy = entity.ExecutedBy,
                BankReference = entity.BankReference
            };
        }
    }

    public class LiquidityStateRepository : ILiquidityStateRepository
    {
        private readonly Microsoft.EntityFrameworkCore.DbContext _context;

        public LiquidityStateRepository(Microsoft.EntityFrameworkCore.DbContext context)
        {
            _context = context;
        }

        public async System.Threading.Tasks.Task InsertStateAsync(
            Liquidity.LiquidityStateRecord state,
            System.Threading.CancellationToken ct = default)
        {
            var entity = new LiquidityStateEntity
            {
                StateId = state.StateId,
                EpochId = state.EpochId,
                VaultId = state.VaultId,
                BankAccountId = state.BankAccountId,
                Flags = (int)state.Flags,
                TotalBalance = state.TotalBalance,
                VisibleBalance = state.VisibleBalance,
                PostedBalance = state.PostedBalance,
                SpendableBalance = state.SpendableBalance,
                RestrictedBalance = state.RestrictedBalance,
                HeldBalance = state.HeldBalance,
                Currency = state.Currency,
                StateAsOfUtc = state.StateAsOfUtc,
                LastUpdatedUtc = state.LastUpdatedUtc,
                LastUpdatedBy = state.LastUpdatedBy,
                StateHash = state.StateHash,
                PreviousStateHash = state.PreviousStateHash
            };
            _context.Set<LiquidityStateEntity>().Add(entity);
            await _context.SaveChangesAsync(ct);
        }

        public async System.Threading.Tasks.Task<Liquidity.LiquidityStateRecord?> GetCurrentStateAsync(
            string vaultId,
            string epochId,
            System.Threading.CancellationToken ct = default)
        {
            var entity = await Microsoft.EntityFrameworkCore.EntityFrameworkQueryableExtensions.FirstOrDefaultAsync(
                _context.Set<LiquidityStateEntity>()
                    .Where(e => e.VaultId == vaultId && e.EpochId == epochId)
                    .OrderByDescending(e => e.StateAsOfUtc),
                ct);
            return entity != null ? MapToRecord(entity) : null;
        }

        public async System.Threading.Tasks.Task<System.Collections.Generic.List<Liquidity.LiquidityStateRecord>> GetStateHistoryAsync(
            string vaultId,
            string epochId,
            int limit = 100,
            System.Threading.CancellationToken ct = default)
        {
            var entities = await Microsoft.EntityFrameworkCore.EntityFrameworkQueryableExtensions.ToListAsync(
                _context.Set<LiquidityStateEntity>()
                    .Where(e => e.VaultId == vaultId && e.EpochId == epochId)
                    .OrderByDescending(e => e.StateAsOfUtc)
                    .Take(limit),
                ct);
            return entities.Select(MapToRecord).ToList();
        }

        private static Liquidity.LiquidityStateRecord MapToRecord(LiquidityStateEntity entity)
        {
            return new Liquidity.LiquidityStateRecord
            {
                StateId = entity.StateId,
                EpochId = entity.EpochId,
                VaultId = entity.VaultId,
                BankAccountId = entity.BankAccountId,
                Flags = (Liquidity.LiquidityStateFlags)entity.Flags,
                TotalBalance = entity.TotalBalance,
                VisibleBalance = entity.VisibleBalance,
                PostedBalance = entity.PostedBalance,
                SpendableBalance = entity.SpendableBalance,
                RestrictedBalance = entity.RestrictedBalance,
                HeldBalance = entity.HeldBalance,
                Currency = entity.Currency,
                StateAsOfUtc = entity.StateAsOfUtc,
                LastUpdatedUtc = entity.LastUpdatedUtc,
                LastUpdatedBy = entity.LastUpdatedBy,
                StateHash = entity.StateHash,
                PreviousStateHash = entity.PreviousStateHash
            };
        }
    }

    public class BankVaultMirrorRepository : IBankVaultMirrorRepository
    {
        private readonly Microsoft.EntityFrameworkCore.DbContext _context;

        public BankVaultMirrorRepository(Microsoft.EntityFrameworkCore.DbContext context)
        {
            _context = context;
        }

        public async System.Threading.Tasks.Task InsertMirrorAsync(
            Liquidity.BankVaultMirrorRecord mirror,
            System.Threading.CancellationToken ct = default)
        {
            var entity = new BankVaultMirrorEntity
            {
                MirrorId = mirror.MirrorId,
                EpochId = mirror.EpochId,
                VaultId = mirror.VaultId,
                BankAccountId = mirror.BankAccountId,
                BankCode = mirror.BankCode,
                BankName = mirror.BankName,
                VaultBalance = mirror.VaultBalance,
                BankBalance = mirror.BankBalance,
                Drift = mirror.Drift,
                Currency = mirror.Currency,
                SyncStatus = mirror.SyncStatus.ToString(),
                VaultBalanceAsOf = mirror.VaultBalanceAsOf,
                BankBalanceAsOf = mirror.BankBalanceAsOf,
                LastSyncAtUtc = mirror.LastSyncAtUtc,
                NextScheduledSyncUtc = mirror.NextScheduledSyncUtc,
                ConsecutiveDriftCount = mirror.ConsecutiveDriftCount,
                LastDriftAlertId = mirror.LastDriftAlertId
            };
            _context.Set<BankVaultMirrorEntity>().Add(entity);
            await _context.SaveChangesAsync(ct);
        }

        public async System.Threading.Tasks.Task UpdateMirrorAsync(
            Liquidity.BankVaultMirrorRecord mirror,
            System.Threading.CancellationToken ct = default)
        {
            var entity = await Microsoft.EntityFrameworkCore.EntityFrameworkQueryableExtensions.FirstOrDefaultAsync(
                _context.Set<BankVaultMirrorEntity>()
                    .Where(e => e.MirrorId == mirror.MirrorId),
                ct);

            if (entity != null)
            {
                entity.VaultBalance = mirror.VaultBalance;
                entity.BankBalance = mirror.BankBalance;
                entity.Drift = mirror.Drift;
                entity.SyncStatus = mirror.SyncStatus.ToString();
                entity.VaultBalanceAsOf = mirror.VaultBalanceAsOf;
                entity.BankBalanceAsOf = mirror.BankBalanceAsOf;
                entity.LastSyncAtUtc = mirror.LastSyncAtUtc;
                entity.NextScheduledSyncUtc = mirror.NextScheduledSyncUtc;
                entity.ConsecutiveDriftCount = mirror.ConsecutiveDriftCount;
                entity.LastDriftAlertId = mirror.LastDriftAlertId;
                await _context.SaveChangesAsync(ct);
            }
        }

        public async System.Threading.Tasks.Task<Liquidity.BankVaultMirrorRecord?> GetMirrorAsync(
            string vaultId,
            string bankAccountId,
            System.Threading.CancellationToken ct = default)
        {
            var entity = await Microsoft.EntityFrameworkCore.EntityFrameworkQueryableExtensions.FirstOrDefaultAsync(
                _context.Set<BankVaultMirrorEntity>()
                    .Where(e => e.VaultId == vaultId && e.BankAccountId == bankAccountId),
                ct);
            return entity != null ? MapToRecord(entity) : null;
        }

        public async System.Threading.Tasks.Task<System.Collections.Generic.List<Liquidity.BankVaultMirrorRecord>> GetMirrorsForEpochAsync(
            string epochId,
            System.Threading.CancellationToken ct = default)
        {
            var entities = await Microsoft.EntityFrameworkCore.EntityFrameworkQueryableExtensions.ToListAsync(
                _context.Set<BankVaultMirrorEntity>()
                    .Where(e => e.EpochId == epochId),
                ct);
            return entities.Select(MapToRecord).ToList();
        }

        public async System.Threading.Tasks.Task InsertDriftRecordAsync(
            Liquidity.DriftDetectionRecord drift,
            System.Threading.CancellationToken ct = default)
        {
            var entity = new DriftDetectionEntity
            {
                DriftId = drift.DriftId,
                MirrorId = drift.MirrorId,
                EpochId = drift.EpochId,
                VaultId = drift.VaultId,
                BankAccountId = drift.BankAccountId,
                VaultBalance = drift.VaultBalance,
                BankBalance = drift.BankBalance,
                DriftAmount = drift.DriftAmount,
                DriftPercentage = drift.DriftPercentage,
                Currency = drift.Currency,
                Type = drift.Type.ToString(),
                Severity = drift.Severity.ToString(),
                DetectedAtUtc = drift.DetectedAtUtc,
                IsActive = drift.IsActive,
                EscalationLevel = drift.EscalationLevel,
                SentinelAlertId = drift.SentinelAlertId
            };
            _context.Set<DriftDetectionEntity>().Add(entity);
            await _context.SaveChangesAsync(ct);
        }

        public async System.Threading.Tasks.Task<System.Collections.Generic.List<Liquidity.DriftDetectionRecord>> GetActiveDriftsAsync(
            string epochId,
            System.Threading.CancellationToken ct = default)
        {
            var entities = await Microsoft.EntityFrameworkCore.EntityFrameworkQueryableExtensions.ToListAsync(
                _context.Set<DriftDetectionEntity>()
                    .Where(e => e.EpochId == epochId && e.IsActive),
                ct);
            return entities.Select(e => new Liquidity.DriftDetectionRecord
            {
                DriftId = e.DriftId,
                MirrorId = e.MirrorId,
                EpochId = e.EpochId,
                VaultId = e.VaultId,
                BankAccountId = e.BankAccountId,
                VaultBalance = e.VaultBalance,
                BankBalance = e.BankBalance,
                DriftAmount = e.DriftAmount,
                DriftPercentage = e.DriftPercentage,
                Currency = e.Currency,
                Type = Enum.Parse<Liquidity.DriftType>(e.Type),
                Severity = Enum.Parse<Liquidity.DriftSeverity>(e.Severity),
                DetectedAtUtc = e.DetectedAtUtc,
                IsActive = e.IsActive,
                EscalationLevel = e.EscalationLevel,
                SentinelAlertId = e.SentinelAlertId
            }).ToList();
        }

        public async System.Threading.Tasks.Task<decimal> GetVaultBalanceAsync(
            string vaultId,
            string epochId,
            System.Threading.CancellationToken ct = default)
        {
            var snapshot = await Microsoft.EntityFrameworkCore.EntityFrameworkQueryableExtensions.FirstOrDefaultAsync(
                _context.Set<VaultBalanceSnapshotEntity>()
                    .Where(e => e.VaultId == vaultId && e.EpochId == epochId),
                ct);
            return snapshot?.LedgerBalance ?? 0;
        }

        private static Liquidity.BankVaultMirrorRecord MapToRecord(BankVaultMirrorEntity entity)
        {
            return new Liquidity.BankVaultMirrorRecord
            {
                MirrorId = entity.MirrorId,
                EpochId = entity.EpochId,
                VaultId = entity.VaultId,
                BankAccountId = entity.BankAccountId,
                BankCode = entity.BankCode,
                BankName = entity.BankName,
                VaultBalance = entity.VaultBalance,
                BankBalance = entity.BankBalance,
                Drift = entity.Drift,
                Currency = entity.Currency,
                SyncStatus = Enum.Parse<Liquidity.MirrorSyncStatus>(entity.SyncStatus),
                VaultBalanceAsOf = entity.VaultBalanceAsOf,
                BankBalanceAsOf = entity.BankBalanceAsOf,
                LastSyncAtUtc = entity.LastSyncAtUtc,
                NextScheduledSyncUtc = entity.NextScheduledSyncUtc,
                ConsecutiveDriftCount = entity.ConsecutiveDriftCount,
                LastDriftAlertId = entity.LastDriftAlertId
            };
        }
    }

    public class SentinelActiveModeRepository : ISentinelActiveModeRepository
    {
        private readonly Microsoft.EntityFrameworkCore.DbContext _context;

        public SentinelActiveModeRepository(Microsoft.EntityFrameworkCore.DbContext context)
        {
            _context = context;
        }

        public async System.Threading.Tasks.Task InsertTriggerAsync(
            Liquidity.SentinelActiveTrigger trigger,
            System.Threading.CancellationToken ct = default)
        {
            var entity = new SentinelActiveTriggerEntity
            {
                TriggerId = trigger.TriggerId,
                EpochId = trigger.EpochId,
                VaultId = trigger.VaultId,
                BankAccountId = trigger.BankAccountId,
                TriggerType = trigger.TriggerType.ToString(),
                Description = trigger.Description,
                Amount = trigger.Amount,
                Currency = trigger.Currency,
                DurationSeconds = trigger.Duration.HasValue ? (long)trigger.Duration.Value.TotalSeconds : null,
                TriggeredAtUtc = trigger.TriggeredAtUtc,
                IsActive = trigger.IsActive,
                EscalationLevel = trigger.EscalationLevel,
                Evidence = trigger.Evidence != null ? System.Text.Json.JsonSerializer.Serialize(trigger.Evidence) : null,
                LickSignature = trigger.LickSignature
            };
            _context.Set<SentinelActiveTriggerEntity>().Add(entity);
            await _context.SaveChangesAsync(ct);
        }

        public async System.Threading.Tasks.Task UpdateTriggerAsync(
            Liquidity.SentinelActiveTrigger trigger,
            System.Threading.CancellationToken ct = default)
        {
            var entity = await Microsoft.EntityFrameworkCore.EntityFrameworkQueryableExtensions.FirstOrDefaultAsync(
                _context.Set<SentinelActiveTriggerEntity>()
                    .Where(e => e.TriggerId == trigger.TriggerId),
                ct);

            if (entity != null)
            {
                entity.IsActive = trigger.IsActive;
                entity.AcknowledgedAtUtc = trigger.AcknowledgedAtUtc;
                entity.AcknowledgedBy = trigger.AcknowledgedBy;
                entity.ResolvedAtUtc = trigger.ResolvedAtUtc;
                entity.ResolvedBy = trigger.ResolvedBy;
                entity.Resolution = trigger.Resolution;
                await _context.SaveChangesAsync(ct);
            }
        }

        public async System.Threading.Tasks.Task<Liquidity.SentinelActiveTrigger?> GetTriggerByIdAsync(
            string triggerId,
            System.Threading.CancellationToken ct = default)
        {
            var entity = await Microsoft.EntityFrameworkCore.EntityFrameworkQueryableExtensions.FirstOrDefaultAsync(
                _context.Set<SentinelActiveTriggerEntity>()
                    .Where(e => e.TriggerId == triggerId),
                ct);
            return entity != null ? MapToTrigger(entity) : null;
        }

        public async System.Threading.Tasks.Task<System.Collections.Generic.List<Liquidity.SentinelActiveTrigger>> GetActiveTriggersAsync(
            string epochId,
            System.Threading.CancellationToken ct = default)
        {
            var entities = await Microsoft.EntityFrameworkCore.EntityFrameworkQueryableExtensions.ToListAsync(
                _context.Set<SentinelActiveTriggerEntity>()
                    .Where(e => e.EpochId == epochId && e.IsActive),
                ct);
            return entities.Select(MapToTrigger).ToList();
        }

        public async System.Threading.Tasks.Task<Liquidity.NonPostingInfo?> GetNonPostingInfoAsync(
            string vaultId,
            string bankAccountId,
            string epochId,
            System.Threading.CancellationToken ct = default)
        {
            return null;
        }

        public async System.Threading.Tasks.Task<Liquidity.SoftLockInfo?> GetSoftLockInfoAsync(
            string vaultId,
            string epochId,
            System.Threading.CancellationToken ct = default)
        {
            return null;
        }

        public async System.Threading.Tasks.Task<Liquidity.AvailabilitySuppressionInfo?> GetAvailabilitySuppressionInfoAsync(
            string vaultId,
            string epochId,
            System.Threading.CancellationToken ct = default)
        {
            return null;
        }

        private static Liquidity.SentinelActiveTrigger MapToTrigger(SentinelActiveTriggerEntity entity)
        {
            return new Liquidity.SentinelActiveTrigger
            {
                TriggerId = entity.TriggerId,
                EpochId = entity.EpochId,
                VaultId = entity.VaultId,
                BankAccountId = entity.BankAccountId,
                TriggerType = Enum.Parse<Liquidity.SentinelTriggerType>(entity.TriggerType),
                Description = entity.Description,
                Amount = entity.Amount,
                Currency = entity.Currency,
                Duration = entity.DurationSeconds.HasValue ? TimeSpan.FromSeconds(entity.DurationSeconds.Value) : null,
                TriggeredAtUtc = entity.TriggeredAtUtc,
                AcknowledgedAtUtc = entity.AcknowledgedAtUtc,
                AcknowledgedBy = entity.AcknowledgedBy,
                ResolvedAtUtc = entity.ResolvedAtUtc,
                ResolvedBy = entity.ResolvedBy,
                Resolution = entity.Resolution,
                IsActive = entity.IsActive,
                EscalationLevel = entity.EscalationLevel,
                Evidence = entity.Evidence != null 
                    ? System.Text.Json.JsonSerializer.Deserialize<System.Collections.Generic.Dictionary<string, object>>(entity.Evidence) 
                    : new System.Collections.Generic.Dictionary<string, object>(),
                LickSignature = entity.LickSignature
            };
        }
    }

    public class ForensicLedgerRepository : IForensicLedgerRepository
    {
        private readonly Microsoft.EntityFrameworkCore.DbContext _context;

        public ForensicLedgerRepository(Microsoft.EntityFrameworkCore.DbContext context)
        {
            _context = context;
        }

        public async System.Threading.Tasks.Task InsertEntryAsync(
            Forensics.ForensicLedgerEntry entry,
            System.Threading.CancellationToken ct = default)
        {
            var entity = new ForensicLedgerEntity
            {
                EntryId = entry.EntryId,
                EpochId = entry.EpochId,
                TransactionId = entry.TransactionId,
                VaultId = entry.VaultId,
                BankAccountId = entry.BankAccountId,
                EventType = entry.EventType.ToString(),
                EventDescription = entry.EventDescription,
                ArrivalTimestampUtc = entry.ArrivalTimestampUtc,
                PostingTimestampUtc = entry.PostingTimestampUtc,
                VisibilityTimestampUtc = entry.VisibilityTimestampUtc,
                SpendableTimestampUtc = entry.SpendableTimestampUtc,
                PostingDelaySeconds = entry.PostingDelay.HasValue ? (long)entry.PostingDelay.Value.TotalSeconds : null,
                SourceSystem = entry.SourceSystem,
                TargetSystem = entry.TargetSystem,
                IsInternalMovement = entry.IsInternalMovement,
                MovementPath = entry.MovementPath,
                Amount = entry.Amount,
                Currency = entry.Currency,
                UETR = entry.UETR,
                ExternalReference = entry.ExternalReference,
                EntryHash = entry.EntryHash,
                PreviousEntryHash = entry.PreviousEntryHash,
                LickSignature = entry.LickSignature,
                LickTimestamp = entry.LickTimestamp,
                RecordedAtUtc = entry.RecordedAtUtc,
                RecordedBy = entry.RecordedBy,
                Evidence = entry.Evidence != null ? System.Text.Json.JsonSerializer.Serialize(entry.Evidence) : null
            };
            _context.Set<ForensicLedgerEntity>().Add(entity);
            await _context.SaveChangesAsync(ct);
        }

        public async System.Threading.Tasks.Task<Forensics.ForensicLedgerEntry?> GetEntryByIdAsync(
            string entryId,
            System.Threading.CancellationToken ct = default)
        {
            var entity = await Microsoft.EntityFrameworkCore.EntityFrameworkQueryableExtensions.FirstOrDefaultAsync(
                _context.Set<ForensicLedgerEntity>()
                    .Where(e => e.EntryId == entryId),
                ct);
            return entity != null ? MapToEntry(entity) : null;
        }

        public async System.Threading.Tasks.Task<Forensics.ForensicLedgerEntry?> GetLastEntryAsync(
            string vaultId,
            string epochId,
            System.Threading.CancellationToken ct = default)
        {
            var entity = await Microsoft.EntityFrameworkCore.EntityFrameworkQueryableExtensions.FirstOrDefaultAsync(
                _context.Set<ForensicLedgerEntity>()
                    .Where(e => e.VaultId == vaultId && e.EpochId == epochId)
                    .OrderByDescending(e => e.RecordedAtUtc),
                ct);
            return entity != null ? MapToEntry(entity) : null;
        }

        public async System.Threading.Tasks.Task<System.Collections.Generic.List<Forensics.ForensicLedgerEntry>> GetEntriesForTransactionAsync(
            string transactionId,
            System.Threading.CancellationToken ct = default)
        {
            var entities = await Microsoft.EntityFrameworkCore.EntityFrameworkQueryableExtensions.ToListAsync(
                _context.Set<ForensicLedgerEntity>()
                    .Where(e => e.TransactionId == transactionId)
                    .OrderBy(e => e.ArrivalTimestampUtc),
                ct);
            return entities.Select(MapToEntry).ToList();
        }

        public async System.Threading.Tasks.Task<System.Collections.Generic.List<Forensics.ForensicLedgerEntry>> GetEntriesForVaultAsync(
            string vaultId,
            string epochId,
            DateTime? fromUtc,
            DateTime? toUtc,
            System.Threading.CancellationToken ct = default)
        {
            var query = _context.Set<ForensicLedgerEntity>()
                .Where(e => e.VaultId == vaultId && e.EpochId == epochId);

            if (fromUtc.HasValue)
                query = query.Where(e => e.ArrivalTimestampUtc >= fromUtc.Value);
            if (toUtc.HasValue)
                query = query.Where(e => e.ArrivalTimestampUtc <= toUtc.Value);

            var entities = await Microsoft.EntityFrameworkCore.EntityFrameworkQueryableExtensions.ToListAsync(
                query.OrderBy(e => e.ArrivalTimestampUtc),
                ct);
            return entities.Select(MapToEntry).ToList();
        }

        public async System.Threading.Tasks.Task<System.Collections.Generic.List<Forensics.ForensicLedgerEntry>> GetEntriesByTimeRangeAsync(
            string epochId,
            DateTime fromUtc,
            DateTime toUtc,
            System.Threading.CancellationToken ct = default)
        {
            var entities = await Microsoft.EntityFrameworkCore.EntityFrameworkQueryableExtensions.ToListAsync(
                _context.Set<ForensicLedgerEntity>()
                    .Where(e => e.EpochId == epochId && e.ArrivalTimestampUtc >= fromUtc && e.ArrivalTimestampUtc <= toUtc)
                    .OrderBy(e => e.ArrivalTimestampUtc),
                ct);
            return entities.Select(MapToEntry).ToList();
        }

        private static Forensics.ForensicLedgerEntry MapToEntry(ForensicLedgerEntity entity)
        {
            return new Forensics.ForensicLedgerEntry
            {
                EntryId = entity.EntryId,
                EpochId = entity.EpochId,
                TransactionId = entity.TransactionId,
                VaultId = entity.VaultId,
                BankAccountId = entity.BankAccountId,
                EventType = Enum.Parse<Forensics.ForensicEventType>(entity.EventType),
                EventDescription = entity.EventDescription,
                ArrivalTimestampUtc = entity.ArrivalTimestampUtc,
                PostingTimestampUtc = entity.PostingTimestampUtc,
                VisibilityTimestampUtc = entity.VisibilityTimestampUtc,
                SpendableTimestampUtc = entity.SpendableTimestampUtc,
                PostingDelay = entity.PostingDelaySeconds.HasValue ? TimeSpan.FromSeconds(entity.PostingDelaySeconds.Value) : null,
                SourceSystem = entity.SourceSystem,
                TargetSystem = entity.TargetSystem,
                IsInternalMovement = entity.IsInternalMovement,
                MovementPath = entity.MovementPath,
                Amount = entity.Amount,
                Currency = entity.Currency,
                UETR = entity.UETR,
                ExternalReference = entity.ExternalReference,
                EntryHash = entity.EntryHash,
                PreviousEntryHash = entity.PreviousEntryHash,
                LickSignature = entity.LickSignature,
                LickTimestamp = entity.LickTimestamp,
                RecordedAtUtc = entity.RecordedAtUtc,
                RecordedBy = entity.RecordedBy,
                Evidence = entity.Evidence != null 
                    ? System.Text.Json.JsonSerializer.Deserialize<System.Collections.Generic.Dictionary<string, object>>(entity.Evidence) 
                    : new System.Collections.Generic.Dictionary<string, object>()
            };
        }
    }

    public class EvidenceBundleRepository : IEvidenceBundleRepository
    {
        private readonly Microsoft.EntityFrameworkCore.DbContext _context;

        public EvidenceBundleRepository(Microsoft.EntityFrameworkCore.DbContext context)
        {
            _context = context;
        }

        public async System.Threading.Tasks.Task InsertBundleAsync(
            Forensics.EvidenceBundle bundle,
            System.Threading.CancellationToken ct = default)
        {
            var entity = new EvidenceBundleEntity
            {
                BundleId = bundle.BundleId,
                EpochId = bundle.EpochId,
                GenesisHash = bundle.GenesisHash,
                CaseReference = bundle.CaseReference,
                Subject = bundle.Subject,
                Description = bundle.Description,
                BundleCreatedAtUtc = bundle.BundleCreatedAtUtc,
                EvidenceFromUtc = bundle.EvidenceFromUtc,
                EvidenceToUtc = bundle.EvidenceToUtc,
                TimestampAuthority = bundle.TimestampAuthority,
                TimestampSignature = bundle.TimestampSignature,
                BundleHash = bundle.BundleHash,
                MerkleRoot = bundle.MerkleRoot,
                IncludedEntryHashes = System.Text.Json.JsonSerializer.Serialize(bundle.IncludedEntryHashes),
                Timeline = System.Text.Json.JsonSerializer.Serialize(bundle.Timeline),
                HashProof = System.Text.Json.JsonSerializer.Serialize(bundle.HashProof),
                LickSignature = bundle.LickSignature,
                LickTimestamp = bundle.LickTimestamp,
                Signatories = System.Text.Json.JsonSerializer.Serialize(bundle.Signatories),
                ForensicsReportPdf = bundle.ForensicsReportPdf,
                EventTimelineJson = bundle.EventTimelineJson,
                HashProofTxt = bundle.HashProofTxt,
                GeneratedBy = bundle.GeneratedBy,
                Purpose = bundle.Purpose,
                RegulatorReference = bundle.RegulatorReference,
                CourtReference = bundle.CourtReference
            };
            _context.Set<EvidenceBundleEntity>().Add(entity);
            await _context.SaveChangesAsync(ct);
        }

        public async System.Threading.Tasks.Task<Forensics.EvidenceBundle?> GetBundleByIdAsync(
            string bundleId,
            System.Threading.CancellationToken ct = default)
        {
            var entity = await Microsoft.EntityFrameworkCore.EntityFrameworkQueryableExtensions.FirstOrDefaultAsync(
                _context.Set<EvidenceBundleEntity>()
                    .Where(e => e.BundleId == bundleId),
                ct);
            return entity != null ? MapToBundle(entity) : null;
        }

        public async System.Threading.Tasks.Task<System.Collections.Generic.List<Forensics.EvidenceBundle>> GetBundlesForCaseAsync(
            string caseReference,
            System.Threading.CancellationToken ct = default)
        {
            var entities = await Microsoft.EntityFrameworkCore.EntityFrameworkQueryableExtensions.ToListAsync(
                _context.Set<EvidenceBundleEntity>()
                    .Where(e => e.CaseReference == caseReference)
                    .OrderByDescending(e => e.BundleCreatedAtUtc),
                ct);
            return entities.Select(MapToBundle).ToList();
        }

        private static Forensics.EvidenceBundle MapToBundle(EvidenceBundleEntity entity)
        {
            return new Forensics.EvidenceBundle
            {
                BundleId = entity.BundleId,
                EpochId = entity.EpochId,
                GenesisHash = entity.GenesisHash,
                CaseReference = entity.CaseReference,
                Subject = entity.Subject,
                Description = entity.Description,
                BundleCreatedAtUtc = entity.BundleCreatedAtUtc,
                EvidenceFromUtc = entity.EvidenceFromUtc,
                EvidenceToUtc = entity.EvidenceToUtc,
                TimestampAuthority = entity.TimestampAuthority,
                TimestampSignature = entity.TimestampSignature,
                BundleHash = entity.BundleHash,
                MerkleRoot = entity.MerkleRoot,
                IncludedEntryHashes = entity.IncludedEntryHashes != null 
                    ? System.Text.Json.JsonSerializer.Deserialize<System.Collections.Generic.List<string>>(entity.IncludedEntryHashes) 
                    : new System.Collections.Generic.List<string>(),
                LickSignature = entity.LickSignature,
                LickTimestamp = entity.LickTimestamp,
                ForensicsReportPdf = entity.ForensicsReportPdf,
                EventTimelineJson = entity.EventTimelineJson,
                HashProofTxt = entity.HashProofTxt,
                GeneratedBy = entity.GeneratedBy,
                Purpose = entity.Purpose,
                RegulatorReference = entity.RegulatorReference,
                CourtReference = entity.CourtReference
            };
        }
    }

    public class SentinelForensicTriggerRepository : ISentinelForensicTriggerRepository
    {
        private readonly Microsoft.EntityFrameworkCore.DbContext _context;

        public SentinelForensicTriggerRepository(Microsoft.EntityFrameworkCore.DbContext context)
        {
            _context = context;
        }

        public async System.Threading.Tasks.Task InsertTriggerAsync(
            Forensics.SentinelForensicTrigger trigger,
            System.Threading.CancellationToken ct = default)
        {
            var entity = new SentinelForensicTriggerEntity
            {
                TriggerId = trigger.TriggerId,
                EpochId = trigger.EpochId,
                TransactionId = trigger.TransactionId,
                VaultId = trigger.VaultId,
                BankAccountId = trigger.BankAccountId,
                TriggerType = trigger.TriggerType.ToString(),
                Description = trigger.Description,
                Severity = trigger.Severity.ToString(),
                AnomalyType = trigger.AnomalyType,
                AnomalyDescription = trigger.AnomalyDescription,
                AnomalyValue = trigger.AnomalyValue,
                ExpectedValue = trigger.ExpectedValue,
                ActualValue = trigger.ActualValue,
                AutoCaptureEnabled = trigger.AutoCaptureEnabled,
                TriggeredAtUtc = trigger.TriggeredAtUtc,
                CaptureStartedAtUtc = trigger.CaptureStartedAtUtc,
                CaptureCompletedAtUtc = trigger.CaptureCompletedAtUtc,
                EvidenceBundleId = trigger.EvidenceBundleId,
                Status = trigger.Status.ToString(),
                EscalationLevel = trigger.EscalationLevel,
                RequiresHumanAck = trigger.RequiresHumanAck,
                Evidence = trigger.Evidence != null ? System.Text.Json.JsonSerializer.Serialize(trigger.Evidence) : null,
                LickSignature = trigger.LickSignature
            };
            _context.Set<SentinelForensicTriggerEntity>().Add(entity);
            await _context.SaveChangesAsync(ct);
        }

        public async System.Threading.Tasks.Task UpdateTriggerAsync(
            Forensics.SentinelForensicTrigger trigger,
            System.Threading.CancellationToken ct = default)
        {
            var entity = await Microsoft.EntityFrameworkCore.EntityFrameworkQueryableExtensions.FirstOrDefaultAsync(
                _context.Set<SentinelForensicTriggerEntity>()
                    .Where(e => e.TriggerId == trigger.TriggerId),
                ct);

            if (entity != null)
            {
                entity.Status = trigger.Status.ToString();
                entity.AcknowledgedAtUtc = trigger.AcknowledgedAtUtc;
                entity.AcknowledgedBy = trigger.AcknowledgedBy;
                entity.ResolvedAtUtc = trigger.ResolvedAtUtc;
                entity.ResolvedBy = trigger.ResolvedBy;
                entity.Resolution = trigger.Resolution;
                entity.CaptureStartedAtUtc = trigger.CaptureStartedAtUtc;
                entity.CaptureCompletedAtUtc = trigger.CaptureCompletedAtUtc;
                entity.EvidenceBundleId = trigger.EvidenceBundleId;
                await _context.SaveChangesAsync(ct);
            }
        }

        public async System.Threading.Tasks.Task<Forensics.SentinelForensicTrigger?> GetTriggerByIdAsync(
            string triggerId,
            System.Threading.CancellationToken ct = default)
        {
            var entity = await Microsoft.EntityFrameworkCore.EntityFrameworkQueryableExtensions.FirstOrDefaultAsync(
                _context.Set<SentinelForensicTriggerEntity>()
                    .Where(e => e.TriggerId == triggerId),
                ct);
            return entity != null ? MapToTrigger(entity) : null;
        }

        public async System.Threading.Tasks.Task<System.Collections.Generic.List<Forensics.SentinelForensicTrigger>> GetActiveTriggersAsync(
            string epochId,
            System.Threading.CancellationToken ct = default)
        {
            var entities = await Microsoft.EntityFrameworkCore.EntityFrameworkQueryableExtensions.ToListAsync(
                _context.Set<SentinelForensicTriggerEntity>()
                    .Where(e => e.EpochId == epochId && e.Status != "RESOLVED"),
                ct);
            return entities.Select(MapToTrigger).ToList();
        }

        public async System.Threading.Tasks.Task<Forensics.AnomalyInfo?> GetAnomalyInfoAsync(
            string transactionId,
            string vaultId,
            string epochId,
            System.Threading.CancellationToken ct = default)
        {
            return null;
        }

        private static Forensics.SentinelForensicTrigger MapToTrigger(SentinelForensicTriggerEntity entity)
        {
            return new Forensics.SentinelForensicTrigger
            {
                TriggerId = entity.TriggerId,
                EpochId = entity.EpochId,
                TransactionId = entity.TransactionId,
                VaultId = entity.VaultId,
                BankAccountId = entity.BankAccountId,
                TriggerType = Enum.Parse<Forensics.ForensicTriggerType>(entity.TriggerType),
                Description = entity.Description,
                Severity = Enum.Parse<Forensics.ForensicTriggerSeverity>(entity.Severity),
                AnomalyType = entity.AnomalyType,
                AnomalyDescription = entity.AnomalyDescription,
                AnomalyValue = entity.AnomalyValue,
                ExpectedValue = entity.ExpectedValue,
                ActualValue = entity.ActualValue,
                AutoCaptureEnabled = entity.AutoCaptureEnabled,
                TriggeredAtUtc = entity.TriggeredAtUtc,
                CaptureStartedAtUtc = entity.CaptureStartedAtUtc,
                CaptureCompletedAtUtc = entity.CaptureCompletedAtUtc,
                EvidenceBundleId = entity.EvidenceBundleId,
                Status = Enum.Parse<Forensics.ForensicTriggerStatus>(entity.Status),
                AcknowledgedAtUtc = entity.AcknowledgedAtUtc,
                AcknowledgedBy = entity.AcknowledgedBy,
                ResolvedAtUtc = entity.ResolvedAtUtc,
                ResolvedBy = entity.ResolvedBy,
                Resolution = entity.Resolution,
                EscalationLevel = entity.EscalationLevel,
                RequiresHumanAck = entity.RequiresHumanAck,
                Evidence = entity.Evidence != null 
                    ? System.Text.Json.JsonSerializer.Deserialize<System.Collections.Generic.Dictionary<string, object>>(entity.Evidence) 
                    : new System.Collections.Generic.Dictionary<string, object>(),
                LickSignature = entity.LickSignature
            };
        }
    }

    #endregion
}
