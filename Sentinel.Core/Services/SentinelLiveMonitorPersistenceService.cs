using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Entities;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Sentinel.Core.Models;

namespace Sentinel.Core.Services;

/// <summary>
/// Service for persisting Sentinel Live Monitor state, alerts, artifacts, and recoveries to the database.
/// Per 06_Sentinel_Live_Monitor.txt blueprint specification.
/// </summary>
public interface ISentinelLiveMonitorPersistenceService
{
    Task SaveStateAsync(SentinelMonitorState state, SentinelLiveMonitorConfig config, CancellationToken cancellationToken = default);
    Task<SentinelMonitorState?> LoadLatestStateAsync(CancellationToken cancellationToken = default);
    Task SaveAlertAsync(ActiveAlert alert, CancellationToken cancellationToken = default);
    Task UpdateAlertAsync(ActiveAlert alert, CancellationToken cancellationToken = default);
    Task<List<ActiveAlert>> GetActiveAlertsAsync(CancellationToken cancellationToken = default);
    Task<ActiveAlert?> GetAlertByIdAsync(Guid alertId, CancellationToken cancellationToken = default);
    Task SaveArtifactAsync(EvidenceArtifact artifact, CancellationToken cancellationToken = default);
    Task<List<EvidenceArtifact>> GetArtifactsByCorrelationIdAsync(string correlationId, CancellationToken cancellationToken = default);
    Task<List<EvidenceArtifact>> GetArtifactsByTypeAsync(EvidenceArtifactType type, DateTime? fromDate = null, DateTime? toDate = null, CancellationToken cancellationToken = default);
    Task SaveRecoveryAsync(RecoveryState recovery, CancellationToken cancellationToken = default);
    Task UpdateRecoveryAsync(RecoveryState recovery, CancellationToken cancellationToken = default);
    Task<RecoveryState?> GetRecoveryByIdAsync(Guid recoveryId, CancellationToken cancellationToken = default);
    Task<List<RecoveryState>> GetRecoveriesByConditionAsync(AlertCondition condition, CancellationToken cancellationToken = default);
    Task SaveDownstreamSystemAsync(DownstreamSystem system, CancellationToken cancellationToken = default);
    Task<List<DownstreamSystem>> GetDownstreamSystemsAsync(CancellationToken cancellationToken = default);
    Task SaveAuthorityChainLinkAsync(AuthorityChainLink link, string chainId, CancellationToken cancellationToken = default);
    Task<List<AuthorityChainLink>> GetAuthorityChainLinksAsync(string chainId, CancellationToken cancellationToken = default);
}

/// <summary>
/// Implementation of the Sentinel Live Monitor persistence service using Entity Framework.
/// </summary>
public class SentinelLiveMonitorPersistenceService : ISentinelLiveMonitorPersistenceService
{
    private readonly DbContext _dbContext;
    private readonly ILogger<SentinelLiveMonitorPersistenceService> _logger;

    public SentinelLiveMonitorPersistenceService(
        DbContext dbContext,
        ILogger<SentinelLiveMonitorPersistenceService> logger)
    {
        _dbContext = dbContext;
        _logger = logger;
    }

