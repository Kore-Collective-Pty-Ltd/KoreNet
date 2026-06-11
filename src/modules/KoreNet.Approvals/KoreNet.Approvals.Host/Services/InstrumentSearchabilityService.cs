using System.Net.Http.Headers;
using System.Text.Json;
using System.Text.Json.Serialization;
using KoreNet.Approvals.Host.Models;
using Microsoft.Extensions.Options;

namespace KoreNet.Approvals.Host.Services;

public interface IInstrumentSearchabilityService
{
    Task<InstrumentSearchabilityResponse> SearchAsync(string? query, string provider, int limit, CancellationToken ct);
}

public sealed class InstrumentSearchabilityService : IInstrumentSearchabilityService
{
    private static readonly JsonSerializerOptions ProofSerializerOptions = new()
    {
        PropertyNameCaseInsensitive = true,
    };

    private readonly HttpClient _httpClient;
    private readonly ILogger<InstrumentSearchabilityService> _logger;
    private readonly SearchabilityOptions _options;
    private readonly SemaphoreSlim _proofLock = new(1, 1);
    private readonly SemaphoreSlim _registryLock = new(1, 1);
    private SearchabilityProofDocument? _cachedProof;
    private IReadOnlyDictionary<string, RegistryInstrumentRecord>? _cachedRegistry;

    public InstrumentSearchabilityService(
        HttpClient httpClient,
        IOptions<SearchabilityOptions> options,
        ILogger<InstrumentSearchabilityService> logger)
    {
        _httpClient = httpClient;
        _logger = logger;
        _options = options.Value;
    }

    public async Task<InstrumentSearchabilityResponse> SearchAsync(string? query, string provider, int limit, CancellationToken ct)
    {
        var proof = await GetProofAsync(ct);
        var registry = await GetRegistryAsync(ct);
        var effectiveRecords = BuildEffectiveRecords(proof, registry);
        var normalizedQuery = (query ?? string.Empty).Trim();
        var normalizedProvider = NormalizeProvider(provider);
        var take = Math.Clamp(limit, 1, 200);
        var liveVerificationAttempted = !string.IsNullOrWhiteSpace(normalizedQuery);

        var filteredRecords = effectiveRecords
            .Where(record => MatchesQuery(record, registry, normalizedQuery) && MatchesProviderFilter(record, registry, normalizedProvider))
            .Take(take)
            .ToArray();

        var recordTasks = filteredRecords.Select(record => BuildRecordAsync(record, registry, normalizedProvider, liveVerificationAttempted, ct));
        var mappedRecords = await Task.WhenAll(recordTasks);

        var searchableIsinCount = effectiveRecords.Count(record => !string.IsNullOrWhiteSpace(GetIsinSearchKey(record, registry)));
        var cusipCount = effectiveRecords.Count(record => !string.IsNullOrWhiteSpace(GetCusip(record, registry)));
        var cinsCount = effectiveRecords.Count(record => !string.IsNullOrWhiteSpace(GetCins(record, registry)));
        var bloombergCount = effectiveRecords.Count(record => !string.IsNullOrWhiteSpace(GetBloomberg(record, registry)));
        var euroclearCount = effectiveRecords.Count(record => !string.IsNullOrWhiteSpace(GetEuroclear(record, registry)));
        var clearstreamCount = effectiveRecords.Count(record => !string.IsNullOrWhiteSpace(GetClearstream(record, registry)));
        var binanceCount = effectiveRecords.Count(record => !string.IsNullOrWhiteSpace(GetBinanceRef(record, registry)) || HasExchangeFlag(record, registry, "BINANCE"));
        var okxCount = effectiveRecords.Count(record => !string.IsNullOrWhiteSpace(GetOkxRef(record, registry)) || HasExchangeFlag(record, registry, "OKX"));
        var exchangeTaggedCount = effectiveRecords.Count(record => GetExchangeFlags(record, registry).Count > 0);
        var unresolvedCount = mappedRecords.Count(record => record.EscalationRequired);

        return new InstrumentSearchabilityResponse
        {
            GeneratedAt = proof.GeneratedAt,
            Query = normalizedQuery,
            LiveVerificationAttempted = liveVerificationAttempted,
            Summary = new InstrumentSearchabilitySummary
            {
                TotalRecords = effectiveRecords.Count,
                SearchableIsinCount = searchableIsinCount,
                CusipCount = cusipCount,
                CinsCount = cinsCount,
                BloombergCount = bloombergCount,
                EuroclearCount = euroclearCount,
                ClearstreamCount = clearstreamCount,
                BinanceCount = binanceCount,
                OkxCount = okxCount,
                ExchangeTaggedCount = exchangeTaggedCount,
                UnresolvedCount = unresolvedCount,
            },
            ProviderModes = new SearchabilityProviderModes
            {
                Isin = "proof-index",
                Cusip = "registry-merge",
                Cins = "registry-merge",
                Bloomberg = DescribeProviderMode(_options.Bloomberg),
                Euroclear = DescribeProviderMode(_options.Euroclear),
                Clearstream = DescribeProviderMode(_options.Clearstream),
                Binance = "registry-merge",
                Okx = "registry-merge",
                Exchange = "registry-merge",
            },
            Records = mappedRecords,
        };
    }

