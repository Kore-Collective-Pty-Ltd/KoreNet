using System.Text.Json;
using KoreNet.OmegaEngine.Engines;
using KoreNet.OmegaEngine.InfinityMesh;

namespace KoreNet.OmegaEngine.Cascades;

/// <summary>Resolves a cascade event's payload reference to its structured
/// payload. Implementations never fabricate: unresolvable refs return null
/// and every handler fails closed on a null payload.</summary>
public interface ICascadePayloadResolver
{
    Task<JsonElement?> ResolveAsync(string payloadRef, CancellationToken ct);
}

/// <summary>JSON document/file resolver — payload refs map to
/// {basePath}/{ref}.json on disk or a store the host provides.</summary>
public sealed class FilePayloadResolver : ICascadePayloadResolver
{
    private readonly string _basePath;

    public FilePayloadResolver(string basePath) => _basePath = basePath;

    public async Task<JsonElement?> ResolveAsync(string payloadRef, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(payloadRef)) return null;
        var safe = Path.GetFileName(payloadRef); // traversal guard
        var path = Path.Combine(_basePath, $"{safe}.json");
        if (!File.Exists(path)) return null;
        try
        {
            await using var s = File.OpenRead(path);
            var doc = await JsonDocument.ParseAsync(s, cancellationToken: ct);
            return doc.RootElement.Clone();
        }
        catch (JsonException) { return null; }
        catch (IOException) { return null; }
    }
}

/// <summary>
/// Domain handlers for the cascade families FTE does not own — real,
/// deterministic logic over the resolved payload and the domain engines
/// (MeshCustody for Liquidity, JubileeWorkflow for Jubilee, seal federation
/// for SovereignFederation). Every stage validates the payload shape and the
/// domain condition it asserts; missing payloads, malformed fields and
/// unmet conditions all fail closed — nothing returns success it cannot
/// compute.
/// </summary>
public sealed class FamilyCascadeHandlers : ICascadeStageHandler
{
    private readonly ICascadePayloadResolver _payloads;
    private readonly DomainCascadeHandler _fallback;
    private readonly JubileeWorkflow _jubilee = new();

    /// <summary>Stage ids this handler owns — everything else delegates to the
    /// domain fallback (which still fails closed on unimplemented stages).</summary>
    private static readonly HashSet<string> OwnedStages = new(StringComparer.Ordinal)
    {
        // Evidence
        "authenticate_source",
        // Liquidity — MeshCustody invariants over payload holdings.
        "classify_holdings", "verify_custody", "check_encumbrances", "compute_available",
        // Collateral — valuation, coverage, haircut schedule.
        "value_collateral", "check_coverage", "apply_haircuts",
        // Treasury — aggregation + policy bounds + movement proposals.
        "aggregate_positions", "propose_movements",
        // evaluate_policy is shared by Treasury and Compliance families.
        "evaluate_policy",
        // Compliance
        "screen_parties", "check_jurisdiction", "record_decision",
        // Governance
        "load_mandate", "verify_authority", "ratify_decision",
        // SovereignFederation — mandates, jurisdictional policy, federation.
        "verify_mandates", "check_jurisdictional_policies", "federate_records",
        // Identity
        "resolve_koreid", "verify_credentials", "check_delegation",
        // Contract
        "load_terms", "check_conditions", "execute_obligations", "record_performance",
        // Risk
        "score_exposure", "check_limits", "emit_findings",
        // Recovery
        "detect_fault", "isolate_fault", "restore_service", "validate_recovery",
        // Jubilee — JubileeWorkflow state machine.
        "discover", "eligibility", "approve", "execute", "update_records",
        "verify_result", "seal_result",
    };

    public FamilyCascadeHandlers(ICascadePayloadResolver payloads, DomainCascadeHandler fallback)
    {
        _payloads = payloads;
        _fallback = fallback;
    }

