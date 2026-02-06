using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using global::Common.Fabric.Security;
using System.Text.Json;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// CoreLedger Accounts Controller - Provides account information retrieval
    /// with Universal LICK authentication for OpenBanking, Banking, and KCSA endpoints.
    
    /// </summary>
    [ApiController]
    [ApiExplorerSettings(GroupName = "coreledger")]
    public class CoreLedgerAccountsController : ControllerBase
    {
        private readonly ILickSigner _lickSigner;
        private readonly IConfiguration _configuration;
        private readonly ILogger<CoreLedgerAccountsController> _logger;

        public CoreLedgerAccountsController(
            ILickSigner lickSigner,
            IConfiguration configuration,
            ILogger<CoreLedgerAccountsController> logger)
        {
            _lickSigner = lickSigner;
            _configuration = configuration;
            _logger = logger;
        }

        /// <summary>
        /// Validates LICK authentication headers (x-lick-sig, x-lick-ts)
        /// </summary>
        private bool ValidateLickAuth(string? body = null)
        {
            var lickSig = Request.Headers["x-lick-sig"].FirstOrDefault();
            var lickTsStr = Request.Headers["x-lick-ts"].FirstOrDefault();

            if (string.IsNullOrEmpty(lickSig) || string.IsNullOrEmpty(lickTsStr))
            {
                _logger.LogWarning("LICK authentication headers missing");
                return false;
            }

            if (!long.TryParse(lickTsStr, out var lickTs))
            {
                _logger.LogWarning("Invalid LICK timestamp format");
                return false;
            }

            // Verify signature using the body (or empty string for GET requests)
            var requestBody = body ?? "";
            var isValid = _lickSigner.Verify(requestBody, lickTs, lickSig);

            if (!isValid)
            {
                _logger.LogWarning("LICK signature verification failed");
            }

            return isValid;
        }

        /// <summary>
        /// Get Kore Collective accounts from CoreLedger via OpenBanking API v1
        /// Route: GET /api/v1/open-banking/accounts
        /// Authentication: LICK (x-lick-sig, x-lick-ts headers)
        /// </summary>
        [HttpGet("api/v1/open-banking/accounts")]
        [AllowAnonymous]
        public IActionResult GetOpenBankingAccounts()
        {
            if (!ValidateLickAuth())
            {
                return Unauthorized(new
                {
                    error = "lick_auth_required",
                    message = "Valid LICK authentication headers (x-lick-sig, x-lick-ts) are required"
                });
            }

            _logger.LogInformation("OpenBanking accounts request authenticated via LICK");

            var accounts = GetKoreCollectiveAccounts();

            return Ok(new
            {
                status = "success",
                source = "CoreLedger",
                authentication = "LICK",
                timestamp = DateTime.UtcNow,
                accounts
            });
        }

        /// <summary>
        /// Get banking accounts from CoreLedger
        /// Route: GET /api/banking/accounts
        /// Authentication: LICK (x-lick-sig, x-lick-ts headers)
        /// </summary>
        [HttpGet("api/banking/accounts")]
        [AllowAnonymous]
        public IActionResult GetBankingAccounts()
        {
            if (!ValidateLickAuth())
            {
                return Unauthorized(new
                {
                    error = "lick_auth_required",
                    message = "Valid LICK authentication headers (x-lick-sig, x-lick-ts) are required"
                });
            }

            _logger.LogInformation("Banking accounts request authenticated via LICK");

            var accounts = GetKoreCollectiveAccounts();

            return Ok(new
            {
                status = "success",
                source = "CoreLedger",
                authentication = "LICK",
                timestamp = DateTime.UtcNow,
                accounts
            });
        }

        /// <summary>
        /// Get KCSA (Kore Collective South Africa) accounts from CoreLedger
        /// Route: GET /api/kcsa/accounts
        /// Authentication: LICK (x-lick-sig, x-lick-ts headers)
        /// </summary>
        [HttpGet("api/kcsa/accounts")]
        [AllowAnonymous]
        public IActionResult GetKcsaAccounts()
        {
            if (!ValidateLickAuth())
            {
                return Unauthorized(new
                {
                    error = "lick_auth_required",
                    message = "Valid LICK authentication headers (x-lick-sig, x-lick-ts) are required"
                });
            }

            _logger.LogInformation("KCSA accounts request authenticated via LICK");

            var accounts = GetKoreCollectiveAccounts();

            return Ok(new
            {
                status = "success",
                source = "CoreLedger",
                authentication = "LICK",
                timestamp = DateTime.UtcNow,
                accounts
            });
        }

        /// <summary>
        /// Get account by account number
        /// Route: GET /api/coreledger/accounts/{accountNumber}
        /// Authentication: LICK (x-lick-sig, x-lick-ts headers)
        /// </summary>
        [HttpGet("api/coreledger/accounts/{accountNumber}")]
        [AllowAnonymous]
        public IActionResult GetAccountByNumber(string accountNumber)
        {
            if (!ValidateLickAuth())
            {
                return Unauthorized(new
                {
                    error = "lick_auth_required",
                    message = "Valid LICK authentication headers (x-lick-sig, x-lick-ts) are required"
                });
            }

            _logger.LogInformation("CoreLedger account lookup for {AccountNumber} authenticated via LICK", accountNumber);

            var accounts = GetKoreCollectiveAccounts();
            var account = accounts.FirstOrDefault(a => a.AccountNumber == accountNumber);

            if (account == null)
            {
                return NotFound(new
                {
                    error = "account_not_found",
                    message = $"Account {accountNumber} not found in CoreLedger"
                });
            }

            return Ok(new
            {
                status = "success",
                source = "CoreLedger",
                authentication = "LICK",
                timestamp = DateTime.UtcNow,
                account
            });
        }

        /// <summary>
        /// List all properties of an account grouped by category
        /// Route: GET /api/coreledger/accounts/{accountNumber}/properties
        /// Authentication: LICK (x-lick-sig, x-lick-ts headers)
        /// </summary>
        [HttpGet("api/coreledger/accounts/{accountNumber}/properties")]
        [AllowAnonymous]
        public IActionResult ListAccountProperties(string accountNumber)
        {
            if (!ValidateLickAuth())
            {
                return Unauthorized(new
                {
                    error = "lick_auth_required",
                    message = "Valid LICK authentication headers (x-lick-sig, x-lick-ts) are required"
                });
            }

            _logger.LogInformation("CoreLedger account properties request for {AccountNumber} authenticated via LICK", accountNumber);

            var accounts = GetKoreCollectiveAccounts();
            var account = accounts.FirstOrDefault(a => a.AccountNumber == accountNumber);

            if (account == null)
            {
                return NotFound(new
                {
                    error = "account_not_found",
                    message = $"Account {accountNumber} not found in CoreLedger"
                });
            }

            var properties = BuildAccountProperties(account);

            return Ok(new
            {
                status = "success",
                source = "CoreLedger",
                authentication = "LICK",
                timestamp = DateTime.UtcNow,
                accountNumber = account.AccountNumber,
                accountId = account.AccountId,
                totalProperties = properties.Sum(c => c.Properties.Count),
                categories = properties
            });
        }

        private List<AccountPropertyCategory> BuildAccountProperties(CoreLedgerAccount account)
        {
            var categories = new List<AccountPropertyCategory>();

            var core = new AccountPropertyCategory { Category = "Core" };
            core.Properties.Add(new AccountProperty { Name = "AccountId", Value = account.AccountId });
            core.Properties.Add(new AccountProperty { Name = "AccountNumber", Value = account.AccountNumber });
            core.Properties.Add(new AccountProperty { Name = "AccountHolder", Value = account.AccountHolder });
            core.Properties.Add(new AccountProperty { Name = "AccountType", Value = account.AccountType });
            core.Properties.Add(new AccountProperty { Name = "Status", Value = account.Status });
            core.Properties.Add(new AccountProperty { Name = "Currency", Value = account.Currency });
            if (!string.IsNullOrEmpty(account.AccountTier))
                core.Properties.Add(new AccountProperty { Name = "AccountTier", Value = account.AccountTier });
            if (!string.IsNullOrEmpty(account.Registration))
                core.Properties.Add(new AccountProperty { Name = "Registration", Value = account.Registration });
            categories.Add(core);

            var banking = new AccountPropertyCategory { Category = "Banking" };
            banking.Properties.Add(new AccountProperty { Name = "Bank", Value = account.Bank });
            banking.Properties.Add(new AccountProperty { Name = "SwiftCode", Value = account.SwiftCode });
            if (!string.IsNullOrEmpty(account.RoutingNumber))
                banking.Properties.Add(new AccountProperty { Name = "RoutingNumber", Value = account.RoutingNumber });
            if (!string.IsNullOrEmpty(account.Iban))
                banking.Properties.Add(new AccountProperty { Name = "Iban", Value = account.Iban });
            if (!string.IsNullOrEmpty(account.LocalBankId))
                banking.Properties.Add(new AccountProperty { Name = "LocalBankId", Value = account.LocalBankId });
            categories.Add(banking);

            var compliance = new AccountPropertyCategory { Category = "Compliance" };
            if (!string.IsNullOrEmpty(account.Custodian))
                compliance.Properties.Add(new AccountProperty { Name = "Custodian", Value = account.Custodian });
            if (!string.IsNullOrEmpty(account.Ein))
                compliance.Properties.Add(new AccountProperty { Name = "Ein", Value = account.Ein });
            if (!string.IsNullOrEmpty(account.Jurisdiction))
                compliance.Properties.Add(new AccountProperty { Name = "Jurisdiction", Value = account.Jurisdiction });
            if (compliance.Properties.Count > 0)
                categories.Add(compliance);

            var relationship = new AccountPropertyCategory { Category = "RelationshipManagement" };
            if (!string.IsNullOrEmpty(account.RelationshipManager))
                relationship.Properties.Add(new AccountProperty { Name = "RelationshipManager", Value = account.RelationshipManager });
            if (!string.IsNullOrEmpty(account.RelationshipManagerPhone))
                relationship.Properties.Add(new AccountProperty { Name = "RelationshipManagerPhone", Value = account.RelationshipManagerPhone });
            if (!string.IsNullOrEmpty(account.InternetBankingUserId))
                relationship.Properties.Add(new AccountProperty { Name = "InternetBankingUserId", Value = account.InternetBankingUserId });
            if (relationship.Properties.Count > 0)
                categories.Add(relationship);

            if (account.Features != null && account.Features.Length > 0)
            {
                var features = new AccountPropertyCategory { Category = "Features" };
                foreach (var feature in account.Features)
                {
                    features.Properties.Add(new AccountProperty { Name = "Feature", Value = feature });
                }
                categories.Add(features);
            }

            return categories;
        }

        /// <summary>
        /// Get Kore Collective vault and treasury accounts from configuration/database
        /// This returns real account data from the vault/ledger system
        /// Account details are loaded from configuration to avoid hardcoding sensitive data
        /// </summary>
        private List<CoreLedgerAccount> GetKoreCollectiveAccounts()
        {
            var accounts = new List<CoreLedgerAccount>();
            
            // Load accounts from configuration section "CoreLedger:Accounts"
            var accountsSection = _configuration.GetSection("CoreLedger:Accounts");
            
            if (accountsSection.Exists())
            {
                var configuredAccounts = accountsSection.Get<List<CoreLedgerAccount>>();
                if (configuredAccounts != null && configuredAccounts.Count > 0)
                {
                    _logger.LogInformation("Loaded {Count} accounts from configuration", configuredAccounts.Count);
                    return configuredAccounts;
                }
            }
            
            // Fallback: Load from environment variables for each account type
            var vaultAccountNumber = Environment.GetEnvironmentVariable("KORE_VAULT_ACCOUNT_NUMBER");
            var treasuryAccountNumber = Environment.GetEnvironmentVariable("KORE_TREASURY_ACCOUNT_NUMBER");
            var personalTreasuryAccountNumber = Environment.GetEnvironmentVariable("KORE_PERSONAL_TREASURY_ACCOUNT_NUMBER");
            
            // Get common bank configuration from environment
            var defaultBank = Environment.GetEnvironmentVariable("KORE_DEFAULT_BANK") ?? "";
            var defaultSwift = Environment.GetEnvironmentVariable("KORE_DEFAULT_SWIFT") ?? "";
            
            if (!string.IsNullOrEmpty(vaultAccountNumber))
            {
                accounts.Add(new CoreLedgerAccount
                {
                    AccountId = $"vault-{vaultAccountNumber}",
                    AccountNumber = vaultAccountNumber,
                    LocalBankId = Environment.GetEnvironmentVariable("KORE_VAULT_LOCAL_BANK_ID") ?? "",
                    AccountHolder = Environment.GetEnvironmentVariable("KORE_VAULT_ACCOUNT_HOLDER") ?? "",
                    Registration = Environment.GetEnvironmentVariable("KORE_VAULT_REGISTRATION") ?? "",
                    AccountType = "SOVEREIGN_PERPETUAL_VAULT",
                    Bank = Environment.GetEnvironmentVariable("KORE_VAULT_BANK") ?? defaultBank,
                    SwiftCode = Environment.GetEnvironmentVariable("KORE_VAULT_SWIFT") ?? defaultSwift,
                    RoutingNumber = Environment.GetEnvironmentVariable("KORE_VAULT_ROUTING_NUMBER") ?? "",
                    Currency = Environment.GetEnvironmentVariable("KORE_VAULT_CURRENCY") ?? "USD",
                    Status = "ACTIVE",
                    Custodian = Environment.GetEnvironmentVariable("KORE_VAULT_CUSTODIAN") ?? "",
                    Features = new[]
                    {
                        "OMNIVERSAL_MILITARY_SOVEREIGN",
                        "PERPETUAL_ESCROW",
                        "SMART_CONTRACT_ULL",
                        "KORE_ROUTER_WORLD_EXPERT",
                        "KORE_ORACLE",
                        "KORE_ORCHESTRATOR",
                        "KORE_LEDGER_SETTLEMENT",
                        "SYMBOLIC_INTEGRATED",
                        "CROSS_INTEGRATED_ORCHESTRATED",
                        "GLOBAL_OMEGA777",
                        "OMEGA_ULTRA_PRIME_INFINITY"
                    }
                });
            }
            
            if (!string.IsNullOrEmpty(treasuryAccountNumber))
            {
                accounts.Add(new CoreLedgerAccount
                {
                    AccountId = $"treasury-corp-{treasuryAccountNumber}",
                    AccountNumber = treasuryAccountNumber,
                    Iban = Environment.GetEnvironmentVariable("KORE_TREASURY_IBAN") ?? "",
                    AccountHolder = Environment.GetEnvironmentVariable("KORE_TREASURY_ACCOUNT_HOLDER") ?? "",
                    Registration = Environment.GetEnvironmentVariable("KORE_TREASURY_REGISTRATION") ?? "",
                    AccountType = "CORPORATE_TREASURY",
                    AccountTier = "INSTITUTIONAL_PRIME",
                    Bank = Environment.GetEnvironmentVariable("KORE_TREASURY_BANK") ?? defaultBank,
                    SwiftCode = Environment.GetEnvironmentVariable("KORE_TREASURY_SWIFT") ?? defaultSwift,
                    RoutingNumber = Environment.GetEnvironmentVariable("KORE_TREASURY_ROUTING_NUMBER") ?? "",
                    Currency = Environment.GetEnvironmentVariable("KORE_TREASURY_CURRENCY") ?? "USD",
                    Status = "ACTIVE",
                    RelationshipManager = Environment.GetEnvironmentVariable("KORE_TREASURY_RM") ?? "",
                    RelationshipManagerPhone = Environment.GetEnvironmentVariable("KORE_TREASURY_RM_PHONE") ?? "",
                    InternetBankingUserId = Environment.GetEnvironmentVariable("KORE_TREASURY_BANKING_ID") ?? ""
                });
            }
            
            if (!string.IsNullOrEmpty(personalTreasuryAccountNumber))
            {
                accounts.Add(new CoreLedgerAccount
                {
                    AccountId = $"treasury-personal-{personalTreasuryAccountNumber}",
                    AccountNumber = personalTreasuryAccountNumber,
                    Iban = Environment.GetEnvironmentVariable("KORE_PERSONAL_TREASURY_IBAN") ?? "",
                    AccountHolder = Environment.GetEnvironmentVariable("KORE_PERSONAL_TREASURY_HOLDER") ?? "",
                    AccountType = "PERSONAL_TREASURY",
                    AccountTier = Environment.GetEnvironmentVariable("KORE_PERSONAL_TREASURY_TIER") ?? "",
                    Bank = Environment.GetEnvironmentVariable("KORE_PERSONAL_TREASURY_BANK") ?? defaultBank,
                    SwiftCode = Environment.GetEnvironmentVariable("KORE_PERSONAL_TREASURY_SWIFT") ?? defaultSwift,
                    RoutingNumber = Environment.GetEnvironmentVariable("KORE_PERSONAL_TREASURY_ROUTING") ?? "",
                    Currency = Environment.GetEnvironmentVariable("KORE_PERSONAL_TREASURY_CURRENCY") ?? "USD",
                    Status = "ACTIVE",
                    RelationshipManager = Environment.GetEnvironmentVariable("KORE_PERSONAL_TREASURY_RM") ?? "",
                    RelationshipManagerPhone = Environment.GetEnvironmentVariable("KORE_PERSONAL_TREASURY_RM_PHONE") ?? "",
                    InternetBankingUserId = Environment.GetEnvironmentVariable("KORE_PERSONAL_TREASURY_BANKING_ID") ?? ""
                });
            }
            
            if (accounts.Count == 0)
            {
                _logger.LogWarning("No CoreLedger accounts configured. Set CoreLedger:Accounts in appsettings or KORE_*_ACCOUNT_NUMBER environment variables.");
            }
            
            return accounts;
        }
    }

    /// <summary>
    /// CoreLedger Account model - represents a real account from the ledger system
    /// </summary>
    public class CoreLedgerAccount
    {
        public string AccountId { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string? LocalBankId { get; set; }
        public string? Iban { get; set; }
        public string AccountHolder { get; set; } = string.Empty;
        public string? Registration { get; set; }
        public string AccountType { get; set; } = string.Empty;
        public string? AccountTier { get; set; }
        public string Bank { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string? RoutingNumber { get; set; }
        public string Currency { get; set; } = "USD";
        public string Status { get; set; } = "ACTIVE";
        public string? Custodian { get; set; }
        public string? Ein { get; set; }
        public string? Jurisdiction { get; set; }
        public string? RelationshipManager { get; set; }
        public string? RelationshipManagerPhone { get; set; }
        public string? InternetBankingUserId { get; set; }
        public string[]? Features { get; set; }
    }

    public class AccountPropertyCategory
    {
        public string Category { get; set; } = string.Empty;
        public List<AccountProperty> Properties { get; set; } = new();
    }

    public class AccountProperty
    {
        public string Name { get; set; } = string.Empty;
        public string Value { get; set; } = string.Empty;
    }
}
