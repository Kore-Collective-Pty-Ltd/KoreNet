using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using KMA.Module.Models;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using System.Security.Cryptography;

namespace KMA.Module.Services
{
    /// <summary>
    /// KMA Address Registry Service - Manages KMA address registration and resolution
    /// KMA Address format: $user@kma.korenet.cloud
    /// Version: 7.7.7 - Genesis Celestial Quantum State
    /// </summary>
    public class KMAAddressRegistryService : IKMAAddressRegistryService
    {
        private readonly ILogger<KMAAddressRegistryService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ILickSigner _lickSigner;
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly IConfiguration _configuration;

        private readonly string _apiBaseUrl;
        private const string KMA_DOMAIN = "kma.korenet.cloud";

        // In-memory cache for address lookups (in production, use Redis)
        private static readonly ConcurrentDictionary<string, KMAAddress> AddressCache = new();
        private static readonly ConcurrentDictionary<string, string> UsernameToAddressMap = new();
        private static readonly ConcurrentDictionary<string, List<string>> KoreIdToAddressesMap = new();

        // Username validation regex
        private static readonly Regex UsernameRegex = new(@"^[a-zA-Z0-9][a-zA-Z0-9._-]{1,30}[a-zA-Z0-9]$", RegexOptions.Compiled);

        public KMAAddressRegistryService(
            ILogger<KMAAddressRegistryService> logger,
            IAuditTrail auditTrail,
            ILickSigner lickSigner,
            IHttpClientFactory httpClientFactory,
            IConfiguration configuration)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickSigner = lickSigner;
            _httpClientFactory = httpClientFactory;
            _configuration = configuration;

            _apiBaseUrl = configuration["KoreNet:ApiBaseUrl"]
                ?? Environment.GetEnvironmentVariable("KORENET_API_URL")
                ?? "https://api.korenet.cloud/api";

            _logger.LogInformation("KMAAddressRegistryService initialized with domain: {Domain}", KMA_DOMAIN);
        }

