using System;
using System.Threading.Tasks;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Middleware
{
    public class BofaApiKeyAuthenticationMiddleware
    {
        private readonly RequestDelegate _next;
        private readonly ILogger<BofaApiKeyAuthenticationMiddleware> _logger;
        private static string? _prologisApiKey;
        private static string? _dstarApiKey;
        private static string? _nvcApiKey;
        private static string? _bhbApiKey;
        private static string? _jpmApiKey;
        private static string? _barclaysApiKey;
        private static string? _boaApiKey;
        private static string? _eliteApiKey;
        private static DateTime _lastKeyRefresh = DateTime.MinValue;
        private static readonly TimeSpan KeyRefreshInterval = TimeSpan.FromHours(1);

        public BofaApiKeyAuthenticationMiddleware(
            RequestDelegate next,
            ILogger<BofaApiKeyAuthenticationMiddleware> logger)
        {
            _next = next;
            _logger = logger;
        }

        public async Task InvokeAsync(HttpContext context)
        {
            var host = context.Request.Host.Host.ToLowerInvariant();

            // Only apply to bank subdomains
            if (!host.Contains("prologis.bank.korenet.cloud") && 
                !host.Contains("dstar.bank.korenet.cloud") &&
                !host.Contains("nvc.bank.korenet.cloud") &&
                !host.Contains("bhb.bank.korenet.cloud") &&
                !host.Contains("jpm.bank.korenet.cloud") &&
                !host.Contains("barclays.bank.korenet.cloud") &&
                !host.Contains("boa.korenet.cloud") &&
                !host.Contains("elite.korenet.cloud"))
            {
                await _next(context);
                return;
            }

            // Skip authentication for health endpoints
            if (context.Request.Path.StartsWithSegments("/api/bank-of-america/health") ||
                context.Request.Path.StartsWithSegments("/api/bank/health"))
            {
                await _next(context);
                return;
            }

            // Refresh keys if needed
            if (DateTime.UtcNow - _lastKeyRefresh > KeyRefreshInterval)
            {
                await RefreshApiKeysAsync();
            }

            // Validate API key
            if (!context.Request.Headers.TryGetValue("X-API-Key", out var providedApiKey))
            {
                _logger.LogWarning("[BOFA-AUTH] Missing X-API-Key header for host: {Host}", host);
                context.Response.StatusCode = 401;
                await context.Response.WriteAsJsonAsync(new
                {
                    error = "Missing X-API-Key header",
                    message = "API key authentication is required for Bank of America endpoints"
                });
                return;
            }

            string? expectedApiKey = null;
            string accountType = "";

            if (host.Contains("prologis.bank.korenet.cloud"))
            {
                expectedApiKey = _prologisApiKey;
                accountType = "PROLOGIS";
            }
            else if (host.Contains("boa.korenet.cloud"))
            {
                expectedApiKey = _boaApiKey;
                accountType = "BOA";
            }
            else if (host.Contains("dstar.bank.korenet.cloud"))
            {
                expectedApiKey = _dstarApiKey;
                accountType = "DSTAR";
            }
            else if (host.Contains("nvc.bank.korenet.cloud"))
            {
                expectedApiKey = _nvcApiKey;
                accountType = "NVC";
            }
            else if (host.Contains("bhb.bank.korenet.cloud"))
            {
                expectedApiKey = _bhbApiKey;
                accountType = "BHB";
            }
            else if (host.Contains("jpm.bank.korenet.cloud"))
            {
                expectedApiKey = _jpmApiKey;
                accountType = "JPM";
            }
            else if (host.Contains("barclays.bank.korenet.cloud"))
            {
                expectedApiKey = _barclaysApiKey;
                accountType = "BARCLAYS";
            }
            else if (host.Contains("elite.korenet.cloud"))
            {
                expectedApiKey = _eliteApiKey;
                accountType = "ELITE";
            }

            if (string.IsNullOrEmpty(expectedApiKey))
            {
                _logger.LogError("[BOFA-AUTH] API key not configured for {AccountType}", accountType);
                context.Response.StatusCode = 500;
                await context.Response.WriteAsJsonAsync(new
                {
                    error = "API key not configured",
                    message = "Server configuration error"
                });
                return;
            }

            if (providedApiKey != expectedApiKey)
            {
                _logger.LogWarning("[BOFA-AUTH] Invalid API key for {AccountType} from {RemoteIp}", 
                    accountType, context.Connection.RemoteIpAddress);
                context.Response.StatusCode = 401;
                await context.Response.WriteAsJsonAsync(new
                {
                    error = "Invalid API key",
                    message = "The provided API key is not valid for this endpoint"
                });
                return;
            }

            _logger.LogInformation("[BOFA-AUTH] Authenticated request for {AccountType}", accountType);
            await _next(context);
        }

        private async Task RefreshApiKeysAsync()
        {
            try
            {
                var keyVaultUrl = "https://koreconfigsa.vault.azure.net/";
                var credential = new DefaultAzureCredential();
                var client = new SecretClient(new Uri(keyVaultUrl), credential);

                // Fetch Prologis API key
                try
                {
                    var prologisSecret = await client.GetSecretAsync("BOFA-PROLOGIS-API-KEY");
                    _prologisApiKey = prologisSecret.Value.Value;
                    _logger.LogInformation("[BOFA-AUTH] Refreshed Prologis API key from Key Vault");
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "[BOFA-AUTH] Could not fetch BOFA-PROLOGIS-API-KEY, using fallback");
                    _prologisApiKey = Environment.GetEnvironmentVariable("BOFA_PROLOGIS_API_KEY") 
                        ?? $"prologis-dev-key-{DateTime.UtcNow:yyyyMMddHHmmss}";
                }

                // Fetch DSTAR API key
                try
                {
                    var dstarSecret = await client.GetSecretAsync("BOFA-DSTAR-API-KEY");
                    _dstarApiKey = dstarSecret.Value.Value;
                    _logger.LogInformation("[BOFA-AUTH] Refreshed DSTAR API key from Key Vault");
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "[BOFA-AUTH] Could not fetch BOFA-DSTAR-API-KEY, using fallback");
                    _dstarApiKey = Environment.GetEnvironmentVariable("BOFA_DSTAR_API_KEY") 
                        ?? $"dstar-dev-key-{DateTime.UtcNow:yyyyMMddHHmmss}";
                }

                // Fetch NVC API key
                try
                {
                    var nvcSecret = await client.GetSecretAsync("NVC-API-KEY");
                    _nvcApiKey = nvcSecret.Value.Value;
                    _logger.LogInformation("[BANK-AUTH] Refreshed NVC API key from Key Vault");
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "[BANK-AUTH] Could not fetch NVC-API-KEY, using fallback");
                    _nvcApiKey = Environment.GetEnvironmentVariable("NVC_API_KEY") 
                        ?? $"nvc-dev-key-{DateTime.UtcNow:yyyyMMddHHmmss}";
                }

                // Fetch BHB API key
                try
                {
                    var bhbSecret = await client.GetSecretAsync("BHB-API-KEY");
                    _bhbApiKey = bhbSecret.Value.Value;
                    _logger.LogInformation("[BANK-AUTH] Refreshed BHB API key from Key Vault");
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "[BANK-AUTH] Could not fetch BHB-API-KEY, using fallback");
                    _bhbApiKey = Environment.GetEnvironmentVariable("BHB_API_KEY") 
                        ?? $"bhb-dev-key-{DateTime.UtcNow:yyyyMMddHHmmss}";
                }

                // Fetch JPM API key
                try
                {
                    var jpmSecret = await client.GetSecretAsync("JPM-API-KEY");
                    _jpmApiKey = jpmSecret.Value.Value;
                    _logger.LogInformation("[BANK-AUTH] Refreshed JPM API key from Key Vault");
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "[BANK-AUTH] Could not fetch JPM-API-KEY, using fallback");
                    _jpmApiKey = Environment.GetEnvironmentVariable("JPM_API_KEY") 
                        ?? $"jpm-dev-key-{DateTime.UtcNow:yyyyMMddHHmmss}";
                }

                // Fetch Barclays API key
                try
                {
                    var barclaysSecret = await client.GetSecretAsync("BARCLAYS-API-KEY");
                    _barclaysApiKey = barclaysSecret.Value.Value;
                    _logger.LogInformation("[BANK-AUTH] Refreshed Barclays API key from Key Vault");
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "[BANK-AUTH] Could not fetch BARCLAYS-API-KEY, using fallback");
                    _barclaysApiKey = Environment.GetEnvironmentVariable("BARCLAYS_API_KEY") 
                        ?? $"barclays-dev-key-{DateTime.UtcNow:yyyyMMddHHmmss}";
                }

                // Fetch BOA (Bank of America) API key
                try
                {
                    var boaSecret = await client.GetSecretAsync("BOA-API-KEY");
                    _boaApiKey = boaSecret.Value.Value;
                    _logger.LogInformation("[BOFA-AUTH] Refreshed BOA API key from Key Vault");
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "[BOFA-AUTH] Could not fetch BOA-API-KEY, using fallback");
                    _boaApiKey = Environment.GetEnvironmentVariable("BOA_API_KEY") 
                        ?? $"boa-dev-key-{DateTime.UtcNow:yyyyMMddHHmmss}";
                }

                // Fetch Elite API key
                try
                {
                    var eliteSecret = await client.GetSecretAsync("ELITE-API-KEY");
                    _eliteApiKey = eliteSecret.Value.Value;
                    _logger.LogInformation("[BANK-AUTH] Refreshed Elite API key from Key Vault");
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "[BANK-AUTH] Could not fetch ELITE-API-KEY, using fallback");
                    _eliteApiKey = Environment.GetEnvironmentVariable("ELITE_API_KEY") 
                        ?? $"elite-dev-key-{DateTime.UtcNow:yyyyMMddHHmmss}";
                }

                _lastKeyRefresh = DateTime.UtcNow;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[BOFA-AUTH] Error refreshing API keys from Key Vault");
                
                // Use environment variables as fallback
                _prologisApiKey ??= Environment.GetEnvironmentVariable("BOFA_PROLOGIS_API_KEY") 
                    ?? $"prologis-dev-key-{DateTime.UtcNow:yyyyMMddHHmmss}";
                _dstarApiKey ??= Environment.GetEnvironmentVariable("BOFA_DSTAR_API_KEY") 
                    ?? $"dstar-dev-key-{DateTime.UtcNow:yyyyMMddHHmmss}";
                _nvcApiKey ??= Environment.GetEnvironmentVariable("NVC_API_KEY") 
                    ?? $"nvc-dev-key-{DateTime.UtcNow:yyyyMMddHHmmss}";
                _bhbApiKey ??= Environment.GetEnvironmentVariable("BHB_API_KEY") 
                    ?? $"bhb-dev-key-{DateTime.UtcNow:yyyyMMddHHmmss}";
                _jpmApiKey ??= Environment.GetEnvironmentVariable("JPM_API_KEY") 
                    ?? $"jpm-dev-key-{DateTime.UtcNow:yyyyMMddHHmmss}";
                _barclaysApiKey ??= Environment.GetEnvironmentVariable("BARCLAYS_API_KEY") 
                    ?? $"barclays-dev-key-{DateTime.UtcNow:yyyyMMddHHmmss}";
                _boaApiKey ??= Environment.GetEnvironmentVariable("BOA_API_KEY") 
                    ?? $"boa-dev-key-{DateTime.UtcNow:yyyyMMddHHmmss}";
                _eliteApiKey ??= Environment.GetEnvironmentVariable("ELITE_API_KEY") 
                    ?? $"elite-dev-key-{DateTime.UtcNow:yyyyMMddHHmmss}";
            }
        }
    }
}