    private async Task<SearchabilityProofDocument> GetProofAsync(CancellationToken ct)
    {
        if (_cachedProof is not null)
        {
            return _cachedProof;
        }

        await _proofLock.WaitAsync(ct);
        try
        {
            if (_cachedProof is not null)
            {
                return _cachedProof;
            }

            var artifactPath = ResolveArtifactPath();
            await using var stream = File.OpenRead(artifactPath);
            var proof = await JsonSerializer.DeserializeAsync<SearchabilityProofDocument>(stream, ProofSerializerOptions, ct);

            _cachedProof = proof ?? throw new InvalidOperationException($"Unable to deserialize proof artifact at {artifactPath}.");
            return _cachedProof;
        }
        finally
        {
            _proofLock.Release();
        }
    }

    private async Task<IReadOnlyDictionary<string, RegistryInstrumentRecord>> GetRegistryAsync(CancellationToken ct)
    {
        if (_cachedRegistry is not null)
        {
            return _cachedRegistry;
        }

        await _registryLock.WaitAsync(ct);
        try
        {
            if (_cachedRegistry is not null)
            {
                return _cachedRegistry;
            }

            var registryPath = ResolveConfiguredPath(
                string.IsNullOrWhiteSpace(_options.RegistryPath)
                    ? Path.Combine("registries", "isin_registry.json")
                    : _options.RegistryPath);

            await using var stream = File.OpenRead(registryPath);
            var registry = await JsonSerializer.DeserializeAsync<RegistryDocument>(stream, ProofSerializerOptions, ct)
                ?? throw new InvalidOperationException($"Unable to deserialize registry at {registryPath}.");

            _cachedRegistry = registry.Isins
                .Where(entry => !string.IsNullOrWhiteSpace(entry.Key))
                .ToDictionary(entry => entry.Key, entry => entry.Value, StringComparer.OrdinalIgnoreCase);

            return _cachedRegistry;
        }
        finally
        {
            _registryLock.Release();
        }
    }

    private string ResolveArtifactPath()
    {
        var configuredPath = string.IsNullOrWhiteSpace(_options.ProofArtifactPath)
            ? Path.Combine("artifacts", "isin_registration_proof_20260424T121636Z.json")
            : _options.ProofArtifactPath;

        return ResolveConfiguredPath(configuredPath);
    }

    private static string ResolveConfiguredPath(string configuredPath)
    {
        if (Path.IsPathRooted(configuredPath))
        {
            if (!File.Exists(configuredPath))
            {
                throw new FileNotFoundException($"Configured instrument searchability path was not found at {configuredPath}.", configuredPath);
            }

            return configuredPath;
        }

        var baseDirectory = new DirectoryInfo(AppContext.BaseDirectory);
        while (baseDirectory is not null)
        {
            var candidate = Path.Combine(baseDirectory.FullName, configuredPath);
            if (File.Exists(candidate))
            {
                return candidate;
            }

            baseDirectory = baseDirectory.Parent;
        }

        throw new FileNotFoundException($"Configured instrument searchability path was not found for relative path {configuredPath}.", configuredPath);
    }

    private static string NormalizeProvider(string provider)
    {
        return provider.Trim().ToLowerInvariant() switch
        {
            "isin" => "isin",
            "cusip" => "cusip",
            "cins" => "cins",
            "bloomberg" => "bloomberg",
            "euroclear" => "euroclear",
            "clearstream" => "clearstream",
            "binance" => "binance",
            "okx" => "okx",
            "exchange" => "exchange",
            "gaps" => "gaps",
            _ => "all",
        };
    }

    private static bool MatchesQuery(
        SearchabilityProofRecord record,
        IReadOnlyDictionary<string, RegistryInstrumentRecord> registry,
        string query)
    {
        if (string.IsNullOrWhiteSpace(query))
        {
            return true;
        }

        var normalized = query.ToLowerInvariant();
        var exchangeFlags = GetExchangeFlags(record, registry);

        return Contains(record.Isin, normalized)
            || Contains(GetCusip(record, registry), normalized)
            || Contains(GetCins(record, registry), normalized)
            || Contains(record.InstrumentType, normalized)
            || Contains(record.Issuer, normalized)
            || Contains(record.Holder, normalized)
            || Contains(record.DepositReference, normalized)
            || Contains(GetIsinSearchKey(record, registry), normalized)
            || Contains(GetBloomberg(record, registry), normalized)
            || Contains(GetEuroclear(record, registry), normalized)
            || Contains(GetClearstream(record, registry), normalized)
            || Contains(GetBinanceRef(record, registry), normalized)
            || Contains(GetOkxRef(record, registry), normalized)
            || Contains(GetListing(record, registry), normalized)
            || exchangeFlags.Any(flag => flag.Contains(normalized, StringComparison.OrdinalIgnoreCase));
    }

    private static bool Contains(string? value, string query)
    {
        return !string.IsNullOrWhiteSpace(value) && value.Contains(query, StringComparison.OrdinalIgnoreCase);
    }

