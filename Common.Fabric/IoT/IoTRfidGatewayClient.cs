using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Json;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;

namespace Common.Fabric.IoT
{
    /// <summary>
    /// HTTP client implementation for IoT RFID Commodity Tracking System
    /// Connects to production IoT infrastructure at https://iot-rfid.korenet.cloud
    /// Implements REST API endpoints as defined in iot-rfid-tracking-config.yaml
    /// </summary>
    public class IoTRfidGatewayClient : IIoTRfidGateway
    {
        private readonly HttpClient _httpClient;
        private readonly ILogger<IoTRfidGatewayClient> _logger;
        private readonly string _baseUrl;
        private readonly string _apiKey;

        private static readonly JsonSerializerOptions JsonOptions = new()
        {
            PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower,
            PropertyNameCaseInsensitive = true
        };

        public IoTRfidGatewayClient(
            HttpClient httpClient,
            ILogger<IoTRfidGatewayClient> logger,
            IConfiguration configuration)
        {
            _httpClient = httpClient;
            _logger = logger;
            _baseUrl = configuration["IoTRfid:BaseUrl"] ?? "https://iot-rfid.korenet.cloud";
            _apiKey = configuration["IoTRfid:ApiKey"] ?? string.Empty;

            _httpClient.BaseAddress = new Uri(_baseUrl);
            if (!string.IsNullOrEmpty(_apiKey))
            {
                _httpClient.DefaultRequestHeaders.Add("X-API-Key", _apiKey);
            }
            _httpClient.DefaultRequestHeaders.Add("X-KoreNet-Client", "iot-asset-verification/v77777.7.7");
        }

        public async Task<SensorReadingResponse> GetSensorReadingAsync(string sensorId, string assetId, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Fetching sensor reading for sensor {SensorId}, asset {AssetId}", sensorId, assetId);

                var response = await _httpClient.GetAsync($"/api/v1/sensors/{sensorId}/readings?asset_id={assetId}", ct);
                
                if (!response.IsSuccessStatusCode)
                {
                    var errorContent = await response.Content.ReadAsStringAsync(ct);
                    _logger.LogError("IoT RFID API error: {StatusCode} - {Error}", response.StatusCode, errorContent);
                    return new SensorReadingResponse
                    {
                        Success = false,
                        SensorId = sensorId,
                        AssetId = assetId,
                        ErrorMessage = $"IoT API returned {response.StatusCode}: {errorContent}"
                    };
                }

                var result = await response.Content.ReadFromJsonAsync<SensorReadingResponse>(JsonOptions, ct);
                if (result != null)
                {
                    result.Success = true;
                    result.SensorId = sensorId;
                    result.AssetId = assetId;
                }
                return result ?? new SensorReadingResponse { Success = false, ErrorMessage = "Empty response from IoT API" };
            }
            catch (HttpRequestException ex)
            {
                _logger.LogError(ex, "HTTP error fetching sensor reading for {SensorId}", sensorId);
                return new SensorReadingResponse
                {
                    Success = false,
                    SensorId = sensorId,
                    AssetId = assetId,
                    ErrorMessage = $"HTTP error: {ex.Message}"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Unexpected error fetching sensor reading for {SensorId}", sensorId);
                return new SensorReadingResponse
                {
                    Success = false,
                    SensorId = sensorId,
                    AssetId = assetId,
                    ErrorMessage = $"Unexpected error: {ex.Message}"
                };
            }
        }

        public async Task<IReadOnlyList<SensorReadingResponse>> GetVaultSensorReadingsAsync(string vaultId, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Fetching all sensor readings for vault {VaultId}", vaultId);

                var response = await _httpClient.GetAsync($"/api/v1/vaults/{vaultId}/sensors", ct);
                
                if (!response.IsSuccessStatusCode)
                {
                    var errorContent = await response.Content.ReadAsStringAsync(ct);
                    _logger.LogError("IoT RFID API error: {StatusCode} - {Error}", response.StatusCode, errorContent);
                    return new List<SensorReadingResponse>
                    {
                        new() { Success = false, ErrorMessage = $"IoT API returned {response.StatusCode}: {errorContent}" }
                    };
                }

                var result = await response.Content.ReadFromJsonAsync<List<SensorReadingResponse>>(JsonOptions, ct);
                return result ?? new List<SensorReadingResponse>();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching vault sensor readings for {VaultId}", vaultId);
                return new List<SensorReadingResponse>
                {
                    new() { Success = false, ErrorMessage = $"Error: {ex.Message}" }
                };
            }
        }

        public async Task<RfidTagVerificationResponse> VerifyRfidTagsAsync(IEnumerable<string> tagIds, CancellationToken ct = default)
        {
            try
            {
                var tagList = new List<string>(tagIds);
                _logger.LogInformation("Verifying {Count} RFID tags", tagList.Count);

                var request = new { tag_ids = tagList };
                var response = await _httpClient.PostAsJsonAsync("/api/v1/tags/verify", request, JsonOptions, ct);
                
                if (!response.IsSuccessStatusCode)
                {
                    var errorContent = await response.Content.ReadAsStringAsync(ct);
                    _logger.LogError("IoT RFID API error: {StatusCode} - {Error}", response.StatusCode, errorContent);
                    return new RfidTagVerificationResponse
                    {
                        Success = false,
                        TotalTags = tagList.Count,
                        ErrorMessage = $"IoT API returned {response.StatusCode}: {errorContent}"
                    };
                }

                var result = await response.Content.ReadFromJsonAsync<RfidTagVerificationResponse>(JsonOptions, ct);
                if (result != null)
                {
                    result.Success = true;
                }
                return result ?? new RfidTagVerificationResponse { Success = false, ErrorMessage = "Empty response from IoT API" };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error verifying RFID tags");
                return new RfidTagVerificationResponse
                {
                    Success = false,
                    ErrorMessage = $"Error: {ex.Message}"
                };
            }
        }

