using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities
{
    /// <summary>
    /// Entity for Sentinel Live Monitor state persistence.
    /// Per 06_Sentinel_Live_Monitor.txt blueprint specification.
    /// Tracks the observe/alert/recover lifecycle for liquidity-movement oversight.
    /// </summary>
    [Table("sentinel_live_monitor_states")]
    public class SentinelLiveMonitorStateEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("state_id")]
        [MaxLength(100)]
        public string StateId { get; set; } = string.Empty;

        [Required]
        [Column("monitor_mode")]
        [MaxLength(50)]
        public string MonitorMode { get; set; } = "LiquidityMovementOversight";

        [Required]
        [Column("health_status")]
        [MaxLength(50)]
        public string HealthStatus { get; set; } = "Healthy";

        [Column("system_health_score")]
        public double SystemHealthScore { get; set; } = 100.0;

        [Column("active_alerts_count")]
        public int ActiveAlertsCount { get; set; } = 0;

        [Column("total_events_processed")]
        public long TotalEventsProcessed { get; set; } = 0;

        [Column("total_alerts_raised")]
        public long TotalAlertsRaised { get; set; } = 0;

        [Column("total_recoveries_attempted")]
        public long TotalRecoveriesAttempted { get; set; } = 0;

        [Column("total_recoveries_succeeded")]
        public long TotalRecoveriesSucceeded { get; set; } = 0;

        [Column("total_recoveries_failed")]
        public long TotalRecoveriesFailed { get; set; } = 0;

        [Column("average_recovery_time_ms")]
        public double AverageRecoveryTimeMs { get; set; } = 0;

        [Column("current_queue_depth")]
        public int CurrentQueueDepth { get; set; } = 0;

        [Column("lick_verify_enabled")]
        public bool LICKVerifyEnabled { get; set; } = true;

        [Column("krpt_verify_enabled")]
        public bool KRPTVerifyEnabled { get; set; } = true;

        [Column("auto_recover_enabled")]
        public bool AutoRecoverEnabled { get; set; } = true;

        [Column("monitoring_interval_ms")]
        public int MonitoringIntervalMs { get; set; } = 5000;

        [Column("authority_chain_id")]
        [MaxLength(100)]
        public string? AuthorityChainId { get; set; }

        [Column("authority_chain_last_updated")]
        public DateTime? AuthorityChainLastUpdated { get; set; }

        [Column("authority_chain_is_stale")]
        public bool AuthorityChainIsStale { get; set; } = false;

        [Column("mirror_primary_node_id")]
        [MaxLength(100)]
        public string? MirrorPrimaryNodeId { get; set; }

        [Column("mirror_replica_node_id")]
        [MaxLength(100)]
        public string? MirrorReplicaNodeId { get; set; }

        [Column("mirror_drift_ms")]
        public long MirrorDriftMs { get; set; } = 0;

        [Column("mirror_drift_detected")]
        public bool MirrorDriftDetected { get; set; } = false;

        [Column("downstream_pending_acks")]
        public int DownstreamPendingAcks { get; set; } = 0;

        [Column("downstream_healthy_systems")]
        public int DownstreamHealthySystems { get; set; } = 0;

        [Column("downstream_total_systems")]
        public int DownstreamTotalSystems { get; set; } = 0;

        [Column("posting_queue_depth")]
        public int PostingQueueDepth { get; set; } = 0;

        [Column("posting_queue_is_stalled")]
        public bool PostingQueueIsStalled { get; set; } = false;

        [Column("posting_queue_stalled_since")]
        public DateTime? PostingQueueStalledSince { get; set; }

        [Column("current_recovery_id")]
        public Guid? CurrentRecoveryId { get; set; }

        [Column("current_recovery_condition")]
        [MaxLength(100)]
        public string? CurrentRecoveryCondition { get; set; }

        [Column("state_snapshot_json")]
        public string? StateSnapshotJson { get; set; }

        [Column("metrics_json")]
        public string? MetricsJson { get; set; }

        [Column("configuration_json")]
        public string? ConfigurationJson { get; set; }

        [Required]
        [Column("timestamp")]
        public DateTime Timestamp { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }
    }

    /// <summary>
    /// Entity for Sentinel Live Monitor alerts.
    /// Tracks all alerts raised by the monitoring system.
    /// </summary>
    [Table("sentinel_live_monitor_alerts")]
    public class SentinelLiveMonitorAlertEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("alert_id")]
        [MaxLength(100)]
        public string AlertId { get; set; } = string.Empty;

        [Required]
        [Column("condition")]
        [MaxLength(100)]
        public string Condition { get; set; } = string.Empty;

        [Required]
        [Column("severity")]
        [MaxLength(50)]
        public string Severity { get; set; } = "Info";

        [Required]
        [Column("description")]
        [MaxLength(2000)]
        public string Description { get; set; } = string.Empty;

        [Column("correlation_id")]
        [MaxLength(100)]
        public string? CorrelationId { get; set; }

        [Column("vault_id")]
        [MaxLength(34)]
        public string? VaultId { get; set; }

        [Column("transaction_id")]
        [MaxLength(100)]
        public string? TransactionId { get; set; }

        [Column("sentinel_operator_id")]
        [MaxLength(100)]
        public string? SentinelOperatorId { get; set; }

        [Column("affected_systems_json")]
        public string? AffectedSystemsJson { get; set; }

        [Column("context_json")]
        public string? ContextJson { get; set; }

        [Column("recovery_actions_json")]
        public string? RecoveryActionsJson { get; set; }

        [Required]
        [Column("raised_at")]
        public DateTime RaisedAt { get; set; }

        [Column("acknowledged_at")]
        public DateTime? AcknowledgedAt { get; set; }

        [Column("acknowledged_by")]
        [MaxLength(100)]
        public string? AcknowledgedBy { get; set; }

        [Column("resolved_at")]
        public DateTime? ResolvedAt { get; set; }

        [Column("resolved_by")]
        [MaxLength(100)]
        public string? ResolvedBy { get; set; }

        [Required]
        [Column("is_active")]
        public bool IsActive { get; set; } = true;

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }
    }

    /// <summary>
    /// Entity for Sentinel Live Monitor evidence artifacts.
    /// Stores immutable evidence collected during monitoring.
    /// </summary>
    [Table("sentinel_live_monitor_artifacts")]
    public class SentinelLiveMonitorArtifactEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("artifact_id")]
        [MaxLength(100)]
        public string ArtifactId { get; set; } = string.Empty;

        [Required]
        [Column("artifact_type")]
        [MaxLength(100)]
        public string ArtifactType { get; set; } = string.Empty;

        [Column("correlation_id")]
        [MaxLength(100)]
        public string? CorrelationId { get; set; }

        [Column("vault_id")]
        [MaxLength(34)]
        public string? VaultId { get; set; }

        [Column("transaction_id")]
        [MaxLength(100)]
        public string? TransactionId { get; set; }

        [Required]
        [Column("data_json")]
        public string DataJson { get; set; } = "{}";

        [Column("data_hash")]
        [MaxLength(128)]
        public string? DataHash { get; set; }

        [Required]
        [Column("is_immutable")]
        public bool IsImmutable { get; set; } = true;

        [Column("signed_by")]
        [MaxLength(100)]
        public string? SignedBy { get; set; }

        [Column("signature")]
        public byte[]? Signature { get; set; }

        [Column("metadata_json")]
        public string? MetadataJson { get; set; }

        [Required]
        [Column("collected_at")]
        public DateTime CollectedAt { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }
    }

    /// <summary>
    /// Entity for Sentinel Live Monitor recovery operations.
    /// Tracks all recovery attempts and their outcomes.
    /// </summary>
    [Table("sentinel_live_monitor_recoveries")]
    public class SentinelLiveMonitorRecoveryEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("recovery_id")]
        [MaxLength(100)]
        public string RecoveryId { get; set; } = string.Empty;

        [Required]
        [Column("triggering_condition")]
        [MaxLength(100)]
        public string TriggeringCondition { get; set; } = string.Empty;

        [Column("triggering_alert_id")]
        public Guid? TriggeringAlertId { get; set; }

        [Required]
        [Column("status")]
        [MaxLength(50)]
        public string Status { get; set; } = "Initiated";

        [Column("attempt_number")]
        public int AttemptNumber { get; set; } = 1;

        [Column("max_attempts")]
        public int MaxAttempts { get; set; } = 3;

        [Column("vault_id")]
        [MaxLength(34)]
        public string? VaultId { get; set; }

        [Column("transaction_id")]
        [MaxLength(100)]
        public string? TransactionId { get; set; }

        [Column("operation_id")]
        [MaxLength(100)]
        public string? OperationId { get; set; }

        [Column("actions_json")]
        public string? ActionsJson { get; set; }

        [Column("context_json")]
        public string? ContextJson { get; set; }

        [Column("result_json")]
        public string? ResultJson { get; set; }

        [Column("error_message")]
        [MaxLength(2000)]
        public string? ErrorMessage { get; set; }

        [Required]
        [Column("success")]
        public bool Success { get; set; } = false;

        [Required]
        [Column("started_at")]
        public DateTime StartedAt { get; set; }

        [Column("completed_at")]
        public DateTime? CompletedAt { get; set; }

        [Column("duration_ms")]
        public long? DurationMs { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }
    }

    /// <summary>
    /// Entity for Sentinel Live Monitor downstream system tracking.
    /// Tracks the status of downstream systems for acknowledgment monitoring.
    /// </summary>
    [Table("sentinel_live_monitor_downstream_systems")]
    public class SentinelLiveMonitorDownstreamSystemEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("system_id")]
        [MaxLength(100)]
        public string SystemId { get; set; } = string.Empty;

        [Required]
        [Column("system_name")]
        [MaxLength(255)]
        public string SystemName { get; set; } = string.Empty;

        [Required]
        [Column("status")]
        [MaxLength(50)]
        public string Status { get; set; } = "Healthy";

        [Column("last_ack_at")]
        public DateTime? LastAckAt { get; set; }

        [Column("pending_messages")]
        public int PendingMessages { get; set; } = 0;

        [Column("failed_messages")]
        public int FailedMessages { get; set; } = 0;

        [Column("response_time_ms")]
        public double ResponseTimeMs { get; set; } = 0;

        [Column("endpoint_url")]
        [MaxLength(500)]
        public string? EndpointUrl { get; set; }

        [Column("health_check_url")]
        [MaxLength(500)]
        public string? HealthCheckUrl { get; set; }

        [Required]
        [Column("is_active")]
        public bool IsActive { get; set; } = true;

        [Column("metadata_json")]
        public string? MetadataJson { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }
    }

    /// <summary>
    /// Entity for Sentinel Live Monitor authority chain links.
    /// Tracks the authorization chain for audit and verification.
    /// </summary>
    [Table("sentinel_live_monitor_authority_chain_links")]
    public class SentinelLiveMonitorAuthorityChainLinkEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("chain_id")]
        [MaxLength(100)]
        public string ChainId { get; set; } = string.Empty;

        [Required]
        [Column("position")]
        public int Position { get; set; }

        [Required]
        [Column("authority")]
        [MaxLength(255)]
        public string Authority { get; set; } = string.Empty;

        [Required]
        [Column("role")]
        [MaxLength(100)]
        public string Role { get; set; } = string.Empty;

        [Column("signature")]
        [MaxLength(512)]
        public string? Signature { get; set; }

        [Required]
        [Column("is_valid")]
        public bool IsValid { get; set; } = true;

        [Required]
        [Column("authorized_at")]
        public DateTime AuthorizedAt { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }
    }
}
