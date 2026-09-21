using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using Common.Fabric.Audit;
using KoreBridge.Module.Services;
using Microsoft.Extensions.Logging;

namespace UniversalBridges.Module.Services;

/// <summary>
/// Builds the omniversal mesh from the live KoreBridge link set and routes across it.
/// Reads topology from <see cref="IKoreBridgeService"/>; delegates all value movement
/// to the workflow engine.
/// </summary>
public class UniversalBridgeTopologyService : IUniversalBridgeTopologyService
{
    private const int BridgeQueryLimit = 1000;

    private readonly IKoreBridgeService _bridgeService;
    private readonly IAuditTrail _auditTrail;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly ILogger<UniversalBridgeTopologyService> _logger;
    private readonly string _workflowEndpointRaw;

    /// <summary>Workflow engine base URL. Unset means no execution hand-off is possible, so the call fails rather than dropping the request.</summary>
    private string WorkflowEndpoint =>
        string.IsNullOrWhiteSpace(_workflowEndpointRaw)
            ? throw new UniversalBridgeTopologyException(
                "UniversalBridgeTopologyService: WORKFLOW_ENGINE_ENDPOINT is not configured. " +
                "Route execution is handed to the workflow engine and cannot proceed without it. " +
                "Set WORKFLOW_ENGINE_ENDPOINT (e.g. https://api.korenet.cloud).")
            : _workflowEndpointRaw;

    public UniversalBridgeTopologyService(
        IKoreBridgeService bridgeService,
        IAuditTrail auditTrail,
        IHttpClientFactory httpClientFactory,
        ILogger<UniversalBridgeTopologyService> logger)
    {
        _bridgeService = bridgeService;
        _auditTrail = auditTrail;
        _httpClientFactory = httpClientFactory;
        _logger = logger;
        _workflowEndpointRaw = Environment.GetEnvironmentVariable("WORKFLOW_ENGINE_ENDPOINT") ?? "";
    }

    // ── Networks & topology ───────────────────────────────────────────────────

    public async Task<IReadOnlyList<NetworkNodeDto>> GetNetworksAsync(string correlationId, CancellationToken ct = default)
    {
        var topology = await GetTopologyAsync(correlationId, ct);
        return topology.Networks;
    }

    public async Task<OmniversalTopologyDto> GetTopologyAsync(string correlationId, CancellationToken ct = default)
    {
        var links = await LoadLinksAsync(correlationId, ct);

        var adjacency = BuildAdjacency(links, activeOnly: true);
        var allNetworks = new SortedSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (var link in links)
        {
            allNetworks.Add(link.SourceNetwork);
            allNetworks.Add(link.TargetNetwork);
        }

        var nodes = allNetworks.Select(network =>
        {
            var incident = links.Where(l => Matches(l.SourceNetwork, network) || Matches(l.TargetNetwork, network)).ToList();
            var reachable = adjacency.TryGetValue(network, out var neighbours)
                ? neighbours.Keys.OrderBy(n => n, StringComparer.OrdinalIgnoreCase).ToList()
                : new List<string>();

            return new NetworkNodeDto(
                NetworkId: network,
                LinkCount: incident.Count,
                ActiveLinkCount: incident.Count(l => l.IsActive),
                DirectlyReachableNetworks: reachable);
        }).ToList();

        return new OmniversalTopologyDto(
            Networks: nodes,
            Links: links,
            NetworkCount: nodes.Count,
            LinkCount: links.Count,
            ActiveLinkCount: links.Count(l => l.IsActive),
            IsFullyConnected: IsFullyConnected(allNetworks, adjacency),
            AsOf: DateTimeOffset.UtcNow);
    }

    public async Task<IReadOnlyList<NetworkLinkDto>> GetDirectLinksAsync(
        string networkA, string networkB, string correlationId, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(networkA) || string.IsNullOrWhiteSpace(networkB))
        {
            throw new ArgumentException("Both networks must be supplied to resolve a direct link.");
        }

        var links = await LoadLinksAsync(correlationId, ct);

