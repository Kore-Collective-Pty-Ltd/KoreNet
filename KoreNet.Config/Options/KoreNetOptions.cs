namespace KoreNet.Config.Options;

/// <summary>
/// Main KoreNet configuration options
/// </summary>
public class KoreNetOptions
{
    public const string SectionName = "KoreNet";
    
    public string Environment { get; set; } = "Production";
    public string Version { get; set; } = "7.7.7";
    public string ServiceName { get; set; } = "KoreNet";
    public bool EnableTelemetry { get; set; } = true;
    public bool EnableHealthChecks { get; set; } = true;
    
    public ApiOptions Api { get; set; } = new();
    public FabricOptions Fabric { get; set; } = new();
    public SecurityOptions Security { get; set; } = new();
    public CacheOptions Cache { get; set; } = new();
    public MessagingOptions Messaging { get; set; } = new();
}

/// <summary>
/// API configuration options
/// </summary>
public class ApiOptions
{
    public string BaseUrl { get; set; } = "https://api.korenet.cloud";
    public int TimeoutSeconds { get; set; } = 30;
    public int MaxRetries { get; set; } = 3;
    public bool EnableRateLimiting { get; set; } = true;
    public int RateLimitPerMinute { get; set; } = 1000;
}

/// <summary>
/// Fabric layer configuration options
/// </summary>
public class FabricOptions
{
    public string GrpcEndpoint { get; set; } = "fabric-grpc.korenet-prod.svc.cluster.local:50051";
    public string ExternalGrpcEndpoint { get; set; } = "fabric.korenet.com:443";
    public bool UseTls { get; set; } = true;
    public int TimeoutSeconds { get; set; } = 60;
}

/// <summary>
/// Security configuration options
/// </summary>
public class SecurityOptions
{
    public string JwtSecret { get; set; } = string.Empty;
    public string JwtIssuer { get; set; } = "korenet.cloud";
    public string JwtAudience { get; set; } = "korenet-api";
    public int JwtExpirationMinutes { get; set; } = 60;
    public string LickKeyVaultUrl { get; set; } = string.Empty;
    public bool EnableLickSigning { get; set; } = true;
}

/// <summary>
/// Cache configuration options - Azure Cache for Redis
/// </summary>
public class CacheOptions
{
    public string AzureRedisCacheConnectionString { get; set; } = string.Empty;
    public int DefaultExpirationMinutes { get; set; } = 30;
    public bool EnableDistributedCache { get; set; } = true;
    public bool UseSsl { get; set; } = true;
    public int Port { get; set; } = 6380;
}

/// <summary>
/// Messaging configuration options - Azure Service Bus (primary), Redis (fallback)
/// </summary>
public class MessagingOptions
{
    public string ServiceBusConnectionString { get; set; } = string.Empty;
    public string ServiceBusNamespace { get; set; } = "korenet-servicebus";
    public string TopicName { get; set; } = "korenet-events";
    public string SubscriptionName { get; set; } = "korenet-api";
    public bool EnableMessageBus { get; set; } = true;
    public bool EnableServiceBus { get; set; } = true;
    public bool EnableRedis { get; set; } = true;
    public bool EnableRabbitMQ { get; set; } = false;
}