    private static bool MatchesProviderFilter(
        SearchabilityProofRecord record,
        IReadOnlyDictionary<string, RegistryInstrumentRecord> registry,
        string provider)
    {
        return provider switch
        {
            "isin" => !string.IsNullOrWhiteSpace(GetIsinSearchKey(record, registry)),
            "cusip" => !string.IsNullOrWhiteSpace(GetCusip(record, registry)),
            "cins" => !string.IsNullOrWhiteSpace(GetCins(record, registry)),
            "bloomberg" => !string.IsNullOrWhiteSpace(GetBloomberg(record, registry)),
            "euroclear" => !string.IsNullOrWhiteSpace(GetEuroclear(record, registry)),
            "clearstream" => !string.IsNullOrWhiteSpace(GetClearstream(record, registry)),
            "binance" => !string.IsNullOrWhiteSpace(GetBinanceRef(record, registry)) || HasExchangeFlag(record, registry, "BINANCE"),
            "okx" => !string.IsNullOrWhiteSpace(GetOkxRef(record, registry)) || HasExchangeFlag(record, registry, "OKX"),
            "exchange" => GetExchangeFlags(record, registry).Count > 0,
            "gaps" => string.IsNullOrWhiteSpace(GetBloomberg(record, registry))
                || string.IsNullOrWhiteSpace(GetEuroclear(record, registry))
                || string.IsNullOrWhiteSpace(GetClearstream(record, registry))
                || string.IsNullOrWhiteSpace(GetCusip(record, registry))
                || string.IsNullOrWhiteSpace(GetCins(record, registry))
                || (string.IsNullOrWhiteSpace(GetBinanceRef(record, registry)) && !HasExchangeFlag(record, registry, "BINANCE"))
                || (string.IsNullOrWhiteSpace(GetOkxRef(record, registry)) && !HasExchangeFlag(record, registry, "OKX"))
                || GetExchangeFlags(record, registry).Count == 0,
            _ => true,
        };
    }

    private async Task<InstrumentSearchabilityRecordDto> BuildRecordAsync(
        SearchabilityProofRecord record,
        IReadOnlyDictionary<string, RegistryInstrumentRecord> registry,
        string providerFilter,
        bool liveVerificationAttempted,
        CancellationToken ct)
    {
        var missingIdentifiers = BuildMissingIdentifiers(record, registry);
        var probeAllProviders = providerFilter is "all" or "gaps" or "isin";
        var exchangeFlags = GetExchangeFlags(record, registry);
        var cusip = GetCusip(record, registry);
        var cins = GetCins(record, registry);
        var (isinImmutable, isinMutabilityNote) = GetIsinImmutability(record, registry);

        // ISO 6166 format validation
        var isinFormatValid = !string.IsNullOrWhiteSpace(record.Isin) && record.Isin.Length == 12;
        string? isinFormatError = isinFormatValid ? null : $"ISIN '{record.Isin}' is {record.Isin?.Length ?? 0} chars; ISO 6166 requires exactly 12.";
        var cusipFormatValid = string.IsNullOrWhiteSpace(cusip) || cusip.Length == 9;
        string? cusipFormatError = cusipFormatValid ? null : $"CUSIP '{cusip}' is {cusip.Length} chars; standard requires exactly 9.";
        var cinsFormatValid = string.IsNullOrWhiteSpace(cins) || cins.Length == 9;
        string? cinsFormatError = cinsFormatValid ? null : $"CINS '{cins}' is {cins.Length} chars; standard requires exactly 9.";

        var isinStatus = BuildProofStatus(
            provider: "isin",
            searchKey: GetIsinSearchKey(record, registry),
            searchable: !string.IsNullOrWhiteSpace(GetIsinSearchKey(record, registry)),
            note: $"Primary ISIN {record.Isin} is indexed in the local proof registry.");

        var cusipStatus = BuildProofStatus(
            provider: "cusip",
            searchKey: cusip,
            searchable: !string.IsNullOrWhiteSpace(cusip),
            note: string.IsNullOrWhiteSpace(cusip)
                ? $"No CUSIP is indexed for {record.Isin} in the local registry."
                : $"CUSIP {cusip} is indexed for {record.Isin} in the local registry.");

        var cinsStatus = BuildProofStatus(
            provider: "cins",
            searchKey: cins,
            searchable: !string.IsNullOrWhiteSpace(cins),
            note: string.IsNullOrWhiteSpace(cins)
                ? $"No CINS is indexed for {record.Isin} in the local registry."
                : $"CINS {cins} is indexed for {record.Isin} in the local registry.");

        var bloombergStatus = await BuildProviderStatusAsync(
            provider: "bloomberg",
            searchKey: GetBloomberg(record, registry),
            liveVerificationAttempted: liveVerificationAttempted && (probeAllProviders || providerFilter == "bloomberg"),
            options: _options.Bloomberg,
            ct: ct);

        var euroclearStatus = await BuildProviderStatusAsync(
            provider: "euroclear",
            searchKey: GetEuroclear(record, registry),
            liveVerificationAttempted: liveVerificationAttempted && (probeAllProviders || providerFilter == "euroclear"),
            options: _options.Euroclear,
            ct: ct);

        var clearstreamStatus = await BuildProviderStatusAsync(
            provider: "clearstream",
            searchKey: GetClearstream(record, registry),
            liveVerificationAttempted: liveVerificationAttempted && (probeAllProviders || providerFilter == "clearstream"),
            options: _options.Clearstream,
            ct: ct);

        var binanceRef = GetBinanceRef(record, registry);
        var binanceStatus = BuildProofStatus(
            provider: "binance",
            searchKey: binanceRef,
            searchable: !string.IsNullOrWhiteSpace(binanceRef) || HasExchangeFlag(record, registry, "BINANCE"),
            note: !string.IsNullOrWhiteSpace(binanceRef)
                ? $"Binance venue reference {binanceRef} is indexed for {record.Isin}."
                : HasExchangeFlag(record, registry, "BINANCE")
                    ? $"{record.Isin} is flagged for Binance venue coverage in the local registry."
                    : $"No Binance venue reference is indexed for {record.Isin}."
        );

        var okxRef = GetOkxRef(record, registry);
        var okxStatus = BuildProofStatus(
            provider: "okx",
            searchKey: okxRef,
            searchable: !string.IsNullOrWhiteSpace(okxRef) || HasExchangeFlag(record, registry, "OKX"),
            note: !string.IsNullOrWhiteSpace(okxRef)
                ? $"OKX venue reference {okxRef} is indexed for {record.Isin}."
                : HasExchangeFlag(record, registry, "OKX")
                    ? $"{record.Isin} is flagged for OKX venue coverage in the local registry."
                    : $"No OKX venue reference is indexed for {record.Isin}."
        );

        return new InstrumentSearchabilityRecordDto
        {
            Isin = record.Isin,
            IsinImmutable = isinImmutable,
            IsinMutabilityNote = isinMutabilityNote,
            IsinFormatValid = isinFormatValid,
            IsinFormatError = isinFormatError,
            Cusip = cusip,
            CusipFormatValid = cusipFormatValid,
            CusipFormatError = cusipFormatError,
            Cins = cins,
            CinsFormatValid = cinsFormatValid,
            CinsFormatError = cinsFormatError,
            InstrumentType = record.InstrumentType,
            Issuer = record.Issuer,
            Holder = record.Holder,
            DepositReference = record.DepositReference,
            Status = record.Status,
            PrimaryExchange = GetListing(record, registry),
            IsExchangeTagged = exchangeFlags.Count > 0,
            ExchangeFlags = exchangeFlags,
            EscalationRequired = missingIdentifiers.Count > 0,
            MissingIdentifiers = missingIdentifiers,
            ProviderStatuses = new SearchabilityProviderStatuses
            {
                Isin = isinStatus,
                Cusip = cusipStatus,
                Cins = cinsStatus,
                Bloomberg = bloombergStatus,
                Euroclear = euroclearStatus,
                Clearstream = clearstreamStatus,
                Binance = binanceStatus,
                Okx = okxStatus,
            },
        };
    }