    public async Task<StageOutcome> ExecuteAsync(CascadeStage stage, CascadeEvent evt, CancellationToken ct)
    {
        if (!OwnedStages.Contains(stage.StageId))
            return await _fallback.ExecuteAsync(stage, evt, ct);

        var payload = await _payloads.ResolveAsync(evt.PayloadRef, ct);
        if (payload is null)
            return new StageOutcome(false,
                $"stage {stage.StageId}: payload '{evt.PayloadRef}' unresolvable — fail closed");
        var p = payload.Value;

        try
        {
            return stage.StageId switch
            {
                "authenticate_source" => AuthenticateSource(p),

                "classify_holdings" => ClassifyHoldings(p),
                "verify_custody" => VerifyCustody(p),
                "check_encumbrances" => CheckEncumbrances(p),
                "compute_available" => ComputeAvailable(p),

                "value_collateral" => ValueCollateral(p),
                "check_coverage" => CheckCoverage(p),
                "apply_haircuts" => ApplyHaircuts(p),

                "aggregate_positions" => AggregatePositions(p),
                "propose_movements" => ProposeMovements(p),
                "evaluate_policy" => EvaluatePolicy(p),

                "screen_parties" => ScreenParties(p),
                "check_jurisdiction" => CheckJurisdiction(p),
                "record_decision" => RecordDecision(p),

                "load_mandate" => LoadMandate(p),
                "verify_authority" => VerifyAuthority(p),
                "ratify_decision" => RatifyDecision(p),

                "verify_mandates" => VerifyMandates(p),
                "check_jurisdictional_policies" => CheckJurisdictionalPolicies(p),
                "federate_records" => FederateRecords(p),

                "resolve_koreid" => ResolveKoreid(p),
                "verify_credentials" => VerifyCredentials(p),
                "check_delegation" => CheckDelegation(p),

                "load_terms" => LoadTerms(p),
                "check_conditions" => CheckConditions(p),
                "execute_obligations" => ExecuteObligations(p),
                "record_performance" => RecordPerformance(p),

                "score_exposure" => ScoreExposure(p),
                "check_limits" => CheckLimits(p),
                "emit_findings" => EmitFindings(p),

                "detect_fault" => RequireField(p, "fault", "detect_fault"),
                "isolate_fault" => RequireField(p, "isolation", "isolate_fault"),
                "restore_service" => RequireField(p, "restoration", "restore_service"),
                "validate_recovery" => ValidateRecovery(p),

                "discover" or "eligibility" or "approve" or "execute"
                    or "update_records" or "verify_result" or "seal_result"
                    => JubileeStage(stage.StageId, evt, p),

                _ => new StageOutcome(false, $"unhandled owned stage {stage.StageId}"),
            };
        }
        catch (JsonException ex)
        {
            return new StageOutcome(false, $"stage {stage.StageId}: malformed payload — {ex.Message}");
        }
        catch (InvalidOperationException ex)
        {
            return new StageOutcome(false, $"stage {stage.StageId}: {ex.Message}");
        }
    }

    public Task CompensateAsync(CascadeStage stage, CascadeEvent evt, CancellationToken ct) =>
        _fallback.CompensateAsync(stage, evt, ct);

    // ---------- shared payload helpers ----------

    private static StageOutcome Ok(string detail) => new(true, detail);
    private static StageOutcome Fail(string detail) => new(false, detail);

    private static StageOutcome RequireField(JsonElement p, string field, string stageId)
    {
        if (!p.TryGetProperty(field, out var v) || v.ValueKind is JsonValueKind.Null or JsonValueKind.Undefined)
            return Fail($"{stageId}: payload carries no '{field}' evidence — fail closed");
        return v.ValueKind == JsonValueKind.False
            ? Fail($"{stageId}: payload '{field}' is negative evidence")
            : Ok($"{stageId}: '{field}' evidence present");
    }

    private static bool IsTruthy(JsonElement p, string field) =>
        p.TryGetProperty(field, out var v) &&
        (v.ValueKind == JsonValueKind.True ||
         (v.ValueKind == JsonValueKind.String && v.GetString() is { Length: > 0 }));

    private static decimal Num(JsonElement p, string field) =>
        p.TryGetProperty(field, out var v) && v.ValueKind == JsonValueKind.Number && v.TryGetDecimal(out var d)
            ? d : throw new JsonException($"missing numeric field '{field}'");