    public async Task SaveStateAsync(SentinelMonitorState state, SentinelLiveMonitorConfig config, CancellationToken cancellationToken = default)
    {
        try
        {
            var entity = new SentinelLiveMonitorStateEntity
            {
                Id = Guid.Empty,
                StateId = state.StateId.ToString(),
                MonitorMode = state.CurrentMode.ToString(),
                HealthStatus = state.HealthStatus.ToString(),
                SystemHealthScore = state.Metrics.SystemHealthScore,
                ActiveAlertsCount = state.ActiveAlerts.Count,
                TotalEventsProcessed = state.Metrics.TotalEventsProcessed,
                TotalAlertsRaised = state.Metrics.TotalAlertsRaised,
                TotalRecoveriesAttempted = state.Metrics.TotalRecoveriesAttempted,
                TotalRecoveriesSucceeded = state.Metrics.TotalRecoveriesSucceeded,
                TotalRecoveriesFailed = state.Metrics.TotalRecoveriesFailed,
                AverageRecoveryTimeMs = state.Metrics.AverageRecoveryTimeMs,
                CurrentQueueDepth = state.Metrics.CurrentQueueDepth,
                LICKVerifyEnabled = config.LICKVerify,
                KRPTVerifyEnabled = config.KRPTVerify,
                AutoRecoverEnabled = config.AutoRecover,
                MonitoringIntervalMs = config.MonitoringIntervalMs,
                AuthorityChainId = state.AuthorityChain.ChainId,
                AuthorityChainLastUpdated = state.AuthorityChain.LastUpdated,
                AuthorityChainIsStale = state.AuthorityChain.IsStale,
                MirrorPrimaryNodeId = state.MirrorState.PrimaryNodeId,
                MirrorReplicaNodeId = state.MirrorState.ReplicaNodeId,
                MirrorDriftMs = state.MirrorState.DriftMs,
                MirrorDriftDetected = state.MirrorState.DriftDetected,
                DownstreamPendingAcks = state.DownstreamState.PendingAcks,
                DownstreamHealthySystems = state.DownstreamState.HealthySystems,
                DownstreamTotalSystems = state.DownstreamState.TotalSystems,
                PostingQueueDepth = state.PostingQueueState.CurrentDepth,
                PostingQueueIsStalled = state.PostingQueueState.IsStalled,
                PostingQueueStalledSince = state.PostingQueueState.StalledSince,
                CurrentRecoveryId = state.CurrentRecoveryState?.RecoveryId,
                CurrentRecoveryCondition = state.CurrentRecoveryState?.TriggeringCondition.ToString(),
                StateSnapshotJson = JsonSerializer.Serialize(state),
                MetricsJson = JsonSerializer.Serialize(state.Metrics),
                ConfigurationJson = JsonSerializer.Serialize(config),
                Timestamp = state.Timestamp,
                CreatedAt = DateTime.UtcNow
            };

            _dbContext.Set<SentinelLiveMonitorStateEntity>().Add(entity);
            await _dbContext.SaveChangesAsync(cancellationToken);

            _logger.LogDebug("Saved Sentinel Live Monitor state {StateId}", state.StateId);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error saving Sentinel Live Monitor state");
            throw;
        }
    }