    private static List<string> BuildMissingIdentifiers(
        SearchabilityProofRecord record,
        IReadOnlyDictionary<string, RegistryInstrumentRecord> registry)
    {
        var missing = new List<string>();

        if (string.IsNullOrWhiteSpace(GetCusip(record, registry)))
        {
            missing.Add("cusip");
        }

        if (string.IsNullOrWhiteSpace(GetCins(record, registry)))
        {
            missing.Add("cins");
        }

        if (string.IsNullOrWhiteSpace(GetBloomberg(record, registry)))
        {
            missing.Add("bloomberg");
        }

        if (string.IsNullOrWhiteSpace(GetEuroclear(record, registry)))
        {
            missing.Add("euroclear");
        }

        if (string.IsNullOrWhiteSpace(GetClearstream(record, registry)))
        {
            missing.Add("clearstream");
        }

        if (string.IsNullOrWhiteSpace(GetOin(record, registry)))
        {
            missing.Add("oin");
        }

        if (string.IsNullOrWhiteSpace(GetBinanceRef(record, registry)) && !HasExchangeFlag(record, registry, "BINANCE"))
        {
            missing.Add("binance");
        }

        if (string.IsNullOrWhiteSpace(GetOkxRef(record, registry)) && !HasExchangeFlag(record, registry, "OKX"))
        {
            missing.Add("okx");
        }

        if (GetExchangeFlags(record, registry).Count == 0)
        {
            missing.Add("exchange");
        }

        return missing;
    }

    private static IReadOnlyList<SearchabilityProofRecord> BuildEffectiveRecords(
        SearchabilityProofDocument proof,
        IReadOnlyDictionary<string, RegistryInstrumentRecord> registry)
    {
        var records = new Dictionary<string, SearchabilityProofRecord>(StringComparer.OrdinalIgnoreCase);

        foreach (var proofRecord in proof.Records)
        {
            if (string.IsNullOrWhiteSpace(proofRecord.Isin))
            {
                continue;
            }

            records[proofRecord.Isin] = proofRecord;
        }

        foreach (var (isin, registryRecord) in registry)
        {
            if (records.ContainsKey(isin))
            {
                continue;
            }

            records[isin] = CreateRecordFromRegistry(isin, registryRecord);
        }

        return records.Values.ToArray();
    }

    private static SearchabilityProofRecord CreateRecordFromRegistry(string isin, RegistryInstrumentRecord registryRecord)
    {
        var canonicalIsin = FirstNonEmpty(registryRecord.Isin, isin);
        var listing = FirstNonEmpty(registryRecord.SearchableIdentifiers.Listing, registryRecord.AdditionalData.Listing);

        return new SearchabilityProofRecord
        {
            Isin = canonicalIsin,
            InstrumentType = registryRecord.InstrumentType,
            Issuer = registryRecord.Issuer,
            Holder = registryRecord.Holder,
            DepositReference = registryRecord.DepositReference,
            Status = string.IsNullOrWhiteSpace(registryRecord.Status) ? "REGISTERED" : registryRecord.Status,
            SearchableIdentifiers = new ProofSearchableIdentifiers
            {
                Isin = FirstNonEmpty(registryRecord.SearchableIdentifiers.Isin, canonicalIsin),
                Cusip = registryRecord.SearchableIdentifiers.Cusip,
                Cins = registryRecord.SearchableIdentifiers.Cins,
                Bloomberg = registryRecord.SearchableIdentifiers.Bloomberg,
                Euroclear = registryRecord.SearchableIdentifiers.Euroclear,
                Clearstream = registryRecord.SearchableIdentifiers.Clearstream,
                Oin = registryRecord.SearchableIdentifiers.Oin,
                Listing = listing,
            },
            AdditionalData = new ProofAdditionalData
            {
                Listing = listing,
                BinanceRef = FirstNonEmpty(registryRecord.AdditionalData.BinanceRef, registryRecord.SearchableIdentifiers.Binance),
                OkxRef = FirstNonEmpty(registryRecord.AdditionalData.OkxRef, registryRecord.SearchableIdentifiers.Okx),
                Cusip = FirstNonEmpty(registryRecord.AdditionalData.Cusip, registryRecord.SearchableIdentifiers.Cusip),
                Cins = FirstNonEmpty(registryRecord.AdditionalData.Cins, registryRecord.SearchableIdentifiers.Cins),
            },
        };
    }