        public async Task<TagRegistrationResponse> RegisterTagAsync(TagRegistrationRequest request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Registering RFID tag {RfidId} for {CommodityType}", request.RfidId, request.CommodityType);

                var apiRequest = new
                {
                    rfid_id = request.RfidId,
                    commodity_type = request.CommodityType,
                    weight = request.Weight,
                    purity = request.Purity,
                    mint_date = request.MintDate.ToString("O"),
                    gps_location = request.GpsLocation
                };

                var response = await _httpClient.PostAsJsonAsync("/api/v1/tags/register", apiRequest, JsonOptions, ct);
                
                if (!response.IsSuccessStatusCode)
                {
                    var errorContent = await response.Content.ReadAsStringAsync(ct);
                    _logger.LogError("IoT RFID API error: {StatusCode} - {Error}", response.StatusCode, errorContent);
                    return new TagRegistrationResponse
                    {
                        Success = false,
                        ErrorMessage = $"IoT API returned {response.StatusCode}: {errorContent}"
                    };
                }

                var result = await response.Content.ReadFromJsonAsync<TagRegistrationResponse>(JsonOptions, ct);
                if (result != null)
                {
                    result.Success = true;
                }
                return result ?? new TagRegistrationResponse { Success = false, ErrorMessage = "Empty response from IoT API" };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error registering RFID tag {RfidId}", request.RfidId);
                return new TagRegistrationResponse
                {
                    Success = false,
                    ErrorMessage = $"Error: {ex.Message}"
                };
            }
        }

        public async Task<TagLocationResponse> GetTagLocationAsync(string tagId, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Fetching location for tag {TagId}", tagId);

                var response = await _httpClient.GetAsync($"/api/v1/tags/{tagId}/location", ct);
                
                if (!response.IsSuccessStatusCode)
                {
                    var errorContent = await response.Content.ReadAsStringAsync(ct);
                    _logger.LogError("IoT RFID API error: {StatusCode} - {Error}", response.StatusCode, errorContent);
                    return new TagLocationResponse
                    {
                        Success = false,
                        TagId = tagId,
                        ErrorMessage = $"IoT API returned {response.StatusCode}: {errorContent}"
                    };
                }

                var result = await response.Content.ReadFromJsonAsync<TagLocationResponse>(JsonOptions, ct);
                if (result != null)
                {
                    result.Success = true;
                    result.TagId = tagId;
                }
                return result ?? new TagLocationResponse { Success = false, ErrorMessage = "Empty response from IoT API" };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching location for tag {TagId}", tagId);
                return new TagLocationResponse
                {
                    Success = false,
                    TagId = tagId,
                    ErrorMessage = $"Error: {ex.Message}"
                };
            }
        }

        public async Task<TagHistoryResponse> GetTagHistoryAsync(string tagId, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Fetching history for tag {TagId}", tagId);

                var response = await _httpClient.GetAsync($"/api/v1/tags/{tagId}/history", ct);
                
                if (!response.IsSuccessStatusCode)
                {
                    var errorContent = await response.Content.ReadAsStringAsync(ct);
                    _logger.LogError("IoT RFID API error: {StatusCode} - {Error}", response.StatusCode, errorContent);
                    return new TagHistoryResponse
                    {
                        Success = false,
                        TagId = tagId,
                        ErrorMessage = $"IoT API returned {response.StatusCode}: {errorContent}"
                    };
                }

                var result = await response.Content.ReadFromJsonAsync<TagHistoryResponse>(JsonOptions, ct);
                if (result != null)
                {
                    result.Success = true;
                    result.TagId = tagId;
                }
                return result ?? new TagHistoryResponse { Success = false, ErrorMessage = "Empty response from IoT API" };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching history for tag {TagId}", tagId);
                return new TagHistoryResponse
                {
                    Success = false,
                    TagId = tagId,
                    ErrorMessage = $"Error: {ex.Message}"
                };
            }
        }

        public async Task<InventoryReconciliationResponse> ReconcileInventoryAsync(string vaultId, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Reconciling inventory for vault {VaultId}", vaultId);

                var request = new { vault_id = vaultId };
                var response = await _httpClient.PostAsJsonAsync("/api/v1/inventory/reconcile", request, JsonOptions, ct);
                
                if (!response.IsSuccessStatusCode)
                {
                    var errorContent = await response.Content.ReadAsStringAsync(ct);
                    _logger.LogError("IoT RFID API error: {StatusCode} - {Error}", response.StatusCode, errorContent);
                    return new InventoryReconciliationResponse
                    {
                        Success = false,
                        VaultId = vaultId,
                        ErrorMessage = $"IoT API returned {response.StatusCode}: {errorContent}"
                    };
                }

                var result = await response.Content.ReadFromJsonAsync<InventoryReconciliationResponse>(JsonOptions, ct);
                if (result != null)
                {
                    result.Success = true;
                    result.VaultId = vaultId;
                }
                return result ?? new InventoryReconciliationResponse { Success = false, ErrorMessage = "Empty response from IoT API" };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error reconciling inventory for vault {VaultId}", vaultId);
                return new InventoryReconciliationResponse
                {
                    Success = false,
                    VaultId = vaultId,
                    ErrorMessage = $"Error: {ex.Message}"
                };
            }
        }
    }
}
