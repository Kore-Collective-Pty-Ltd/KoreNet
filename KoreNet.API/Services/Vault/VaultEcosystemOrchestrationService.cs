using System.Text.Json;
using global::Common.Fabric.Services;
using KoreNet.API.Services.Ecosystem;
using KoreNet.API.Services.Fleet;
using Microsoft.AspNetCore.Hosting;
using YamlDotNet.Serialization;
using YamlDotNet.Serialization.NamingConventions;

namespace KoreNet.API.Services.Vault;

public sealed class VaultEcosystemOrchestrationService : IVaultEcosystemOrchestrationService
{
    private static readonly JsonSerializerOptions JsonOptions = new() { PropertyNameCaseInsensitive = true };
    private static readonly string[] CryptoVaultIds = BuildCryptoVaultIds();

    private readonly IFleetSovereignStackOrchestrationService _fleetSovereign;
    private readonly IEcosystemBpmWorkflowAdapter _bpm;
    private readonly IEcosystemWorkflowPhaseHandler _phaseHandler;
    private readonly IUniversalLickService _lickService;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IConfiguration _configuration;
    private readonly IWebHostEnvironment _environment;
    private readonly ILogger<VaultEcosystemOrchestrationService> _logger;

    private VaultRegistryDocument? _registry;

    public VaultEcosystemOrchestrationService(
        IFleetSovereignStackOrchestrationService fleetSovereign,
        IEcosystemBpmWorkflowAdapter bpm,
        IEcosystemWorkflowPhaseHandler phaseHandler,
        IUniversalLickService lickService,
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration,
        IWebHostEnvironment environment,
        ILogger<VaultEcosystemOrchestrationService> logger)
    {
        _fleetSovereign = fleetSovereign;
        _bpm = bpm;
        _phaseHandler = phaseHandler;
        _lickService = lickService;
        _httpClientFactory = httpClientFactory;
        _configuration = configuration;
        _environment = environment;
        _logger = logger;
    }

    public async Task<object> GetHealthAsync(string? correlationId, CancellationToken ct = default)
    {
        var cid = ResolveCorrelationId(correlationId);
        var inv = await GetInventoryAsync(ct);
        var invDict = inv as Dictionary<string, object> ?? new Dictionary<string, object>();
        var familyCounts = invDict
            .Where(kvp => kvp.Key != "total")
            .ToDictionary(kvp => kvp.Key, kvp => CountList(kvp.Value));
        var inventoryCount = familyCounts.Values.Sum();
        var probeResults = await ProbeConfiguredHealthAsync(ct);
        var liveProbes = probeResults.Count(p => p.Healthy);

        return new
        {
            success = true,
            service = "VaultEcosystemOrchestrator",
            version = "7.7.7",
            sovereignMode = "ETERNAL_GODMODE",
            gfoCode = "777",
            status = liveProbes > 0 || inventoryCount > 0 ? "OPERATIONAL" : "DEGRADED",
            correlationId = cid,
            vaultFamilies = familyCounts.ToDictionary(
                kvp => kvp.Key,
                kvp => new { count = kvp.Value, status = "REGISTERED" }),
            korechain = LoadRegistry().Korechain,
            healthProbes = probeResults,
            timestamp = DateTime.UtcNow.ToString("O"),
        };
    }

    public Task<object> GetInventoryAsync(CancellationToken ct = default)
    {
        var registry = LoadRegistry();
        var royal = LoadRoyalDragonVaults();
        var royalIds = royal.Select(v => v.VaultId).ToHashSet(StringComparer.OrdinalIgnoreCase);
        var corporateIds = registry.Families.Corporate?.SeedIds ?? Array.Empty<string>();
        var corporate = corporateIds
            .Where(id => !royalIds.Contains(id))
            .Select(id => new { vault_id = id, family = "corporate", mandate = "Corporate", state = "ACTIVE" })
            .ToList();

        var crypto = CryptoVaultIds.Select((id, idx) =>
        {
            var currencies = registry.Families.Crypto?.Currencies ?? Array.Empty<string>();
            var currency = idx < currencies.Length ? currencies[idx] : "CRYPTO";
            return new { vault_id = id, family = "crypto", mandate = $"Crypto {currency}", currency, state = "ACTIVE" };
        }).ToList();

        var declarationFamilies = new Dictionary<string, List<RoyalVaultEntry>>();
        foreach (var (familyName, family) in new[]
        {
            ("royal_vault_amitis", registry.Families.RoyalVaultAmitis),
            ("omega777_barclays_tokenisation_m1", registry.Families.Omega777BarclaysTokenisationM1),
        })
        {
            var entries = LoadDeclarationFamilyVaults(familyName, family);
            if (entries.Count > 0)
                declarationFamilies[familyName] = entries;
        }

        var inventory = new Dictionary<string, object>
        {
            ["royal_dragon"] = royal,
            ["corporate"] = corporate,
            ["crypto"] = crypto,
        };
        foreach (var family in declarationFamilies)
            inventory[family.Key] = family.Value;
        inventory["total"] = royal.Count + corporate.Count + crypto.Count
            + declarationFamilies.Values.Sum(entries => entries.Count);
        return Task.FromResult<object>(inventory);
    }

