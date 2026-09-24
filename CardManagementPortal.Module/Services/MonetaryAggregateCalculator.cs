using System.Globalization;
using System.Security.Cryptography;
using System.Text;

namespace CardManagementPortal.Module.Services;

public static class MonetaryAggregateCalculator
{
    public static readonly IReadOnlyDictionary<string, IReadOnlyList<string>> LayerComponents =
        new Dictionary<string, IReadOnlyList<string>>(StringComparer.Ordinal)
        {
            ["M0"] = ["physical-currency", "central-bank-reserves"],
            ["M1"] = ["demand-deposits", "transferable-deposits"],
            ["M2"] = ["savings-deposits", "small-time-deposits", "retail-money-market-funds"],
            ["M3"] = ["institutional-money-market-funds", "large-time-deposits", "repurchase-agreements"],
            ["M4"] = ["commercial-paper", "treasury-bills", "negotiable-instruments", "eligible-bonds"],
        };

    private static readonly string[] LayerOrder = ["M0", "M1", "M2", "M3", "M4"];
    private static readonly HashSet<string> RequiredComponents = LayerComponents
        .SelectMany(layer => layer.Value)
        .ToHashSet(StringComparer.Ordinal);

    public static MonetaryAggregateResult Calculate(
        MonetaryAggregateRequest request,
        DateTime utcNow,
        TimeSpan? maximumObservationAge = null)
    {
        ArgumentNullException.ThrowIfNull(request);
        var currency = request.Currency.Trim().ToUpperInvariant();
        if (currency.Length != 3 || currency.Any(character => !char.IsAsciiLetter(character)))
        {
            throw new ArgumentException("Currency must be a three-letter ISO code.", nameof(request));
        }

        var asOfUtc = NormalizeUtc(request.AsOfUtc);
        var nowUtc = NormalizeUtc(utcNow);
        if (asOfUtc > nowUtc.AddMinutes(5))
        {
            throw new ArgumentException("Aggregate timestamp cannot be in the future.", nameof(request));
        }

        var observations = request.Observations ?? [];
        var duplicate = observations
            .GroupBy(observation => observation.ComponentId, StringComparer.Ordinal)
            .FirstOrDefault(group => group.Count() > 1);
        if (duplicate is not null)
        {
            throw new ArgumentException($"Duplicate component: {duplicate.Key}.", nameof(request));
        }

        var byComponent = observations.ToDictionary(
            observation => observation.ComponentId,
            StringComparer.Ordinal);
        var missing = RequiredComponents
            .Where(component => !byComponent.ContainsKey(component))
            .OrderBy(component => component, StringComparer.Ordinal)
            .ToArray();
        if (missing.Length > 0)
        {
            throw new ArgumentException(
                $"Missing required components: {string.Join(", ", missing)}.",
                nameof(request));
        }

        var unknown = byComponent.Keys
            .Where(component => !RequiredComponents.Contains(component))
            .OrderBy(component => component, StringComparer.Ordinal)
            .ToArray();
        if (unknown.Length > 0)
        {
            throw new ArgumentException(
                $"Unknown components: {string.Join(", ", unknown)}.",
                nameof(request));
        }

        var maxAge = maximumObservationAge ?? TimeSpan.FromHours(24);
        foreach (var observation in observations)
        {
            if (!string.Equals(observation.Currency.Trim(), currency, StringComparison.OrdinalIgnoreCase))
            {
                throw new ArgumentException(
                    $"Component {observation.ComponentId} currency does not match {currency}.",
                    nameof(request));
            }
            if (observation.Amount < 0)
            {
                throw new ArgumentException(
                    $"Component {observation.ComponentId} cannot be negative.",
                    nameof(request));
            }
            if (string.IsNullOrWhiteSpace(observation.SourceId))
            {
                throw new ArgumentException(
                    $"Component {observation.ComponentId} requires source lineage.",
                    nameof(request));
            }

            var observedAtUtc = NormalizeUtc(observation.ObservedAtUtc);
            if (observedAtUtc > asOfUtc.AddMinutes(5) || asOfUtc - observedAtUtc > maxAge)
            {
                throw new ArgumentException(
                    $"Component {observation.ComponentId} is outside the observation window.",
                    nameof(request));
            }
        }

        var aggregates = new List<MonetaryAggregateValue>(LayerOrder.Length);
        var cumulativeComponents = new List<string>();
        decimal cumulativeAmount = 0;
        foreach (var layer in LayerOrder)
        {
            foreach (var component in LayerComponents[layer])
            {
                cumulativeComponents.Add(component);
                cumulativeAmount += byComponent[component].Amount;
            }

            aggregates.Add(new MonetaryAggregateValue(
                layer,
                cumulativeAmount,
                cumulativeComponents.ToArray(),
                cumulativeComponents
                    .Select(component => byComponent[component].SourceId.Trim())
                    .Distinct(StringComparer.Ordinal)
                    .OrderBy(source => source, StringComparer.Ordinal)
                    .ToArray()));
        }

        return new MonetaryAggregateResult(
            currency,
            asOfUtc,
            ComputeLineageHash(currency, asOfUtc, observations),
            aggregates,
            false,
            false);
    }

    private static DateTime NormalizeUtc(DateTime value) => value.Kind switch
    {
        DateTimeKind.Utc => value,
        DateTimeKind.Local => value.ToUniversalTime(),
        _ => DateTime.SpecifyKind(value, DateTimeKind.Utc),
    };

    private static string ComputeLineageHash(
        string currency,
        DateTime asOfUtc,
        IEnumerable<MonetaryComponentObservation> observations)
    {
        var canonical = string.Join(
            "|",
            new[] { currency, asOfUtc.ToString("O", CultureInfo.InvariantCulture) }
                .Concat(observations
                    .OrderBy(observation => observation.ComponentId, StringComparer.Ordinal)
                    .Select(observation => string.Join(
                        ":",
                        observation.ComponentId,
                        observation.Amount.ToString("G29", CultureInfo.InvariantCulture),
                        observation.Currency.Trim().ToUpperInvariant(),
                        observation.SourceId.Trim(),
                        NormalizeUtc(observation.ObservedAtUtc).ToString("O", CultureInfo.InvariantCulture)))));
        return Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes(canonical)));
    }
}

public sealed record MonetaryAggregateRequest(
    string Currency,
    DateTime AsOfUtc,
    IReadOnlyCollection<MonetaryComponentObservation> Observations);

public sealed record MonetaryComponentObservation(
    string ComponentId,
    decimal Amount,
    string Currency,
    string SourceId,
    DateTime ObservedAtUtc);

public sealed record MonetaryAggregateValue(
    string Code,
    decimal Amount,
    IReadOnlyList<string> ComponentIds,
    IReadOnlyList<string> SourceIds);

public sealed record MonetaryAggregateResult(
    string Currency,
    DateTime AsOfUtc,
    string LineageHash,
    IReadOnlyList<MonetaryAggregateValue> Aggregates,
    bool FinancialMutationEnabled,
    bool AutonomousMintingEnabled);
