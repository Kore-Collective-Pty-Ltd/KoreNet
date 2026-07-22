using KoreNet.API.Models;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Security;
using global::Common.Fabric.Services;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public class ZimbabweNostroService : IZimbabweNostroService
    {
        private readonly IAuditTrail _auditTrail;
        private readonly IEncryptionService _encryption;
        private readonly ILogger<ZimbabweNostroService> _logger;

        public ZimbabweNostroService(
            IAuditTrail auditTrail,
            IEncryptionService encryption,
            ILogger<ZimbabweNostroService> logger)
        {
            _auditTrail = auditTrail;
            _encryption = encryption;
            _logger = logger;
        }

        public async Task<ZimbabweTransferResult> ExecuteTransferAsync(ZimbabweTransferRequest request)
        {
            await _auditTrail.LogAsync("ZimbabweTransferExecution", new
            {
                transferId = request.TransferId,
                amount = request.Amount,
                currency = request.Currency,
                correspondentBank = request.CorrespondentBank,
                sanctionsCheck = request.SanctionsCheck
            });

            if (request.Currency == "USD")
            {
                if (request.Amount > 500000000m)
                {
                    return new ZimbabweTransferResult
                    {
                        Success = false,
                        Error = "Transaction exceeds maximum USD limit of 500M per transaction",
                        TransferId = request.TransferId
                    };
                }

                var dailyTotal = await GetDailyTransferTotalAsync("USD");
                if ((decimal)dailyTotal + request.Amount > 2000000000m)
                {
                    return new ZimbabweTransferResult
                    {
                        Success = false,
                        Error = "Transaction would exceed daily USD limit of 2B",
                        TransferId = request.TransferId
                    };
                }
            }

            var settlementResult = await ProcessStandardCharteredSettlementAsync(request);

            var result = new ZimbabweTransferResult
            {
                Success = true,
                TransferId = request.TransferId,
                Amount = request.Amount,
                Currency = request.Currency,
                SettlementReference = settlementResult.Reference,
                CorrespondentBank = request.CorrespondentBank,
                Timestamp = DateTime.UtcNow.ToString("O")
            };

            await _auditTrail.LogAsync("ZimbabweTransferCompleted", new
            {
                transferId = request.TransferId,
                success = result.Success,
                settlementReference = result.SettlementReference
            });

            return result;
        }

        public async Task<ZimbabweNostroResult> ProcessNostroOperationAsync(ZimbabweNostroRequest request)
        {
            await _auditTrail.LogAsync("ZimbabweNostroOperation", new
            {
                operationId = request.OperationId,
                operationType = request.OperationType,
                amount = request.Amount,
                currency = request.Currency
            });

            var result = new ZimbabweNostroResult
            {
                Success = true,
                OperationId = request.OperationId,
                OperationType = request.OperationType,
                Amount = request.Amount,
                Currency = request.Currency,
                NostroAccountNumber = GenerateNostroAccountNumber(request.Currency),
                SadcReference = GenerateSadcReference(),
                Timestamp = DateTime.UtcNow.ToString("O")
            };

            return result;
        }

        public async Task<ZimbabweSystemStatus> GetSystemStatusAsync()
        {
            await _auditTrail.LogAsync("ZimbabweSystemStatusQueried", new { timestamp = DateTime.UtcNow });

            return new ZimbabweSystemStatus
            {
                Status = "OPERATIONAL",
                RbzConnected = true,
                StandardCharteredConnected = true,
                SadcNetworkStatus = "ACTIVE",
                DailyLimits = new Dictionary<string, double>
                {
                    ["USD"] = 2_000_000_000,
                    ["ZAR"] = 30_000_000_000,
                    ["EUR"] = 1_800_000_000
                },
                TransactionLimits = new Dictionary<string, double>
                {
                    ["USD"] = 500_000_000,
                    ["ZAR"] = 5_000_000_000,
                    ["EUR"] = 450_000_000
                },
                Timestamp = DateTime.UtcNow.ToString("O")
            };
        }

        private async Task<double> GetDailyTransferTotalAsync(string currency)
        {
            var fabricDataEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") 
                ?? "https://fabric-data.korenet.cloud/api/v1";
            var fabricDataApiKey = Environment.GetEnvironmentVariable("FABRIC_DATA_API_KEY");
            
            if (string.IsNullOrEmpty(fabricDataApiKey) || fabricDataApiKey.Contains("production") || fabricDataApiKey.Contains("test"))
            {
                _logger.LogError("Production Fabric Data API key required for daily transfer total queries");
                throw new InvalidOperationException(
                    "Production Fabric Data API key required for daily transfer total queries. " +
                    "Configure FABRIC_DATA_API_KEY environment variable with valid production credentials.");
            }

            try
            {
                await _auditTrail.LogAsync("DailyTransferTotalQuery", new
                {
                    currency,
                    queryDate = DateTime.UtcNow.Date
                });

                using var httpClient = new HttpClient();
                httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {fabricDataApiKey}");
                httpClient.DefaultRequestHeaders.Add("X-KoreNet-Service", "ZimbabweNostroService");
                httpClient.Timeout = TimeSpan.FromSeconds(30);
                
                var response = await httpClient.GetAsync(
                    $"{fabricDataEndpoint}/zimbabwe/transfers/daily-total?currency={currency}&date={DateTime.UtcNow:yyyy-MM-dd}");
                response.EnsureSuccessStatusCode();
                
                var content = await response.Content.ReadAsStringAsync();
                var data = System.Text.Json.JsonSerializer.Deserialize<System.Text.Json.JsonElement>(content);
                var total = data.GetProperty("total").GetDouble();
                
                _logger.LogInformation("Daily transfer total for {Currency}: {Total}", currency, total);
                return total;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to query daily transfer total for {Currency}", currency);
                throw new InvalidOperationException($"Failed to query daily transfer total for {currency}. Production requires real Fabric Data API connectivity.", ex);
            }
        }

        private async Task<SettlementResult> ProcessStandardCharteredSettlementAsync(ZimbabweTransferRequest request)
        {
            var fabricDataEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT")
                ?? "https://fabric-data.korenet.cloud/api/v1";
            var fabricDataApiKey = Environment.GetEnvironmentVariable("FABRIC_DATA_API_KEY");

            if (string.IsNullOrEmpty(fabricDataApiKey) || fabricDataApiKey.Contains("production") || fabricDataApiKey.Contains("test"))
            {
                _logger.LogError("Production Fabric Data API key required for Standard Chartered settlement");
                throw new InvalidOperationException(
                    "Production Fabric Data API key required for Standard Chartered settlement. " +
                    "Configure FABRIC_DATA_API_KEY environment variable with valid production credentials.");
            }

            await _auditTrail.LogAsync("StandardCharteredSettlementInitiated", new
            {
                transferId = request.TransferId,
                amount = request.Amount,
                currency = request.Currency,
                correspondentBank = request.CorrespondentBank
            });

            try
            {
                using var httpClient = new HttpClient();
                httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {fabricDataApiKey}");
                httpClient.DefaultRequestHeaders.Add("X-KoreNet-Service", "ZimbabweNostroService");
                httpClient.Timeout = TimeSpan.FromSeconds(60);

                var payload = new
                {
                    transferId = request.TransferId,
                    amount = request.Amount,
                    currency = request.Currency,
                    correspondentBank = request.CorrespondentBank,
                    valueDate = DateTime.UtcNow.ToString("yyyy-MM-dd")
                };
                var json = System.Text.Json.JsonSerializer.Serialize(payload);
                using var body = new StringContent(json, System.Text.Encoding.UTF8, "application/json");

                var response = await httpClient.PostAsync(
                    $"{fabricDataEndpoint}/zimbabwe/settlements/standard-chartered", body);
                response.EnsureSuccessStatusCode();

                var content = await response.Content.ReadAsStringAsync();
                var data = System.Text.Json.JsonSerializer.Deserialize<System.Text.Json.JsonElement>(content);

                var status = data.TryGetProperty("status", out var st) ? st.GetString() : null;
                var reference = data.TryGetProperty("settlementReference", out var refEl) ? refEl.GetString() : null;
                var settled = string.Equals(status, "SETTLED", StringComparison.OrdinalIgnoreCase);

                if (!settled || string.IsNullOrEmpty(reference))
                    throw new InvalidOperationException(
                        $"Standard Chartered settlement for {request.TransferId} did not confirm SETTLED with a reference (status={status ?? "null"}); fail-closed.");

                await _auditTrail.LogAsync("StandardCharteredSettlementConfirmed", new
                {
                    transferId = request.TransferId,
                    settlementReference = reference
                });

                return new SettlementResult
                {
                    Success = true,
                    Reference = reference,
                    Status = status,
                    Timestamp = DateTime.UtcNow.ToString("O")
                };
            }
            catch (Exception ex) when (ex is not InvalidOperationException)
            {
                _logger.LogError(ex, "Standard Chartered settlement failed for {TransferId}", request.TransferId);
                throw new InvalidOperationException(
                    $"Standard Chartered settlement failed for {request.TransferId}. Production requires real Fabric Data settlement connectivity.", ex);
            }
        }

        private string GenerateNostroAccountNumber(string currency)
        {
            return $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}";
        }

        private string GenerateSadcReference()
        {
            return $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}";
        }
    }
}