    public async Task<object> ValidateAsync(
        string? correlationId,
        string? vaultId,
        bool failClosed,
        CancellationToken ct = default)
    {
        var cid = ResolveCorrelationId(correlationId);
        var inv = await GetInventoryAsync(ct);
        var allIds = FlattenVaultIds(inv);
        var valid = string.IsNullOrWhiteSpace(vaultId) || allIds.Contains(vaultId, StringComparer.OrdinalIgnoreCase);
        var monitor = await _fleetSovereign.MonitorAsync(new FleetSovereignStackRequest
        {
            CorrelationId = cid,
            FailClosed = failClosed,
            IncludeControlPlanes = true,
        }, ct);

        var overallValid = valid && !monitor.FailClosed;
        return new
        {
            success = overallValid,
            valid = overallValid,
            correlationId = cid,
            vaultId,
            failClosed,
            vaultCount = allIds.Count,
            monitor = new { monitor.OverallStatus, monitor.FailClosed },
            timestamp = DateTime.UtcNow.ToString("O"),
        };
    }

    public async Task<object> CrossIntegrateAsync(
        string? correlationId,
        IReadOnlyList<string>? targets,
        CancellationToken ct = default)
    {
        var cid = ResolveCorrelationId(correlationId);
        var resolvedTargets = targets ?? LoadRegistry().CrossIntegrationTargets;
        var bpm = await _bpm.StartCrossIntegrationWorkflowAsync("vault-ecosystem", cid, resolvedTargets, ct);

        var result = await _fleetSovereign.CrossIntegrateAsync(new FleetSovereignStackRequest
        {
            CorrelationId = cid,
            EntityId = "vault-ecosystem",
            IncludeOmegaOrchestration = true,
        }, ct);

        return new
        {
            success = result.Success,
            correlationId = result.CorrelationId,
            targets = resolvedTargets,
            operation = "vault-ecosystem-cross-integrate",
            targetsProcessed = result.TargetsProcessed,
            targetsSucceeded = result.TargetsSucceeded,
            monitor = result.Monitor,
            details = result.Details,
            bpm = new
            {
                bpm.Started,
                bpm.WorkflowId,
                bpm.WorkflowType,
                bpm.Phases,
                bpm.Error,
            },
            sovereignModifiers = SovereignModifierEnvelope(),
            timestamp = DateTime.UtcNow.ToString("O"),
        };
    }

    public async Task<object> OrchestrateAsync(
        string? correlationId,
        IReadOnlyList<string>? phases,
        IReadOnlyList<string>? vaultIds,
        CancellationToken ct = default)
    {
        var cid = ResolveCorrelationId(correlationId);
        var phaseList = (phases ?? new[] { "VALIDATE", "CROSS_INTEGRATE", "ORCHESTRATE", "MONITOR" }).ToList();
        var bpm = await _bpm.StartOrchestrationWorkflowAsync("vault-ecosystem", cid, phaseList, ct);

        var phaseResults = new Dictionary<string, object>();
        foreach (var phase in phaseList)
        {
            phaseResults[phase] = await _phaseHandler.ExecutePhaseAsync(
                phase, "vault-ecosystem", cid, ct);
        }

        var result = await _fleetSovereign.OrchestrateAsync(new FleetSovereignStackRequest
        {
            CorrelationId = cid,
            EntityId = "vault-ecosystem",
            IncludeOmegaOrchestration = true,
        }, ct);

        return new
        {
            success = result.Success && phaseResults.Values.OfType<EcosystemPhaseResult>().All(p => p.Success),
            correlationId = result.CorrelationId,
            phases = phaseList,
            phasesExecuted = phaseResults,
            vaultIds = vaultIds ?? FlattenVaultIds(await GetInventoryAsync(ct)),
            operation = "vault-ecosystem-orchestrate",
            monitor = result.Monitor,
            details = result.Details,
            bpm = new
            {
                bpm.Started,
                bpm.WorkflowId,
                bpm.WorkflowType,
                bpm.Phases,
                bpm.Error,
            },
            sovereignModifiers = SovereignModifierEnvelope(),
            timestamp = DateTime.UtcNow.ToString("O"),
        };
    }

