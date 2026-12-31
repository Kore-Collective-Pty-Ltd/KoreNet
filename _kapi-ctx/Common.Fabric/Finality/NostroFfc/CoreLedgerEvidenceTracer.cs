using System.Net;
using System.Text.Json;
using System.Text.Json.Serialization;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Finality.NostroFfc;

public sealed record OracleAttestation(string Reference, string Verdict, string Source);

public sealed record UllOutcomeRecord(string Reference, string Status, string? DecisionHash);

/// <summary>Evidence document (<c>coreledger-trace-evidence.v1</c>) exported by CoreLedger / ops tooling.</summary>
public sealed record CoreLedgerTraceEvidence(
    string? Schema,
    FinalityTraceKey? Trace,
    FinalityRouteRules? RouteRules,
    CoreLedgerInstruction? Instruction,
    TransportDispatchEvidence? Dispatch,
    IReadOnlyList<InstitutionalReturnEvidence>? Returns,
    BookingAEvidence? BookingA,
    BookingBEvidence? BookingB,
    AvailabilityEvidence? Availability,
    DltCommitProof? Dlt,
    ReconciliationEvidence? Reconciliation,
    OracleAttestation? Oracle,
    UllOutcomeRecord? Ull)
{
    public const string SchemaVersion = "coreledger-trace-evidence.v1";
}

public enum TraceSourceState { Found, NotFound, Unavailable, NotConfigured }

public sealed record TraceSourceResult(string Source, TraceSourceState State, string? Detail, CoreLedgerTraceEvidence? Evidence);

/// <summary>A read-only evidence source. Implementations must never write.</summary>
public interface ICoreLedgerTraceSource
{
    string Name { get; }
    Task<TraceSourceResult> ReadAsync(string reference, CancellationToken ct = default);
}

internal static class TraceJson
{
    public static readonly JsonSerializerOptions Options = new(JsonSerializerDefaults.Web)
    {
        Converters = { new JsonStringEnumConverter() },
    };

    public static TraceSourceResult Parse(string source, string json)
    {
        try
        {
            var ev = JsonSerializer.Deserialize<CoreLedgerTraceEvidence>(json, Options);
            if (ev is null || ev.Schema != CoreLedgerTraceEvidence.SchemaVersion)
                return new(source, TraceSourceState.Unavailable, $"schema must be {CoreLedgerTraceEvidence.SchemaVersion}", null);
            return new(source, TraceSourceState.Found, null, ev);
        }
        catch (JsonException ex)
        {
            return new(source, TraceSourceState.Unavailable, "malformed evidence: " + ex.Message, null);
        }
    }

    public static bool IsSafeReference(string r) =>
        !string.IsNullOrWhiteSpace(r) && r.Length <= 128
        && r.All(c => char.IsLetterOrDigit(c) || c is '-' or '_' or '.') && !r.Contains("..");
}

/// <summary>Reads <c>{reference}.json</c> from an exported evidence directory.</summary>
public sealed class EvidenceDirectoryTraceSource(string? directory) : ICoreLedgerTraceSource
{
    public const string ConfigurationKey = "CoreLedgerTrace:EvidenceDirectory";
    public string Name => "evidence-directory";

    public async Task<TraceSourceResult> ReadAsync(string reference, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(directory))
            return new(Name, TraceSourceState.NotConfigured, ConfigurationKey + " is not set", null);
        if (!TraceJson.IsSafeReference(reference))
            return new(Name, TraceSourceState.Unavailable, "reference contains unsupported characters", null);
        var path = Path.Combine(directory, reference + ".json");
        if (!File.Exists(path)) return new(Name, TraceSourceState.NotFound, null, null);
        try
        {
            return TraceJson.Parse(Name, await File.ReadAllTextAsync(path, ct));
        }
        catch (IOException ex)
        {
            return new(Name, TraceSourceState.Unavailable, ex.Message, null);
        }
    }
}

/// <summary>HTTP GET of an operator-configured evidence URL template containing <c>{reference}</c>.</summary>
public sealed class HttpEvidenceTraceSource(HttpClient http, string? urlTemplate) : ICoreLedgerTraceSource
{
    public const string ConfigurationKey = "CoreLedgerTrace:EvidenceUrlTemplate";
    public string Name => "evidence-http";

