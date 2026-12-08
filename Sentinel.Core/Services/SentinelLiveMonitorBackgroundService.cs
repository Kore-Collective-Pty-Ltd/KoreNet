using System;
using System.Net.Http;
using System.Net.Http.Json;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Sentinel.Core.Models;

namespace Sentinel.Core.Services;

/// <summary>
/// Background service that continuously monitors the system and executes the observe/alert/recover lifecycle.
/// Per 06_Sentinel_Live_Monitor.txt blueprint specification.
/// </summary>
public class SentinelLiveMonitorBackgroundService : BackgroundService
{
    private readonly IServiceProvider _serviceProvider;
    private readonly ILogger<SentinelLiveMonitorBackgroundService> _logger;
    private readonly HttpClient _httpClient;
    private SentinelLiveMonitorConfig _config;
    private bool _isRunning;

    public SentinelLiveMonitorBackgroundService(
        IServiceProvider serviceProvider,
        ILogger<SentinelLiveMonitorBackgroundService> logger,
        HttpClient httpClient)
    {
        _serviceProvider = serviceProvider;
        _logger = logger;
        _httpClient = httpClient;
        _config = new SentinelLiveMonitorConfig();
    }

    public void UpdateConfiguration(SentinelLiveMonitorConfig config)
    {
        _config = config ?? throw new ArgumentNullException(nameof(config)); // Production: null guard
        _logger.LogInformation("Sentinel Live Monitor background service configuration updated");
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        _logger.LogInformation("Sentinel Live Monitor background service starting. Mode: {Mode}", _config.Mode);
        _isRunning = true;

        while (!stoppingToken.IsCancellationRequested && _isRunning)
        {
            try
            {
                await RunMonitoringCycleAsync(stoppingToken);
                await Task.Delay(TimeSpan.FromMilliseconds(_config.MonitoringIntervalMs), stoppingToken);
            }
            catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
            {
                _logger.LogInformation("Sentinel Live Monitor background service stopping due to cancellation");
                break;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in Sentinel Live Monitor background service cycle");
                await Task.Delay(TimeSpan.FromSeconds(10), stoppingToken);
            }
        }

        _logger.LogInformation("Sentinel Live Monitor background service stopped");
    }

    private async Task RunMonitoringCycleAsync(CancellationToken cancellationToken)
    {
        using var scope = _serviceProvider.CreateScope();
        var monitorService = scope.ServiceProvider.GetRequiredService<ISentinelLiveMonitorService>();

        try
        {
            // Check Authority Chain Staleness
            if (_config.AlertOn.Contains(AlertCondition.AUTH_CHAIN_STALE))
            {
                await CheckAuthorityChainAsync(monitorService, cancellationToken);
            }

            // Check Mirror Drift
            if (_config.AlertOn.Contains(AlertCondition.MIRROR_DRIFT_DETECTED))
            {
                await CheckMirrorDriftAsync(monitorService, cancellationToken);
            }

            // Check Downstream Acknowledgments
            if (_config.AlertOn.Contains(AlertCondition.DOWNSTREAM_NO_ACK))
            {
                await CheckDownstreamAcksAsync(monitorService, cancellationToken);
            }

            // Check Posting Queue Status
            if (_config.AlertOn.Contains(AlertCondition.POSTING_QUEUE_STALL))
            {
                await CheckPostingQueueAsync(monitorService, cancellationToken);
            }

            // Verify LICK if enabled
            if (_config.LICKVerify)
            {
                await VerifyLICKHealthAsync(monitorService, cancellationToken);
            }

            // Verify KRPT if enabled
            if (_config.KRPTVerify)
            {
                await VerifyKRPTHealthAsync(monitorService, cancellationToken);
            }

            // Collect periodic evidence artifacts
            await CollectPeriodicArtifactsAsync(monitorService, cancellationToken);

            _logger.LogDebug("Sentinel Live Monitor cycle completed successfully");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error during monitoring cycle");
            throw;
        }
    }