        public async Task<KMAAddressRegistrationResult> RegisterAsync(
            KMAAddressRegistrationRequest request,
            CancellationToken ct = default)
        {
            var traceId = GenerateTraceId("REG");
            _logger.LogInformation("Registering KMA address for username: {Username}, TraceId: {TraceId}",
                request.Username, traceId);

            try
            {
                // Validate username format
                if (!ValidateUsernameFormat(request.Username))
                {
                    return new KMAAddressRegistrationResult
                    {
                        Success = false,
                        TraceId = traceId,
                        ErrorMessage = "Invalid username format. Must be 3-32 alphanumeric characters, dots, underscores, or hyphens. Cannot start or end with special characters."
                    };
                }

                // Check if username is available
                var isAvailable = await IsAvailableAsync(request.Username, ct);
                if (!isAvailable)
                {
                    return new KMAAddressRegistrationResult
                    {
                        Success = false,
                        TraceId = traceId,
                        ErrorMessage = $"Username '{request.Username}' is already taken."
                    };
                }

                // Generate KMA address
                var kmaAddress = FormatKmaAddress(request.Username);
                var koreId = string.IsNullOrEmpty(request.KoreId) ? GenerateKoreId("07") : request.KoreId;

                // Create address record
                var address = new KMAAddress
                {
                    Address = kmaAddress,
                    Username = request.Username.ToLower(),
                    Domain = KMA_DOMAIN,
                    KoreId = koreId,
                    DisplayName = request.DisplayName,
                    PreferredCurrency = request.PreferredCurrency,
                    SupportedCurrencies = request.SupportedCurrencies,
                    SupportedCryptos = request.SupportedCryptos,
                    VaultId = request.VaultId,
                    InfinityAccountId = request.InfinityAccountId,
                    TreasuryId = request.TreasuryId,
                    IsVerified = false,
                    IsActive = true,
                    CreatedAt = DateTime.UtcNow,
                    Metadata = new KMAAddressMetadata
                    {
                        Protocol = "KMA",
                        Version = "1.0.0",
                        Ecosystem = "KoreNet",
                        QuantumState = "ENTANGLED",
                        LickEnabled = true,
                        TravelRuleCompliant = true,
                        Extensions = new Dictionary<string, object>
                        {
                            ["infinityPullEnabled"] = request.EnableInfinityPull,
                            ["treasuryPullEnabled"] = request.EnableTreasuryPull,
                            ["cryptoConversionEnabled"] = request.EnableCryptoConversion
                        }
                    }
                };

                // Store in cache
                AddressCache[kmaAddress.ToLower()] = address;
                UsernameToAddressMap[request.Username.ToLower()] = kmaAddress.ToLower();

                if (!KoreIdToAddressesMap.ContainsKey(koreId))
                {
                    KoreIdToAddressesMap[koreId] = new List<string>();
                }
                KoreIdToAddressesMap[koreId].Add(kmaAddress.ToLower());

                // Persist to database via API
                await PersistAddressAsync(address, ct);

                await _auditTrail.LogAsync("KMA.Address.Registered", new
                {
                    kmaAddress,
                    username = request.Username,
                    koreId,
                    displayName = request.DisplayName,
                    traceId,
                    timestamp = DateTime.UtcNow
                });

                return new KMAAddressRegistrationResult
                {
                    Success = true,
                    KmaAddress = kmaAddress,
                    KoreId = koreId,
                    TraceId = traceId,
                    RegisteredAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to register KMA address for username: {Username}", request.Username);
                return new KMAAddressRegistrationResult
                {
                    Success = false,
                    TraceId = traceId,
                    ErrorMessage = "An error occurred while registering the KMA address. Please try again later."
                };
            }
        }

        public async Task<KMAAddressResolutionResult> ResolveAsync(string kmaAddress, CancellationToken ct = default)
        {
            _logger.LogInformation("Resolving KMA address: {KmaAddress}", kmaAddress);

            try
            {
                // Normalize address
                var normalizedAddress = NormalizeAddress(kmaAddress);

                // Check cache first
                if (AddressCache.TryGetValue(normalizedAddress, out var cachedAddress))
                {
                    return new KMAAddressResolutionResult
                    {
                        Success = true,
                        KmaAddress = cachedAddress.Address,
                        KoreId = cachedAddress.KoreId,
                        DisplayName = cachedAddress.DisplayName,
                        VaultId = cachedAddress.VaultId,
                        InfinityAccountId = cachedAddress.InfinityAccountId,
                        TreasuryId = cachedAddress.TreasuryId,
                        SupportedCurrencies = cachedAddress.SupportedCurrencies,
                        SupportedCryptos = cachedAddress.SupportedCryptos,
                        PreferredCurrency = cachedAddress.PreferredCurrency,
                        ResolvedAt = DateTime.UtcNow
                    };
                }

                // Try to fetch from database via API
                var address = await FetchAddressFromDatabaseAsync(normalizedAddress, ct);

                if (address != null)
                {
                    // Cache the result
                    AddressCache[normalizedAddress] = address;

                    return new KMAAddressResolutionResult
                    {
                        Success = true,
                        KmaAddress = address.Address,
                        KoreId = address.KoreId,
                        DisplayName = address.DisplayName,
                        VaultId = address.VaultId,
                        InfinityAccountId = address.InfinityAccountId,
                        TreasuryId = address.TreasuryId,
                        SupportedCurrencies = address.SupportedCurrencies,
                        SupportedCryptos = address.SupportedCryptos,
                        PreferredCurrency = address.PreferredCurrency,
                        ResolvedAt = DateTime.UtcNow
                    };
                }

                return new KMAAddressResolutionResult
                {
                    Success = false,
                    KmaAddress = kmaAddress,
                    ErrorMessage = "KMA address not found"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to resolve KMA address: {KmaAddress}", kmaAddress);
                return new KMAAddressResolutionResult
                {
                    Success = false,
                    KmaAddress = kmaAddress,
                    ErrorMessage = "An error occurred while resolving the KMA address. Please try again later."
                };
            }
        }

        public async Task<bool> ValidateAsync(string kmaAddress, CancellationToken ct = default)
        {
            _logger.LogInformation("Validating KMA address: {KmaAddress}", kmaAddress);

            try
            {
                // Validate format
                if (!ValidateAddressFormat(kmaAddress))
                {
                    return false;
                }

                // Check if address exists
                var resolution = await ResolveAsync(kmaAddress, ct);
                return resolution.Success;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating KMA address: {KmaAddress}", kmaAddress);
                return false;
            }
        }

        public Task<bool> IsAvailableAsync(string username, CancellationToken ct = default)
        {
            _logger.LogInformation("Checking availability for username: {Username}", username);

            var normalizedUsername = username.ToLower();

            // Check cache
            if (UsernameToAddressMap.ContainsKey(normalizedUsername))
            {
                return Task.FromResult(false); // Production: sync result wrapped
            }

            // Check reserved usernames
            var reservedUsernames = new[]
            {
                "admin", "administrator", "root", "system", "support", "help", "info",
                "korenet", "kore", "kma", "uma", "treasury", "vault", "infinity",
                "api", "www", "mail", "email", "ftp", "ssh", "dns", "ns1", "ns2",
                "test", "demo", "example", "sample", "null", "undefined", "void"
            };

            if (reservedUsernames.Contains(normalizedUsername))
            {
                return Task.FromResult(false); // Production: sync result wrapped
            }

            return Task.FromResult(true); // Production: sync result wrapped
        }

        public async Task<KMAAddress?> GetByAddressAsync(string kmaAddress, CancellationToken ct = default)
        {
            var normalizedAddress = NormalizeAddress(kmaAddress);

            if (AddressCache.TryGetValue(normalizedAddress, out var address))
            {
                return address;
            }

            return await FetchAddressFromDatabaseAsync(normalizedAddress, ct);
        }

        public async Task<KMAAddress?> GetByKoreIdAsync(string koreId, CancellationToken ct = default)
        {
            _logger.LogInformation("Getting KMA address by KoreId: {KoreId}", koreId);

            // Check cache
            if (KoreIdToAddressesMap.TryGetValue(koreId, out var addresses) && addresses.Any())
            {
                var primaryAddress = addresses.First();
                if (AddressCache.TryGetValue(primaryAddress, out var address))
                {
                    return address;
                }
            }

            // Fetch from database
            try
            {
                var client = _httpClientFactory.CreateClient("KoreNet");
                var response = await client.GetAsync($"{_apiBaseUrl}/kma/addresses/by-koreid/{koreId}", ct);

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var addressResponse = JsonSerializer.Deserialize<KMAAddress>(content, new JsonSerializerOptions
                    {
                        PropertyNameCaseInsensitive = true
                    });

                    if (addressResponse != null)
                    {
                        AddressCache[addressResponse.Address.ToLower()] = addressResponse;
                        return addressResponse;
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to fetch KMA address by KoreId: {KoreId}", koreId);
            }

            return null;
        }

        public async Task<List<KMAAddress>> GetByUserAsync(string koreId, CancellationToken ct = default)
        {
            _logger.LogInformation("Getting all KMA addresses for KoreId: {KoreId}", koreId);

            var result = new List<KMAAddress>();

            // Check cache
            if (KoreIdToAddressesMap.TryGetValue(koreId, out var addresses))
            {
                foreach (var addr in addresses)
                {
                    if (AddressCache.TryGetValue(addr, out var address))
                    {
                        result.Add(address);
                    }
                }

                if (result.Any())
                {
                    return result;
                }
            }

            // Fetch from database
            try
            {
                var client = _httpClientFactory.CreateClient("KoreNet");
                var response = await client.GetAsync($"{_apiBaseUrl}/kma/addresses/by-user/{koreId}", ct);

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var addressList = JsonSerializer.Deserialize<List<KMAAddress>>(content, new JsonSerializerOptions
                    {
                        PropertyNameCaseInsensitive = true
                    });

                    if (addressList != null)
                    {
                        foreach (var address in addressList)
                        {
                            AddressCache[address.Address.ToLower()] = address;
                            result.Add(address);
                        }
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to fetch KMA addresses for KoreId: {KoreId}", koreId);
            }

            return result;
        }

        #region Helper Methods

        private bool ValidateUsernameFormat(string username)
        {
            if (string.IsNullOrWhiteSpace(username))
                return false;

            if (username.Length < 3 || username.Length > 32)
                return false;

            return UsernameRegex.IsMatch(username);
        }

        private bool ValidateAddressFormat(string kmaAddress)
        {
            if (string.IsNullOrWhiteSpace(kmaAddress))
                return false;

            // Remove $ prefix if present
            var address = kmaAddress.TrimStart('$');

            // Check for @ symbol
            var parts = address.Split('@');
            if (parts.Length != 2)
                return false;

            var username = parts[0];
            var domain = parts[1];

            // Validate username
            if (!ValidateUsernameFormat(username))
                return false;

            // Validate domain
            if (!domain.Equals(KMA_DOMAIN, StringComparison.OrdinalIgnoreCase))
                return false;

            return true;
        }

        private string FormatKmaAddress(string username)
        {
            return $"${username.ToLower()}@{KMA_DOMAIN}";
        }

        private string NormalizeAddress(string kmaAddress)
        {
            // Remove $ prefix and convert to lowercase
            return kmaAddress.TrimStart('$').ToLower();
        }

        private async Task PersistAddressAsync(KMAAddress address, CancellationToken ct)
        {
            try
            {
                var client = _httpClientFactory.CreateClient("KoreNet");
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();

                var requestBody = JsonSerializer.Serialize(address);
                var lickSignature = _lickSigner.Sign(requestBody, timestamp);

                var httpRequest = new HttpRequestMessage(HttpMethod.Post, $"{_apiBaseUrl}/kma/addresses");
                httpRequest.Headers.Add("X-LICK-TS", timestamp.ToString());
                httpRequest.Headers.Add("X-LICK-SIG", lickSignature);
                httpRequest.Headers.Add("X-LICK-Variant", "Genesis");
                httpRequest.Content = new StringContent(requestBody, Encoding.UTF8, "application/json");

                var response = await client.SendAsync(httpRequest, ct);

                if (!response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    _logger.LogWarning("Failed to persist KMA address: {StatusCode} - {Content}",
                        response.StatusCode, content);
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to persist KMA address to database");
            }
        }

        private async Task<KMAAddress?> FetchAddressFromDatabaseAsync(string normalizedAddress, CancellationToken ct)
        {
            try
            {
                var client = _httpClientFactory.CreateClient("KoreNet");
                var response = await client.GetAsync($"{_apiBaseUrl}/kma/addresses/{Uri.EscapeDataString(normalizedAddress)}", ct);

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    return JsonSerializer.Deserialize<KMAAddress>(content, new JsonSerializerOptions
                    {
                        PropertyNameCaseInsensitive = true
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to fetch KMA address from database: {Address}", normalizedAddress);
            }

            return null;
        }

        private string GenerateKoreId(string typeCode)
        {
            var date = DateTime.UtcNow.ToString("ddMMyy");
            var guid = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N").ToUpper();
            return $"{date}{typeCode}/{guid[..8]}-{guid[8..12]}-{guid[12..16]}-{guid[16..20]}-{guid[20..32]}";
        }

        private string GenerateTraceId(string prefix)
        {
            return $"KMA-{prefix}-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..40].ToUpper();
        }

        #endregion
    }
}
