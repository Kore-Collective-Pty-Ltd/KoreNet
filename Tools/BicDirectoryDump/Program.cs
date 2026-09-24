// Dumps KORS.GoLive.Module.Services.BicDirectoryRegistry.GetAllBanks() to JSON
// files for consumption by Terraform (Infrastructure/banks/terraform/).
//
// Output layout (rooted at --output-dir):
//   banks.json                                  — full 45k array (BIC entries)
//   banks-by-region/<azure_region>.json         — shard per target Azure region
//   country_region_map.json                     — BIC country code -> Azure region
//   summary.json                                — per-region bank counts + totals
//
// The Azure-region assignment is driven by a deterministic BIC-country ->
// Azure-region table that covers every ISO-3166 jurisdiction present in
// BicDirectoryRegistry. New jurisdictions fall back to the "geo_group"
// default region.

using System.Text.Json;
using KORS.GoLive.Module.Models;
using KORS.GoLive.Module.Services;

namespace KoreNet.Tools.BicDirectoryDump;

internal static class Program
{
    /// <summary>
    /// BIC country code -> preferred Azure region for KoreNet sovereign deployment.
    /// Covers every country present in <see cref="BicDirectoryRegistry"/>.
    /// Falls back to a per-geo-group default for any country not listed.
    /// </summary>
    private static readonly Dictionary<string, string> CountryToAzureRegion = new(StringComparer.OrdinalIgnoreCase)
    {
        // Africa
        ["ZA"] = "southafricanorth", ["NG"] = "southafricanorth", ["KE"] = "southafricanorth",
        ["GH"] = "southafricanorth", ["EG"] = "uaenorth",          ["MA"] = "westeurope",
        ["TZ"] = "southafricanorth", ["UG"] = "southafricanorth",  ["ET"] = "southafricanorth",
        ["MU"] = "southafricanorth", ["BW"] = "southafricanorth",  ["ZM"] = "southafricanorth",
        ["RW"] = "southafricanorth", ["SN"] = "westeurope",        ["CI"] = "westeurope",
        ["CM"] = "westeurope",       ["AO"] = "southafricanorth",  ["MZ"] = "southafricanorth",
        ["TN"] = "westeurope",       ["DZ"] = "westeurope",        ["LY"] = "westeurope",
        ["ZW"] = "southafricanorth", ["MW"] = "southafricanorth",  ["NA"] = "southafricanorth",
        ["LS"] = "southafricanorth", ["SZ"] = "southafricanorth",  ["MG"] = "southafricanorth",
        ["SC"] = "southafricanorth", ["ML"] = "westeurope",        ["BF"] = "westeurope",
        ["NE"] = "westeurope",       ["TG"] = "westeurope",        ["BJ"] = "westeurope",
        ["GA"] = "westeurope",       ["CG"] = "westeurope",        ["CD"] = "westeurope",
        ["SD"] = "uaenorth",         ["SO"] = "uaenorth",          ["ER"] = "uaenorth",
        ["DJ"] = "uaenorth",

        // Europe (TARGET2 / SEPA / SWIFT)
        ["GB"] = "uksouth",          ["DE"] = "germanywestcentral", ["FR"] = "francecentral",
        ["IT"] = "italynorth",       ["ES"] = "spaincentral",       ["NL"] = "westeurope",
        ["BE"] = "westeurope",       ["AT"] = "germanywestcentral", ["CH"] = "switzerlandnorth",
        ["SE"] = "swedencentral",    ["NO"] = "norwayeast",         ["DK"] = "northeurope",
        ["FI"] = "northeurope",      ["IE"] = "northeurope",        ["PT"] = "spaincentral",
        ["GR"] = "italynorth",       ["PL"] = "polandcentral",      ["CZ"] = "germanywestcentral",
        ["HU"] = "polandcentral",    ["RO"] = "polandcentral",      ["BG"] = "polandcentral",
        ["HR"] = "italynorth",       ["SK"] = "polandcentral",      ["SI"] = "italynorth",
        ["LT"] = "polandcentral",    ["LV"] = "polandcentral",      ["EE"] = "polandcentral",
        ["CY"] = "italynorth",       ["MT"] = "italynorth",         ["LU"] = "francecentral",
        ["IS"] = "northeurope",      ["LI"] = "switzerlandnorth",   ["MC"] = "francecentral",
        ["AD"] = "spaincentral",     ["SM"] = "italynorth",         ["RS"] = "polandcentral",
        ["BA"] = "polandcentral",    ["AL"] = "italynorth",         ["MK"] = "italynorth",
        ["ME"] = "italynorth",       ["UA"] = "polandcentral",      ["MD"] = "polandcentral",
        ["GE"] = "polandcentral",    ["AM"] = "polandcentral",      ["AZ"] = "uaenorth",
        ["RU"] = "polandcentral",    ["TR"] = "uaenorth",           ["BY"] = "polandcentral",

        // Americas
        ["US"] = "eastus",           ["CA"] = "canadacentral",      ["MX"] = "centralus",
        ["BR"] = "brazilsouth",      ["AR"] = "brazilsouth",        ["CL"] = "brazilsouth",
        ["CO"] = "brazilsouth",      ["PE"] = "brazilsouth",        ["VE"] = "brazilsouth",
        ["EC"] = "brazilsouth",      ["UY"] = "brazilsouth",        ["PY"] = "brazilsouth",
        ["BO"] = "brazilsouth",      ["PA"] = "centralus",          ["CR"] = "centralus",
        ["GT"] = "centralus",        ["HN"] = "centralus",          ["SV"] = "centralus",
        ["NI"] = "centralus",        ["DO"] = "eastus",             ["JM"] = "eastus",
        ["TT"] = "eastus",           ["BB"] = "eastus",             ["BS"] = "eastus",
        ["BM"] = "eastus",           ["KY"] = "eastus",             ["CW"] = "eastus",
        ["VG"] = "eastus",           ["PR"] = "eastus",             ["HT"] = "eastus",
        ["CU"] = "eastus",           ["SR"] = "brazilsouth",        ["GY"] = "brazilsouth",
        ["BZ"] = "centralus",

        // Asia-Pacific
        ["JP"] = "japaneast",        ["CN"] = "eastasia",           ["HK"] = "eastasia",
        ["SG"] = "southeastasia",    ["AU"] = "australiaeast",      ["NZ"] = "australiaeast",
        ["IN"] = "centralindia",     ["KR"] = "koreacentral",       ["TW"] = "eastasia",
        ["TH"] = "southeastasia",    ["MY"] = "southeastasia",      ["ID"] = "southeastasia",
        ["PH"] = "southeastasia",    ["VN"] = "southeastasia",      ["BD"] = "centralindia",
        ["PK"] = "centralindia",     ["LK"] = "centralindia",       ["MM"] = "southeastasia",
        ["KH"] = "southeastasia",    ["LA"] = "southeastasia",      ["MN"] = "koreacentral",
        ["NP"] = "centralindia",     ["FJ"] = "australiaeast",      ["PG"] = "australiaeast",
        ["BN"] = "southeastasia",    ["MV"] = "centralindia",       ["BT"] = "centralindia",
        ["AF"] = "centralindia",     ["UZ"] = "uaenorth",           ["KZ"] = "uaenorth",
        ["KG"] = "uaenorth",         ["TJ"] = "uaenorth",           ["TM"] = "uaenorth",

        // Middle East
        ["AE"] = "uaenorth",         ["SA"] = "uaenorth",           ["QA"] = "qatarcentral",
        ["KW"] = "uaenorth",         ["BH"] = "uaenorth",           ["OM"] = "uaenorth",
        ["JO"] = "uaenorth",         ["LB"] = "uaenorth",           ["IQ"] = "uaenorth",
        ["IL"] = "israelcentral",    ["PS"] = "israelcentral",      ["YE"] = "uaenorth",
        ["SY"] = "uaenorth",         ["IR"] = "uaenorth",

        // Oceania & Pacific
        ["WS"] = "australiaeast",    ["TO"] = "australiaeast",      ["VU"] = "australiaeast",
        ["SB"] = "australiaeast",

        // Caribbean (Eastern Caribbean States)
        ["AG"] = "eastus",           ["DM"] = "eastus",             ["GD"] = "eastus",
        ["KN"] = "eastus",           ["LC"] = "eastus",             ["VC"] = "eastus",

        // FinTech / multi-jurisdiction
        ["MULTI"] = "uksouth",
    };