    public async Task<object> MonitorAsync(string? correlationId, CancellationToken ct = default)
    {
        var cid = ResolveCorrelationId(correlationId);
        var monitor = await _fleetSovereign.MonitorAsync(new FleetSovereignStackRequest
        {
            CorrelationId = cid,
            IncludeControlPlanes = true,
            FailClosed = true,
        }, ct);

        var bpm = await _bpm.AttachMonitoringAsync(cid, workflowId: null, ct);

        return new
        {
            success = !monitor.FailClosed,
            correlationId = monitor.CorrelationId,
            overallStatus = monitor.OverallStatus,
            failClosed = monitor.FailClosed,
            registeredAgents = monitor.RegisteredAgents,
            heartbeatSeenAgents = monitor.HeartbeatSeenAgents,
            controlPlanes = monitor.ControlPlanes,
            ecosystem = monitor.Ecosystem,
            bpm,
            sovereignModifiers = SovereignModifierEnvelope(),
            timestamp = monitor.Timestamp,
        };
    }

    public async Task<object> DeployManifestAsync(string? correlationId, CancellationToken ct = default)
    {
        var deploy = await _fleetSovereign.DeployAsync(new FleetSovereignStackRequest
        {
            CorrelationId = correlationId,
            EntityId = "vault-ecosystem",
        }, ct);

        var reg = LoadRegistry();
        return new
        {
            success = deploy.Success,
            correlationId = deploy.CorrelationId,
            registryVersion = reg.Version,
            tag = reg.Tag,
            korechain = reg.Korechain,
            workflows = new[] { "korenet-infrastructure-fastapi-deploy.yml" },
            scripts = new[]
            {
                "Scripts/Deploy-FullFleetSovereignStack.ps1",
                "Scripts/Sync-FleetAgentManifestsToCluster.ps1",
            },
            deploy = deploy.Details,
            monitor = deploy.Monitor,
            timestamp = DateTime.UtcNow.ToString("O"),
        };
    }

    public async Task<object> SealVaultOperationAsync(
        string vaultId,
        string paymentId,
        string uetr,
        string documentType,
        CancellationToken ct = default)
    {
        var cid = ResolveCorrelationId(null);
        var payload = $"{vaultId}|{paymentId}|{uetr}|{documentType}|777";
        var lick = await _lickService.GenerateLickSignatureAsync(payload, "vault-ecosystem-seal", ct);
        var treasuryBpm = await _bpm.StartTreasuryReleaseWorkflowAsync(vaultId, paymentId, uetr, cid, ct);

        return new
        {
            success = true,
            vaultId,
            paymentId,
            uetr,
            documentType,
            lickSeal = lick.Signature,
            lickTimestamp = lick.Timestamp,
            treasuryWorkflow = new
            {
                treasuryBpm.Started,
                treasuryBpm.WorkflowId,
                treasuryBpm.WorkflowType,
                treasuryBpm.Phases,
                treasuryBpm.Error,
            },
            sovereignModifiers = SovereignModifierEnvelope(),
            anchoredAt = DateTime.UtcNow.ToString("O"),
        };
    }

    private static object SovereignModifierEnvelope() => new
    {
        omega777 = new { version = "7.7.7", gfoCode = "777", sovereignMode = "ETERNAL_GODMODE" },
        omegaUltra = "PNR_ARMED_MAD_FILTERED",
        supremeSatoshi = "BTC_TREASURY_ANCHORED",
        eternalLife = "IMMUTABLE_LIFE_CHAIN",
        eternalGenesis = "GENESIS_ORCHESTRATION",
    };

    private async Task<List<HealthProbeResult>> ProbeConfiguredHealthAsync(CancellationToken ct)
    {
        var reg = LoadRegistry();
        var client = _httpClientFactory.CreateClient("EcosystemHealthProbe");
        client.Timeout = TimeSpan.FromSeconds(8);
        var apiBase = _configuration["KoreNet:PublicApiBase"] ?? "https://api.korenet.cloud";
        var results = new List<HealthProbeResult>();

        foreach (var probe in reg.HealthProbes)
        {
            var url = !string.IsNullOrWhiteSpace(probe.Url)
                ? probe.Url!
                : string.IsNullOrWhiteSpace(probe.Path)
                    ? null
                    : $"{apiBase.TrimEnd('/')}{probe.Path}";

            if (url == null)
                continue;

            try
            {
                using var response = await client.GetAsync(url, ct);
                results.Add(new HealthProbeResult
                {
                    Id = probe.Id ?? url,
                    Url = url,
                    Healthy = response.IsSuccessStatusCode
                        || response.StatusCode == System.Net.HttpStatusCode.Unauthorized
                        || response.StatusCode == System.Net.HttpStatusCode.Forbidden,
                    StatusCode = (int)response.StatusCode,
                });
            }
            catch (Exception ex)
            {
                results.Add(new HealthProbeResult
                {
                    Id = probe.Id ?? url,
                    Url = url,
                    Healthy = false,
                    Detail = ex.Message,
                });
            }
        }

        return results;
    }

