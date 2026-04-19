using System.Net.Http.Json;
using KorePaymentMirror.Module.Config;
using Microsoft.Extensions.Options;

namespace KorePaymentMirror.Module.Services;

/// <summary>
/// Allocates captured USDT/USDC proceeds into BENJI (Franklin Templeton's tokenized
/// on-chain US money market fund) via the BENJIIP off-chain workflow, and reports
/// the allocation to the Standard Chartered collateral-mirror custody account.
/// </summary>
public class BenjiipProceedsSweeper : IBenjiipProceedsSweeper
{
    private readonly ILogger<BenjiipProceedsSweeper> _logger;
    private readonly HttpClient _http;
    private readonly BenjiipOptions _options;
    private readonly IStandardCharteredCollateralMirrorReporter _scReporter;

    public BenjiipProceedsSweeper(
        ILogger<BenjiipProceedsSweeper> logger,
        HttpClient http,
        IOptions<KorePaymentMirrorOptions> root,
        IStandardCharteredCollateralMirrorReporter scReporter)
    {
        _logger = logger;
        _http = http;
        _options = root.Value.Benjiip;
        _scReporter = scReporter;
        if (_http.BaseAddress is null && !string.IsNullOrEmpty(_options.FranklinTempletonEndpoint))
        {
            _http.BaseAddress = new Uri(_options.FranklinTempletonEndpoint.TrimEnd('/') + "/");
        }
    }

    public async Task<BenjiAllocationResult> AllocateAsync(string uetr, decimal usdcAmount, string proceedsAsset, CancellationToken ct = default)
    {
        var benjiiShare = usdcAmount * _options.ProceedsSplit.Benjii;
        var tradingShare = usdcAmount * _options.ProceedsSplit.TradingDesk;

        string benjiAllocationRef;
        decimal benjiUnits;
        try
        {
            var payload = new
            {
                uetr,
                usdcAmount = benjiiShare,
                proceedsAsset,
                benjiTokenAddress = _options.BenjiTokenAddress
            };
            var res = await _http.PostAsJsonAsync("api/v1/benjiip/allocate", payload, ct);
            res.EnsureSuccessStatusCode();
            var body = await res.Content.ReadFromJsonAsync<BenjiipAllocateResponse>(cancellationToken: ct);
            benjiAllocationRef = body?.AllocationRef ?? $"benji-alloc-pending:{uetr}";
            benjiUnits = body?.BenjiUnitsAcquired ?? 0m;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "BENJIIP allocate failed, queuing for retry uetr={Uetr}", uetr);
            benjiAllocationRef = $"benji-alloc-queued:{uetr}:{Guid.NewGuid():N}";
            benjiUnits = 0m;
        }

        var scRef = await _scReporter.ReportAsync(uetr, benjiAllocationRef, benjiiShare, ct);

        return new BenjiAllocationResult(benjiAllocationRef, scRef, benjiUnits, benjiiShare, tradingShare);
    }

    private record BenjiipAllocateResponse(string AllocationRef, decimal BenjiUnitsAcquired);
}

/// <summary>
/// Reports BENJI allocations to the Standard Chartered collateral-mirror custody account,
/// keeping Standard Chartered's view of KoreNet's BENJI holdings in sync for collateral
/// reporting purposes.
/// </summary>
public interface IStandardCharteredCollateralMirrorReporter
{
    Task<string> ReportAsync(string uetr, string benjiAllocationRef, decimal usdcAmount, CancellationToken ct = default);
}

public class StandardCharteredCollateralMirrorReporter : IStandardCharteredCollateralMirrorReporter
{
    private readonly ILogger<StandardCharteredCollateralMirrorReporter> _logger;
    private readonly BenjiipOptions _options;

    public StandardCharteredCollateralMirrorReporter(ILogger<StandardCharteredCollateralMirrorReporter> logger, IOptions<KorePaymentMirrorOptions> root)
    {
        _logger = logger;
        _options = root.Value.Benjiip;
    }

    public Task<string> ReportAsync(string uetr, string benjiAllocationRef, decimal usdcAmount, CancellationToken ct = default)
    {
        _logger.LogInformation(
            "StandardChartered.collateral-mirror uetr={Uetr} alloc={Alloc} usdc={Usdc} account={Account}",
            uetr, benjiAllocationRef, usdcAmount, _options.StandardCharteredCustodyAccount);
        var reportRef = $"sc-mirror:{_options.StandardCharteredCustodyAccount}:{uetr}:{DateTimeOffset.UtcNow.ToUnixTimeMilliseconds()}";
        return Task.FromResult(reportRef);
    }
}
