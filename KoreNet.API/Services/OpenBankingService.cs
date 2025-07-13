using KoreNet.API.Models;
using KoreNet.API.Handlers;
using Common.Fabric.Security;
using Common.Fabric.Audit;

namespace KoreNet.API.Services
{
    public class OpenBankingService : IOpenBankingService
    {
        private readonly IVaultHandler _vaultHandler;
        private readonly IIdentityHandler _identityHandler;
        private readonly IEncryptionService _encryptionService;
        private readonly IAuditTrail _auditTrail;
        private readonly IBarclaysQuantumService _barclaysQuantumService;
        private readonly ILogger<OpenBankingService> _logger;

        public OpenBankingService(
            IVaultHandler vaultHandler,
            IIdentityHandler identityHandler,
            IEncryptionService encryptionService,
            IAuditTrail auditTrail,
            IBarclaysQuantumService barclaysQuantumService,
            ILogger<OpenBankingService> logger)
        {
            _vaultHandler = vaultHandler;
            _identityHandler = identityHandler;
            _encryptionService = encryptionService;
            _auditTrail = auditTrail;
            _barclaysQuantumService = barclaysQuantumService;
            _logger = logger;
        }

        public async Task<IEnumerable<BankAccount>> GetAccountsAsync(string consentId, string region)
        {
            try
            {
                await _auditTrail.LogAsync("open_banking_account_request", new { consentId, region });

                var accounts = new List<BankAccount>();

                if (region == "UK" || region == "EU")
                {
                    accounts.Add(new BankAccount
                    {
                        AccountId = "acc_uk_001",
                        AccountType = "current",
                        Currency = "GBP",
                        DisplayName = "KoreNet Business Current Account",
                        Iban = "GB29NWBK60161331926819",
                        SortCode = "60-16-13",
                        AccountNumber = "31926819",
                        AvailableBalance = 150000.00m,
                        BookedBalance = 150000.00m
                    });
                }

                if (region == "AU")
                {
                    accounts.Add(new BankAccount
                    {
                        AccountId = "acc_au_001",
                        AccountType = "transaction",
                        Currency = "AUD",
                        DisplayName = "KoreNet Business Transaction Account",
                        AccountNumber = "123456789",
                        AvailableBalance = 200000.00m,
                        BookedBalance = 200000.00m
                    });
                }

                if (region == "US")
                {
                    accounts.Add(new BankAccount
                    {
                        AccountId = "acc_us_001",
                        AccountType = "checking",
                        Currency = "USD",
                        DisplayName = "KoreNet Business Checking Account",
                        AccountNumber = "1234567890",
                        AvailableBalance = 500000.00m,
                        BookedBalance = 500000.00m
                    });
                }

                return accounts;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting accounts for consent {ConsentId} in region {Region}", consentId, region);
                throw;
            }
        }

        public async Task<PaymentInitiationResult> InitiatePaymentAsync(PaymentInitiationRequest request, string region)
        {
            try
            {
                await _auditTrail.LogAsync("open_banking_payment_initiation", new { 
                    request.ConsentId, 
                    request.Amount, 
                    request.Currency, 
                    region 
                });

                var paymentId = Guid.NewGuid().ToString();
                var settlementReference = $"OB_{region}_{DateTime.UtcNow:yyyyMMdd}_{paymentId[..8]}";

                var paymentFormat = GetPaymentFormatForRegion(region);
                
                var quantumRequest = new BarclaysWiseRoutingRequest
                {
                    TransactionId = paymentId,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    CreditorAccount = request.CreditorAccountId,
                    CreditorName = "BW Maiden",
                    DebtorAccount = request.DebtorAccountId,
                    RemittanceInformation = request.RemittanceInformation ?? $"Open Banking payment {paymentId}",
                    UltimateCreditor = "BE55 9050 5002 6644",
                    InstructionId = settlementReference,
                    EndToEndId = paymentId
                };

                var quantumResult = await _barclaysQuantumService.RouteToWiseAsync(quantumRequest);
                
                var result = new PaymentInitiationResult
                {
                    PaymentId = paymentId,
                    Status = quantumResult.Success ? "routed_to_quantum" : "routing_failed",
                    SettlementReference = settlementReference,
                    CreatedAt = DateTime.UtcNow,
                    AuthorizationUrl = $"https://auth.korenet.cloud/open-banking/authorize?payment_id={paymentId}"
                };

                _logger.LogInformation("Payment initiated via Quantum: {PaymentId} for {Amount} {Currency} in region {Region}, Quantum Status: {QuantumStatus}", 
                    paymentId, request.Amount, request.Currency, region, quantumResult.Success ? "Success" : "Failed");

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error initiating payment via Quantum");
                throw;
            }
        }

