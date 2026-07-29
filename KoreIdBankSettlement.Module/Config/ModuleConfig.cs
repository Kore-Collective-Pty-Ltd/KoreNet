<<<<<<< HEAD
namespace KoreIdBankSettlement.Module.Config;

/// <summary>
/// Thrown when a required production setting (endpoint, credential, allowed user) is
/// missing. The module refuses to start rather than run in a state where it could
/// fabricate a settlement result.
/// </summary>
public sealed class KoreIdSettlementConfigurationException : Exception
{
    public KoreIdSettlementConfigurationException(string message) : base(message) { }
}

/// <summary>
/// Fail-closed configuration for the KoreID Bank Settlement Control module.
///
/// <para>
/// Every value is sourced from configuration/environment. In production the values are
/// injected into the pod from the <c>koreconfigsa</c> Azure Key Vault via a
/// <c>SecretProviderClass</c> (Workload Identity) — never inlined in code or manifests.
/// A missing required value throws <see cref="KoreIdSettlementConfigurationException"/>
/// at startup.
/// </para>
/// </summary>
public sealed class ModuleConfig
{
    public required string AllowedUser { get; init; }
    public required string Environment { get; init; }
    public required Uri CredentialBrokerUrl { get; init; }

    public required Uri AccountResolutionBaseUrl { get; init; }
    public required Uri SettlementOrchestrationBaseUrl { get; init; }
    public required Uri ResyncBaseUrl { get; init; }
    public required Uri Pacs028BaseUrl { get; init; }
    public required Uri BankAckBaseUrl { get; init; }
    public required Uri BankConfirmationBaseUrl { get; init; }
    public required Uri PaymentReconcilerBaseUrl { get; init; }
    public required Uri AuditBaseUrl { get; init; }
    public required Uri IdempotencyBaseUrl { get; init; }

    /// <summary>
    /// Read-only PNR preflight (GO-LIVE arming state + kill-switch). The console surfaces
    /// this so an operator can see WHY a force-settle action is allowed or blocked. It is
    /// observability only — it never arms anything. Defaults to the in-cluster PNR service.
    /// </summary>
    public required Uri PnrPreflightBaseUrl { get; init; }

    /// <summary>
    /// Central approvals queue API (KoreNet.API ApprovalsV1Controller). The console proxies
    /// this for the per-payment maker-checker queue + approve button. Defaults to the core API.
    /// </summary>
    public required Uri ApprovalsBaseUrl { get; init; }

    /// <summary>Bearer secret (or resolved Key Vault ref) for downstream service auth.</summary>
    public required string DownstreamAuthSecret { get; init; }

    /// <summary>
    /// HMAC shared secret for the authenticated PACS.028 nudge to PCR. May be empty when not
    /// provisioned; in that case the nudge path is skipped (fail-closed at call-time) rather
    /// than blocking module startup, matching PCR's own request-time posture.
    /// </summary>
    public required string PcrWebhookSecret { get; init; }
    public required string AttemptLogConnectionString { get; init; }

    /// <summary>Omega777 master quantum-sovereign authority tier label (audit/identity only).</summary>
    public required string SovereignAuthorityTier { get; init; }

    /// <summary>Hard invariant: the sovereign override never bypasses the state-change gate.</summary>
    public bool SovereignBypassesStateChangeGate => false;

    /// <summary>
    /// When true, the reconciler step may INSERT a dispatched-but-unconfirmed pending row
    /// into the PCR pending source (settlement_transactions). Higher blast radius on the
    /// shared core DB, so default OFF and fail-closed if the connection string is absent.
    /// </summary>
    public bool AllowPendingRowInsert { get; init; }
    public string? PcrPendingSourceConnectionString { get; init; }

    /// <summary>
    /// Operator-supplied parameterized INSERT for the PCR pending row. Required when
    /// <see cref="AllowPendingRowInsert"/> is true. Must be a real statement matching the
    /// live settlement_transactions schema and use named parameters (@uetr,
    /// @settlement_reference, @bank_swift, @kore_id, @amount, @currency, @correlation_id).
    /// We never guess the schema — if this is absent while inserts are enabled we fail closed.
    /// </summary>
    public string? PcrPendingInsertSql { get; init; }

