using System.Text.Json.Serialization;
using System.Security.Cryptography;

namespace KoreNet.Messaging.Models;

public class KoreNetEvent
{
    [JsonPropertyName("eventId")]
    public string EventId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString();

    [JsonPropertyName("eventType")]
    public string EventType { get; set; } = string.Empty;

    [JsonPropertyName("topic")]
    public string Topic { get; set; } = string.Empty;

    [JsonPropertyName("koreId")]
    public string? KoreId { get; set; }

    [JsonPropertyName("correlationId")]
    public string? CorrelationId { get; set; }

    [JsonPropertyName("timestamp")]
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;

    [JsonPropertyName("source")]
    public string Source { get; set; } = "KoreNet";

    [JsonPropertyName("version")]
    public string Version { get; set; } = "7.7.7";

    [JsonPropertyName("payload")]
    public object? Payload { get; set; }

    [JsonPropertyName("metadata")]
    public Dictionary<string, string> Metadata { get; set; } = new();
}

public class LedgerEvent : KoreNetEvent
{
    public LedgerEvent()
    {
        Topic = KoreNetTopics.LedgerEvents;
        EventType = "LedgerEvent";
    }

    [JsonPropertyName("ledgerType")]
    public string LedgerType { get; set; } = string.Empty;

    [JsonPropertyName("transactionId")]
    public string? TransactionId { get; set; }

    [JsonPropertyName("vaultId")]
    public string? VaultId { get; set; }

    [JsonPropertyName("amount")]
    public decimal? Amount { get; set; }

    [JsonPropertyName("currency")]
    public string? Currency { get; set; }

    [JsonPropertyName("state")]
    public string State { get; set; } = string.Empty;

    [JsonPropertyName("previousState")]
    public string? PreviousState { get; set; }
}

public class SentinelAlert : KoreNetEvent
{
    public SentinelAlert()
    {
        Topic = KoreNetTopics.SentinelAlerts;
        EventType = "SentinelAlert";
    }

    [JsonPropertyName("alertId")]
    public string AlertId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString();

    [JsonPropertyName("severity")]
    public AlertSeverity Severity { get; set; } = AlertSeverity.Info;

    [JsonPropertyName("category")]
    public string Category { get; set; } = string.Empty;

    [JsonPropertyName("title")]
    public string Title { get; set; } = string.Empty;

    [JsonPropertyName("message")]
    public string Message { get; set; } = string.Empty;

    [JsonPropertyName("affectedResource")]
    public string? AffectedResource { get; set; }

    [JsonPropertyName("recommendedAction")]
    public string? RecommendedAction { get; set; }

    [JsonPropertyName("escalationLevel")]
    public int EscalationLevel { get; set; } = 0;
}

public class ArtifactGeneratedEvent : KoreNetEvent
{
    public ArtifactGeneratedEvent()
    {
        Topic = KoreNetTopics.ArtifactGenerated;
        EventType = "ArtifactGenerated";
    }

    [JsonPropertyName("artifactId")]
    public string ArtifactId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString();

    [JsonPropertyName("artifactType")]
    public string ArtifactType { get; set; } = string.Empty;

    [JsonPropertyName("fileName")]
    public string? FileName { get; set; }

    [JsonPropertyName("contentType")]
    public string? ContentType { get; set; }

    [JsonPropertyName("storageLocation")]
    public string? StorageLocation { get; set; }

    [JsonPropertyName("hash")]
    public string? Hash { get; set; }

    [JsonPropertyName("size")]
    public long? Size { get; set; }
}

public class ForensicEvent : KoreNetEvent
{
    public ForensicEvent()
    {
        Topic = KoreNetTopics.ForensicEvents;
        EventType = "ForensicEvent";
    }

    [JsonPropertyName("forensicId")]
    public string ForensicId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString();

    [JsonPropertyName("action")]
    public string Action { get; set; } = string.Empty;

    [JsonPropertyName("actor")]
    public string? Actor { get; set; }

