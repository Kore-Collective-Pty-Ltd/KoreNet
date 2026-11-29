namespace KoreNet.Config.Options;

/// <summary>
/// Main Teams integration configuration options
/// </summary>
public class TeamsOptions
{
    public const string SectionName = "Teams";

    /// <summary>
    /// Whether Teams integration is enabled
    /// </summary>
    public bool Enabled { get; set; } = true;

    /// <summary>
    /// Microsoft Graph API configuration
    /// </summary>
    public TeamsGraphOptions Graph { get; set; } = new();

    /// <summary>
    /// Teams Bot configuration
    /// </summary>
    public TeamsBotOptions Bot { get; set; } = new();

    /// <summary>
    /// Approval policy configuration
    /// </summary>
    public TeamsApprovalPolicyOptions ApprovalPolicy { get; set; } = new();

    /// <summary>
    /// Alias for ApprovalPolicy for backward compatibility
    /// </summary>
    public TeamsApprovalPolicyOptions Approval => ApprovalPolicy;

    /// <summary>
    /// LICK signature verification configuration
    /// </summary>
    public TeamsLickOptions Lick { get; set; } = new();

    /// <summary>
    /// Azure Storage configuration for escalation packs
    /// </summary>
    public TeamsStorageOptions Storage { get; set; } = new();

    /// <summary>
    /// Azure Service Bus configuration
    /// </summary>
    public TeamsServiceBusOptions ServiceBus { get; set; } = new();

    /// <summary>
    /// Event audit-notification throttling configuration
    /// </summary>
    public TeamsEventThrottlingOptions EventThrottling { get; set; } = new();

    /// <summary>
    /// Card token security configuration
    /// </summary>
    public TeamsCardSecurityOptions CardSecurity { get; set; } = new();

    /// <summary>
    /// Channel routing configuration
    /// </summary>
    public TeamsChannelRoutingOptions ChannelRouting { get; set; } = new();

    /// <summary>
    /// Message formatting configuration
    /// </summary>
    public TeamsMessageOptions Message { get; set; } = new();
}

/// <summary>
/// Microsoft Graph API configuration for Teams
/// </summary>
public class TeamsGraphOptions
{
    /// <summary>
    /// Azure AD Tenant ID
    /// </summary>
    public string TenantId { get; set; } = string.Empty;

    /// <summary>
    /// Azure AD Application (Client) ID
    /// </summary>
    public string ClientId { get; set; } = string.Empty;

    /// <summary>
    /// Certificate thumbprint for authentication (preferred over secret)
    /// </summary>
    public string CertThumbprint { get; set; } = string.Empty;

    /// <summary>
    /// Client secret for authentication (use certificate in production)
    /// </summary>
    public string ClientSecret { get; set; } = string.Empty;

    /// <summary>
    /// Default Team ID for KoreNet operations
    /// </summary>
    public string TeamId { get; set; } = string.Empty;

    /// <summary>
    /// Graph API base URL
    /// </summary>
    public string BaseUrl { get; set; } = "https://graph.microsoft.com/v1.0";

    /// <summary>
    /// Request timeout in seconds
    /// </summary>
    public int TimeoutSeconds { get; set; } = 30;

    /// <summary>
    /// Maximum retry attempts
    /// </summary>
    public int MaxRetries { get; set; } = 3;

    /// <summary>
    /// Whether to use certificate-based authentication
    /// </summary>
    public bool UseCertificateAuth { get; set; } = true;

    /// <summary>
    /// Key Vault URL for certificate retrieval
    /// </summary>
    public string KeyVaultUrl { get; set; } = "https://korenet-kv.vault.azure.net";

    /// <summary>
    /// Certificate name in Key Vault
    /// </summary>
    public string CertificateName { get; set; } = "teams-graph-cert";
}

/// <summary>
/// Teams Bot configuration
/// </summary>
public class TeamsBotOptions
{
    /// <summary>
    /// Bot Application ID
    /// </summary>
    public string AppId { get; set; } = string.Empty;

    /// <summary>
    /// Bot Application Secret (use certificate in production)
    /// </summary>
    public string AppSecret { get; set; } = string.Empty;

    /// <summary>
    /// Bot messaging endpoint
    /// </summary>
    public string MessagingEndpoint { get; set; } = "https://api.korenet.cloud/integrations/teams/bot/messages";

    /// <summary>
    /// Whether to use certificate-based authentication for bot
    /// </summary>
    public bool UseCertificateAuth { get; set; } = true;

    /// <summary>
    /// Certificate thumbprint for bot authentication
    /// </summary>
    public string CertThumbprint { get; set; } = string.Empty;

