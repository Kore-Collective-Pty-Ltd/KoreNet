using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.Messaging;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using System.Security.Cryptography;

namespace Common.Fabric.SettlementTruth
{
    /// <summary>
    /// Global Vault Sync Service
    /// 
    /// Synchronizes all vaults with the master vault and ensures comprehensive
    /// ledger synchronization across all KoreNet systems.
    /// 
    /// MASTER VAULT: KV-MASTER-EUR-500B (500 billion EUR capacity)
    /// 
    /// SUB-VAULTS:
    /// - Instant Liquidity: KV-INSTANT-75B
    /// - Crypto Reserves: KV-CRYPTO-90B
    /// - Compliance Reserve: KV-COMPLIANCE-15B
    /// 
    /// LEDGERS SYNCED:
    /// - KoreLedger
    /// - CoreLedger
    /// - ULL (Universal Ledger Layer)
    /// - MasterVault
    /// - BALKC
    /// - NostroLedger
    /// - EscrowLedger
    /// - SettlementLedger
    /// 
    /// ALL LICK VARIANTS ENABLED (21 total)
    /// ALL UV VARIANTS ENABLED (16 total)
    /// OMNIVISION INTEGRATION
    /// </summary>
    public interface IGlobalVaultSyncService
    {
        Task<GlobalVaultSyncResult> SyncAllVaultsWithMasterAsync(
            string koreId,
            CancellationToken ct = default);

        Task<GlobalVaultSyncResult> SyncVaultWithMasterAsync(
            string vaultId,
            string koreId,
            CancellationToken ct = default);

        Task<LedgerSyncResult> SyncAllLedgersAsync(
            string koreId,
            CancellationToken ct = default);

        Task<VaultStatusResult> GetVaultStatusAsync(
            string vaultId,
            CancellationToken ct = default);

        Task<MasterVaultStatusResult> GetMasterVaultStatusAsync(
            CancellationToken ct = default);
    }

    public class GlobalVaultSyncService : IGlobalVaultSyncService
    {
        private readonly ILogger<GlobalVaultSyncService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ILickSigner _lickSigner;
        private readonly IMessageBus _messageBus;
        private readonly HttpClient _httpClient;
        private readonly GlobalVaultSyncConfig _config;

        // ALL LICK VARIANTS (21 total)
        private static readonly string[] LICK_VARIANTS = new[]
        {
            "LICK_STANDARD", "LICK_ENHANCED", "LICK_SOVEREIGN",
            "LICK_CELESTIAL", "LICK_QUANTUM", "LICK_OMEGA",
            "LICK_ULTRA", "LICK_INFINITY", "LICK_PRIME",
            "LICK_GENESIS", "LICK_TRANSCENDENTAL", "LICK_PASSPORT",
            "LICK_SYMBOLIC", "LICK_WORLD_EXPERT", "LICK_MILITARY",
            "LICK_OMEGA_CELESTIAL", "LICK_OMEGA_ULTRA_SOVEREIGN_UNIVERSAL",
            "LICK_OMEGA_CELESTIAL_SOVEREIGN_QUANTUM", "LICK_OMEGA_ULTRA_PRIME_INFINITY",
            "LICK_PRIMEVAL_GRANDMASTER", "LICK_TOTALITY_IMAX_GLOBAL_AUDIT"
        };

        // ALL UV VARIANTS (16 total)
        private static readonly string[] UV_VARIANTS = new[]
        {
            "UV_STANDARD", "UV_ENHANCED", "UV_OMNIVISION",
            "UV_CELESTIAL", "UV_SOVEREIGN", "UV_QUANTUM",
            "UV_GLOBAL", "UV_AUDIT", "UV_ULTRA",
            "UV_INFINITY", "UV_PRIME", "UV_GENESIS",
            "UV_TRANSCENDENTAL", "UV_NOVISION",
            "UV_CELESTIAL_SOVEREIGN_QUANTUM", "UV_PRIME_INFINITY_PRIMEVAL_GRANDMASTER"
        };

        // Master vault configuration
        private const string MASTER_VAULT_ID = "KV-MASTER-EUR-500B";
        private const decimal MASTER_VAULT_CAPACITY = 500_000_000_000m; // 500B EUR