    private static (bool IsImmutable, string Note) GetIsinImmutability(
        SearchabilityProofRecord record,
        IReadOnlyDictionary<string, RegistryInstrumentRecord> registry)
    {
        var registryRecord = GetRegistryRecord(record, registry);

        if (TryResolveExplicitIsinImmutability(record.AdditionalData.ExtensionData, out var proofAdditionalImmutable, out var proofAdditionalSource))
        {
            return BuildIsinMutabilityResult(record.Isin, proofAdditionalImmutable, $"proof additional_data.{proofAdditionalSource}");
        }

        if (TryResolveExplicitIsinImmutability(registryRecord?.AdditionalData?.ExtensionData, out var registryAdditionalImmutable, out var registryAdditionalSource))
        {
            return BuildIsinMutabilityResult(record.Isin, registryAdditionalImmutable, $"registry additional_data.{registryAdditionalSource}");
        }

        if (TryResolveExplicitIsinImmutability(registryRecord?.ExtensionData, out var registryImmutable, out var registrySource))
        {
            return BuildIsinMutabilityResult(record.Isin, registryImmutable, $"registry.{registrySource}");
        }

        return (true, $"ISIN {record.Isin} is immutable by default unless a record explicitly opts into mutation or reissue.");
    }

    private static (bool IsImmutable, string Note) BuildIsinMutabilityResult(string isin, bool isImmutable, string source)
    {
        return isImmutable
            ? (true, $"ISIN {isin} is explicitly marked immutable by {source}.")
            : (false, $"ISIN {isin} is mutable only because {source} explicitly opted into mutation or reissue.");
    }

    private static bool TryResolveExplicitIsinImmutability(
        IReadOnlyDictionary<string, JsonElement>? extensionData,
        out bool isImmutable,
        out string source)
    {
        isImmutable = true;
        source = string.Empty;

        if (extensionData is null || extensionData.Count == 0)
        {
            return false;
        }

        foreach (var (key, value) in extensionData)
        {
            if (!TryReadBoolean(value, out var flag))
            {
                continue;
            }

            switch (key)
            {
                case "immutable":
                case "isin_immutable":
                case "isin_locked":
                    isImmutable = flag;
                    source = key;
                    return true;
                case "mutable":
                case "isin_mutable":
                case "allow_isin_update":
                case "allow_isin_updates":
                case "allow_isin_reissue":
                case "allow_isin_mutation":
                    isImmutable = !flag;
                    source = key;
                    return true;
            }
        }

        return false;
    }

    private static bool TryReadBoolean(JsonElement value, out bool flag)
    {
        switch (value.ValueKind)
        {
            case JsonValueKind.True:
                flag = true;
                return true;
            case JsonValueKind.False:
                flag = false;
                return true;
            case JsonValueKind.String:
                return bool.TryParse(value.GetString(), out flag);
            default:
                flag = false;
                return false;
        }
    }

    private static string GetCusip(SearchabilityProofRecord record, IReadOnlyDictionary<string, RegistryInstrumentRecord> registry)
    {
        if (!string.IsNullOrWhiteSpace(record.SearchableIdentifiers.Cusip))
        {
            return record.SearchableIdentifiers.Cusip;
        }

        var registryRecord = GetRegistryRecord(record, registry);
        return FirstNonEmpty(registryRecord?.SearchableIdentifiers?.Cusip, registryRecord?.AdditionalData?.Cusip);
    }

    private static string GetIsinSearchKey(SearchabilityProofRecord record, IReadOnlyDictionary<string, RegistryInstrumentRecord> registry)
    {
        var registryRecord = GetRegistryRecord(record, registry);
        return FirstNonEmpty(record.SearchableIdentifiers.Isin, record.Isin, registryRecord?.SearchableIdentifiers?.Isin, registryRecord?.Isin);
    }

    private static string GetCins(SearchabilityProofRecord record, IReadOnlyDictionary<string, RegistryInstrumentRecord> registry)
    {
        if (!string.IsNullOrWhiteSpace(record.SearchableIdentifiers.Cins))
        {
            return record.SearchableIdentifiers.Cins;
        }

        var registryRecord = GetRegistryRecord(record, registry);
        return FirstNonEmpty(registryRecord?.SearchableIdentifiers?.Cins, registryRecord?.AdditionalData?.Cins);
    }

    private static string GetBloomberg(SearchabilityProofRecord record, IReadOnlyDictionary<string, RegistryInstrumentRecord> registry)
    {
        var registryRecord = GetRegistryRecord(record, registry);
        return FirstNonEmpty(record.SearchableIdentifiers.Bloomberg, registryRecord?.SearchableIdentifiers?.Bloomberg);
    }