    [JsonPropertyName("targetResource")]
    public string? TargetResource { get; set; }

    [JsonPropertyName("ipAddress")]
    public string? IpAddress { get; set; }

    [JsonPropertyName("userAgent")]
    public string? UserAgent { get; set; }

    [JsonPropertyName("outcome")]
    public string Outcome { get; set; } = "Success";

    [JsonPropertyName("details")]
    public Dictionary<string, object> Details { get; set; } = new();

    [JsonPropertyName("immutable")]
    public bool Immutable { get; set; } = true;
}

public enum AlertSeverity
{
    Info = 0,
    Warning = 1,
    Error = 2,
    Critical = 3,
    Emergency = 4
}

// ═══════════════════════════════════════════════════════════════════════════
// BANK MESSAGING EVENTS — Azure Service Bus events for all bank operations
// ═══════════════════════════════════════════════════════════════════════════

public class BankMessageEvent : KoreNetEvent
{
    public BankMessageEvent()
    {
        Topic = KoreNetTopics.BankMessages;
        EventType = "BankMessage";
    }

    [JsonPropertyName("messageId")]
    public string MessageId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString();

    [JsonPropertyName("bankProfile")]
    public string BankProfile { get; set; } = string.Empty;

    [JsonPropertyName("messageType")]
    public string MessageType { get; set; } = string.Empty; // MT103, MT202, ISO20022, etc.

    [JsonPropertyName("direction")]
    public string Direction { get; set; } = string.Empty; // Inbound, Outbound

    [JsonPropertyName("status")]
    public string Status { get; set; } = string.Empty;

    [JsonPropertyName("amount")]
    public decimal? Amount { get; set; }

    [JsonPropertyName("currency")]
    public string? Currency { get; set; }
}

public class BankTransactionEvent : KoreNetEvent
{
    public BankTransactionEvent()
    {
        Topic = KoreNetTopics.BankTransactions;
        EventType = "BankTransaction";
    }

    [JsonPropertyName("transactionId")]
    public string TransactionId { get; set; } = string.Empty;

    [JsonPropertyName("bankProfile")]
    public string BankProfile { get; set; } = string.Empty;

    [JsonPropertyName("accountNumber")]
    public string? AccountNumber { get; set; }

    [JsonPropertyName("transactionType")]
    public string TransactionType { get; set; } = string.Empty;

    [JsonPropertyName("amount")]
    public decimal Amount { get; set; }

    [JsonPropertyName("currency")]
    public string Currency { get; set; } = "USD";

    [JsonPropertyName("status")]
    public string Status { get; set; } = string.Empty;
}

// ═══════════════════════════════════════════════════════════════════════════
// TEAMS INTEGRATION EVENTS — Microsoft Teams notifications and alerts
// ═══════════════════════════════════════════════════════════════════════════

public class TeamsNotificationEvent : KoreNetEvent
{
    public TeamsNotificationEvent()
    {
        Topic = KoreNetTopics.TeamsNotifications;
        EventType = "TeamsNotification";
    }

    [JsonPropertyName("notificationId")]
    public string NotificationId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString();

    [JsonPropertyName("channel")]
    public string? Channel { get; set; }

    [JsonPropertyName("priority")]
    public string Priority { get; set; } = "Normal"; // Low, Normal, High, Urgent

    [JsonPropertyName("title")]
    public string Title { get; set; } = string.Empty;

    [JsonPropertyName("message")]
    public string Message { get; set; } = string.Empty;

    [JsonPropertyName("actionUrl")]
    public string? ActionUrl { get; set; }
}

public class TeamsEscalationEvent : KoreNetEvent
{
    public TeamsEscalationEvent()
    {
        Topic = KoreNetTopics.TeamsEscalations;
        EventType = "TeamsEscalation";
    }

    [JsonPropertyName("escalationId")]
    public string EscalationId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString();

    [JsonPropertyName("severity")]
    public AlertSeverity Severity { get; set; } = AlertSeverity.Warning;

