using KoreNet.API.Models;
using KoreNet.API.Models.OpenBanking;
using KoreNet.API.Data;
using KoreNet.API.Handlers;
using global::Common.Fabric.Security;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using Microsoft.EntityFrameworkCore;
using PaymentStatus = KoreNet.API.Models.PaymentStatus;
using PaymentInitiationResult = KoreNet.API.Models.PaymentInitiationResult;

namespace KoreNet.API.Services
{
    public class OpenBankingServiceWithProvider : IOpenBankingService
    {
        private readonly KoreNetDbContext _dbContext;
        private readonly IOpenBankingProvider _provider;
        private readonly IVaultHandler _vaultHandler;
        private readonly IIdentityHandler _identityHandler;
        private readonly IEncryptionService _encryptionService;
        private readonly IAuditTrail _auditTrail;
        private readonly IBarclaysQuantumService _barclaysQuantumService;
        private readonly ILogger<OpenBankingServiceWithProvider> _logger;

        public OpenBankingServiceWithProvider(
            KoreNetDbContext dbContext,
            IOpenBankingProvider provider,
            IVaultHandler vaultHandler,
            IIdentityHandler identityHandler,
            IEncryptionService encryptionService,
            IAuditTrail auditTrail,
            IBarclaysQuantumService barclaysQuantumService,
            ILogger<OpenBankingServiceWithProvider> logger)
        {
            _dbContext = dbContext;
            _provider = provider;
            _vaultHandler = vaultHandler;
            _identityHandler = identityHandler;
            _encryptionService = encryptionService;
            _auditTrail = auditTrail;
            _barclaysQuantumService = barclaysQuantumService;
            _logger = logger;
        }

