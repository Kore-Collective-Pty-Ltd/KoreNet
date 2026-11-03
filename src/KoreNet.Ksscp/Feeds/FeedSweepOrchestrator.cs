using KoreNet.Ksscp.Domain;
using KoreNet.Ksscp.Finality;

namespace KoreNet.Ksscp.Feeds;

/// <summary>Per-binding sweep outcome — a skipped binding is reported, never silent.</summary>
public sealed record BindingSweepResult
{
    public required string BankCode { get; init; }
    public required string ChannelType { get; init; }
    public required FeedBindingState State { get; init; }
    public string? Detail { get; init; }
    public FeedSweepResult? Sweep { get; init; }
}

/// <summary>Fleet-wide feed sweep report.</summary>
public sealed record FeedSweepReport
{
    public required string CorrelationId { get; init; }
    public required IReadOnlyList<BindingSweepResult> Results { get; init; }
    public int ActiveBindings => Results.Count(r => r.State == FeedBindingState.Active);
    public int PendingBindings => Results.Count(r => r.State == FeedBindingState.PendingEndpoint);
    public int EntriesSubmitted => Results.Sum(r => r.Sweep?.EntriesSubmitted ?? 0);
    public int EntriesUncorrelated => Results.Sum(r => r.Sweep?.EntriesUncorrelated ?? 0);
    public int FailedFiles => Results.Sum(r => r.Sweep?.FailedFiles.Count ?? 0);
}

/// <summary>
/// Spec §38–44 fleet feed runner — sweeps every provisioned feed binding from
/// <c>feeds.v1.json</c> into the truth adapters. Bindings whose endpoint env
/// material is absent are reported <see cref="FeedBindingState.PendingEndpoint"/>,
/// not swept and not errored. A binding that resolves is swept fail-closed.
/// </summary>
public sealed class FeedSweepOrchestrator
{
    private readonly FeedBindingCatalog _catalog;
    private readonly ITruthFeedService _feeds;
    private readonly IReadOnlyDictionary<TruthDimension, TruthAdapterBase> _adapters;

    public FeedSweepOrchestrator(
        FeedBindingCatalog catalog,
        ITruthFeedService feeds,
        IEnumerable<TruthAdapterBase> adapters)
    {
        _catalog = catalog;
        _feeds = feeds;
        _adapters = adapters.GroupBy(a => a.Dimension).ToDictionary(g => g.Key, g => g.First());
    }

    /// <summary>Resolution state of every binding/channel, without sweeping.</summary>
    public IReadOnlyList<ResolvedFeedBinding> Inventory()
        => _catalog.Bindings
            .SelectMany(b => b.Channels.Select(c => FeedBindingResolver.Resolve(b, c)))
            .ToList();

    public async Task<FeedSweepReport> SweepAllAsync(
        string correlationId, string? bankCode = null, CancellationToken ct = default)
    {
        var results = new List<BindingSweepResult>();
        foreach (var resolved in Inventory())
        {
            ct.ThrowIfCancellationRequested();
            if (bankCode is not null
                && !resolved.Binding.BankCode.Equals(bankCode, StringComparison.OrdinalIgnoreCase))
                continue;

            if (resolved.State != FeedBindingState.Active)
            {
                results.Add(new BindingSweepResult
                {
                    BankCode = resolved.Binding.BankCode,
                    ChannelType = resolved.Channel.Type,
                    State = resolved.State,
                    Detail = resolved.Detail
                });
                continue;
            }

            results.Add(await SweepBindingAsync(resolved, correlationId, ct));
        }

        return new FeedSweepReport { CorrelationId = correlationId, Results = results };
    }

    private async Task<BindingSweepResult> SweepBindingAsync(
        ResolvedFeedBinding resolved, string correlationId, CancellationToken ct)
    {
        var b = resolved.Binding;
        if (!Enum.TryParse<TruthDimension>(b.TruthDimension, ignoreCase: true, out var dim)
            || !_adapters.TryGetValue(dim, out var adapter))
        {
            return new BindingSweepResult
            {
                BankCode = b.BankCode, ChannelType = resolved.Channel.Type,
                State = FeedBindingState.UnsupportedChannel,
                Detail = $"no adapter for dimension '{b.TruthDimension}'"
            };
        }
        if (!Enum.TryParse<EvidenceClass>(b.AuthorityClass, ignoreCase: true, out var cls))
            cls = EvidenceClass.B;

        var context = new TruthFeedContext
        {
            InstitutionId = b.BankCode,
            SourceSystem = $"ksscp-feed-{resolved.Channel.Type}",
            AuthorityClass = cls,
            Jurisdiction = b.Jurisdiction
        };

        FeedSweepResult sweep;
        try
        {
            sweep = resolved.Sftp is not null
                ? await RunSftpAsync(resolved.Sftp, adapter, context, correlationId, ct)
                : await new DirectoryStatementFeedSource(
                        resolved.DirectoryPath!, adapter, _feeds, context)
                    .SweepOnceAsync(correlationId, ct);
        }
        catch (Exception ex)
        {
            return new BindingSweepResult
            {
                BankCode = b.BankCode, ChannelType = resolved.Channel.Type,
                State = FeedBindingState.Active,
                Detail = $"sweep failed: {ex.GetType().Name}: {ex.Message}",
                Sweep = new FeedSweepResult
                {
                    FilesProcessed = 0, EntriesSubmitted = 0, EntriesUncorrelated = 0,
                    FailedFiles = ["<source-error>"], Submissions = []
                }
            };
        }

        return new BindingSweepResult
        {
            BankCode = b.BankCode, ChannelType = resolved.Channel.Type,
            State = FeedBindingState.Active, Sweep = sweep
        };
    }

    /// <summary>
    /// SFTP channels run on a dedicated client per binding — one bank's endpoint
    /// failure cannot starve the others.
    /// </summary>
    private async Task<FeedSweepResult> RunSftpAsync(
        SftpFeedConfig config, TruthAdapterBase adapter,
        TruthFeedContext context, string correlationId, CancellationToken ct)
        => await Task.Run(async () =>
        {
            using var source = new SftpStatementFeedSource(config, adapter, _feeds, context);
            return await source.SweepOnceAsync(correlationId, ct);
        }, ct);
}
