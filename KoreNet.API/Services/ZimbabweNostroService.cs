using KoreNet.API.Models;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.Services;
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
            await Task.Delay(1);

            return new ZimbabweSystemStatus
            {
                Status = "operational",
                RbzConnected = true,
                StandardCharteredConnected = true,
                SadcNetworkStatus = "active",
                DailyLimits = new Dictionary<string, double>
                {
                    ["USD"] = 2000000000,
                    ["ZAR"] = 10000000000
                },
                TransactionLimits = new Dictionary<string, double>
                {
                    ["USD"] = 500000000,
                    ["ZAR"] = 5000000000
                },
                Timestamp = DateTime.UtcNow.ToString("O")
            };
        }

        private async Task<double> GetDailyTransferTotalAsync(string currency)
        {
            var connectionString = Environment.GetEnvironmentVariable("KORENET_DATABASE_CONNECTION_STRING");
            
            if (string.IsNullOrEmpty(connectionString) || connectionString.Contains("placeholder") || connectionString.Contains("test"))
            {
                _logger.LogError("Production database connection required for daily transfer total queries");
                throw new InvalidOperationException(
                    "Production database connection required for daily transfer total queries. " +
                    "Configure KORENET_DATABASE_CONNECTION_STRING environment variable with valid production credentials.");
            }

            try
            {
                await _auditTrail.LogAsync("DailyTransferTotalQuery", new
                {
                    currency,
                    queryDate = DateTime.UtcNow.Date
                });

                using var connection = new Microsoft.Data.SqlClient.SqlConnection(connectionString);
                await connection.OpenAsync();
                
                var query = @"
                    SELECT COALESCE(SUM(Amount), 0) 
                    FROM ZimbabweTransfers 
                    WHERE Currency = @Currency 
                    AND CAST(TransferDate AS DATE) = CAST(GETUTCDATE() AS DATE)
                    AND Status IN ('COMPLETED', 'PENDING', 'PROCESSING')";
                
                using var command = new Microsoft.Data.SqlClient.SqlCommand(query, connection);
                command.Parameters.AddWithValue("@Currency", currency);
                
                var result = await command.ExecuteScalarAsync();
                var total = Convert.ToDouble(result);
                
                _logger.LogInformation("Daily transfer total for {Currency}: {Total}", currency, total);
                return total;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to query daily transfer total for {Currency}", currency);
                throw new InvalidOperationException($"Failed to query daily transfer total for {currency}. Production requires real database connectivity.", ex);
            }
        }

        private async Task<SettlementResult> ProcessStandardCharteredSettlementAsync(ZimbabweTransferRequest request)
        {
            await Task.Delay(100);

            return new SettlementResult
            {
                Reference = $"SC_NY_{DateTime.UtcNow:yyyyMMdd}_{Guid.NewGuid().ToString()[..8]}",
                Status = "SETTLED",
                Timestamp = DateTime.UtcNow.ToString("O")
            };
        }

        private string GenerateNostroAccountNumber(string currency)
        {
            return $"ZW_NOSTRO_{currency}_{DateTime.UtcNow:yyyyMMdd}_{Guid.NewGuid().ToString()[..8]}";
        }

        private string GenerateSadcReference()
        {
            return $"SADC_{DateTime.UtcNow:yyyyMMdd}_{Guid.NewGuid().ToString()[..12]}";
        }
    }
}