        return links
            .Where(l => (Matches(l.SourceNetwork, networkA) && Matches(l.TargetNetwork, networkB))
                     || (Matches(l.SourceNetwork, networkB) && Matches(l.TargetNetwork, networkA)))
            .ToList();
    }

    // ── Routing ───────────────────────────────────────────────────────────────

    public async Task<IReadOnlyList<UniversalRouteDto>> FindRoutesAsync(
        RouteSearchRequestDto request, CancellationToken ct = default)
    {
        if (request.MaxHops < 1)
        {
            throw new ArgumentException("MaxHops must be at least 1.", nameof(request));
        }

        if (Matches(request.FromNetwork, request.ToNetwork))
        {
            return Array.Empty<UniversalRouteDto>();
        }

        var links = await LoadLinksAsync(request.CorrelationId, ct);

        // Only links that are active and can actually carry this asset and amount are traversable.
        var usable = links.Where(l => CanCarry(l, request.AssetSymbol, request.Amount)).ToList();
        var adjacency = BuildAdjacency(usable, activeOnly: true);

        var routes = EnumeratePaths(adjacency, request.FromNetwork, request.ToNetwork, request.MaxHops, request.MaxRoutes);

        _logger.LogInformation(
            "Universal routing {From}->{To} asset {Asset} amount {Amount}: {RouteCount} route(s) over {UsableLinks} usable link(s). CorrelationId={CorrelationId}",
            request.FromNetwork, request.ToNetwork, request.AssetSymbol, request.Amount,
            routes.Count, usable.Count, request.CorrelationId);

        return routes;
    }

    public async Task<RouteQuoteDto> QuoteRouteAsync(
        UniversalRouteDto route, string assetSymbol, decimal amount, string correlationId, CancellationToken ct = default)
    {
        var hopQuotes = new List<HopQuoteDto>(route.Hops.Count);
        decimal totalFee = 0m;
        string feeCurrency = assetSymbol;

        foreach (var hop in route.Hops.OrderBy(h => h.Sequence))
        {
            ct.ThrowIfCancellationRequested();

            FeeEstimate estimate;
            try
            {
                estimate = await _bridgeService.EstimateFeeAsync(new FeeEstimateRequest(hop.BridgeId, assetSymbol, amount));
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Fee estimate failed for bridge {BridgeId} on route {RouteId}", hop.BridgeId, route.RouteId);
                throw new UniversalBridgeTopologyException(
                    $"Fee estimate unavailable for bridge {hop.BridgeId}; route {route.RouteId} cannot be quoted.", ex);
            }

            totalFee += estimate.Fee;
            feeCurrency = estimate.FeeCurrency;
            hopQuotes.Add(new HopQuoteDto(hop.Sequence, hop.BridgeId, estimate.Fee, estimate.FeePercent, estimate.FeeCurrency));
        }

        return new RouteQuoteDto(
            RouteId: route.RouteId,
            AssetSymbol: assetSymbol,
            Amount: amount,
            TotalFee: totalFee,
            FeeCurrency: feeCurrency,
            TotalConfirmations: route.Hops.Sum(h => h.RequiredConfirmations),
            HopQuotes: hopQuotes,
            QuotedAt: DateTimeOffset.UtcNow);
    }

    public async Task<RouteValidationDto> ValidateRouteAsync(
        UniversalRouteDto route, string assetSymbol, decimal amount, string correlationId, CancellationToken ct = default)
    {
        var hopValidations = new List<HopValidationDto>(route.Hops.Count);
        var blocking = new List<string>();

        foreach (var hop in route.Hops.OrderBy(h => h.Sequence))
        {
            ct.ThrowIfCancellationRequested();
            hopValidations.Add(await ValidateHopAsync(hop, assetSymbol, amount, blocking));
        }

        var isRoutable = blocking.Count == 0 && hopValidations.All(h => h.IsRoutable);

        return new RouteValidationDto(
            RouteId: route.RouteId,
            IsRoutable: isRoutable,
            HopValidations: hopValidations,
            BlockingReasons: blocking,
            ValidatedAt: DateTimeOffset.UtcNow);
    }

    // ── Execution hand-off ────────────────────────────────────────────────────

    public async Task<RouteExecutionHandoffDto> StartRouteExecutionAsync(
        StartRouteExecutionRequestDto request, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(request.IdempotencyKey))
        {
            throw new ArgumentException("IdempotencyKey is required to start route execution.", nameof(request));
        }

        // A route is only handed over once every hop has been shown routable.
        var validation = await ValidateRouteAsync(request.Route, request.AssetSymbol, request.Amount, request.CorrelationId, ct);
        if (!validation.IsRoutable)
        {
            throw new UniversalBridgeTopologyException(
                $"Route {request.Route.RouteId} is not routable: {string.Join("; ", validation.BlockingReasons)}");
        }

        var payload = new
        {
            workflowType = "UNIVERSAL_BRIDGE_ROUTE_TRANSFER",
            correlationId = request.CorrelationId,
            idempotencyKey = request.IdempotencyKey,
            initiatedBy = request.InitiatedBy,
            routeId = request.Route.RouteId,
            fromNetwork = request.Route.FromNetwork,
            toNetwork = request.Route.ToNetwork,
            networkPath = request.Route.NetworkPath,
            asset = request.AssetSymbol,
            amount = request.Amount,
            sourceAddress = request.SourceAddress,
            targetAddress = request.TargetAddress,
            hops = request.Route.Hops
                .OrderBy(h => h.Sequence)
                .Select(h => new { h.Sequence, h.BridgeId, h.FromNetwork, h.ToNetwork, h.RequiredConfirmations })
                .ToList()
        };

        var client = _httpClientFactory.CreateClient();
        client.DefaultRequestHeaders.Add("X-Correlation-Id", request.CorrelationId);
        client.DefaultRequestHeaders.Add("X-Idempotency-Key", request.IdempotencyKey);

        HttpResponseMessage response;
        try
        {
            response = await client.PostAsJsonAsync($"{WorkflowEndpoint}/api/v1/workflows", payload, ct);
        }
        catch (HttpRequestException ex)
        {
            _logger.LogError(ex, "Workflow hand-off unreachable for route {RouteId}", request.Route.RouteId);
            throw new UniversalBridgeTopologyException(
                $"Workflow engine unreachable; route {request.Route.RouteId} was not started.", ex);
        }

        if (!response.IsSuccessStatusCode)
        {
            _logger.LogError("Workflow hand-off returned {StatusCode} for route {RouteId}", response.StatusCode, request.Route.RouteId);
            throw new UniversalBridgeTopologyException(
                $"Workflow engine returned {(int)response.StatusCode}; route {request.Route.RouteId} was not started.");
        }

        var handoff = await response.Content.ReadFromJsonAsync<WorkflowStartResponse>(cancellationToken: ct)
            ?? throw new UniversalBridgeTopologyException(
                $"Workflow engine returned no workflow id; route {request.Route.RouteId} state is unknown.");

        await _auditTrail.LogAsync("UniversalBridgeRouteHandoff", new
        {
            workflowId = handoff.WorkflowId,
            routeId = request.Route.RouteId,
            request.CorrelationId,
            request.IdempotencyKey,
            hopCount = request.Route.HopCount,
            asset = request.AssetSymbol,
            amount = request.Amount
        });

        return new RouteExecutionHandoffDto(
            WorkflowId: handoff.WorkflowId,
            RouteId: request.Route.RouteId,
            HopCount: request.Route.HopCount,
            Status: handoff.Status ?? "STARTED",
            CorrelationId: request.CorrelationId,
            StartedAt: DateTimeOffset.UtcNow);
    }

    // ── Internals ─────────────────────────────────────────────────────────────

    private async Task<HopValidationDto> ValidateHopAsync(
        RouteHopDto hop, string assetSymbol, decimal amount, List<string> blocking)
    {
        BridgeStatusInfo status;
        ConsensusStatus consensus;
        try
        {
            status = await _bridgeService.GetBridgeStatusAsync(hop.BridgeId);
            consensus = await _bridgeService.GetConsensusStatusAsync(hop.BridgeId);
        }
        catch (Exception ex)
        {
            var reason = $"hop {hop.Sequence} ({hop.BridgeId}): validator state unavailable";
            _logger.LogError(ex, "Validator state unavailable for bridge {BridgeId}", hop.BridgeId);
            blocking.Add(reason);
            return new HopValidationDto(hop.Sequence, hop.BridgeId, false, "UNKNOWN", 0, 0, 0, false, 0m, reason);
        }

        decimal availableLiquidity;
        try
        {
            var pool = await _bridgeService.GetLiquidityPoolAsync(hop.BridgeId, assetSymbol);
            availableLiquidity = pool.AvailableLiquidity;
        }
        catch (Exception ex)
        {
            var reason = $"hop {hop.Sequence} ({hop.BridgeId}): liquidity for {assetSymbol} unavailable";
            _logger.LogError(ex, "Liquidity unavailable for bridge {BridgeId} asset {Asset}", hop.BridgeId, assetSymbol);
            blocking.Add(reason);
            return new HopValidationDto(hop.Sequence, hop.BridgeId, false, status.State.ToString(), 0, 0, 0, false, 0m, reason);
        }

        var consensusMet = consensus.RequiredSignatures > 0 && consensus.ActiveValidators >= consensus.RequiredSignatures;
        string? blockingReason = null;

        if (status.State != BridgeState.Active)
        {
            blockingReason = $"hop {hop.Sequence} ({hop.BridgeId}): bridge state is {status.State}";
        }
        else if (!consensusMet)
        {
            blockingReason = $"hop {hop.Sequence} ({hop.BridgeId}): validator consensus not met " +
                             $"({consensus.ActiveValidators}/{consensus.RequiredSignatures} required signatures)";
        }
        else if (availableLiquidity < amount)
        {
            blockingReason = $"hop {hop.Sequence} ({hop.BridgeId}): available {assetSymbol} liquidity " +
                             $"{availableLiquidity} is below {amount}";
        }

        if (blockingReason is not null)
        {
            blocking.Add(blockingReason);
        }

        return new HopValidationDto(
            Sequence: hop.Sequence,
            BridgeId: hop.BridgeId,
            IsRoutable: blockingReason is null,
            BridgeState: status.State.ToString(),
            TotalValidators: consensus.TotalValidators,
            ActiveValidators: consensus.ActiveValidators,
            RequiredSignatures: consensus.RequiredSignatures,
            ConsensusMet: consensusMet,
            AvailableLiquidity: availableLiquidity,
            BlockingReason: blockingReason);
    }

    private async Task<List<NetworkLinkDto>> LoadLinksAsync(string correlationId, CancellationToken ct)
    {
        ct.ThrowIfCancellationRequested();

        IEnumerable<Bridge> bridges;
        try
        {
            bridges = await _bridgeService.ListBridgesAsync(new BridgeQuery(Limit: BridgeQueryLimit));
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Bridge topology unavailable. CorrelationId={CorrelationId}", correlationId);
            throw new UniversalBridgeTopologyException(
                "Bridge topology could not be loaded; no route may be assumed viable.", ex);
        }

        return bridges.Select(ToLink).ToList();
    }

    private static NetworkLinkDto ToLink(Bridge bridge) => new(
        BridgeId: bridge.BridgeId,
        BridgeName: bridge.Name,
        SourceNetwork: bridge.SourceChain,
        TargetNetwork: bridge.TargetChain,
        BridgeType: bridge.Type.ToString(),
        State: bridge.State.ToString(),
        IsActive: bridge.State == BridgeState.Active,
        RequiredConfirmations: bridge.Config?.RequiredConfirmations ?? 0,
        MinTransfer: bridge.Config?.MinTransfer ?? 0m,
        MaxTransfer: bridge.Config?.MaxTransfer ?? 0m,
        SupportedAssets: bridge.Config?.SupportedAssets?.ToList() ?? new List<string>());

    private static bool CanCarry(NetworkLinkDto link, string assetSymbol, decimal amount)
    {
        if (!link.IsActive)
        {
            return false;
        }

        if (link.SupportedAssets.Count > 0 &&
            !link.SupportedAssets.Any(a => Matches(a, assetSymbol)))
        {
            return false;
        }

        if (link.MinTransfer > 0m && amount < link.MinTransfer)
        {
            return false;
        }

        if (link.MaxTransfer > 0m && amount > link.MaxTransfer)
        {
            return false;
        }

        return true;
    }

    /// <summary>Links are traversable in both directions, so each one contributes two edges.</summary>
    private static Dictionary<string, Dictionary<string, NetworkLinkDto>> BuildAdjacency(
        IReadOnlyList<NetworkLinkDto> links, bool activeOnly)
    {
        var adjacency = new Dictionary<string, Dictionary<string, NetworkLinkDto>>(StringComparer.OrdinalIgnoreCase);

        foreach (var link in links)
        {
            if (activeOnly && !link.IsActive)
            {
                continue;
            }

            AddEdge(adjacency, link.SourceNetwork, link.TargetNetwork, link);
            AddEdge(adjacency, link.TargetNetwork, link.SourceNetwork, link);
        }

        return adjacency;
    }

    private static void AddEdge(
        Dictionary<string, Dictionary<string, NetworkLinkDto>> adjacency,
        string from, string to, NetworkLinkDto link)
    {
        if (!adjacency.TryGetValue(from, out var neighbours))
        {
            neighbours = new Dictionary<string, NetworkLinkDto>(StringComparer.OrdinalIgnoreCase);
            adjacency[from] = neighbours;
        }

        // Prefer the cheaper-to-confirm link when two bridges join the same pair.
        if (!neighbours.TryGetValue(to, out var existing) ||
            link.RequiredConfirmations < existing.RequiredConfirmations)
        {
            neighbours[to] = link;
        }
    }

    /// <summary>Breadth-first so shorter paths surface first; a network is never revisited within a path.</summary>
    private static List<UniversalRouteDto> EnumeratePaths(
        Dictionary<string, Dictionary<string, NetworkLinkDto>> adjacency,
        string from, string to, int maxHops, int maxRoutes)
    {
        var routes = new List<UniversalRouteDto>();
        if (!adjacency.ContainsKey(from))
        {
            return routes;
        }

        var queue = new Queue<List<NetworkLinkDto>>();
        var starts = adjacency[from];
        foreach (var edge in starts.Values)
        {
            queue.Enqueue(new List<NetworkLinkDto> { edge });
        }

        while (queue.Count > 0 && routes.Count < maxRoutes)
        {
            var path = queue.Dequeue();
            var current = TerminalNetwork(from, path);

            if (Matches(current, to))
            {
                routes.Add(BuildRoute(from, to, path));
                continue;
            }

            if (path.Count >= maxHops || !adjacency.TryGetValue(current, out var neighbours))
            {
                continue;
            }

            var visited = VisitedNetworks(from, path);
            foreach (var (next, edge) in neighbours)
            {
                if (visited.Contains(next))
                {
                    continue;
                }

                var extended = new List<NetworkLinkDto>(path) { edge };
                queue.Enqueue(extended);
            }
        }

        return routes.OrderBy(r => r.HopCount).ToList();
    }

    private static string TerminalNetwork(string start, IReadOnlyList<NetworkLinkDto> path)
    {
        var current = start;
        foreach (var link in path)
        {
            current = Matches(link.SourceNetwork, current) ? link.TargetNetwork : link.SourceNetwork;
        }

        return current;
    }

    private static HashSet<string> VisitedNetworks(string start, IReadOnlyList<NetworkLinkDto> path)
    {
        var visited = new HashSet<string>(StringComparer.OrdinalIgnoreCase) { start };
        var current = start;
        foreach (var link in path)
        {
            current = Matches(link.SourceNetwork, current) ? link.TargetNetwork : link.SourceNetwork;
            visited.Add(current);
        }

        return visited;
    }

    private static UniversalRouteDto BuildRoute(string from, string to, IReadOnlyList<NetworkLinkDto> path)
    {
        var hops = new List<RouteHopDto>(path.Count);
        var networkPath = new List<string> { from };
        var current = from;

        for (var i = 0; i < path.Count; i++)
        {
            var link = path[i];
            var next = Matches(link.SourceNetwork, current) ? link.TargetNetwork : link.SourceNetwork;
            hops.Add(new RouteHopDto(i + 1, link.BridgeId, current, next, link.RequiredConfirmations));
            networkPath.Add(next);
            current = next;
        }

        return new UniversalRouteDto(
            RouteId: DeriveRouteId(from, to, path),
            FromNetwork: from,
            ToNetwork: to,
            Hops: hops,
            HopCount: hops.Count,
            IsDirect: hops.Count == 1,
            NetworkPath: networkPath);
    }

    /// <summary>Deterministic so the same path always yields the same id across callers and retries.</summary>
    private static string DeriveRouteId(string from, string to, IReadOnlyList<NetworkLinkDto> path)
    {
        var canonical = $"{from.ToUpperInvariant()}|{to.ToUpperInvariant()}|{string.Join(">", path.Select(p => p.BridgeId))}";
        var hash = SHA256.HashData(Encoding.UTF8.GetBytes(canonical));
        return "UBR-" + Convert.ToHexString(hash)[..16];
    }

    private static bool IsFullyConnected(
        ICollection<string> networks,
        Dictionary<string, Dictionary<string, NetworkLinkDto>> adjacency)
    {
        if (networks.Count <= 1)
        {
            return true;
        }

        var start = networks.First();
        var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase) { start };
        var queue = new Queue<string>();
        queue.Enqueue(start);

        while (queue.Count > 0)
        {
            var current = queue.Dequeue();
            if (!adjacency.TryGetValue(current, out var neighbours))
            {
                continue;
            }

            foreach (var next in neighbours.Keys)
            {
                if (seen.Add(next))
                {
                    queue.Enqueue(next);
                }
            }
        }

        return seen.Count == networks.Count;
    }

    private static bool Matches(string a, string b) => string.Equals(a, b, StringComparison.OrdinalIgnoreCase);

    private sealed record WorkflowStartResponse(string WorkflowId, string? Status);
}