    /// <summary>
    /// Bot display name
    /// </summary>
    public string DisplayName { get; set; } = "KoreNet Teams Integration";

    /// <summary>
    /// Supported commands
    /// </summary>
    public string[] SupportedCommands { get; set; } = { "/trace", "/escalate", "/release", "/case" };
}

/// <summary>
/// Approval policy configuration
/// </summary>
public class TeamsApprovalPolicyOptions
{
    /// <summary>
    /// Number of required approvers (default: 2 for dual control)
    /// </summary>
    public int RequiredApprovers { get; set; } = 2;

    /// <summary>
    /// Required approval groups
    /// </summary>
    public string[] RequiredGroups { get; set; } = { "Treasury Exec Approvers", "Compliance Exec Approvers" };

    /// <summary>
    /// Approval expiration in hours
    /// </summary>
    public int ExpirationHours { get; set; } = 24;

    /// <summary>
    /// Whether to require one approver from each group
    /// </summary>
    public bool RequireOnePerGroup { get; set; } = true;

    /// <summary>
    /// Whether to allow self-approval (should be false in production)
    /// </summary>
    public bool AllowSelfApproval { get; set; } = false;

    /// <summary>
    /// Minimum approvers from Treasury group
    /// </summary>
    public int MinTreasuryApprovers { get; set; } = 1;

    /// <summary>
    /// Minimum approvers from Compliance group
    /// </summary>
    public int MinComplianceApprovers { get; set; } = 1;

    /// <summary>
    /// Treasury group name
    /// </summary>
    public string TreasuryGroupName { get; set; } = "Treasury Exec Approvers";

    /// <summary>
    /// Compliance group name
    /// </summary>
    public string ComplianceGroupName { get; set; } = "Compliance Exec Approvers";
}

/// <summary>
/// LICK signature verification configuration
/// </summary>
public class TeamsLickOptions
{
    /// <summary>
    /// LICK service base URL
    /// </summary>
    public string BaseUrl { get; set; } = "https://lick.korenet.cloud";

    /// <summary>
    /// Request timeout in seconds
    /// </summary>
    public int TimeoutSeconds { get; set; } = 30;

    /// <summary>
    /// Required scopes for LICK verification
    /// </summary>
    public string[] RequiredScopes { get; set; } = { "sentinel.execute", "lick.verify" };

    /// <summary>
    /// Signature freshness window in seconds
    /// </summary>
    public int FreshnessWindowSeconds { get; set; } = 300;

    /// <summary>
    /// Whether LICK verification is required for execution
    /// </summary>
    public bool RequiredForExecution { get; set; } = true;

    /// <summary>
    /// Maximum retry attempts
    /// </summary>
    public int MaxRetries { get; set; } = 3;
}

/// <summary>
/// Azure Storage configuration for escalation packs
/// </summary>
public class TeamsStorageOptions
{
    /// <summary>
    /// Azure Storage connection string
    /// </summary>
    public string ConnectionString { get; set; } = string.Empty;

    /// <summary>
    /// Container name for escalation packs
    /// </summary>
    public string EscalationPacksContainer { get; set; } = "escalation-packs";

    /// <summary>
    /// Container name for audit logs
    /// </summary>
    public string AuditLogsContainer { get; set; } = "teams-audit-logs";

    /// <summary>
    /// SAS token expiration in minutes
    /// </summary>
    public int SasExpirationMinutes { get; set; } = 60;

    /// <summary>
    /// Pack retention in days
    /// </summary>
    public int PackRetentionDays { get; set; } = 90;

    /// <summary>
    /// Key Vault URL for storage connection string
    /// </summary>
    public string KeyVaultUrl { get; set; } = "https://koreconfigsa.vault.azure.net";

    /// <summary>
    /// Secret name for storage connection string
    /// </summary>
    public string ConnectionStringSecretName { get; set; } = "teams-storage-connection";

    /// <summary>
    /// Storage account name
    /// </summary>
    public string AccountName { get; set; } = "korenetstorage";

    /// <summary>
    /// Pack expiration in days
    /// </summary>
    public int PackExpirationDays { get; set; } = 30;
}

/// <summary>
/// Azure Service Bus configuration
/// </summary>
public class TeamsServiceBusOptions
{
    /// <summary>
    /// Service Bus connection string
    /// </summary>
    public string ConnectionString { get; set; } = string.Empty;

    /// <summary>
    /// Topic name for Teams events
    /// </summary>
    public string EventsTopic { get; set; } = "korenet-teams-events";

    /// <summary>
    /// Alias for EventsTopic
    /// </summary>
    public string EventsTopicName => EventsTopic;