    /// <summary>Fallback Azure region per BIC geo region code.</summary>
    private static readonly Dictionary<string, string> RegionFallback = new()
    {
        ["AF"] = "southafricanorth",
        ["EU"] = "westeurope",
        ["AM"] = "eastus",
        ["AP"] = "southeastasia",
        ["ME"] = "uaenorth",
        ["OC"] = "australiaeast",
        ["CB"] = "eastus",
        ["FT"] = "uksouth",
    };

    public static int Main(string[] args)
    {
        string outputDir = ParseArg(args, "--output-dir")
            ?? Path.Combine(
                AppContext.BaseDirectory,
                "..", "..", "..", "..", "..",
                "Infrastructure", "banks", "terraform", "inputs");

        int shardSize = int.TryParse(ParseArg(args, "--shard-size"), out var s) ? s : 1000;
        bool emitFull = ParseArg(args, "--emit-full") == "true";

        outputDir = Path.GetFullPath(outputDir);
        Directory.CreateDirectory(outputDir);
        string shardDir = Path.Combine(outputDir, "banks-by-region");
        Directory.CreateDirectory(shardDir);

        Console.WriteLine($"[BicDirectoryDump] writing to {outputDir} (shard size={shardSize}, emit-full={emitFull})");

        List<BicBankEntry> banks = BicDirectoryRegistry.GetAllBanks();
        Console.WriteLine($"[BicDirectoryDump] BicDirectoryRegistry produced {banks.Count} entries");

        var jsonOptions = new JsonSerializerOptions
        {
            WriteIndented = false,
            PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower,
        };

        var bankRecords = banks.Select((b, idx) => new BankRecord(
            Index: idx,
            InstitutionId: b.InstitutionId,
            InstitutionName: b.InstitutionName,
            SwiftBic: b.SwiftBic,
            Country: b.Country,
            Region: b.Region,
            PrimaryCurrency: b.PrimaryCurrency,
            AzureRegion: ResolveAzureRegion(b),
            PgDatabaseName: ToPgDatabaseName(b.InstitutionId),
            PgRoleName: ToPgRoleName(b.InstitutionId),
            KvKeyName: ToKvKeyName(b.InstitutionId),
            K8sNamespace: ToK8sNamespace(b.InstitutionId),
            Corridors: b.Corridors,
            ConnectorTypes: b.ConnectorTypes
        )).ToArray();

        // 1. Full banks.json (only when explicitly requested — 22MB blob).
        if (emitFull)
        {
            File.WriteAllText(
                Path.Combine(outputDir, "banks.json"),
                JsonSerializer.Serialize(bankRecords, jsonOptions));
            Console.WriteLine($"[BicDirectoryDump] wrote banks.json ({bankRecords.Length} entries)");
        }

        // 2. Sharded by Azure region — large regions further split into
        //    fixed-size sub-shards so each Terraform state stays manageable.
        var byRegion = bankRecords
            .GroupBy(b => b.AzureRegion, StringComparer.OrdinalIgnoreCase)
            .ToDictionary(g => g.Key, g => g.ToArray(), StringComparer.OrdinalIgnoreCase);

        var regionManifest = new Dictionary<string, RegionManifest>(StringComparer.OrdinalIgnoreCase);
        int totalShards = 0;
        foreach (var (azureRegion, shard) in byRegion)
        {
            string regionDir = Path.Combine(shardDir, azureRegion);
            Directory.CreateDirectory(regionDir);

            int chunkCount = (int)Math.Ceiling((double)shard.Length / shardSize);
            var shardFiles = new List<ShardEntry>();
            for (int i = 0; i < chunkCount; i++)
            {
                var chunk = shard.Skip(i * shardSize).Take(shardSize).ToArray();
                var chunkMap = chunk.ToDictionary(b => b.InstitutionId, b => b);
                string filename = $"shard-{i:D4}.json";
                File.WriteAllText(
                    Path.Combine(regionDir, filename),
                    JsonSerializer.Serialize(chunkMap, jsonOptions));
                shardFiles.Add(new ShardEntry(
                    Index: i,
                    File: filename,
                    BankCount: chunk.Length,
                    FirstBic: chunk.First().SwiftBic,
                    LastBic: chunk.Last().SwiftBic));
                totalShards++;
            }

            File.WriteAllText(
                Path.Combine(regionDir, "manifest.json"),
                JsonSerializer.Serialize(
                    new RegionManifest(
                        AzureRegion: azureRegion,
                        TotalBanks: shard.Length,
                        ShardSize: shardSize,
                        Shards: shardFiles.ToArray()),
                    new JsonSerializerOptions { WriteIndented = true }));

            regionManifest[azureRegion] = new RegionManifest(
                AzureRegion: azureRegion,
                TotalBanks: shard.Length,
                ShardSize: shardSize,
                Shards: shardFiles.ToArray());
        }
        Console.WriteLine($"[BicDirectoryDump] wrote {totalShards} shards across {byRegion.Count} Azure regions");

        // 2b. Top-level manifest.json — what the global deploy driver iterates.
        File.WriteAllText(
            Path.Combine(outputDir, "manifest.json"),
            JsonSerializer.Serialize(
                regionManifest,
                new JsonSerializerOptions { WriteIndented = true }));

        // 3. Country -> Azure region map (for documentation / Terraform reference).
        File.WriteAllText(
            Path.Combine(outputDir, "country_region_map.json"),
            JsonSerializer.Serialize(
                new
                {
                    CountryToAzureRegion,
                    RegionFallback,
                },
                new JsonSerializerOptions { WriteIndented = true }));

        // 4. Summary
        var summary = new
        {
            TotalBanks = banks.Count,
            TotalCountries = banks.Select(b => b.Country).Distinct().Count(),
            TotalAzureRegions = byRegion.Count,
            BanksByAzureRegion = byRegion
                .OrderByDescending(kv => kv.Value.Length)
                .ToDictionary(kv => kv.Key, kv => kv.Value.Length),
            BanksByBicRegion = banks
                .GroupBy(b => b.Region)
                .ToDictionary(g => g.Key, g => g.Count()),
            BanksByCountry = banks
                .GroupBy(b => b.Country)
                .OrderByDescending(g => g.Count())
                .ToDictionary(g => g.Key, g => g.Count()),
            GeneratedAtUtc = DateTime.UtcNow,
        };
        File.WriteAllText(
            Path.Combine(outputDir, "summary.json"),
            JsonSerializer.Serialize(summary, new JsonSerializerOptions { WriteIndented = true }));

        Console.WriteLine($"[BicDirectoryDump] summary: {banks.Count} banks across {byRegion.Count} Azure regions");
        foreach (var kv in summary.BanksByAzureRegion.Take(10))
        {
            Console.WriteLine($"  {kv.Key,-22} {kv.Value,8:N0}");
        }
        return 0;
    }

