using Microsoft.Extensions.Configuration;

namespace KoreNet.API.Services
{
    /// <summary>
    /// Resolves FNB API OAuth credentials from configuration (env, appsettings, Key Vault CSI).
    /// </summary>
    public static class FnbApiCredentialResolver
    {
        public static string? ResolveClientId(IConfiguration configuration) =>
            FirstNonEmpty(
                configuration["FnbApi:ClientId"],
                configuration["FNB_CLIENT_ID"],
                Environment.GetEnvironmentVariable("FnbApi__ClientId"),
                Environment.GetEnvironmentVariable("FNB_CLIENT_ID"));

        public static string? ResolveClientSecret(IConfiguration configuration) =>
            FirstNonEmpty(
                configuration["FnbApi:ClientSecret"],
                configuration["FNB_CLIENT_SECRET"],
                Environment.GetEnvironmentVariable("FnbApi__ClientSecret"),
                Environment.GetEnvironmentVariable("FNB_CLIENT_SECRET"));

        public static string ResolveBaseUrl(IConfiguration configuration) =>
            FirstNonEmpty(
                configuration["FnbApi:BaseUrl"],
                Environment.GetEnvironmentVariable("FnbApi__BaseUrl"),
                Environment.GetEnvironmentVariable("FNB_API_BASE"))
            ?? "https://api.fnb.co.za";

        public static string ResolveRtcBaseUrl(IConfiguration configuration) =>
            FirstNonEmpty(
                configuration["FnbApi:RtcBaseUrl"],
                configuration["FnbApi:ConnectBaseUrl"],
                Environment.GetEnvironmentVariable("FnbApi__RtcBaseUrl"),
                Environment.GetEnvironmentVariable("FnbApi__ConnectBaseUrl"),
                Environment.GetEnvironmentVariable("FNB_CONNECT_BASE"))
            ?? ResolveBaseUrl(configuration);

        public static string ResolveIntegrationBaseUrl(IConfiguration configuration) =>
            FirstNonEmpty(
                configuration["FnbApi:IntegrationBaseUrl"],
                Environment.GetEnvironmentVariable("FnbApi__IntegrationBaseUrl"),
                Environment.GetEnvironmentVariable("FNB_INTEGRATION_BASE"))
            ?? "https://integration.fnb.co.za";

        public static void EnsureOAuthConfigured(IConfiguration configuration)
        {
            if (string.IsNullOrWhiteSpace(ResolveClientId(configuration))
                || string.IsNullOrWhiteSpace(ResolveClientSecret(configuration)))
            {
                throw new InvalidOperationException("FNB OAuth credentials are not configured");
            }
        }

        private static string? FirstNonEmpty(params string?[] values)
        {
            foreach (var value in values)
            {
                if (!string.IsNullOrWhiteSpace(value))
                {
                    return value.Trim();
                }
            }

            return null;
        }
    }
}