    /// <summary>
    /// Subscription name for Teams integration
    /// </summary>
    public string Subscription { get; set; } = "teams-integration";

    /// <summary>
    /// Alias for Subscription
    /// </summary>
    public string TeamsSubscriptionName => Subscription;

    /// <summary>
    /// Queue name for case updates
    /// </summary>
    public string CaseUpdatesQueue { get; set; } = "teams-case-updates";

    /// <summary>
    /// Alias for CaseUpdatesQueue
    /// </summary>
    public string CasesQueueName => CaseUpdatesQueue;

    /// <summary>
    /// Maximum concurrent calls
    /// </summary>
    public int MaxConcurrentCalls { get; set; } = 10;

    /// <summary>
    /// Auto-complete messages
    /// </summary>
    public bool AutoComplete { get; set; } = false;

    /// <summary>
    /// Maximum auto-lock renewal duration in minutes
    /// </summary>
    public int MaxAutoLockRenewalMinutes { get; set; } = 5;

    /// <summary>
    /// Key Vault URL for Service Bus connection string
    /// </summary>
    public string KeyVaultUrl { get; set; } = "https://koreconfigsa.vault.azure.net";

    /// <summary>
    /// Secret name for Service Bus connection string
    /// </summary>
    public string ConnectionStringSecretName { get; set; } = "teams-servicebus-connection";

    /// <summary>
    /// Prefetch count for message processing
    /// </summary>
    public int PrefetchCount { get; set; } = 10;

    /// <summary>
    /// Maximum delivery count before dead-lettering
    /// </summary>
    public int MaxDeliveryCount { get; set; } = 5;
}

/// <summary>
/// Event audit-notification throttling configuration. These settings bound only the
/// EVENT_PROCESSED audit/outbox writes for machine-generated event streams; event
/// processing itself (case lookup, state transitions, and case updates) is not skipped.
/// </summary>
public class TeamsEventThrottlingOptions
{
    /// <summary>
    /// Whether automated-event audit throttling is enabled. Defaults to true so a
    /// missing configuration section fails toward database/notification throughput safety.
    /// </summary>
    public bool Enabled { get; set; } = true;

    /// <summary>
    /// Minimum interval between audit/outbox writes for the same automated event type
    /// and case/correlation scope. Defaults to 15 minutes.
    /// </summary>
    public int WindowSeconds { get; set; } = 900;

    /// <summary>
    /// Maximum audit/outbox writes per automated event type per window, independent of
    /// case or correlation. This is the multi-correlation flood safety valve: scoped
    /// deduplication still applies, and this ceiling bounds streams that emit a fresh
    /// correlation ID for every event. Set to 0 or less to disable the type-level ceiling.
    /// Defaults to 1 to fail toward throughput safety for machine-generated streams.
    /// </summary>
    public int MaxWritesPerEventTypePerWindow { get; set; } = 1;

    /// <summary>
    /// Event-type prefixes treated as automated/high-frequency streams. Matching is
    /// case-insensitive and matches either the exact prefix or a dotted descendant
    /// (for example, KOREOPS.AUTOREMEDIATION matches KOREOPS.AUTOREMEDIATION.ALERT).
    /// A trailing '*' may be used for a raw prefix match.
    /// </summary>
    public string[] AutomatedEventTypePrefixes { get; set; } =
    {
        "KOREOPS.AUTOREMEDIATION",
        "KOREOPS.HEALTH",
        "HEALTH",
        "SYSTEM.HEALTH",
        "SERVICE.HEALTH"
    };

    /// <summary>
    /// Optional regular expressions for additional automated/high-frequency event types.
    /// Regexes are evaluated case-insensitively with a one-second match timeout.
    /// </summary>
    public string[] AutomatedEventTypeRegexPatterns { get; set; } = Array.Empty<string>();

    /// <summary>
    /// Event-type prefixes that must never be throttled, even if an automated prefix
    /// or regex also matches. Use this for operator- or approval-meaningful event families.
    /// </summary>
    public string[] NeverThrottleEventTypePrefixes { get; set; } =
    {
        "APPROVAL",
        "PAYMENT.APPROVAL",
        "MANUAL",
        "HUMAN",
        "USER"
    };

    /// <summary>
    /// Maximum number of per-pod throttle keys retained in memory. Oldest entries are
    /// evicted when the bound is reached. Defaults to 10,000 keys.
    /// </summary>
    public int MaxTrackedKeys { get; set; } = 10_000;
}

/// <summary>
/// Card token security configuration
/// </summary>
public class TeamsCardSecurityOptions
{
    /// <summary>
    /// HMAC secret for signing card tokens
    /// </summary>
    public string HmacSecret { get; set; } = string.Empty;