    [JsonPropertyName("category")]
    public string Category { get; set; } = string.Empty;

    [JsonPropertyName("assignedTo")]
    public string? AssignedTo { get; set; }

    [JsonPropertyName("description")]
    public string Description { get; set; } = string.Empty;

    [JsonPropertyName("requiresAcknowledgment")]
    public bool RequiresAcknowledgment { get; set; } = false;
}

// ═══════════════════════════════════════════════════════════════════════════
// AGENT SYNCHRONIZATION EVENTS — Multi-agent orchestration and coordination
// ═══════════════════════════════════════════════════════════════════════════

public class AgentSyncEvent : KoreNetEvent
{
    public AgentSyncEvent()
    {
        Topic = KoreNetTopics.AgentSync;
        EventType = "AgentSync";
    }

    [JsonPropertyName("agentId")]
    public string AgentId { get; set; } = string.Empty;

    [JsonPropertyName("agentType")]
    public string AgentType { get; set; } = string.Empty; // Sentinel, Validator, Processor, etc.

    [JsonPropertyName("syncType")]
    public string SyncType { get; set; } = string.Empty; // State, Config, Data

    [JsonPropertyName("syncStatus")]
    public string SyncStatus { get; set; } = string.Empty; // Pending, InProgress, Completed, Failed

    [JsonPropertyName("lastSyncTime")]
    public DateTimeOffset? LastSyncTime { get; set; }
}

public class AgentRegistrationEvent : KoreNetEvent
{
    public AgentRegistrationEvent()
    {
        Topic = KoreNetTopics.AgentRegistration;
        EventType = "AgentRegistration";
    }

    [JsonPropertyName("agentId")]
    public string AgentId { get; set; } = string.Empty;

    [JsonPropertyName("agentName")]
    public string AgentName { get; set; } = string.Empty;

    [JsonPropertyName("specialization")]
    public string? Specialization { get; set; }

    [JsonPropertyName("capabilities")]
    public List<string> Capabilities { get; set; } = new();

    [JsonPropertyName("registrationStatus")]
    public string RegistrationStatus { get; set; } = "Pending";
}

public class AgentHeartbeatEvent : KoreNetEvent
{
    public AgentHeartbeatEvent()
    {
        Topic = KoreNetTopics.AgentHeartbeat;
        EventType = "AgentHeartbeat";
    }

    [JsonPropertyName("agentId")]
    public string AgentId { get; set; } = string.Empty;

    [JsonPropertyName("status")]
    public string Status { get; set; } = "Healthy"; // Healthy, Degraded, Unhealthy

    [JsonPropertyName("uptime")]
    public long UptimeSeconds { get; set; }

    [JsonPropertyName("activeTaskCount")]
    public int ActiveTaskCount { get; set; }

    [JsonPropertyName("metrics")]
    public Dictionary<string, object> Metrics { get; set; } = new();
}

// ═══════════════════════════════════════════════════════════════════════════
// UNIVERSAL LEDGER SYNC EVENTS — UBL, ULL, UAL, UTL synchronization
// ═══════════════════════════════════════════════════════════════════════════

public class UniversalLedgerSyncEvent : KoreNetEvent
{
    public UniversalLedgerSyncEvent(string ledgerType)
    {
        EventType = $"{ledgerType}Sync";
        Topic = ledgerType.ToLower() + \"-sync\";
    }

    [JsonPropertyName("ledgerType")]
    public string LedgerType { get; set; } = string.Empty; // UBL, ULL, UAL, UTL

    [JsonPropertyName("syncId")]
    public string SyncId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString();

    [JsonPropertyName("entityId")]
    public string? EntityId { get; set; }

    [JsonPropertyName("syncOperation")]
    public string SyncOperation { get; set; } = string.Empty; // Create, Update, Delete, Merge

    [JsonPropertyName("syncStatus")]
    public string SyncStatus { get; set; } = string.Empty; // Pending, Syncing, Completed, Failed

    [JsonPropertyName("recordCount")]
    public int RecordCount { get; set; }