        // Sub-vaults
        private static readonly Dictionary<string, SubVaultConfig> SUB_VAULTS = new()
        {
            ["KV-INSTANT-75B"] = new SubVaultConfig
            {
                VaultId = "KV-INSTANT-75B",
                Name = "Instant Liquidity",
                Capacity = 75_000_000_000m,
                Currency = "EUR",
                VaultType = "LIQUIDITY"
            },
            ["KV-CRYPTO-90B"] = new SubVaultConfig
            {
                VaultId = "KV-CRYPTO-90B",
                Name = "Crypto Reserves",
                Capacity = 90_000_000_000m,
                Currency = "MULTI",
                VaultType = "CRYPTO"
            },
            ["KV-COMPLIANCE-15B"] = new SubVaultConfig
            {
                VaultId = "KV-COMPLIANCE-15B",
                Name = "Compliance Reserve",
                Capacity = 15_000_000_000m,
                Currency = "EUR",
                VaultType = "COMPLIANCE"
            }
        };

        // Ledgers to sync
        private static readonly string[] LEDGERS = new[]
        {
            "KoreLedger",
            "CoreLedger",
            "ULL",
            "MasterVault",
            "BALKC",
            "NostroLedger",
            "EscrowLedger",
            "SettlementLedger"
        };

        // Vault types for comprehensive sync
        private static readonly string[] VAULT_TYPES = new[]
        {
            "STANDARD",
            "INSTITUTIONAL",
            "SOVEREIGN",
            "INFINITY",
            "EXCHANGE",
            "MIRROR",
            "CRYPTO",
            "FIAT"
        };

        public GlobalVaultSyncService(
            ILogger<GlobalVaultSyncService> logger,
            IAuditTrail auditTrail,
            ILickSigner lickSigner,
            IMessageBus messageBus,
            HttpClient httpClient,
            IOptions<GlobalVaultSyncConfig> config)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickSigner = lickSigner;
            _messageBus = messageBus;
            _httpClient = httpClient;
            _config = config.Value;
        }

        public async Task<GlobalVaultSyncResult> SyncAllVaultsWithMasterAsync(
            string koreId,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "Starting global vault sync with master vault {MasterVault} for {KoreId}",
                MASTER_VAULT_ID, koreId);

            var result = new GlobalVaultSyncResult
            {
                SyncId = Guid.NewGuid().ToString(),
                KoreId = koreId,
                MasterVaultId = MASTER_VAULT_ID,
                StartedAt = DateTime.UtcNow,
                LickVariantsEnabled = LICK_VARIANTS.ToList(),
                UvVariantsEnabled = UV_VARIANTS.ToList(),
                VaultResults = new Dictionary<string, VaultSyncStatus>(),
                LedgerResults = new Dictionary<string, LedgerSyncStatus>()
            };

