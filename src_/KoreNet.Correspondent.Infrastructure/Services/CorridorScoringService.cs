namespace KoreNet.Correspondent.Infrastructure.Services;

using KoreNet.Correspondent.Domain.Models;

public static class CorridorScoringService
{
    private const double WeightSla = 0.40;
    private const double WeightRejection = 0.25;
    private const double WeightLatency = 0.20;
    private const double WeightRegulatory = 0.15;

    public static CorridorScoreResult Score(CorridorScoreInputs inputs)
    {
        var sla = Clamp(inputs.SlaPerformance, 0, 100);
        var rejection = Clamp(inputs.RejectionRate, 0, 100);
        var regVol = Clamp(inputs.RegulatoryVolatility, 0, 100);

        var slaComponent = sla * WeightSla;
        var rejectionComponent = (100.0 - rejection) * WeightRejection;
        var latencyIndex = 100.0 - Clamp(Math.Round(inputs.LatencyMs / 20.0), 0, 100);
        var latencyComponent = latencyIndex * WeightLatency;
        var regulatoryComponent = (100.0 - regVol) * WeightRegulatory;

        var total = Clamp(slaComponent + rejectionComponent + latencyComponent + regulatoryComponent, 0, 100);

        return new CorridorScoreResult
        {
            CorridorId = inputs.CorridorId,
            SlaComponent = slaComponent,
            RejectionComponent = rejectionComponent,
            LatencyComponent = latencyComponent,
            RegulatoryComponent = regulatoryComponent,
            TotalScore = total,
            LatencyMs = inputs.LatencyMs
        };
    }

    private static double Clamp(double value, double min, double max)
    {
        if (double.IsNaN(value)) return min;
        if (value < min) return min;
        if (value > max) return max;
        return value;
    }
}
