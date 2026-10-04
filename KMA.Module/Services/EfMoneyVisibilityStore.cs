using System.Text.Json;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using KMA.Module.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;

namespace KMA.Module.Services
{
    /// <summary>
    /// EF-backed <see cref="IMoneyVisibilityStore"/>. Registered as a
    /// singleton — each operation opens a DI scope to resolve the scoped
    /// <see cref="FabricDbContext"/>, so it is safe to inject into the
    /// singleton KMA services as well as per-request controllers.
    ///
    /// Balance-bearing writes use single-statement conditional SQL
    /// (INSERT ... ON CONFLICT / UPDATE ... WHERE Amount &gt;= amount) so
    /// concurrent replicas cannot lose updates or overdraw — the durable
    /// equivalent of the old in-process lock-free mutations.
    /// </summary>
    public sealed class EfMoneyVisibilityStore : IMoneyVisibilityStore
    {
        private static readonly JsonSerializerOptions JsonOpts = new();

        private readonly IServiceScopeFactory _scopeFactory;
        private readonly ILogger<EfMoneyVisibilityStore> _logger;

        public EfMoneyVisibilityStore(
            IServiceScopeFactory scopeFactory,
            ILogger<EfMoneyVisibilityStore> logger)
        {
            _scopeFactory = scopeFactory;
            _logger = logger;
        }

        private async Task<FabricDbContext> CreateDbAsync(
            AsyncServiceScope scope, CancellationToken ct) =>
            await Task.FromResult(scope.ServiceProvider.GetRequiredService<FabricDbContext>());

        // ------------------------------------------------------------------
        // user balances
        // ------------------------------------------------------------------