    public async Task<TraceSourceResult> ReadAsync(string reference, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(urlTemplate) || !urlTemplate.Contains("{reference}", StringComparison.Ordinal))
            return new(Name, TraceSourceState.NotConfigured, ConfigurationKey + " is not set", null);
        if (!TraceJson.IsSafeReference(reference))
            return new(Name, TraceSourceState.Unavailable, "reference contains unsupported characters", null);
        try
        {
            using var resp = await http.GetAsync(urlTemplate.Replace("{reference}", Uri.EscapeDataString(reference)), ct);
            if (resp.StatusCode == HttpStatusCode.NotFound) return new(Name, TraceSourceState.NotFound, null, null);
            if (!resp.IsSuccessStatusCode)
                return new(Name, TraceSourceState.Unavailable, $"HTTP {(int)resp.StatusCode}", null);
            return TraceJson.Parse(Name, await resp.Content.ReadAsStringAsync(ct));
        }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException && !ct.IsCancellationRequested)
        {
            return new(Name, TraceSourceState.Unavailable, ex.Message, null);
        }
    }
}

public sealed record TraceDimension(bool Present, string? Source, string? Reference);

public sealed record PcfTraceView(TraceSourceState State, string? FinalityState, string? ConvergenceState, bool PolicyFinal, string? Detail);

public sealed record CoreLedgerTraceReport(
    string Reference,
    FinalityTraceKey? Trace,
    IReadOnlyList<TraceSourceResult> Sources,
    IReadOnlyDictionary<string, TraceDimension> Dimensions,
    PcfTraceView Pcf,
    LedgerFinalityDecision? Decision,
    string StrongestSupportedStatus,
    IReadOnlyList<string> Conflicts,
    IReadOnlyList<string> Missing,
    bool ReadOnly = true);

