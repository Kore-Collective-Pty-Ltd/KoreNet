using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System.Security.Cryptography;

namespace Common.Fabric.Services.TreasuryCryptoPurchase
{
    public class TreasuryCryptoWhitelistService : IWhitelistService
    {
        private readonly ILogger<TreasuryCryptoWhitelistService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ILickSigner _lickSigner;
        private readonly IConfiguration _configuration;
        private readonly HttpClient _httpClient;
        private readonly ITreasuryCryptoPurchaseRepository _repository;

        private readonly string _whitelistApiBaseUrl;

        public TreasuryCryptoWhitelistService(
            ILogger<TreasuryCryptoWhitelistService> logger,
            IAuditTrail auditTrail,
            ILickSigner lickSigner,
            IConfiguration configuration,
            IHttpClientFactory httpClientFactory,
            ITreasuryCryptoPurchaseRepository repository)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickSigner = lickSigner;
            _configuration = configuration;
            _httpClient = httpClientFactory.CreateClient("Whitelist");
            _repository = repository;

            _whitelistApiBaseUrl = configuration["KoreWhitelist:ApiBaseUrl"]
                ?? "https://whitelist.korenet.cloud/api/v1";
        }

        public async Task<bool> IsAddressWhitelistedAsync(
            string address,
            string network,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "Whitelist: Checking if address {Address} is whitelisted on {Network}",
                    address, network);

                var normalizedAddress = address.ToLowerInvariant();

                var dbEntry = await _repository.GetWhitelistedWalletAsync(normalizedAddress, network, ct);
                if (dbEntry != null && dbEntry.IsActive)
                {
                    _logger.LogInformation(
                        "Whitelist: Address {Address} found in local whitelist",
                        address);
                    return true;
                }

                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var httpRequest = new HttpRequestMessage(HttpMethod.Get,
                    $"{_whitelistApiBaseUrl}/addresses/{network}/{normalizedAddress}");
                httpRequest.Headers.Add("X-LICK-TS", timestamp.ToString());
                httpRequest.Headers.Add("X-LICK-SIG", _lickSigner.Sign($"whitelist:{normalizedAddress}", timestamp));

                var response = await _httpClient.SendAsync(httpRequest, ct);

                if (response.IsSuccessStatusCode)
                {
                    var responseContent = await response.Content.ReadAsStringAsync(ct);
                    var responseJson = JsonSerializer.Deserialize<JsonElement>(responseContent);

                    var isWhitelisted = responseJson.TryGetProperty("whitelisted", out var whitelistedProp)
                        && whitelistedProp.GetBoolean();

                    _logger.LogInformation(
                        "Whitelist: Address {Address} whitelist status from API: {Status}",
                        address, isWhitelisted);

                    return isWhitelisted;
                }

                if (response.StatusCode == System.Net.HttpStatusCode.NotFound)
                {
                    _logger.LogInformation(
                        "Whitelist: Address {Address} not found in whitelist",
                        address);
                    return false;
                }

                _logger.LogWarning(
                    "Whitelist: API check failed for {Address}: {StatusCode}",
                    address, response.StatusCode);

