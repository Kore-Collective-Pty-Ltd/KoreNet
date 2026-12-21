using Common.Fabric.Audit;
using Common.Fabric.Security;
using CoreBanking.Connectors.Module.Abstractions;
using CoreBanking.Connectors.Module.Services;
using KORS.GoLive.Module.Models;
using MessagingRail.Adapters.Module.Abstractions;
using Microsoft.Extensions.Logging;
using System.Text.Json;

namespace KORS.GoLive.Module.Services;

/// <summary>
/// Section 5 — Global Transaction Discovery.
/// Searches historical window GenesisTimestamp → Present.
/// Discovers transactions from all sources and indexes into GlobalTransactionDiscoveryIndex.
/// </summary>
public interface IGlobalTransactionDiscoveryService
{
    Task<GlobalTransactionDiscoveryIndex> DiscoverAllTransactionsAsync(
        DateTime genesisTimestamp, CancellationToken ct = default);
}

public class GlobalTransactionDiscoveryService : IGlobalTransactionDiscoveryService
{
    private readonly IConnectorRegistryService _connectorRegistry;
    private readonly IEnumerable<IMessagingRailAdapter> _railAdapters;
    private readonly ILickSigner _lickSigner;
    private readonly IAuditTrail _auditTrail;
    private readonly ILogger<GlobalTransactionDiscoveryService> _logger;
    private readonly HttpClient _httpClient;
    private readonly Microsoft.Extensions.Configuration.IConfiguration _config;

    public GlobalTransactionDiscoveryService(
        IConnectorRegistryService connectorRegistry,
        IEnumerable<IMessagingRailAdapter> railAdapters,
        ILickSigner lickSigner,
        IAuditTrail auditTrail,
        ILogger<GlobalTransactionDiscoveryService> logger,
        HttpClient httpClient,
        Microsoft.Extensions.Configuration.IConfiguration config)
    {
        _connectorRegistry = connectorRegistry;
        _railAdapters = railAdapters;
        _lickSigner = lickSigner;
        _auditTrail = auditTrail;
        _logger = logger;
        _httpClient = httpClient;
        _config = config;
    }

    public async Task<GlobalTransactionDiscoveryIndex> DiscoverAllTransactionsAsync(
        DateTime genesisTimestamp, CancellationToken ct = default)
    {
        _logger.LogInformation("[SECTION 5] Starting global transaction discovery from {Genesis} to present",
            genesisTimestamp);

        var cutoff = DateTime.UtcNow;
        var transactionsBySource = new Dictionary<string, long>();
        var transactionsByRail = new Dictionary<string, long>();
        var transactionsByCorridor = new Dictionary<string, long>();
        long totalIndexed = 0;

        // 1. Discover from rail messages via messaging adapters
        foreach (var adapter in _railAdapters)
        {
            try
            {
                // The messaging-rail gateway read contract rejects maxResults > 1000
                // (MessagingRailObApiGatewayService.ParseQuery). Requesting 50000 produced
                // HTTP 400 on every rail; adapters that EnsureSuccessStatusCode (e.g. PASA)
                // then failed the whole section closed.
                var query = new RailMessageQuery(
                    FromDate: genesisTimestamp,
                    ToDate: cutoff,
                    MaxResults: 1000);
                var messages = await adapter.QueryMessagesAsync(query, ct);
                transactionsByRail[adapter.RailName] = messages.Count;
                transactionsBySource[$"Rail_{adapter.AdapterId}"] = messages.Count;
                totalIndexed += messages.Count;
                _logger.LogInformation("[SECTION 5] Discovered {Count} transactions from rail {Rail}",
                    messages.Count, adapter.RailName);
            }
            catch (HttpRequestException ex)
            {
                _logger.LogError(ex, "[SECTION 5] Rail adapter {Rail} unreachable — FAIL CLOSED", adapter.RailName);
                throw new InvalidOperationException($"Rail adapter {adapter.RailName} unreachable during discovery.", ex);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[SECTION 5] Failed to discover transactions from rail {Rail}", adapter.RailName);
                throw; // FAIL CLOSED
            }
        }

        // 2. Discover from core ledgers via banking connectors
        var totalUnroutableAccounts = 0;
        foreach (var connector in _connectorRegistry.GetAllConnectors())
        {
            try
            {
                var accountResult = await connector.DiscoverAccountsAsync(
                    new AccountDiscoveryRequest("ALL", MaxResults: 10000), ct);
                if (!accountResult.Success)
                {
                    throw new InvalidOperationException(
                        $"Account discovery failed for core system {connector.SystemName}.");
                }

                long connectorTotal = 0;
                var unroutableAccounts = 0;
                foreach (var account in accountResult.Accounts)
                {
                    // The gateway read contract (CoreBankingReadPayloadValidator.IsApprovedRoute)
                    // rejects any path segment that decodes to '/', '\\', '%', '?', '#', ':' or
                    // whitespace/control. Account IDs that are composite KoreIDs such as
                    // "30082601/01140001-..." can never be expressed as a single path segment,
                    // so the gateway would return 503 COREBANKING-EVIDENCE-UNAVAILABLE.
                    // Skip those accounts with an explicit warning instead of failing the whole
                    // section — evidence for that account is unavailable, not fabricated.
                    // Routable accounts that fail retrieval still fail closed below.
                    var transactionRoute =
                        $"api/v1/accounts/{Uri.EscapeDataString(account.AccountId)}/transactions";
                    if (!CoreBankingReadPayloadValidator.IsApprovedRoute(transactionRoute))
                    {
                        unroutableAccounts++;
                        _logger.LogWarning(
                            "[SECTION 5] Skipping account {AccountId} on core system {System}: " +
                            "account ID is not expressible as a single gateway path segment; " +
                            "transaction evidence unavailable for this account.",
                            account.AccountId, connector.SystemName);
                        continue;
                    }

                    var txnResult = await connector.RetrieveTransactionsAsync(
                        new TransactionRetrievalRequest(account.AccountId, genesisTimestamp, cutoff), ct);
                    if (!txnResult.Success)
                    {
                        throw new InvalidOperationException(
                            $"Transaction retrieval failed for account {account.AccountId} on core system {connector.SystemName}.");
                    }

                    connectorTotal += txnResult.TotalCount;

                    // Track by corridor based on counterparty BIC
                    foreach (var txn in txnResult.Transactions)
                    {
                        var corridor = DetermineCorridorFromTransaction(txn);
                        transactionsByCorridor.TryGetValue(corridor, out var current);
                        transactionsByCorridor[corridor] = current + 1;
                    }
                }

                transactionsBySource[$"Core_{connector.ConnectorId}"] = connectorTotal;
                totalIndexed += connectorTotal;
                totalUnroutableAccounts += unroutableAccounts;
                _logger.LogInformation("[SECTION 5] Discovered {Count} transactions from core system {System} ({Skipped} unroutable accounts skipped)",
                    connectorTotal, connector.SystemName, unroutableAccounts);
            }
            catch (HttpRequestException ex)
            {
                _logger.LogError(ex, "[SECTION 5] Core system {System} unreachable — FAIL CLOSED", connector.SystemName);
                throw new InvalidOperationException($"Core system {connector.SystemName} unreachable during discovery.", ex);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[SECTION 5] Failed to discover transactions from core system {System}",
                    connector.SystemName);
                throw; // FAIL CLOSED
            }
        }