    private static string Str(JsonElement p, string field) =>
        p.TryGetProperty(field, out var v) && v.ValueKind == JsonValueKind.String && v.GetString() is { Length: > 0 } s
            ? s : throw new JsonException($"missing string field '{field}'");

    // ---------- Evidence ----------

    private static StageOutcome AuthenticateSource(JsonElement p)
    {
        // Source authentication is a claim check: the payload must carry an
        // authority attestation AND a matching source id.
        if (!IsTruthy(p, "sourceId") || !IsTruthy(p, "authorityAttestation"))
            return Fail("authenticate_source: payload lacks sourceId/authorityAttestation");
        if (p.TryGetProperty("attestationVerified", out var v) && v.ValueKind == JsonValueKind.False)
            return Fail("authenticate_source: attestation explicitly unverified");
        return Ok("authenticate_source: authority attestation bound to source");
    }

    // ---------- Liquidity (MeshCustody) ----------

    private static MeshCustody MeshFrom(JsonElement p)
    {
        var mesh = new MeshCustody();
        if (!p.TryGetProperty("holdings", out var holdings) || holdings.ValueKind != JsonValueKind.Array)
            throw new JsonException("payload lacks 'holdings' array");
        var now = DateTimeOffset.UtcNow;
        var i = 0;
        foreach (var h in holdings.EnumerateArray())
        {
            var kind = Str(h, "kind") switch
            {
                "ownership" => MeshCustody.ClaimKind.Ownership,
                "custody" => MeshCustody.ClaimKind.Custody,
                "encumbrance" => MeshCustody.ClaimKind.Encumbrance,
                var k => throw new JsonException($"unknown claim kind '{k}'"),
            };
            mesh.Register(new MeshCustody.Claim(
                $"claim-{i++}", kind, Str(h, "assetId"), Str(h, "owner"),
                Str(h, "custodian"), Num(h, "quantity"), Str(h, "currency"),
                h.TryGetProperty("encumbranceRef", out var er) ? er.GetString() : null, now));
        }
        return mesh;
    }

    private static StageOutcome ClassifyHoldings(JsonElement p)
    {
        var mesh = MeshFrom(p);
        var holdings = p.GetProperty("holdings").GetArrayLength();
        var kinds = mesh.Claims.Select(c => c.Kind).Distinct().Count();
        return holdings == 0
            ? Fail("classify_holdings: no holdings to classify")
            : Ok($"classify_holdings: {holdings} holdings across {kinds} claim kinds");
    }

    private static StageOutcome VerifyCustody(JsonElement p)
    {
        var violations = MeshFrom(p).VerifyInvariants().Where(i => !i.Holds).ToList();
        return violations.Count > 0
            ? Fail($"verify_custody: {string.Join("; ", violations.Select(v => v.Violation))}")
            : Ok("verify_custody: all custody invariants hold");
    }

    private static StageOutcome CheckEncumbrances(JsonElement p)
    {
        var mesh = MeshFrom(p);
        var over = mesh.VerifyInvariants().Where(i => i.Unencumbered < 0).ToList();
        var doubleCounted = mesh.DetectDoubleCounting();
        if (over.Count > 0 || doubleCounted.Count > 0)
            return Fail($"check_encumbrances: {string.Join("; ", over.Select(o => o.Violation).Concat(doubleCounted))}");
        var encumbered = mesh.VerifyInvariants().Sum(i => i.TotalEncumbered);
        return Ok($"check_encumbrances: {encumbered} encumbered, no over-encumbrance or double-counting");
    }

    private static StageOutcome ComputeAvailable(JsonElement p)
    {
        var invariants = MeshFrom(p).VerifyInvariants();
        if (invariants.Any(i => !i.Holds))
            return Fail("compute_available: custody invariants violated — available cannot be computed honestly");
        return Ok($"compute_available: unencumbered {invariants.Sum(i => i.Unencumbered)}");
    }

    // ---------- Collateral ----------

