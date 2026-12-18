namespace KoreNet.Correspondent.Infrastructure.Services;

using KoreNet.Correspondent.Domain.Enums;
using KoreNet.Correspondent.Domain.Models;

public sealed class AlieRoutingService
{
    private readonly double _globalMinCorridorTrustScore;
    private readonly Dictionary<AmountBand, double> _bandMinimums;
    private readonly Dictionary<Guid, CorridorOverride> _corridorOverrides;

    public AlieRoutingService(
        double globalMinCorridorTrustScore = 70,
        Dictionary<AmountBand, double>? bandMinimums = null,
        Dictionary<Guid, CorridorOverride>? corridorOverrides = null)
    {
        _globalMinCorridorTrustScore = globalMinCorridorTrustScore;
        _bandMinimums = bandMinimums ?? new Dictionary<AmountBand, double>
        {
            { AmountBand.SMALL, 60 },
            { AmountBand.MEDIUM, 70 },
            { AmountBand.LARGE, 80 },
            { AmountBand.XL, 85 }
        };
        _corridorOverrides = corridorOverrides ?? new Dictionary<Guid, CorridorOverride>();
    }

    public AlieRouteResult Route(AlieRouteRequest request, List<(Guid CorridorId, double Score, double LatencyMs)> candidates)
    {
        var bandMin = _bandMinimums.GetValueOrDefault(request.Band, _globalMinCorridorTrustScore);
        var effectiveMin = Math.Max(_globalMinCorridorTrustScore, bandMin);

        var qualifying = new List<(Guid CorridorId, double Score, double LatencyMs)>();

        foreach (var candidate in candidates)
        {
            var threshold = effectiveMin;
            if (_corridorOverrides.TryGetValue(candidate.CorridorId, out var corridorOverride))
            {
                if (corridorOverride.MinTrustScore.HasValue)
                {
                    threshold = Math.Max(effectiveMin, corridorOverride.MinTrustScore.Value);
                }
                if (corridorOverride.BandMinimums.TryGetValue(request.Band, out var overrideBandMin))
                {
                    threshold = Math.Max(threshold, overrideBandMin);
                }
            }

            if (candidate.Score >= threshold)
            {
                qualifying.Add(candidate);
            }
        }

        if (qualifying.Count == 0)
        {
            return new AlieRouteResult
            {
                RequestId = request.Id,
                Routed = false,
                DenialReason = "NO_CORRIDOR_MEETS_POLICY"
            };
        }

        var best = qualifying
            .OrderByDescending(c => c.Score)
            .ThenBy(c => c.LatencyMs)
            .First();

        return new AlieRouteResult
        {
            RequestId = request.Id,
            SelectedCorridorId = best.CorridorId,
            CorridorScore = best.Score,
            CorridorLatencyMs = best.LatencyMs,
            Routed = true
        };
    }
}
