using System.Text.Json;
using Sentinel.OmniView.Console.Models;

namespace Sentinel.OmniView.Console.Services;

public interface IPlaybookService
{
    Task<List<Playbook>> GetPlaybooksAsync(CancellationToken ct = default);
    Task<Playbook?> GetPlaybookAsync(string playbookId, CancellationToken ct = default);
    Task<List<UiActionsRegistry>> GetUiActionsAsync(CancellationToken ct = default);
    Task<OmniViewTriggerRequest> BuildTriggerRequestFromPlaybookAsync(
        Playbook playbook,
        PlaybookOverrides? overrides = null,
        CancellationToken ct = default);
}

public class PlaybookService : IPlaybookService
{
    private readonly ILogger<PlaybookService> _logger;
    private readonly IConfiguration _configuration;
    private readonly string _playbooksPath;
    private List<Playbook>? _cachedPlaybooks;
    private List<UiActionsRegistry>? _cachedUiActions;
    private DateTime _lastCacheRefresh = DateTime.MinValue;
    private readonly TimeSpan _cacheExpiry = TimeSpan.FromMinutes(5);

    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNameCaseInsensitive = true,
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase
    };

    public PlaybookService(ILogger<PlaybookService> logger, IConfiguration configuration)
    {
        _logger = logger;
        _configuration = configuration;
        _playbooksPath = configuration["OmniView:PlaybooksPath"]
            ?? Path.Combine(AppContext.BaseDirectory, "..", "..", "..", "..", "config", "playbooks");
    }

    public async Task<List<Playbook>> GetPlaybooksAsync(CancellationToken ct = default)
    {
        if (_cachedPlaybooks != null && DateTime.UtcNow - _lastCacheRefresh < _cacheExpiry)
        {
            return _cachedPlaybooks;
        }

        var playbooks = new List<Playbook>();

        try
        {
            var playbookFiles = new[]
            {
                "sentinel-omniview-playbooks.json",
                "sentinel-omniview-playbooks.v2.json",
                "sentinel-omniview-playbooks.v3.json"
            };

            foreach (var fileName in playbookFiles)
            {
                var filePath = Path.Combine(_playbooksPath, fileName);
                if (File.Exists(filePath))
                {
                    var json = await File.ReadAllTextAsync(filePath, ct);
                    var registry = JsonSerializer.Deserialize<PlaybookRegistry>(json, JsonOptions);
                    if (registry?.Playbooks != null)
                    {
                        playbooks.AddRange(registry.Playbooks);
                        _logger.LogInformation("Loaded {Count} playbooks from {File}", registry.Playbooks.Count, fileName);
                    }
                }
                else
                {
                    _logger.LogWarning("Playbook file not found: {FilePath}", filePath);
                }
            }

            _cachedPlaybooks = playbooks;
            _lastCacheRefresh = DateTime.UtcNow;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error loading playbooks from {Path}", _playbooksPath);
        }

        return playbooks;
    }

    public async Task<Playbook?> GetPlaybookAsync(string playbookId, CancellationToken ct = default)
    {
        var playbooks = await GetPlaybooksAsync(ct);
        return playbooks.FirstOrDefault(p => p.Id.Equals(playbookId, StringComparison.OrdinalIgnoreCase));
    }

    public async Task<List<UiActionsRegistry>> GetUiActionsAsync(CancellationToken ct = default)
    {
        if (_cachedUiActions != null && DateTime.UtcNow - _lastCacheRefresh < _cacheExpiry)
        {
            return _cachedUiActions;
        }

        var uiActions = new List<UiActionsRegistry>();

        try
        {
            var uiActionFiles = new[]
            {
                "sentinel-omniview-ui-actions.json",
                "sentinel-omniview-ui-actions.v2.json",
                "sentinel-omniview-ui-actions.v3.json"
            };

            foreach (var fileName in uiActionFiles)
            {
                var filePath = Path.Combine(_playbooksPath, fileName);
                if (File.Exists(filePath))
                {
                    var json = await File.ReadAllTextAsync(filePath, ct);
                    var registry = JsonSerializer.Deserialize<UiActionsRegistry>(json, JsonOptions);
                    if (registry != null)
                    {
                        uiActions.Add(registry);
                        _logger.LogInformation("Loaded UI actions from {File}", fileName);
                    }
                }
                else
                {
                    _logger.LogWarning("UI actions file not found: {FilePath}", filePath);
                }
            }

            _cachedUiActions = uiActions;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error loading UI actions from {Path}", _playbooksPath);
        }

        return uiActions;
    }

    public Task<OmniViewTriggerRequest> BuildTriggerRequestFromPlaybookAsync(
        Playbook playbook,
        PlaybookOverrides? overrides = null,
        CancellationToken ct = default)
    {
        var template = playbook.KrptTemplate;

        var dateFrom = ResolveDate(template.DateRangeMode, template.RelativeFrom, template.DateFrom);
        var dateTo = ResolveDate(template.DateRangeMode, template.RelativeTo, template.DateTo);

        if (overrides?.DateFrom.HasValue == true)
        {
            dateFrom = overrides.DateFrom.Value;
        }
        if (overrides?.DateTo.HasValue == true)
        {
            dateTo = overrides.DateTo.Value;
        }

        var accounts = overrides?.Accounts ?? template.Accounts ?? new List<string>();

        if (overrides?.VaultIds != null)
        {
            accounts = accounts.Concat(overrides.VaultIds.Select(v => $"VAULT:{v}")).ToList();
        }

        var mode = Enum.TryParse<OmniViewJobMode>(template.Profile, true, out var parsedMode)
            ? parsedMode
            : OmniViewJobMode.STANDARD;

        var request = new OmniViewTriggerRequest
        {
            Mode = mode,
            DateFrom = dateFrom,
            DateTo = dateTo,
            Accounts = accounts,
            DryRun = overrides?.DryRun ?? template.DryRun,
            EnforceVisibility = template.EnforceVisibility,
            IncludeInternalLedgers = template.Options?.IncludeInternalLedgers ?? true,
            IncludeKorevault = template.Options?.IncludeKorevault ?? true,
            IncludeKorechain = template.Options?.IncludeKorechain ?? true,
            IncludeGateways = template.Options?.IncludeGateways ?? true,
            IncludeSwiftIso = template.Options?.IncludeSwiftIso ?? true,
            IncludeBankCoreApis = template.Options?.IncludeBankCoreApis ?? true,
            IncludeOpenBanking = template.Options?.IncludeOpenBanking ?? true,
            IncludeCardProcessors = template.Options?.IncludeCardProcessors ?? true,
            BankFilter = template.Options?.BankFilter,
            RegionFilter = template.Options?.RegionFilter,
            CurrencyFilter = template.Options?.CurrencyFilter,
            RegulatorFilter = template.Options?.RegulatorFilter,
            DealFilter = template.Options?.DealFilter,
            CounterpartyFilter = template.Options?.CounterpartyFilter,
            AnchorAllTransactions = template.Options?.AnchorAllTransactions ?? false,
            EmitUvEvents = template.Options?.EmitUvEvents ?? false,
            EmitPerTxnKrpt = template.Options?.EmitPerTxnKrpt ?? false,
            ReportingMode = template.Options?.ReportingMode
        };

        if (overrides?.DealCode != null)
        {
            request.DealFilter = new List<string> { overrides.DealCode };
        }
        if (overrides?.Counterparties != null)
        {
            request.CounterpartyFilter = overrides.Counterparties;
        }

        return Task.FromResult(request); // Production: sync result wrapped
    }

    private static DateTime ResolveDate(string dateRangeMode, string? relativeValue, string? absoluteValue)
    {
        if (dateRangeMode.Equals("ABSOLUTE", StringComparison.OrdinalIgnoreCase) && !string.IsNullOrEmpty(absoluteValue))
        {
            if (DateTime.TryParse(absoluteValue, out var parsed))
            {
                return parsed;
            }
        }

        if (string.IsNullOrEmpty(relativeValue))
        {
            return DateTime.UtcNow;
        }

        if (relativeValue.Equals("now", StringComparison.OrdinalIgnoreCase))
        {
            return DateTime.UtcNow;
        }

        if (relativeValue.Equals("start_of_month", StringComparison.OrdinalIgnoreCase))
        {
            var now = DateTime.UtcNow;
            return new DateTime(now.Year, now.Month, 1, 0, 0, 0, DateTimeKind.Utc);
        }

        if (relativeValue.Equals("start_of_year", StringComparison.OrdinalIgnoreCase))
        {
            var now = DateTime.UtcNow;
            return new DateTime(now.Year, 1, 1, 0, 0, 0, DateTimeKind.Utc);
        }

        if (relativeValue.StartsWith("-") && relativeValue.Length > 1)
        {
            var value = relativeValue.Substring(1);
            var unit = value.Last();
            if (int.TryParse(value.Substring(0, value.Length - 1), out var amount))
            {
                return unit switch
                {
                    'h' => DateTime.UtcNow.AddHours(-amount),
                    'd' => DateTime.UtcNow.AddDays(-amount),
                    'w' => DateTime.UtcNow.AddDays(-amount * 7),
                    'm' => DateTime.UtcNow.AddMonths(-amount),
                    'y' => DateTime.UtcNow.AddYears(-amount),
                    _ => DateTime.UtcNow
                };
            }
        }

        return DateTime.UtcNow;
    }
}