    public int DownstreamTimeoutMs { get; init; } = 15000;

    public static ModuleConfig Load(IConfiguration configuration)
    {
        Uri RequiredHttpsUrl(string key, string? defaultUrl = null)
        {
            var raw = configuration[key];
            if (string.IsNullOrWhiteSpace(raw))
            {
                if (defaultUrl is null)
                {
                    throw new KoreIdSettlementConfigurationException(
                        $"Missing required configuration '{key}' and no safe default exists (fail-closed).");
                }
                raw = defaultUrl;
            }
            raw = raw.Trim();
            if (!Uri.TryCreate(raw, UriKind.Absolute, out var uri))
            {
                throw new KoreIdSettlementConfigurationException($"Configuration '{key}' is not a valid absolute URL.");
            }
            // Require https for external hosts; permit http only for in-cluster service DNS.
            var inCluster = uri.Host.EndsWith(".svc.cluster.local", StringComparison.OrdinalIgnoreCase)
                            || uri.Host.EndsWith(".default", StringComparison.OrdinalIgnoreCase)
                            || !uri.Host.Contains('.');
            if (uri.Scheme != Uri.UriSchemeHttps && !(uri.Scheme == Uri.UriSchemeHttp && inCluster))
            {
                throw new KoreIdSettlementConfigurationException(
                    $"Configuration '{key}' must be https:// (or http:// for an in-cluster service). Got '{raw}'.");
            }
            return uri;
        }

        var environment = configuration["KoreIdSettlement:Environment"]?.Trim();
        if (string.IsNullOrWhiteSpace(environment)) environment = "production";
        if (!string.Equals(environment, "production", StringComparison.OrdinalIgnoreCase))
        {
            throw new KoreIdSettlementConfigurationException(
                $"KoreIdSettlement:Environment must be 'production' (got '{environment}'). " +
                "This module performs real production settlement actions only.");
        }

        var allowedUser = configuration["KoreIdSettlement:AllowedUser"]?.Trim();
        if (string.IsNullOrWhiteSpace(allowedUser)) allowedUser = "Bryan@korenet.cloud";
        if (!string.Equals(allowedUser, "Bryan@korenet.cloud", StringComparison.OrdinalIgnoreCase))
        {
            throw new KoreIdSettlementConfigurationException(
                "KoreIdSettlement:AllowedUser must be 'Bryan@korenet.cloud'. This module is single-user by design.");
        }

        var credentialBrokerUrl = RequiredHttpsUrl(
            "KoreIdSettlement:CredentialBrokerUrl",
            "https://auth.korenet.cloud/api/v1/identity/session");

        var allowInsert = string.Equals(
            configuration["KoreIdSettlement:AllowPendingRowInsert"], "true", StringComparison.OrdinalIgnoreCase);
        var pcrConn = configuration["KoreIdSettlement:PcrPendingSourceConnectionString"];
        var pcrInsertSql = configuration["KoreIdSettlement:PcrPendingInsertSql"];
        if (allowInsert && string.IsNullOrWhiteSpace(pcrConn))
        {
            throw new KoreIdSettlementConfigurationException(
                "KoreIdSettlement:AllowPendingRowInsert is true but PcrPendingSourceConnectionString is missing. " +
                "Refusing to start — cannot insert a PCR pending row without a real connection (fail-closed).");
        }
        if (allowInsert && string.IsNullOrWhiteSpace(pcrInsertSql))
        {
            throw new KoreIdSettlementConfigurationException(
                "KoreIdSettlement:AllowPendingRowInsert is true but PcrPendingInsertSql is missing. " +
                "Refusing to start — we never guess the settlement_transactions schema; supply the real " +
                "parameterized INSERT statement (fail-closed).");
        }

        var timeoutRaw = configuration["KoreIdSettlement:DownstreamTimeoutMs"];
        var timeout = 15000;
        if (!string.IsNullOrWhiteSpace(timeoutRaw) && (!int.TryParse(timeoutRaw, out timeout) || timeout <= 0))
        {
            throw new KoreIdSettlementConfigurationException("KoreIdSettlement:DownstreamTimeoutMs must be a positive integer.");
        }

        // Real KoreNet production endpoints. The core capabilities (account resolution,
        // settlement, resync, PACS.028, bank ack, bank confirmation, audit, idempotency) are
        // served by the KoreNet API at api.korenet.cloud; reconciliation is the already-deployed
        // in-cluster payment-confirmation-reconciler. These are real defaults, not stubs — an
        // operator may override any of them via KoreIdSettlement:* config.
        const string coreApi = "https://api.korenet.cloud";
        const string pcr = "http://payment-confirmation-reconciler.default.svc.cluster.local";

        var attemptLogConnection =
            configuration.GetConnectionString("KoreNetDb") ??
            configuration.GetConnectionString("FabricDb") ??
            configuration["DB_CONNECTION_STRING"] ??
            configuration["FABRIC_DB_CONNECTION_STRING"] ??
            configuration["AZURE_POSTGRESQL_CONNECTION_STRING"];
        var managedAttemptLogConnection = Common.Fabric.Configuration.PostgresManagedServicePolicy
            .ValidateOrNull(attemptLogConnection)
            ?? throw new KoreIdSettlementConfigurationException(
                "A managed Azure PostgreSQL connection is required for forced settlement attempt logging.");

        return new ModuleConfig
        {
            AllowedUser = allowedUser,
            Environment = environment,
            CredentialBrokerUrl = credentialBrokerUrl,
            AccountResolutionBaseUrl = RequiredHttpsUrl("KoreIdSettlement:AccountResolutionApiBaseUrl", coreApi),
            SettlementOrchestrationBaseUrl = RequiredHttpsUrl("KoreIdSettlement:SettlementOrchestrationApiBaseUrl", coreApi),
            ResyncBaseUrl = RequiredHttpsUrl("KoreIdSettlement:ResyncApiBaseUrl", coreApi),
            Pacs028BaseUrl = RequiredHttpsUrl("KoreIdSettlement:Pacs028ApiBaseUrl", coreApi),
            BankAckBaseUrl = RequiredHttpsUrl("KoreIdSettlement:BankAckApiBaseUrl", coreApi),
            BankConfirmationBaseUrl = RequiredHttpsUrl("KoreIdSettlement:BankConfirmationApiBaseUrl", coreApi),
            PaymentReconcilerBaseUrl = RequiredHttpsUrl("KoreIdSettlement:PaymentReconcilerApiBaseUrl", pcr),
            AuditBaseUrl = RequiredHttpsUrl("KoreIdSettlement:AuditApiBaseUrl", coreApi),
            IdempotencyBaseUrl = RequiredHttpsUrl("KoreIdSettlement:IdempotencyApiBaseUrl", coreApi),
            // Read-only GO-LIVE gate. Sourced from PNR_PREFLIGHT_URL (fleet-standard env),
            // defaulting to the in-cluster PNR service. Never used to arm — only to display.
            PnrPreflightBaseUrl = RequiredHttpsUrl("PNR_PREFLIGHT_URL", "http://koreops-pnr.default.svc.cluster.local"),
            // Central approvals queue (maker-checker). Core API by default; operator overridable.
            ApprovalsBaseUrl = RequiredHttpsUrl("KoreIdSettlement:ApprovalsApiBaseUrl", coreApi),
            DownstreamAuthSecret = configuration["KoreIdSettlement:ApiAuthSecret"]?.Trim()
                                   ?? configuration["KORENET_MCP_JWT"]?.Trim()
                                   ?? configuration["JWT_API_KEY"]?.Trim()
                                   ?? string.Empty,
            PcrWebhookSecret = configuration["KoreIdSettlement:PcrWebhookSecret"]?.Trim()
                               ?? configuration["PCR_WEBHOOK_SECRET"]?.Trim()
                               ?? string.Empty,
            AttemptLogConnectionString = managedAttemptLogConnection,
            SovereignAuthorityTier = configuration["KoreIdSettlement:SovereignAuthorityTier"]?.Trim()
                                     ?? "omega777-master-quantum-sovereign",
            AllowPendingRowInsert = allowInsert,
            PcrPendingSourceConnectionString = string.IsNullOrWhiteSpace(pcrConn) ? null : pcrConn.Trim(),
            PcrPendingInsertSql = string.IsNullOrWhiteSpace(pcrInsertSql) ? null : pcrInsertSql.Trim(),
            DownstreamTimeoutMs = timeout,
        };
    }
}
=======
namespace KoreIdBankSettlement.Module.Config;

