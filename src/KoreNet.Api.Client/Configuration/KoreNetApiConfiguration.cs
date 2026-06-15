using System.Security.Cryptography.X509Certificates;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Options;
using Microsoft.Extensions.Logging;

namespace KoreNet.Configuration
{
    public class KoreNetApiConfiguration
    {
        public string Environment { get; set; } = "Production";
        public ApiEndpoints BaseUrls { get; set; } = new();
        public AuthenticationConfig Authentication { get; set; } = new();
        public TimeoutConfig Timeout { get; set; } = new();
        public LoggingConfig Logging { get; set; } = new();
        public FeaturesConfig Features { get; set; } = new();
    }

    public class ApiEndpoints
    {
        public string KeyManagement { get; set; } = string.Empty;
        public string Authentication { get; set; } = string.Empty;
        public string Identity { get; set; } = string.Empty;
        public string LickVerification { get; set; } = string.Empty;
        public string OpenBanking { get; set; } = string.Empty;
    }

    public class AuthenticationConfig
    {
        public string Type { get; set; } = "ClientCertificate";
        public string CertificateStore { get; set; } = "CurrentUser\\My";
        public string PrimaryCertificate { get; set; } = string.Empty;
        public string VIPCertificate { get; set; } = string.Empty;
        public string KeyVault { get; set; } = "korenet-kv";
        public string ApiKeyHeader { get; set; } = "X-API-Key";
    }

    public class TimeoutConfig
    {
        public int DefaultTimeoutSeconds { get; set; } = 30;
        public int ConnectionTimeoutSeconds { get; set; } = 10;
        public int RetryAttempts { get; set; } = 3;
        public int RetryDelaySeconds { get; set; } = 2;
    }

    public class LoggingConfig
    {
        public string LogLevel { get; set; } = "Information";
        public bool LogApiRequests { get; set; } = true;
        public bool LogResponseBodies { get; set; } = false;
        public bool LogSensitiveData { get; set; } = false;
    }

    public class FeaturesConfig
    {
        public bool EnableHealthCheck { get; set; } = true;
        public bool EnableMetrics { get; set; } = true;
        public bool EnableTracing { get; set; } = true;
        public bool EnableCircuitBreaker { get; set; } = true;
    }
}

