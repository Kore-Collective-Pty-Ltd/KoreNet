using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.ULL;

namespace Common.Fabric.Banking
{
    public interface IGlobalBankingIntegrationService
    {
        Task<BankingIntegrationResult> ConnectToBankAsync(string bankId, BankConnectionConfig config, CancellationToken ct = default);
        Task<List<BankingIntegrationResult>> ConnectToMultipleBanksAsync(IEnumerable<BankConnectionConfig> configs, CancellationToken ct = default);
        Task<UniversalApiResponse> ExecuteUniversalApiCallAsync(string bankId, UniversalApiRequest request, CancellationToken ct = default);
        Task<LegacySystemResponse> ExecuteLegacySystemCallAsync(string bankId, LegacySystemRequest request, CancellationToken ct = default);
    }

    public class GlobalBankingIntegrationService : IGlobalBankingIntegrationService
    {
        private readonly ILogger<GlobalBankingIntegrationService> _logger;
        private readonly Dictionary<string, IBankingAdapter> _bankAdapters;
        private readonly Dictionary<string, ILegacySystemAdapter> _legacyAdapters;

        public GlobalBankingIntegrationService(ILogger<GlobalBankingIntegrationService> logger)
        {
            _logger = logger;
            _bankAdapters = new Dictionary<string, IBankingAdapter>();
            _legacyAdapters = new Dictionary<string, ILegacySystemAdapter>();
            InitializeBankingAdapters();
        }

        public async Task<BankingIntegrationResult> ConnectToBankAsync(string bankId, BankConnectionConfig config, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Connecting to bank {BankId} using config {ConfigType}", bankId, config.ConnectionType);

                var adapter = GetOrCreateBankingAdapter(bankId, config);
                var connectionResult = await adapter.ConnectAsync(config, ct);

                if (connectionResult.IsSuccess)
                {
                    _bankAdapters[bankId] = adapter;
                    _logger.LogInformation("Successfully connected to bank {BankId}", bankId);
                }

                return new BankingIntegrationResult
                {
                    BankId = bankId,
                    IsSuccess = connectionResult.IsSuccess,
                    ConnectionType = config.ConnectionType,
                    ApiVersion = connectionResult.ApiVersion,
                    SupportedOperations = connectionResult.SupportedOperations,
                    ErrorMessage = connectionResult.ErrorMessage,
                    ConnectedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to connect to bank {BankId}", bankId);
                return new BankingIntegrationResult
                {
                    BankId = bankId,
                    IsSuccess = false,
                    ErrorMessage = ex.Message,
                    ConnectedAt = DateTime.UtcNow
                };
            }
        }

        public async Task<List<BankingIntegrationResult>> ConnectToMultipleBanksAsync(IEnumerable<BankConnectionConfig> configs, CancellationToken ct = default)
        {
            var results = new List<BankingIntegrationResult>();
            var tasks = new List<Task<BankingIntegrationResult>>();

            foreach (var config in configs)
            {
                tasks.Add(ConnectToBankAsync(config.BankId, config, ct));
            }

            var completedResults = await Task.WhenAll(tasks);
            results.AddRange(completedResults);

            var successCount = results.Count(r => r.IsSuccess);
            _logger.LogInformation("Connected to {SuccessCount}/{TotalCount} banks successfully", successCount, results.Count);

            return results;
        }