                return false;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Whitelist: Error checking whitelist for address {Address}", address);
                return false;
            }
        }

        public async Task<WhitelistEntry?> GetWhitelistEntryAsync(
            string address,
            string network,
            CancellationToken ct = default)
        {
            try
            {
                var normalizedAddress = address.ToLowerInvariant();

                var dbEntry = await _repository.GetWhitelistedWalletAsync(normalizedAddress, network, ct);
                if (dbEntry != null)
                {
                    return new WhitelistEntry
                    {
                        Id = dbEntry.Id,
                        Address = dbEntry.Address,
                        Network = dbEntry.Network,
                        Label = dbEntry.Label,
                        AddedByKoreId = dbEntry.AddedByKoreId,
                        AddedAt = dbEntry.AddedAt,
                        IsActive = dbEntry.IsActive,
                        SanctionsScreened = dbEntry.SanctionsScreened,
                        LastSanctionsCheckAt = dbEntry.LastSanctionsCheckAt
                    };
                }

                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var httpRequest = new HttpRequestMessage(HttpMethod.Get,
                    $"{_whitelistApiBaseUrl}/addresses/{network}/{normalizedAddress}");
                httpRequest.Headers.Add("X-LICK-TS", timestamp.ToString());
                httpRequest.Headers.Add("X-LICK-SIG", _lickSigner.Sign($"whitelist:{normalizedAddress}", timestamp));

                var response = await _httpClient.SendAsync(httpRequest, ct);

                if (!response.IsSuccessStatusCode)
                {
                    return null;
                }

                var responseContent = await response.Content.ReadAsStringAsync(ct);
                var responseJson = JsonSerializer.Deserialize<JsonElement>(responseContent);

                return new WhitelistEntry
                {
                    Id = responseJson.TryGetProperty("id", out var idProp)
                        ? Guid.Parse(idProp.GetString()!)
                        : Guid.Empty,
                    Address = normalizedAddress,
                    Network = network,
                    Label = responseJson.TryGetProperty("label", out var labelProp)
                        ? labelProp.GetString() ?? ""
                        : "",
                    AddedByKoreId = responseJson.TryGetProperty("addedByKoreId", out var addedByProp)
                        ? addedByProp.GetString() ?? ""
                        : "",
                    AddedAt = responseJson.TryGetProperty("addedAt", out var addedAtProp)
                        ? addedAtProp.GetDateTime()
                        : DateTime.UtcNow,
                    IsActive = responseJson.TryGetProperty("isActive", out var activeProp)
                        && activeProp.GetBoolean(),
                    SanctionsScreened = responseJson.TryGetProperty("sanctionsScreened", out var screenedProp)
                        && screenedProp.GetBoolean()
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Whitelist: Error getting entry for address {Address}", address);
                return null;
            }
        }

        public async Task<List<WhitelistEntry>> GetWhitelistedAddressesAsync(
            string network,
            CancellationToken ct = default)
        {
            try
            {
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var httpRequest = new HttpRequestMessage(HttpMethod.Get,
                    $"{_whitelistApiBaseUrl}/addresses/{network}");
                httpRequest.Headers.Add("X-LICK-TS", timestamp.ToString());
                httpRequest.Headers.Add("X-LICK-SIG", _lickSigner.Sign($"whitelist:list:{network}", timestamp));

                var response = await _httpClient.SendAsync(httpRequest, ct);

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogWarning(
                        "Whitelist: Failed to get addresses for network {Network}: {StatusCode}",
                        network, response.StatusCode);
                    return new List<WhitelistEntry>(); // Production: empty list return
                }

                var responseContent = await response.Content.ReadAsStringAsync(ct);
                var responseJson = JsonSerializer.Deserialize<JsonElement>(responseContent);

                var entries = new List<WhitelistEntry>();

                if (responseJson.TryGetProperty("addresses", out var addressesArray))
                {
                    foreach (var item in addressesArray.EnumerateArray())
                    {
                        entries.Add(new WhitelistEntry
                        {
                            Id = item.TryGetProperty("id", out var idProp)
                                ? Guid.Parse(idProp.GetString()!)
                                : Guid.Empty,
                            Address = item.TryGetProperty("address", out var addrProp)
                                ? addrProp.GetString() ?? ""
                                : "",
                            Network = network,
                            Label = item.TryGetProperty("label", out var labelProp)
                                ? labelProp.GetString() ?? ""
                                : "",
                            AddedByKoreId = item.TryGetProperty("addedByKoreId", out var addedByProp)
                                ? addedByProp.GetString() ?? ""
                                : "",
                            AddedAt = item.TryGetProperty("addedAt", out var addedAtProp)
                                ? addedAtProp.GetDateTime()
                                : DateTime.UtcNow,
                            IsActive = item.TryGetProperty("isActive", out var activeProp)
                                && activeProp.GetBoolean()
                        });
                    }
                }

                return entries;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Whitelist: Error getting addresses for network {Network}", network);
                return new List<WhitelistEntry>(); // Production: empty list return
            }
        }

        public async Task<WhitelistAddResult> AddToWhitelistAsync(
            string address,
            string network,
            string label,
            string addedByKoreId,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "Whitelist: Adding address {Address} to {Network} whitelist by {KoreId}",
                    address, network, addedByKoreId);

                var normalizedAddress = address.ToLowerInvariant();

                await _auditTrail.LogAsync("Whitelist.AddStarted", new
                {
                    address = normalizedAddress,
                    network,
                    label,
                    addedByKoreId,
                    timestamp = DateTime.UtcNow
                });

                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var requestPayload = new
                {
                    address = normalizedAddress,
                    network,
                    label,
                    addedByKoreId,
                    timestamp
                };

                var jsonPayload = JsonSerializer.Serialize(requestPayload, new JsonSerializerOptions
                {
                    PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
                    WriteIndented = false
                });

                var httpRequest = new HttpRequestMessage(HttpMethod.Post, $"{_whitelistApiBaseUrl}/addresses");
                httpRequest.Headers.Add("X-LICK-TS", timestamp.ToString());
                httpRequest.Headers.Add("X-LICK-SIG", _lickSigner.Sign(jsonPayload, timestamp));
                httpRequest.Content = new StringContent(jsonPayload, Encoding.UTF8, "application/json");

                var response = await _httpClient.SendAsync(httpRequest, ct);
                var responseContent = await response.Content.ReadAsStringAsync(ct);

                if (!response.IsSuccessStatusCode)
                {
                    return new WhitelistAddResult
                    {
                        Success = false,
                        ErrorMessage = $"Failed to add to whitelist: {response.StatusCode} - {responseContent}"
                    };
                }

                var responseJson = JsonSerializer.Deserialize<JsonElement>(responseContent);
                var entryId = responseJson.TryGetProperty("id", out var idProp)
                    ? Guid.Parse(idProp.GetString()!)
                    : new Guid(RandomNumberGenerator.GetBytes(16));

                var walletModel = new WhitelistedWalletModel
                {
                    Id = entryId,
                    Address = normalizedAddress,
                    Network = network,
                    Label = label,
                    AddedByKoreId = addedByKoreId,
                    AddedAt = DateTime.UtcNow,
                    IsActive = true,
                    SanctionsScreened = false
                };

                await _repository.SaveWhitelistedWalletAsync(walletModel, ct);

                await _auditTrail.LogAsync("Whitelist.AddSuccess", new
                {
                    entryId,
                    address = normalizedAddress,
                    network,
                    addedByKoreId,
                    timestamp = DateTime.UtcNow
                });

                _logger.LogInformation(
                    "Whitelist: Successfully added address {Address} to whitelist, EntryId: {EntryId}",
                    address, entryId);

                return new WhitelistAddResult
                {
                    Success = true,
                    EntryId = entryId
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Whitelist: Error adding address {Address} to whitelist", address);

                return new WhitelistAddResult
                {
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<bool> RemoveFromWhitelistAsync(
            string address,
            string network,
            string removedByKoreId,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "Whitelist: Removing address {Address} from {Network} whitelist by {KoreId}",
                    address, network, removedByKoreId);

                var normalizedAddress = address.ToLowerInvariant();

                await _auditTrail.LogAsync("Whitelist.RemoveStarted", new
                {
                    address = normalizedAddress,
                    network,
                    removedByKoreId,
                    timestamp = DateTime.UtcNow
                });

                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var httpRequest = new HttpRequestMessage(HttpMethod.Delete,
                    $"{_whitelistApiBaseUrl}/addresses/{network}/{normalizedAddress}");
                httpRequest.Headers.Add("X-LICK-TS", timestamp.ToString());
                httpRequest.Headers.Add("X-LICK-SIG", _lickSigner.Sign($"remove:{normalizedAddress}", timestamp));
                httpRequest.Headers.Add("X-Removed-By", removedByKoreId);

                var response = await _httpClient.SendAsync(httpRequest, ct);

                if (!response.IsSuccessStatusCode && response.StatusCode != System.Net.HttpStatusCode.NotFound)
                {
                    _logger.LogWarning(
                        "Whitelist: Failed to remove address {Address}: {StatusCode}",
                        address, response.StatusCode);
                    return false;
                }

                await _auditTrail.LogAsync("Whitelist.RemoveSuccess", new
                {
                    address = normalizedAddress,
                    network,
                    removedByKoreId,
                    timestamp = DateTime.UtcNow
                });

                _logger.LogInformation(
                    "Whitelist: Successfully removed address {Address} from whitelist",
                    address);

                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Whitelist: Error removing address {Address} from whitelist", address);
                return false;
            }
        }
    }
}
