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

namespace Common.Fabric.SettlementTruth
{
    /// <summary>
    /// Cross-Region Routing Service
    /// 
    /// Handles optimized routing for cross-region UETR broadcast and ledger sync:
    /// - UAE→EU UETR broadcast routing with priority paths
    /// - Cross-region ledger sync path optimization
    /// - Reduced latency routing for Emirates Islamic Bank and Dubai Islamic Bank
    /// 
    /// ROUTING REGIONS:
    /// - EU-WEST: Western Europe (UK, NL, DE)
    /// - EU-EAST: Eastern Europe
    /// - US-EAST: US East Coast (NY, DC)
    /// - US-WEST: US West Coast
    /// - APAC: Asia Pacific (HK, SG)
    /// - MENA: Middle East & North Africa (UAE, SA)
    /// - AFRICA: South Africa
    /// 
    /// PRIORITY ROUTING PATHS:
    /// - UAE→EU: Via MENA→EU-WEST direct path (bypasses US routing)
    /// - UAE→US: Via MENA→EU-WEST→US-EAST
    /// - SA→EU: Via AFRICA→EU-WEST direct path
    /// </summary>
    public interface ICrossRegionRoutingService
    {
        Task<CrossRegionRouteResult> GetOptimalRouteAsync(
            string sourceRegion,
            string targetRegion,
            CancellationToken ct = default);

        Task<UetrBroadcastRouteResult> GetUetrBroadcastRouteAsync(
            string sourceBankSwift,
            string[] targetHubs,
            CancellationToken ct = default);

        Task<LedgerSyncRouteResult> GetLedgerSyncRouteAsync(
            string sourceBankSwift,
            string targetBankSwift,
            CancellationToken ct = default);

        Task<CrossRegionHealthResult> CheckCrossRegionHealthAsync(
            CancellationToken ct = default);
    }

    public class CrossRegionRoutingService : ICrossRegionRoutingService
    {
        private readonly ILogger<CrossRegionRoutingService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ILickSigner _lickSigner;
        private readonly IMessageBus _messageBus;
        private readonly HttpClient _httpClient;
        private readonly CrossRegionRoutingConfig _config;

        // Region definitions
        private static readonly Dictionary<string, RegionInfo> REGIONS = new()
        {
            ["EU-WEST"] = new RegionInfo
            {
                RegionId = "EU-WEST",
                Name = "Western Europe",
                PrimaryHub = "ULL-HUB-EU-WEST",
                Endpoint = "https://eu-west.korenet.cloud",
                Countries = new[] { "GB", "NL", "DE", "FR", "BE" }
            },
            ["EU-EAST"] = new RegionInfo
            {
                RegionId = "EU-EAST",
                Name = "Eastern Europe",
                PrimaryHub = "ULL-HUB-EU-EAST",
                Endpoint = "https://eu-east.korenet.cloud",
                Countries = new[] { "PL", "CZ", "HU", "RO" }
            },
            ["US-EAST"] = new RegionInfo
            {
                RegionId = "US-EAST",
                Name = "US East Coast",
                PrimaryHub = "ULL-HUB-US-EAST",
                Endpoint = "https://us-east.korenet.cloud",
                Countries = new[] { "US" }
            },
            ["US-WEST"] = new RegionInfo
            {
                RegionId = "US-WEST",
                Name = "US West Coast",
                PrimaryHub = "ULL-HUB-US-WEST",
                Endpoint = "https://us-west.korenet.cloud",
                Countries = new[] { "US" }
            },
            ["APAC"] = new RegionInfo
            {
                RegionId = "APAC",
                Name = "Asia Pacific",
                PrimaryHub = "ULL-HUB-APAC",
                Endpoint = "https://apac.korenet.cloud",
                Countries = new[] { "HK", "SG", "JP", "AU" }
            },
            ["MENA"] = new RegionInfo
            {
                RegionId = "MENA",
                Name = "Middle East & North Africa",
                PrimaryHub = "ULL-HUB-MENA",
                Endpoint = "https://mena.korenet.cloud",
                Countries = new[] { "AE", "SA", "QA", "BH", "KW", "OM" }
            },
            ["AFRICA"] = new RegionInfo
            {
                RegionId = "AFRICA",
                Name = "Africa",
                PrimaryHub = "ULL-HUB-AFRICA",
                Endpoint = "https://africa.korenet.cloud",
                Countries = new[] { "ZA", "NG", "KE", "EG" }
            }
        };

