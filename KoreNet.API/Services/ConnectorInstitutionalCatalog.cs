using Common.Fabric.SettlementTruth;
using CoreBanking.Connectors.Module.Abstractions;
using CoreBanking.Connectors.Module.Services;
using KoreNet.API.Controllers;
using KoreNet.API.Handlers;
using KoreNet.API.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System.Net.Http;
using System.Text.Json;

namespace KoreNet.API.Services;

/// <summary>
/// Maps KoreNet vault / CoreLedger accounts into OBAPI DiscoveredAccount records for connector gateways.
/// </summary>
public sealed class ConnectorInstitutionalCatalog : IConnectorInstitutionalCatalog
{
    private readonly IVaultHandler _vaultHandler;
    private readonly FabricGatewayAccountCatalog _fabricCatalog;
    private readonly ILogger<ConnectorInstitutionalCatalog> _logger;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IConfiguration _configuration;

    public ConnectorInstitutionalCatalog(
        IVaultHandler vaultHandler,
        FabricGatewayAccountCatalog fabricCatalog,
        ILogger<ConnectorInstitutionalCatalog> logger,
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration)
    {
        _vaultHandler = vaultHandler;
        _fabricCatalog = fabricCatalog;
        _logger = logger;
        _httpClientFactory = httpClientFactory;
        _configuration = configuration;
    }

    private string PostingBaseUrl =>
        _configuration["Posting:BaseUrl"]
        ?? Environment.GetEnvironmentVariable("KORENET_POSTING_BASE_URL")
        ?? "http://korenet-posting.default.svc.cluster.local:8080";

    private string PostingEpochId =>
        _configuration["Posting:EpochId"]
        ?? Environment.GetEnvironmentVariable("KORENET_POSTING_EPOCH")
        ?? $"EP-{DateTime.UtcNow:yyyyMM}";

    /// <summary>
    /// Connector id → institution key prefixes used to scope institutional discovery and
    /// resolve KoreNet.Posting vaults. Connectors not listed fall back to the legacy
    /// unscoped catalog behaviour.
    /// </summary>
    private static readonly IReadOnlyDictionary<string, string[]> ConnectorInstitutionPrefixes =
        new Dictionary<string, string[]>(StringComparer.OrdinalIgnoreCase)
        {
            ["ABN"] = new[] { "ABNANL2A" },
            ["ABN_AMRO"] = new[] { "ABNANL2A" },
            ["ABNAMRO"] = new[] { "ABNANL2A" },
            ["standardbank"] = new[] { "SBZAZAJJ" },
            ["STANDARD_BANK"] = new[] { "SBZAZAJJ" },
            ["SBZA"] = new[] { "SBZAZAJJ" },
            ["SARB"] = new[] { "SARBZAJP" },
            ["SARBZAJP"] = new[] { "SARBZAJP" },
            ["RESBANK"] = new[] { "SARBZAJP" },
        };

    private static string[]? InstitutionPrefixesFor(string connectorId) =>
        ConnectorInstitutionPrefixes.TryGetValue(connectorId, out var prefixes) ? prefixes : null;

    private static bool ContainsPrefix(string? value, string[] prefixes) =>
        !string.IsNullOrWhiteSpace(value)
        && prefixes.Any(p => value.Contains(p, StringComparison.OrdinalIgnoreCase));

    private static bool CoreLedgerMatchesConnector(CoreLedgerAccount account, string[] prefixes) =>
        ContainsPrefix(account.SwiftCode, prefixes)
        || ContainsPrefix(account.AccountNumber, prefixes)
        || ContainsPrefix(account.AccountId, prefixes)
        || ContainsPrefix(account.Iban, prefixes);

    private static bool DiscoveredMatchesConnector(DiscoveredAccount account, string[] prefixes) =>
        ContainsPrefix(account.BicSwift, prefixes)
        || ContainsPrefix(account.AccountNumber, prefixes)
        || ContainsPrefix(account.AccountId, prefixes)
        || ContainsPrefix(account.Iban, prefixes);