    private static string GetEuroclear(SearchabilityProofRecord record, IReadOnlyDictionary<string, RegistryInstrumentRecord> registry)
    {
        var registryRecord = GetRegistryRecord(record, registry);
        return FirstNonEmpty(record.SearchableIdentifiers.Euroclear, registryRecord?.SearchableIdentifiers?.Euroclear);
    }

    private static string GetClearstream(SearchabilityProofRecord record, IReadOnlyDictionary<string, RegistryInstrumentRecord> registry)
    {
        var registryRecord = GetRegistryRecord(record, registry);
        return FirstNonEmpty(record.SearchableIdentifiers.Clearstream, registryRecord?.SearchableIdentifiers?.Clearstream);
    }

    private static string GetOin(SearchabilityProofRecord record, IReadOnlyDictionary<string, RegistryInstrumentRecord> registry)
    {
        var registryRecord = GetRegistryRecord(record, registry);
        return FirstNonEmpty(record.SearchableIdentifiers.Oin, registryRecord?.SearchableIdentifiers?.Oin);
    }

    private static string GetListing(SearchabilityProofRecord record, IReadOnlyDictionary<string, RegistryInstrumentRecord> registry)
    {
        var registryRecord = GetRegistryRecord(record, registry);
        return FirstNonEmpty(record.SearchableIdentifiers.Listing, record.AdditionalData.Listing, registryRecord?.SearchableIdentifiers?.Listing, registryRecord?.AdditionalData?.Listing);
    }

    private static string GetBinanceRef(SearchabilityProofRecord record, IReadOnlyDictionary<string, RegistryInstrumentRecord> registry)
    {
        var registryRecord = GetRegistryRecord(record, registry);
        return FirstNonEmpty(record.AdditionalData.BinanceRef, registryRecord?.AdditionalData?.BinanceRef, registryRecord?.SearchableIdentifiers?.Binance);
    }

    private static string GetOkxRef(SearchabilityProofRecord record, IReadOnlyDictionary<string, RegistryInstrumentRecord> registry)
    {
        var registryRecord = GetRegistryRecord(record, registry);
        return FirstNonEmpty(record.AdditionalData.OkxRef, registryRecord?.AdditionalData?.OkxRef, registryRecord?.SearchableIdentifiers?.Okx);
    }

    private static IReadOnlyList<string> GetExchangeFlags(SearchabilityProofRecord record, IReadOnlyDictionary<string, RegistryInstrumentRecord> registry)
    {
        var flags = new List<string>();
        var listing = GetListing(record, registry);
        if (!string.IsNullOrWhiteSpace(listing))
        {
            flags.Add(listing);
        }

        var registryRecord = GetRegistryRecord(record, registry);
        if (registryRecord?.Tokenization?.Exchanges is not null)
        {
            foreach (var exchange in registryRecord.Tokenization.Exchanges)
            {
                if (!string.IsNullOrWhiteSpace(exchange) && !flags.Contains(exchange, StringComparer.OrdinalIgnoreCase))
                {
                    flags.Add(exchange);
                }
            }
        }

        return flags;
    }

    private static bool HasExchangeFlag(
        SearchabilityProofRecord record,
        IReadOnlyDictionary<string, RegistryInstrumentRecord> registry,
        string exchange)
    {
        return GetExchangeFlags(record, registry).Any(flag => string.Equals(flag, exchange, StringComparison.OrdinalIgnoreCase));
    }

    private static RegistryInstrumentRecord? GetRegistryRecord(
        SearchabilityProofRecord record,
        IReadOnlyDictionary<string, RegistryInstrumentRecord> registry)
    {
        return registry.TryGetValue(record.Isin, out var registryRecord) ? registryRecord : null;
    }

    private static string FirstNonEmpty(params string?[] values)
    {
        foreach (var value in values)
        {
            if (!string.IsNullOrWhiteSpace(value))
            {
                return value;
            }
        }

        return string.Empty;
    }

    private async Task<SearchabilityProviderResult> BuildProviderStatusAsync(
        string provider,
        string? searchKey,
        bool liveVerificationAttempted,
        SearchabilityProviderOptions options,
        CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(searchKey))
        {
            return new SearchabilityProviderResult
            {
                Provider = provider,
                SearchKey = null,
                IsSearchable = false,
                Source = "missing",
                Note = $"No {DescribeProvider(provider)} search key is indexed for this instrument.",
            };
        }

        if (!liveVerificationAttempted)
        {
            return BuildProofStatus(provider, searchKey, true, $"{DescribeProvider(provider)} search key {searchKey} is available in the local proof registry.");
        }

        if (!IsProviderConfigured(options))
        {
            return new SearchabilityProviderResult
            {
                Provider = provider,
                SearchKey = searchKey,
                IsSearchable = true,
                Source = "proof",
                Note = $"{DescribeProvider(provider)} live verification is not configured in this environment. Falling back to the local proof registry.",
            };
        }

