using System.Text;

namespace Scripts.Core;

/// <summary>Generates drift analysis reports for all corridors.</summary>
public sealed class DriftReportGenerator
{
    public string GenerateReport(IReadOnlyList<DriftInput> driftData)
    {
        var sb = new StringBuilder();
        sb.AppendLine("# Drift Analysis Report");
        sb.AppendLine($"Generated: {DateTimeOffset.UtcNow:O}");
        sb.AppendLine();
        sb.AppendLine("| Corridor | Check Type | Drift | Severity |");
        sb.AppendLine("|----------|-----------|-------|----------|");
        foreach (var d in driftData.OrderByDescending(d => d.DriftValue))
        {
            sb.AppendLine($"| {d.CorridorId} | {d.CheckType} | {d.DriftValue:N2} | {d.Severity} |");
        }
        sb.AppendLine();
        sb.AppendLine($"**Total checks:** {driftData.Count}");
        sb.AppendLine($"**Critical:** {driftData.Count(d => d.Severity == "Critical")}");
        sb.AppendLine($"**Warning:** {driftData.Count(d => d.Severity == "Warning")}");
        sb.AppendLine($"**Healthy:** {driftData.Count(d => d.Severity == "Healthy")}");
        return sb.ToString();
    }
}

public sealed record DriftInput(string CorridorId, string CheckType, decimal DriftValue, string Severity);