    [JsonPropertyName("syncStartTime")]
    public DateTimeOffset? SyncStartTime { get; set; }

    [JsonPropertyName("syncEndTime")]
    public DateTimeOffset? SyncEndTime { get; set; }
}

public class UBLSyncEvent : UniversalLedgerSyncEvent
{
    public UBLSyncEvent() : base("UBL")
    {
        Topic = KoreNetTopics.UBLSync;
        LedgerType = "UBL";
    }
}

public class ULLSyncEvent : UniversalLedgerSyncEvent
{
    public ULLSyncEvent() : base("ULL")
    {
        Topic = KoreNetTopics.ULLSync;
        LedgerType = "ULL";
    }
}

public class UALSyncEvent : UniversalLedgerSyncEvent
{
    public UALSyncEvent() : base("UAL")
    {
        Topic = KoreNetTopics.UALSync;
        LedgerType = "UAL";
    }
}

public class UTLSyncEvent : UniversalLedgerSyncEvent
{
    public UTLSyncEvent() : base("UTL")
    {
        Topic = KoreNetTopics.UTLSync;
        LedgerType = "UTL";
    }
}

public static class KoreNetTopics
{
    // Core Event Topics
    public const string LedgerEvents = "ledger-events";
    public const string SentinelAlerts = "sentinel-alerts";
    public const string ArtifactGenerated = "artifact-generated";
    public const string ForensicEvents = "forensic-events";
    
    // Bank Messaging Topics
    public const string BankMessages = "bank-messages";
    public const string BankTransactions = "bank-transactions";
    public const string BankSettlements = "bank-settlements";
    public const string BankCompliance = "bank-compliance";
    public const string BankReconciliation = "bank-reconciliation";
    
    // Teams Integration Topics
    public const string TeamsNotifications = "teams-notifications";
    public const string TeamsAlerts = "teams-alerts";
    public const string TeamsWorkflowEvents = "teams-workflow-events";
    public const string TeamsEscalations = "teams-escalations";
    
    // Agent Synchronization Topics
    public const string AgentSync = "agent-sync";
    public const string AgentRegistration = "agent-registration";
    public const string AgentHeartbeat = "agent-heartbeat";
    public const string AgentCoordination = "agent-coordination";
    public const string AgentResults = "agent-results";
    
    // Universal Ledger Synchronization Topics
    public const string UBLSync = "ubl-sync"; // Universal Banking Ledger
    public const string ULLSync = "ull-sync"; // Universal Liquidity Ledger
    public const string UALSync = "ual-sync"; // Universal Abstraction Layer
    public const string UTLSync = "utl-sync"; // Universal Transaction Ledger
    public const string LedgerSync = "ledger-sync"; // General ledger sync
    
    // Operations Topics
    public const string VaultEvents = "vault-events";
    public const string TreasuryEvents = "treasury-events";
    public const string ComplianceEvents = "compliance-events";
    public const string SettlementEvents = "settlement-events";
    public const string GovernanceEvents = "governance-events";
    public const string AuditEvents = "audit-events";

    public static readonly string[] AllTopics = new[]
    {
        // Core
        LedgerEvents,
        SentinelAlerts,
        ArtifactGenerated,
        ForensicEvents,
        
        // Bank Messaging
        BankMessages,
        BankTransactions,
        BankSettlements,
        BankCompliance,
        BankReconciliation,
        
        // Teams Integration
        TeamsNotifications,
        TeamsAlerts,
        TeamsWorkflowEvents,
        TeamsEscalations,
        
        // Agent Synchronization
        AgentSync,
        AgentRegistration,
        AgentHeartbeat,
        AgentCoordination,
        AgentResults,
        
        // Universal Ledger Sync
        UBLSync,
        ULLSync,
        UALSync,
        UTLSync,
        LedgerSync,
        
        // Operations
        VaultEvents,
        TreasuryEvents,
        ComplianceEvents,
        SettlementEvents,
        GovernanceEvents,
        AuditEvents
    };
}