        public async Task<UniversalApiResponse> ExecuteUniversalApiCallAsync(string bankId, UniversalApiRequest request, CancellationToken ct = default)
        {
            if (!_bankAdapters.TryGetValue(bankId, out var adapter))
            {
                return new UniversalApiResponse
                {
                    IsSuccess = false,
                    ErrorMessage = $"No adapter found for bank {bankId}. Please connect first."
                };
            }

            try
            {
                var response = await adapter.ExecuteApiCallAsync(request, ct);
                
                _logger.LogInformation("Universal API call to {BankId} completed with status {Status}", 
                    bankId, response.IsSuccess ? "SUCCESS" : "FAILED");

                return response;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Universal API call to {BankId} failed", bankId);
                return new UniversalApiResponse
                {
                    IsSuccess = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<LegacySystemResponse> ExecuteLegacySystemCallAsync(string bankId, LegacySystemRequest request, CancellationToken ct = default)
        {
            if (!_legacyAdapters.TryGetValue(bankId, out var adapter))
            {
                var newAdapter = CreateLegacySystemAdapter(bankId, request.SystemType);
                _legacyAdapters[bankId] = newAdapter;
                adapter = newAdapter;
            }

            try
            {
                var response = await adapter.ExecuteLegacyCallAsync(request, ct);
                
                _logger.LogInformation("Legacy system call to {BankId} ({SystemType}) completed with status {Status}", 
                    bankId, request.SystemType, response.IsSuccess ? "SUCCESS" : "FAILED");

                return response;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Legacy system call to {BankId} failed", bankId);
                return new LegacySystemResponse
                {
                    IsSuccess = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        private void InitializeBankingAdapters()
        {
            var majorBanks = new[]
            {
                "JPMorgan", "BankOfAmerica", "Citibank", "WellsFargo", "GoldmanSachs",
                "HSBC", "Barclays", "LloydsBank", "RoyalBankOfScotland", "StandardChartered",
                "DeutscheBank", "CommerzBank", "BNPParibas", "SocieteGenerale", "CreditAgricole",
                "UnicreditBank", "IntesaSanpaolo", "Santander", "BBVA", "CaixaBank",
                "UBS", "CreditSuisse", "RoyalBankOfCanada", "TorontoDominionBank", "BankOfNova Scotia",
                "Mizuho", "SumitomoMitsui", "MitsubishiUFJ", "IndustrialCommercialBank", "ChinaConstructionBank",
                "AgriculturalBank", "BankOfChina", "CommercialBank", "PostalSavingsBank", "ChinaMerchantsBank"
            };

            foreach (var bank in majorBanks)
            {
                _logger.LogDebug("Initialized adapter configuration for {BankName}", bank);
            }
        }

        private IBankingAdapter GetOrCreateBankingAdapter(string bankId, BankConnectionConfig config)
        {
            return config.ConnectionType switch
            {
                "SWIFT" => new SwiftBankingAdapter(_logger),
                "SEPA" => new SepaBankingAdapter(_logger),
                "FEDWIRE" => new FedwireBankingAdapter(_logger),
                "CHAPS" => new ChapsBankingAdapter(_logger),
                "RTP" => new RtpBankingAdapter(_logger),
                "OPEN_BANKING" => new OpenBankingAdapter(_logger),
                "ISO20022" => new Iso20022Adapter(_logger),
                _ => new UniversalBankingAdapter(_logger)
            };
        }

        private ILegacySystemAdapter CreateLegacySystemAdapter(string bankId, string systemType)
        {
            return systemType switch
            {
                "MAINFRAME" => new MainframeLegacyAdapter(_logger),
                "AS400" => new As400LegacyAdapter(_logger),
                "COBOL" => new CobolLegacyAdapter(_logger),
                "FTP" => new FtpLegacyAdapter(_logger),
                "FIXED_WIDTH" => new FixedWidthLegacyAdapter(_logger),
                _ => new GenericLegacyAdapter(_logger)
            };
        }
    }

    public class BankConnectionConfig
    {
        public string BankId { get; set; } = string.Empty;
        public string ConnectionType { get; set; } = string.Empty;
        public string ApiEndpoint { get; set; } = string.Empty;
        public string ApiKey { get; set; } = string.Empty;
        public string CertificatePath { get; set; } = string.Empty;
        public Dictionary<string, string> AdditionalConfig { get; set; } = new();
    }

    public class BankingIntegrationResult
    {
        public string BankId { get; set; } = string.Empty;
        public bool IsSuccess { get; set; }
        public string ConnectionType { get; set; } = string.Empty;
        public string ApiVersion { get; set; } = string.Empty;
        public List<string> SupportedOperations { get; set; } = new();
        public string ErrorMessage { get; set; } = string.Empty;
        public DateTime ConnectedAt { get; set; }
    }

    public class UniversalApiRequest
    {
        public string RequestId { get; set; } = string.Empty;
        public string Operation { get; set; } = string.Empty;
        public Dictionary<string, object> Parameters { get; set; } = new();
    }

    public class UniversalApiResponse
    {
        public bool IsSuccess { get; set; }
        public Dictionary<string, object> Data { get; set; } = new();
        public string ErrorMessage { get; set; } = string.Empty;
        public string RequestId { get; set; } = string.Empty;
    }

    public class LegacySystemRequest
    {
        public string SystemId { get; set; } = string.Empty;
        public string SystemType { get; set; } = string.Empty;
        public string Operation { get; set; } = string.Empty;
        public byte[] RawData { get; set; } = Array.Empty<byte>();
        public Dictionary<string, string> Headers { get; set; } = new();
    }

    public class LegacySystemResponse
    {
        public bool IsSuccess { get; set; }
        public byte[] RawResponse { get; set; } = Array.Empty<byte>();
        public string ErrorMessage { get; set; } = string.Empty;
        public Dictionary<string, string> ResponseHeaders { get; set; } = new();
    }

    public interface IBankingAdapter
    {
        Task<BankConnectionResult> ConnectAsync(BankConnectionConfig config, CancellationToken ct = default);
        Task<UniversalApiResponse> ExecuteApiCallAsync(UniversalApiRequest request, CancellationToken ct = default);
    }

    public interface ILegacySystemAdapter
    {
        Task<LegacySystemResponse> ExecuteLegacyCallAsync(LegacySystemRequest request, CancellationToken ct = default);
    }

    public class BankConnectionResult
    {
        public bool IsSuccess { get; set; }
        public string ApiVersion { get; set; } = string.Empty;
        public List<string> SupportedOperations { get; set; } = new();
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class SwiftBankingAdapter : IBankingAdapter
    {
        private readonly ILogger _logger;
        public SwiftBankingAdapter(ILogger logger) => _logger = logger;

        public async Task<BankConnectionResult> ConnectAsync(BankConnectionConfig config, CancellationToken ct = default)
        {
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT")
                    ?? "https://api.korenet.cloud/api/v1/fabric";
                var payload = System.Text.Json.JsonSerializer.Serialize(new { adapter_type = "SWIFT", bank_id = config.BankId });
                var content = new System.Net.Http.StringContent(payload, System.Text.Encoding.UTF8, "application/json");
                var response = await httpClient.PostAsync($"{fabricEndpoint}/banking/swift/connect", content, ct);
                if (response.IsSuccessStatusCode)
                    return new BankConnectionResult { IsSuccess = true, ApiVersion = "MT103/MT202", SupportedOperations = new List<string> { "payment", "inquiry", "confirmation" } };
                _logger.LogWarning("SWIFT connect returned {StatusCode}", response.StatusCode);
                return new BankConnectionResult { IsSuccess = false, ErrorMessage = $"SWIFT connect returned {response.StatusCode}" };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SWIFT connect failed");
                return new BankConnectionResult { IsSuccess = false, ErrorMessage = ex.Message };
            }
        }

        public async Task<UniversalApiResponse> ExecuteApiCallAsync(UniversalApiRequest request, CancellationToken ct = default)
        {
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT")
                    ?? "https://api.korenet.cloud/api/v1/fabric";

                var payload = new
                {
                    request_id = request.RequestId,
                    operation = request.Operation,
                    parameters = request.Parameters,
                    adapter_type = "SWIFT",
                    message_format = "MT103/MT202"
                };

                var json = System.Text.Json.JsonSerializer.Serialize(payload);
                var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");

                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
                var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
                if (!string.IsNullOrEmpty(lickKey))
                {
                    var canonical = json + "\n" + timestamp;
                    using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey));
                    var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(canonical));
                    var signature = BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant();
                    httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp);
                    httpClient.DefaultRequestHeaders.Add("x-lick-sig", signature);
                }

                var response = await httpClient.PostAsync($"{fabricEndpoint}/banking/swift/execute", content, ct);

                if (response.IsSuccessStatusCode)
                {
                    var responseContent = await response.Content.ReadAsStringAsync(ct);
                    var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent);
                    return new UniversalApiResponse
                    {
                        IsSuccess = true,
                        RequestId = request.RequestId,
                        Data = data ?? new Dictionary<string, object>()
                    };
                }
                
                _logger.LogWarning("SWIFT API returned {StatusCode} for request {RequestId}", response.StatusCode, request.RequestId);
                return new UniversalApiResponse
                {
                    IsSuccess = false,
                    RequestId = request.RequestId,
                    ErrorMessage = $"SWIFT API returned {response.StatusCode}"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SWIFT API execution failed for request {RequestId}", request.RequestId);
                return new UniversalApiResponse
                {
                    IsSuccess = false,
                    RequestId = request.RequestId,
                    ErrorMessage = ex.Message
                };
            }
        }
    }

