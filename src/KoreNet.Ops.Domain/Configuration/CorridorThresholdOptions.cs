namespace KoreNet.Ops.Domain.Configuration;

public sealed class CorridorThresholdOptions
{
    public const string SectionName = "CorridorThresholds";

    public Dictionary<string, double> MinimumScores { get; set; } = new();

    public double GetMinimumScore(string corridorCode)
    {
        return MinimumScores.TryGetValue(corridorCode, out var score)
            ? score
            : 85.0;
    }
}