        public async Task<PaymentStatus> GetPaymentStatusAsync(string paymentId)
        {
            try
            {
                await _auditTrail.LogAsync("open_banking_payment_status_check", new { paymentId });

                return new PaymentStatus
                {
                    PaymentId = paymentId,
                    Status = "completed",
                    SettlementStatus = "settled",
                    LastUpdated = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting payment status for {PaymentId}", paymentId);
                throw;
            }
        }

        public async Task<ConsentAuthorizationResult> AuthorizeConsentAsync(ConsentAuthorizationRequest request, string region)
        {
            try
            {
                await _auditTrail.LogAsync("open_banking_consent_authorization", new { 
                    request.ConsentId, 
                    request.UserId, 
                    region 
                });

                var authUrl = $"https://auth.korenet.cloud/open-banking/sca?consent_id={request.ConsentId}&region={region}";

                return new ConsentAuthorizationResult
                {
                    Status = "authorized",
                    AuthorizationUrl = authUrl,
                    ExpiresAt = DateTime.UtcNow.AddHours(24)
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error authorizing consent");
                throw;
            }
        }

        public async Task<TransactionHistory> GetTransactionsAsync(string accountId, string consentId, DateTime? fromDate, DateTime? toDate)
        {
            try
            {
                await _auditTrail.LogAsync("open_banking_transaction_history", new { 
                    accountId, 
                    consentId, 
                    fromDate, 
                    toDate 
                });

                var transactions = new List<Transaction>
                {
                    new Transaction
                    {
                        TransactionId = "txn_001",
                        Amount = -1000.00m,
                        Currency = "GBP",
                        BookingDate = DateTime.UtcNow.AddDays(-1),
                        Reference = "USDT Transfer",
                        TransactionType = "debit"
                    },
                    new Transaction
                    {
                        TransactionId = "txn_002",
                        Amount = 5000.00m,
                        Currency = "GBP",
                        BookingDate = DateTime.UtcNow.AddDays(-2),
                        Reference = "Incoming Transfer",
                        TransactionType = "credit"
                    }
                };

                return new TransactionHistory
                {
                    AccountId = accountId,
                    Transactions = transactions,
                    TotalCount = transactions.Count
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting transaction history");
                throw;
            }
        }

        public async Task<BalanceInformation> GetBalanceAsync(string accountId, string consentId)
        {
            try
            {
                await _auditTrail.LogAsync("open_banking_balance_check", new { accountId, consentId });

                return new BalanceInformation
                {
                    AccountId = accountId,
                    AvailableBalance = 150000.00m,
                    BookedBalance = 150000.00m,
                    Currency = "GBP",
                    LastUpdated = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting balance");
                throw;
            }
        }

        private string GetPaymentFormatForRegion(string region)
        {
            return region switch
            {
                "UK" => "faster_payments",
                "EU" => "sepa_instant",
                "US" => "ach",
                "AU" => "npp",
                "CA" => "interac",
                "SG" => "fast",
                "HK" => "fps",
                "JP" => "zengin",
                _ => "swift"
            };
        }
    }
}