    private List<RoyalVaultEntry> LoadDeclarationFamilyVaults(
        string familyName,
        DeclarationFamilyYaml? family)
    {
        if (family?.ConfigRef is not string configRef
            || !configRef.StartsWith("config/vaults/", StringComparison.Ordinal)
            || configRef.Contains("..", StringComparison.Ordinal))
            return new List<RoyalVaultEntry>();

        var relative = configRef.Replace('/', Path.DirectorySeparatorChar);
        var path = Path.Combine(_environment.ContentRootPath, relative);
        if (!File.Exists(path))
            path = Path.Combine(_environment.ContentRootPath, "..", relative);
        if (!File.Exists(path))
            return new List<RoyalVaultEntry>();

        var deserializer = new DeserializerBuilder()
            .WithNamingConvention(UnderscoredNamingConvention.Instance)
            .IgnoreUnmatchedProperties()
            .Build();

        VaultDeclarationDocument? doc;
        try
        {
            doc = deserializer.Deserialize<VaultDeclarationDocument>(File.ReadAllText(path));
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Vault declaration family {Family} could not be parsed from {ConfigRef}", familyName, configRef);
            return new List<RoyalVaultEntry>();
        }

        var entries = doc?.Vaults?
            .Where(v => !string.IsNullOrWhiteSpace(v.VaultId))
            .Select(v => new RoyalVaultEntry
            {
                VaultId = v.VaultId!,
                Family = familyName,
                Mandate = v.Role ?? family.Purpose ?? family.Type,
                Role = v.Role,
                Currency = v.Currency,
                State = v.State ?? "DECLARED",
            })
            .ToList() ?? new List<RoyalVaultEntry>();

        if (entries.Count == 0 && !string.IsNullOrWhiteSpace(doc?.Wallet?.WalletId))
        {
            entries.Add(new RoyalVaultEntry
            {
                VaultId = doc!.Wallet!.WalletId!,
                Family = familyName,
                Mandate = family.Type ?? family.Purpose,
                Currency = family.Asset,
                State = doc.Wallet.Status ?? family.Status ?? "DECLARED",
            });
        }

        return entries;
    }

    private List<RoyalVaultEntry> LoadRoyalDragonVaults()
    {
        var path = Path.Combine(_environment.ContentRootPath, "config", "vaults", "royal-dragon-vault-cluster.yaml");
        if (!File.Exists(path))
            path = Path.Combine(_environment.ContentRootPath, "..", "config", "vaults", "royal-dragon-vault-cluster.yaml");

        if (!File.Exists(path))
            return new List<RoyalVaultEntry>();

        var deserializer = new DeserializerBuilder()
            .WithNamingConvention(UnderscoredNamingConvention.Instance)
            .IgnoreUnmatchedProperties()
            .Build();

        var doc = deserializer.Deserialize<RoyalDragonDocument>(File.ReadAllText(path));
        return doc?.Vaults?
            .Where(v => !string.IsNullOrWhiteSpace(v.VaultId))
            .Select(v => new RoyalVaultEntry
            {
                VaultId = v.VaultId!,
                Family = "royal_dragon",
                Mandate = v.Mandate,
                Role = v.Role,
                Currency = v.Currency,
                State = v.State ?? "ACTIVE",
            })
            .ToList() ?? new List<RoyalVaultEntry>();
    }

    private VaultRegistryDocument LoadRegistry()
    {
        if (_registry != null)
            return _registry;

        var path = Path.Combine(_environment.ContentRootPath, "config", "vaults", "vault-ecosystem-registry.yaml");
        if (!File.Exists(path))
            path = Path.Combine(_environment.ContentRootPath, "..", "config", "vaults", "vault-ecosystem-registry.yaml");

        if (!File.Exists(path))
            return _registry = new VaultRegistryDocument();

        var deserializer = new DeserializerBuilder()
            .WithNamingConvention(UnderscoredNamingConvention.Instance)
            .IgnoreUnmatchedProperties()
            .Build();

        _registry = deserializer.Deserialize<VaultRegistryDocument>(File.ReadAllText(path)) ?? new VaultRegistryDocument();
        return _registry;
    }