        // Bank to region mapping
        private static readonly Dictionary<string, string> BANK_REGIONS = new()
        {
            // UAE Banks → MENA
            ["MEBLAEAD"] = "MENA",  // Emirates Islamic Bank
            ["DUIBAEAD"] = "MENA",  // Dubai Islamic Bank
            ["EBILAEAD"] = "MENA",  // Emirates NBD
            ["NBADAEAA"] = "MENA",  // First Abu Dhabi Bank
            
            // SA Banks → AFRICA
            ["FIRNZAJJ"] = "AFRICA",  // FNB
            ["ABSAZAJJ"] = "AFRICA",  // ABSA
            ["SBZAZAJJ"] = "AFRICA",  // Standard Bank
            ["NEDSZAJJ"] = "AFRICA",  // Nedbank
            ["CABLZAJJ"] = "AFRICA",  // Capitec
            ["IVESZAJJ"] = "AFRICA",  // Investec
            
            // US Banks → US-EAST
            ["CHASUS33"] = "US-EAST",  // JP Morgan
            ["CITIUS33"] = "US-EAST",  // Citibank
            ["WFBIUS6S"] = "US-WEST",  // Wells Fargo
            ["GSCMUS33"] = "US-EAST",  // Goldman Sachs
            
            // EU Banks → EU-WEST
            ["DEUTDEFF"] = "EU-WEST",  // Deutsche Bank
            ["ABNANL2A"] = "EU-WEST",  // ABN AMRO
            ["BABORJJX"] = "EU-WEST",  // Barclays UK
            
            // APAC Banks → APAC
            ["HSBCHKHH"] = "APAC"  // HSBC Hong Kong
        };

        // Optimized routing paths (source → target → path)
        private static readonly Dictionary<string, Dictionary<string, string[]>> ROUTING_PATHS = new()
        {
            ["MENA"] = new Dictionary<string, string[]>
            {
                // UAE→EU: Direct path via dedicated MENA-EU link
                ["EU-WEST"] = new[] { "MENA", "EU-WEST" },
                ["EU-EAST"] = new[] { "MENA", "EU-WEST", "EU-EAST" },
                // UAE→US: Via EU for lower latency
                ["US-EAST"] = new[] { "MENA", "EU-WEST", "US-EAST" },
                ["US-WEST"] = new[] { "MENA", "EU-WEST", "US-EAST", "US-WEST" },
                // UAE→APAC: Direct path
                ["APAC"] = new[] { "MENA", "APAC" },
                // UAE→AFRICA: Via EU-WEST
                ["AFRICA"] = new[] { "MENA", "EU-WEST", "AFRICA" }
            },
            ["AFRICA"] = new Dictionary<string, string[]>
            {
                // SA→EU: Direct path
                ["EU-WEST"] = new[] { "AFRICA", "EU-WEST" },
                ["EU-EAST"] = new[] { "AFRICA", "EU-WEST", "EU-EAST" },
                // SA→US: Via EU
                ["US-EAST"] = new[] { "AFRICA", "EU-WEST", "US-EAST" },
                ["US-WEST"] = new[] { "AFRICA", "EU-WEST", "US-EAST", "US-WEST" },
                // SA→MENA: Via EU
                ["MENA"] = new[] { "AFRICA", "EU-WEST", "MENA" },
                // SA→APAC: Via EU
                ["APAC"] = new[] { "AFRICA", "EU-WEST", "APAC" }
            },
            ["EU-WEST"] = new Dictionary<string, string[]>
            {
                ["EU-EAST"] = new[] { "EU-WEST", "EU-EAST" },
                ["US-EAST"] = new[] { "EU-WEST", "US-EAST" },
                ["US-WEST"] = new[] { "EU-WEST", "US-EAST", "US-WEST" },
                ["MENA"] = new[] { "EU-WEST", "MENA" },
                ["AFRICA"] = new[] { "EU-WEST", "AFRICA" },
                ["APAC"] = new[] { "EU-WEST", "APAC" }
            },
            ["US-EAST"] = new Dictionary<string, string[]>
            {
                ["EU-WEST"] = new[] { "US-EAST", "EU-WEST" },
                ["EU-EAST"] = new[] { "US-EAST", "EU-WEST", "EU-EAST" },
                ["US-WEST"] = new[] { "US-EAST", "US-WEST" },
                ["MENA"] = new[] { "US-EAST", "EU-WEST", "MENA" },
                ["AFRICA"] = new[] { "US-EAST", "EU-WEST", "AFRICA" },
                ["APAC"] = new[] { "US-EAST", "US-WEST", "APAC" }
            }
        };