/// <summary>
/// Read-only CoreLedger / UETR evidence tracer (WI6). Collects DLT, TRN, RTN, Booking A,
/// Booking B, PCF, Oracle, ULL and finality-decision evidence and reports the strongest
/// <em>supported</em> status by evaluating <see cref="LedgerFinalityRules"/> — it never
/// publishes Sentinel cases or ULL records and never infers a stage it cannot evidence.
/// </summary>
public sealed class CoreLedgerEvidenceTracer(
    IEnumerable<ICoreLedgerTraceSource> sources,
    IPaymentFinalityVectorClient? pcf,
    ILogger<CoreLedgerEvidenceTracer> logger,
    TimeProvider? clock = null)
{
    public static readonly FinalityRouteRules StrictUnspecifiedRules = new("UNSPECIFIED-STRICT", "0", RequiresDltCommit: true);
    private readonly TimeProvider _clock = clock ?? TimeProvider.System;

    public static CoreLedgerEvidenceTracer FromConfiguration(
        IConfiguration config, HttpClient http, IPaymentFinalityVectorClient? pcf, ILogger<CoreLedgerEvidenceTracer> logger) =>
        new(new ICoreLedgerTraceSource[]
            {
                new EvidenceDirectoryTraceSource(config[EvidenceDirectoryTraceSource.ConfigurationKey]),
                new HttpEvidenceTraceSource(http, config[HttpEvidenceTraceSource.ConfigurationKey]),
            }, pcf, logger);

    public async Task<CoreLedgerTraceReport> TraceAsync(string reference, CancellationToken ct = default)
    {
        var results = new List<TraceSourceResult>();
        foreach (var s in sources)
        {
            TraceSourceResult r;
            try { r = await s.ReadAsync(reference, ct); }
            catch (Exception ex) when (ex is not OperationCanceledException)
            {
                r = new(s.Name, TraceSourceState.Unavailable, ex.Message, null);
            }
            results.Add(r);
        }

        var conflicts = new List<string>();
        var found = results.Where(r => r.State == TraceSourceState.Found && r.Evidence is not null).ToList();
        var dims = new Dictionary<string, TraceDimension>(StringComparer.Ordinal);

        T? Pick<T>(string dim, Func<CoreLedgerTraceEvidence, T?> sel, Func<T, string> refOf) where T : class
        {
            T? chosen = null; string? src = null;
            foreach (var f in found)
            {
                var v = sel(f.Evidence!);
                if (v is null) continue;
                if (chosen is null) { chosen = v; src = f.Source; }
                else if (JsonSerializer.Serialize(chosen, TraceJson.Options) != JsonSerializer.Serialize(v, TraceJson.Options))
                    conflicts.Add($"{dim}: {src} and {f.Source} disagree");
            }
            dims[dim] = new TraceDimension(chosen is not null, src, chosen is null ? null : refOf(chosen));
            return chosen;
        }

        var trace = Pick("trace", e => e.Trace, t => t.PaymentId);
        var rules = Pick("routeRules", e => e.RouteRules, r => $"{r.RuleId}@{r.RuleVersion}");
        var instruction = Pick("coreLedger", e => e.Instruction, i => i.InstructionId);
        var dispatch = Pick("trn", e => e.Dispatch, d => d.DispatchReference);
        var bookingA = Pick("bookingA", e => e.BookingA, a => a.BookingReference);
        var bookingB = Pick("bookingB", e => e.BookingB, b => b.BookingReference);
        var availability = Pick("availability", e => e.Availability, a => a.Reference);
        var dlt = Pick("dlt", e => e.Dlt, d => d.TxHash);
        var reconciliation = Pick("ledgerTruth", e => e.Reconciliation, r => r.ReconciliationId);
        var oracle = Pick("oracle", e => e.Oracle, o => o.Reference);
        var ull = Pick("ull", e => e.Ull, u => u.Reference);
        var returns = found.SelectMany(f => f.Evidence!.Returns ?? Array.Empty<InstitutionalReturnEvidence>()).Distinct().ToArray();
        dims["rtn"] = new TraceDimension(returns.Length > 0, returns.Length > 0 ? "merged" : null,
            returns.Length > 0 ? string.Join(",", returns.Select(r => r.BankReference)) : null);

        var pcfView = await ReadPcfAsync(trace?.Uetr ?? reference, ct);
        dims["pcf"] = new TraceDimension(pcfView.State == TraceSourceState.Found, "pcf", pcfView.FinalityState);

        var missing = new List<string>();
        LedgerFinalityDecision? decision = null;
        if (trace is null || !trace.IsValid)
        {
            missing.Add("trace key (payment ID with correlation ID or UETR)");
        }
        else
        {
            if (rules is null) missing.Add("route finality rules (strict defaults applied)");
            decision = LedgerFinalityRules.Evaluate(
                new NostroFfcEvidenceBundle(trace, instruction, dispatch, returns, bookingA, bookingB, availability, dlt, reconciliation),
                rules ?? StrictUnspecifiedRules, _clock.GetUtcNow());
            missing.AddRange(decision.Missing);
            conflicts.AddRange(decision.Contradictions);
        }
        dims["finalityDecision"] = new TraceDimension(decision is not null, LedgerFinalityRules.Decider, decision?.DecisionHash);

        var meshFinal = decision?.Decision == LedgerFinalityDecisionKind.FINAL;
        if (pcfView.PolicyFinal && !meshFinal)
            conflicts.Add("PCF reports FINAL but the nostro/FFC evidence chain does not prove finality");
        if (ull is not null && decision is not null
            && Enum.TryParse<OperatorFinalityStatus>(ull.Status, true, out var ullStatus)
            && ullStatus > decision.Status)
            conflicts.Add($"ULL records {ullStatus} but evidence only supports {decision.Status}");
        if (ull?.DecisionHash is { } h && decision is not null && h != decision.DecisionHash)
            conflicts.Add("ULL decision hash differs from the re-evaluated decision");

        var label = decision is null ? LedgerFinalityRules.Label(OperatorFinalityStatus.NoEvidence) : decision.OperatorLabel;
        logger.LogInformation("CoreLedger trace {Reference}: {Status} ({Conflicts} conflicts)", reference, label, conflicts.Count);
        return new CoreLedgerTraceReport(reference, trace, results, dims, pcfView, decision, label,
            conflicts.Distinct().ToArray(), missing.Distinct().ToArray());
    }

    private async Task<PcfTraceView> ReadPcfAsync(string id, CancellationToken ct)
    {
        if (pcf is null) return new(TraceSourceState.NotConfigured, null, null, false, "PCF client not registered");
        try
        {
            var lookup = await pcf.GetAsync(id, ct);
            if (lookup.Vector is null) return new(TraceSourceState.Unavailable, null, null, false, lookup.Unavailable);
            return new(TraceSourceState.Found, lookup.Vector.FinalityState, lookup.Vector.ConvergenceState,
                PaymentFinalityPolicy.IsFinal(lookup.Vector), lookup.Vector.VectorId);
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            return new(TraceSourceState.Unavailable, null, null, false, ex.Message);
        }
    }
}