    /// <summary>
    /// Token time-to-live in seconds
    /// </summary>
    public int TokenTtlSeconds { get; set; } = 3600;

    /// <summary>
    /// Minimum token TTL in seconds
    /// </summary>
    public int MinTokenTtlSeconds { get; set; } = 300;

    /// <summary>
    /// Maximum token TTL in seconds
    /// </summary>
    public int MaxTokenTtlSeconds { get; set; } = 86400;

    /// <summary>
    /// Nonce length in bytes
    /// </summary>
    public int NonceLength { get; set; } = 32;

    /// <summary>
    /// Whether to use RSA instead of HMAC
    /// </summary>
    public bool UseRsa { get; set; } = false;

    /// <summary>
    /// RSA private key (PEM format) for signing
    /// </summary>
    public string RsaPrivateKey { get; set; } = string.Empty;

    /// <summary>
    /// Key Vault URL for HMAC secret
    /// </summary>
    public string KeyVaultUrl { get; set; } = "https://koreconfigsa.vault.azure.net";

    /// <summary>
    /// Secret name for HMAC secret
    /// </summary>
    public string HmacSecretName { get; set; } = "teams-card-hmac-secret";

    /// <summary>
    /// Nonce cache expiration in minutes
    /// </summary>
    public int NonceCacheExpirationMinutes { get; set; } = 120;
}

/// <summary>
/// Channel routing configuration
/// </summary>
public class TeamsChannelRoutingOptions
{
    /// <summary>
    /// Default operations channel ID
    /// </summary>
    public string OpsChannelId { get; set; } = string.Empty;

    /// <summary>
    /// GBCC operations channel ID
    /// </summary>
    public string GbccChannelId { get; set; } = string.Empty;

    /// <summary>
    /// Errors / incidents channel ID
    /// </summary>
    public string ErrorsChannelId { get; set; } = string.Empty;

    /// <summary>
    /// Payment mirror channel ID
    /// </summary>
    public string PaymentMirrorChannelId { get; set; } = string.Empty;

    /// <summary>
    /// Treasury channel ID
    /// </summary>
    public string TreasuryChannelId { get; set; } = string.Empty;

    /// <summary>
    /// Compliance channel ID
    /// </summary>
    public string ComplianceChannelId { get; set; } = string.Empty;

    /// <summary>
    /// Default bank escalations channel ID
    /// </summary>
    public string BankEscalationsChannelId { get; set; } = string.Empty;

    /// <summary>
    /// Bank-specific channel IDs
    /// </summary>
    public Dictionary<string, string> BankChannels { get; set; } = new()
    {
        { "FNB", "" },
        { "CAPITEC", "" },
        { "ABSA", "" },
        { "STANDARDBANK", "" },
        { "NEDBANK", "" }
    };

    /// <summary>
    /// Allowed banks for routing
    /// </summary>
    public string[] AllowedBanks { get; set; } = { "FNB", "CAPITEC", "ABSA", "STANDARDBANK", "NEDBANK" };

    /// <summary>
    /// Whether to use bank-specific channels
    /// </summary>
    public bool UseBankSpecificChannels { get; set; } = true;

    /// <summary>
    /// Fallback to default channel if bank channel not found
    /// </summary>
    public bool FallbackToDefault { get; set; } = true;
}

/// <summary>
/// Message formatting configuration
/// </summary>
public class TeamsMessageOptions
{
    /// <summary>
    /// Maximum message lines
    /// </summary>
    public int MaxLines { get; set; } = 25;

    /// <summary>
    /// Whether to include deep links
    /// </summary>
    public bool IncludeDeepLinks { get; set; } = true;

    /// <summary>
    /// Base URL for case deep links
    /// </summary>
    public string CaseBaseUrl { get; set; } = "https://admin.korenet.cloud/cases";

    /// <summary>
    /// Base URL for pack downloads
    /// </summary>
    public string PackBaseUrl { get; set; } = "https://api.korenet.cloud/integrations/teams/packs";

    /// <summary>
    /// Whether to redact sensitive information
    /// </summary>
    public bool RedactSensitiveInfo { get; set; } = true;

    /// <summary>
    /// Number of digits to show for account numbers
    /// </summary>
    public int AccountNumberVisibleDigits { get; set; } = 4;

    /// <summary>
    /// Date/time format for messages
    /// </summary>
    public string DateTimeFormat { get; set; } = "yyyy-MM-dd HH:mm:ss UTC";

    /// <summary>
    /// Whether to include correlation IDs in messages
    /// </summary>
    public bool IncludeCorrelationIds { get; set; } = true;
}