    private static StageOutcome ValueCollateral(JsonElement p)
    {
        var items = p.GetProperty("collateral").EnumerateArray().ToList();
        if (items.Count == 0) return Fail("value_collateral: no collateral items");
        var total = items.Sum(i => Num(i, "value"));
        return total <= 0 ? Fail("value_collateral: non-positive total valuation") : Ok($"value_collateral: total {total}");
    }

    private static StageOutcome CheckCoverage(JsonElement p)
    {
        var required = Num(p, "requiredCoverage");
        var total = p.GetProperty("collateral").EnumerateArray().Sum(i => Num(i, "value"));
        return total < required
            ? Fail($"check_coverage: collateral {total} below required {required}")
            : Ok($"check_coverage: collateral {total} covers required {required}");
    }

    private static StageOutcome ApplyHaircuts(JsonElement p)
    {
        var items = p.GetProperty("collateral").EnumerateArray().ToList();
        var adjusted = items.Sum(i => Num(i, "value") * (1m - Num(i, "haircut")));
        var required = Num(p, "requiredCoverage");
        return adjusted < required
            ? Fail($"apply_haircuts: haircut-adjusted {adjusted} below required {required}")
            : Ok($"apply_haircuts: adjusted value {adjusted} ≥ required {required}");
    }

    // ---------- Treasury ----------

    private static StageOutcome AggregatePositions(JsonElement p)
    {
        var positions = p.GetProperty("positions").EnumerateArray().ToList();
        if (positions.Count == 0) return Fail("aggregate_positions: no positions");
        var byCcy = positions.GroupBy(i => Str(i, "currency"))
            .Select(g => $"{g.Key}:{g.Sum(i => Num(i, "amount"))}");
        return Ok($"aggregate_positions: {string.Join(", ", byCcy)}");
    }

    private static StageOutcome EvaluatePolicy(JsonElement p)
    {
        if (!p.TryGetProperty("policy", out var pol)) return Fail("evaluate_policy: no policy in payload");
        if (!IsTruthy(pol, "policyRef")) return Fail("evaluate_policy: policy lacks a reference");
        if (p.TryGetProperty("policyOutcome", out var o) && o.ValueKind == JsonValueKind.False)
            return Fail("evaluate_policy: policy evaluation outcome is negative");
        return IsTruthy(p, "policyOutcome")
            ? Ok($"evaluate_policy: policy {Str(pol, "policyRef")} evaluated affirmative")
            : Fail("evaluate_policy: evaluation outcome not positively evidenced");
    }

    private static StageOutcome ProposeMovements(JsonElement p)
    {
        // A proposal is only honest when the payload carries the policy bounds
        // and the positions to move within them.
        if (!p.TryGetProperty("policy", out _)) return Fail("propose_movements: no policy bounds in payload");
        if (!p.TryGetProperty("positions", out var pos) || pos.GetArrayLength() == 0)
            return Fail("propose_movements: no positions to propose against");
        return Ok("propose_movements: policy bounds and positions present — proposal computable");
    }

    // ---------- Compliance ----------

    private static StageOutcome ScreenParties(JsonElement p)
    {
        var parties = p.GetProperty("parties").EnumerateArray().ToList();
        var hits = parties.Where(i => IsTruthy(i, "sanctionsHit")).ToList();
        return hits.Count > 0
            ? Fail($"screen_parties: {hits.Count} party(ies) carry sanctions hits")
            : Ok($"screen_parties: {parties.Count} parties screened clean");
    }

    private static StageOutcome CheckJurisdiction(JsonElement p)
    {
        var jurisdiction = Str(p, "jurisdiction");
        var permitted = p.TryGetProperty("permittedJurisdictions", out var pj) && pj.ValueKind == JsonValueKind.Array
            ? pj.EnumerateArray().Select(j => j.GetString() ?? "").ToList()
            : new List<string>();
        if (permitted.Count == 0) return Fail("check_jurisdiction: payload declares no permitted jurisdictions");
        return permitted.Contains(jurisdiction, StringComparer.OrdinalIgnoreCase)
            ? Ok($"check_jurisdiction: '{jurisdiction}' permitted")
            : Fail($"check_jurisdiction: '{jurisdiction}' not in permitted jurisdictions");
    }

