using System;
using System.Collections.Generic;
using System.Text.Json.Serialization;

namespace OmniView.KrptListener.Models
{
    public class KrptPayload
    {
        [JsonPropertyName("krpt_id")]
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

        [JsonPropertyName("trigger_type")]
        public string TriggerType { get; set; } = "OMNIVIEW_VISIBILITY_SWEEP";

        [JsonPropertyName("mode")]
        public KrptMode Mode { get; set; } = KrptMode.STANDARD;

        [JsonPropertyName("timestamp")]
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;

        [JsonPropertyName("operator_id")]
        public string? OperatorId { get; set; }

        [JsonPropertyName("operator_role")]
        public string? OperatorRole { get; set; }

        [JsonPropertyName("parameters")]
        public KrptParameters Parameters { get; set; } = new();

        [JsonPropertyName("metadata")]
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public enum KrptMode
    {
        STANDARD,
        GOD_MODE
    }

    public class KrptParameters
    {
        [JsonPropertyName("date_from")]
        public DateTime DateFrom { get; set; } = DateTime.UtcNow.AddDays(-1);

        [JsonPropertyName("date_to")]
        public DateTime DateTo { get; set; } = DateTime.UtcNow;

        [JsonPropertyName("account_filter")]
        public List<string> AccountFilter { get; set; } = new();

        [JsonPropertyName("dry_run")]
        public bool DryRun { get; set; } = true;

        [JsonPropertyName("enforce_visibility")]
        public bool EnforceVisibility { get; set; } = false;

        [JsonPropertyName("profile")]
        public string Profile { get; set; } = "default";

        [JsonPropertyName("include_hidden")]
        public bool IncludeHidden { get; set; } = false;

        [JsonPropertyName("include_diverted")]
        public bool IncludeDiverted { get; set; } = false;

        [JsonPropertyName("lick_level")]
        public string LickLevel { get; set; } = "Standard";

        [JsonPropertyName("anchor_to_blockchain")]
        public bool AnchorToBlockchain { get; set; } = false;

        [JsonPropertyName("broadcast_to_ull")]
        public bool BroadcastToUll { get; set; } = true;

        [JsonPropertyName("generate_reports")]
        public bool GenerateReports { get; set; } = true;

        [JsonPropertyName("report_formats")]
        public List<string> ReportFormats { get; set; } = new() { "PDF", "CSV", "JSON" };
    }

    public class KrptSummary
    {
        [JsonPropertyName("krpt_id")]
        public string KrptId { get; set; } = string.Empty;

        [JsonPropertyName("job_run_id")]
        public string JobRunId { get; set; } = string.Empty;

        [JsonPropertyName("status")]
        public string Status { get; set; } = "PENDING";

        [JsonPropertyName("mode")]
        public KrptMode Mode { get; set; }

        [JsonPropertyName("started_at")]
        public DateTime StartedAt { get; set; }

        [JsonPropertyName("completed_at")]
        public DateTime? CompletedAt { get; set; }

        [JsonPropertyName("duration_ms")]
        public long DurationMs { get; set; }

        [JsonPropertyName("transactions_ingested")]
        public int TransactionsIngested { get; set; }

        [JsonPropertyName("transactions_merged")]
        public int TransactionsMerged { get; set; }

        [JsonPropertyName("duplicates_removed")]
        public int DuplicatesRemoved { get; set; }

        [JsonPropertyName("conflicts_resolved")]
        public int ConflictsResolved { get; set; }

        [JsonPropertyName("visibility_enforcements")]
        public int VisibilityEnforcements { get; set; }

        [JsonPropertyName("anchors_created")]
        public int AnchorsCreated { get; set; }

        [JsonPropertyName("uv_broadcasts")]
        public int UvBroadcasts { get; set; }

        [JsonPropertyName("reports_generated")]
        public int ReportsGenerated { get; set; }

        [JsonPropertyName("report_paths")]
        public List<string> ReportPaths { get; set; } = new();

        [JsonPropertyName("errors")]
        public List<string> Errors { get; set; } = new();

        [JsonPropertyName("warnings")]
        public List<string> Warnings { get; set; } = new();
    }

    public class GodModeAuthorization
    {
        [JsonPropertyName("authorized_by")]
        public string AuthorizedBy { get; set; } = string.Empty;

        [JsonPropertyName("authorization_timestamp")]
        public DateTime AuthorizationTimestamp { get; set; }

        [JsonPropertyName("authorization_reason")]
        public string AuthorizationReason { get; set; } = string.Empty;

        [JsonPropertyName("lick_signature")]
        public string LickSignature { get; set; } = string.Empty;

        [JsonPropertyName("confirmation_code")]
        public string ConfirmationCode { get; set; } = string.Empty;

        [JsonPropertyName("expiry")]
        public DateTime Expiry { get; set; }

        [JsonPropertyName("scope")]
        public List<string> Scope { get; set; } = new();
    }
}
