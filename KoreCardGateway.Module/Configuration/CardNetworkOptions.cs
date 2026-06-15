namespace KoreCardGateway.Module.Configuration;

public class CardNetworkOptions
{
    public NetworkConfig Visa { get; set; } = new();
    public NetworkConfig MasterCard { get; set; } = new();
    public NetworkConfig Amex { get; set; } = new();
    public NetworkConfig Discover { get; set; } = new();
    public NetworkConfig UnionPay { get; set; } = new();
}

public class NetworkConfig
{
    public string BaseUrl { get; set; } = string.Empty;
    public string ApiKey { get; set; } = string.Empty;
    public string MerchantId { get; set; } = string.Empty;
    public string TerminalId { get; set; } = string.Empty;
    public bool Enabled { get; set; } = true;
    public int Timeout { get; set; } = 30000;
    public RetryPolicyConfig RetryPolicy { get; set; } = new();
    
    public string ClientCertificatePath { get; set; } = string.Empty;
    public string ClientCertificatePassword { get; set; } = string.Empty;
    public string ClientId { get; set; } = string.Empty;
    public string ClientSecret { get; set; } = string.Empty;
    
    public string AcquiringBin { get; set; } = string.Empty;
    public string AcquirerCountryCode { get; set; } = string.Empty;
    
    public string PartnerId { get; set; } = string.Empty;
    public string ParticipationId { get; set; } = string.Empty;
    public string ConsumerKey { get; set; } = string.Empty;
    public string SigningKey { get; set; } = string.Empty;
}

public class RetryPolicyConfig
{
    public int MaxRetries { get; set; } = 3;
    public int BackoffMs { get; set; } = 500;
}
