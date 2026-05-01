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
    private SearchabilityProofDocument? _cachedProof;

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
        var normalizedQuery = (query ?? string.Empty).Trim();
        var normalizedProvider = NormalizeProvider(provider);
        var take = Math.Clamp(limit, 1, 200);
        var liveVerificationAttempted = !string.IsNullOrWhiteSpace(normalizedQuery);

        var filteredRecords = proof.Records
            .Where(record => MatchesQuery(record, normalizedQuery) && MatchesProviderFilter(record, normalizedProvider))
            .Take(take)
            .ToArray();

        var recordTasks = filteredRecords.Select(record => BuildRecordAsync(record, normalizedProvider, liveVerificationAttempted, ct));
        var mappedRecords = await Task.WhenAll(recordTasks);

        return new InstrumentSearchabilityResponse
        {
            GeneratedAt = proof.GeneratedAt,
            Query = normalizedQuery,
            LiveVerificationAttempted = liveVerificationAttempted,
            Summary = new InstrumentSearchabilitySummary
            {
                TotalRecords = proof.Summary.TotalFilteredRecords,
                SearchableIsinCount = proof.Summary.SearchableIdentifierPresence.Isin,
                BloombergCount = proof.Summary.SearchableIdentifierPresence.Bloomberg,
                EuroclearCount = proof.Summary.SearchableIdentifierPresence.Euroclear,
                ClearstreamCount = proof.Summary.SearchableIdentifierPresence.Clearstream,
                UnresolvedCount = proof.Summary.UnresolvedProviderSearchRecords,
            },
            ProviderModes = new SearchabilityProviderModes
            {
                Isin = "proof-index",
                Bloomberg = DescribeProviderMode(_options.Bloomberg),
                Euroclear = DescribeProviderMode(_options.Euroclear),
                Clearstream = DescribeProviderMode(_options.Clearstream),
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

    private string ResolveArtifactPath()
    {
        var configuredPath = string.IsNullOrWhiteSpace(_options.ProofArtifactPath)
            ? Path.Combine("artifacts", "isin_registration_proof_20260424T121636Z.json")
            : _options.ProofArtifactPath;

        var candidate = Path.IsPathRooted(configuredPath)
            ? configuredPath
            : Path.Combine(AppContext.BaseDirectory, configuredPath);

        if (!File.Exists(candidate))
        {
            throw new FileNotFoundException($"Instrument searchability proof artifact was not found at {candidate}.", candidate);
        }

        return candidate;
    }

    private static string NormalizeProvider(string provider)
    {
        return provider.Trim().ToLowerInvariant() switch
        {
            "isin" => "isin",
            "bloomberg" => "bloomberg",
            "euroclear" => "euroclear",
            "clearstream" => "clearstream",
            "gaps" => "gaps",
            _ => "all",
        };
    }

    private static bool MatchesQuery(SearchabilityProofRecord record, string query)
    {
        if (string.IsNullOrWhiteSpace(query))
        {
            return true;
        }

        var normalized = query.ToLowerInvariant();
        return Contains(record.Isin, normalized)
            || Contains(record.InstrumentType, normalized)
            || Contains(record.Issuer, normalized)
            || Contains(record.Holder, normalized)
            || Contains(record.DepositReference, normalized)
            || Contains(record.SearchableIdentifiers.Isin, normalized)
            || Contains(record.SearchableIdentifiers.Bloomberg, normalized)
            || Contains(record.SearchableIdentifiers.Euroclear, normalized)
            || Contains(record.SearchableIdentifiers.Clearstream, normalized);
    }

    private static bool Contains(string? value, string query)
    {
        return !string.IsNullOrWhiteSpace(value) && value.Contains(query, StringComparison.OrdinalIgnoreCase);
    }

    private static bool MatchesProviderFilter(SearchabilityProofRecord record, string provider)
    {
        return provider switch
        {
            "bloomberg" => !string.IsNullOrWhiteSpace(record.SearchableIdentifiers.Bloomberg),
            "euroclear" => !string.IsNullOrWhiteSpace(record.SearchableIdentifiers.Euroclear),
            "clearstream" => !string.IsNullOrWhiteSpace(record.SearchableIdentifiers.Clearstream),
            "gaps" => string.IsNullOrWhiteSpace(record.SearchableIdentifiers.Bloomberg)
                || string.IsNullOrWhiteSpace(record.SearchableIdentifiers.Euroclear)
                || string.IsNullOrWhiteSpace(record.SearchableIdentifiers.Clearstream),
            _ => true,
        };
    }

    private async Task<InstrumentSearchabilityRecordDto> BuildRecordAsync(
        SearchabilityProofRecord record,
        string providerFilter,
        bool liveVerificationAttempted,
        CancellationToken ct)
    {
        var missingIdentifiers = BuildMissingIdentifiers(record);
        var probeAllProviders = providerFilter is "all" or "gaps" or "isin";

        var isinStatus = BuildProofStatus(
            provider: "isin",
            searchKey: record.SearchableIdentifiers.Isin,
            searchable: !string.IsNullOrWhiteSpace(record.SearchableIdentifiers.Isin),
            note: $"Primary ISIN {record.Isin} is indexed in the local proof registry.");

        var bloombergStatus = await BuildProviderStatusAsync(
            provider: "bloomberg",
            searchKey: record.SearchableIdentifiers.Bloomberg,
            liveVerificationAttempted: liveVerificationAttempted && (probeAllProviders || providerFilter == "bloomberg"),
            options: _options.Bloomberg,
            ct: ct);

        var euroclearStatus = await BuildProviderStatusAsync(
            provider: "euroclear",
            searchKey: record.SearchableIdentifiers.Euroclear,
            liveVerificationAttempted: liveVerificationAttempted && (probeAllProviders || providerFilter == "euroclear"),
            options: _options.Euroclear,
            ct: ct);

        var clearstreamStatus = await BuildProviderStatusAsync(
            provider: "clearstream",
            searchKey: record.SearchableIdentifiers.Clearstream,
            liveVerificationAttempted: liveVerificationAttempted && (probeAllProviders || providerFilter == "clearstream"),
            options: _options.Clearstream,
            ct: ct);

        return new InstrumentSearchabilityRecordDto
        {
            Isin = record.Isin,
            InstrumentType = record.InstrumentType,
            Issuer = record.Issuer,
            Holder = record.Holder,
            DepositReference = record.DepositReference,
            Status = record.Status,
            EscalationRequired = missingIdentifiers.Count > 0,
            MissingIdentifiers = missingIdentifiers,
            ProviderStatuses = new SearchabilityProviderStatuses
            {
                Isin = isinStatus,
                Bloomberg = bloombergStatus,
                Euroclear = euroclearStatus,
                Clearstream = clearstreamStatus,
            },
        };
    }

    private static List<string> BuildMissingIdentifiers(SearchabilityProofRecord record)
    {
        var missing = new List<string>();

        if (string.IsNullOrWhiteSpace(record.SearchableIdentifiers.Bloomberg))
        {
            missing.Add("bloomberg");
        }

        if (string.IsNullOrWhiteSpace(record.SearchableIdentifiers.Euroclear))
        {
            missing.Add("euroclear");
        }

        if (string.IsNullOrWhiteSpace(record.SearchableIdentifiers.Clearstream))
        {
            missing.Add("clearstream");
        }

        if (string.IsNullOrWhiteSpace(record.SearchableIdentifiers.Oin))
        {
            missing.Add("oin");
        }

        return missing;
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
            "bloomberg" => "Bloomberg",
            "euroclear" => "Euroclear",
            "clearstream" => "Clearstream",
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
    }

    private sealed class ProofSearchableIdentifiers
    {
        [JsonPropertyName("isin")]
        public string Isin { get; init; } = string.Empty;

        [JsonPropertyName("bloomberg")]
        public string Bloomberg { get; init; } = string.Empty;

        [JsonPropertyName("euroclear")]
        public string Euroclear { get; init; } = string.Empty;

        [JsonPropertyName("clearstream")]
        public string Clearstream { get; init; } = string.Empty;

        [JsonPropertyName("oin")]
        public string Oin { get; init; } = string.Empty;
    }
}

public sealed class SearchabilityOptions
{
    public string ProofArtifactPath { get; set; } = Path.Combine("artifacts", "isin_registration_proof_20260424T121636Z.json");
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