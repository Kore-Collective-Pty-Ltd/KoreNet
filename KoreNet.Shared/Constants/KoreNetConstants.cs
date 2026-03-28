namespace KoreNet.Shared.Constants;

/// <summary>
/// KoreNet system constants
/// </summary>
public static class KoreNetConstants
{
    public const string Version = "77777.7.7";
    public const string ServicePrefix = "korenet";
    
    /// <summary>
    /// Default endpoints
    /// </summary>
    public static class Endpoints
    {
        public const string ApiBaseUrl = "https://api.korenet.cloud";
        public const string FabricGrpcInternal = "fabric-grpc.korenet-prod.svc.cluster.local:50051";
        public const string FabricGrpcExternal = "fabric.korenet.com:443";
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
    }
}