    /// <summary>
    /// Candidate KoreNet.Posting vault ids for a CoreLedger account: the account number
    /// itself when it is a vault id, then the IBAN-keyed client-account vault convention
    /// (&lt;prefix&gt;-TENANT-ACC-&lt;iban&gt;) for each of the connector's institution prefixes.
    /// </summary>
    private static IEnumerable<string> PostingVaultCandidates(
        CoreLedgerAccount account, string[]? prefixes)
    {
        if (!string.IsNullOrWhiteSpace(account.AccountNumber)
            && account.AccountNumber.Contains("-TENANT", StringComparison.OrdinalIgnoreCase))
            yield return account.AccountNumber;
        if (!string.IsNullOrWhiteSpace(account.AccountId)
            && account.AccountId.Contains("-TENANT", StringComparison.OrdinalIgnoreCase))
            yield return account.AccountId;
        if (account.Metadata != null
            && account.Metadata.TryGetValue("vaultId", out var boundVault)
            && !string.IsNullOrWhiteSpace(boundVault))
            yield return boundVault;
        if (!string.IsNullOrWhiteSpace(account.Iban) && prefixes != null)
        {
            var iban = account.Iban.Replace(" ", string.Empty).ToUpperInvariant();
            foreach (var prefix in prefixes)
                yield return $"{prefix}-TENANT-ACC-{iban}";
        }
    }

    /// <summary>
    /// Resolve every KoreNet.Posting vault that could back an account id for this connector:
    /// direct vault ids, CoreLedger account bindings, and IBAN-shaped raw account ids.
    /// </summary>
    private IEnumerable<string> ResolvePostingVaults(string connectorId, string accountId)
    {
        var key = accountId.Trim();
        var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var prefixes = InstitutionPrefixesFor(connectorId);

        if (key.Contains("-TENANT", StringComparison.OrdinalIgnoreCase))
        {
            seen.Add(key);
            yield return key;
        }
        if (prefixes != null
            && prefixes.Any(p => key.StartsWith(p, StringComparison.OrdinalIgnoreCase))
            && seen.Add(key))
            yield return key;

        var account = _fabricCatalog.FindAccount(key);
        if (account != null)
        {
            foreach (var vaultId in PostingVaultCandidates(account, prefixes))
                if (seen.Add(vaultId))
                    yield return vaultId;
        }

        // Institution posting vaults follow the <prefix>-TENANT-ACC-<accountId>
        // convention for short ledger account ids as well as IBANs, so resolve
        // the convention for any safe account id, not just IBAN-shaped ones.
        var normalized = key.Replace(" ", string.Empty).ToUpperInvariant();
        if (prefixes != null
            && !normalized.Contains("-TENANT", StringComparison.Ordinal)
            && normalized.Length is >= 3 and <= 64
            && normalized.All(c => char.IsLetterOrDigit(c) || c is '-' or '_'))
        {
            foreach (var prefix in prefixes)
            {
                var vaultId = $"{prefix}-TENANT-ACC-{normalized}";
                if (seen.Add(vaultId))
                    yield return vaultId;
            }
        }
    }

    /// <summary>All KoreNet.Posting vault ids attributable to this connector's institution.</summary>
    private async Task<List<string>> ConnectorPostingVaultsAsync(string connectorId, CancellationToken ct)
    {
        var prefixes = InstitutionPrefixesFor(connectorId);
        var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var vaults = new List<string>();
        foreach (var account in _fabricCatalog.GetAccounts())
        {
            if (prefixes != null && !CoreLedgerMatchesConnector(account, prefixes))
                continue;
            foreach (var vaultId in PostingVaultCandidates(account, prefixes))
                if (seen.Add(vaultId))
                    vaults.Add(vaultId);
        }

        // The fabric vault registry names institution posting vaults with the
        // institution prefix (SARBZAJP-TENANT-ACC-*, SBZAZAJJ-TENANT-ACC-*).
        // Enumerate it so posting lookups can scan real vault histories even
        // when no CoreLedger account binds a vault for this connector.
        try
        {
            var registered = await _vaultHandler.GetAllVaultsAsync();
            foreach (var vault in registered)
            {
                ct.ThrowIfCancellationRequested();
                if (prefixes != null
                    && !prefixes.Any(p => vault.VaultId.Contains(p, StringComparison.OrdinalIgnoreCase)))
                    continue;
                if (!string.IsNullOrWhiteSpace(vault.VaultId) && seen.Add(vault.VaultId))
                    vaults.Add(vault.VaultId);
            }
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            _logger.LogWarning(ex,
                "Vault registry enumeration unavailable for posting-status scan {ConnectorId}", connectorId);
        }
        return vaults;
    }