        public async Task AddUserBalanceAsync(string koreId, decimal amount, string currency, CancellationToken ct = default)
        {
            await using var scope = _scopeFactory.CreateAsyncScope();
            var db = await CreateDbAsync(scope, ct);

            // Atomic upsert-increment
            if (db.Database.IsSqlServer())
            {
                await db.Database.ExecuteSqlInterpolatedAsync($@"
                    MERGE ""KmaUserBalances"" WITH (HOLDLOCK) AS t
                    USING (SELECT {koreId} AS KoreId, {currency} AS Currency, {amount} AS Amt) AS s
                    ON t.""KoreId"" = s.KoreId AND t.""Currency"" = s.Currency
                    WHEN MATCHED THEN UPDATE SET ""Amount"" = t.""Amount"" + s.Amt, ""UpdatedAtUtc"" = SYSUTCDATETIME()
                    WHEN NOT MATCHED THEN INSERT (""KoreId"", ""Currency"", ""Amount"", ""UpdatedAtUtc"")
                        VALUES (s.KoreId, s.Currency, s.Amt, SYSUTCDATETIME());", ct);
            }
            else
            {
                await db.Database.ExecuteSqlInterpolatedAsync($@"
                INSERT INTO ""KmaUserBalances"" (""KoreId"", ""Currency"", ""Amount"", ""UpdatedAtUtc"")
                VALUES ({koreId}, {currency}, {amount}, NOW())
                ON CONFLICT (""KoreId"", ""Currency"")
                DO UPDATE SET ""Amount"" = ""KmaUserBalances"".""Amount"" + EXCLUDED.""Amount"",
                              ""UpdatedAtUtc"" = NOW()", ct);
            }

            // Companion update to the user's KoreSafe vault (preserve legacy semantics)
            var vault = await db.KmaLinkedAccounts
                .FirstOrDefaultAsync(a => a.KoreId == koreId && a.AccountType == "koresafe_vault", ct);
            if (vault != null)
            {
                if (vault.Balance == 0 && vault.Currency == "USD" && currency != "USD")
                    vault.Currency = currency;
                if (vault.Currency == currency)
                    vault.Balance += amount;
                await db.SaveChangesAsync(ct);
            }
        }

        public async Task<bool> DeductUserBalanceAsync(string koreId, decimal amount, string currency, CancellationToken ct = default)
        {
            await using var scope = _scopeFactory.CreateAsyncScope();
            var db = await CreateDbAsync(scope, ct);

            var affected = db.Database.IsSqlServer()
                ? await db.Database.ExecuteSqlInterpolatedAsync($@"
                    UPDATE ""KmaUserBalances""
                    SET ""Amount"" = ""Amount"" - {amount}, ""UpdatedAtUtc"" = SYSUTCDATETIME()
                    WHERE ""KoreId"" = {koreId} AND ""Currency"" = {currency} AND ""Amount"" >= {amount}", ct)
                : await db.Database.ExecuteSqlInterpolatedAsync($@"
                    UPDATE ""KmaUserBalances""
                    SET ""Amount"" = ""Amount"" - {amount}, ""UpdatedAtUtc"" = NOW()
                    WHERE ""KoreId"" = {koreId} AND ""Currency"" = {currency} AND ""Amount"" >= {amount}", ct);

            if (affected == 0)
                return false;

            var vault = await db.KmaLinkedAccounts
                .FirstOrDefaultAsync(a => a.KoreId == koreId && a.AccountType == "koresafe_vault", ct);
            if (vault != null && vault.Currency == currency)
            {
                vault.Balance -= amount;
                await db.SaveChangesAsync(ct);
            }

            return true;
        }

        public async Task<decimal> GetUserBalanceAsync(string koreId, string currency, CancellationToken ct = default)
        {
            await using var scope = _scopeFactory.CreateAsyncScope();
            var db = await CreateDbAsync(scope, ct);
            var row = await db.KmaUserBalances.AsNoTracking()
                .FirstOrDefaultAsync(b => b.KoreId == koreId && b.Currency == currency, ct);
            return row?.Amount ?? 0m;
        }

        public async Task<Dictionary<string, decimal>> GetUserBalancesAsync(string koreId, CancellationToken ct = default)
        {
            await using var scope = _scopeFactory.CreateAsyncScope();
            var db = await CreateDbAsync(scope, ct);
            return await db.KmaUserBalances.AsNoTracking()
                .Where(b => b.KoreId == koreId)
                .ToDictionaryAsync(b => b.Currency, b => b.Amount, ct);
        }

        public async Task EnsureUserInitializedAsync(string koreId, string kmaAddress, CancellationToken ct = default)
        {
            await using var scope = _scopeFactory.CreateAsyncScope();
            var db = await CreateDbAsync(scope, ct);

            var already = await db.KmaLinkedAccounts.AsNoTracking()
                .AnyAsync(a => a.KoreId == koreId && a.AccountType == "koresafe_wallet", ct);
            if (already)
                return;

            var now = DateTime.UtcNow;
            db.KmaLinkedAccounts.Add(new KmaLinkedAccountEntity
            {
                AccountId = $"KORESAFE-WALLET-{Guid.NewGuid():N}"[..24],
                KoreId = koreId,
                AccountType = "koresafe_wallet",
                AccountName = "KoreSafe Wallet",
                Provider = "KoreSafe",
                Currency = "USD",
                Balance = 0,
                Status = "Active",
                LinkedAtUtc = now,
            });
            db.KmaLinkedAccounts.Add(new KmaLinkedAccountEntity
            {
                AccountId = $"KORESAFE-VAULT-{Guid.NewGuid():N}"[..24],
                KoreId = koreId,
                AccountType = "koresafe_vault",
                AccountName = "KoreSafe Vault",
                Provider = "KoreSafe",
                Currency = "USD",
                Balance = 0,
                Status = "Active",
                LinkedAtUtc = now,
            });
            db.KmaRecentActivities.Add(NewActivity(koreId, "kma_initialized",
                "KMA account initialized with KoreSafe Wallet and Vault", 0, "USD"));

            try
            {
                await db.SaveChangesAsync(ct);
            }
            catch (DbUpdateException)
            {
                // Partial unique index on (KoreId, AccountType) for the
                // wallet/vault pair — a racing replica already initialised.
            }
        }

        // ------------------------------------------------------------------
        // linked accounts
        // ------------------------------------------------------------------

        public Task RecordLinkAccountAsync(string accountType, string accountName, string provider, string currency, string koreId, CancellationToken ct = default) =>
            RecordLinkAccountInternalAsync(accountType, accountName, provider, currency, koreId, 0, ct);

        public Task RecordLinkAccountWithBalanceAsync(string accountType, string accountName, string provider, string currency, string koreId, decimal initialBalance, CancellationToken ct = default) =>
            RecordLinkAccountInternalAsync(accountType, accountName, provider, currency, koreId, initialBalance, ct);

        private async Task RecordLinkAccountInternalAsync(string accountType, string accountName, string provider, string currency, string koreId, decimal balance, CancellationToken ct)
        {
            await using var scope = _scopeFactory.CreateAsyncScope();
            var db = await CreateDbAsync(scope, ct);

            var accountId = $"{accountType.ToUpper()}-{Guid.NewGuid():N}"[..20];
            db.KmaLinkedAccounts.Add(new KmaLinkedAccountEntity
            {
                AccountId = accountId,
                KoreId = koreId,
                AccountType = accountType,
                AccountName = accountName,
                Provider = provider,
                Currency = currency,
                Balance = balance,
                Status = "Active",
                LinkedAtUtc = DateTime.UtcNow,
            });

            var description = balance == 0
                ? $"Linked {accountType}: {accountName} ({provider})"
                : $"Linked {accountType}: {accountName} ({provider}) - Balance: {balance:N2} {currency}";
            db.KmaRecentActivities.Add(NewActivity(koreId, "link_account", description, balance, currency));

            await db.SaveChangesAsync(ct);
        }

        public async Task RecordLinkBondAsync(string bondName, string bondType, string issuer, string currency, decimal faceValue, string koreId, CancellationToken ct = default)
        {
            await using var scope = _scopeFactory.CreateAsyncScope();
            var db = await CreateDbAsync(scope, ct);

            db.KmaLinkedAccounts.Add(new KmaLinkedAccountEntity
            {
                AccountId = $"BOND-{Guid.NewGuid():N}"[..20],
                KoreId = koreId,
                AccountType = "bond",
                AccountName = bondName,
                Provider = issuer,
                Currency = currency,
                Balance = faceValue,
                Status = "Active",
                LinkedAtUtc = DateTime.UtcNow,
            });
            db.KmaRecentActivities.Add(NewActivity(koreId, "link_bond",
                $"Linked {bondType} bond: {bondName} ({issuer}) - Face Value: {faceValue:N2} {currency}",
                faceValue, currency));

            await db.SaveChangesAsync(ct);
        }

        public async Task<List<MoneyVisibilityService.LinkedAccount>> GetLinkedAccountsAsync(string koreId, CancellationToken ct = default)
        {
            await using var scope = _scopeFactory.CreateAsyncScope();
            var db = await CreateDbAsync(scope, ct);

            var rows = await db.KmaLinkedAccounts.AsNoTracking()
                .Where(a => string.IsNullOrEmpty(koreId) || a.KoreId == koreId)
                .OrderByDescending(a => a.LinkedAtUtc)
                .ToListAsync(ct);

            return rows.Select(a => new MoneyVisibilityService.LinkedAccount
            {
                AccountId = a.AccountId,
                AccountType = a.AccountType,
                AccountName = a.AccountName,
                Provider = a.Provider,
                Currency = a.Currency,
                Balance = a.Balance,
                Status = a.Status,
                LinkedAt = a.LinkedAtUtc,
                KoreId = a.KoreId,
            }).ToList();
        }

        public async Task UpdateLinkedAccountBalanceAsync(string accountId, decimal balance, CancellationToken ct = default)
        {
            await using var scope = _scopeFactory.CreateAsyncScope();
            var db = await CreateDbAsync(scope, ct);

            await db.KmaLinkedAccounts
                .Where(a => a.AccountId == accountId)
                .ExecuteUpdateAsync(s => s.SetProperty(a => a.Balance, balance), ct);
        }

        // ------------------------------------------------------------------
        // activity feed
        // ------------------------------------------------------------------

        public async Task<List<MoneyVisibilityService.RecentActivity>> GetRecentActivitiesAsync(string koreId, int limit = 20, CancellationToken ct = default)
        {
            await using var scope = _scopeFactory.CreateAsyncScope();
            var db = await CreateDbAsync(scope, ct);

            var rows = await db.KmaRecentActivities.AsNoTracking()
                .Where(a => string.IsNullOrEmpty(koreId) || a.KoreId == koreId)
                .OrderByDescending(a => a.TimestampUtc)
                .Take(limit)
                .ToListAsync(ct);

            return rows.Select(a => new MoneyVisibilityService.RecentActivity
            {
                ActivityId = a.ActivityId,
                Type = a.Type,
                Description = a.Description,
                Amount = a.Amount,
                Currency = a.Currency,
                Status = a.Status,
                Timestamp = a.TimestampUtc,
                KoreId = a.KoreId,
            }).ToList();
        }

        public async Task RecordPaymentToLinkedAccountAsync(string linkedAccountId, string linkedAccountType, decimal amount, string currency, string koreId, CancellationToken ct = default)
        {
            await AddActivityAsync(koreId, "payment_to_linked",
                $"Payment to {linkedAccountType}: {amount:N2} {currency}", amount, currency, ct);
        }

        public async Task RecordConversionAsync(decimal fromAmount, string fromCurrency, decimal toAmount, string toCurrency, string koreId, CancellationToken ct = default)
        {
            await AddActivityAsync(koreId, "conversion",
                $"Converted {fromAmount:N2} {fromCurrency} to {toAmount:N6} {toCurrency}", fromAmount, fromCurrency, ct);
        }

        private async Task AddActivityAsync(string koreId, string type, string description, decimal amount, string currency, CancellationToken ct)
        {
            await using var scope = _scopeFactory.CreateAsyncScope();
            var db = await CreateDbAsync(scope, ct);
            db.KmaRecentActivities.Add(NewActivity(koreId, type, description, amount, currency));
            await db.SaveChangesAsync(ct);
        }

        private static KmaRecentActivityEntity NewActivity(string koreId, string type, string description, decimal amount, string currency) =>
            new()
            {
                ActivityId = $"ACT-{Guid.NewGuid():N}"[..20],
                KoreId = koreId,
                Type = type,
                Description = description,
                Amount = amount,
                Currency = currency,
                Status = "completed",
                TimestampUtc = DateTime.UtcNow,
            };

        // ------------------------------------------------------------------
        // holding vaults
        // ------------------------------------------------------------------

        public async Task<HoldingVault> CreateHoldingVaultAsync(string kmaAddress, string koreId, decimal amount, string currency, string sourceType, string sourceId, CancellationToken ct = default)
        {
            await using var scope = _scopeFactory.CreateAsyncScope();
            var db = await CreateDbAsync(scope, ct);

            var now = DateTime.UtcNow;
            var entity = new KmaHoldingVaultEntity
            {
                HoldingVaultId = $"HOLD-{Guid.NewGuid():N}"[..20],
                KmaAddress = kmaAddress,
                KoreId = koreId,
                Balance = amount,
                Currency = currency,
                SourceType = sourceType,
                SourceId = sourceId,
                Status = "active",
                CreatedAtUtc = now,
                ExpiresAtUtc = now.AddDays(30),
            };
            db.KmaHoldingVaults.Add(entity);
            db.KmaRecentActivities.Add(NewActivity(koreId, "holding_vault_created",
                $"Created holding vault: {amount:N2} {currency} from {sourceType}", amount, currency));
            await db.SaveChangesAsync(ct);

            return ToModel(entity);
        }

        public async Task<List<HoldingVault>> GetHoldingVaultsAsync(string koreId, CancellationToken ct = default)
        {
            await using var scope = _scopeFactory.CreateAsyncScope();
            var db = await CreateDbAsync(scope, ct);

            var rows = await db.KmaHoldingVaults.AsNoTracking()
                .Where(v => (string.IsNullOrEmpty(koreId) || v.KoreId == koreId) && v.Status == "active")
                .OrderByDescending(v => v.CreatedAtUtc)
                .ToListAsync(ct);
            return rows.Select(ToModel).ToList();
        }

        public async Task<HoldingVault?> GetHoldingVaultAsync(string holdingVaultId, CancellationToken ct = default)
        {
            await using var scope = _scopeFactory.CreateAsyncScope();
            var db = await CreateDbAsync(scope, ct);
            var row = await db.KmaHoldingVaults.AsNoTracking()
                .FirstOrDefaultAsync(v => v.HoldingVaultId == holdingVaultId, ct);
            return row == null ? null : ToModel(row);
        }

        public async Task<bool> ReleaseHoldingVaultAsync(string holdingVaultId, decimal amount, string koreId, CancellationToken ct = default)
        {
            await using var scope = _scopeFactory.CreateAsyncScope();
            var db = await CreateDbAsync(scope, ct);

            // Atomic conditional release — fails if not active or insufficient
            var affected = db.Database.IsSqlServer()
                ? await db.Database.ExecuteSqlInterpolatedAsync($@"
                    UPDATE ""KmaHoldingVaults""
                    SET ""Balance"" = ""Balance"" - {amount},
                        ""Status"" = CASE WHEN ""Balance"" - {amount} <= 0 THEN 'released' ELSE ""Status"" END,
                        ""ReleasedAtUtc"" = CASE WHEN ""Balance"" - {amount} <= 0 THEN SYSUTCDATETIME() ELSE ""ReleasedAtUtc"" END
                    WHERE ""HoldingVaultId"" = {holdingVaultId} AND ""Status"" = 'active' AND ""Balance"" >= {amount}", ct)
                : await db.Database.ExecuteSqlInterpolatedAsync($@"
                    UPDATE ""KmaHoldingVaults""
                    SET ""Balance"" = ""Balance"" - {amount},
                        ""Status"" = CASE WHEN ""Balance"" - {amount} <= 0 THEN 'released' ELSE ""Status"" END,
                        ""ReleasedAtUtc"" = CASE WHEN ""Balance"" - {amount} <= 0 THEN NOW() ELSE ""ReleasedAtUtc"" END
                    WHERE ""HoldingVaultId"" = {holdingVaultId} AND ""Status"" = 'active' AND ""Balance"" >= {amount}", ct);

            if (affected == 0)
                return false;

            var vault = await db.KmaHoldingVaults.AsNoTracking()
                .FirstAsync(v => v.HoldingVaultId == holdingVaultId, ct);
            db.KmaRecentActivities.Add(NewActivity(koreId, "holding_vault_release",
                $"Released {amount:N2} {vault.Currency} from holding vault {holdingVaultId}", amount, vault.Currency));
            await db.SaveChangesAsync(ct);
            return true;
        }

        private static HoldingVault ToModel(KmaHoldingVaultEntity v) => new()
        {
            HoldingVaultId = v.HoldingVaultId,
            KmaAddress = v.KmaAddress,
            KoreId = v.KoreId,
            Balance = v.Balance,
            Currency = v.Currency,
            SourceType = v.SourceType,
            SourceId = v.SourceId,
            Status = v.Status,
            CreatedAt = v.CreatedAtUtc,
            ExpiresAt = v.ExpiresAtUtc,
            ReleasedAt = v.ReleasedAtUtc,
        };

        // ------------------------------------------------------------------
        // pull aggregates
        // ------------------------------------------------------------------

        public async Task RecordTreasuryPullAsync(string treasuryId, decimal amount, string currency, string koreId, string purpose, CancellationToken ct = default)
        {
            await IncrementPullAsync("treasury", treasuryId, amount, currency, ct);
            await AddActivityAsync(koreId, "treasury_pull",
                $"Treasury Pull: {amount:N2} {currency} from {treasuryId}", amount, currency, ct);
        }

        public async Task<decimal> GetPulledAmountAsync(string treasuryId, string currency, CancellationToken ct = default) =>
            await GetPullAmountAsync("treasury", treasuryId, currency, ct);

        public async Task RecordInfinityPullAsync(string infinityAccountId, decimal amount, string currency, string koreId, string purpose, CancellationToken ct = default)
        {
            await IncrementPullAsync("infinity", infinityAccountId, amount, currency, ct);
            await AddActivityAsync(koreId, "infinity_pull",
                $"Infinity Pull: {amount:N2} {currency} from {infinityAccountId}", amount, currency, ct);
        }

        public async Task<decimal> GetInfinityPulledAmountAsync(string infinityAccountId, string currency, CancellationToken ct = default) =>
            await GetPullAmountAsync("infinity", infinityAccountId, currency, ct);

        private async Task IncrementPullAsync(string sourceType, string sourceId, decimal amount, string currency, CancellationToken ct)
        {
            await using var scope = _scopeFactory.CreateAsyncScope();
            var db = await CreateDbAsync(scope, ct);
            if (db.Database.IsSqlServer())
            {
                await db.Database.ExecuteSqlInterpolatedAsync($@"
                    MERGE ""KmaPullAggregates"" WITH (HOLDLOCK) AS t
                    USING (SELECT {sourceType} AS SourceType, {sourceId} AS SourceId, {currency} AS Currency, {amount} AS Amt) AS s
                    ON t.""SourceType"" = s.SourceType AND t.""SourceId"" = s.SourceId AND t.""Currency"" = s.Currency
                    WHEN MATCHED THEN UPDATE SET ""TotalPulled"" = t.""TotalPulled"" + s.Amt, ""LastPullAtUtc"" = SYSUTCDATETIME()
                    WHEN NOT MATCHED THEN INSERT (""SourceType"", ""SourceId"", ""Currency"", ""TotalPulled"", ""LastPullAtUtc"")
                        VALUES (s.SourceType, s.SourceId, s.Currency, s.Amt, SYSUTCDATETIME());", ct);
            }
            else
            {
                await db.Database.ExecuteSqlInterpolatedAsync($@"
                INSERT INTO ""KmaPullAggregates"" (""SourceType"", ""SourceId"", ""Currency"", ""TotalPulled"", ""LastPullAtUtc"")
                VALUES ({sourceType}, {sourceId}, {currency}, {amount}, NOW())
                ON CONFLICT (""SourceType"", ""SourceId"", ""Currency"")
                DO UPDATE SET ""TotalPulled"" = ""KmaPullAggregates"".""TotalPulled"" + EXCLUDED.""TotalPulled"",
                              ""LastPullAtUtc"" = NOW()", ct);
            }
        }

        private async Task<decimal> GetPullAmountAsync(string sourceType, string sourceId, string currency, CancellationToken ct)
        {
            await using var scope = _scopeFactory.CreateAsyncScope();
            var db = await CreateDbAsync(scope, ct);
            var row = await db.KmaPullAggregates.AsNoTracking()
                .FirstOrDefaultAsync(p => p.SourceType == sourceType && p.SourceId == sourceId && p.Currency == currency, ct);
            return row?.TotalPulled ?? 0m;
        }

        // ------------------------------------------------------------------
        // KMA address registry
        // ------------------------------------------------------------------

        public async Task<bool> RegisterAddressAsync(KMAAddress address, CancellationToken ct = default)
        {
            await using var scope = _scopeFactory.CreateAsyncScope();
            var db = await CreateDbAsync(scope, ct);

            var taken = await db.KmaAddresses.AsNoTracking()
                .AnyAsync(a => a.Address == address.Address || a.Username == address.Username, ct);
            if (taken)
                return false;

            db.KmaAddresses.Add(ToEntity(address));
            try
            {
                await db.SaveChangesAsync(ct);
                return true;
            }
            catch (DbUpdateException)
            {
                return false; // unique-index race — treat as taken
            }
        }

        public async Task<KMAAddress?> GetAddressAsync(string normalizedAddress, CancellationToken ct = default)
        {
            await using var scope = _scopeFactory.CreateAsyncScope();
            var db = await CreateDbAsync(scope, ct);
            var row = await db.KmaAddresses.AsNoTracking()
                .FirstOrDefaultAsync(a => a.Address == normalizedAddress, ct);
            return row == null ? null : ToModel(row);
        }

        public async Task<KMAAddress?> GetAddressByKoreIdAsync(string koreId, CancellationToken ct = default)
        {
            await using var scope = _scopeFactory.CreateAsyncScope();
            var db = await CreateDbAsync(scope, ct);
            var row = await db.KmaAddresses.AsNoTracking()
                .Where(a => a.KoreId == koreId)
                .OrderBy(a => a.CreatedAtUtc)
                .FirstOrDefaultAsync(ct);
            return row == null ? null : ToModel(row);
        }

        public async Task<List<KMAAddress>> GetAddressesByUserAsync(string koreId, CancellationToken ct = default)
        {
            await using var scope = _scopeFactory.CreateAsyncScope();
            var db = await CreateDbAsync(scope, ct);
            var rows = await db.KmaAddresses.AsNoTracking()
                .Where(a => a.KoreId == koreId)
                .OrderBy(a => a.CreatedAtUtc)
                .ToListAsync(ct);
            return rows.Select(ToModel).ToList();
        }

        public async Task<bool> IsUsernameTakenAsync(string normalizedUsername, CancellationToken ct = default)
        {
            await using var scope = _scopeFactory.CreateAsyncScope();
            var db = await CreateDbAsync(scope, ct);
            return await db.KmaAddresses.AsNoTracking()
                .AnyAsync(a => a.Username == normalizedUsername, ct);
        }

        public async Task TouchAddressActivityAsync(string normalizedAddress, CancellationToken ct = default)
        {
            await using var scope = _scopeFactory.CreateAsyncScope();
            var db = await CreateDbAsync(scope, ct);
            await db.KmaAddresses
                .Where(a => a.Address == normalizedAddress)
                .ExecuteUpdateAsync(s => s.SetProperty(a => a.LastActivityAtUtc, DateTime.UtcNow), ct);
        }

        private static KmaAddressEntity ToEntity(KMAAddress a) => new()
        {
            Address = a.Address.TrimStart('$').ToLowerInvariant(),
            Username = a.Username.ToLowerInvariant(),
            Domain = a.Domain,
            KoreId = a.KoreId,
            DisplayName = a.DisplayName,
            PreferredCurrency = a.PreferredCurrency,
            SupportedCurrenciesJson = JsonSerializer.Serialize(a.SupportedCurrencies, JsonOpts),
            SupportedCryptosJson = JsonSerializer.Serialize(a.SupportedCryptos, JsonOpts),
            VaultId = a.VaultId,
            InfinityAccountId = a.InfinityAccountId,
            TreasuryId = a.TreasuryId,
            IsVerified = a.IsVerified,
            IsActive = a.IsActive,
            CreatedAtUtc = a.CreatedAt,
            LastActivityAtUtc = a.LastActivityAt,
            MetadataJson = JsonSerializer.Serialize(a.Metadata, JsonOpts),
        };

        private static KMAAddress ToModel(KmaAddressEntity e) => new()
        {
            Address = e.Address.StartsWith('$') ? e.Address : $"${e.Address}",
            Username = e.Username,
            Domain = e.Domain,
            KoreId = e.KoreId,
            DisplayName = e.DisplayName,
            PreferredCurrency = e.PreferredCurrency,
            SupportedCurrencies = JsonSerializer.Deserialize<List<string>>(e.SupportedCurrenciesJson, JsonOpts) ?? new(),
            SupportedCryptos = JsonSerializer.Deserialize<List<string>>(e.SupportedCryptosJson, JsonOpts) ?? new(),
            VaultId = e.VaultId,
            InfinityAccountId = e.InfinityAccountId,
            TreasuryId = e.TreasuryId,
            IsVerified = e.IsVerified,
            IsActive = e.IsActive,
            CreatedAt = e.CreatedAtUtc,
            LastActivityAt = e.LastActivityAtUtc,
            Metadata = JsonSerializer.Deserialize<KMAAddressMetadata>(e.MetadataJson, JsonOpts) ?? new(),
        };
    }
}