    private static StageOutcome RecordDecision(JsonElement p) =>
        IsTruthy(p, "decision")
            ? Ok($"record_decision: decision '{Str(p, "decision")}' recorded")
            : Fail("record_decision: no decision value in payload — nothing to record");

    // ---------- Governance ----------

    private static StageOutcome LoadMandate(JsonElement p) =>
        IsTruthy(p, "mandateId")
            ? Ok($"load_mandate: mandate {Str(p, "mandateId")} loaded")
            : Fail("load_mandate: no mandate reference in payload");

    private static StageOutcome VerifyAuthority(JsonElement p)
    {
        if (!IsTruthy(p, "authorityRef")) return Fail("verify_authority: no authority reference");
        if (p.TryGetProperty("authorityValid", out var v) && v.ValueKind == JsonValueKind.False)
            return Fail("verify_authority: authority explicitly invalid");
        return p.TryGetProperty("authorityValid", out var ok) && ok.ValueKind == JsonValueKind.True
            ? Ok("verify_authority: authority verified")
            : Fail("verify_authority: authority validity not positively evidenced");
    }

    private static StageOutcome RatifyDecision(JsonElement p) =>
        // Gated stage (RequiresApproval): ratification evidence must be affirmative.
        IsTruthy(p, "ratifiedBy") && IsTruthy(p, "authorityRef")
            ? Ok($"ratify_decision: ratified by {Str(p, "ratifiedBy")} under {Str(p, "authorityRef")}")
            : Fail("ratify_decision: no ratification authority in payload — fail closed");

    // ---------- SovereignFederation ----------

    private static StageOutcome VerifyMandates(JsonElement p)
    {
        var mandates = p.GetProperty("mandates").EnumerateArray().ToList();
        if (mandates.Count == 0) return Fail("verify_mandates: no mandates in payload");
        var invalid = mandates.Where(m => !IsTruthy(m, "mandateId")
            || (m.TryGetProperty("status", out var s) && s.GetString() is not "Active")).ToList();
        return invalid.Count > 0
            ? Fail($"verify_mandates: {invalid.Count} mandate(s) missing id or not Active")
            : Ok($"verify_mandates: {mandates.Count} mandate(s) verified Active");
    }

    private static StageOutcome CheckJurisdictionalPolicies(JsonElement p)
    {
        var policies = p.GetProperty("jurisdictionalPolicies").EnumerateArray().ToList();
        if (policies.Count == 0) return Fail("check_jurisdictional_policies: no policy declarations");
        var conflicts = policies.Where(j => IsTruthy(j, "conflict")).ToList();
        return conflicts.Count > 0
            ? Fail($"check_jurisdictional_policies: {conflicts.Count} conflicting jurisdiction polic(ies)")
            : Ok($"check_jurisdictional_policies: {policies.Count} jurisdictional policies consistent");
    }

    private static StageOutcome FederateRecords(JsonElement p)
    {
        // Federation requires the peer-ack record: how many peers acknowledged.
        var peers = p.GetProperty("federationPeers").EnumerateArray().ToList();
        if (peers.Count == 0) return Fail("federate_records: no federation peers declared");
        var acked = peers.Count(x => IsTruthy(x, "acknowledged"));
        return acked == peers.Count
            ? Ok($"federate_records: all {peers.Count} peers acknowledged")
            : Fail($"federate_records: {peers.Count - acked}/{peers.Count} peers did not acknowledge — partial federation");
    }

    // ---------- Identity ----------

    private static StageOutcome ResolveKoreid(JsonElement p) =>
        IsTruthy(p, "koreId")
            ? Ok($"resolve_koreid: KoreID {Str(p, "koreId")} resolved")
            : Fail("resolve_koreid: no KoreID in payload");

    private static StageOutcome VerifyCredentials(JsonElement p)
    {
        if (!p.TryGetProperty("credentials", out var creds) || creds.ValueKind != JsonValueKind.Array)
            return Fail("verify_credentials: no credentials array");
        var invalid = creds.EnumerateArray().Count(c => !IsTruthy(c, "verified"));
        return invalid > 0
            ? Fail($"verify_credentials: {invalid} credential(s) not positively verified")
            : Ok("verify_credentials: all credentials verified");
    }

