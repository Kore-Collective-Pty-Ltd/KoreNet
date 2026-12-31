namespace ALIE.Module.Services;

/// <summary>Pure arithmetic shared by ALIE's scenario service and offline evaluation.</summary>
public static class ScenarioRiskMath
{
    public static (decimal Probability, decimal Impact, string Outcome) Calculate(
        decimal volatility, decimal baseProbability)
    {
        var adjustedProbability = Math.Clamp(baseProbability + volatility * 0.1m, 0m, 1m);
        return (
            Math.Round(adjustedProbability, 4),
            Math.Round(adjustedProbability * 100m, 2),
            adjustedProbability > 0.3m ? "High risk - intervention recommended" :
            adjustedProbability > 0.15m ? "Moderate risk - monitoring enhanced" :
            "Low risk - normal operation");
    }
}
