using KoreNet.API.Controllers;
using KoreNet.API.Models;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Security;
using global::Common.Fabric.Services;
using Microsoft.Extensions.Logging;
using Fabric.Data.Repositories;
using Fabric.Data.Entities;
using System.Text.Json;
using Azure.Security.KeyVault.Secrets;
using Azure.Identity;

namespace KoreNet.API.Services
{
    public class InvestecNostroService : IInvestecNostroService
    {
        private readonly IAuditTrail _auditTrail;
        private readonly IEncryptionService _encryption;
        private readonly ILogger<InvestecNostroService> _logger;
        private readonly ISettlementTransactionRepository _settlementRepo;
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly IConfiguration _configuration;
        private readonly SecretClient _keyVaultClient;

        public InvestecNostroService(
            IAuditTrail auditTrail,
            IEncryptionService encryption,
            ILogger<InvestecNostroService> logger,
            ISettlementTransactionRepository settlementRepo,
            IHttpClientFactory httpClientFactory,
            IConfiguration configuration)
        {
            _auditTrail = auditTrail;
            _encryption = encryption;
            _logger = logger;
            _settlementRepo = settlementRepo;
            _httpClientFactory = httpClientFactory;
            _configuration = configuration;
            
            var keyVaultUrl = _configuration["Azure:KeyVault:Url"] ?? "https://korenet-kv.vault.azure.net/";
            _keyVaultClient = new SecretClient(new Uri(keyVaultUrl), global::Common.Fabric.Security.AzureCredentialFactory.Create());
        }

        public async Task<InvestecTransferResult> ExecuteTransferAsync(InvestecTransferRequest request)
        {
            await _auditTrail.LogAsync("InvestecTransferExecution", new
            {
                transferId = request.TransferId,
                amount = request.Amount,
                priority = request.Priority,
                settlementMode = request.SettlementMode
            });

            if (request.Amount > 5000000000m)
            {
                return new InvestecTransferResult
                {
                    Success = false,
                    Error = "Transaction exceeds maximum ZAR limit of 5B per transaction",
                    TransferId = request.TransferId
                };
            }

            var dailyTotal = await GetDailyInvestecTotalAsync();
            if (dailyTotal + (double)request.Amount > 10000000000.0)
            {
                return new InvestecTransferResult
                {
                    Success = false,
                    Error = "Transaction would exceed daily ZAR limit of 10B",
                    TransferId = request.TransferId
                };
            }

            var executionReference = await ProcessInvestecT0SettlementAsync(request);

            var result = new InvestecTransferResult
            {
                Success = true,
                TransferId = request.TransferId,
                Amount = request.Amount,
                Priority = request.Priority,
                SettlementMode = request.SettlementMode,
                ExecutionReference = executionReference,
                Timestamp = DateTime.UtcNow.ToString("o")
            };

            await _auditTrail.LogAsync("InvestecTransferCompleted", new
            {
                transferId = request.TransferId,
                executionReference,
                amount = request.Amount
            });

            return result;
        }

        private async Task<double> GetDailyInvestecTotalAsync()
        {
            var today = DateTime.UtcNow.Date;
            var tomorrow = today.AddDays(1);
            
            var transactions = await _settlementRepo.GetPendingForPostAsync(1000);
            var dailyTotal = transactions
                .Where(t => t.CreatedAt >= today && t.CreatedAt < tomorrow)
                .Where(t => t.BankName == "Investec" || t.BankSwift == "IVESZAJJXXX")
                .Sum(t => (double)t.Amount);
            
            _logger.LogInformation("Daily Investec total calculated: {Total} ZAR", dailyTotal);
            return dailyTotal;
        }

        private async Task<string> ProcessInvestecT0SettlementAsync(InvestecTransferRequest request)
        {
            try
            {
                var investecApiKey = await _keyVaultClient.GetSecretAsync("InvestecApiKey");
                var investecApiUrl = _configuration["Investec:ApiUrl"] ?? "https://openapi.investec.com";
                
                var httpClient = _httpClientFactory.CreateClient();
                httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {investecApiKey.Value.Value}");
                
                var settlementPayload = new
                {
                    transferId = request.TransferId,
                    amount = request.Amount,
                    currency = "ZAR",
                    priority = request.Priority,
                    settlementMode = request.SettlementMode,
                    accountNumber = "50023258486",
                    swiftCode = "IVESZAJJXXX",
                    timestamp = DateTime.UtcNow
                };
                
                var response = await httpClient.PostAsJsonAsync(
                    $"{investecApiUrl}/za/pb/v1/accounts/transfer",
                    settlementPayload
                );
                
                response.EnsureSuccessStatusCode();
                var result = await response.Content.ReadFromJsonAsync<JsonElement>();
                
                var executionReference = result.GetProperty("transactionReference").GetString() 
                    ?? $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}";
                
                var settlementEntity = new SettlementTransactionEntity
                {
                    PaymentId = request.TransferId,
                    // Bank API accepted the instruction — that is acceptance
                    // evidence, not settlement/credit evidence. SETTLED requires
                    // a credit-grade inward confirmation.
                    Status = "BANK_ACCEPTED",
                    GlPosted = false,
                    Amount = request.Amount,
                    Currency = "ZAR",
                    BankName = "Investec",
                    BankSwift = "IVESZAJJXXX",
                    AccountNumber = "50023258486",
                    SettlementReference = executionReference,
                    Description = $"T0 Settlement - Priority: {request.Priority}",
                    PostedAt = DateTime.UtcNow,
                    SettledAt = null,
                    Metadata = JsonSerializer.Serialize(new
                    {
                        priority = request.Priority,
                        settlementMode = request.SettlementMode,
                        apiResponse = result.ToString()
                    })
                };
                
                await _settlementRepo.CreateAsync(settlementEntity);
                
                _logger.LogInformation("Investec T0 settlement processed: {Reference}", executionReference);
                return executionReference;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to process Investec T0 settlement for transfer {TransferId}", request.TransferId);
                throw new InvalidOperationException($"Investec settlement failed: {ex.Message}", ex);
            }
        }