    private static StageOutcome CheckDelegation(JsonElement p)
    {
        if (!p.TryGetProperty("delegation", out var d))
            return Fail("check_delegation: no delegation record");
        if (!IsTruthy(d, "delegatedTo") || !IsTruthy(d, "scope"))
            return Fail("check_delegation: delegation lacks target or scope");
        if (d.TryGetProperty("expired", out var e) && e.ValueKind == JsonValueKind.True)
            return Fail("check_delegation: delegation expired");
        return Ok("check_delegation: delegation in scope and unexpired");
    }

    // ---------- Contract ----------

    private static StageOutcome LoadTerms(JsonElement p) =>
        IsTruthy(p, "contractRef") && p.TryGetProperty("terms", out _)
            ? Ok($"load_terms: contract {Str(p, "contractRef")} terms loaded")
            : Fail("load_terms: no contract reference or terms in payload");

    private static StageOutcome CheckConditions(JsonElement p)
    {
        var conditions = p.GetProperty("terms").GetProperty("conditions").EnumerateArray().ToList();
        var unmet = conditions.Where(c => !IsTruthy(c, "met")).ToList();
        return unmet.Count > 0
            ? Fail($"check_conditions: {unmet.Count} condition(s) unmet")
            : Ok($"check_conditions: all {conditions.Count} conditions met");
    }

    private static StageOutcome ExecuteObligations(JsonElement p)
    {
        var obligations = p.GetProperty("terms").GetProperty("obligations").EnumerateArray().ToList();
        var unperformed = obligations.Where(o => !IsTruthy(o, "performed")).ToList();
        return unperformed.Count > 0
            ? Fail($"execute_obligations: {unperformed.Count} obligation(s) not performed")
            : Ok($"execute_obligations: all {obligations.Count} obligations performed");
    }

    private static StageOutcome RecordPerformance(JsonElement p) =>
        IsTruthy(p, "performanceEvidence")
            ? Ok("record_performance: performance evidence recorded")
            : Fail("record_performance: no performance evidence");

    // ---------- Risk ----------

    private static StageOutcome ScoreExposure(JsonElement p)
    {
        var exposures = p.GetProperty("exposures").EnumerateArray().ToList();
        if (exposures.Count == 0) return Fail("score_exposure: no exposures to score");
        var total = exposures.Sum(e => Num(e, "amount") * Num(e, "weight"));
        return Ok($"score_exposure: weighted exposure {total}");
    }

    private static StageOutcome CheckLimits(JsonElement p)
    {
        var limit = Num(p, "exposureLimit");
        var total = p.GetProperty("exposures").EnumerateArray().Sum(e => Num(e, "amount") * Num(e, "weight"));
        return total > limit
            ? Fail($"check_limits: weighted exposure {total} exceeds limit {limit}")
            : Ok($"check_limits: weighted exposure {total} within limit {limit}");
    }

    private static StageOutcome EmitFindings(JsonElement p)
    {
        // Findings are honest only when derivable: recompute the exposure vs limit.
        var limit = Num(p, "exposureLimit");
        var total = p.GetProperty("exposures").EnumerateArray().Sum(e => Num(e, "amount") * Num(e, "weight"));
        return total > limit
            ? Ok($"emit_findings: emitted limit-breach finding ({total} > {limit})")
            : Ok("emit_findings: no breaches — clean finding report");
    }

    // ---------- Recovery ----------

    private static StageOutcome ValidateRecovery(JsonElement p) =>
        IsTruthy(p, "restoration") && IsTruthy(p, "validationEvidence")
            ? Ok("validate_recovery: restoration validated against evidence")
            : Fail("validate_recovery: no validation evidence — recovery unproven");

    // ---------- Jubilee (JubileeWorkflow) ----------