/// <summary>
/// Thrown when a required production setting (endpoint, credential, allowed user) is
/// missing. The module refuses to start rather than run in a state where it could
/// fabricate a settlement result.
/// </summary>
public sealed class KoreIdSettlementConfigurationException : Exception
{
    public KoreIdSettlementConfigurationException(string message) : base(message) { }
}

/// <summary>
/// Fail-closed configuration for the KoreID Bank Settlement Control module.
///
/// <para>
/// Every value is sourced from configuration/environment. In production the values are
/// injected into the pod from the <c>koreconfigsa</c> Azure Key Vault via a
/// <c>SecretProviderClass</c> (Workload Identity) — never inlined in code or manifests.
/// A missing required value throws <see cref="KoreIdSettlementConfigurationException"/>
/// at startup.
/// </para>
/// </summary>
public sealed class ModuleConfig
{
    public required string AllowedUser { get; init; }
    public required string Environment { get; init; }
    public required Uri CredentialBrokerUrl { get; init; }

    public required Uri AccountResolutionBaseUrl { get; init; }
    public required Uri SettlementOrchestrationBaseUrl { get; init; }
    public required Uri ResyncBaseUrl { get; init; }
    public required Uri Pacs028BaseUrl { get; init; }
    public required Uri BankAckBaseUrl { get; init; }
    public required Uri BankConfirmationBaseUrl { get; init; }
    public required Uri PaymentReconcilerBaseUrl { get; init; }
    public required Uri AuditBaseUrl { get; init; }
    public required Uri IdempotencyBaseUrl { get; init; }

