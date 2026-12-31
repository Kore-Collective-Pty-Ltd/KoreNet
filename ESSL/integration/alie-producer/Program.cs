using System.Globalization;
using System.Text.Json;
using ALIE.Module.Services;

// Offline driver: receives normalized hypothetical cases only. No service,
// telemetry, connection string, secret, rail, or integration call is possible.
try
{
    using var doc = JsonDocument.Parse(Console.In.ReadToEnd());
    var root = doc.RootElement;
    if (root.GetProperty("classification").GetString() != "SIMULATED")
        throw new InvalidDataException("simulation-only");
    var cases = root.GetProperty("cases").EnumerateArray().ToArray();
    if (cases.Length is < 1 or > 100)
        throw new InvalidDataException("case count");
    var controls = root.GetProperty("controls");
    var probabilities = new[] { 0.15m, 0.08m, 0.12m, 0.20m, 0.10m, 0.05m };
    var result = new Dictionary<string, object>();
    foreach (var role in new[] { "baseline", "candidate" })
    {
        var mitigation = Unit(controls.GetProperty(role).GetProperty("volatilityMitigation"));
        var rows = new List<object>();
        foreach (var item in cases)
        {
            var volatility = Unit(item.GetProperty("features").GetProperty("volatility"));
            // Explicit hypothetical control, not empirical calibration.
            var adjusted = volatility * (1m - mitigation);
            var scenarios = probabilities.Select(p => ScenarioRiskMath.Calculate(adjusted, p)).ToArray();
            rows.Add(new
            {
                caseId = item.GetProperty("caseId").GetString(),
                metrics = new Dictionary<string, string>
                {
                    ["probability-mean"] = Number(scenarios.Average(s => s.Probability)),
                    ["probability-peak"] = Number(scenarios.Max(s => s.Probability)),
                    ["impact-peak"] = Number(scenarios.Max(s => s.Impact) / 100m)
                }
            });
        }
        result.Add(role, rows);
    }
    Console.WriteLine(JsonSerializer.Serialize(result));
    return 0;
}
catch (Exception)
{
    Console.Error.WriteLine("invalid offline ALIE simulation input");
    return 1;
}

static decimal Unit(JsonElement element)
{
    if (!decimal.TryParse(element.GetString(), NumberStyles.AllowDecimalPoint,
        CultureInfo.InvariantCulture, out var result) || result is < 0m or > 1m)
        throw new InvalidDataException("expected unit interval");
    return result;
}

static string Number(decimal value) =>
    Math.Round(value, 8, MidpointRounding.ToEven).ToString("0.########", CultureInfo.InvariantCulture);
