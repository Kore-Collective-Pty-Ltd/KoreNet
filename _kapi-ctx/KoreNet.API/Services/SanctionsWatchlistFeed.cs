using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;
using System.Xml.Linq;
using global::Common.Fabric.Compliance;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    /// <summary>
    /// Supplies the sanctions watchlist consumed by omega30-sanctions-intelligence
    /// through GET /api/v1/sanc/snapshot. Fetches the public OFAC SDN, UN Security
    /// Council consolidated, EU consolidated and UK FCDO lists, caches them in
    /// memory, and falls back to the KoreNet seed list (source=other) when live
    /// sources are unreachable. Entries are published sanctions data, never
    /// fabricated.
    /// </summary>
    public sealed class SanctionsWatchlistFeed : IHostedService
    {
        public sealed record WatchlistEntryDto(
            string Id,
            string Name,
            string Source,
            string Program,
            string Country,
            string[] Aliases);

        private static readonly TimeSpan CacheTtl = TimeSpan.FromHours(6);
        // The SLS export host (sanctionslistservice.ofac.treas.gov) is served by
        // an edge that resets .NET ClientHellos on some cluster egress paths
        // (curl from the same pod succeeds). www.treasury.gov hosts the same
        // SDN.CSV on different edge infra; try it first, SLS as fallback.
        private static readonly string[] OfacSdnCsvUrls =
        {
            "https://www.treasury.gov/ofac/downloads/sdn.csv",
            "https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/SDN.CSV",
        };
        private const string UnConsolidatedXmlUrl =
            "https://scsanctions.un.org/resources/xml/en/consolidated.xml";
        // The FSF download URL requires the public token the Commission publishes
        // itself (base64 "token-2017"); requests without it are answered 403.
        private const string EuSanctionsXmlUrl =
            "https://webgate.ec.europa.eu/fsd/fsf/public/files/xmlFullSanctionsList_1_1/content?token=dG9rZW4tMjAxNw";
        // UK Sanctions List (FCDO) — sole UK source since the OFSI Consolidated
        // List closed 28 Jan 2026. One CSV row per name; dedupe by Unique ID.
        private const string UkSanctionsCsvUrl =
            "https://sanctionslist.fcdo.gov.uk/docs/UK-Sanctions-List.csv";

        private readonly IHttpClientFactory? _httpClientFactory;
        private readonly ILogger<SanctionsWatchlistFeed> _logger;
        private readonly SemaphoreSlim _refreshLock = new(1, 1);
        private IReadOnlyList<WatchlistEntryDto>? _cache;
        private DateTime _cacheFetchedAt = DateTime.MinValue;

        public SanctionsWatchlistFeed(
            ILogger<SanctionsWatchlistFeed> logger,
            IHttpClientFactory? httpClientFactory = null)
        {
            _logger = logger;
            _httpClientFactory = httpClientFactory;
        }

        /// <summary>
        /// Warms the watchlist cache at host startup so the first snapshot
        /// request after a rollout does not block on remote list fetches.
        /// </summary>
        public Task StartAsync(CancellationToken cancellationToken)
        {
            _ = Task.Run(async () =>
            {
                try
                {
                    await GetEntriesAsync(CancellationToken.None);
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Sanctions watchlist startup warmup failed");
                }
            });
            return Task.CompletedTask;
        }

        public Task StopAsync(CancellationToken cancellationToken) => Task.CompletedTask;

        public async Task<IReadOnlyList<WatchlistEntryDto>> GetEntriesAsync(CancellationToken ct = default)
        {
            if (_cache is { } cached)
            {
                if (DateTime.UtcNow - _cacheFetchedAt < CacheTtl)
                    return cached;

                // Stale-while-revalidate: serve the stale list immediately and
                // refresh in the background so callers never block on remote
                // fetches (upstream consumers have a 10s timeout).
                _ = Task.Run(() => RefreshAsync(CancellationToken.None));
                return cached;
            }

            return await RefreshAsync(ct);
        }

        private async Task<IReadOnlyList<WatchlistEntryDto>> RefreshAsync(CancellationToken ct)
        {
            if (!await _refreshLock.WaitAsync(TimeSpan.FromSeconds(30), ct))
                return _cache ?? SeedEntries();

            try
            {
                if (_cache is { } fresh && DateTime.UtcNow - _cacheFetchedAt < CacheTtl)
                    return fresh;

                var entries = await FetchAllAsync(ct);
                var hasLiveEntries = entries.Any(e => e.Source is "ofac" or "un" or "eu" or "uk");

                if (hasLiveEntries || _cache is null)
                {
                    _cache = entries;
                    // Seed-only results are never marked fresh: the next call
                    // serves them but keeps retrying live sources in the
                    // background until a real list loads.
                    _cacheFetchedAt = hasLiveEntries ? DateTime.UtcNow : DateTime.MinValue;
                }
                else
                {
                    _logger.LogWarning(
                        "Watchlist refresh produced no live entries; retaining previous cache");
                }

                return _cache!;
            }
            finally
            {
                _refreshLock.Release();
            }
        }

        private async Task<IReadOnlyList<WatchlistEntryDto>> FetchAllAsync(CancellationToken ct)
        {
            var client = _httpClientFactory?.CreateClient("SanctionsWatchlistFeed")
                ?? new HttpClient { Timeout = TimeSpan.FromSeconds(60) };

            var tasks = new List<Task<IEnumerable<WatchlistEntryDto>>>
            {
                FetchOfacAsync(client, ct),
                FetchUnAsync(client, ct),
                FetchEuAsync(client, ct),
                FetchUkAsync(client, ct),
            };
            await Task.WhenAll(tasks);

            var entries = tasks.SelectMany(t => t.Result).ToList();
            if (entries.Count == 0)
            {
                _logger.LogWarning(
                    "All live sanctions sources unreachable; serving {Count} seed entries (source=other)",
                    WatchlistService.SeedEntities.Count);
                return SeedEntries();
            }

            _logger.LogInformation(
                "Sanctions watchlist refreshed: {Count} entries", entries.Count);
            return entries;
        }

        private async Task<IEnumerable<WatchlistEntryDto>> FetchOfacAsync(HttpClient client, CancellationToken ct)
        {
            try
            {
                string? csv = null;
                Exception? lastFetchError = null;
                foreach (var url in OfacSdnCsvUrls)
                {
                    try
                    {
                        csv = await client.GetStringAsync(url, ct);
                        break;
                    }
                    catch (Exception ex) when (ex is not OperationCanceledException)
                    {
                        lastFetchError = ex;
                    }
                }
                if (csv is null)
                    throw lastFetchError ?? new InvalidOperationException("No OFAC source configured");
                var entries = new List<WatchlistEntryDto>();
                foreach (var line in csv.Split('\n', StringSplitOptions.RemoveEmptyEntries).Skip(1))
                {
                    var fields = ParseCsvLine(line);
                    if (fields.Count < 2)
                        continue;
                    var name = fields[1].Trim().Trim('"');
                    if (string.IsNullOrWhiteSpace(name) || name.Length <= 2)
                        continue;
                    entries.Add(new WatchlistEntryDto(
                        Id: fields.Count > 0 ? fields[0].Trim().Trim('"') : name,
                        Name: name,
                        Source: "ofac",
                        Program: fields.Count > 3 ? fields[3].Trim().Trim('"') : string.Empty,
                        Country: string.Empty,
                        Aliases: Array.Empty<string>()));
                }
                return entries;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "OFAC SDN fetch failed; continuing with remaining sources");
                return Enumerable.Empty<WatchlistEntryDto>();
            }
        }

        private async Task<IEnumerable<WatchlistEntryDto>> FetchUnAsync(HttpClient client, CancellationToken ct)
        {
            try
            {
                var xml = await client.GetStringAsync(UnConsolidatedXmlUrl, ct);
                var doc = XDocument.Parse(xml);
                var entries = new List<WatchlistEntryDto>();
                foreach (var kind in new[] { "INDIVIDUAL", "ENTITY" })
                {
                    foreach (var el in doc.Descendants(kind))
                    {
                        var id = el.Element("DATAID")?.Value?.Trim() ?? string.Empty;
                        var program = el.Element("UN_LIST_TYPE")?.Value?.Trim() ?? string.Empty;
                        var country = el.Descendants("NATIONALITY")
                            .Select(n => n.Element("VALUE")?.Value)
                            .FirstOrDefault(v => !string.IsNullOrWhiteSpace(v))?.Trim()
                            ?? el.Element("COUNTRY")?.Value?.Trim() ?? string.Empty;

                        var mainParts = kind == "INDIVIDUAL"
                            ? new[] { el.Element("FIRST_NAME")?.Value, el.Element("SECOND_NAME")?.Value }
                            : new[] { el.Element("NAME")?.Value };
                        var name = string.Join(' ',
                            mainParts.Where(p => !string.IsNullOrWhiteSpace(p))
                                .Select(p => p!.Trim()));
                        if (string.IsNullOrWhiteSpace(name))
                            continue;

                        var aliases = el.Descendants()
                            .Where(a => a.Name.LocalName.EndsWith("_ALIAS", StringComparison.Ordinal))
                            .Select(a => a.Element("ALIAS_NAME")?.Value?.Trim())
                            .Where(v => !string.IsNullOrWhiteSpace(v))
                            .Cast<string>()
                            .Distinct()
                            .Take(10)
                            .ToArray();

                        entries.Add(new WatchlistEntryDto(
                            Id: id.Length > 0 ? id : name,
                            Name: name,
                            Source: "un",
                            Program: program,
                            Country: country,
                            Aliases: aliases));
                    }
                }
                return entries;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "UN consolidated fetch failed; continuing with remaining sources");
                return Enumerable.Empty<WatchlistEntryDto>();
            }
        }

        private async Task<IEnumerable<WatchlistEntryDto>> FetchEuAsync(HttpClient client, CancellationToken ct)
        {
            try
            {
                var xml = await client.GetStringAsync(EuSanctionsXmlUrl, ct);
                var doc = XDocument.Parse(xml);
                var entries = new List<WatchlistEntryDto>();
                var index = 0;
                // FSF v1.1: <sanctionEntity euReferenceNumber="EU.27.28"> wraps
                // <nameAlias wholeName="..."> rows — names live in attributes.
                foreach (var entity in doc.Descendants().Where(e => e.Name.LocalName == "sanctionEntity"))
                {
                    var euRef = entity.Attribute("euReferenceNumber")?.Value?.Trim() ?? string.Empty;
                    var program = entity.Elements().FirstOrDefault(e => e.Name.LocalName == "regulation")
                        ?.Attribute("programme")?.Value?.Trim() ?? string.Empty;
                    var country = entity.Elements().FirstOrDefault(e => e.Name.LocalName == "citizenship")
                        ?.Attribute("countryDescription")?.Value?.Trim() ?? string.Empty;
                    foreach (var alias in entity.Elements().Where(e => e.Name.LocalName == "nameAlias"))
                    {
                        var name = alias.Attribute("wholeName")?.Value?.Trim();
                        if (string.IsNullOrWhiteSpace(name))
                            continue;
                        index++;
                        entries.Add(new WatchlistEntryDto(
                            Id: euRef.Length > 0 ? $"{euRef}-{alias.Attribute("logicalId")?.Value ?? index.ToString()}" : $"eu-{index}",
                            Name: name,
                            Source: "eu",
                            Program: program,
                            Country: country,
                            Aliases: Array.Empty<string>()));
                    }
                }
                return entries;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "EU consolidated fetch failed; continuing with remaining sources");
                return Enumerable.Empty<WatchlistEntryDto>();
            }
        }

        private async Task<IEnumerable<WatchlistEntryDto>> FetchUkAsync(HttpClient client, CancellationToken ct)
        {
            try
            {
                var csv = await client.GetStringAsync(UkSanctionsCsvUrl, ct);
                // Row 1 is "Report Date:", row 2 the header; data starts row 3.
                // One row per name: "Primary Name" rows carry the canonical name,
                // every other name-type row for the same Unique ID is an alias.
                var primaries = new Dictionary<string, WatchlistEntryDto>(StringComparer.Ordinal);
                var aliases = new Dictionary<string, List<string>>(StringComparer.Ordinal);
                foreach (var line in csv.Split('\n', StringSplitOptions.RemoveEmptyEntries).Skip(2))
                {
                    var fields = ParseCsvLine(line);
                    if (fields.Count < 17)
                        continue;
                    var uniqueId = fields[1].Trim().Trim('"');
                    if (uniqueId.Length == 0)
                        continue;
                    var name = fields[4].Trim().Trim('"');
                    if (name.Length == 0)
                    {
                        name = string.Join(' ', fields.Skip(5).Take(5)
                            .Select(f => f.Trim().Trim('"'))
                            .Where(s => s.Length > 0));
                    }
                    if (name.Length <= 2)
                        continue;
                    if (fields[10].Trim().Trim('"').Equals("Primary Name", StringComparison.OrdinalIgnoreCase))
                    {
                        primaries[uniqueId] = new WatchlistEntryDto(
                            Id: uniqueId,
                            Name: name,
                            Source: "uk",
                            Program: fields[16].Trim().Trim('"'),
                            Country: fields.Count > 29 ? fields[29].Trim().Trim('"') : string.Empty,
                            Aliases: Array.Empty<string>());
                    }
                    else
                    {
                        if (!aliases.TryGetValue(uniqueId, out var list))
                            aliases[uniqueId] = list = new List<string>();
                        if (list.Count < 10 && !list.Contains(name))
                            list.Add(name);
                    }
                }
                return primaries.Select(kv => kv.Value with
                {
                    Aliases = aliases.TryGetValue(kv.Key, out var a) ? a.ToArray() : kv.Value.Aliases
                }).ToList();
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "UK FCDO sanctions list fetch failed; continuing with remaining sources");
                return Enumerable.Empty<WatchlistEntryDto>();
            }
        }

        private static List<WatchlistEntryDto> SeedEntries() =>
            WatchlistService.SeedEntities
                .Select((n, i) => new WatchlistEntryDto(
                    Id: $"seed-{i + 1}", Name: n, Source: "other",
                    Program: string.Empty, Country: string.Empty,
                    Aliases: Array.Empty<string>()))
                .ToList();

        private static List<string> ParseCsvLine(string line)
        {
            var fields = new List<string>();
            var current = new System.Text.StringBuilder();
            var inQuotes = false;
            foreach (var c in line)
            {
                if (c == '"')
                    inQuotes = !inQuotes;
                else if (c == ',' && !inQuotes)
                {
                    fields.Add(current.ToString());
                    current.Clear();
                }
                else
                {
                    current.Append(c);
                }
            }
            fields.Add(current.ToString());
            return fields;
        }
    }
}