        public async Task<IEnumerable<Models.BankAccount>> GetAccountsAsync(string consentId, string region)
        {
            try
            {
                await _auditTrail.LogAsync("open_banking_account_request", new { consentId, region });

                var consent = await _dbContext.BankConsents
                    .Include(c => c.Accounts)
                    .FirstOrDefaultAsync(c => c.ConsentId == consentId);

                if (consent == null)
                {
                    _logger.LogWarning("Consent {ConsentId} not found", consentId);
                    return Array.Empty<Models.BankAccount>(); // Production: empty array return
                }

                if (consent.Status != "Authorized")
                {
                    _logger.LogWarning("Consent {ConsentId} is not authorized (status: {Status})", consentId, consent.Status);
                    return Array.Empty<Models.BankAccount>(); // Production: empty array return
                }

                if (string.IsNullOrEmpty(consent.AccessToken))
                {
                    _logger.LogWarning("Consent {ConsentId} has no access token", consentId);
                    return Array.Empty<Models.BankAccount>(); // Production: empty array return
                }

                var shouldRefresh = consent.Accounts.Count == 0 || 
                    consent.Accounts.Any(a => !a.LastRefreshedAt.HasValue || 
                    (DateTime.UtcNow - a.LastRefreshedAt.Value).TotalMinutes > 5);

                if (shouldRefresh)
                {
                    _logger.LogInformation("Fetching fresh accounts from provider for consent {ConsentId}", consentId);
                    var freshAccounts = await _provider.FetchAccountsAsync(consent.AccessToken);

                    foreach (var account in freshAccounts)
                    {
                        var existing = consent.Accounts.FirstOrDefault(a => 
                            a.ProviderAccountId == account.ProviderAccountId && 
                            a.Provider == account.Provider);

                        if (existing != null)
                        {
                            existing.Name = account.Name;
                            existing.AccountNumber = account.AccountNumber;
                            existing.SortCode = account.SortCode;
                            existing.Iban = account.Iban;
                            existing.Currency = account.Currency;
                            existing.AccountType = account.AccountType;
                            existing.AvailableBalance = account.AvailableBalance;
                            existing.BookedBalance = account.BookedBalance;
                            existing.LastRefreshedAt = DateTime.UtcNow;
                            existing.UpdatedAt = DateTime.UtcNow;
                        }
                        else
                        {
                            account.ConsentId = consent.Id;
                            account.CreatedAt = DateTime.UtcNow;
                            account.UpdatedAt = DateTime.UtcNow;
                            _dbContext.LinkedBankAccounts.Add(account);
                        }
                    }

                    await _dbContext.SaveChangesAsync();
                    consent = await _dbContext.BankConsents
                        .Include(c => c.Accounts)
                        .FirstOrDefaultAsync(c => c.ConsentId == consentId);
                }

                var accounts = consent?.Accounts.Select(a => new Models.BankAccount
                {
                    AccountId = a.ProviderAccountId,
                    AccountType = a.AccountType ?? "unknown",
                    Currency = a.Currency ?? "GBP",
                    DisplayName = a.Name ?? "Bank Account",
                    Iban = a.Iban,
                    SortCode = a.SortCode,
                    AccountNumber = a.AccountNumber,
                    AvailableBalance = a.AvailableBalance,
                    BookedBalance = a.BookedBalance
                }).ToList() ?? new List<Models.BankAccount>();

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
            var paymentId = $"PAY-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            try
            {
                await _auditTrail.LogAsync("open_banking_payment_initiation", new
                {
                    request.ConsentId,
                    request.Amount,
                    request.Currency,
                    region
                });

                var settlementReference = $"OB_{region}_{DateTime.UtcNow:yyyyMMdd}_{paymentId[..8]}";

                var quantumRequest = new BarclaysWiseRoutingRequest
                {
                    Amount = request.Amount,
                    Currency = request.Currency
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

                var payment = await _dbContext.OpenBankingPayments
                    .FirstOrDefaultAsync(p => p.PaymentId == paymentId);

                if (payment == null)
                    throw new InvalidOperationException($"Payment {paymentId} not found in local records");

                return new PaymentStatus
                {
                    PaymentId = paymentId,
                    Status = payment.Status,
                    SettlementStatus = payment.SettlementStatus,
                    LastUpdated = payment.UpdatedAt ?? DateTime.UtcNow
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
                await _auditTrail.LogAsync("open_banking_consent_authorization", new
                {
                    request.ConsentId,
                    request.UserId,
                    region
                });

                var existingConsent = await _dbContext.BankConsents
                    .FirstOrDefaultAsync(c => c.ConsentId == request.ConsentId);

                if (existingConsent != null)
                {
                    _logger.LogInformation("Consent {ConsentId} already exists with status {Status}", request.ConsentId, existingConsent.Status);
                    return new ConsentAuthorizationResult
                    {
                        Status = existingConsent.Status.ToLowerInvariant(),
                        AuthorizationUrl = existingConsent.AuthorizationUrl,
                        ExpiresAt = existingConsent.ExpiresAt
                    };
                }

                var bankName = request.AdditionalData?.TryGetValue("bankName", out var bn) == true ? bn?.ToString() : null;
                var permissions = request.AdditionalData?.TryGetValue("permissions", out var perms) == true && perms is string[] p ? p : 
                    new[] { "ReadAccountsBasic", "ReadAccountsDetail", "ReadBalances", "ReadTransactionsBasic", "ReadTransactionsDetail" };

                var consent = new BankConsent
                {
                    Id = Guid.Empty,
                    UserId = request.UserId,
                    ConsentId = request.ConsentId,
                    Provider = _provider.ProviderName,
                    BankName = bankName,
                    Status = "Pending",
                    CreatedAt = DateTime.UtcNow,
                    UpdatedAt = DateTime.UtcNow
                };

                var authResult = await _provider.CreateConsentAsync(consent, permissions);

                consent.AuthorizationUrl = authResult.AuthorizationUrl;
                consent.ExpiresAt = authResult.ExpiresAt;
                consent.Status = authResult.Status;

                _dbContext.BankConsents.Add(consent);
                await _dbContext.SaveChangesAsync();

                _logger.LogInformation("Created consent {ConsentId} for user {UserId} with provider {Provider}", 
                    request.ConsentId, request.UserId, _provider.ProviderName);

                return authResult;
            }
            catch (InvalidOperationException ex) when (ex.Message.Contains("not configured"))
            {
                _logger.LogError(ex, "OpenBanking provider not configured");
                throw new InvalidOperationException($"OpenBanking provider ({_provider.ProviderName}) is not configured. Please configure provider credentials in Azure Key Vault.", ex);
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
                await _auditTrail.LogAsync("open_banking_transaction_history", new
                {
                    accountId,
                    consentId,
                    fromDate,
                    toDate
                });

                var consent = await _dbContext.BankConsents
                    .FirstOrDefaultAsync(c => c.ConsentId == consentId);

                if (consent == null || consent.Status != "Authorized" || string.IsNullOrEmpty(consent.AccessToken))
                {
                    _logger.LogWarning("Cannot fetch transactions - consent {ConsentId} not found or not authorized", consentId);
                    return new TransactionHistory
                    {
                        AccountId = accountId,
                        Transactions = new List<Transaction>(),
                        TotalCount = 0
                    };
                }

                var transactions = await _provider.FetchTransactionsAsync(consent.AccessToken, accountId, fromDate, toDate);

                return new TransactionHistory
                {
                    AccountId = accountId,
                    Transactions = transactions.ToList(),
                    TotalCount = transactions.Count()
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

                var consent = await _dbContext.BankConsents
                    .FirstOrDefaultAsync(c => c.ConsentId == consentId);

                if (consent == null || consent.Status != "Authorized" || string.IsNullOrEmpty(consent.AccessToken))
                {
                    _logger.LogWarning("Cannot fetch balance - consent {ConsentId} not found or not authorized", consentId);
                    throw new InvalidOperationException("Consent not found or not authorized"); // Production: operation guard
                }

                return await _provider.FetchBalanceAsync(consent.AccessToken, accountId);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting balance");
                throw;
            }
        }

        public async Task<BankConsent?> ExchangeCodeForTokenAsync(string code, string state)
        {
            try
            {
                var consent = await _dbContext.BankConsents
                    .FirstOrDefaultAsync(c => c.RedirectState == state);

                if (consent == null)
                {
                    _logger.LogWarning("Consent not found for state {State}", state);
                    return null;
                }

                var tokenResult = await _provider.ExchangeCodeForTokenAsync(code, state);

                if (!tokenResult.Success)
                {
                    _logger.LogError("Token exchange failed: {Error}", tokenResult.Error);
                    consent.Status = "Failed";
                    consent.UpdatedAt = DateTime.UtcNow;
                    await _dbContext.SaveChangesAsync();
                    return null;
                }

                consent.AccessToken = tokenResult.AccessToken;
                consent.RefreshToken = tokenResult.RefreshToken;
                consent.TokenExpiry = tokenResult.ExpiresAt;
                consent.Status = "Authorized";
                consent.UpdatedAt = DateTime.UtcNow;

                await _dbContext.SaveChangesAsync();

                _logger.LogInformation("Successfully exchanged code for token for consent {ConsentId}", consent.ConsentId);

                return consent;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error exchanging code for token");
                throw;
            }
        }

        public async Task<IEnumerable<BankConsent>> GetUserConsentsAsync(string userId)
        {
            try
            {
                return await _dbContext.BankConsents
                    .Where(c => c.UserId == userId)
                    .OrderByDescending(c => c.CreatedAt)
                    .ToListAsync();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting user consents for {UserId}", userId);
                throw;
            }
        }

        public async Task<bool> RevokeConsentAsync(string consentId)
        {
            try
            {
                var consent = await _dbContext.BankConsents
                    .FirstOrDefaultAsync(c => c.ConsentId == consentId);

                if (consent == null)
                {
                    return false;
                }

                if (!string.IsNullOrEmpty(consent.AccessToken))
                {
                    await _provider.RevokeConsentAsync(consent.AccessToken);
                }

                consent.Status = "Revoked";
                consent.UpdatedAt = DateTime.UtcNow;
                await _dbContext.SaveChangesAsync();

                _logger.LogInformation("Revoked consent {ConsentId}", consentId);

                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error revoking consent {ConsentId}", consentId);
                throw;
            }
        }
    }
}