    public async Task<SentinelMonitorState?> LoadLatestStateAsync(CancellationToken cancellationToken = default)
    {
        try
        {
            var entity = await _dbContext.Set<SentinelLiveMonitorStateEntity>()
                .OrderByDescending(s => s.CreatedAt)
                .FirstOrDefaultAsync(cancellationToken);

            if (entity == null)
                return null;

            if (!string.IsNullOrEmpty(entity.StateSnapshotJson))
            {
                return JsonSerializer.Deserialize<SentinelMonitorState>(entity.StateSnapshotJson);
            }

            return new SentinelMonitorState
            {
                StateId = Guid.Parse(entity.StateId),
                Timestamp = entity.Timestamp,
                CurrentMode = Enum.Parse<SentinelMonitorMode>(entity.MonitorMode),
                HealthStatus = Enum.Parse<MonitorHealthStatus>(entity.HealthStatus),
                Metrics = new MonitorMetrics
                {
                    SystemHealthScore = entity.SystemHealthScore,
                    TotalEventsProcessed = entity.TotalEventsProcessed,
                    TotalAlertsRaised = entity.TotalAlertsRaised,
                    TotalRecoveriesAttempted = entity.TotalRecoveriesAttempted,
                    TotalRecoveriesSucceeded = entity.TotalRecoveriesSucceeded,
                    TotalRecoveriesFailed = entity.TotalRecoveriesFailed,
                    AverageRecoveryTimeMs = entity.AverageRecoveryTimeMs,
                    CurrentQueueDepth = entity.CurrentQueueDepth
                },
                AuthorityChain = new AuthorityChainState
                {
                    ChainId = entity.AuthorityChainId ?? string.Empty,
                    LastUpdated = entity.AuthorityChainLastUpdated ?? DateTime.UtcNow,
                    IsStale = entity.AuthorityChainIsStale
                },
                MirrorState = new MirrorState
                {
                    PrimaryNodeId = entity.MirrorPrimaryNodeId ?? string.Empty,
                    ReplicaNodeId = entity.MirrorReplicaNodeId ?? string.Empty,
                    DriftMs = entity.MirrorDriftMs,
                    DriftDetected = entity.MirrorDriftDetected
                },
                DownstreamState = new DownstreamState
                {
                    PendingAcks = entity.DownstreamPendingAcks,
                    HealthySystems = entity.DownstreamHealthySystems,
                    TotalSystems = entity.DownstreamTotalSystems
                },
                PostingQueueState = new PostingQueueState
                {
                    CurrentDepth = entity.PostingQueueDepth,
                    IsStalled = entity.PostingQueueIsStalled,
                    StalledSince = entity.PostingQueueStalledSince
                }
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error loading latest Sentinel Live Monitor state");
            throw;
        }
    }

    public async Task SaveAlertAsync(ActiveAlert alert, CancellationToken cancellationToken = default)
    {
        try
        {
            var entity = new SentinelLiveMonitorAlertEntity
            {
                Id = Guid.Empty,
                AlertId = alert.AlertId.ToString(),
                Condition = alert.Condition.ToString(),
                Severity = alert.Severity.ToString(),
                Description = alert.Description,
                CorrelationId = alert.CorrelationId,
                VaultId = alert.VaultId,
                TransactionId = alert.TransactionId,
                SentinelOperatorId = alert.SentinelOperatorId,
                AffectedSystemsJson = JsonSerializer.Serialize(alert.AffectedSystems),
                ContextJson = JsonSerializer.Serialize(alert.Context),
                RecoveryActionsJson = JsonSerializer.Serialize(alert.RecoveryActions),
                RaisedAt = alert.RaisedAt,
                AcknowledgedAt = alert.AcknowledgedAt,
                AcknowledgedBy = alert.AcknowledgedBy,
                ResolvedAt = alert.ResolvedAt,
                ResolvedBy = alert.ResolvedBy,
                IsActive = !alert.ResolvedAt.HasValue,
                CreatedAt = DateTime.UtcNow
            };

            _dbContext.Set<SentinelLiveMonitorAlertEntity>().Add(entity);
            await _dbContext.SaveChangesAsync(cancellationToken);

            _logger.LogDebug("Saved Sentinel Live Monitor alert {AlertId}", alert.AlertId);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error saving Sentinel Live Monitor alert");
            throw;
        }
    }

    public async Task UpdateAlertAsync(ActiveAlert alert, CancellationToken cancellationToken = default)
    {
        try
        {
            var entity = await _dbContext.Set<SentinelLiveMonitorAlertEntity>()
                .FirstOrDefaultAsync(a => a.AlertId == alert.AlertId.ToString(), cancellationToken);

            if (entity != null)
            {
                entity.AcknowledgedAt = alert.AcknowledgedAt;
                entity.AcknowledgedBy = alert.AcknowledgedBy;
                entity.ResolvedAt = alert.ResolvedAt;
                entity.ResolvedBy = alert.ResolvedBy;
                entity.IsActive = !alert.ResolvedAt.HasValue;
                entity.RecoveryActionsJson = JsonSerializer.Serialize(alert.RecoveryActions);
                entity.UpdatedAt = DateTime.UtcNow;

                await _dbContext.SaveChangesAsync(cancellationToken);
                _logger.LogDebug("Updated Sentinel Live Monitor alert {AlertId}", alert.AlertId);
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error updating Sentinel Live Monitor alert");
            throw;
        }
    }

    public async Task<List<ActiveAlert>> GetActiveAlertsAsync(CancellationToken cancellationToken = default)
    {
        try
        {
            var entities = await _dbContext.Set<SentinelLiveMonitorAlertEntity>()
                .Where(a => a.IsActive)
                .OrderByDescending(a => a.RaisedAt)
                .ToListAsync(cancellationToken);

            return entities.Select(MapToActiveAlert).ToList();
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting active alerts");
            throw;
        }
    }

    public async Task<ActiveAlert?> GetAlertByIdAsync(Guid alertId, CancellationToken cancellationToken = default)
    {
        try
        {
            var entity = await _dbContext.Set<SentinelLiveMonitorAlertEntity>()
                .FirstOrDefaultAsync(a => a.AlertId == alertId.ToString(), cancellationToken);

            return entity != null ? MapToActiveAlert(entity) : null;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting alert by ID");
            throw;
        }
    }

    public async Task SaveArtifactAsync(EvidenceArtifact artifact, CancellationToken cancellationToken = default)
    {
        try
        {
            var entity = new SentinelLiveMonitorArtifactEntity
            {
                Id = Guid.Empty,
                ArtifactId = artifact.ArtifactId.ToString(),
                ArtifactType = artifact.Type.ToString(),
                CorrelationId = artifact.CorrelationId,
                VaultId = artifact.VaultId,
                TransactionId = artifact.TransactionId,
                DataJson = artifact.DataJson,
                DataHash = artifact.Hash,
                IsImmutable = artifact.IsImmutable,
                SignedBy = artifact.SignedBy,
                Signature = artifact.Signature,
                MetadataJson = JsonSerializer.Serialize(artifact.Metadata),
                CollectedAt = artifact.CollectedAt,
                CreatedAt = DateTime.UtcNow
            };

            _dbContext.Set<SentinelLiveMonitorArtifactEntity>().Add(entity);
            await _dbContext.SaveChangesAsync(cancellationToken);

            _logger.LogDebug("Saved Sentinel Live Monitor artifact {ArtifactId} of type {Type}", artifact.ArtifactId, artifact.Type);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error saving Sentinel Live Monitor artifact");
            throw;
        }
    }

    public async Task<List<EvidenceArtifact>> GetArtifactsByCorrelationIdAsync(string correlationId, CancellationToken cancellationToken = default)
    {
        try
        {
            var entities = await _dbContext.Set<SentinelLiveMonitorArtifactEntity>()
                .Where(a => a.CorrelationId == correlationId)
                .OrderByDescending(a => a.CollectedAt)
                .ToListAsync(cancellationToken);

            return entities.Select(MapToEvidenceArtifact).ToList();
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting artifacts by correlation ID");
            throw;
        }
    }

    public async Task<List<EvidenceArtifact>> GetArtifactsByTypeAsync(EvidenceArtifactType type, DateTime? fromDate = null, DateTime? toDate = null, CancellationToken cancellationToken = default)
    {
        try
        {
            var query = _dbContext.Set<SentinelLiveMonitorArtifactEntity>()
                .Where(a => a.ArtifactType == type.ToString());

            if (fromDate.HasValue)
                query = query.Where(a => a.CollectedAt >= fromDate.Value);

            if (toDate.HasValue)
                query = query.Where(a => a.CollectedAt <= toDate.Value);

            var entities = await query
                .OrderByDescending(a => a.CollectedAt)
                .ToListAsync(cancellationToken);

            return entities.Select(MapToEvidenceArtifact).ToList();
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting artifacts by type");
            throw;
        }
    }

    public async Task SaveRecoveryAsync(RecoveryState recovery, CancellationToken cancellationToken = default)
    {
        try
        {
            var entity = new SentinelLiveMonitorRecoveryEntity
            {
                Id = Guid.Empty,
                RecoveryId = recovery.RecoveryId.ToString(),
                TriggeringCondition = recovery.TriggeringCondition.ToString(),
                TriggeringAlertId = recovery.TriggeringAlertId,
                Status = recovery.Status.ToString(),
                AttemptNumber = recovery.AttemptNumber,
                MaxAttempts = recovery.MaxAttempts,
                ActionsJson = JsonSerializer.Serialize(recovery.Actions),
                ContextJson = JsonSerializer.Serialize(recovery.Context),
                ErrorMessage = recovery.ErrorMessage,
                Success = recovery.Status == RecoveryStatus.Completed,
                StartedAt = recovery.StartedAt,
                CompletedAt = recovery.CompletedAt,
                DurationMs = recovery.CompletedAt.HasValue
                    ? (long)(recovery.CompletedAt.Value - recovery.StartedAt).TotalMilliseconds
                    : null,
                CreatedAt = DateTime.UtcNow
            };

            _dbContext.Set<SentinelLiveMonitorRecoveryEntity>().Add(entity);
            await _dbContext.SaveChangesAsync(cancellationToken);

            _logger.LogDebug("Saved Sentinel Live Monitor recovery {RecoveryId}", recovery.RecoveryId);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error saving Sentinel Live Monitor recovery");
            throw;
        }
    }

    public async Task UpdateRecoveryAsync(RecoveryState recovery, CancellationToken cancellationToken = default)
    {
        try
        {
            var entity = await _dbContext.Set<SentinelLiveMonitorRecoveryEntity>()
                .FirstOrDefaultAsync(r => r.RecoveryId == recovery.RecoveryId.ToString(), cancellationToken);

            if (entity != null)
            {
                entity.Status = recovery.Status.ToString();
                entity.AttemptNumber = recovery.AttemptNumber;
                entity.ActionsJson = JsonSerializer.Serialize(recovery.Actions);
                entity.ErrorMessage = recovery.ErrorMessage;
                entity.Success = recovery.Status == RecoveryStatus.Completed;
                entity.CompletedAt = recovery.CompletedAt;
                entity.DurationMs = recovery.CompletedAt.HasValue
                    ? (long)(recovery.CompletedAt.Value - recovery.StartedAt).TotalMilliseconds
                    : null;
                entity.UpdatedAt = DateTime.UtcNow;

                await _dbContext.SaveChangesAsync(cancellationToken);
                _logger.LogDebug("Updated Sentinel Live Monitor recovery {RecoveryId}", recovery.RecoveryId);
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error updating Sentinel Live Monitor recovery");
            throw;
        }
    }

    public async Task<RecoveryState?> GetRecoveryByIdAsync(Guid recoveryId, CancellationToken cancellationToken = default)
    {
        try
        {
            var entity = await _dbContext.Set<SentinelLiveMonitorRecoveryEntity>()
                .FirstOrDefaultAsync(r => r.RecoveryId == recoveryId.ToString(), cancellationToken);

            return entity != null ? MapToRecoveryState(entity) : null;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting recovery by ID");
            throw;
        }
    }

    public async Task<List<RecoveryState>> GetRecoveriesByConditionAsync(AlertCondition condition, CancellationToken cancellationToken = default)
    {
        try
        {
            var entities = await _dbContext.Set<SentinelLiveMonitorRecoveryEntity>()
                .Where(r => r.TriggeringCondition == condition.ToString())
                .OrderByDescending(r => r.StartedAt)
                .ToListAsync(cancellationToken);

            return entities.Select(MapToRecoveryState).ToList();
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting recoveries by condition");
            throw;
        }
    }

    public async Task SaveDownstreamSystemAsync(DownstreamSystem system, CancellationToken cancellationToken = default)
    {
        try
        {
            var existing = await _dbContext.Set<SentinelLiveMonitorDownstreamSystemEntity>()
                .FirstOrDefaultAsync(s => s.SystemId == system.SystemId, cancellationToken);

            if (existing != null)
            {
                existing.SystemName = system.SystemName;
                existing.Status = system.Status.ToString();
                existing.LastAckAt = system.LastAckAt;
                existing.PendingMessages = system.PendingMessages;
                existing.FailedMessages = system.FailedMessages;
                existing.ResponseTimeMs = system.ResponseTimeMs;
                existing.UpdatedAt = DateTime.UtcNow;
            }
            else
            {
                var entity = new SentinelLiveMonitorDownstreamSystemEntity
                {
                    Id = Guid.Empty,
                    SystemId = system.SystemId,
                    SystemName = system.SystemName,
                    Status = system.Status.ToString(),
                    LastAckAt = system.LastAckAt,
                    PendingMessages = system.PendingMessages,
                    FailedMessages = system.FailedMessages,
                    ResponseTimeMs = system.ResponseTimeMs,
                    IsActive = true,
                    CreatedAt = DateTime.UtcNow
                };
                _dbContext.Set<SentinelLiveMonitorDownstreamSystemEntity>().Add(entity);
            }

            await _dbContext.SaveChangesAsync(cancellationToken);
            _logger.LogDebug("Saved downstream system {SystemId}", system.SystemId);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error saving downstream system");
            throw;
        }
    }

    public async Task<List<DownstreamSystem>> GetDownstreamSystemsAsync(CancellationToken cancellationToken = default)
    {
        try
        {
            var entities = await _dbContext.Set<SentinelLiveMonitorDownstreamSystemEntity>()
                .Where(s => s.IsActive)
                .ToListAsync(cancellationToken);

            return entities.Select(e => new DownstreamSystem
            {
                SystemId = e.SystemId,
                SystemName = e.SystemName,
                Status = Enum.Parse<DownstreamSystemStatus>(e.Status),
                LastAckAt = e.LastAckAt ?? DateTime.MinValue,
                PendingMessages = e.PendingMessages,
                FailedMessages = e.FailedMessages,
                ResponseTimeMs = e.ResponseTimeMs
            }).ToList();
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting downstream systems");
            throw;
        }
    }

    public async Task SaveAuthorityChainLinkAsync(AuthorityChainLink link, string chainId, CancellationToken cancellationToken = default)
    {
        try
        {
            var entity = new SentinelLiveMonitorAuthorityChainLinkEntity
            {
                Id = Guid.Empty,
                ChainId = chainId,
                Position = link.Position,
                Authority = link.Authority,
                Role = link.Role,
                Signature = link.Signature,
                IsValid = link.IsValid,
                AuthorizedAt = link.AuthorizedAt,
                CreatedAt = DateTime.UtcNow
            };

            _dbContext.Set<SentinelLiveMonitorAuthorityChainLinkEntity>().Add(entity);
            await _dbContext.SaveChangesAsync(cancellationToken);

            _logger.LogDebug("Saved authority chain link for chain {ChainId} at position {Position}", chainId, link.Position);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error saving authority chain link");
            throw;
        }
    }

    public async Task<List<AuthorityChainLink>> GetAuthorityChainLinksAsync(string chainId, CancellationToken cancellationToken = default)
    {
        try
        {
            var entities = await _dbContext.Set<SentinelLiveMonitorAuthorityChainLinkEntity>()
                .Where(l => l.ChainId == chainId)
                .OrderBy(l => l.Position)
                .ToListAsync(cancellationToken);

            return entities.Select(e => new AuthorityChainLink
            {
                Position = e.Position,
                Authority = e.Authority,
                Role = e.Role,
                Signature = e.Signature,
                IsValid = e.IsValid,
                AuthorizedAt = e.AuthorizedAt
            }).ToList();
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting authority chain links");
            throw;
        }
    }

    private static ActiveAlert MapToActiveAlert(SentinelLiveMonitorAlertEntity entity)
    {
        return new ActiveAlert
        {
            AlertId = Guid.Parse(entity.AlertId),
            Condition = Enum.Parse<AlertCondition>(entity.Condition),
            Severity = Enum.Parse<Models.AlertSeverity>(entity.Severity),
            Description = entity.Description,
            CorrelationId = entity.CorrelationId,
            VaultId = entity.VaultId,
            TransactionId = entity.TransactionId,
            SentinelOperatorId = entity.SentinelOperatorId,
            AffectedSystems = !string.IsNullOrEmpty(entity.AffectedSystemsJson)
                ? JsonSerializer.Deserialize<List<string>>(entity.AffectedSystemsJson) ?? new List<string>()
                : new List<string>(),
            Context = !string.IsNullOrEmpty(entity.ContextJson)
                ? JsonSerializer.Deserialize<Dictionary<string, object>>(entity.ContextJson) ?? new Dictionary<string, object>()
                : new Dictionary<string, object>(),
            RecoveryActions = !string.IsNullOrEmpty(entity.RecoveryActionsJson)
                ? JsonSerializer.Deserialize<List<RecoveryAction>>(entity.RecoveryActionsJson) ?? new List<RecoveryAction>()
                : new List<RecoveryAction>(),
            RaisedAt = entity.RaisedAt,
            AcknowledgedAt = entity.AcknowledgedAt,
            AcknowledgedBy = entity.AcknowledgedBy,
            ResolvedAt = entity.ResolvedAt,
            ResolvedBy = entity.ResolvedBy
        };
    }

    private static EvidenceArtifact MapToEvidenceArtifact(SentinelLiveMonitorArtifactEntity entity)
    {
        return new EvidenceArtifact
        {
            ArtifactId = Guid.Parse(entity.ArtifactId),
            Type = Enum.Parse<EvidenceArtifactType>(entity.ArtifactType),
            CorrelationId = entity.CorrelationId,
            VaultId = entity.VaultId,
            TransactionId = entity.TransactionId,
            DataJson = entity.DataJson,
            Hash = entity.DataHash,
            IsImmutable = entity.IsImmutable,
            SignedBy = entity.SignedBy,
            Signature = entity.Signature,
            Metadata = !string.IsNullOrEmpty(entity.MetadataJson)
                ? JsonSerializer.Deserialize<Dictionary<string, string>>(entity.MetadataJson) ?? new Dictionary<string, string>()
                : new Dictionary<string, string>(),
            CollectedAt = entity.CollectedAt
        };
    }

    private static RecoveryState MapToRecoveryState(SentinelLiveMonitorRecoveryEntity entity)
    {
        return new RecoveryState
        {
            RecoveryId = Guid.Parse(entity.RecoveryId),
            TriggeringCondition = Enum.Parse<AlertCondition>(entity.TriggeringCondition),
            TriggeringAlertId = entity.TriggeringAlertId,
            Status = Enum.Parse<RecoveryStatus>(entity.Status),
            AttemptNumber = entity.AttemptNumber,
            MaxAttempts = entity.MaxAttempts,
            Actions = !string.IsNullOrEmpty(entity.ActionsJson)
                ? JsonSerializer.Deserialize<List<RecoveryAction>>(entity.ActionsJson) ?? new List<RecoveryAction>()
                : new List<RecoveryAction>(),
            Context = !string.IsNullOrEmpty(entity.ContextJson)
                ? JsonSerializer.Deserialize<Dictionary<string, object>>(entity.ContextJson) ?? new Dictionary<string, object>()
                : new Dictionary<string, object>(),
            ErrorMessage = entity.ErrorMessage,
            StartedAt = entity.StartedAt,
            CompletedAt = entity.CompletedAt
        };
    }
}