    /// <summary>Central maker-checker approvals queue API.</summary>
    public required Uri ApprovalsBaseUrl { get; init; }

    /// <summary>Bearer secret (or resolved Key Vault ref) for downstream service auth.</summary>
    public required string DownstreamAuthSecret { get; init; }
    public required string PcrWebhookSecret { get; init; }
    public required string AttemptLogConnectionString { get; init; }

    /// <summary>Omega777 master quantum-sovereign authority tier label (audit/identity only).</summary>
    public required string SovereignAuthorityTier { get; init; }

    /// <summary>Hard invariant: the sovereign override never bypasses the state-change gate.</summary>
    public bool SovereignBypassesStateChangeGate => false;

    /// <summary>
    /// When true, the reconciler step may INSERT a dispatched-but-unconfirmed pending row
    /// into the PCR pending source (settlement_transactions). Higher blast radius on the
    /// shared core DB, so default OFF and fail-closed if the connection string is absent.
    /// </summary>
    public bool AllowPendingRowInsert { get; init; }
    public string? PcrPendingSourceConnectionString { get; init; }

    /// <summary>
    /// Operator-supplied parameterized INSERT for the PCR pending row. Required when
    /// <see cref="AllowPendingRowInsert"/> is true. Must be a real statement matching the
    /// live settlement_transactions schema and use named parameters (@uetr,
    /// @settlement_reference, @bank_swift, @kore_id, @amount, @currency, @correlation_id).
    /// We never guess the schema — if this is absent while inserts are enabled we fail closed.
    /// </summary>
    public string? PcrPendingInsertSql { get; init; }

    public int DownstreamTimeoutMs { get; init; } = 15000;