    private static string ResolveAzureRegion(BicBankEntry bank)
    {
        if (CountryToAzureRegion.TryGetValue(bank.Country, out var region)) return region;
        if (RegionFallback.TryGetValue(bank.Region, out var fallback)) return fallback;
        return "westeurope";
    }

    // PostgreSQL identifier limit is 63 chars; we keep names well under that.
    private static string ToPgDatabaseName(string institutionId) =>
        $"bank_{institutionId.ToLowerInvariant()}";

    private static string ToPgRoleName(string institutionId) =>
        $"r_bank_{institutionId.ToLowerInvariant()}";

    private static string ToKvKeyName(string institutionId) =>
        $"bank-{institutionId.ToLowerInvariant()}-signing-key";

    // Kubernetes namespaces must be DNS-1123 labels (lowercase, max 63 chars).
    private static string ToK8sNamespace(string institutionId) =>
        $"bank-{institutionId.ToLowerInvariant()}";

    private static string? ParseArg(string[] args, string name)
    {
        for (int i = 0; i < args.Length - 1; i++)
        {
            if (args[i] == name) return args[i + 1];
        }
        return null;
    }

    private sealed record BankRecord(
        int Index,
        string InstitutionId,
        string InstitutionName,
        string SwiftBic,
        string Country,
        string Region,
        string PrimaryCurrency,
        string AzureRegion,
        string PgDatabaseName,
        string PgRoleName,
        string KvKeyName,
        string K8sNamespace,
        string[] Corridors,
        string[] ConnectorTypes);

    private sealed record ShardEntry(
        int Index,
        string File,
        int BankCount,
        string FirstBic,
        string LastBic);

    private sealed record RegionManifest(
        string AzureRegion,
        int TotalBanks,
        int ShardSize,
        ShardEntry[] Shards);
}