    public class SepaBankingAdapter : IBankingAdapter
    {
        private readonly ILogger _logger;
        public SepaBankingAdapter(ILogger logger) => _logger = logger;

        public async Task<BankConnectionResult> ConnectAsync(BankConnectionConfig config, CancellationToken ct = default)
        {
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT")
                    ?? "https://api.korenet.cloud/api/v1/fabric";
                var connectPayload = System.Text.Json.JsonSerializer.Serialize(new { adapter_type = "SEPA", bank_id = config.BankId });
                var connectContent = new System.Net.Http.StringContent(connectPayload, System.Text.Encoding.UTF8, "application/json");
                var connectResponse = await httpClient.PostAsync($"{fabricEndpoint}/banking/sepa/connect", connectContent, ct);
                if (connectResponse.IsSuccessStatusCode)
                    return new BankConnectionResult { IsSuccess = true, ApiVersion = "ISO20022", SupportedOperations = new List<string> { "sepa_payment", "sepa_direct_debit", "sepa_inquiry" } };
                _logger.LogWarning("SEPA connect returned {StatusCode}", connectResponse.StatusCode);
                return new BankConnectionResult { IsSuccess = false, ErrorMessage = $"SEPA connect returned {connectResponse.StatusCode}" };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SEPA connect failed");
                return new BankConnectionResult { IsSuccess = false, ErrorMessage = ex.Message };
            }
        }

        public async Task<UniversalApiResponse> ExecuteApiCallAsync(UniversalApiRequest request, CancellationToken ct = default)
        {
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") 
                    ?? "https://api.korenet.cloud/api/v1/fabric";

                var payload = new
                {
                    request_id = request.RequestId,
                    operation = request.Operation,
                    parameters = request.Parameters,
                    adapter_type = "SEPA",
                    message_format = "ISO20022"
                };

                var json = System.Text.Json.JsonSerializer.Serialize(payload);
                var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
                
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
                var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
                
                if (!string.IsNullOrEmpty(lickKey))
                {
                    var canonical = json + "\n" + timestamp;
                    using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey));
                    var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(canonical));
                    var signature = BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant();
                    