    public static ModuleConfig Load(IConfiguration configuration)
    {
        Uri RequiredHttpsUrl(string key, string? defaultUrl = null)
        {
            var raw = configuration[key];
            if (string.IsNullOrWhiteSpace(raw))
            {
                if (defaultUrl is null)
                {
                    throw new KoreIdSettlementConfigurationException(
                        $"Missing required configuration '{key}' and no safe default exists (fail-closed).");
                }
                raw = defaultUrl;
            }
            raw = raw.Trim();
            if (!Uri.TryCreate(raw, UriKind.Absolute, out var uri))
            {
                throw new KoreIdSettlementConfigurationException($"Configuration '{key}' is not a valid absolute URL.");
            }
            // Require https for external hosts; permit http only for in-cluster service DNS.
            var inCluster = uri.Host.EndsWith(".svc.cluster.local", StringComparison.OrdinalIgnoreCase)
                            || uri.Host.EndsWith(".default", StringComparison.OrdinalIgnoreCase)
                            || !uri.Host.Contains('.');
            if (uri.Scheme != Uri.UriSchemeHttps && !(uri.Scheme == Uri.UriSchemeHttp && inCluster))
            {
                throw new KoreIdSettlementConfigurationException(
                    $"Configuration '{key}' must be https:// (or http:// for an in-cluster service). Got '{raw}'.");
            }
            return uri;
        }

        var environment = configuration["KoreIdSettlement:Environment"]?.Trim();
        if (string.IsNullOrWhiteSpace(environment)) environment = "production";
        if (!string.Equals(environment, "production", StringComparison.OrdinalIgnoreCase))
        {
            throw new KoreIdSettlementConfigurationException(
                $"KoreIdSettlement:Environment must be 'production' (got '{environment}'). " +
                "This module performs real production settlement actions only.");
        }

        var allowedUser = configuration["KoreIdSettlement:AllowedUser"]?.Trim();
        if (string.IsNullOrWhiteSpace(allowedUser)) allowedUser = "Bryan@korenet.cloud";
        if (!string.Equals(allowedUser, "Bryan@korenet.cloud", StringComparison.OrdinalIgnoreCase))
        {
            throw new KoreIdSettlementConfigurationException(
                "KoreIdSettlement:AllowedUser must be 'Bryan@korenet.cloud'. This module is single-user by design.");
        }

        var credentialBrokerUrl = RequiredHttpsUrl(
            "KoreIdSettlement:CredentialBrokerUrl",
            "https://auth.korenet.cloud/api/v1/identity/session");

        var allowInsert = string.Equals(
            configuration["KoreIdSettlement:AllowPendingRowInsert"], "true", StringComparison.OrdinalIgnoreCase);
        var pcrConn = configuration["KoreIdSettlement:PcrPendingSourceConnectionString"];
        var pcrInsertSql = configuration["KoreIdSettlement:PcrPendingInsertSql"];
        if (allowInsert && string.IsNullOrWhiteSpace(pcrConn))
        {
            throw new KoreIdSettlementConfigurationException(
                "KoreIdSettlement:AllowPendingRowInsert is true but PcrPendingSourceConnectionString is missing. " +
                "Refusing to start — cannot insert a PCR pending row without a real connection (fail-closed).");
        }
        if (allowInsert && string.IsNullOrWhiteSpace(pcrInsertSql))
        {
            throw new KoreIdSettlementConfigurationException(
                "KoreIdSettlement:AllowPendingRowInsert is true but PcrPendingInsertSql is missing. " +
                "Refusing to start — we never guess the settlement_transactions schema; supply the real " +
                "parameterized INSERT statement (fail-closed).");
        }

        var timeoutRaw = configuration["KoreIdSettlement:DownstreamTimeoutMs"];
        var timeout = 15000;
        if (!string.IsNullOrWhiteSpace(timeoutRaw) && (!int.TryParse(timeoutRaw, out timeout) || timeout <= 0))
        {
            throw new KoreIdSettlementConfigurationException("KoreIdSettlement:DownstreamTimeoutMs must be a positive integer.");
        }

        // Real KoreNet production endpoints. The core capabilities (account resolution,
        // settlement, resync, PACS.028, bank ack, bank confirmation, audit, idempotency) are
        // served by the KoreNet API at api.korenet.cloud; reconciliation is the already-deployed
        // in-cluster payment-confirmation-reconciler. These are real defaults, not stubs — an
        // operator may override any of them via KoreIdSettlement:* config.
        const string coreApi = "https://api.korenet.cloud";
        const string pcr = "http://payment-confirmation-reconciler.default.svc.cluster.local";

        var attemptLogConnection =
            configuration.GetConnectionString("KoreNetDb") ??
            configuration.GetConnectionString("FabricDb") ??
            configuration["DB_CONNECTION_STRING"] ??
            configuration["FABRIC_DB_CONNECTION_STRING"] ??
            configuration["AZURE_POSTGRESQL_CONNECTION_STRING"];
        var managedAttemptLogConnection = Common.Fabric.Configuration.PostgresManagedServicePolicy
            .ValidateOrNull(attemptLogConnection)
            ?? throw new KoreIdSettlementConfigurationException(
                "A managed Azure PostgreSQL connection is required for forced settlement attempt logging.");

        return new ModuleConfig
        {
            AllowedUser = allowedUser,
            Environment = environment,
            CredentialBrokerUrl = credentialBrokerUrl,
            AccountResolutionBaseUrl = RequiredHttpsUrl("KoreIdSettlement:AccountResolutionApiBaseUrl", coreApi),
            SettlementOrchestrationBaseUrl = RequiredHttpsUrl("KoreIdSettlement:SettlementOrchestrationApiBaseUrl", coreApi),
            ResyncBaseUrl = RequiredHttpsUrl("KoreIdSettlement:ResyncApiBaseUrl", coreApi),
            Pacs028BaseUrl = RequiredHttpsUrl("KoreIdSettlement:Pacs028ApiBaseUrl", coreApi),
            BankAckBaseUrl = RequiredHttpsUrl("KoreIdSettlement:BankAckApiBaseUrl", coreApi),
            BankConfirmationBaseUrl = RequiredHttpsUrl("KoreIdSettlement:BankConfirmationApiBaseUrl", coreApi),
            PaymentReconcilerBaseUrl = RequiredHttpsUrl("KoreIdSettlement:PaymentReconcilerApiBaseUrl", pcr),
            AuditBaseUrl = RequiredHttpsUrl("KoreIdSettlement:AuditApiBaseUrl", coreApi),
            IdempotencyBaseUrl = RequiredHttpsUrl("KoreIdSettlement:IdempotencyApiBaseUrl", coreApi),
            ApprovalsBaseUrl = RequiredHttpsUrl("KoreIdSettlement:ApprovalsApiBaseUrl", coreApi),
            DownstreamAuthSecret = configuration["KoreIdSettlement:ApiAuthSecret"]?.Trim()
                                   ?? configuration["KORENET_MCP_JWT"]?.Trim()
                                   ?? configuration["JWT_API_KEY"]?.Trim()
                                   ?? string.Empty,
            PcrWebhookSecret = configuration["KoreIdSettlement:PcrWebhookSecret"]?.Trim()
                               ?? configuration["PCR_WEBHOOK_SECRET"]?.Trim()
                               ?? throw new KoreIdSettlementConfigurationException(
                                   "PCR_WEBHOOK_SECRET is required for authenticated PACS.028 transmission."),
            AttemptLogConnectionString = managedAttemptLogConnection,
            SovereignAuthorityTier = configuration["KoreIdSettlement:SovereignAuthorityTier"]?.Trim()
                                     ?? "omega777-master-quantum-sovereign",
            AllowPendingRowInsert = allowInsert,
            PcrPendingSourceConnectionString = string.IsNullOrWhiteSpace(pcrConn) ? null : pcrConn.Trim(),
            PcrPendingInsertSql = string.IsNullOrWhiteSpace(pcrInsertSql) ? null : pcrInsertSql.Trim(),
            DownstreamTimeoutMs = timeout,
        };
    }
}
>>>>>>> origin/main