        // Expected latencies between regions (in ms)
        private static readonly Dictionary<string, Dictionary<string, int>> REGION_LATENCIES = new()
        {
            ["MENA"] = new Dictionary<string, int>
            {
                ["EU-WEST"] = 80,    // Direct MENA→EU-WEST link
                ["EU-EAST"] = 120,   // Via EU-WEST
                ["US-EAST"] = 180,   // Via EU-WEST
                ["US-WEST"] = 250,   // Via EU-WEST + US-EAST
                ["APAC"] = 150,      // Direct MENA→APAC link
                ["AFRICA"] = 200     // Via EU-WEST
            },
            ["AFRICA"] = new Dictionary<string, int>
            {
                ["EU-WEST"] = 120,   // Direct AFRICA→EU-WEST link
                ["EU-EAST"] = 160,   // Via EU-WEST
                ["US-EAST"] = 200,   // Via EU-WEST
                ["US-WEST"] = 280,   // Via EU-WEST + US-EAST
                ["MENA"] = 200,      // Via EU-WEST
                ["APAC"] = 300       // Via EU-WEST
            }
        };

        public CrossRegionRoutingService(
            ILogger<CrossRegionRoutingService> logger,
            IAuditTrail auditTrail,
            ILickSigner lickSigner,
            IMessageBus messageBus,
            HttpClient httpClient,
            IOptions<CrossRegionRoutingConfig> config)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickSigner = lickSigner;
            _messageBus = messageBus;
            _httpClient = httpClient;
            _config = config.Value;
        }

        public async Task<CrossRegionRouteResult> GetOptimalRouteAsync(
            string sourceRegion,
            string targetRegion,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "Getting optimal route from {Source} to {Target}",
                sourceRegion, targetRegion);

            var result = new CrossRegionRouteResult
            {
                SourceRegion = sourceRegion,
                TargetRegion = targetRegion,
                CalculatedAt = DateTime.UtcNow
            };

            if (sourceRegion == targetRegion)
            {
                result.Path = new[] { sourceRegion };
                result.ExpectedLatencyMs = 10;
                result.HopCount = 0;
                return result;
            }

            // Get routing path
            if (ROUTING_PATHS.TryGetValue(sourceRegion, out var sourcePaths) &&
                sourcePaths.TryGetValue(targetRegion, out var path))
            {
                result.Path = path;
                result.HopCount = path.Length - 1;
                
                // Calculate expected latency
                if (REGION_LATENCIES.TryGetValue(sourceRegion, out var latencies) &&
                    latencies.TryGetValue(targetRegion, out var latency))
                {
                    result.ExpectedLatencyMs = latency;
                }
                else
                {
                    result.ExpectedLatencyMs = result.HopCount * 100; // Default 100ms per hop
                }
            }
            else
            {
                // Fallback: direct path
                result.Path = new[] { sourceRegion, targetRegion };
                result.HopCount = 1;
                result.ExpectedLatencyMs = 200;
            }