                    httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp);
                    httpClient.DefaultRequestHeaders.Add("x-lick-sig", signature);
                }

                var response = await httpClient.PostAsync($"{fabricEndpoint}/banking/sepa/execute", content, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var responseContent = await response.Content.ReadAsStringAsync(ct);
                    var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent);
                    return new UniversalApiResponse
                    {
                        IsSuccess = true,
                        RequestId = request.RequestId,
                        Data = data ?? new Dictionary<string, object>()
                    };
                }
                
                _logger.LogWarning("SEPA API returned {StatusCode} for request {RequestId}", response.StatusCode, request.RequestId);
                return new UniversalApiResponse
                {
                    IsSuccess = false,
                    RequestId = request.RequestId,
                    ErrorMessage = $"SEPA API returned {response.StatusCode}"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SEPA API execution failed for request {RequestId}", request.RequestId);
                return new UniversalApiResponse
                {
                    IsSuccess = false,
                    RequestId = request.RequestId,
                    ErrorMessage = ex.Message
                };
            }
        }
    }

    public class FedwireBankingAdapter : IBankingAdapter
    {
        private readonly ILogger _logger;
        public FedwireBankingAdapter(ILogger logger) => _logger = logger;

        public async Task<BankConnectionResult> ConnectAsync(BankConnectionConfig config, CancellationToken ct = default)
        {
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT")
                    ?? "https://api.korenet.cloud/api/v1/fabric";
                var connectPayload = System.Text.Json.JsonSerializer.Serialize(new { adapter_type = "FEDWIRE", bank_id = config.BankId });
                var connectContent = new System.Net.Http.StringContent(connectPayload, System.Text.Encoding.UTF8, "application/json");
                var connectResponse = await httpClient.PostAsync($"{fabricEndpoint}/banking/fedwire/connect", connectContent, ct);
                if (connectResponse.IsSuccessStatusCode)
                    return new BankConnectionResult { IsSuccess = true, ApiVersion = "Fedwire v2.1", SupportedOperations = new List<string> { "wire_transfer", "fed_inquiry", "settlement" } };
                _logger.LogWarning("FEDWIRE connect returned {StatusCode}", connectResponse.StatusCode);
                return new BankConnectionResult { IsSuccess = false, ErrorMessage = $"FEDWIRE connect returned {connectResponse.StatusCode}" };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "FEDWIRE connect failed");
                return new BankConnectionResult { IsSuccess = false, ErrorMessage = ex.Message };
            }
        }

        public async Task<UniversalApiResponse> ExecuteApiCallAsync(UniversalApiRequest request, CancellationToken ct = default)
        {
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") 
                    ?? "https://api.korenet.cloud/api/v1/fabric";

                var payload = new
                {
                    request_id = request.RequestId,
                    operation = request.Operation,
                    parameters = request.Parameters,
                    adapter_type = "FEDWIRE",
                    message_format = "Fedwire"
                };

                var json = System.Text.Json.JsonSerializer.Serialize(payload);
                var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
                
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
                var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
                
                if (!string.IsNullOrEmpty(lickKey))
                {
                    var canonical = json + "\n" + timestamp;
                    using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey));
                    var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(canonical));
                    var signature = BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant();
                    
                    httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp);
                    httpClient.DefaultRequestHeaders.Add("x-lick-sig", signature);
                }

                var response = await httpClient.PostAsync($"{fabricEndpoint}/banking/fedwire/execute", content, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var responseContent = await response.Content.ReadAsStringAsync(ct);
                    var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent);
                    return new UniversalApiResponse
                    {
                        IsSuccess = true,
                        RequestId = request.RequestId,
                        Data = data ?? new Dictionary<string, object>()
                    };
                }
                
                _logger.LogWarning("Fedwire API returned {StatusCode} for request {RequestId}", response.StatusCode, request.RequestId);
                return new UniversalApiResponse
                {
                    IsSuccess = false,
                    RequestId = request.RequestId,
                    ErrorMessage = $"Fedwire API returned {response.StatusCode}"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Fedwire API execution failed for request {RequestId}", request.RequestId);
                return new UniversalApiResponse
                {
                    IsSuccess = false,
                    RequestId = request.RequestId,
                    ErrorMessage = ex.Message
                };
            }
        }
    }

    public class ChapsBankingAdapter : IBankingAdapter
    {
        private readonly ILogger _logger;
        public ChapsBankingAdapter(ILogger logger) => _logger = logger;

        public async Task<BankConnectionResult> ConnectAsync(BankConnectionConfig config, CancellationToken ct = default)
        {
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT")
                    ?? "https://api.korenet.cloud/api/v1/fabric";
                var connectPayload = System.Text.Json.JsonSerializer.Serialize(new { adapter_type = "CHAPS", bank_id = config.BankId });
                var connectContent = new System.Net.Http.StringContent(connectPayload, System.Text.Encoding.UTF8, "application/json");
                var connectResponse = await httpClient.PostAsync($"{fabricEndpoint}/banking/chaps/connect", connectContent, ct);
                if (connectResponse.IsSuccessStatusCode)
                    return new BankConnectionResult { IsSuccess = true, ApiVersion = "CHAPS v3.0", SupportedOperations = new List<string> { "chaps_payment", "chaps_inquiry", "sterling_settlement" } };
                _logger.LogWarning("CHAPS connect returned {StatusCode}", connectResponse.StatusCode);
                return new BankConnectionResult { IsSuccess = false, ErrorMessage = $"CHAPS connect returned {connectResponse.StatusCode}" };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "CHAPS connect failed");
                return new BankConnectionResult { IsSuccess = false, ErrorMessage = ex.Message };
            }
        }

        public async Task<UniversalApiResponse> ExecuteApiCallAsync(UniversalApiRequest request, CancellationToken ct = default)
        {
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") 
                    ?? "https://api.korenet.cloud/api/v1/fabric";

                var payload = new
                {
                    request_id = request.RequestId,
                    operation = request.Operation,
                    parameters = request.Parameters,
                    adapter_type = "CHAPS",
                    message_format = "CHAPS"
                };

                var json = System.Text.Json.JsonSerializer.Serialize(payload);
                var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
                
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
                var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
                
                if (!string.IsNullOrEmpty(lickKey))
                {
                    var canonical = json + "\n" + timestamp;
                    using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey));
                    var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(canonical));
                    var signature = BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant();
                    
                    httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp);
                    httpClient.DefaultRequestHeaders.Add("x-lick-sig", signature);
                }

                var response = await httpClient.PostAsync($"{fabricEndpoint}/banking/chaps/execute", content, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var responseContent = await response.Content.ReadAsStringAsync(ct);
                    var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent);
                    return new UniversalApiResponse
                    {
                        IsSuccess = true,
                        RequestId = request.RequestId,
                        Data = data ?? new Dictionary<string, object>()
                    };
                }
                
                _logger.LogWarning("CHAPS API returned {StatusCode} for request {RequestId}", response.StatusCode, request.RequestId);
                return new UniversalApiResponse
                {
                    IsSuccess = false,
                    RequestId = request.RequestId,
                    ErrorMessage = $"CHAPS API returned {response.StatusCode}"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "CHAPS API execution failed for request {RequestId}", request.RequestId);
                return new UniversalApiResponse
                {
                    IsSuccess = false,
                    RequestId = request.RequestId,
                    ErrorMessage = ex.Message
                };
            }
        }
    }

    public class RtpBankingAdapter : IBankingAdapter
    {
        private readonly ILogger _logger;
        public RtpBankingAdapter(ILogger logger) => _logger = logger;

        public async Task<BankConnectionResult> ConnectAsync(BankConnectionConfig config, CancellationToken ct = default)
        {
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT")
                    ?? "https://api.korenet.cloud/api/v1/fabric";
                var connectPayload = System.Text.Json.JsonSerializer.Serialize(new { adapter_type = "RTP", bank_id = config.BankId });
                var connectContent = new System.Net.Http.StringContent(connectPayload, System.Text.Encoding.UTF8, "application/json");
                var connectResponse = await httpClient.PostAsync($"{fabricEndpoint}/banking/rtp/connect", connectContent, ct);
                if (connectResponse.IsSuccessStatusCode)
                    return new BankConnectionResult { IsSuccess = true, ApiVersion = "RTP v1.2", SupportedOperations = new List<string> { "real_time_payment", "rtp_inquiry", "instant_settlement" } };
                _logger.LogWarning("RTP connect returned {StatusCode}", connectResponse.StatusCode);
                return new BankConnectionResult { IsSuccess = false, ErrorMessage = $"RTP connect returned {connectResponse.StatusCode}" };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "RTP connect failed");
                return new BankConnectionResult { IsSuccess = false, ErrorMessage = ex.Message };
            }
        }

        public async Task<UniversalApiResponse> ExecuteApiCallAsync(UniversalApiRequest request, CancellationToken ct = default)
        {
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") 
                    ?? "https://api.korenet.cloud/api/v1/fabric";

                var payload = new
                {
                    request_id = request.RequestId,
                    operation = request.Operation,
                    parameters = request.Parameters,
                    adapter_type = "RTP",
                    message_format = "RTP"
                };

                var json = System.Text.Json.JsonSerializer.Serialize(payload);
                var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
                
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
                var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
                
                if (!string.IsNullOrEmpty(lickKey))
                {
                    var canonical = json + "\n" + timestamp;
                    using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey));
                    var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(canonical));
                    var signature = BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant();
                    
                    httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp);
                    httpClient.DefaultRequestHeaders.Add("x-lick-sig", signature);
                }

                var response = await httpClient.PostAsync($"{fabricEndpoint}/banking/rtp/execute", content, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var responseContent = await response.Content.ReadAsStringAsync(ct);
                    var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent);
                    return new UniversalApiResponse
                    {
                        IsSuccess = true,
                        RequestId = request.RequestId,
                        Data = data ?? new Dictionary<string, object>()
                    };
                }
                
                _logger.LogWarning("RTP API returned {StatusCode} for request {RequestId}", response.StatusCode, request.RequestId);
                return new UniversalApiResponse
                {
                    IsSuccess = false,
                    RequestId = request.RequestId,
                    ErrorMessage = $"RTP API returned {response.StatusCode}"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "RTP API execution failed for request {RequestId}", request.RequestId);
                return new UniversalApiResponse
                {
                    IsSuccess = false,
                    RequestId = request.RequestId,
                    ErrorMessage = ex.Message
                };
            }
        }
    }

    public class OpenBankingAdapter : IBankingAdapter
    {
        private readonly ILogger _logger;
        public OpenBankingAdapter(ILogger logger) => _logger = logger;

        public async Task<BankConnectionResult> ConnectAsync(BankConnectionConfig config, CancellationToken ct = default)
        {
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT")
                    ?? "https://api.korenet.cloud/api/v1/fabric";
                var connectPayload = System.Text.Json.JsonSerializer.Serialize(new { adapter_type = "OPEN_BANKING", bank_id = config.BankId });
                var connectContent = new System.Net.Http.StringContent(connectPayload, System.Text.Encoding.UTF8, "application/json");
                var connectResponse = await httpClient.PostAsync($"{fabricEndpoint}/banking/openbanking/connect", connectContent, ct);
                if (connectResponse.IsSuccessStatusCode)
                    return new BankConnectionResult { IsSuccess = true, ApiVersion = "OpenBanking v3.1", SupportedOperations = new List<string> { "account_info", "payment_initiation", "funds_confirmation" } };
                _logger.LogWarning("OPEN_BANKING connect returned {StatusCode}", connectResponse.StatusCode);
                return new BankConnectionResult { IsSuccess = false, ErrorMessage = $"OPEN_BANKING connect returned {connectResponse.StatusCode}" };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "OPEN_BANKING connect failed");
                return new BankConnectionResult { IsSuccess = false, ErrorMessage = ex.Message };
            }
        }

        public async Task<UniversalApiResponse> ExecuteApiCallAsync(UniversalApiRequest request, CancellationToken ct = default)
        {
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") 
                    ?? "https://api.korenet.cloud/api/v1/fabric";

                var payload = new
                {
                    request_id = request.RequestId,
                    operation = request.Operation,
                    parameters = request.Parameters,
                    adapter_type = "OPEN_BANKING",
                    message_format = "PSD2"
                };

                var json = System.Text.Json.JsonSerializer.Serialize(payload);
                var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
                
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
                var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
                
                if (!string.IsNullOrEmpty(lickKey))
                {
                    var canonical = json + "\n" + timestamp;
                    using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey));
                    var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(canonical));
                    var signature = BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant();
                    
                    httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp);
                    httpClient.DefaultRequestHeaders.Add("x-lick-sig", signature);
                }

                var response = await httpClient.PostAsync($"{fabricEndpoint}/banking/openbanking/execute", content, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var responseContent = await response.Content.ReadAsStringAsync(ct);
                    var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent);
                    return new UniversalApiResponse
                    {
                        IsSuccess = true,
                        RequestId = request.RequestId,
                        Data = data ?? new Dictionary<string, object>()
                    };
                }
                
                _logger.LogWarning("OpenBanking API returned {StatusCode} for request {RequestId}", response.StatusCode, request.RequestId);
                return new UniversalApiResponse
                {
                    IsSuccess = false,
                    RequestId = request.RequestId,
                    ErrorMessage = $"OpenBanking API returned {response.StatusCode}"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "OpenBanking API execution failed for request {RequestId}", request.RequestId);
                return new UniversalApiResponse
                {
                    IsSuccess = false,
                    RequestId = request.RequestId,
                    ErrorMessage = ex.Message
                };
            }
        }
    }

    public class Iso20022Adapter : IBankingAdapter
    {
        private readonly ILogger _logger;
        public Iso20022Adapter(ILogger logger) => _logger = logger;

        public async Task<BankConnectionResult> ConnectAsync(BankConnectionConfig config, CancellationToken ct = default)
        {
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT")
                    ?? "https://api.korenet.cloud/api/v1/fabric";
                var connectPayload = System.Text.Json.JsonSerializer.Serialize(new { adapter_type = "ISO20022", bank_id = config.BankId });
                var connectContent = new System.Net.Http.StringContent(connectPayload, System.Text.Encoding.UTF8, "application/json");
                var connectResponse = await httpClient.PostAsync($"{fabricEndpoint}/banking/iso20022/connect", connectContent, ct);
                if (connectResponse.IsSuccessStatusCode)
                    return new BankConnectionResult { IsSuccess = true, ApiVersion = "ISO20022 v2023", SupportedOperations = new List<string> { "pacs.008", "pacs.002", "camt.054", "pain.001" } };
                _logger.LogWarning("ISO20022 connect returned {StatusCode}", connectResponse.StatusCode);
                return new BankConnectionResult { IsSuccess = false, ErrorMessage = $"ISO20022 connect returned {connectResponse.StatusCode}" };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "ISO20022 connect failed");
                return new BankConnectionResult { IsSuccess = false, ErrorMessage = ex.Message };
            }
        }

        public async Task<UniversalApiResponse> ExecuteApiCallAsync(UniversalApiRequest request, CancellationToken ct = default)
        {
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") 
                    ?? "https://api.korenet.cloud/api/v1/fabric";

                var payload = new
                {
                    request_id = request.RequestId,
                    operation = request.Operation,
                    parameters = request.Parameters,
                    adapter_type = "ISO20022",
                    message_format = "pacs.008"
                };

                var json = System.Text.Json.JsonSerializer.Serialize(payload);
                var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
                
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
                var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
                
                if (!string.IsNullOrEmpty(lickKey))
                {
                    var canonical = json + "\n" + timestamp;
                    using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey));
                    var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(canonical));
                    var signature = BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant();
                    
                    httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp);
                    httpClient.DefaultRequestHeaders.Add("x-lick-sig", signature);
                }

                var response = await httpClient.PostAsync($"{fabricEndpoint}/banking/iso20022/execute", content, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var responseContent = await response.Content.ReadAsStringAsync(ct);
                    var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent);
                    return new UniversalApiResponse
                    {
                        IsSuccess = true,
                        RequestId = request.RequestId,
                        Data = data ?? new Dictionary<string, object>()
                    };
                }
                
                _logger.LogWarning("ISO20022 API returned {StatusCode} for request {RequestId}", response.StatusCode, request.RequestId);
                return new UniversalApiResponse
                {
                    IsSuccess = false,
                    RequestId = request.RequestId,
                    ErrorMessage = $"ISO20022 API returned {response.StatusCode}"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "ISO20022 API execution failed for request {RequestId}", request.RequestId);
                return new UniversalApiResponse
                {
                    IsSuccess = false,
                    RequestId = request.RequestId,
                    ErrorMessage = ex.Message
                };
            }
        }
    }

    public class UniversalBankingAdapter : IBankingAdapter
    {
        private readonly ILogger _logger;
        public UniversalBankingAdapter(ILogger logger) => _logger = logger;

        public async Task<BankConnectionResult> ConnectAsync(BankConnectionConfig config, CancellationToken ct = default)
        {
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT")
                    ?? "https://api.korenet.cloud/api/v1/fabric";
                var connectPayload = System.Text.Json.JsonSerializer.Serialize(new { adapter_type = "UNIVERSAL", bank_id = config.BankId });
                var connectContent = new System.Net.Http.StringContent(connectPayload, System.Text.Encoding.UTF8, "application/json");
                var connectResponse = await httpClient.PostAsync($"{fabricEndpoint}/banking/universal/connect", connectContent, ct);
                if (connectResponse.IsSuccessStatusCode)
                    return new BankConnectionResult { IsSuccess = true, ApiVersion = "Universal v1.0", SupportedOperations = new List<string> { "generic_payment", "generic_inquiry", "generic_settlement" } };
                _logger.LogWarning("UNIVERSAL connect returned {StatusCode}", connectResponse.StatusCode);
                return new BankConnectionResult { IsSuccess = false, ErrorMessage = $"UNIVERSAL connect returned {connectResponse.StatusCode}" };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UNIVERSAL connect failed");
                return new BankConnectionResult { IsSuccess = false, ErrorMessage = ex.Message };
            }
        }

        public async Task<UniversalApiResponse> ExecuteApiCallAsync(UniversalApiRequest request, CancellationToken ct = default)
        {
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") 
                    ?? "https://api.korenet.cloud/api/v1/fabric";

                var payload = new
                {
                    request_id = request.RequestId,
                    operation = request.Operation,
                    parameters = request.Parameters,
                    adapter_type = "UNIVERSAL",
                    message_format = "Generic"
                };

                var json = System.Text.Json.JsonSerializer.Serialize(payload);
                var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
                
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
                var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
                
                if (!string.IsNullOrEmpty(lickKey))
                {
                    var canonical = json + "\n" + timestamp;
                    using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey));
                    var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(canonical));
                    var signature = BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant();
                    
                    httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp);
                    httpClient.DefaultRequestHeaders.Add("x-lick-sig", signature);
                }

                var response = await httpClient.PostAsync($"{fabricEndpoint}/banking/universal/execute", content, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var responseContent = await response.Content.ReadAsStringAsync(ct);
                    var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent);
                    return new UniversalApiResponse
                    {
                        IsSuccess = true,
                        RequestId = request.RequestId,
                        Data = data ?? new Dictionary<string, object>()
                    };
                }
                
                _logger.LogWarning("Universal Banking API returned {StatusCode} for request {RequestId}", response.StatusCode, request.RequestId);
                return new UniversalApiResponse
                {
                    IsSuccess = false,
                    RequestId = request.RequestId,
                    ErrorMessage = $"Universal Banking API returned {response.StatusCode}"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Universal Banking API execution failed for request {RequestId}", request.RequestId);
                return new UniversalApiResponse
                {
                    IsSuccess = false,
                    RequestId = request.RequestId,
                    ErrorMessage = ex.Message
                };
            }
        }
    }

    public class MainframeLegacyAdapter : ILegacySystemAdapter
    {
        private readonly ILogger _logger;
        public MainframeLegacyAdapter(ILogger logger) => _logger = logger;

        public async Task<LegacySystemResponse> ExecuteLegacyCallAsync(LegacySystemRequest request, CancellationToken ct = default)
        {
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") 
                    ?? "https://api.korenet.cloud/api/v1/fabric";

                var payload = new
                {
                    system_id = request.SystemId,
                    system_type = request.SystemType,
                    operation = request.Operation,
                    raw_data = Convert.ToBase64String(request.RawData),
                    headers = request.Headers,
                    adapter_type = "MAINFRAME"
                };

                var json = System.Text.Json.JsonSerializer.Serialize(payload);
                var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
                
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
                var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
                
                if (!string.IsNullOrEmpty(lickKey))
                {
                    var canonical = json + "\n" + timestamp;
                    using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey));
                    var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(canonical));
                    var signature = BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant();
                    
                    httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp);
                    httpClient.DefaultRequestHeaders.Add("x-lick-sig", signature);
                }

                var response = await httpClient.PostAsync($"{fabricEndpoint}/legacy/mainframe/execute", content, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var responseContent = await response.Content.ReadAsStringAsync(ct);
                    var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent);
                    var rawResponse = data?.ContainsKey("raw_response") == true 
                        ? Convert.FromBase64String(data["raw_response"]?.ToString() ?? string.Empty) 
                        : Array.Empty<byte>();
                    return new LegacySystemResponse
                    {
                        IsSuccess = true,
                        RawResponse = rawResponse
                    };
                }
                
                _logger.LogWarning("Mainframe legacy API returned {StatusCode}", response.StatusCode);
                return new LegacySystemResponse
                {
                    IsSuccess = false,
                    ErrorMessage = $"Mainframe legacy API returned {response.StatusCode}"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Mainframe legacy call failed for system {SystemType}", request.SystemType);
                return new LegacySystemResponse
                {
                    IsSuccess = false,
                    ErrorMessage = ex.Message
                };
            }
        }
    }

    public class As400LegacyAdapter : ILegacySystemAdapter
    {
        private readonly ILogger _logger;
        public As400LegacyAdapter(ILogger logger) => _logger = logger;

        public async Task<LegacySystemResponse> ExecuteLegacyCallAsync(LegacySystemRequest request, CancellationToken ct = default)
        {
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") 
                    ?? "https://api.korenet.cloud/api/v1/fabric";

                var payload = new
                {
                    system_id = request.SystemId,
                    system_type = request.SystemType,
                    operation = request.Operation,
                    raw_data = Convert.ToBase64String(request.RawData),
                    headers = request.Headers,
                    adapter_type = "AS400"
                };

                var json = System.Text.Json.JsonSerializer.Serialize(payload);
                var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
                
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
                var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
                
                if (!string.IsNullOrEmpty(lickKey))
                {
                    var canonical = json + "\n" + timestamp;
                    using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey));
                    var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(canonical));
                    var signature = BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant();
                    
                    httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp);
                    httpClient.DefaultRequestHeaders.Add("x-lick-sig", signature);
                }

                var response = await httpClient.PostAsync($"{fabricEndpoint}/legacy/as400/execute", content, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var responseContent = await response.Content.ReadAsStringAsync(ct);
                    var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent);
                    var rawResponse = data?.ContainsKey("raw_response") == true 
                        ? Convert.FromBase64String(data["raw_response"]?.ToString() ?? string.Empty) 
                        : Array.Empty<byte>();
                    return new LegacySystemResponse
                    {
                        IsSuccess = true,
                        RawResponse = rawResponse
                    };
                }
                
                _logger.LogWarning("AS/400 legacy API returned {StatusCode}", response.StatusCode);
                return new LegacySystemResponse
                {
                    IsSuccess = false,
                    ErrorMessage = $"AS/400 legacy API returned {response.StatusCode}"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "AS/400 legacy call failed for system {SystemType}", request.SystemType);
                return new LegacySystemResponse
                {
                    IsSuccess = false,
                    ErrorMessage = ex.Message
                };
            }
        }
    }

    public class CobolLegacyAdapter : ILegacySystemAdapter
    {
        private readonly ILogger _logger;
        public CobolLegacyAdapter(ILogger logger) => _logger = logger;

        public async Task<LegacySystemResponse> ExecuteLegacyCallAsync(LegacySystemRequest request, CancellationToken ct = default)
        {
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") 
                    ?? "https://api.korenet.cloud/api/v1/fabric";

                var payload = new
                {
                    system_id = request.SystemId,
                    system_type = request.SystemType,
                    operation = request.Operation,
                    raw_data = Convert.ToBase64String(request.RawData),
                    headers = request.Headers,
                    adapter_type = "COBOL"
                };

                var json = System.Text.Json.JsonSerializer.Serialize(payload);
                var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
                
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
                var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
                
                if (!string.IsNullOrEmpty(lickKey))
                {
                    var canonical = json + "\n" + timestamp;
                    using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey));
                    var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(canonical));
                    var signature = BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant();
                    
                    httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp);
                    httpClient.DefaultRequestHeaders.Add("x-lick-sig", signature);
                }

                var response = await httpClient.PostAsync($"{fabricEndpoint}/legacy/cobol/execute", content, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var responseContent = await response.Content.ReadAsStringAsync(ct);
                    var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent);
                    var rawResponse = data?.ContainsKey("raw_response") == true 
                        ? Convert.FromBase64String(data["raw_response"]?.ToString() ?? string.Empty) 
                        : Array.Empty<byte>();
                    return new LegacySystemResponse
                    {
                        IsSuccess = true,
                        RawResponse = rawResponse
                    };
                }
                
                _logger.LogWarning("COBOL legacy API returned {StatusCode}", response.StatusCode);
                return new LegacySystemResponse
                {
                    IsSuccess = false,
                    ErrorMessage = $"COBOL legacy API returned {response.StatusCode}"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "COBOL legacy call failed for system {SystemType}", request.SystemType);
                return new LegacySystemResponse
                {
                    IsSuccess = false,
                    ErrorMessage = ex.Message
                };
            }
        }
    }

    public class FtpLegacyAdapter : ILegacySystemAdapter
    {
        private readonly ILogger _logger;
        public FtpLegacyAdapter(ILogger logger) => _logger = logger;

        public async Task<LegacySystemResponse> ExecuteLegacyCallAsync(LegacySystemRequest request, CancellationToken ct = default)
        {
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") 
                    ?? "https://api.korenet.cloud/api/v1/fabric";

                var payload = new
                {
                    system_id = request.SystemId,
                    system_type = request.SystemType,
                    operation = request.Operation,
                    raw_data = Convert.ToBase64String(request.RawData),
                    headers = request.Headers,
                    adapter_type = "FTP"
                };

                var json = System.Text.Json.JsonSerializer.Serialize(payload);
                var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
                
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
                var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
                
                if (!string.IsNullOrEmpty(lickKey))
                {
                    var canonical = json + "\n" + timestamp;
                    using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey));
                    var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(canonical));
                    var signature = BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant();
                    
                    httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp);
                    httpClient.DefaultRequestHeaders.Add("x-lick-sig", signature);
                }

                var response = await httpClient.PostAsync($"{fabricEndpoint}/legacy/ftp/execute", content, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var responseContent = await response.Content.ReadAsStringAsync(ct);
                    var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent);
                    var rawResponse = data?.ContainsKey("raw_response") == true 
                        ? Convert.FromBase64String(data["raw_response"]?.ToString() ?? string.Empty) 
                        : Array.Empty<byte>();
                    return new LegacySystemResponse
                    {
                        IsSuccess = true,
                        RawResponse = rawResponse
                    };
                }
                
                _logger.LogWarning("FTP legacy API returned {StatusCode}", response.StatusCode);
                return new LegacySystemResponse
                {
                    IsSuccess = false,
                    ErrorMessage = $"FTP legacy API returned {response.StatusCode}"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "FTP legacy call failed for system {SystemType}", request.SystemType);
                return new LegacySystemResponse
                {
                    IsSuccess = false,
                    ErrorMessage = ex.Message
                };
            }
        }
    }

    public class FixedWidthLegacyAdapter : ILegacySystemAdapter
    {
        private readonly ILogger _logger;
        public FixedWidthLegacyAdapter(ILogger logger) => _logger = logger;

        public async Task<LegacySystemResponse> ExecuteLegacyCallAsync(LegacySystemRequest request, CancellationToken ct = default)
        {
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") 
                    ?? "https://api.korenet.cloud/api/v1/fabric";

                var payload = new
                {
                    system_id = request.SystemId,
                    system_type = request.SystemType,
                    operation = request.Operation,
                    raw_data = Convert.ToBase64String(request.RawData),
                    headers = request.Headers,
                    adapter_type = "FIXED_WIDTH"
                };

                var json = System.Text.Json.JsonSerializer.Serialize(payload);
                var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
                
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
                var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
                
                if (!string.IsNullOrEmpty(lickKey))
                {
                    var canonical = json + "\n" + timestamp;
                    using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey));
                    var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(canonical));
                    var signature = BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant();
                    
                    httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp);
                    httpClient.DefaultRequestHeaders.Add("x-lick-sig", signature);
                }

                var response = await httpClient.PostAsync($"{fabricEndpoint}/legacy/fixedwidth/execute", content, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var responseContent = await response.Content.ReadAsStringAsync(ct);
                    var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent);
                    var rawResponse = data?.ContainsKey("raw_response") == true 
                        ? Convert.FromBase64String(data["raw_response"]?.ToString() ?? string.Empty) 
                        : Array.Empty<byte>();
                    return new LegacySystemResponse
                    {
                        IsSuccess = true,
                        RawResponse = rawResponse
                    };
                }
                
                _logger.LogWarning("Fixed-width legacy API returned {StatusCode}", response.StatusCode);
                return new LegacySystemResponse
                {
                    IsSuccess = false,
                    ErrorMessage = $"Fixed-width legacy API returned {response.StatusCode}"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Fixed-width legacy call failed for system {SystemType}", request.SystemType);
                return new LegacySystemResponse
                {
                    IsSuccess = false,
                    ErrorMessage = ex.Message
                };
            }
        }
    }

    public class GenericLegacyAdapter : ILegacySystemAdapter
    {
        private readonly ILogger _logger;
        public GenericLegacyAdapter(ILogger logger) => _logger = logger;

        public async Task<LegacySystemResponse> ExecuteLegacyCallAsync(LegacySystemRequest request, CancellationToken ct = default)
        {
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") 
                    ?? "https://api.korenet.cloud/api/v1/fabric";

                var payload = new
                {
                    system_id = request.SystemId,
                    system_type = request.SystemType,
                    operation = request.Operation,
                    raw_data = Convert.ToBase64String(request.RawData),
                    headers = request.Headers,
                    adapter_type = "GENERIC"
                };

                var json = System.Text.Json.JsonSerializer.Serialize(payload);
                var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
                
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
                var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
                
                if (!string.IsNullOrEmpty(lickKey))
                {
                    var canonical = json + "\n" + timestamp;
                    using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey));
                    var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(canonical));
                    var signature = BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant();
                    
                    httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp);
                    httpClient.DefaultRequestHeaders.Add("x-lick-sig", signature);
                }

                var response = await httpClient.PostAsync($"{fabricEndpoint}/legacy/generic/execute", content, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var responseContent = await response.Content.ReadAsStringAsync(ct);
                    var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent);
                    var rawResponse = data?.ContainsKey("raw_response") == true 
                        ? Convert.FromBase64String(data["raw_response"]?.ToString() ?? string.Empty) 
                        : Array.Empty<byte>();
                    return new LegacySystemResponse
                    {
                        IsSuccess = true,
                        RawResponse = rawResponse
                    };
                }
                
                _logger.LogWarning("Generic legacy API returned {StatusCode}", response.StatusCode);
                return new LegacySystemResponse
                {
                    IsSuccess = false,
                    ErrorMessage = $"Generic legacy API returned {response.StatusCode}"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Generic legacy call failed for system {SystemType}", request.SystemType);
                return new LegacySystemResponse
                {
                    IsSuccess = false,
                    ErrorMessage = ex.Message
                };
            }
        }
    }
}