    private static string ResolveCorrelationId(string? correlationId) =>
        string.IsNullOrWhiteSpace(correlationId)
            ? $"VAULT-ECO-{DateTime.UtcNow:yyyyMMddHHmmssffff}"
            : correlationId;

    private static int CountList(object value)
    {
        if (value is System.Collections.IList list)
            return list.Count;
        return 0;
    }

    private static List<string> FlattenVaultIds(object inv)
    {
        var ids = new List<string>();
        if (inv is Dictionary<string, object> dict)
        {
            foreach (var key in new[] { "royal_dragon", "corporate", "crypto" })
            {
                if (!dict.TryGetValue(key, out var listObj) || listObj is not System.Collections.IEnumerable enumerable)
                    continue;

                foreach (var item in enumerable)
                {
                    if (item is RoyalVaultEntry royal)
                        ids.Add(royal.VaultId);
                    else if (item != null)
                    {
                        var prop = item.GetType().GetProperty("vault_id")
                            ?? item.GetType().GetProperty("VaultId");
                        if (prop?.GetValue(item) is string id)
                            ids.Add(id);
                    }
                }
            }
        }

        return ids;
    }

    private static string[] BuildCryptoVaultIds()
    {
        var ids = Enumerable.Range(1, 12).Select(i => $"KV-CRY-{i:D3}").ToList();
        ids.Add("KV-CRYPTO-90B");
        return ids.ToArray();
    }

    private sealed class HealthProbeResult
    {
        public string Id { get; set; } = "";
        public string Url { get; set; } = "";
        public bool Healthy { get; set; }
        public int? StatusCode { get; set; }
        public string? Detail { get; set; }
    }

    private sealed class RoyalDragonDocument
    {
        public List<RoyalDragonVaultYaml>? Vaults { get; set; }
    }

    private sealed class RoyalDragonVaultYaml
    {
        public string? VaultId { get; set; }
        public string? Mandate { get; set; }
        public string? Role { get; set; }
        public string? Currency { get; set; }
        public string? State { get; set; }
    }

    private sealed class RoyalVaultEntry
    {
        public string VaultId { get; set; } = "";
        public string Family { get; set; } = "";
        public string? Mandate { get; set; }
        public string? Role { get; set; }
        public string? Currency { get; set; }
        public string State { get; set; } = "ACTIVE";
    }

    private sealed class VaultRegistryDocument
    {
        public string Version { get; set; } = "1.0.0";
        public string Tag { get; set; } = "";
        public VaultFamiliesYaml Families { get; set; } = new();
        public object? Korechain { get; set; }
        public string[] CrossIntegrationTargets { get; set; } = Array.Empty<string>();
        public List<HealthProbeYaml> HealthProbes { get; set; } = new();
    }

    private sealed class VaultFamiliesYaml
    {
        public CorporateFamilyYaml? Corporate { get; set; }
        public CryptoFamilyYaml? Crypto { get; set; }
        public DeclarationFamilyYaml? RoyalVaultAmitis { get; set; }
        public DeclarationFamilyYaml? Omega777BarclaysTokenisationM1 { get; set; }
    }

    private sealed class DeclarationFamilyYaml
    {
        public string? ConfigRef { get; set; }
        public string? Type { get; set; }
        public string? Purpose { get; set; }
        public string? VaultClass { get; set; }
        public string? Bank { get; set; }
        public string? Asset { get; set; }
        public string? Status { get; set; }
    }

    private sealed class VaultDeclarationDocument
    {
        public List<DeclarationVaultYaml>? Vaults { get; set; }
        public DeclarationWalletYaml? Wallet { get; set; }
    }

    private sealed class DeclarationVaultYaml
    {
        public string? VaultId { get; set; }
        public string? Role { get; set; }
        public string? Currency { get; set; }
        public string? State { get; set; }
    }

    private sealed class DeclarationWalletYaml
    {
        public string? WalletId { get; set; }
        public string? Status { get; set; }
    }

    private sealed class CorporateFamilyYaml
    {
        public string[] SeedIds { get; set; } = Array.Empty<string>();
    }

    private sealed class CryptoFamilyYaml
    {
        public string[] Currencies { get; set; } = Array.Empty<string>();
    }

    private sealed class HealthProbeYaml
    {
        public string? Id { get; set; }
        public string? Url { get; set; }
        public string? Path { get; set; }
    }
}