        return await ProbeProviderAsync(provider, searchKey, options, ct);
    }

    private async Task<SearchabilityProviderResult> ProbeProviderAsync(
        string provider,
        string searchKey,
        SearchabilityProviderOptions options,
        CancellationToken ct)
    {
        try
        {
            using var request = new HttpRequestMessage(HttpMethod.Get, BuildRequestUri(options, searchKey));

            if (!string.IsNullOrWhiteSpace(options.ApiKey))
            {
                request.Headers.TryAddWithoutValidation(options.ApiKeyHeader, options.ApiKey);
            }

            if (!string.IsNullOrWhiteSpace(options.BearerToken))
            {
                request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", options.BearerToken);
            }

            using var response = await _httpClient.SendAsync(request, HttpCompletionOption.ResponseHeadersRead, ct);
            var checkedAt = DateTimeOffset.UtcNow.ToString("O");

            if (response.IsSuccessStatusCode)
            {
                return new SearchabilityProviderResult
                {
                    Provider = provider,
                    SearchKey = searchKey,
                    IsSearchable = true,
                    Source = "live",
                    Note = $"Configured {DescribeProvider(provider)} endpoint returned HTTP {(int)response.StatusCode} for {searchKey}.",
                    CheckedAt = checkedAt,
                    StatusCode = (int)response.StatusCode,
                };
            }

            return new SearchabilityProviderResult
            {
                Provider = provider,
                SearchKey = searchKey,
                IsSearchable = false,
                Source = "live-error",
                Note = $"Configured {DescribeProvider(provider)} endpoint returned HTTP {(int)response.StatusCode} for {searchKey}.",
                CheckedAt = checkedAt,
                StatusCode = (int)response.StatusCode,
            };
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            _logger.LogWarning(ex, "Live {Provider} verification failed for search key {SearchKey}", provider, searchKey);
            return new SearchabilityProviderResult
            {
                Provider = provider,
                SearchKey = searchKey,
                IsSearchable = true,
                Source = "proof",
                Note = $"{DescribeProvider(provider)} live verification failed. Falling back to the local proof registry.",
            };
        }
    }

    private static Uri BuildRequestUri(SearchabilityProviderOptions options, string searchKey)
    {
        var baseUrl = options.BaseUrl.TrimEnd('/');
        var template = string.IsNullOrWhiteSpace(options.SearchTemplate)
            ? "/search?query={searchKey}"
            : options.SearchTemplate;

        var relativePath = template
            .Replace("{searchKey}", Uri.EscapeDataString(searchKey), StringComparison.Ordinal)
            .Replace("{query}", Uri.EscapeDataString(searchKey), StringComparison.Ordinal)
            .Replace("{isin}", Uri.EscapeDataString(searchKey), StringComparison.Ordinal);

        return new Uri($"{baseUrl}{relativePath}", UriKind.Absolute);
    }

    private static bool IsProviderConfigured(SearchabilityProviderOptions options)
    {
        return options.Enabled
            && !string.IsNullOrWhiteSpace(options.BaseUrl)
            && !string.IsNullOrWhiteSpace(options.SearchTemplate);
    }

    private static SearchabilityProviderResult BuildProofStatus(string provider, string? searchKey, bool searchable, string note)
    {
        return new SearchabilityProviderResult
        {
            Provider = provider,
            SearchKey = searchKey,
            IsSearchable = searchable,
            Source = searchable ? "proof" : "missing",
            Note = note,
        };
    }

    private static string DescribeProvider(string provider)
    {
        return provider switch
        {
            "isin" => "ISIN",
            "cusip" => "CUSIP",
            "cins" => "CINS",
            "bloomberg" => "Bloomberg",
            "euroclear" => "Euroclear",
            "clearstream" => "Clearstream",
            "binance" => "Binance",
            "okx" => "OKX",
            _ => provider,
        };
    }

    private static string DescribeProviderMode(SearchabilityProviderOptions options)
    {
        return IsProviderConfigured(options) ? "live-on-query" : "proof-only";
    }

    private sealed class SearchabilityProofDocument
    {
        [JsonPropertyName("generated_at")]
        public string GeneratedAt { get; init; } = DateTimeOffset.UtcNow.ToString("O");

        [JsonPropertyName("summary")]
        public SearchabilityProofSummary Summary { get; init; } = new();

        [JsonPropertyName("records")]
        public IReadOnlyList<SearchabilityProofRecord> Records { get; init; } = Array.Empty<SearchabilityProofRecord>();
    }

    private sealed class SearchabilityProofSummary
    {
        [JsonPropertyName("total_filtered_records")]
        public int TotalFilteredRecords { get; init; }

        [JsonPropertyName("searchable_identifier_presence")]
        public SearchableIdentifierPresence SearchableIdentifierPresence { get; init; } = new();

        [JsonPropertyName("unresolved_provider_search_records")]
        public int UnresolvedProviderSearchRecords { get; init; }
    }

    private sealed class SearchableIdentifierPresence
    {
        [JsonPropertyName("isin")]
        public int Isin { get; init; }

        [JsonPropertyName("cusip")]
        public int Cusip { get; init; }

        [JsonPropertyName("bloomberg")]
        public int Bloomberg { get; init; }

        [JsonPropertyName("euroclear")]
        public int Euroclear { get; init; }

        [JsonPropertyName("clearstream")]
        public int Clearstream { get; init; }
    }

    private sealed class SearchabilityProofRecord
    {
        [JsonPropertyName("isin")]
        public string Isin { get; init; } = string.Empty;

        [JsonPropertyName("instrument_type")]
        public string InstrumentType { get; init; } = string.Empty;

        [JsonPropertyName("issuer")]
        public string Issuer { get; init; } = string.Empty;

        [JsonPropertyName("holder")]
        public string Holder { get; init; } = string.Empty;

        [JsonPropertyName("deposit_reference")]
        public string DepositReference { get; init; } = string.Empty;

        [JsonPropertyName("status")]
        public string Status { get; init; } = string.Empty;

        [JsonPropertyName("searchable_identifiers")]
        public ProofSearchableIdentifiers SearchableIdentifiers { get; init; } = new();

        [JsonPropertyName("additional_data")]
        public ProofAdditionalData AdditionalData { get; init; } = new();
    }

    private sealed class ProofSearchableIdentifiers
    {
        [JsonPropertyName("isin")]
        public string Isin { get; init; } = string.Empty;

        [JsonPropertyName("cusip")]
        public string Cusip { get; init; } = string.Empty;

        [JsonPropertyName("cins")]
        public string Cins { get; init; } = string.Empty;

        [JsonPropertyName("bloomberg")]
        public string Bloomberg { get; init; } = string.Empty;

        [JsonPropertyName("euroclear")]
        public string Euroclear { get; init; } = string.Empty;

        [JsonPropertyName("clearstream")]
        public string Clearstream { get; init; } = string.Empty;

        [JsonPropertyName("oin")]
        public string Oin { get; init; } = string.Empty;

        [JsonPropertyName("listing")]
        public string Listing { get; init; } = string.Empty;
    }

    private sealed class ProofAdditionalData
    {
        [JsonPropertyName("listing")]
        public string Listing { get; init; } = string.Empty;

        [JsonPropertyName("binance_ref")]
        public string BinanceRef { get; init; } = string.Empty;

        [JsonPropertyName("okx_ref")]
        public string OkxRef { get; init; } = string.Empty;

        [JsonPropertyName("cusip")]
        public string Cusip { get; init; } = string.Empty;

        [JsonPropertyName("cins")]
        public string Cins { get; init; } = string.Empty;

        [JsonExtensionData]
        public Dictionary<string, JsonElement>? ExtensionData { get; init; }
    }

    private sealed class RegistryDocument
    {
        [JsonPropertyName("isins")]
        public Dictionary<string, RegistryInstrumentRecord> Isins { get; init; } = new(StringComparer.OrdinalIgnoreCase);
    }

    private sealed class RegistryInstrumentRecord
    {
        [JsonPropertyName("isin")]
        public string Isin { get; init; } = string.Empty;

        [JsonPropertyName("instrument_type")]
        public string InstrumentType { get; init; } = string.Empty;

        [JsonPropertyName("issuer")]
        public string Issuer { get; init; } = string.Empty;

        [JsonPropertyName("holder")]
        public string Holder { get; init; } = string.Empty;

        [JsonPropertyName("deposit_reference")]
        public string DepositReference { get; init; } = string.Empty;

        [JsonPropertyName("status")]
        public string Status { get; init; } = string.Empty;

        [JsonPropertyName("searchable_identifiers")]
        public RegistrySearchableIdentifiers SearchableIdentifiers { get; init; } = new();

        [JsonPropertyName("additional_data")]
        public RegistryAdditionalData AdditionalData { get; init; } = new();

        [JsonPropertyName("tokenization")]
        public RegistryTokenization Tokenization { get; init; } = new();

        [JsonExtensionData]
        public Dictionary<string, JsonElement>? ExtensionData { get; init; }
    }

    private sealed class RegistrySearchableIdentifiers
    {
        [JsonPropertyName("isin")]
        public string Isin { get; init; } = string.Empty;

        [JsonPropertyName("cusip")]
        public string Cusip { get; init; } = string.Empty;

        [JsonPropertyName("cins")]
        public string Cins { get; init; } = string.Empty;

        [JsonPropertyName("bloomberg")]
        public string Bloomberg { get; init; } = string.Empty;

        [JsonPropertyName("euroclear")]
        public string Euroclear { get; init; } = string.Empty;

        [JsonPropertyName("clearstream")]
        public string Clearstream { get; init; } = string.Empty;

        [JsonPropertyName("binance")]
        public string Binance { get; init; } = string.Empty;

        [JsonPropertyName("okx")]
        public string Okx { get; init; } = string.Empty;

        [JsonPropertyName("oin")]
        public string Oin { get; init; } = string.Empty;

        [JsonPropertyName("listing")]
        public string Listing { get; init; } = string.Empty;
    }

    private sealed class RegistryAdditionalData
    {
        [JsonPropertyName("cusip")]
        public string Cusip { get; init; } = string.Empty;

        [JsonPropertyName("cins")]
        public string Cins { get; init; } = string.Empty;

        [JsonPropertyName("listing")]
        public string Listing { get; init; } = string.Empty;

        [JsonPropertyName("binance_ref")]
        public string BinanceRef { get; init; } = string.Empty;

        [JsonPropertyName("okx_ref")]
        public string OkxRef { get; init; } = string.Empty;

        [JsonExtensionData]
        public Dictionary<string, JsonElement>? ExtensionData { get; init; }
    }

    private sealed class RegistryTokenization
    {
        [JsonPropertyName("exchanges")]
        public IReadOnlyList<string> Exchanges { get; init; } = Array.Empty<string>();
    }
}

public sealed class SearchabilityOptions
{
    public string ProofArtifactPath { get; set; } = Path.Combine("artifacts", "isin_registration_proof_20260424T121636Z.json");
    public string RegistryPath { get; set; } = Path.Combine("registries", "isin_registry.json");
    public SearchabilityProviderOptions Bloomberg { get; set; } = new();
    public SearchabilityProviderOptions Euroclear { get; set; } = new();
    public SearchabilityProviderOptions Clearstream { get; set; } = new();
}

public sealed class SearchabilityProviderOptions
{
    public bool Enabled { get; set; }
    public string BaseUrl { get; set; } = string.Empty;
    public string SearchTemplate { get; set; } = string.Empty;
    public string ApiKeyHeader { get; set; } = "X-API-Key";
    public string ApiKey { get; set; } = string.Empty;
    public string BearerToken { get; set; } = string.Empty;
}