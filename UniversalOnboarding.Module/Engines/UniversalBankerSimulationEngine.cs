using System.Security.Cryptography;
using System.Text;

namespace UniversalOnboarding.Module.Engines;

public sealed record BankerSimulationEvent(string Stage, string State, string EvidenceRef, BankerEvidenceLevel Confidence);
public sealed record BankerSimulationCandidate(string ScenarioId, string Environment, IReadOnlyList<BankerSimulationEvent> Events);
public sealed record BankerSimulationInstructor(BankerSimulationCandidate Candidate, IReadOnlyList<string> InjectedFaults);

public sealed class UniversalBankerSimulationEngine
{
    public static readonly IReadOnlyList<string> Faults =
    [
        "duplicate-payment", "missing-pacs002", "liquidity-shortage", "bank-api-timeout", "stale-agent",
        "bank-node-failure", "beneficiary-absent", "nostro-discrepancy", "ledger-mismatch", "suspense-posting",
        "sanctions-hold", "certificate-expiry", "credential-failure", "event-backlog", "dead-letter-queue", "duplicate-retry"
    ];

    private static readonly IReadOnlyDictionary<string, (string Stage, string State)> Effects =
        new Dictionary<string, (string, string)>(StringComparer.Ordinal)
        {
            ["duplicate-payment"] = ("Payment Generation", "DuplicateRejected"),
            ["missing-pacs002"] = ("Confirmation", "UNKNOWN"),
            ["liquidity-shortage"] = ("Liquidity Reservation", "Insufficient"),
            ["bank-api-timeout"] = ("Core Banking", "Timeout"),
            ["stale-agent"] = ("Agent Node", "Stale"),
            ["bank-node-failure"] = ("Bank Node", "Unavailable"),
            ["beneficiary-absent"] = ("Beneficiary Posting", "UNKNOWN"),
            ["nostro-discrepancy"] = ("Nostro", "UnmatchedMovement"),
            ["ledger-mismatch"] = ("Ledger Posting", "Divergent"),
            ["suspense-posting"] = ("Destination Ledger", "Suspense"),
            ["sanctions-hold"] = ("Compliance", "Held"),
            ["certificate-expiry"] = ("Edge", "CertificateExpired"),
            ["credential-failure"] = ("Authorization", "CredentialRejected"),
            ["event-backlog"] = ("Event Fabric", "Backlog"),
            ["dead-letter-queue"] = ("Event Fabric", "DeadLettered"),
            ["duplicate-retry"] = ("Retry", "QueuedDuplicateRisk")
        };

    public BankerSimulationInstructor Chaos(int seed, int faultCount)
    {
        if (faultCount < 1 || faultCount > Faults.Count) throw new ArgumentOutOfRangeException(nameof(faultCount));
        var random = new Random(seed);
        var faults = Faults.OrderBy(_ => random.Next()).Take(faultCount).ToArray();
        return Create($"SIM-CHAOS-{seed}-{faultCount}", faults);
    }

    public BankerSimulationInstructor Capstone() => Create("SIM-KCUB-CAPSTONE",
        ["missing-pacs002", "stale-agent", "suspense-posting", "nostro-discrepancy", "duplicate-retry", "beneficiary-absent"]);

    private static BankerSimulationInstructor Create(string scenarioId, IReadOnlyList<string> faults)
    {
        var events = new List<BankerSimulationEvent>
        {
            Event(scenarioId, "Instruction", "Accepted", BankerEvidenceLevel.Supporting),
            Event(scenarioId, "Treasury", "LiquidityAvailable", BankerEvidenceLevel.Strong),
            Event(scenarioId, "Source Ledger", "Debited", BankerEvidenceLevel.Authoritative),
            Event(scenarioId, "Universal Settlement", "Completed", BankerEvidenceLevel.Authoritative)
        };
        foreach (var fault in faults)
        {
            var effect = Effects[fault];
            events.Add(Event(scenarioId, effect.Stage, effect.State,
                effect.State == "UNKNOWN" ? BankerEvidenceLevel.Unknown : BankerEvidenceLevel.Strong));
        }
        return new BankerSimulationInstructor(new BankerSimulationCandidate(scenarioId, "Simulation", events), faults);
    }

    private static BankerSimulationEvent Event(string scenarioId, string stage, string state, BankerEvidenceLevel confidence)
    {
        var hash = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes($"{scenarioId}:{stage}:{state}")));
        return new BankerSimulationEvent(stage, state, $"simulation://{scenarioId}/{hash}", confidence);
    }
}