        // 3. Discover from GL ledgers, nostro statements, vault mirrors, liquidity engines
        var orchestratorUrl = _config["GoLiveEndpoints:KoreOrchestrator"]
            ?? _config["SystemEndpoints:KoreOrchestrator"]
            ?? Environment.GetEnvironmentVariable("KORE_ORCHESTRATOR_URL")
            ?? "http://kore-orchestrator:5010";

        var additionalSources = new[] { "gl-ledgers", "nostro-statements", "vault-mirrors", "liquidity-engines" };
        foreach (var source in additionalSources)
        {
            try
            {
                var response = await _httpClient.GetAsync(
                    $"{orchestratorUrl}/api/v1/discovery/{source}?from={genesisTimestamp:O}&to={cutoff:O}", ct);
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var sourceResult = JsonSerializer.Deserialize<SourceDiscoveryResult>(content,
                        new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                    if (sourceResult != null)
                    {
                        transactionsBySource[source] = sourceResult.TransactionCount;
                        totalIndexed += sourceResult.TransactionCount;
                        _logger.LogInformation("[SECTION 5] Discovered {Count} transactions from {Source}",
                            sourceResult.TransactionCount, source);
                    }
                }
                else
                {
                    throw new InvalidOperationException(
                        $"Discovery source {source} returned HTTP {response.StatusCode}.");
                }
            }
            catch (HttpRequestException ex)
            {
                _logger.LogError(ex, "[SECTION 5] Orchestrator unreachable for discovery/{Source} — FAIL CLOSED", source);
                throw new InvalidOperationException($"Orchestrator unreachable for discovery source {source}.", ex);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[SECTION 5] Failed to discover from {Source}", source);
                throw; // FAIL CLOSED
            }
        }

        // Sign the discovery index
        var indexPayload = JsonSerializer.Serialize(new { totalIndexed, transactionsBySource, cutoff });
        var lickSignature = _lickSigner.Sign(indexPayload, DateTimeOffset.UtcNow.ToUnixTimeSeconds());

        var index = new GlobalTransactionDiscoveryIndex(
            IndexId: $"GTDI-{DateTime.UtcNow:yyyyMMddHHmmss}",
            GenesisTimestamp: genesisTimestamp,
            CutoffTimestamp: cutoff,
            TotalTransactionsIndexed: totalIndexed,
            TransactionsBySource: transactionsBySource,
            TransactionsByRail: transactionsByRail,
            TransactionsByCorridor: transactionsByCorridor,
            CreatedAt: DateTime.UtcNow,
            LickSignature: lickSignature);

        if (index.TotalTransactionsIndexed <= 0)
        {
            throw new InvalidOperationException("Global transaction discovery completed with zero indexed transactions.");
        }

        await _auditTrail.LogAsync("GlobalTransactionDiscoveryComplete", new
        {
            index.IndexId,
            index.TotalTransactionsIndexed,
            UnroutableAccountsSkipped = totalUnroutableAccounts,
            Sources = transactionsBySource.Count,
            Rails = transactionsByRail.Count,
            Corridors = transactionsByCorridor.Count
        });

        _logger.LogInformation("[SECTION 5] Global transaction discovery complete: {Total} transactions indexed ({Unroutable} unroutable accounts skipped)",
            totalIndexed, totalUnroutableAccounts);
        return index;
    }

    private static string DetermineCorridorFromTransaction(CoreBankingTransaction txn)
    {
        if (!string.IsNullOrEmpty(txn.CounterpartyBic) && txn.CounterpartyBic.Length >= 8)
        {
            var countryCode = txn.CounterpartyBic.Substring(4, 2);
            return $"CORRIDOR_{countryCode}";
        }
        return "CORRIDOR_UNKNOWN";
    }

    private record SourceDiscoveryResult(long TransactionCount, string Source);
}