    private async Task CheckAuthorityChainAsync(ISentinelLiveMonitorService monitorService, CancellationToken cancellationToken)
    {
        try
        {
            var (isStale, state) = await monitorService.CheckAuthorityChainAsync(cancellationToken);

            if (isStale)
            {
                _logger.LogWarning("Authority chain is stale. Chain ID: {ChainId}, Last Updated: {LastUpdated}",
                    state.ChainId, state.LastUpdated);

                await monitorService.RaiseAlertAsync(
                    AlertCondition.AUTH_CHAIN_STALE,
                    $"Authority chain {state.ChainId} is stale. Last updated: {state.LastUpdated:O}. " +
                    $"Threshold: {_config.AuthChainStaleThresholdSeconds} seconds.",
                    new System.Collections.Generic.Dictionary<string, object>
                    {
                        ["chainId"] = state.ChainId,
                        ["lastUpdated"] = state.LastUpdated,
                        ["chainLength"] = state.ChainLength,
                        ["headAuthority"] = state.HeadAuthority ?? "unknown",
                        ["tailAuthority"] = state.TailAuthority ?? "unknown",
                        ["thresholdSeconds"] = _config.AuthChainStaleThresholdSeconds
                    },
                    cancellationToken);

                // Collect evidence artifact
                await monitorService.CollectArtifactAsync(
                    EvidenceArtifactType.AuthorityChainId,
                    JsonSerializer.Serialize(state),
                    $"auth-chain-stale-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    cancellationToken);
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error checking authority chain");
        }
    }

    private async Task CheckMirrorDriftAsync(ISentinelLiveMonitorService monitorService, CancellationToken cancellationToken)
    {
        try
        {
            var (driftDetected, state) = await monitorService.CheckMirrorDriftAsync(cancellationToken);

            if (driftDetected)
            {
                _logger.LogWarning("Mirror drift detected. Primary: {Primary}, Replica: {Replica}, Drift: {Drift}ms",
                    state.PrimaryNodeId, state.ReplicaNodeId, state.DriftMs);

                await monitorService.RaiseAlertAsync(
                    AlertCondition.MIRROR_DRIFT_DETECTED,
                    $"Mirror drift detected between {state.PrimaryNodeId} and {state.ReplicaNodeId}. " +
                    $"Drift: {state.DriftMs}ms. Threshold: {_config.MirrorDriftThresholdMs}ms.",
                    new System.Collections.Generic.Dictionary<string, object>
                    {
                        ["primaryNodeId"] = state.PrimaryNodeId,
                        ["replicaNodeId"] = state.ReplicaNodeId,
                        ["primarySequence"] = state.PrimarySequence,
                        ["replicaSequence"] = state.ReplicaSequence,
                        ["driftMs"] = state.DriftMs,
                        ["syncStatus"] = state.SyncStatus.ToString(),
                        ["thresholdMs"] = _config.MirrorDriftThresholdMs
                    },
                    cancellationToken);

                // Collect evidence artifact
                await monitorService.CollectArtifactAsync(
                    EvidenceArtifactType.ReconciliationManifestId,
                    JsonSerializer.Serialize(new
                    {
                        state.PrimaryNodeId,
                        state.ReplicaNodeId,
                        state.PrimarySequence,
                        state.ReplicaSequence,
                        state.DriftMs,
                        state.SyncStatus,
                        DetectedAt = DateTime.UtcNow
                    }),
                    $"mirror-drift-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    cancellationToken);
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error checking mirror drift");
        }
    }

    private async Task CheckDownstreamAcksAsync(ISentinelLiveMonitorService monitorService, CancellationToken cancellationToken)
    {
        try
        {
            var (hasPendingAcks, state) = await monitorService.CheckDownstreamAcksAsync(cancellationToken);

            if (hasPendingAcks)
            {
                var unresponsiveSystems = state.Systems
                    .Where(s => s.Status == DownstreamSystemStatus.Unresponsive)
                    .Select(s => s.SystemName)
                    .ToList();

                _logger.LogWarning("Downstream systems have pending acknowledgments. " +
                    "Pending: {PendingAcks}, Unresponsive systems: {UnresponsiveSystems}",
                    state.PendingAcks, string.Join(", ", unresponsiveSystems));

                await monitorService.RaiseAlertAsync(
                    AlertCondition.DOWNSTREAM_NO_ACK,
                    $"Downstream systems have {state.PendingAcks} pending acknowledgments. " +
                    $"Unresponsive systems: {string.Join(", ", unresponsiveSystems)}. " +
                    $"Timeout threshold: {_config.DownstreamAckTimeoutSeconds} seconds.",
                    new System.Collections.Generic.Dictionary<string, object>
                    {
                        ["pendingAcks"] = state.PendingAcks,
                        ["totalSystems"] = state.TotalSystems,
                        ["healthySystems"] = state.HealthySystems,
                        ["unresponsiveSystems"] = unresponsiveSystems,
                        ["lastCheckAt"] = state.LastCheckAt,
                        ["timeoutSeconds"] = _config.DownstreamAckTimeoutSeconds
                    },
                    cancellationToken);

                // Collect evidence artifact
                await monitorService.CollectArtifactAsync(
                    EvidenceArtifactType.DownstreamAckBundle,
                    JsonSerializer.Serialize(new
                    {
                        state.PendingAcks,
                        state.TotalSystems,
                        state.HealthySystems,
                        UnresponsiveSystems = unresponsiveSystems,
                        Systems = state.Systems.Select(s => new
                        {
                            s.SystemId,
                            s.SystemName,
                            Status = s.Status.ToString(),
                            s.LastAckAt,
                            s.PendingMessages,
                            s.FailedMessages,
                            s.ResponseTimeMs
                        }),
                        DetectedAt = DateTime.UtcNow
                    }),
                    $"downstream-no-ack-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    cancellationToken);
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error checking downstream acknowledgments");
        }
    }

    private async Task CheckPostingQueueAsync(ISentinelLiveMonitorService monitorService, CancellationToken cancellationToken)
    {
        try
        {
            var (isStalled, state) = await monitorService.CheckPostingQueueAsync(cancellationToken);

            if (isStalled)
            {
                var stalledDuration = state.StalledSince.HasValue
                    ? DateTime.UtcNow - state.StalledSince.Value
                    : TimeSpan.Zero;

                _logger.LogWarning("Posting queue is stalled. Depth: {Depth}, Stalled for: {Duration}",
                    state.CurrentDepth, stalledDuration);

                await monitorService.RaiseAlertAsync(
                    AlertCondition.POSTING_QUEUE_STALL,
                    $"Posting queue {state.QueueId} is stalled. " +
                    $"Current depth: {state.CurrentDepth}. Max depth: {state.MaxDepth}. " +
                    $"Stalled since: {state.StalledSince:O}. " +
                    $"Threshold: {_config.PostingQueueStallThreshold}.",
                    new System.Collections.Generic.Dictionary<string, object>
                    {
                        ["queueId"] = state.QueueId,
                        ["currentDepth"] = state.CurrentDepth,
                        ["maxDepth"] = state.MaxDepth,
                        ["processingRate"] = state.ProcessingRate,
                        ["stalledSince"] = state.StalledSince,
                        ["stalledDurationSeconds"] = stalledDuration.TotalSeconds,
                        ["pendingPostings"] = state.PendingPostings,
                        ["failedPostings"] = state.FailedPostings,
                        ["successfulPostings"] = state.SuccessfulPostings,
                        ["threshold"] = _config.PostingQueueStallThreshold
                    },
                    cancellationToken);

                // Collect evidence artifact
                await monitorService.CollectArtifactAsync(
                    EvidenceArtifactType.PostingReceiptsBundle,
                    JsonSerializer.Serialize(new
                    {
                        state.QueueId,
                        state.CurrentDepth,
                        state.MaxDepth,
                        state.ProcessingRate,
                        state.IsStalled,
                        state.StalledSince,
                        StalledDurationSeconds = stalledDuration.TotalSeconds,
                        state.LastProcessedAt,
                        state.PendingPostings,
                        state.FailedPostings,
                        state.SuccessfulPostings,
                        DetectedAt = DateTime.UtcNow
                    }),
                    $"posting-queue-stall-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    cancellationToken);
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error checking posting queue");
        }
    }

    private async Task VerifyLICKHealthAsync(ISentinelLiveMonitorService monitorService, CancellationToken cancellationToken)
    {
        try
        {
            var testPayload = $"health-check-{DateTime.UtcNow:O}";
            var testSignature = System.Text.Encoding.UTF8.GetBytes(testPayload);

            var isValid = await monitorService.VerifyLICKAsync(testSignature, testPayload, cancellationToken);

            if (!isValid)
            {
                _logger.LogWarning("LICK verification health check failed");

                await monitorService.RaiseAlertAsync(
                    AlertCondition.LICK_VERIFY_FAILED,
                    "LICK verification health check failed. The LICK verification service may be unavailable or misconfigured.",
                    new System.Collections.Generic.Dictionary<string, object>
                    {
                        ["checkTime"] = DateTime.UtcNow,
                        ["testPayload"] = testPayload
                    },
                    cancellationToken);

                await monitorService.CollectArtifactAsync(
                    EvidenceArtifactType.LICKVerificationResult,
                    JsonSerializer.Serialize(new
                    {
                        IsValid = false,
                        CheckTime = DateTime.UtcNow,
                        TestPayload = testPayload,
                        ErrorReason = "Health check verification failed"
                    }),
                    $"lick-health-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    cancellationToken);
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error during LICK health verification");
        }
    }

    private async Task VerifyKRPTHealthAsync(ISentinelLiveMonitorService monitorService, CancellationToken cancellationToken)
    {
        try
        {
            var testTriggerId = $"KRPT-TEST-{DateTime.UtcNow:yyyyMMddHHmmss}";
            var isValid = await monitorService.VerifyKRPTAsync(testTriggerId, cancellationToken);

            if (!isValid)
            {
                _logger.LogWarning("KRPT verification health check failed");

                await monitorService.RaiseAlertAsync(
                    AlertCondition.KRPT_VERIFY_FAILED,
                    "KRPT verification health check failed. The KRPT system may be unavailable or misconfigured.",
                    new System.Collections.Generic.Dictionary<string, object>
                    {
                        ["checkTime"] = DateTime.UtcNow,
                        ["testTriggerId"] = testTriggerId
                    },
                    cancellationToken);

                await monitorService.CollectArtifactAsync(
                    EvidenceArtifactType.KRPTExecutionLog,
                    JsonSerializer.Serialize(new
                    {
                        IsValid = false,
                        CheckTime = DateTime.UtcNow,
                        TestTriggerId = testTriggerId,
                        ErrorReason = "Health check verification failed"
                    }),
                    $"krpt-health-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    cancellationToken);
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error during KRPT health verification");
        }
    }

    private async Task CollectPeriodicArtifactsAsync(ISentinelLiveMonitorService monitorService, CancellationToken cancellationToken)
    {
        try
        {
            var state = monitorService.GetCurrentState();
            var metrics = monitorService.GetMetrics();

            // Collect token status snapshot
            await monitorService.CollectArtifactAsync(
                EvidenceArtifactType.TokenStatusSnapshot,
                JsonSerializer.Serialize(new
                {
                    StateId = state.StateId,
                    Timestamp = state.Timestamp,
                    CurrentMode = state.CurrentMode.ToString(),
                    HealthStatus = state.HealthStatus.ToString(),
                    ActiveAlertsCount = state.ActiveAlerts.Count,
                    Metrics = new
                    {
                        metrics.TotalEventsProcessed,
                        metrics.TotalAlertsRaised,
                        metrics.TotalRecoveriesAttempted,
                        metrics.TotalRecoveriesSucceeded,
                        metrics.TotalRecoveriesFailed,
                        metrics.AverageRecoveryTimeMs,
                        metrics.CurrentQueueDepth,
                        metrics.SystemHealthScore
                    },
                    AuthorityChain = new
                    {
                        state.AuthorityChain.ChainId,
                        state.AuthorityChain.LastUpdated,
                        state.AuthorityChain.IsStale,
                        state.AuthorityChain.ChainLength
                    },
                    MirrorState = new
                    {
                        state.MirrorState.PrimaryNodeId,
                        state.MirrorState.ReplicaNodeId,
                        state.MirrorState.DriftMs,
                        state.MirrorState.DriftDetected,
                        SyncStatus = state.MirrorState.SyncStatus.ToString()
                    },
                    DownstreamState = new
                    {
                        state.DownstreamState.TotalSystems,
                        state.DownstreamState.HealthySystems,
                        state.DownstreamState.PendingAcks
                    },
                    PostingQueueState = new
                    {
                        state.PostingQueueState.QueueId,
                        state.PostingQueueState.CurrentDepth,
                        state.PostingQueueState.IsStalled
                    }
                }),
                $"periodic-snapshot-{DateTime.UtcNow:yyyyMMddHHmmss}",
                cancellationToken);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error collecting periodic artifacts");
        }
    }

    public override async Task StopAsync(CancellationToken cancellationToken)
    {
        _isRunning = false;
        _logger.LogInformation("Sentinel Live Monitor background service stopping");
        await base.StopAsync(cancellationToken);
    }
}