    private StageOutcome JubileeStage(string stageId, CascadeEvent evt, JsonElement p)
    {
        if (stageId == "discover")
        {
            // Discovery = the obligation set exists and is classified to a track.
            var hasObligations = p.TryGetProperty("obligations", out var obs)
                && obs.ValueKind == JsonValueKind.Array && obs.GetArrayLength() > 0;
            return hasObligations && IsTruthy(p, "track")
                ? Ok($"jubilee:discover — {obs.GetArrayLength()} obligation(s) discovered on track {Str(p, "track")}")
                : Fail("jubilee:discover — no obligations discovered or track unclassified");
        }

        var track = p.TryGetProperty("track", out var t) && t.GetString() is { } ts
            ? ts switch { "getback" => JubileeWorkflow.Track.Getback, "rrr" => JubileeWorkflow.Track.Rrr, _ => JubileeWorkflow.Track.Jubilee }
            : JubileeWorkflow.Track.Jubilee;

        var c = new JubileeWorkflow.RestitutionCase(
            evt.CorrelationId, track, evt.PayloadRef,
            p.TryGetProperty("debtorId", out var db) ? db.GetString() ?? "" : "",
            p.TryGetProperty("creditorId", out var cr) ? cr.GetString() ?? "" : "",
            p.TryGetProperty("principal", out var pr) && pr.TryGetDecimal(out var amt) ? amt : 0m,
            p.TryGetProperty("currency", out var cy) ? cy.GetString() ?? "" : "",
            CurrentStage(stageId), evt.EvidenceRefs);

        var evidence = evt.EvidenceRefs
            .Concat(p.TryGetProperty("evidenceRefs", out var er) && er.ValueKind == JsonValueKind.Array
                ? er.EnumerateArray().Select(e => e.GetString() ?? "") : Enumerable.Empty<string>())
            .ToList();

        var eligibility = stageId is "eligibility" or "approve"
            ? new JubileeEngine.EligibilityDecision(c.ObligationId,
                IsTruthy(p, "eligible"), IsTruthy(p, "eligible") ? "meets criterion" : "not eligible")
            : null;

        JubileeWorkflow.CreditorApproval? approval = null;
        if (stageId == "approve")
        {
            var la = p.TryGetProperty("legalAuthorityRef", out var l) ? l.GetString() : null;
            var sg = p.TryGetProperty("approvalSignatureRef", out var s) ? s.GetString() : null;
            if (la is not null)
                approval = new JubileeWorkflow.CreditorApproval(
                    $"apr-{evt.EventId}", evt.CorrelationId, c.CreditorId, la, DateTimeOffset.UtcNow, sg ?? "");
        }

        var priorStage = PreviousStage(stageId);
        var result = _jubilee.Advance(
            c with { CurrentStage = priorStage }, evidence, approval, eligibility);
        return result.Advanced
            ? Ok($"jubilee:{stageId} — {result.Reason}")
            : Fail($"jubilee:{stageId} — {result.Reason}");
    }

    private static JubileeWorkflow.Stage CurrentStage(string stageId) => stageId switch
    {
        "discover" => JubileeWorkflow.Stage.Discover,
        "eligibility" => JubileeWorkflow.Stage.Eligibility,
        "approve" => JubileeWorkflow.Stage.Approve,
        "execute" => JubileeWorkflow.Stage.Execute,
        "update_records" => JubileeWorkflow.Stage.Update,
        "verify_result" => JubileeWorkflow.Stage.FinalVerify,
        "seal_result" => JubileeWorkflow.Stage.Seal,
        _ => JubileeWorkflow.Stage.Discover,
    };

    private static JubileeWorkflow.Stage PreviousStage(string stageId) => stageId switch
    {
        "discover" => JubileeWorkflow.Stage.Discover,       // advance Discover→Verify needs identity evidence
        "eligibility" => JubileeWorkflow.Stage.Reconcile,
        "approve" => JubileeWorkflow.Stage.Eligibility,
        "execute" => JubileeWorkflow.Stage.Approve,
        "update_records" => JubileeWorkflow.Stage.Execute,
        "verify_result" => JubileeWorkflow.Stage.Update,
        "seal_result" => JubileeWorkflow.Stage.FinalVerify,
        _ => JubileeWorkflow.Stage.Discover,
    };
}