    private async Task<LedgerStateResult?> TryPostingBalanceAsync(
        string vaultId, DateTime asOf, CancellationToken ct)
    {
        try
        {
            var client = _httpClientFactory.CreateClient(nameof(ConnectorInstitutionalCatalog));
            using var response = await client.GetAsync(
                $"{PostingBaseUrl}/api/Posting/balance/{Uri.EscapeDataString(vaultId)}/{PostingEpochId}", ct);
            if (!response.IsSuccessStatusCode) return null;
            var json = await response.Content.ReadAsStringAsync(ct);
            using var doc = JsonDocument.Parse(json);
            var root = doc.RootElement;
            if (!root.TryGetProperty("availableBalance", out var bal)) return null;
            var balance = bal.GetDecimal();
            var currency = root.TryGetProperty("currency", out var c) ? c.GetString() ?? "EUR" : "EUR";
            return new LedgerStateResult(
                true, vaultId, balance, balance, balance, 0m, currency, asOf, DateTime.UtcNow);
        }
        catch (Exception ex)
        {
            _logger.LogDebug(ex, "Posting balance lookup failed for vault {VaultId}", vaultId);
            return null;
        }
    }

    public async Task<List<DiscoveredAccount>> DiscoverAccountsAsync(
        AccountDiscoveryRequest request,
        string connectorId,
        CancellationToken ct = default)
    {
        var accounts = new Dictionary<string, DiscoveredAccount>(StringComparer.OrdinalIgnoreCase);
        var coreLedgerById = new Dictionary<string, CoreLedgerAccount>(StringComparer.OrdinalIgnoreCase);
        var connectorPrefixes = InstitutionPrefixesFor(connectorId);

        foreach (var coreLedger in _fabricCatalog.GetAccounts())
        {
            if (connectorPrefixes != null && !CoreLedgerMatchesConnector(coreLedger, connectorPrefixes))
                continue;
            coreLedgerById[coreLedger.AccountId] = coreLedger;
            accounts[coreLedger.AccountId] = new DiscoveredAccount(
                coreLedger.AccountId,
                coreLedger.AccountNumber,
                coreLedger.AccountType,
                coreLedger.Currency,
                null,
                coreLedger.AccountHolder,
                coreLedger.SwiftCode,
                coreLedger.Iban,
                null,
                null,
                null,
                coreLedger.Status,
                new Dictionary<string, object> { ["connectorId"] = connectorId, ["source"] = "CoreLedger" });
        }

        try
        {
            var vaults = await _vaultHandler.GetAllVaultsAsync();
            foreach (var vault in vaults)
            {
                if (connectorPrefixes != null
                    && !connectorPrefixes.Any(p => vault.VaultId.Contains(p, StringComparison.OrdinalIgnoreCase)))
                    continue;
                accounts[vault.VaultId] = new DiscoveredAccount(
                    vault.VaultId,
                    vault.VaultId,
                    DetermineAccountType(vault.VaultName),
                    vault.Currency,
                    null,
                    vault.VaultName,
                    null,
                    null,
                    (decimal?)vault.Balance,
                    (decimal?)vault.Balance,
                    vault.CreatedAt,
                    "ACTIVE",
                    new Dictionary<string, object> { ["connectorId"] = connectorId, ["source"] = "Vault" });
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Vault enumeration unavailable for connector gateway {ConnectorId}", connectorId);
        }

        // Populate real KoreNet.Posting balances for CoreLedger accounts that are bound
        // to posting vaults (e.g. ABN AMRO IBAN client accounts and the tenant nostro).
        var asOfNow = DateTime.UtcNow;
        foreach (var (accountId, coreLedger) in coreLedgerById)
        {
            if (!accounts.TryGetValue(accountId, out var discovered)
                || discovered.AvailableBalance != null)
                continue;
            foreach (var vaultId in PostingVaultCandidates(coreLedger, connectorPrefixes))
            {
                var state = await TryPostingBalanceAsync(vaultId, asOfNow, ct);
                if (state == null)
                    continue;
                accounts[accountId] = discovered with
                {
                    AvailableBalance = state.AvailableBalance,
                    BookBalance = state.BookBalance,
                    LastActivityDate = state.LastUpdated
                };
                break;
            }
        }

        var results = accounts.Values.ToList();
        if (!string.IsNullOrWhiteSpace(request.InstitutionId)
            && !request.InstitutionId.Equals("ALL", StringComparison.OrdinalIgnoreCase))
        {
            results = results.Where(a =>
                    a.AccountName?.Contains(request.InstitutionId, StringComparison.OrdinalIgnoreCase) == true
                    || a.AccountId.Contains(request.InstitutionId, StringComparison.OrdinalIgnoreCase)
                    || a.BicSwift?.Contains(request.InstitutionId, StringComparison.OrdinalIgnoreCase) == true)
                .ToList();
        }

        if (!string.IsNullOrWhiteSpace(request.Currency))
        {
            results = results.Where(a =>
                a.Currency.Equals(request.Currency, StringComparison.OrdinalIgnoreCase)).ToList();
        }

        if (!string.IsNullOrWhiteSpace(request.AccountType))
        {
            results = results.Where(a =>
                a.AccountType.Equals(request.AccountType, StringComparison.OrdinalIgnoreCase)).ToList();
        }

        return results.Take(request.MaxResults).ToList();
    }

    public async Task<List<CoreBankingTransaction>> GetTransactionsAsync(
        string connectorId,
        string accountId,
        DateTime fromDate,
        DateTime toDate,
        CancellationToken ct = default)
    {
        // Real transaction history sourced from the KoreNet.Posting vault ledger.
        var transactions = new List<CoreBankingTransaction>();
        foreach (var vaultId in ResolvePostingVaults(connectorId, accountId))
        {
            var entries = await TryPostingHistoryAsync(vaultId, ct);
            if (entries == null)
                continue;
            foreach (var e in entries)
            {
                var postedAt = e.PostedAtUtc;
                if (postedAt < fromDate || postedAt > toDate)
                    continue;
                transactions.Add(new CoreBankingTransaction(
                    e.TransactionId ?? e.PostingId,
                    accountId,
                    e.Type == 0 ? "DEBIT" : e.Type == 1 ? "CREDIT" : "UNKNOWN",
                    e.Amount,
                    e.Currency,
                    postedAt,
                    postedAt,
                    e.ExternalReference,
                    e.CounterpartyVaultId,
                    null,
                    null,
                    e.Narrative,
                    null,
                    "POSTED",
                    e.Narrative,
                    new Dictionary<string, object>
                    {
                        ["postingId"] = e.PostingId,
                        ["vaultId"] = e.VaultId,
                        ["postedBy"] = e.PostedBy ?? string.Empty,
                        ["auditHash"] = e.Hash ?? string.Empty,
                    }));
            }
        }
        return transactions
            .OrderByDescending(t => t.BookingDate)
            .ToList();
    }

    public async Task<LedgerStateResult?> GetLedgerStateAsync(
        string connectorId,
        string accountId,
        DateTime? asOfDate,
        CancellationToken ct = default)
    {
        // Real balance sourced from the KoreNet vault ledger (no stub / no mock).
        var asOfUtc = asOfDate ?? DateTime.UtcNow;
        LedgerStateResult? firstHit = null;
        try
        {
            var vaults = await _vaultHandler.GetAllVaultsAsync();
            var vault = vaults.FirstOrDefault(v =>
                v.VaultId.Equals(accountId, StringComparison.OrdinalIgnoreCase));
            if (vault != null)
            {
                var balance = (decimal)vault.Balance;
                firstHit = new LedgerStateResult(
                    true,
                    vault.VaultId,
                    balance,
                    balance,
                    balance,
                    0m,
                    vault.Currency,
                    asOfUtc,
                    DateTime.UtcNow);
                if (balance != 0)
                    return firstHit;
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Vault balance lookup failed for connector ledger state {AccountId}", accountId);
        }

        // KoreNet.Posting vault backing (direct vault id, IBAN-keyed client account,
        // or CoreLedger-bound account such as ABN AMRO). A zero-balance vault can
        // shadow the real backing vault (e.g. an auto-created empty ABN-NOSTRO-TENANT
        // in front of ABNANL2A-TENANT), so prefer the first non-zero position.
        var account = _fabricCatalog.FindAccount(accountId);
        var candidates = ResolvePostingVaults(connectorId, accountId);
        if (account != null)
            candidates = candidates.Concat(PostingVaultCandidates(account, InstitutionPrefixesFor(connectorId)));
        foreach (var candidate in candidates.Distinct(StringComparer.OrdinalIgnoreCase))
        {
            var postingState = await TryPostingBalanceAsync(candidate, asOfUtc, ct);
            if (postingState == null)
                continue;
            if (postingState.AvailableBalance != 0)
                return postingState;
            firstHit ??= postingState;
        }
        if (firstHit != null)
            return firstHit;

        if (account == null)
            return null;

        // CoreLedger-configured account with no paired vault balance source.
        return new LedgerStateResult(
            true,
            account.AccountId,
            0,
            0,
            null,
            null,
            account.Currency,
            asOfUtc,
            DateTime.UtcNow);
    }

    public async Task<LedgerStateResult?> ResolveAccountBalanceAsync(
        string accountId, CancellationToken ct = default)
    {
        // Account-level balance resolution: find the KoreNet.Posting vault that backs
        // this account and return its ledger state. Skips the fabric-vault branch so
        // callers enumerating many accounts do not pay a vault enumeration per call.
        var account = _fabricCatalog.FindAccount(accountId);
        if (account == null)
            return null;

        var asOfUtc = DateTime.UtcNow;
        LedgerStateResult? firstHit = null;
        foreach (var connectorId in ConnectorInstitutionPrefixes.Keys)
        {
            var prefixes = InstitutionPrefixesFor(connectorId);
            if (prefixes == null || !CoreLedgerMatchesConnector(account, prefixes))
                continue;

            var candidates = ResolvePostingVaults(connectorId, accountId)
                .Concat(PostingVaultCandidates(account, prefixes));
            foreach (var vaultId in candidates.Distinct(StringComparer.OrdinalIgnoreCase))
            {
                var state = await TryPostingBalanceAsync(vaultId, asOfUtc, ct);
                if (state == null)
                    continue;
                // A zero-balance vault can shadow the real backing vault (e.g. an
                // auto-created empty ABN-NOSTRO-TENANT in front of ABNANL2A-TENANT),
                // so keep scanning and prefer the first non-zero position.
                if (state.AvailableBalance != 0)
                    return state;
                firstHit ??= state;
            }
        }
        return firstHit;
    }

    // ── KoreNet.Posting transport ──────────────────────────────────────────

    private async Task<(bool ok, JsonElement body, string error)> PostingCallAsync(
        HttpMethod method, string pathAndQuery, object? payload = null, CancellationToken ct = default)
    {
        try
        {
            var client = _httpClientFactory.CreateClient(nameof(ConnectorInstitutionalCatalog));
            using var request = new HttpRequestMessage(method, $"{PostingBaseUrl}{pathAndQuery}");
            if (payload != null)
            {
                request.Content = new StringContent(
                    JsonSerializer.Serialize(payload), System.Text.Encoding.UTF8, "application/json");
            }
            using var response = await client.SendAsync(request, ct);
            var text = await response.Content.ReadAsStringAsync(ct);
            JsonElement body = default;
            if (!string.IsNullOrWhiteSpace(text))
            {
                try { body = JsonDocument.Parse(text).RootElement.Clone(); }
                catch (JsonException) { }
            }
            return (response.IsSuccessStatusCode, body,
                response.IsSuccessStatusCode ? string.Empty : $"HTTP {(int)response.StatusCode}: {text[..Math.Min(text.Length, 300)]}");
        }
        catch (Exception ex)
        {
            _logger.LogDebug(ex, "Posting call failed: {Method} {Path}", method, pathAndQuery);
            return (false, default, ex.Message);
        }
    }

    private sealed record PostingHistoryEntry(
        string PostingId,
        string VaultId,
        string? TransactionId,
        int Type,
        decimal Amount,
        string Currency,
        DateTime PostedAtUtc,
        string? PostedBy,
        string? Narrative,
        string? CounterpartyVaultId,
        string? ExternalReference,
        string? Hash);

    private async Task<List<PostingHistoryEntry>?> TryPostingHistoryAsync(
        string vaultId, CancellationToken ct)
    {
        var (ok, body, _) = await PostingCallAsync(HttpMethod.Get,
            $"/api/Posting/history?vaultId={Uri.EscapeDataString(vaultId)}&epochId={Uri.EscapeDataString(PostingEpochId)}&limit=1000",
            ct: ct);
        if (!ok || body.ValueKind != JsonValueKind.Object
            || !body.TryGetProperty("entries", out var entries)
            || entries.ValueKind != JsonValueKind.Array)
            return null;

        var result = new List<PostingHistoryEntry>();
        foreach (var e in entries.EnumerateArray())
        {
            DateTime postedAt;
            try
            {
                postedAt = e.TryGetProperty("postedAtUtc", out var p)
                    ? p.GetDateTime()
                    : DateTime.MinValue;
            }
            catch { postedAt = DateTime.MinValue; }
            result.Add(new PostingHistoryEntry(
                e.TryGetProperty("postingId", out var pid) ? pid.GetString() ?? string.Empty : string.Empty,
                e.TryGetProperty("vaultId", out var vid) ? vid.GetString() ?? vaultId : vaultId,
                e.TryGetProperty("transactionId", out var tid) ? tid.GetString() : null,
                e.TryGetProperty("type", out var t) && t.TryGetInt32(out var ti) ? ti : -1,
                e.TryGetProperty("amount", out var a) && a.TryGetDecimal(out var ad) ? ad : 0m,
                e.TryGetProperty("currency", out var c) ? c.GetString() ?? "EUR" : "EUR",
                postedAt,
                e.TryGetProperty("postedBy", out var pb) ? pb.GetString() : null,
                e.TryGetProperty("narrative", out var n) ? n.GetString() : null,
                e.TryGetProperty("counterpartyVaultId", out var cp) ? cp.GetString() : null,
                e.TryGetProperty("externalReference", out var er) ? er.GetString() : null,
                e.TryGetProperty("hash", out var h) ? h.GetString() : null));
        }
        return result;
    }

    private async Task<PostingHistoryEntry?> FindPostingAsync(
        string connectorId, string transactionId, CancellationToken ct)
    {
        // Direct posting-id lookup first.
        var (directOk, direct, _) = await PostingCallAsync(HttpMethod.Get,
            $"/api/Posting/{Uri.EscapeDataString(transactionId)}", ct: ct);
        if (directOk && direct.ValueKind == JsonValueKind.Object
            && direct.TryGetProperty("postingId", out _))
        {
            return new PostingHistoryEntry(
                direct.TryGetProperty("postingId", out var pid) ? pid.GetString() ?? string.Empty : string.Empty,
                direct.TryGetProperty("vaultId", out var vid) ? vid.GetString() ?? string.Empty : string.Empty,
                direct.TryGetProperty("transactionId", out var tid) ? tid.GetString() : null,
                direct.TryGetProperty("type", out var t) && t.TryGetInt32(out var ti) ? ti : -1,
                direct.TryGetProperty("amount", out var a) && a.TryGetDecimal(out var ad) ? ad : 0m,
                direct.TryGetProperty("currency", out var c) ? c.GetString() ?? "EUR" : "EUR",
                direct.TryGetProperty("postedAtUtc", out var p) && p.TryGetDateTime(out var dt) ? dt : DateTime.MinValue,
                direct.TryGetProperty("postedBy", out var pb) ? pb.GetString() : null,
                direct.TryGetProperty("narrative", out var n) ? n.GetString() : null,
                direct.TryGetProperty("counterpartyVaultId", out var cp) ? cp.GetString() : null,
                direct.TryGetProperty("externalReference", out var er) ? er.GetString() : null,
                direct.TryGetProperty("hash", out var h) ? h.GetString() : null);
        }

        // Fall back to scanning this connector's posting vault histories for the
        // transactionId / externalReference.
        foreach (var vaultId in await ConnectorPostingVaultsAsync(connectorId, ct))
        {
            var entries = await TryPostingHistoryAsync(vaultId, ct);
            if (entries == null)
                continue;
            var match = entries.FirstOrDefault(e =>
                string.Equals(e.TransactionId, transactionId, StringComparison.OrdinalIgnoreCase)
                || string.Equals(e.ExternalReference, transactionId, StringComparison.OrdinalIgnoreCase)
                || string.Equals(e.PostingId, transactionId, StringComparison.OrdinalIgnoreCase));
            if (match != null)
                return match;
        }
        return null;
    }

    public async Task<PostingStatusResult?> GetPostingStatusAsync(
        string connectorId, string transactionId, CancellationToken ct = default)
    {
        var entry = await FindPostingAsync(connectorId, transactionId, ct);
        if (entry == null)
            return null;
        return new PostingStatusResult(
            true,
            entry.TransactionId ?? entry.PostingId,
            PostingStates.POSTED,
            entry.PostedAtUtc == DateTime.MinValue ? null : entry.PostedAtUtc,
            entry.PostedAtUtc == DateTime.MinValue ? null : entry.PostedAtUtc,
            entry.Amount,
            entry.Currency,
            null,
            null,
            new Dictionary<string, object>
            {
                ["postingId"] = entry.PostingId,
                ["vaultId"] = entry.VaultId,
                ["direction"] = entry.Type == 0 ? "DEBIT" : entry.Type == 1 ? "CREDIT" : "UNKNOWN",
                ["auditHash"] = entry.Hash ?? string.Empty,
            });
    }

    public async Task<NostroQueryResult?> GetNostroAsync(
        string connectorId, string nostroAccountId, DateTime? asOfDate, CancellationToken ct = default)
    {
        // Resolve the nostro vault for this account id.
        string? vaultId = null;
        foreach (var candidate in ResolvePostingVaults(connectorId, nostroAccountId))
        {
            var (ok, _, _) = await PostingCallAsync(HttpMethod.Get,
                $"/api/Posting/balance/{Uri.EscapeDataString(candidate)}/{Uri.EscapeDataString(PostingEpochId)}", ct: ct);
            if (ok) { vaultId = candidate; break; }
        }
        // Also allow the connector's primary nostro vault when the id is account-shaped.
        if (vaultId == null)
        {
            var account = _fabricCatalog.FindAccount(nostroAccountId);
            if (account != null)
            {
                foreach (var candidate in PostingVaultCandidates(
                             account, InstitutionPrefixesFor(connectorId)))
                {
                    var (ok, _, _) = await PostingCallAsync(HttpMethod.Get,
                        $"/api/Posting/balance/{Uri.EscapeDataString(candidate)}/{Uri.EscapeDataString(PostingEpochId)}", ct: ct);
                    if (ok) { vaultId = candidate; break; }
                }
            }
        }
        if (vaultId == null)
            return null;

        var (balOk, bal, balErr) = await PostingCallAsync(HttpMethod.Get,
            $"/api/Posting/balance/{Uri.EscapeDataString(vaultId)}/{Uri.EscapeDataString(PostingEpochId)}", ct: ct);
        if (!balOk || bal.ValueKind != JsonValueKind.Object)
            return null;

        var closing = bal.TryGetProperty("availableBalance", out var cb) ? cb.GetDecimal() : 0m;
        var currency = bal.TryGetProperty("currency", out var cc) ? cc.GetString() ?? "EUR" : "EUR";

        var movements = new List<NostroMovement>();
        decimal net = 0m;
        var entries = await TryPostingHistoryAsync(vaultId, ct);
        if (entries != null)
        {
            foreach (var e in entries.OrderByDescending(x => x.PostedAtUtc))
            {
                var direction = e.Type == 0 ? "DEBIT" : e.Type == 1 ? "CREDIT" : "UNKNOWN";
                var signed = e.Type == 0 ? -e.Amount : e.Amount;
                net += signed;
                movements.Add(new NostroMovement(
                    e.PostingId,
                    e.Amount,
                    direction,
                    e.PostedAtUtc,
                    e.ExternalReference,
                    null,
                    e.Narrative));
            }
        }

        return new NostroQueryResult(
            true,
            nostroAccountId,
            closing - net,
            closing,
            0m,
            0m,
            currency,
            asOfDate ?? DateTime.UtcNow,
            movements);
    }

    public async Task<bool> CheckHealthAsync(string connectorId, CancellationToken ct = default)
    {
        var (ok, _, _) = await PostingCallAsync(HttpMethod.Get, "/health", ct: ct);
        return ok;
    }

    public async Task<PostingExecutionResult?> ExecutePostingAsync(
        string connectorId, PostingExecutionRequest request, CancellationToken ct = default)
    {
        var postingType = (request.PostingType ?? string.Empty).Trim();
        int type;
        if (postingType.Contains("DEBIT", StringComparison.OrdinalIgnoreCase)) type = 0;
        else if (postingType.Contains("CREDIT", StringComparison.OrdinalIgnoreCase)) type = 1;
        else return new PostingExecutionResult(false, null, PostingStates.REJECTED, null,
            $"Unsupported PostingType '{request.PostingType}'", "INVALID_POSTING_TYPE");

        // ── Payment-identity binding + duplicate-execution guard (W6) ──
        // This catalog is the posting boundary for the OB gateway institutional
        // fallback (api/v1/gateway/core-banking/{id}/api/v1/postings/execute).
        // Bind every posting to (paymentId, instructionHash) and refuse a second
        // execution of the same identity + instruction. The guard identity is
        // namespaced ("#institutional") so a posting that arrived THROUGH a
        // connector (which already holds the un-namespaced identity in-flight)
        // is not falsely denied when it falls back here; direct OB-gateway
        // callers are still deduped among themselves.
        var identity = CoreBankingTruthGuards.ResolvePostingIdentity(request);
        if (!CoreBankingTruthGuards.TryBindPaymentIdentity(identity, out var identityConflict))
        {
            _logger.LogWarning("Posting execute rejected on connector {ConnectorId}: {Conflict}", connectorId, identityConflict);
            return new PostingExecutionResult(false, null, PostingStates.REJECTED, null,
                identityConflict, "PAYMENT_IDENTITY_CONFLICT");
        }

        var executionId = !string.IsNullOrWhiteSpace(identity.ExecutionId)
            ? identity.ExecutionId.Trim()
            : $"CBEXEC-{Guid.NewGuid():N}";

        var guardIdentity = new PaymentExecutionIdentity(
            $"{identity.PaymentId}#institutional", identity.InstructionHash);
        var execGate = await CoreBankingTruthGuards.DuplicateExecutions.TryBeginAsync(
            guardIdentity, executionId, $"institutional-catalog:{connectorId}", ct);
        if (!execGate.Granted)
        {
            _logger.LogWarning("Posting execute blocked by duplicate-execution guard on connector {ConnectorId}: {Code}",
                connectorId, execGate.Code);
            return new PostingExecutionResult(false, null, PostingStates.REJECTED, null,
                $"Posting blocked by duplicate-execution guard: {execGate.Code} — {execGate.Detail}",
                execGate.Code);
        }

        // Deterministic transaction id: correlate the ledger posting back to the
        // payment identity instead of minting an un-correlatable GUID. The
        // DR/CR suffix is appended below as before.
        var transactionId = !string.IsNullOrWhiteSpace(request.Uetr) ? request.Uetr
            : !string.IsNullOrWhiteSpace(request.PaymentId) ? request.PaymentId
            : !string.IsNullOrWhiteSpace(request.BookingInstructionId) ? request.BookingInstructionId
            : !string.IsNullOrWhiteSpace(request.Reference) ? request.Reference
            : $"CBP-{identity.InstructionHash[..Math.Min(24, identity.InstructionHash.Length)]}";

        string? lastError = null;
        var attempted = false;
        var account = _fabricCatalog.FindAccount(request.AccountId);
        var candidates = ResolvePostingVaults(connectorId, request.AccountId)
            .Concat(account != null
                ? PostingVaultCandidates(account, InstitutionPrefixesFor(connectorId))
                : Enumerable.Empty<string>())
            .Distinct(StringComparer.OrdinalIgnoreCase);

        try
        {
        foreach (var vaultId in candidates)
        {
            attempted = true;
            var payload = new
            {
                vaultId,
                epochId = PostingEpochId,
                transactionId = $"{transactionId}-{(type == 0 ? "DR" : "CR")}",
                type,
                amount = request.Amount,
                currency = request.Currency,
                postedBy = $"connector-{connectorId}",
                narrative = request.RemittanceInfo ?? request.Reference,
                counterpartyVaultId = request.CounterpartyAccount,
                externalReference = transactionId,
                paymentId = identity.PaymentId,
                instructionHash = identity.InstructionHash,
                executionId
            };
            var (ok, body, error) = await PostingCallAsync(
                HttpMethod.Post, "/api/Posting/apply", payload, ct);
            if (ok)
            {
                var postingId = body.ValueKind == JsonValueKind.Object
                    && body.TryGetProperty("postingId", out var pid) ? pid.GetString() : null;
                await CoreBankingTruthGuards.DuplicateExecutions.MarkCompletedAsync(
                    executionId, postingId ?? transactionId, CancellationToken.None);
                return new PostingExecutionResult(true, postingId ?? transactionId,
                    PostingStates.POSTED, DateTime.UtcNow, null, null);
            }
            lastError = error;
            _logger.LogWarning("Posting execute rejected on vault {VaultId}: {Error}", vaultId, error);
        }

        await CoreBankingTruthGuards.DuplicateExecutions.MarkFailedAsync(executionId, CancellationToken.None);
        if (!attempted)
            return null; // no posting backend for this connector/account

        return new PostingExecutionResult(false, null, PostingStates.REJECTED, null,
            lastError ?? "Posting rejected", "POSTING_REJECTED");
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            await MarkCatalogPostingIndeterminateAsync(executionId);
            throw;
        }
        catch (Exception)
        {
            // Ambiguous outcome around the posting call — fail closed as
            // indeterminate so a retry cannot double-post.
            await MarkCatalogPostingIndeterminateAsync(executionId);
            throw;
        }
    }

    private static async Task MarkCatalogPostingIndeterminateAsync(string executionId)
    {
        try
        {
            await CoreBankingTruthGuards.DuplicateExecutions.MarkIndeterminateAsync(executionId, CancellationToken.None);
        }
        catch
        {
            // Guard bookkeeping must never mask the original posting failure.
        }
    }

    public async Task<ArtifactRetrievalResult> GetArtifactsAsync(
        string connectorId, string transactionId, CancellationToken ct = default)
    {
        // No artifact store is wired for institutional connectors; verify the
        // transaction exists on the posting ledger, then honestly report none held.
        var status = await GetPostingStatusAsync(connectorId, transactionId, ct);
        if (status == null || !status.Success)
        {
            return new ArtifactRetrievalResult(false, new List<BankingArtifact>(),
                "Transaction not found on institutional ledger");
        }
        return new ArtifactRetrievalResult(true, new List<BankingArtifact>(), null);
    }

    private static string DetermineAccountType(string vaultName)
    {
        var lower = vaultName.ToLowerInvariant();
        if (lower.Contains("treasury")) return "TREASURY";
        if (lower.Contains("operational") || lower.Contains("operating")) return "OPERATIONAL";
        if (lower.Contains("nostro")) return "NOSTRO";
        if (lower.Contains("vostro")) return "VOSTRO";
        if (lower.Contains("escrow")) return "ESCROW";
        if (lower.Contains("settlement")) return "SETTLEMENT";
        return "INSTITUTIONAL";
    }
}