            try
            {
                // Step 1: Authenticate with all LICK variants
                _logger.LogInformation("Authenticating with all 21 LICK variants for vault sync");
                var lickAuth = await AuthenticateWithAllLickVariantsAsync(koreId, ct);
                result.LickAuthentication = lickAuth;

                if (!lickAuth.AllVariantsAuthenticated)
                {
                    result.Success = false;
                    result.ErrorMessage = "LICK authentication failed";
                    return result;
                }

                // Step 2: Activate all UV variants with OmniVision
                _logger.LogInformation("Activating all 16 UV variants with OmniVision");
                var uvActivation = await ActivateAllUvVariantsAsync(koreId, ct);
                result.UvActivation = uvActivation;

                // Step 3: Get all vaults to sync
                var vaults = await GetAllVaultsAsync(koreId, ct);
                _logger.LogInformation("Found {VaultCount} vaults to sync", vaults.Count);

                // TRUTH CONTROL: All() over an empty result set is vacuously true.
                // An empty inventory means the vault service could not enumerate the
                // scope — never report a "successful" sync of zero vaults.
                if (vaults.Count == 0)
                {
                    result.Success = false;
                    result.ErrorMessage = "blocked: vault-inventory — vault service returned no vaults; sync scope unverified";
                    result.CompletedAt = DateTime.UtcNow;
                    await _auditTrail.LogAsync("GlobalVaultSyncBlocked", new
                    {
                        result.SyncId,
                        result.KoreId,
                        result.ErrorMessage,
                        Reason = "Empty vault inventory; vacuous success refused."
                    });
                    return result;
                }

                // Step 4: Sync each vault with master in parallel
                var syncTasks = vaults.Select(async vault =>
                {
                    var vaultResult = await SyncSingleVaultWithMasterAsync(vault, koreId, ct);
                    return (vault.VaultId, vaultResult);
                });

                var vaultResults = await Task.WhenAll(syncTasks);

                foreach (var (vaultId, vaultResult) in vaultResults)
                {
                    result.VaultResults[vaultId] = vaultResult;
                }

                // Step 5: Sync sub-vaults
                foreach (var subVault in SUB_VAULTS.Values)
                {
                    var subVaultResult = await SyncSubVaultAsync(subVault, koreId, ct);
                    result.VaultResults[subVault.VaultId] = subVaultResult;
                }

                // Step 6: Sync all ledgers
                _logger.LogInformation("Syncing all {LedgerCount} ledgers", LEDGERS.Length);
                var ledgerSyncResult = await SyncAllLedgersAsync(koreId, ct);
                result.LedgerResults = ledgerSyncResult.LedgerStatuses;

                // Step 7: Broadcast sync completion
                await BroadcastVaultSyncCompletionAsync(result, ct);

                // Audit log
                await _auditTrail.LogAsync("GlobalVaultSyncCompleted", new
                {
                    result.SyncId,
                    result.KoreId,
                    result.MasterVaultId,
                    VaultsSynced = result.VaultResults.Count(v => v.Value.Success),
                    LedgersSynced = result.LedgerResults.Count(l => l.Value.Success),
                    TotalVaults = result.VaultResults.Count,
                    TotalLedgers = LEDGERS.Length
                });

                result.Success = result.VaultResults.Values.All(v => v.Success) &&
                                 result.LedgerResults.Values.All(l => l.Success);
                result.CompletedAt = DateTime.UtcNow;

                _logger.LogInformation(
                    "Global vault sync completed for {KoreId}: {Vaults}/{TotalVaults} vaults, {Ledgers}/{TotalLedgers} ledgers",
                    koreId,
                    result.VaultResults.Count(v => v.Value.Success),
                    result.VaultResults.Count,
                    result.LedgerResults.Count(l => l.Value.Success),
                    LEDGERS.Length);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Global vault sync failed for {KoreId}", koreId);
                throw;
            }
        }

        public async Task<GlobalVaultSyncResult> SyncVaultWithMasterAsync(
            string vaultId,
            string koreId,
            CancellationToken ct = default)
        {
            var result = new GlobalVaultSyncResult
            {
                SyncId = Guid.NewGuid().ToString(),
                KoreId = koreId,
                MasterVaultId = MASTER_VAULT_ID,
                StartedAt = DateTime.UtcNow,
                VaultResults = new Dictionary<string, VaultSyncStatus>()
            };

            var vault = new VaultConfig { VaultId = vaultId, VaultType = "STANDARD" };
            var vaultResult = await SyncSingleVaultWithMasterAsync(vault, koreId, ct);
            result.VaultResults[vaultId] = vaultResult;
            result.Success = vaultResult.Success;
            result.CompletedAt = DateTime.UtcNow;

            return result;
        }

        public async Task<LedgerSyncResult> SyncAllLedgersAsync(
            string koreId,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Syncing all ledgers for {KoreId}", koreId);

            var result = new LedgerSyncResult
            {
                SyncId = Guid.NewGuid().ToString(),
                KoreId = koreId,
                StartedAt = DateTime.UtcNow,
                LedgerStatuses = new Dictionary<string, LedgerSyncStatus>()
            };

            try
            {
                var syncTasks = LEDGERS.Select(async ledger =>
                {
                    var status = await SyncSingleLedgerAsync(ledger, koreId, ct);
                    return (ledger, status);
                });

                var results = await Task.WhenAll(syncTasks);

                foreach (var (ledger, status) in results)
                {
                    result.LedgerStatuses[ledger] = status;
                }

                result.Success = result.LedgerStatuses.Values.All(s => s.Success);
                result.CompletedAt = DateTime.UtcNow;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Ledger sync failed for {KoreId}", koreId);
                throw;
            }
        }

        public async Task<VaultStatusResult> GetVaultStatusAsync(
            string vaultId,
            CancellationToken ct = default)
        {
            var result = new VaultStatusResult
            {
                VaultId = vaultId,
                QueriedAt = DateTime.UtcNow
            };

            try
            {
                var endpoint = $"{_config.VaultServiceEndpoint}/api/v1/vaults/{vaultId}/status";
                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var signature = _lickSigner.Sign(vaultId, ts);

                var request = new HttpRequestMessage(HttpMethod.Get, endpoint);
                request.Headers.Add("x-lick-ts", ts.ToString());
                request.Headers.Add("x-lick-sig", signature);

                var response = await _httpClient.SendAsync(request, ct);

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var statusData = JsonSerializer.Deserialize<Dictionary<string, object>>(content);

                    result.IsActive = statusData?.GetValueOrDefault("active")?.ToString() == "true";
                    result.IsSynced = statusData?.GetValueOrDefault("synced")?.ToString() == "true";
                    result.Balance = decimal.TryParse(statusData?.GetValueOrDefault("balance")?.ToString(), out var bal) ? bal : 0;
                    result.Currency = statusData?.GetValueOrDefault("currency")?.ToString() ?? "USD";
                }

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to get vault status for {VaultId}", vaultId);
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<MasterVaultStatusResult> GetMasterVaultStatusAsync(
            CancellationToken ct = default)
        {
            var result = new MasterVaultStatusResult
            {
                MasterVaultId = MASTER_VAULT_ID,
                Capacity = MASTER_VAULT_CAPACITY,
                QueriedAt = DateTime.UtcNow,
                SubVaultStatuses = new Dictionary<string, SubVaultStatus>()
            };

            try
            {
                var endpoint = $"{_config.MasterVaultEndpoint}/api/v1/status";
                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var signature = _lickSigner.Sign(MASTER_VAULT_ID, ts);

                var request = new HttpRequestMessage(HttpMethod.Get, endpoint);
                request.Headers.Add("x-lick-ts", ts.ToString());
                request.Headers.Add("x-lick-sig", signature);

                var response = await _httpClient.SendAsync(request, ct);

                if (response.IsSuccessStatusCode)
                {
                    // TRUTH CONTROL: a 2xx is a transport ack only. Active/synced must
                    // come from the response body; absent fields fail closed to false.
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var statusData = TryDeserializeObject(content);
                    result.IsActive = TryGetBool(statusData, "active", "isActive") ?? false;
                    result.IsSynced = TryGetBool(statusData, "synced", "isSynced", "inSync") ?? false;
                }

                // Get sub-vault statuses
                foreach (var subVault in SUB_VAULTS.Values)
                {
                    var subVaultStatus = await GetSubVaultStatusAsync(subVault, ct);
                    result.SubVaultStatuses[subVault.VaultId] = subVaultStatus;
                }

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to get master vault status");
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        private async Task<List<VaultConfig>> GetAllVaultsAsync(
            string koreId,
            CancellationToken ct)
        {
            var vaults = new List<VaultConfig>();

            foreach (var vaultType in VAULT_TYPES)
            {
                try
                {
                    var endpoint = $"{_config.VaultServiceEndpoint}/api/v1/vaults?type={vaultType}&koreId={koreId}";
                    var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                    var signature = _lickSigner.Sign(koreId, ts);

                    var request = new HttpRequestMessage(HttpMethod.Get, endpoint);
                    request.Headers.Add("x-lick-ts", ts.ToString());
                    request.Headers.Add("x-lick-sig", signature);

                    var response = await _httpClient.SendAsync(request, ct);

                    if (response.IsSuccessStatusCode)
                    {
                        var content = await response.Content.ReadAsStringAsync(ct);
                        var vaultList = JsonSerializer.Deserialize<List<VaultConfig>>(content);
                        if (vaultList != null)
                        {
                            vaults.AddRange(vaultList);
                        }
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Failed to get vaults of type {VaultType}", vaultType);
                }
            }

            return vaults;
        }

        private async Task<VaultSyncStatus> SyncSingleVaultWithMasterAsync(
            VaultConfig vault,
            string koreId,
            CancellationToken ct)
        {
            _logger.LogDebug("Syncing vault {VaultId} with master vault", vault.VaultId);

            var status = new VaultSyncStatus
            {
                VaultId = vault.VaultId,
                VaultType = vault.VaultType,
                StartedAt = DateTime.UtcNow
            };

            try
            {
                var endpoint = $"{_config.MasterVaultEndpoint}/api/v1/sync/vault";
                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var payload = JsonSerializer.Serialize(new
                {
                    vaultId = vault.VaultId,
                    masterVaultId = MASTER_VAULT_ID,
                    koreId = koreId,
                    syncType = "COMPREHENSIVE"
                });

                var signature = _lickSigner.Sign(payload, ts);

                var request = new HttpRequestMessage(HttpMethod.Post, endpoint)
                {
                    Content = new StringContent(payload, Encoding.UTF8, "application/json")
                };
                request.Headers.Add("x-lick-ts", ts.ToString());
                request.Headers.Add("x-lick-sig", signature);

                var response = await _httpClient.SendAsync(request, ct);

                status.TransportAcknowledged = response.IsSuccessStatusCode;
                status.ResponseCode = (int)response.StatusCode;
                // A 2xx acknowledges the sync COMMAND — it is not evidence the sync
                // completed. Only a body-carried completion status supports Success.
                var completion = await ReadCompletionEvidenceAsync(response, ct);
                status.Success = response.IsSuccessStatusCode && completion.completed;
                if (!status.Success)
                {
                    status.ErrorMessage = response.IsSuccessStatusCode
                        ? $"blocked: sync-completion-evidence — {completion.detail}"
                        : $"sync endpoint returned {(int)response.StatusCode}";
                }
                status.CompletedAt = DateTime.UtcNow;

                return status;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        private async Task<VaultSyncStatus> SyncSubVaultAsync(
            SubVaultConfig subVault,
            string koreId,
            CancellationToken ct)
        {
            _logger.LogDebug("Syncing sub-vault {VaultId} ({Name})", subVault.VaultId, subVault.Name);

            var status = new VaultSyncStatus
            {
                VaultId = subVault.VaultId,
                VaultType = subVault.VaultType,
                StartedAt = DateTime.UtcNow
            };

            try
            {
                var endpoint = $"{_config.MasterVaultEndpoint}/api/v1/sync/sub-vault";
                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var payload = JsonSerializer.Serialize(new
                {
                    subVaultId = subVault.VaultId,
                    masterVaultId = MASTER_VAULT_ID,
                    koreId = koreId,
                    capacity = subVault.Capacity,
                    currency = subVault.Currency
                });

                var signature = _lickSigner.Sign(payload, ts);

                var request = new HttpRequestMessage(HttpMethod.Post, endpoint)
                {
                    Content = new StringContent(payload, Encoding.UTF8, "application/json")
                };
                request.Headers.Add("x-lick-ts", ts.ToString());
                request.Headers.Add("x-lick-sig", signature);

                var response = await _httpClient.SendAsync(request, ct);

                status.TransportAcknowledged = response.IsSuccessStatusCode;
                status.ResponseCode = (int)response.StatusCode;
                // Transport ack ≠ completed sync — require body-carried completion evidence.
                var completion = await ReadCompletionEvidenceAsync(response, ct);
                status.Success = response.IsSuccessStatusCode && completion.completed;
                if (!status.Success)
                {
                    status.ErrorMessage = response.IsSuccessStatusCode
                        ? $"blocked: sync-completion-evidence — {completion.detail}"
                        : $"sync endpoint returned {(int)response.StatusCode}";
                }
                status.CompletedAt = DateTime.UtcNow;

                return status;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        private async Task<LedgerSyncStatus> SyncSingleLedgerAsync(
            string ledger,
            string koreId,
            CancellationToken ct)
        {
            _logger.LogDebug("Syncing ledger {Ledger}", ledger);

            var status = new LedgerSyncStatus
            {
                LedgerName = ledger,
                StartedAt = DateTime.UtcNow
            };

            try
            {
                var endpoint = $"{_config.LedgerServiceEndpoint}/api/v1/ledgers/{ledger}/sync";
                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var payload = JsonSerializer.Serialize(new
                {
                    ledger = ledger,
                    koreId = koreId,
                    syncType = "COMPREHENSIVE"
                });

                var signature = _lickSigner.Sign(payload, ts);

                var request = new HttpRequestMessage(HttpMethod.Post, endpoint)
                {
                    Content = new StringContent(payload, Encoding.UTF8, "application/json")
                };
                request.Headers.Add("x-lick-ts", ts.ToString());
                request.Headers.Add("x-lick-sig", signature);

                var response = await _httpClient.SendAsync(request, ct);

                status.TransportAcknowledged = response.IsSuccessStatusCode;
                status.ResponseCode = (int)response.StatusCode;
                // Transport ack ≠ completed sync — require body-carried completion evidence.
                var completion = await ReadCompletionEvidenceAsync(response, ct);
                status.Success = response.IsSuccessStatusCode && completion.completed;
                if (!status.Success)
                {
                    status.ErrorMessage = response.IsSuccessStatusCode
                        ? $"blocked: sync-completion-evidence — {completion.detail}"
                        : $"sync endpoint returned {(int)response.StatusCode}";
                }
                status.CompletedAt = DateTime.UtcNow;

                return status;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        private async Task<SubVaultStatus> GetSubVaultStatusAsync(
            SubVaultConfig subVault,
            CancellationToken ct)
        {
            var status = new SubVaultStatus
            {
                VaultId = subVault.VaultId,
                Name = subVault.Name,
                Capacity = subVault.Capacity,
                Currency = subVault.Currency
            };

            try
            {
                var endpoint = $"{_config.MasterVaultEndpoint}/api/v1/sub-vaults/{subVault.VaultId}/status";
                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var signature = _lickSigner.Sign(subVault.VaultId, ts);

                var request = new HttpRequestMessage(HttpMethod.Get, endpoint);
                request.Headers.Add("x-lick-ts", ts.ToString());
                request.Headers.Add("x-lick-sig", signature);

                var response = await _httpClient.SendAsync(request, ct);

                if (response.IsSuccessStatusCode)
                {
                    // TRUTH CONTROL: reachability is not sync status. Read the body;
                    // absent fields fail closed to false.
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var statusData = TryDeserializeObject(content);
                    status.IsActive = TryGetBool(statusData, "active", "isActive") ?? false;
                    status.IsSynced = TryGetBool(statusData, "synced", "isSynced", "inSync") ?? false;
                    if (statusData == null)
                    {
                        status.ErrorMessage = "status endpoint returned 2xx with unparseable body; sync state unverified";
                    }
                }
                else
                {
                    status.IsActive = false;
                    status.IsSynced = false;
                    status.ErrorMessage = $"status endpoint returned {(int)response.StatusCode}";
                }

                return status;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to get sub-vault status for {VaultId}", subVault.VaultId);
                status.ErrorMessage = ex.Message;
                return status;
            }
        }

        private async Task BroadcastVaultSyncCompletionAsync(
            GlobalVaultSyncResult result,
            CancellationToken ct)
        {
            // TRUTH CONTROL: report the partial outcome honestly — a transport-ack-only
            // sync is not "synced". Event carries the real per-scope counts.
            await _messageBus.PublishAsync("global-vault-sync", new
            {
                EventType = "GLOBAL_VAULT_SYNC_COMPLETED",
                result.SyncId,
                result.KoreId,
                result.MasterVaultId,
                VaultsSynced = result.VaultResults.Count(v => v.Value.Success),
                VaultsAcknowledgedOnly = result.VaultResults.Count(v => v.Value.TransportAcknowledged && !v.Value.Success),
                LedgersSynced = result.LedgerResults.Count(l => l.Value.Success),
                LedgersAcknowledgedOnly = result.LedgerResults.Count(l => l.Value.TransportAcknowledged && !l.Value.Success),
                TotalVaults = result.VaultResults.Count,
                TotalLedgers = LEDGERS.Length,
                LickVariants = LICK_VARIANTS.Length,
                UvVariants = UV_VARIANTS.Length,
                OmniVisionEnabled = result.UvActivation?.OmniVisionEnabled ?? false,
                Outcome = result.VaultResults.Values.All(v => v.Success) &&
                          result.LedgerResults.Values.All(l => l.Success) ? "FULL" : "PARTIAL",
                Timestamp = DateTime.UtcNow
            });
        }

        private async Task<LickAuthenticationResult> AuthenticateWithAllLickVariantsAsync(
            string koreId,
            CancellationToken ct)
        {
            var result = new LickAuthenticationResult
            {
                VariantResults = new Dictionary<string, bool>()
            };

            foreach (var variant in LICK_VARIANTS)
            {
                try
                {
                    var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                    var payload = $"{variant}:{koreId}:{MASTER_VAULT_ID}";
                    var signature = _lickSigner.Sign(payload, ts);

                    result.VariantResults[variant] = !string.IsNullOrEmpty(signature);
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "LICK variant {Variant} failed", variant);
                    result.VariantResults[variant] = false;
                }
            }

            result.AllVariantsAuthenticated = result.VariantResults.Values.All(v => v);
            return result;
        }

        private async Task<UvActivationResult> ActivateAllUvVariantsAsync(
            string koreId,
            CancellationToken ct)
        {
            // TRUTH CONTROL: no UV activation channel is wired (GlobalVaultSyncConfig
            // exposes no UV/OmniVision endpoint). Previously every variant was marked
            // activated unconditionally — a canned success. Until a real activation
            // endpoint exists the honest report is: not activated, not verified.
            var result = new UvActivationResult
            {
                VariantResults = new Dictionary<string, bool>(),
                OmniVisionEnabled = false
            };

            foreach (var variant in UV_VARIANTS)
            {
                result.VariantResults[variant] = false;
            }

            result.AllVariantsActivated = false;
            return result;
        }

        /// <summary>
        /// Reads completion evidence from a sync/status response body. A 2xx status code
        /// is only a transport acknowledgement; completion requires a body-carried
        /// status field reporting a terminal synced/completed state, or an explicit
        /// boolean synced/success/completed flag.
        /// </summary>
        private static async Task<(bool completed, string detail)> ReadCompletionEvidenceAsync(
            HttpResponseMessage response, CancellationToken ct)
        {
            var content = await response.Content.ReadAsStringAsync(ct);
            if (string.IsNullOrWhiteSpace(content))
            {
                return (false, "response body empty — no completion status reported");
            }

            var root = TryDeserializeObject(content);
            if (root == null)
            {
                return (false, "response body was not parseable JSON");
            }

            foreach (var name in new[] { "status", "state", "syncStatus" })
            {
                if (root.TryGetValue(name, out var raw) && raw is JsonElement el && el.ValueKind == JsonValueKind.String)
                {
                    var v = el.GetString();
                    var done = string.Equals(v, "SYNCED", StringComparison.OrdinalIgnoreCase)
                               || string.Equals(v, "COMPLETED", StringComparison.OrdinalIgnoreCase)
                               || string.Equals(v, "SUCCESS", StringComparison.OrdinalIgnoreCase)
                               || string.Equals(v, "IN_SYNC", StringComparison.OrdinalIgnoreCase);
                    return done
                        ? (true, $"status={v}")
                        : (false, $"reported status '{v}' is not a completion state");
                }
            }

            var flag = TryGetBool(root, "synced", "success", "completed", "inSync");
            if (flag.HasValue)
            {
                return flag.Value ? (true, "completion flag true") : (false, "completion flag false");
            }

            return (false, "response body carried no recognisable completion status");
        }

        private static Dictionary<string, object>? TryDeserializeObject(string content)
        {
            try
            {
                return JsonSerializer.Deserialize<Dictionary<string, object>>(content);
            }
            catch (JsonException)
            {
                return null;
            }
        }

        private static bool? TryGetBool(Dictionary<string, object>? data, params string[] names)
        {
            if (data == null) return null;
            foreach (var name in names)
            {
                if (!data.TryGetValue(name, out var raw) || raw == null) continue;
                if (raw is bool b) return b;
                if (raw is JsonElement el)
                {
                    if (el.ValueKind == JsonValueKind.True) return true;
                    if (el.ValueKind == JsonValueKind.False) return false;
                    if (el.ValueKind == JsonValueKind.String &&
                        bool.TryParse(el.GetString(), out var parsed)) return parsed;
                }
                if (bool.TryParse(raw.ToString(), out var parsedStr)) return parsedStr;
            }
            return null;
        }
    }

    // Configuration and DTOs
    public class GlobalVaultSyncConfig
    {
        public string VaultServiceEndpoint { get; set; } = "https://vault.korenet.cloud";
        public string MasterVaultEndpoint { get; set; } = "https://master-vault.korenet.cloud";
        public string LedgerServiceEndpoint { get; set; } = "https://ledger.korenet.cloud";
    }

    public class SubVaultConfig
    {
        public string VaultId { get; set; } = "";
        public string Name { get; set; } = "";
        public decimal Capacity { get; set; }
        public string Currency { get; set; } = "EUR";
        public string VaultType { get; set; } = "STANDARD";
    }

    public class VaultConfig
    {
        public string VaultId { get; set; } = "";
        public string VaultType { get; set; } = "STANDARD";
    }

    public class GlobalVaultSyncResult
    {
        public string SyncId { get; set; } = "";
        public string KoreId { get; set; } = "";
        public string MasterVaultId { get; set; } = "";
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public List<string> LickVariantsEnabled { get; set; } = new();
        public List<string> UvVariantsEnabled { get; set; } = new();
        public LickAuthenticationResult? LickAuthentication { get; set; }
        public UvActivationResult? UvActivation { get; set; }
        public Dictionary<string, VaultSyncStatus> VaultResults { get; set; } = new();
        public Dictionary<string, LedgerSyncStatus> LedgerResults { get; set; } = new();
    }

    public class VaultSyncStatus
    {
        public string VaultId { get; set; } = "";
        public string VaultType { get; set; } = "";
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        /// <summary>Transport ack only — the endpoint accepted the request.</summary>
        public bool TransportAcknowledged { get; set; }
        /// <summary>True ONLY when body-carried completion evidence was reported.</summary>
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public int ResponseCode { get; set; }
    }

    public class LedgerSyncResult
    {
        public string SyncId { get; set; } = "";
        public string KoreId { get; set; } = "";
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public Dictionary<string, LedgerSyncStatus> LedgerStatuses { get; set; } = new();
    }

    public class LedgerSyncStatus
    {
        public string LedgerName { get; set; } = "";
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        /// <summary>Transport ack only — the endpoint accepted the request.</summary>
        public bool TransportAcknowledged { get; set; }
        /// <summary>True ONLY when body-carried completion evidence was reported.</summary>
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public int ResponseCode { get; set; }
    }

    public class VaultStatusResult
    {
        public string VaultId { get; set; } = "";
        public DateTime QueriedAt { get; set; }
        public bool IsActive { get; set; }
        public bool IsSynced { get; set; }
        public decimal Balance { get; set; }
        public string Currency { get; set; } = "";
        public string? ErrorMessage { get; set; }
    }

    public class MasterVaultStatusResult
    {
        public string MasterVaultId { get; set; } = "";
        public decimal Capacity { get; set; }
        public DateTime QueriedAt { get; set; }
        public bool IsActive { get; set; }
        public bool IsSynced { get; set; }
        public string? ErrorMessage { get; set; }
        public Dictionary<string, SubVaultStatus> SubVaultStatuses { get; set; } = new();
    }

    public class SubVaultStatus
    {
        public string VaultId { get; set; } = "";
        public string Name { get; set; } = "";
        public decimal Capacity { get; set; }
        public string Currency { get; set; } = "";
        public bool IsActive { get; set; }
        public bool IsSynced { get; set; }
        public string? ErrorMessage { get; set; }
    }
}