        public async Task<InvestecNostroOperationsResponse> GetNostroStatementAsync(InvestecNostroOperationsRequest request)
        {
            await _auditTrail.LogAsync("InvestecNostroStatementRetrieval", new
            {
                accountNumber = request.AccountNumber,
                durationDays = request.DurationDays,
                includeSubLedgers = request.IncludeSubLedgers
            });

            try
            {
                var investecApiKey = await _keyVaultClient.GetSecretAsync("InvestecApiKey");
                var investecApiUrl = _configuration["Investec:ApiUrl"] ?? "https://openapi.investec.com";
                
                var httpClient = _httpClientFactory.CreateClient();
                httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {investecApiKey.Value.Value}");
                
                var endDate = DateTime.UtcNow;
                var startDate = endDate.AddDays(-request.DurationDays);
                
                var accountNumber = request.AccountNumber ?? "50023258486";
                
                var statementUrl = $"{investecApiUrl}/za/pb/v1/accounts/{accountNumber}/transactions" +
                    $"?fromDate={startDate:yyyy-MM-dd}&toDate={endDate:yyyy-MM-dd}";
                
                var statementResponse = await httpClient.GetAsync(statementUrl);
                statementResponse.EnsureSuccessStatusCode();
                
                var statementData = await statementResponse.Content.ReadFromJsonAsync<JsonElement>();
                
                var balanceUrl = $"{investecApiUrl}/za/pb/v1/accounts/{accountNumber}/balance";
                var balanceResponse = await httpClient.GetAsync(balanceUrl);
                balanceResponse.EnsureSuccessStatusCode();
                
                var balanceData = await balanceResponse.Content.ReadFromJsonAsync<JsonElement>();
                var currentBalance = balanceData.GetProperty("currentBalance").GetDecimal();
                var currency = balanceData.GetProperty("currency").GetString() ?? "USD";
                
                var transactions = new List<NostroTransaction>();
                
                if (statementData.TryGetProperty("transactions", out var transactionsArray))
                {
                    foreach (var txn in transactionsArray.EnumerateArray())
                    {
                        transactions.Add(new NostroTransaction
                        {
                            TransactionId = txn.GetProperty("transactionId").GetString() ?? "",
                            Date = txn.GetProperty("transactionDate").GetString() ?? "",
                            Type = txn.GetProperty("type").GetString() ?? "",
                            Amount = txn.GetProperty("amount").GetDecimal(),
                            Currency = txn.TryGetProperty("currency", out var curr) ? curr.GetString() ?? currency : currency,
                            Description = txn.GetProperty("description").GetString() ?? "",
                            Reference = txn.TryGetProperty("reference", out var refProp) ? refProp.GetString() ?? "" : "",
                            Status = txn.GetProperty("status").GetString() ?? "COMPLETED"
                        });
                    }
                }
                
                var subLedgers = new List<SubLedger>();
                if (request.IncludeSubLedgers)
                {
                    var subLedgerTransactions = await _settlementRepo.GetPendingForPostAsync(1000);
                    var escrowTransactions = subLedgerTransactions
                        .Where(t => t.AccountNumber == accountNumber)
                        .Where(t => t.Description?.Contains("ESCROW", StringComparison.OrdinalIgnoreCase) == true)
                        .ToList();
                    
                    if (escrowTransactions.Any())
                    {
                        var escrowBalance = escrowTransactions.Sum(t => t.Amount);
                        var escrowTxns = escrowTransactions.Select(t => new NostroTransaction
                        {
                            TransactionId = t.PaymentId,
                            Date = t.CreatedAt.ToString("yyyy-MM-dd"),
                            Type = "ESCROW_DEPOSIT",
                            Amount = t.Amount,
                            Currency = t.Currency,
                            Description = t.Description ?? "",
                            Reference = t.SettlementReference ?? "",
                            Status = t.Status
                        }).ToList();
                        
                        subLedgers.Add(new SubLedger
                        {
                            SubLedgerId = "INVESTEC-ESCROW-001",
                            SubLedgerName = "Investec Nostro Escrow Account",
                            SubLedgerType = "ESCROW",
                            Balance = escrowBalance,
                            Currency = currency,
                            Transactions = escrowTxns
                        });
                    }
                }
                
                var response = new InvestecNostroOperationsResponse
                {
                    AccountNumber = accountNumber,
                    AccountHolder = "Marjorie Bingham",
                    SwiftCode = "IVESZAJJXXX",
                    Currency = currency,
                    CurrentBalance = currentBalance,
                    StatementPeriodStart = startDate.ToString("yyyy-MM-dd"),
                    StatementPeriodEnd = endDate.ToString("yyyy-MM-dd"),
                    Transactions = transactions,
                    SubLedgers = subLedgers,
                    GeneratedAt = DateTime.UtcNow
                };
                
                await _auditTrail.LogAsync("InvestecNostroStatementGenerated", new
                {
                    accountNumber,
                    transactionCount = transactions.Count,
                    subLedgerCount = subLedgers.Count,
                    currentBalance
                });
                
                return response;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to retrieve Investec nostro statement for account {AccountNumber}", request.AccountNumber);
                throw new InvalidOperationException($"Investec nostro statement retrieval failed: {ex.Message}", ex);
            }
        }
    }
}