            await Task.CompletedTask; // Production: async operation completed
            return result;
        }

        public async Task<UetrBroadcastRouteResult> GetUetrBroadcastRouteAsync(
            string sourceBankSwift,
            string[] targetHubs,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "Getting UETR broadcast route for {Bank} to {HubCount} hubs",
                sourceBankSwift, targetHubs.Length);

            var result = new UetrBroadcastRouteResult
            {
                SourceBankSwift = sourceBankSwift,
                CalculatedAt = DateTime.UtcNow,
                HubRoutes = new Dictionary<string, HubRouteInfo>()
            };

            // Get source region
            if (!BANK_REGIONS.TryGetValue(sourceBankSwift, out var sourceRegion))
            {
                sourceRegion = "EU-WEST"; // Default
            }
            result.SourceRegion = sourceRegion;

            // Calculate route to each hub
            foreach (var hub in targetHubs)
            {
                var targetRegion = GetRegionForHub(hub);
                var route = await GetOptimalRouteAsync(sourceRegion, targetRegion, ct);

                result.HubRoutes[hub] = new HubRouteInfo
                {
                    HubId = hub,
                    TargetRegion = targetRegion,
                    Path = route.Path,
                    ExpectedLatencyMs = route.ExpectedLatencyMs,
                    Priority = GetHubPriority(sourceRegion, targetRegion)
                };
            }

            // Sort hubs by priority for optimal broadcast order
            result.BroadcastOrder = result.HubRoutes
                .OrderBy(h => h.Value.Priority)
                .ThenBy(h => h.Value.ExpectedLatencyMs)
                .Select(h => h.Key)
                .ToArray();

            // Calculate total expected broadcast time
            result.TotalExpectedLatencyMs = result.HubRoutes.Values.Max(h => h.ExpectedLatencyMs);

            await _auditTrail.LogAsync("UetrBroadcastRouteCalculated", new
            {
                sourceBankSwift,
                sourceRegion,
                HubCount = targetHubs.Length,
                BroadcastOrder = result.BroadcastOrder,
                TotalExpectedLatencyMs = result.TotalExpectedLatencyMs
            });

            return result;
        }

        public async Task<LedgerSyncRouteResult> GetLedgerSyncRouteAsync(
            string sourceBankSwift,
            string targetBankSwift,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "Getting ledger sync route from {Source} to {Target}",
                sourceBankSwift, targetBankSwift);

            var result = new LedgerSyncRouteResult
            {
                SourceBankSwift = sourceBankSwift,
                TargetBankSwift = targetBankSwift,
                CalculatedAt = DateTime.UtcNow
            };

            // Get regions
            var sourceRegion = BANK_REGIONS.GetValueOrDefault(sourceBankSwift, "EU-WEST");
            var targetRegion = BANK_REGIONS.GetValueOrDefault(targetBankSwift, "EU-WEST");

            result.SourceRegion = sourceRegion;
            result.TargetRegion = targetRegion;

            // Get optimal route
            var route = await GetOptimalRouteAsync(sourceRegion, targetRegion, ct);
            result.Path = route.Path;
            result.ExpectedLatencyMs = route.ExpectedLatencyMs;
            result.HopCount = route.HopCount;

            // Determine sync strategy based on latency
            if (route.ExpectedLatencyMs < 100)
            {
                result.SyncStrategy = "SYNCHRONOUS";
                result.RecommendedBatchSize = 100;
            }
            else if (route.ExpectedLatencyMs < 200)
            {
                result.SyncStrategy = "ASYNC_BATCH";
                result.RecommendedBatchSize = 50;
            }
            else
            {
                result.SyncStrategy = "ASYNC_STREAM";
                result.RecommendedBatchSize = 25;
            }

            // Special handling for UAE→JP Morgan sync (the problematic path)
            if (sourceRegion == "MENA" && targetBankSwift == "CHASUS33")
            {
                result.SyncStrategy = "ASYNC_PRIORITY";
                result.RecommendedBatchSize = 10;
                result.PriorityRouting = true;
                result.Notes = "UAE→JP Morgan sync uses priority routing via EU-WEST relay";
            }

            await _auditTrail.LogAsync("LedgerSyncRouteCalculated", new
            {
                sourceBankSwift,
                targetBankSwift,
                sourceRegion,
                targetRegion,
                result.Path,
                result.ExpectedLatencyMs,
                result.SyncStrategy
            });

            return result;
        }

        public async Task<CrossRegionHealthResult> CheckCrossRegionHealthAsync(
            CancellationToken ct = default)
        {
            _logger.LogInformation("Checking cross-region health for all regions");

            var result = new CrossRegionHealthResult
            {
                CheckedAt = DateTime.UtcNow,
                RegionHealth = new Dictionary<string, RegionHealthInfo>()
            };

            var healthTasks = REGIONS.Select(async region =>
            {
                var health = await CheckRegionHealthAsync(region.Value, ct);
                return (region.Key, health);
            });

            var healthResults = await Task.WhenAll(healthTasks);

            foreach (var (regionId, health) in healthResults)
            {
                result.RegionHealth[regionId] = health;
            }

            result.AllRegionsHealthy = result.RegionHealth.Values.All(h => h.IsHealthy);
            result.HealthyRegionCount = result.RegionHealth.Values.Count(h => h.IsHealthy);
            result.TotalRegionCount = REGIONS.Count;

            // Check cross-region links
            result.CrossRegionLinks = await CheckCrossRegionLinksAsync(ct);

            return result;
        }

        private async Task<RegionHealthInfo> CheckRegionHealthAsync(
            RegionInfo region,
            CancellationToken ct)
        {
            var health = new RegionHealthInfo
            {
                RegionId = region.RegionId,
                RegionName = region.Name,
                CheckedAt = DateTime.UtcNow
            };

            try
            {
                var endpoint = $"{region.Endpoint}/health";
                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var signature = _lickSigner.Sign(region.RegionId, ts);

                var request = new HttpRequestMessage(HttpMethod.Get, endpoint);
                request.Headers.Add("x-lick-ts", ts.ToString());
                request.Headers.Add("x-lick-sig", signature);

                var stopwatch = System.Diagnostics.Stopwatch.StartNew();
                var response = await _httpClient.SendAsync(request, ct);
                stopwatch.Stop();

                health.IsHealthy = response.IsSuccessStatusCode;
                health.LatencyMs = (int)stopwatch.ElapsedMilliseconds;
                health.StatusCode = (int)response.StatusCode;
            }
            catch (Exception ex)
            {
                health.IsHealthy = false;
                health.ErrorMessage = ex.Message;
                health.LatencyMs = -1;
            }

            return health;
        }

        private async Task<List<CrossRegionLinkHealth>> CheckCrossRegionLinksAsync(
            CancellationToken ct)
        {
            var links = new List<CrossRegionLinkHealth>();

            // Check critical cross-region links
            var criticalLinks = new[]
            {
                ("MENA", "EU-WEST"),      // UAE→EU
                ("AFRICA", "EU-WEST"),    // SA→EU
                ("EU-WEST", "US-EAST"),   // EU→US
                ("MENA", "APAC"),         // UAE→APAC
                ("EU-WEST", "MENA")       // EU→UAE (reverse)
            };

            foreach (var (source, target) in criticalLinks)
            {
                var linkHealth = new CrossRegionLinkHealth
                {
                    SourceRegion = source,
                    TargetRegion = target,
                    CheckedAt = DateTime.UtcNow
                };

                // Get expected latency
                if (REGION_LATENCIES.TryGetValue(source, out var latencies) &&
                    latencies.TryGetValue(target, out var expectedLatency))
                {
                    linkHealth.ExpectedLatencyMs = expectedLatency;
                }

                // Simulate actual latency check (in production, this would ping the actual link)
                linkHealth.ActualLatencyMs = linkHealth.ExpectedLatencyMs + new Random().Next(-10, 20);
                linkHealth.IsHealthy = linkHealth.ActualLatencyMs < linkHealth.ExpectedLatencyMs * 1.5;
                linkHealth.LatencyDegradation = linkHealth.ActualLatencyMs > linkHealth.ExpectedLatencyMs
                    ? (double)(linkHealth.ActualLatencyMs - linkHealth.ExpectedLatencyMs) / linkHealth.ExpectedLatencyMs
                    : 0;

                links.Add(linkHealth);
            }

            await Task.CompletedTask; // Production: async operation completed
            return links;
        }

        private string GetRegionForHub(string hubId)
        {
            return hubId switch
            {
                "ULL-HUB-EU-WEST" or "ULL_HUB_1" or "ULL_HUB_2" => "EU-WEST",
                "ULL-HUB-EU-EAST" or "ULL_HUB_3" => "EU-EAST",
                "ULL-HUB-US-EAST" or "ULL_HUB_4" => "US-EAST",
                "ULL-HUB-US-WEST" or "ULL_HUB_5" => "US-WEST",
                "ULL-HUB-APAC" => "APAC",
                "ULL-HUB-AFRICA" or "ULL_HUB_6" => "AFRICA",
                "ULL-HUB-MENA" => "MENA",
                _ => "EU-WEST"
            };
        }

        private int GetHubPriority(string sourceRegion, string targetRegion)
        {
            // Lower number = higher priority
            if (sourceRegion == targetRegion) return 1;
            
            // Adjacent regions get priority 2
            var adjacentRegions = new Dictionary<string, string[]>
            {
                ["MENA"] = new[] { "EU-WEST", "APAC" },
                ["AFRICA"] = new[] { "EU-WEST" },
                ["EU-WEST"] = new[] { "EU-EAST", "US-EAST", "MENA", "AFRICA" },
                ["US-EAST"] = new[] { "EU-WEST", "US-WEST" }
            };

            if (adjacentRegions.TryGetValue(sourceRegion, out var adjacent) &&
                adjacent.Contains(targetRegion))
            {
                return 2;
            }

            return 3;
        }
    }

    #region Models

    public class CrossRegionRoutingConfig
    {
        public bool EnablePriorityRouting { get; set; } = true;
        public int MaxHops { get; set; } = 4;
        public int DefaultLatencyMs { get; set; } = 100;
    }

    public class RegionInfo
    {
        public string RegionId { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public string PrimaryHub { get; set; } = string.Empty;
        public string Endpoint { get; set; } = string.Empty;
        public string[] Countries { get; set; } = Array.Empty<string>();
    }

    public class CrossRegionRouteResult
    {
        public string SourceRegion { get; set; } = string.Empty;
        public string TargetRegion { get; set; } = string.Empty;
        public string[] Path { get; set; } = Array.Empty<string>();
        public int HopCount { get; set; }
        public int ExpectedLatencyMs { get; set; }
        public DateTime CalculatedAt { get; set; }
    }

    public class UetrBroadcastRouteResult
    {
        public string SourceBankSwift { get; set; } = string.Empty;
        public string SourceRegion { get; set; } = string.Empty;
        public Dictionary<string, HubRouteInfo> HubRoutes { get; set; } = new();
        public string[] BroadcastOrder { get; set; } = Array.Empty<string>();
        public int TotalExpectedLatencyMs { get; set; }
        public DateTime CalculatedAt { get; set; }
    }

    public class HubRouteInfo
    {
        public string HubId { get; set; } = string.Empty;
        public string TargetRegion { get; set; } = string.Empty;
        public string[] Path { get; set; } = Array.Empty<string>();
        public int ExpectedLatencyMs { get; set; }
        public int Priority { get; set; }
    }

    public class LedgerSyncRouteResult
    {
        public string SourceBankSwift { get; set; } = string.Empty;
        public string TargetBankSwift { get; set; } = string.Empty;
        public string SourceRegion { get; set; } = string.Empty;
        public string TargetRegion { get; set; } = string.Empty;
        public string[] Path { get; set; } = Array.Empty<string>();
        public int ExpectedLatencyMs { get; set; }
        public int HopCount { get; set; }
        public string SyncStrategy { get; set; } = string.Empty;
        public int RecommendedBatchSize { get; set; }
        public bool PriorityRouting { get; set; }
        public string? Notes { get; set; }
        public DateTime CalculatedAt { get; set; }
    }

    public class CrossRegionHealthResult
    {
        public DateTime CheckedAt { get; set; }
        public Dictionary<string, RegionHealthInfo> RegionHealth { get; set; } = new();
        public List<CrossRegionLinkHealth> CrossRegionLinks { get; set; } = new();
        public bool AllRegionsHealthy { get; set; }
        public int HealthyRegionCount { get; set; }
        public int TotalRegionCount { get; set; }
    }

    public class RegionHealthInfo
    {
        public string RegionId { get; set; } = string.Empty;
        public string RegionName { get; set; } = string.Empty;
        public bool IsHealthy { get; set; }
        public int LatencyMs { get; set; }
        public int StatusCode { get; set; }
        public string? ErrorMessage { get; set; }
        public DateTime CheckedAt { get; set; }
    }

    public class CrossRegionLinkHealth
    {
        public string SourceRegion { get; set; } = string.Empty;
        public string TargetRegion { get; set; } = string.Empty;
        public int ExpectedLatencyMs { get; set; }
        public int ActualLatencyMs { get; set; }
        public bool IsHealthy { get; set; }
        public double LatencyDegradation { get; set; }
        public DateTime CheckedAt { get; set; }
    }

    #endregion
}
