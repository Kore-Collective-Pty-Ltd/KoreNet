namespace KoreNet.Shared.Constants;

/// <summary>
/// KoreNet system constants
/// </summary>
public static class KoreNetConstants
{
    public const string Version = "7.7.7";
    public const string ServicePrefix = "korenet";
    
    /// <summary>
    /// Default endpoints
    /// </summary>
    public static class Endpoints
    {
        public const string ApiBaseUrl = "https://api.korenet.cloud";
        public const string FabricGrpcInternal = "fabric-grpc.korenet-prod.svc.cluster.local:50051";
        public const string FabricGrpcExternal = "fabric.korenet.cloud:443";
        public const string VaultEndpoint = "https://vault.korenet.cloud";
        public const string SettlementEndpoint = "https://settlement.korenet.cloud";
        public const string OmegaPortalEndpoint = "https://omega-portal.korenet.cloud";
    }
    
    /// <summary>
    /// Default namespaces
    /// </summary>
    public static class Namespaces
    {
        public const string Production = "korenet";
        public const string Staging = "korenet-staging";
        public const string Development = "korenet-dev";
    }
    
    /// <summary>
    /// Cache keys
    /// </summary>
    public static class CacheKeys
    {
        public const string VaultPrefix = "vault:";
        public const string TransactionPrefix = "txn:";
        public const string SessionPrefix = "session:";
        public const string RolePrefix = "role:";
        public const string ConfigPrefix = "config:";
    }
    
    /// <summary>
    /// Message queue topics
    /// </summary>
    public static class MessageTopics
    {
        public const string TransactionCreated = "korenet.transaction.created";
        public const string TransactionUpdated = "korenet.transaction.updated";
        public const string TransactionCompleted = "korenet.transaction.completed";
        public const string VaultUpdated = "korenet.vault.updated";
        public const string ComplianceAlert = "korenet.compliance.alert";
        public const string ULLBroadcast = "korenet.ull.broadcast";
    }
    
    /// <summary>
    /// HTTP header names
    /// </summary>
    public static class Headers
    {
        public const string KoreId = "X-Kore-Id";
        public const string UETR = "X-UETR";
        public const string LickSignature = "X-Lick-Signature";
        public const string LickTimestamp = "X-Lick-Timestamp";
        public const string CorrelationId = "X-Correlation-Id";
        public const string RequestId = "X-Request-Id";
        public const string TraceId = "X-Trace-Id";
        public const string SpanId = "X-Span-Id";
        public const string Corridor = "X-Corridor";
        public const string ServiceName = "X-Service-Name";
        public const string ServiceVersion = "X-Service-Version";
    }

    /// <summary>
    /// Azure Service Bus error topics — error routing table.
    /// Every caught error MUST route to the correct topic.
    /// </summary>
    public static class ErrorTopics
    {
        public const string Payment = "korenet-payment-errors";
        public const string Settlement = "korenet-settlement-errors";
        public const string Compliance = "korenet-compliance-errors";
        public const string Infrastructure = "korenet-infrastructure-errors";
        public const string Vault = "korenet-vault-errors";
        public const string Auth = "korenet-vault-errors"; // auth errors go to vault topic
        public const string Default = "korenet-infrastructure-errors";
    }

    /// <summary>
    /// Azure Service Bus KoreChain event topics.
    /// </summary>
    public static class ChainTopics
    {
        public const string ChainEvents = "korenet-chain-events";
        public const string Escrow = "korenet-escrow-events";
        public const string Settlement = "korenet-settlement-events";
        public const string Payment = "korenet-payment-events";
        public const string Vault = "korenet-vault-events";
        public const string Compliance = "korenet-compliance-events";
    }

    /// <summary>
    /// Standard KoreNet service identifiers.
    /// </summary>
    public static class ServiceNames
    {
        public const string KoreNetApi = "korenet-api";
        public const string KoreOrchestrator = "kore-orchestrator";
        public const string KoreChain = "kore-chain";
        public const string Sentinel = "sentinel";
        public const string SATOSHI = "satoshi-settlement";
        public const string PaymentRecon = "payment-reconciliation";
        public const string LICK = "lick";
        public const string KoreVault = "kore-vault";
        public const string KoreSettlement = "kore-settlement";
        public const string KoreLedger = "kore-ledger";
        public const string KorePassport = "kore-passport";
        public const string KESF = "kesf";
        public const string AfricanAI = "african-ai-engine";
        public const string KoreAudit = "kore-audit";
    }

    /// <summary>
    /// Current sovereign build version.
    /// </summary>
    public static class Build
    {
        public const string Version = "77.7.38";
        public const string Registry = "korenetsacr.azurecr.io";
        public const string Namespace = "default";
    }
}
