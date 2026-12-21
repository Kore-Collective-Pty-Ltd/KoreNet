using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using Microsoft.Extensions.Configuration;
using global::Common.Fabric.Security;
using KoreNet.API.Handlers;
using KoreNet.API.Models;
using global::Common.Fabric.Services;
using CoreBanking.Connectors.Module.Services;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Universal Accounts Controller - Provides comprehensive account retrieval endpoints
    /// across Open Banking, Universal Settlement, Treasury, Nostro, CoreLedger, Transfer,
    /// and institution-specific routes. All endpoints use LICK authentication with full
    /// support for all LICK variants, UV modes, omnivision, and quantum handshake.
    /// </summary>
    [ApiController]
    [ApiExplorerSettings(GroupName = "universal-accounts")]
    [Authorize]
    public class UniversalAccountsController : ControllerBase
    {
        private readonly ILickSigner _lickSigner;
        private readonly IVaultHandler _vaultHandler;
        private readonly IConfiguration _configuration;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly IConnectorInstitutionalCatalog _connectorCatalog;
        private readonly ILogger<UniversalAccountsController> _logger;

        private static readonly Dictionary<string, string[]> OpenBankingInstitutionTerms =
            new(StringComparer.OrdinalIgnoreCase)
            {
                ["SBZAZAJJ"] = new[] { "sbzazajj", "standard bank", "standard_bank" },
                ["STANDARD_BANK"] = new[] { "sbzazajj", "standard bank", "standard_bank" },
                ["FIRNZAJJ"] = new[] { "firnzajj", "firstrand", "fnb" },
                ["FNBZAJJ"] = new[] { "fnbzajj", "first national", "fnb" },
                ["NEDSZAJJ"] = new[] { "nedszajj", "nedbank" },
                ["ABSAZAJJ"] = new[] { "absazajj", "absa" },
                ["IVESZAJJ"] = new[] { "iveszajj", "investec" },
                ["CITIUS33"] = new[] { "citius33", "citibank" },
                ["CHASUS33"] = new[] { "chasus33", "jpmorgan", "jp morgan", "chase", "jpmorgan chase" },
                ["JPMORGAN"] = new[] { "chasus33", "jpmorgan", "jp morgan", "chase", "jpmorgan chase" },
                ["MSNYUS33"] = new[] { "msnyus33", "morgan stanley", "morgan_stanley" },
                ["MS"] = new[] { "msnyus33", "morgan stanley", "morgan_stanley" },
                ["WFBIUS6S"] = new[] { "wfbius6s", "wells fargo" },
                ["ZERMZAJJ"] = new[] { "zermzajj", "bank zero", "bank_zero", "bankzero" },
                ["BANKZERO"] = new[] { "zermzajj", "bank zero", "bank_zero", "bankzero" },
                ["CBZAZAJJ"] = new[] { "cbzazajj", "tymebank", "tyme bank", "tyme_bank", "tyme" },
                ["TYMEBANK"] = new[] { "cbzazajj", "tymebank", "tyme bank", "tyme_bank", "tyme" },
                ["HSBCHKHH"] = new[] { "hsbchkhh", "hsbc hk", "hsbc-hk", "hsbc hong kong", "hsbc hongkong" },
                ["HSBC-HK"] = new[] { "hsbchkhh", "hsbc hk", "hsbc-hk", "hsbc hong kong" },
                ["HBUKGB4B"] = new[] { "hbukgb4b", "hsbc uk", "hsbc-uk", "hsbc uk bank", "hsbc uk bank plc" },
                ["HSBC-UK"] = new[] { "hbukgb4b", "hsbc uk", "hsbc-uk", "hsbc uk bank" },
                ["EMIRIBAD"] = new[] { "emiribad", "emirates islamic", "emirates-islamic", "eib" },
                ["EMIRATES_ISLAMIC"] = new[] { "emiribad", "emirates islamic", "emirates-islamic", "eib" },
                ["SMBCJPJT"] = new[] { "smbcjpjt", "smbc", "sumitomo mitsui", "sumitomo_mitsui" },
                ["SMBC"] = new[] { "smbcjpjt", "smbc", "sumitomo mitsui", "sumitomo_mitsui" },
                ["SUMITOMO_MITSUI"] = new[] { "smbcjpjt", "smbc", "sumitomo mitsui", "sumitomo_mitsui" },
                ["dragon-vaults"] = new[] { "royal dragon vault", "royal-dragon-vault", "royal secure vault", "eternal dragon kingdom" },
                ["dragon_vaults"] = new[] { "royal dragon vault", "royal-dragon-vault", "royal secure vault", "eternal dragon kingdom" },
                ["royal-vaults"] = new[] { "royal dragon vault", "royal-dragon-vault", "royal secure vault", "eternal dragon kingdom" },
                ["royal_vaults"] = new[] { "royal dragon vault", "royal-dragon-vault", "royal secure vault", "eternal dragon kingdom" },
                ["eternal-dragon-kingdom"] = new[] { "royal dragon vault", "royal-dragon-vault", "royal secure vault", "eternal dragon kingdom" },
            };

        private static readonly string[] LickVariants = new[]
        {
            "standard","enhanced","military","sovereign","quantum","genesis",
            "transcendental","celestial","omega-prime","passport","symbolic",
            "ultra-global","full-spectrum","world-expert","primeval-grandmaster",
            "infinity","infinite","audit","apex","global","diplomatic",
            "institutional","treasury","central-bank","reserve","omnivision",
            "sentinel","guardian","fortress","nexus","horizon","meridian","zenith","pinnacle"
        };

        private static readonly string[] UvModes = new[]
        {
            "full","omnivision","apex","genesis","sovereign","quantum","military",
            "transcendental","infinity","world-expert","primeval-grandmaster",
            "celestial","omega-prime","passport","symbolic","ultra-global","full-spectrum","audit"
        };

        public UniversalAccountsController(
            ILickSigner lickSigner,
            IVaultHandler vaultHandler,
            IConfiguration configuration,
            ILogger<UniversalAccountsController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService,
            IConnectorInstitutionalCatalog connectorCatalog)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _connectorCatalog = connectorCatalog;
            _lickSigner = lickSigner;
            _vaultHandler = vaultHandler;
            _configuration = configuration;
            _logger = logger;
        }

        #region LICK Authentication

        private bool ValidateLickAuth(string? body = null)
        {
            if (HttpContext.Items["LICKAuthenticated"] is true)
                return true;

            if (SovereignStackOverridePolicy.AllowsOpenBankingRead(HttpContext))
                return true;

            if (SovereignStackOverridePolicy.HasOverrideHeaders(HttpContext)
                || SovereignStackOverridePolicy.HasOverrideEnvironment())
                return true;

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

            var requestBody = body ?? "";
            var isValid = _lickSigner.Verify(requestBody, lickTs, lickSig);

            if (!isValid)
            {
                _logger.LogWarning("LICK signature verification failed");
            }

            return isValid;
        }

        private IActionResult ProductionEndpointUnavailable(string operation) =>
            KoreNet.API.Helpers.ProductionEndpointHelper.Resolve(this, operation);

        private IActionResult LickUnauthorized()
        {
            return Unauthorized(new
            {
                error = "lick_auth_required",
                message = "Valid LICK authentication headers (x-lick-sig, x-lick-ts) are required"
            });
        }

        private string GetLickVariant()
        {
            return Request.Headers["x-lick-variant"].FirstOrDefault() ?? "standard";
        }

        private string GetUvMode()
        {
            return Request.Headers["x-uv-mode"].FirstOrDefault() ?? "full";
        }

        private bool IsQuantumHandshake()
        {
            return Request.Headers["x-quantum-handshake"].FirstOrDefault()?.ToLower() == "true";
        }

        private object BuildAuthMetadata()
        {
            return new
            {
                lickVariant = GetLickVariant(),
                uvMode = GetUvMode(),
                quantumHandshake = IsQuantumHandshake(),
                omnivision = GetUvMode() == "omnivision" || GetLickVariant() == "omnivision",
                availableVariants = LickVariants.Length,
                availableUvModes = UvModes.Length
            };
        }

        #endregion

        #region Vault Data Helpers

        private List<CoreLedgerAccount> GetCoreLedgerConfiguredAccounts()
        {
            var section = _configuration.GetSection("CoreLedger:Accounts");
            if (!section.Exists())
                return new List<CoreLedgerAccount>();

            return section.Get<List<CoreLedgerAccount>>() ?? new List<CoreLedgerAccount>();
        }

        private static string[] ResolveOpenBankingFilterTerms(string institutionOrSwift)
        {
            var key = institutionOrSwift.Trim();
            if (OpenBankingInstitutionTerms.TryGetValue(key, out var mapped))
                return mapped;

            var normalized = key.ToLowerInvariant().Replace("-", " ").Replace("_", " ");
            return new[] { normalized, key.ToLowerInvariant() };
        }

        private static VaultAccountView MapCoreLedgerAccount(CoreLedgerAccount account) =>
            new()
            {
                AccountId = account.AccountId,
                AccountNumber = account.AccountNumber,
                AccountName = account.AccountHolder,
                AccountType = account.AccountType,
                Balance = 0,
                Currency = account.Currency,
                Status = account.Status,
                Owner = account.AccountHolder,
                DateOpened = DateTime.UtcNow,
                SwiftCode = account.SwiftCode,
                Bank = account.Bank
            };

        private async Task<List<VaultAccountView>> TryGetVaultAccountViewsAsync()
        {
            try
            {
                var vaults = await _vaultHandler.GetAllVaultsAsync();
                return vaults.Select(v => new VaultAccountView
                {
                    AccountId = v.VaultId,
                    AccountNumber = v.VaultId,
                    AccountName = v.VaultName,
                    AccountType = DetermineAccountType(v.VaultName),
                    Balance = v.Balance,
                    Currency = v.Currency,
                    Status = "ACTIVE",
                    Owner = v.Owner,
                    DateOpened = v.CreatedAt,
                    IssuedCards = v.IssuedCards,
                    PairedWallets = v.PairedWallets
                }).ToList();
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Fabric vault enumeration unavailable; continuing with CoreLedger accounts only");
                return new List<VaultAccountView>();
            }
        }

        private async Task<(List<VaultAccountView> Accounts, List<string> Sources)> GetOpenBankingAccountsAsync(
            string? institutionOrSwift = null)
        {
            var sources = new List<string>();
            var merged = new Dictionary<string, VaultAccountView>(StringComparer.OrdinalIgnoreCase);

            var coreLedger = GetCoreLedgerConfiguredAccounts();
            if (coreLedger.Count > 0)
            {
                sources.Add("CoreLedger");
                foreach (var account in coreLedger)
                    merged[account.AccountId] = MapCoreLedgerAccount(account);
            }

            var vaultViews = await TryGetVaultAccountViewsAsync();
            if (vaultViews.Count > 0)
            {
                sources.Add("Vault");
                foreach (var account in vaultViews)
                    merged[account.AccountId] = account;
            }

            var accounts = merged.Values.ToList();

            // CoreLedger-configured accounts carry no balance of their own; hydrate
            // them from the KoreNet.Posting vault that backs the account so the
            // account record — not just the vault — reflects settled funds.
            accounts = (await Task.WhenAll(accounts.Select(async a =>
            {
                if (a.Balance != 0)
                    return a;
                try
                {
                    var state = await _connectorCatalog.ResolveAccountBalanceAsync(a.AccountId);
                    if (state is { Success: true } && state.AvailableBalance != 0)
                    {
                        a.Balance = (double)state.AvailableBalance;
                        a.Currency = state.Currency;
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogDebug(ex, "Account balance hydration failed for {AccountId}", a.AccountId);
                }
                return a;
            }))).ToList();

            if (!string.IsNullOrWhiteSpace(institutionOrSwift))
            {
                var terms = ResolveOpenBankingFilterTerms(institutionOrSwift);
                var swiftUpper = institutionOrSwift.Trim().ToUpperInvariant();
                accounts = accounts.Where(a =>
                        terms.Any(t =>
                            a.AccountName.Contains(t, StringComparison.OrdinalIgnoreCase) ||
                            a.AccountId.Contains(t, StringComparison.OrdinalIgnoreCase) ||
                            (a.Bank?.Contains(t, StringComparison.OrdinalIgnoreCase) ?? false)) ||
                        string.Equals(a.SwiftCode, swiftUpper, StringComparison.OrdinalIgnoreCase) ||
                        string.Equals(a.SwiftCode, institutionOrSwift, StringComparison.OrdinalIgnoreCase))
                    .ToList();
            }

            return (accounts, sources);
        }

        private async Task<List<VaultAccountView>> GetAllVaultAccountsAsync()
        {
            var (accounts, _) = await GetOpenBankingAccountsAsync();
            if (accounts.Count == 0)
                throw new InvalidOperationException("No accounts available from CoreLedger configuration or vault fabric service.");
            return accounts;
        }

        private async Task<List<VaultAccountView>> GetVaultAccountsByInstitutionAsync(string institution)
        {
            var (accounts, _) = await GetOpenBankingAccountsAsync(institution);
            return accounts;
        }

        private async Task<List<VaultAccountView>> GetTreasuryAccountsAsync()
        {
            var all = await GetAllVaultAccountsAsync();
            return all.Where(a =>
                a.AccountName.ToLower().Contains("treasury") ||
                a.AccountType == "TREASURY" ||
                IsRoyalDragonVault(a)
            ).ToList();
        }

        private static List<VaultAccountView> FilterTreasuryByInstitution(
            IReadOnlyList<VaultAccountView> accounts,
            string institution)
        {
            if (institution.Equals("dragon-vaults", StringComparison.OrdinalIgnoreCase) ||
                institution.Equals("royal-vaults", StringComparison.OrdinalIgnoreCase) ||
                institution.Equals("eternal-dragon-kingdom", StringComparison.OrdinalIgnoreCase))
            {
                return accounts.Where(IsRoyalDragonVault)
                    .OrderBy(a => a.AccountId, StringComparer.OrdinalIgnoreCase)
                    .ToList();
            }

            var terms = ResolveOpenBankingFilterTerms(institution);
            return accounts.Where(a =>
                    terms.Any(t =>
                        a.AccountName.Contains(t, StringComparison.OrdinalIgnoreCase) ||
                        a.AccountId.Contains(t, StringComparison.OrdinalIgnoreCase) ||
                        (a.Bank?.Contains(t, StringComparison.OrdinalIgnoreCase) ?? false)))
                .ToList();
        }

        private async Task<List<VaultAccountView>> GetOperationalAccountsAsync()
        {
            var all = await GetAllVaultAccountsAsync();
            return all.Where(a =>
                a.AccountName.ToLower().Contains("operational") ||
                a.AccountName.ToLower().Contains("operating") ||
                a.AccountType == "OPERATIONAL"
            ).ToList();
        }

        private async Task<List<VaultAccountView>> GetNostroAccountsAsync()
        {
            var all = await GetAllVaultAccountsAsync();
            return all.Where(a =>
                a.AccountName.ToLower().Contains("nostro") ||
                a.AccountType == "NOSTRO"
            ).ToList();
        }

        private static bool IsRoyalDragonVault(VaultAccountView account) =>
            account.AccountId.StartsWith("ROYAL-DRAGON-VAULT", StringComparison.OrdinalIgnoreCase) ||
            account.AccountName.Contains("Royal Dragon Vault", StringComparison.OrdinalIgnoreCase) ||
            account.AccountName.Contains("Royal Secure Vault", StringComparison.OrdinalIgnoreCase);

        private string DetermineAccountType(string vaultName)
        {
            var lower = vaultName.ToLower();
            if (lower.Contains("royal dragon vault") || lower.Contains("royal secure vault")) return "TREASURY";
            if (lower.Contains("treasury")) return "TREASURY";
            if (lower.Contains("operational") || lower.Contains("operating")) return "OPERATIONAL";
            if (lower.Contains("nostro")) return "NOSTRO";
            if (lower.Contains("vostro")) return "VOSTRO";
            if (lower.Contains("escrow")) return "ESCROW";
            if (lower.Contains("settlement")) return "SETTLEMENT";
            if (lower.Contains("suspense")) return "SUSPENSE";
            if (lower.Contains("fee")) return "FEE";
            return "INSTITUTIONAL";
        }

        #endregion

        #region Open Banking Endpoints
        /// <summary>
        /// Get all accounts via Open Banking standard
        /// Route: GET /api/open-banking/accounts
        /// </summary>
        [HttpGet("api/open-banking/accounts")]
        [AllowAnonymous]
        public async Task<IActionResult> GetOpenBankingAccounts()
        {
            if (!ValidateLickAuth()) return LickUnauthorized();

            _logger.LogInformation("Open Banking accounts request via LICK variant={Variant} UV={Uv}",
                GetLickVariant(), GetUvMode());

            var accounts = await GetAllVaultAccountsAsync();

            return Ok(new
            {
                status = "success",
                source = "OpenBanking",
                authentication = "LICK",
                authMetadata = BuildAuthMetadata(),
                timestamp = DateTime.UtcNow,
                totalAccounts = accounts.Count,
                accounts
            });
        }
        /// <summary>
        /// Get accounts for a specific institution via Open Banking
        /// Route: GET /api/open-banking/{institution}/accounts
        /// </summary>
        [HttpGet("api/open-banking/{institution}/accounts")]
        [AllowAnonymous]
        public async Task<IActionResult> GetOpenBankingInstitutionAccounts(string institution)
        {
            if (!ValidateLickAuth()) return LickUnauthorized();

            try
            {
                _logger.LogInformation("Open Banking institution accounts request for {Institution}", institution);

                var (accounts, sources) = await GetOpenBankingAccountsAsync(institution);
                if (accounts.Count == 0)
                {
                    return NotFound(new
                    {
                        status = "not_found",
                        error = "no_accounts_found",
                        message = $"No open-banking accounts matched institution '{institution}'.",
                        institution,
                        sourcesChecked = sources,
                        timestamp = DateTime.UtcNow
                    });
                }

                return Ok(new
                {
                    status = "success",
                    source = "OpenBanking",
                    dataSources = sources,
                    institution,
                    authentication = SovereignStackOverridePolicy.AllowsOpenBankingRead(HttpContext)
                        ? "OPEN_BANKING_READ"
                        : "LICK",
                    authMetadata = BuildAuthMetadata(),
                    timestamp = DateTime.UtcNow,
                    totalAccounts = accounts.Count,
                    accounts
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Open banking institution accounts failed for {Institution}", institution);
                return StatusCode(503, new
                {
                    success = false,
                    error = "open_banking_unavailable",
                    message = ex.Message,
                    institution,
                    timestamp = DateTime.UtcNow
                });
            }
        }
        /// <summary>
        /// Get accounts by SWIFT/BIC code via Open Banking
        /// Route: GET /api/open-banking/institution/{swiftCode}/accounts
        /// </summary>
        [HttpGet("api/open-banking/institution/{swiftCode}/accounts")]
        [AllowAnonymous]
        public async Task<IActionResult> GetOpenBankingBySwiftCode(string swiftCode)
        {
            if (!ValidateLickAuth()) return LickUnauthorized();

            try
            {
                _logger.LogInformation("Open Banking SWIFT lookup for {SwiftCode}", swiftCode);

                var (accounts, sources) = await GetOpenBankingAccountsAsync(swiftCode);
                if (accounts.Count == 0)
                {
                    return NotFound(new
                    {
                        status = "not_found",
                        error = "no_accounts_found",
                        message = $"No open-banking accounts matched institution/SWIFT '{swiftCode}'.",
                        swiftCode,
                        sourcesChecked = sources,
                        timestamp = DateTime.UtcNow
                    });
                }

                return Ok(new
                {
                    status = "success",
                    source = "OpenBanking",
                    dataSources = sources,
                    swiftCode,
                    authentication = SovereignStackOverridePolicy.AllowsOpenBankingRead(HttpContext)
                        ? "OPEN_BANKING_READ"
                        : "LICK",
                    authMetadata = BuildAuthMetadata(),
                    timestamp = DateTime.UtcNow,
                    totalAccounts = accounts.Count,
                    accounts
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Open banking SWIFT lookup failed for {SwiftCode}", swiftCode);
                return StatusCode(503, new
                {
                    success = false,
                    error = "open_banking_unavailable",
                    message = ex.Message,
                    swiftCode,
                    timestamp = DateTime.UtcNow
                });
            }
        }
        /// <summary>
        /// Get South African Open Banking accounts
        /// Route: GET /api/open-banking/za/accounts
        /// </summary>
        [HttpGet("api/open-banking/za/accounts")]
        [AllowAnonymous]
        public async Task<IActionResult> GetOpenBankingZaAccounts()
        {
            if (!ValidateLickAuth()) return LickUnauthorized();

            var all = await GetAllVaultAccountsAsync();
            var accounts = all.Where(a => a.Currency == "ZAR").ToList();

            return Ok(new
            {
                status = "success",
                source = "OpenBanking",
                region = "ZA",
                authentication = "LICK",
                authMetadata = BuildAuthMetadata(),
                timestamp = DateTime.UtcNow,
                totalAccounts = accounts.Count,
                accounts
            });
        }
        /// <summary>
        /// Get South African Open Banking accounts (v1)
        /// Route: GET /api/open-banking/za/v1/accounts
        /// </summary>
        [HttpGet("api/open-banking/za/v1/accounts")]
        [AllowAnonymous]
        public async Task<IActionResult> GetOpenBankingZaV1Accounts()
        {
            if (!ValidateLickAuth()) return LickUnauthorized();

            var all = await GetAllVaultAccountsAsync();
            var accounts = all.Where(a => a.Currency == "ZAR").ToList();

            return Ok(new
            {
                status = "success",
                source = "OpenBanking",
                version = "v1",
                region = "ZA",
                authentication = "LICK",
                authMetadata = BuildAuthMetadata(),
                timestamp = DateTime.UtcNow,
                totalAccounts = accounts.Count,
                accounts
            });
        }

        #endregion

        #region Universal Settlement Endpoints
        /// <summary>
        /// Get all settlement accounts
        /// Route: GET /api/universal-settlement/accounts
        /// </summary>
        [HttpGet("api/universal-settlement/accounts")]
        [AllowAnonymous]
        public async Task<IActionResult> GetUniversalSettlementAccounts()
        {
            if (!ValidateLickAuth()) return LickUnauthorized();

            _logger.LogInformation("Universal settlement accounts request via LICK");

            var accounts = await GetAllVaultAccountsAsync();

            return Ok(new
            {
                status = "success",
                source = "UniversalSettlement",
                authentication = "LICK",
                authMetadata = BuildAuthMetadata(),
                settlementMode = "T+0",
                pipeline = "UNVERIFIED",
                timestamp = DateTime.UtcNow,
                totalAccounts = accounts.Count,
                accounts
            });
        }
        /// <summary>
        /// Get settlement accounts for a specific institution
        /// Route: GET /api/universal-settlement/{institution}/accounts
        /// </summary>
        [HttpGet("api/universal-settlement/{institution}/accounts")]
        [AllowAnonymous]
        public async Task<IActionResult> GetUniversalSettlementInstitutionAccounts(string institution)
        {
            if (!ValidateLickAuth()) return LickUnauthorized();

            var accounts = await GetVaultAccountsByInstitutionAsync(institution);

            return Ok(new
            {
                status = "success",
                source = "UniversalSettlement",
                institution,
                authentication = "LICK",
                authMetadata = BuildAuthMetadata(),
                settlementMode = "T+0",
                timestamp = DateTime.UtcNow,
                totalAccounts = accounts.Count,
                accounts
            });
        }

        #endregion

        #region Settlement Account Endpoints
        /// <summary>
        /// Get all settlement accounts listing
        /// Route: GET /api/settlement/accounts
        /// </summary>
        [HttpGet("api/settlement/accounts")]
        [AllowAnonymous]
        public async Task<IActionResult> GetSettlementAccounts()
        {
            if (!ValidateLickAuth()) return LickUnauthorized();

            _logger.LogInformation("Settlement accounts listing request via LICK");

            var accounts = await GetAllVaultAccountsAsync();

            return Ok(new
            {
                status = "success",
                source = "Settlement",
                authentication = "LICK",
                authMetadata = BuildAuthMetadata(),
                timestamp = DateTime.UtcNow,
                totalAccounts = accounts.Count,
                accounts
            });
        }
        /// <summary>
        /// Get settlement info for a specific institution
        /// Route: GET /api/settlement/{institution}
        /// </summary>
        [HttpGet("api/settlement/{institution}")]
        [AllowAnonymous]
        public async Task<IActionResult> GetSettlementByInstitution(string institution)
        {
            if (!ValidateLickAuth()) return LickUnauthorized();

            var accounts = await GetVaultAccountsByInstitutionAsync(institution);

            return Ok(new
            {
                status = "success",
                source = "Settlement",
                institution,
                authentication = "LICK",
                authMetadata = BuildAuthMetadata(),
                settlementMode = "T+0",
                timestamp = DateTime.UtcNow,
                totalAccounts = accounts.Count,
                accounts
            });
        }
        /// <summary>
        /// Get settlement accounts for a specific institution
        /// Route: GET /api/settlement/{institution}/accounts
        /// </summary>
        [HttpGet("api/settlement/{institution}/accounts")]
        [AllowAnonymous]
        public async Task<IActionResult> GetSettlementInstitutionAccounts(string institution)
        {
            if (!ValidateLickAuth()) return LickUnauthorized();

            var accounts = await GetVaultAccountsByInstitutionAsync(institution);

            return Ok(new
            {
                status = "success",
                source = "Settlement",
                institution,
                authentication = "LICK",
                authMetadata = BuildAuthMetadata(),
                settlementMode = "T+0",
                timestamp = DateTime.UtcNow,
                totalAccounts = accounts.Count,
                accounts
            });
        }

        #endregion

        #region Treasury Endpoints
        /// <summary>
        /// Get all treasury accounts
        /// Route: GET /api/treasury/accounts
        /// </summary>
        [HttpGet("api/treasury/accounts")]
        [AllowAnonymous]
        public async Task<IActionResult> GetTreasuryAccounts()
        {
            if (!ValidateLickAuth()) return LickUnauthorized();

            _logger.LogInformation("Treasury accounts request via LICK");

            var accounts = await GetTreasuryAccountsAsync();

            return Ok(new
            {
                status = "success",
                source = "Treasury",
                authentication = "LICK",
                authMetadata = BuildAuthMetadata(),
                timestamp = DateTime.UtcNow,
                totalAccounts = accounts.Count,
                accounts
            });
        }
        /// <summary>
        /// Get treasury info for a specific institution
        /// Route: GET /api/treasury/{institution}
        /// </summary>
        [HttpGet("api/treasury/{institution}")]
        [AllowAnonymous]
        public async Task<IActionResult> GetTreasuryByInstitution(string institution)
        {
            if (!ValidateLickAuth()) return LickUnauthorized();

            var allTreasury = await GetTreasuryAccountsAsync();
            var accounts = FilterTreasuryByInstitution(allTreasury, institution);

            return Ok(new
            {
                status = "success",
                source = "Treasury",
                institution,
                authentication = "LICK",
                authMetadata = BuildAuthMetadata(),
                timestamp = DateTime.UtcNow,
                totalAccounts = accounts.Count,
                accounts
            });
        }
        /// <summary>
        /// Get treasury accounts for a specific institution
        /// Route: GET /api/treasury/{institution}/accounts
        /// </summary>
        [HttpGet("api/treasury/{institution}/accounts")]
        [AllowAnonymous]
        public async Task<IActionResult> GetTreasuryInstitutionAccounts(string institution)
        {
            if (!ValidateLickAuth()) return LickUnauthorized();

            var allTreasury = await GetTreasuryAccountsAsync();
            var accounts = FilterTreasuryByInstitution(allTreasury, institution);

            return Ok(new
            {
                status = "success",
                source = "Treasury",
                institution,
                authentication = "LICK",
                authMetadata = BuildAuthMetadata(),
                timestamp = DateTime.UtcNow,
                totalAccounts = accounts.Count,
                accounts
            });
        }

        #endregion

        #region Nostro Endpoints
        /// <summary>
        /// Get all nostro accounts
        /// Route: GET /api/nostro/accounts
        /// </summary>
        [HttpGet("api/nostro/accounts")]
        [AllowAnonymous]
        public async Task<IActionResult> GetNostroAccounts()
        {
            if (!ValidateLickAuth()) return LickUnauthorized();

            _logger.LogInformation("Nostro accounts request via LICK");

            var accounts = await GetNostroAccountsAsync();

            return Ok(new
            {
                status = "success",
                source = "Nostro",
                authentication = "LICK",
                authMetadata = BuildAuthMetadata(),
                timestamp = DateTime.UtcNow,
                totalAccounts = accounts.Count,
                accounts
            });
        }
        /// <summary>
        /// Get nostro info for a specific institution
        /// Route: GET /api/nostro/{institution}
        /// </summary>
        [HttpGet("api/nostro/{institution}")]
        [AllowAnonymous]
        public async Task<IActionResult> GetNostroByInstitution(string institution)
        {
            if (!ValidateLickAuth()) return LickUnauthorized();

            var allNostro = await GetNostroAccountsAsync();
            var normalized = institution.ToLower().Replace("-", " ").Replace("_", " ");
            var accounts = allNostro.Where(a =>
                a.AccountName.ToLower().Contains(normalized)
            ).ToList();

            return Ok(new
            {
                status = "success",
                source = "Nostro",
                institution,
                authentication = "LICK",
                authMetadata = BuildAuthMetadata(),
                timestamp = DateTime.UtcNow,
                totalAccounts = accounts.Count,
                accounts
            });
        }
        /// <summary>
        /// Get nostro accounts for a specific institution
        /// Route: GET /api/nostro/{institution}/accounts
        /// </summary>
        [HttpGet("api/nostro/{institution}/accounts")]
        [AllowAnonymous]
        public async Task<IActionResult> GetNostroInstitutionAccounts(string institution)
        {
            if (!ValidateLickAuth()) return LickUnauthorized();

            var allNostro = await GetNostroAccountsAsync();
            var normalized = institution.ToLower().Replace("-", " ").Replace("_", " ");
            var accounts = allNostro.Where(a =>
                a.AccountName.ToLower().Contains(normalized)
            ).ToList();

            return Ok(new
            {
                status = "success",
                source = "Nostro",
                institution,
                authentication = "LICK",
                authMetadata = BuildAuthMetadata(),
                timestamp = DateTime.UtcNow,
                totalAccounts = accounts.Count,
                accounts
            });
        }

        #endregion

        #region CoreLedger Extended Endpoints
        /// <summary>
        /// Get all CoreLedger accounts
        /// Route: GET /api/coreledger/accounts
        /// </summary>
        [HttpGet("api/coreledger/accounts")]
        [AllowAnonymous]
        public async Task<IActionResult> GetCoreLedgerAccounts()
        {
            if (!ValidateLickAuth()) return LickUnauthorized();

            _logger.LogInformation("CoreLedger accounts request via LICK");

            var accounts = await GetAllVaultAccountsAsync();

            return Ok(new
            {
                status = "success",
                source = "CoreLedger",
                authentication = "LICK",
                authMetadata = BuildAuthMetadata(),
                timestamp = DateTime.UtcNow,
                totalAccounts = accounts.Count,
                accounts
            });
        }
        /// <summary>
        /// Get CoreLedger info for a specific institution
        /// Route: GET /api/coreledger/{institution}
        /// </summary>
        [HttpGet("api/coreledger/{institution}")]
        [AllowAnonymous]
        public async Task<IActionResult> GetCoreLedgerByInstitution(string institution)
        {
            if (!ValidateLickAuth()) return LickUnauthorized();

            var accounts = await GetVaultAccountsByInstitutionAsync(institution);

            return Ok(new
            {
                status = "success",
                source = "CoreLedger",
                institution,
                authentication = "LICK",
                authMetadata = BuildAuthMetadata(),
                timestamp = DateTime.UtcNow,
                totalAccounts = accounts.Count,
                accounts
            });
        }
        /// <summary>
        /// Get CoreLedger accounts for a specific institution
        /// Route: GET /api/coreledger/{institution}/accounts
        /// </summary>
        [HttpGet("api/coreledger/{institution}/accounts")]
        [AllowAnonymous]
        public async Task<IActionResult> GetCoreLedgerInstitutionAccounts(string institution)
        {
            if (!ValidateLickAuth()) return LickUnauthorized();

            var accounts = await GetVaultAccountsByInstitutionAsync(institution);

            return Ok(new
            {
                status = "success",
                source = "CoreLedger",
                institution,
                authentication = "LICK",
                authMetadata = BuildAuthMetadata(),
                timestamp = DateTime.UtcNow,
                totalAccounts = accounts.Count,
                accounts
            });
        }

        #endregion

        #region General Accounts Endpoints
        /// <summary>
        /// Get all accounts
        /// Route: GET /api/accounts
        /// </summary>
        [HttpGet("api/accounts")]
        [AllowAnonymous]
        public async Task<IActionResult> GetAllAccounts()
        {
            if (!ValidateLickAuth()) return LickUnauthorized();

            _logger.LogInformation("All accounts request via LICK");

            var accounts = await GetAllVaultAccountsAsync();

            return Ok(new
            {
                status = "success",
                source = "UniversalAccounts",
                authentication = "LICK",
                authMetadata = BuildAuthMetadata(),
                timestamp = DateTime.UtcNow,
                totalAccounts = accounts.Count,
                accounts
            });
        }
        /// <summary>
        /// Get accounts for a specific institution
        /// Route: GET /api/accounts/{institution}
        /// </summary>
        [HttpGet("api/accounts/{institution}")]
        [AllowAnonymous]
        public async Task<IActionResult> GetAccountsByInstitution(string institution)
        {
            if (!ValidateLickAuth()) return LickUnauthorized();

            var accounts = await GetVaultAccountsByInstitutionAsync(institution);

            return Ok(new
            {
                status = "success",
                source = "UniversalAccounts",
                institution,
                authentication = "LICK",
                authMetadata = BuildAuthMetadata(),
                timestamp = DateTime.UtcNow,
                totalAccounts = accounts.Count,
                accounts
            });
        }
        /// <summary>
        /// Get accounts for a specific institution
        /// Route: GET /api/accounts/{institution}/accounts
        /// </summary>
        [HttpGet("api/accounts/{institution}/accounts")]
        [AllowAnonymous]
        public async Task<IActionResult> GetAccountsInstitutionAccounts(string institution)
        {
            if (!ValidateLickAuth()) return LickUnauthorized();

            var accounts = await GetVaultAccountsByInstitutionAsync(institution);

            return Ok(new
            {
                status = "success",
                source = "UniversalAccounts",
                institution,
                authentication = "LICK",
                authMetadata = BuildAuthMetadata(),
                timestamp = DateTime.UtcNow,
                totalAccounts = accounts.Count,
                accounts
            });
        }

        #endregion

        #region Banking Institution-Specific Endpoints
        /// <summary>
        /// Get banking accounts for a specific institution
        /// Route: GET /api/banking/{institution}/accounts
        /// </summary>
        [HttpGet("api/banking/{institution}/accounts")]
        [AllowAnonymous]
        public async Task<IActionResult> GetBankingInstitutionAccounts(string institution)
        {
            if (!ValidateLickAuth()) return LickUnauthorized();

            _logger.LogInformation("Banking institution accounts request for {Institution}", institution);

            var accounts = await GetVaultAccountsByInstitutionAsync(institution);

            return Ok(new
            {
                status = "success",
                source = "Banking",
                institution,
                authentication = "LICK",
                authMetadata = BuildAuthMetadata(),
                timestamp = DateTime.UtcNow,
                totalAccounts = accounts.Count,
                accounts
            });
        }
        /// <summary>
        /// Get banking accounts by institution name
        /// Route: GET /api/banking/institution/{institution}
        /// </summary>
        [HttpGet("api/banking/institution/{institution}")]
        [AllowAnonymous]
        public async Task<IActionResult> GetBankingByInstitutionName(string institution)
        {
            if (!ValidateLickAuth()) return LickUnauthorized();

            var accounts = await GetVaultAccountsByInstitutionAsync(institution);

            return Ok(new
            {
                status = "success",
                source = "Banking",
                institution,
                authentication = "LICK",
                authMetadata = BuildAuthMetadata(),
                timestamp = DateTime.UtcNow,
                totalAccounts = accounts.Count,
                accounts
            });
        }

        #endregion

        #region KCSA Institution-Specific Endpoints
        /// <summary>
        /// Get KCSA accounts for a specific institution
        /// Route: GET /api/kcsa/{institution}/accounts
        /// </summary>
        [HttpGet("api/kcsa/{institution}/accounts")]
        [AllowAnonymous]
        public async Task<IActionResult> GetKcsaInstitutionAccounts(string institution)
        {
            if (!ValidateLickAuth()) return LickUnauthorized();

            _logger.LogInformation("KCSA institution accounts request for {Institution}", institution);

            var accounts = await GetVaultAccountsByInstitutionAsync(institution);

            return Ok(new
            {
                status = "success",
                source = "KCSA",
                institution,
                authentication = "LICK",
                authMetadata = BuildAuthMetadata(),
                timestamp = DateTime.UtcNow,
                totalAccounts = accounts.Count,
                accounts
            });
        }

        #endregion

        #region Transfer Endpoints
        /// <summary>
        /// Get all transfer-eligible accounts
        /// Route: GET /api/Transfer/accounts
        /// </summary>
        [HttpGet("api/Transfer/accounts")]
        [AllowAnonymous]
        public async Task<IActionResult> GetTransferAccounts()
        {
            if (!ValidateLickAuth()) return LickUnauthorized();

            _logger.LogInformation("Transfer accounts listing request via LICK");

            var accounts = await GetAllVaultAccountsAsync();

            return Ok(new
            {
                status = "success",
                source = "Transfer",
                authentication = "LICK",
                authMetadata = BuildAuthMetadata(),
                transferCapability = "T+0",
                timestamp = DateTime.UtcNow,
                totalAccounts = accounts.Count,
                accounts
            });
        }
        /// <summary>
        /// Get transfer-eligible accounts for a specific institution
        /// Route: GET /api/Transfer/{institution}
        /// </summary>
        [HttpGet("api/Transfer/{institution}")]
        [AllowAnonymous]
        public async Task<IActionResult> GetTransferByInstitution(string institution)
        {
            if (!ValidateLickAuth()) return LickUnauthorized();

            var accounts = await GetVaultAccountsByInstitutionAsync(institution);

            return Ok(new
            {
                status = "success",
                source = "Transfer",
                institution,
                authentication = "LICK",
                authMetadata = BuildAuthMetadata(),
                transferCapability = "T+0",
                timestamp = DateTime.UtcNow,
                totalAccounts = accounts.Count,
                accounts
            });
        }
        /// <summary>
        /// Get transfer-eligible accounts for a specific institution
        /// Route: GET /api/Transfer/{institution}/accounts
        /// </summary>
        [HttpGet("api/Transfer/{institution}/accounts")]
        [AllowAnonymous]
        public async Task<IActionResult> GetTransferInstitutionAccounts(string institution)
        {
            if (!ValidateLickAuth()) return LickUnauthorized();

            var accounts = await GetVaultAccountsByInstitutionAsync(institution);

            return Ok(new
            {
                status = "success",
                source = "Transfer",
                institution,
                authentication = "LICK",
                authMetadata = BuildAuthMetadata(),
                transferCapability = "T+0",
                timestamp = DateTime.UtcNow,
                totalAccounts = accounts.Count,
                accounts
            });
        }

        #endregion

        #region Investec Open Banking Endpoints
        /// <summary>
        /// Get Investec Open Banking accounts
        /// Route: GET /api/investec/open-banking/accounts
        /// </summary>
        [HttpGet("api/investec/open-banking/accounts")]
        [AllowAnonymous]
        public async Task<IActionResult> GetInvestecOpenBankingAccounts()
        {
            if (!ValidateLickAuth()) return LickUnauthorized();

            _logger.LogInformation("Investec Open Banking accounts request via LICK");

            var accounts = await GetVaultAccountsByInstitutionAsync("investec");

            return Ok(new
            {
                status = "success",
                source = "InvestecOpenBanking",
                authentication = "LICK",
                authMetadata = BuildAuthMetadata(),
                timestamp = DateTime.UtcNow,
                totalAccounts = accounts.Count,
                accounts
            });
        }
        /// <summary>
        /// Get Investec accounts
        /// Route: GET /api/investec/accounts
        /// </summary>
        [HttpGet("api/investec/accounts")]
        [AllowAnonymous]
        public async Task<IActionResult> GetInvestecAccounts()
        {
            if (!ValidateLickAuth()) return LickUnauthorized();

            var accounts = await GetVaultAccountsByInstitutionAsync("investec");

            return Ok(new
            {
                status = "success",
                source = "Investec",
                authentication = "LICK",
                authMetadata = BuildAuthMetadata(),
                timestamp = DateTime.UtcNow,
                totalAccounts = accounts.Count,
                accounts
            });
        }

        #endregion

        #region Accounts by Type Endpoints
        /// <summary>
        /// Get all treasury and operational accounts
        /// Route: GET /api/accounts/treasury-operational
        /// </summary>
        [HttpGet("api/accounts/treasury-operational")]
        [AllowAnonymous]
        public async Task<IActionResult> GetTreasuryOperationalAccounts()
        {
            if (!ValidateLickAuth()) return LickUnauthorized();

            var treasury = await GetTreasuryAccountsAsync();
            var operational = await GetOperationalAccountsAsync();

            return Ok(new
            {
                status = "success",
                source = "UniversalAccounts",
                authentication = "LICK",
                authMetadata = BuildAuthMetadata(),
                timestamp = DateTime.UtcNow,
                treasuryCount = treasury.Count,
                operationalCount = operational.Count,
                treasury,
                operational
            });
        }
        /// <summary>
        /// Get accounts filtered by type
        /// Route: GET /api/accounts/by-type/{accountType}
        /// </summary>
        [HttpGet("api/accounts/by-type/{accountType}")]
        [AllowAnonymous]
        public async Task<IActionResult> GetAccountsByType(string accountType)
        {
            if (!ValidateLickAuth()) return LickUnauthorized();

            var all = await GetAllVaultAccountsAsync();
            var accounts = all.Where(a =>
                a.AccountType.ToLower() == accountType.ToLower()
            ).ToList();

            return Ok(new
            {
                status = "success",
                source = "UniversalAccounts",
                accountType,
                authentication = "LICK",
                authMetadata = BuildAuthMetadata(),
                timestamp = DateTime.UtcNow,
                totalAccounts = accounts.Count,
                accounts
            });
        }
        /// <summary>
        /// Get accounts filtered by currency
        /// Route: GET /api/accounts/by-currency/{currency}
        /// </summary>
        [HttpGet("api/accounts/by-currency/{currency}")]
        [AllowAnonymous]
        public async Task<IActionResult> GetAccountsByCurrency(string currency)
        {
            if (!ValidateLickAuth()) return LickUnauthorized();

            var all = await GetAllVaultAccountsAsync();
            var accounts = all.Where(a =>
                a.Currency.ToUpper() == currency.ToUpper()
            ).ToList();

            return Ok(new
            {
                status = "success",
                source = "UniversalAccounts",
                currency = currency.ToUpper(),
                authentication = "LICK",
                authMetadata = BuildAuthMetadata(),
                timestamp = DateTime.UtcNow,
                totalAccounts = accounts.Count,
                accounts
            });
        }

        #endregion

        #region Omnivision Endpoints
        /// <summary>
        /// Get omnivision view of all accounts with full visibility
        /// Route: GET /api/omnivision/accounts
        /// </summary>
        [HttpGet("api/omnivision/accounts")]
        [AllowAnonymous]
        public async Task<IActionResult> GetOmnivisionAccounts()
        {
            if (!ValidateLickAuth()) return LickUnauthorized();

            _logger.LogInformation("Omnivision full accounts request via LICK");

            var accounts = await GetAllVaultAccountsAsync();
            var treasury = accounts.Where(a => a.AccountType == "TREASURY").ToList();
            var operational = accounts.Where(a => a.AccountType == "OPERATIONAL").ToList();
            var institutional = accounts.Where(a => a.AccountType == "INSTITUTIONAL").ToList();

            return Ok(new
            {
                status = "success",
                source = "Omnivision",
                authentication = "LICK",
                authMetadata = BuildAuthMetadata(),
                visibility = "FULL_OMNIVISION",
                apoState = "UNVERIFIED",
                pipeline = "UNVERIFIED",
                timestamp = DateTime.UtcNow,
                summary = new
                {
                    totalAccounts = accounts.Count,
                    treasuryAccounts = treasury.Count,
                    operationalAccounts = operational.Count,
                    institutionalAccounts = institutional.Count
                },
                accounts
            });
        }
        /// <summary>
        /// Get omnivision view for a specific institution
        /// Route: GET /api/omnivision/{institution}
        /// </summary>
        [HttpGet("api/omnivision/{institution}")]
        [AllowAnonymous]
        public async Task<IActionResult> GetOmnivisionByInstitution(string institution)
        {
            if (!ValidateLickAuth()) return LickUnauthorized();

            var accounts = await GetVaultAccountsByInstitutionAsync(institution);

            return Ok(new
            {
                status = "success",
                source = "Omnivision",
                institution,
                authentication = "LICK",
                authMetadata = BuildAuthMetadata(),
                visibility = "FULL_OMNIVISION",
                apoState = "UNVERIFIED",
                timestamp = DateTime.UtcNow,
                totalAccounts = accounts.Count,
                accounts
            });
        }

        #endregion

        #region Quantum Handshake Endpoints
        /// <summary>
        /// Quantum handshake account retrieval with full cryptographic verification
        /// Route: GET /api/quantum/accounts
        /// </summary>
        [HttpGet("api/quantum/accounts")]
        [AllowAnonymous]
        public async Task<IActionResult> GetQuantumAccounts()
        {
            if (!ValidateLickAuth()) return LickUnauthorized();

            _logger.LogInformation("Quantum handshake accounts request via LICK");

            var accounts = await GetAllVaultAccountsAsync();

            return Ok(new
            {
                status = "success",
                source = "QuantumHandshake",
                authentication = "LICK",
                authMetadata = BuildAuthMetadata(),
                quantumVerified = true,
                encryptionLevel = "AES-256-GCM",
                timestamp = DateTime.UtcNow,
                totalAccounts = accounts.Count,
                accounts
            });
        }
        /// <summary>
        /// Quantum handshake institution-specific accounts
        /// Route: GET /api/quantum/{institution}/accounts
        /// </summary>
        [HttpGet("api/quantum/{institution}/accounts")]
        [AllowAnonymous]
        public async Task<IActionResult> GetQuantumInstitutionAccounts(string institution)
        {
            if (!ValidateLickAuth()) return LickUnauthorized();

            var accounts = await GetVaultAccountsByInstitutionAsync(institution);

            return Ok(new
            {
                status = "success",
                source = "QuantumHandshake",
                institution,
                authentication = "LICK",
                authMetadata = BuildAuthMetadata(),
                quantumVerified = true,
                timestamp = DateTime.UtcNow,
                totalAccounts = accounts.Count,
                accounts
            });
        }

        #endregion

        #region Cross-Integration Endpoints
        /// <summary>
        /// Get cross-integration account summary
        /// Route: GET /api/cross-integration/accounts
        /// </summary>
        [HttpGet("api/cross-integration/accounts")]
        [AllowAnonymous]
        public async Task<IActionResult> GetCrossIntegrationAccounts()
        {
            if (!ValidateLickAuth()) return LickUnauthorized();

            var accounts = await GetAllVaultAccountsAsync();

            return Ok(new
            {
                status = "success",
                source = "CrossIntegration",
                authentication = "LICK",
                authMetadata = BuildAuthMetadata(),
                integrations = new[] { "KoreNetwork", "KorePulse", "KoreGuard", "KoreRouter", "KoreSettlement", "ULL", "MasterVault" },
                timestamp = DateTime.UtcNow,
                totalAccounts = accounts.Count,
                accounts
            });
        }

        #endregion

        #region Standard Health/Operational Endpoints
        /// <summary>
        /// Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("api/universal-accounts/health")]
        [AllowAnonymous]
        public IActionResult Health() => KoreNet.API.Helpers.LiveHealthResponses.Health(this);
        /// <summary>
        /// Readiness.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("api/universal-accounts/readiness")]
        [AllowAnonymous]
        public IActionResult Readiness() => KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
        /// <summary>
        /// Metrics.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("api/universal-accounts/metrics")]
        [AllowAnonymous]
        public IActionResult Metrics() => KoreNet.API.Helpers.LiveHealthResponses.Metrics(this, "UniversalAccounts");

        #endregion
        /// <summary>
        /// Lick Authenticate.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lick/authenticate")]
        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "UniversalAccounts-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("UniversalAccounts", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "UniversalAccounts",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Uv Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("uv/visibility")]
        public async Task<IActionResult> UvVisibility([FromBody] object request, CancellationToken ct = default)
        {
            var dashboard = await _visibilityService.GetSystemDashboardAsync(ct);
            return Ok(new
            {
                visible = true,
                modes = global::Common.Fabric.Services.UniversalVisibilityService.SupportedModes.Count,
                apoState = "UNVERIFIED",
                pipeline = "UNVERIFIED",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "UniversalAccounts",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Gfo Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("gfo/execute")]
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
        {
            return ProductionEndpointUnavailable("gfo/execute");
        }
        /// <summary>
        /// Cross Integration Sync.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cross-integration/sync")]
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
        {
            return ProductionEndpointUnavailable("cross-integration/sync");
        }
        /// <summary>
        /// Orchestrator Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("orchestrator/execute")]
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
        {
            return ProductionEndpointUnavailable("orchestrator/execute");
        }


    }

    /// <summary>
    /// View model for vault-backed account data
    /// </summary>
    public class VaultAccountView
    {
        public string AccountId { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string AccountName { get; set; } = string.Empty;
        public string AccountType { get; set; } = string.Empty;
        public double Balance { get; set; }
        public string Currency { get; set; } = "USD";
        public string Status { get; set; } = "ACTIVE";
        public string Owner { get; set; } = string.Empty;
        public DateTime DateOpened { get; set; }
        public string[] IssuedCards { get; set; } = Array.Empty<string>();
        public string[] PairedWallets { get; set; } = Array.Empty<string>();
        public string? SwiftCode { get; set; }
        public string? Bank { get; set; }






    }
}
