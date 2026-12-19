namespace KoreNet.OmegaEngine.Capabilities;

/// <summary>ΩA22 OmegaEnterprise — cross-module enterprise readiness. Health alone is not readiness: tested contracts, monitoring, fresh evidence and resolvable dependencies are mandatory.</summary>
public sealed class OmegaEnterpriseService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new("OMEGA-A22", "OmegaEnterprise",
        "§4 advanced: enterprise module orchestration and cross-integration readiness",
        ["enterprise-module-inventory", "integration-contracts"],
        new Dictionary<string, string> { ["enterprise.v1"] = "readiness-report" });

    public sealed record ModuleState(string Name, bool Healthy, bool Tested, bool Monitored,
        IReadOnlyList<string> Dependencies, DateTimeOffset EvidenceAt);
    public sealed record EnterpriseReport(IReadOnlyList<string> Ready, IReadOnlyList<string> NotReady,
        IReadOnlyList<string> UnknownDependencies, IReadOnlyList<string> Cycles);
    public sealed record EnterprisePlan(bool Eligible, IReadOnlyList<IReadOnlyList<string>> Phases,
        IReadOnlyList<string> BlockedModules);

    public EnterpriseReport Assess(IReadOnlyList<ModuleState> modules, DateTimeOffset now, TimeSpan maxEvidenceAge)
    {
        var byName = modules.ToDictionary(m => m.Name, StringComparer.Ordinal);
        var unknown = modules.SelectMany(m => m.Dependencies).Where(d => !byName.ContainsKey(d)).Distinct().Order().ToList();
        var cycles = FindCycles(byName);
        var readySet = modules.Where(m => m.Healthy && m.Tested && m.Monitored
            && m.EvidenceAt <= now && now - m.EvidenceAt <= maxEvidenceAge
            && m.Dependencies.All(byName.ContainsKey)).Select(m => m.Name).ToHashSet(StringComparer.Ordinal);
        for (var changed = true; changed;)
        {
            changed = false;
            foreach (var module in modules.Where(m => readySet.Contains(m.Name)))
            {
                if (!module.Dependencies.All(readySet.Contains))
                {
                    readySet.Remove(module.Name);
                    changed = true;
                }
            }
        }
        if (cycles.Count > 0) readySet.Clear();
        var ready = readySet.Order().ToList();
        return new(ready, byName.Keys.Except(ready).Order().ToList(), unknown, cycles);
    }

    public EnterprisePlan PlanActivation(IReadOnlyList<ModuleState> modules, DateTimeOffset now, TimeSpan maxEvidenceAge)
    {
        var report = Assess(modules, now, maxEvidenceAge);
        var byName = modules.ToDictionary(m => m.Name, StringComparer.Ordinal);
        var remaining = report.Ready.ToHashSet(StringComparer.Ordinal);
        var phases = new List<IReadOnlyList<string>>();
        while (remaining.Count > 0)
        {
            var phase = remaining.Where(name => byName[name].Dependencies.All(d => !remaining.Contains(d)))
                .Order().ToList();
            if (phase.Count == 0) break;
            phases.Add(phase);
            foreach (var name in phase) remaining.Remove(name);
        }
        var blocked = report.NotReady.Concat(remaining).Distinct().Order().ToList();
<<<<<<< origin/main
        return new(modules.Count > 0 && report.UnknownDependencies.Count == 0 && report.Cycles.Count == 0
=======
        return new(report.UnknownDependencies.Count == 0 && report.Cycles.Count == 0
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
            && blocked.Count == 0 && phases.SelectMany(p => p).Count() == modules.Count,
            phases, blocked);
    }

    private static List<string> FindCycles(Dictionary<string, ModuleState> modules)
    {
        var cycles = new List<string>(); var visiting = new HashSet<string>(); var done = new HashSet<string>();
        void Visit(string n, List<string> path)
        {
            if (done.Add(n) && visiting.Add(n)) foreach (var d in modules[n].Dependencies)
                if (modules.ContainsKey(d)) { if (visiting.Contains(d)) cycles.Add(string.Join("->", path.Concat([d]))); else Visit(d, path.Concat([d]).ToList()); }
            visiting.Remove(n);
        }
        foreach (var n in modules.Keys) if (!done.Contains(n)) Visit(n, [n]);
        return cycles.Distinct().Order().ToList();
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var now = new DateTimeOffset(2026, 12, 9, 12, 0, 0, TimeSpan.Zero);
        var report = Assess([
            new("ledger", true, true, true, [], now.AddMinutes(-1)),
            new("settlement", true, true, true, ["ledger"], now.AddMinutes(-1)),
            new("crm", true, false, true, [], now.AddMinutes(-1)),
        ], now, TimeSpan.FromMinutes(5));
        var validPlan = PlanActivation([
            new("ledger", true, true, true, [], now.AddMinutes(-1)),
            new("settlement", true, true, true, ["ledger"], now.AddMinutes(-1)),
        ], now, TimeSpan.FromMinutes(5));
        var operational = report.Ready.SequenceEqual(["ledger", "settlement"]) && report.NotReady.SequenceEqual(["crm"])
            && report.Cycles.Count == 0 && validPlan.Eligible
            && validPlan.Phases.Select(p => string.Join("+", p)).SequenceEqual(["ledger", "settlement"]);
        return Task.FromResult(new OmegaCapabilityProbe(Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["ready"] = string.Join(",", report.Ready), ["not_ready"] = string.Join(",", report.NotReady), ["plan_eligible"] = validPlan.Eligible.ToString() },
            operational ? [] : ["self-verification failed: enterprise readiness or dependency-ordered activation planning broken"],
            OmegaProbeDigest.Of(report.Ready.Concat(report.NotReady.Select(n => "not:" + n)).Concat(report.Cycles)
                .Concat(validPlan.Phases.SelectMany(p => p)))));
    }
}

/// <summary>ΩA23 OmegaQuantum — post-quantum cryptographic posture verification. This verifies controls and algorithms; it does not claim quantum protection where hybrid/PQC evidence is absent.</summary>
public sealed class OmegaQuantumService : IOmegaCapabilityService
{
    private static readonly HashSet<string> Approved = new(StringComparer.OrdinalIgnoreCase) { "ML-KEM-768", "ML-KEM-1024", "X25519+ML-KEM-768" };
    public OmegaCapabilityDescriptor Descriptor { get; } = new("OMEGA-A23", "OmegaQuantum",
        "§4 world-expert: post-quantum cryptography, key-distribution posture and rotation assurance",
        ["key-inventory", "rotation-evidence"], new Dictionary<string, string> { ["quantum.v1"] = "posture-report" });

    public sealed record KeyMaterial(string Id, string Algorithm, DateTimeOffset RotatedAt, bool HardwareProtected, bool HybridPqc);
<<<<<<< origin/main
    public IReadOnlyList<string> Validate(IReadOnlyList<KeyMaterial> keys, DateTimeOffset now, TimeSpan maxRotationAge)
    {
        if (keys.Count == 0) return ["key-inventory-empty"];
        return keys.SelectMany(k =>
=======
    public IReadOnlyList<string> Validate(IReadOnlyList<KeyMaterial> keys, DateTimeOffset now, TimeSpan maxRotationAge) =>
        keys.SelectMany(k =>
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        {
            var f = new List<string>();
            if (!Approved.Contains(k.Algorithm) || !k.HybridPqc) f.Add($"{k.Id}: not-approved-hybrid-pqc");
            if (!k.HardwareProtected) f.Add($"{k.Id}: not-hardware-protected");
            if (k.RotatedAt > now) f.Add($"{k.Id}: rotation-in-future");
            if (now - k.RotatedAt > maxRotationAge) f.Add($"{k.Id}: rotation-stale");
            return f;
        }).Order().ToList();
<<<<<<< origin/main
    }
=======
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var now = new DateTimeOffset(2026, 12, 9, 0, 0, 0, TimeSpan.Zero);
        var findings = Validate([
            new("good", "X25519+ML-KEM-768", now.AddDays(-10), true, true),
            new("legacy", "RSA-4096", now.AddDays(-10), true, false),
        ], now, TimeSpan.FromDays(90));
        var operational = findings.SequenceEqual(["legacy: not-approved-hybrid-pqc"]);
        return Task.FromResult(new OmegaCapabilityProbe(Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["findings"] = findings.Count.ToString() },
            operational ? [] : ["self-verification failed: non-PQC key accepted"],
            OmegaProbeDigest.Of(findings)));
    }
}

/// <summary>ΩA24 OmegaAI — governed model routing and evaluation evidence. External AI is advisory, never an unverified authority over restricted data or high-impact decisions.</summary>
public sealed class OmegaAiService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new("OMEGA-A24", "OmegaAI",
        "§4 world-expert: governed AI model routing, evaluation evidence and advisory boundary enforcement",
        ["model-registry", "evaluation-evidence"], new Dictionary<string, string> { ["ai.v1"] = "routing-decision" });

    public sealed record ModelGovernance(string ModelId, bool External, IReadOnlySet<string> ApprovedUseCases,
        string? EvaluationDigest, string? TrainingLineageDigest, bool HighImpact);
    public sealed record RouteRequest(string ModelId, string UseCase, string DataClassification, string? ApprovalId);
    public sealed record RouteDecision(bool Routed, IReadOnlyList<string> Denials);

    public RouteDecision Route(RouteRequest request, IReadOnlyDictionary<string, ModelGovernance> models)
    {
        var denials = new List<string>();
        if (!models.TryGetValue(request.ModelId, out var m)) return new(false, ["model-not-registered"]);
        if (!m.ApprovedUseCases.Contains(request.UseCase)) denials.Add("use-case-not-approved");
<<<<<<< origin/main
        if (!OmegaProbeDigest.IsSha256Hex(m.EvaluationDigest)) denials.Add("evaluation-evidence-missing");
        if (!OmegaProbeDigest.IsSha256Hex(m.TrainingLineageDigest)) denials.Add("training-lineage-missing");
=======
        if (m.EvaluationDigest?.Length != 64) denials.Add("evaluation-evidence-missing");
        if (m.TrainingLineageDigest?.Length != 64) denials.Add("training-lineage-missing");
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        if (m.External && (string.Equals(request.DataClassification, "secret", StringComparison.OrdinalIgnoreCase)
            || string.Equals(request.DataClassification, "bank-restricted", StringComparison.OrdinalIgnoreCase)))
            denials.Add("restricted-data-external-ai-forbidden");
        if (m.HighImpact && string.IsNullOrWhiteSpace(request.ApprovalId)) denials.Add("high-impact-approval-required");
        return new(denials.Count == 0, denials);
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var digest = new string('a', 64);
        var models = new Dictionary<string, ModelGovernance>
        {
            ["internal"] = new("internal", false, new HashSet<string> { "fraud" }, digest, digest, true),
            ["external"] = new("external", true, new HashSet<string> { "fraud" }, digest, digest, false),
        };
        var approved = Route(new("internal", "fraud", "bank-restricted", "APPR-1"), models);
        var restricted = Route(new("external", "fraud", "bank-restricted", null), models);
        var operational = approved.Routed && !restricted.Routed && restricted.Denials.Contains("restricted-data-external-ai-forbidden");
        return Task.FromResult(new OmegaCapabilityProbe(Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["approved"] = approved.Routed.ToString(), ["external_denials"] = string.Join(",", restricted.Denials) },
            operational ? [] : ["self-verification failed: AI boundary or evidence requirement broken"],
            OmegaProbeDigest.Of(approved.Denials.Concat(restricted.Denials).Concat([approved.Routed.ToString()]))));
    }
}

/// <summary>ΩA25 OmegaBlockchain — evidence-based chain and bridge readiness. Readiness never authorizes or performs asset movement.</summary>
public sealed class OmegaBlockchainService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new("OMEGA-A25", "OmegaBlockchain",
        "§4 world-expert: blockchain finality, bridge integrity and interoperability evidence",
        ["chain-registry", "bridge-proofs"], new Dictionary<string, string> { ["blockchain.v1"] = "readiness-report" });

    public sealed record ChainState(string ChainId, bool Enabled, long LatestFinalizedHeight, long ObservedHeight,
        int RequiredConfirmations, string? EvidenceDigest);
    public sealed record BridgeState(string BridgeId, string FromChain, string ToChain, bool Healthy,
        bool ProofVerificationEnabled, bool ReplayProtectionEnabled, string? EvidenceDigest);

    public IReadOnlyList<string> ValidateTransferReadiness(ChainState source, ChainState target, BridgeState bridge)
    {
        var f = new List<string>();
        foreach (var c in new[] { source, target })
        {
            if (!c.Enabled) f.Add($"{c.ChainId}: disabled");
            if (c.ObservedHeight - c.LatestFinalizedHeight > 0) f.Add($"{c.ChainId}: observed-state-not-final");
            if (c.RequiredConfirmations < 1) f.Add($"{c.ChainId}: finality-policy-invalid");
<<<<<<< origin/main
            if (!OmegaProbeDigest.IsSha256Hex(c.EvidenceDigest)) f.Add($"{c.ChainId}: evidence-missing");
=======
            if (c.EvidenceDigest?.Length != 64) f.Add($"{c.ChainId}: evidence-missing");
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        }
        if (!string.Equals(bridge.FromChain, source.ChainId, StringComparison.Ordinal)
            || !string.Equals(bridge.ToChain, target.ChainId, StringComparison.Ordinal))
            f.Add($"{bridge.BridgeId}: chain-endpoints-mismatch");
        if (!bridge.Healthy) f.Add($"{bridge.BridgeId}: unhealthy");
        if (!bridge.ProofVerificationEnabled) f.Add($"{bridge.BridgeId}: proof-verification-disabled");
        if (!bridge.ReplayProtectionEnabled) f.Add($"{bridge.BridgeId}: replay-protection-disabled");
<<<<<<< origin/main
        if (!OmegaProbeDigest.IsSha256Hex(bridge.EvidenceDigest)) f.Add($"{bridge.BridgeId}: evidence-missing");
=======
        if (bridge.EvidenceDigest?.Length != 64) f.Add($"{bridge.BridgeId}: evidence-missing");
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        return f.Order().ToList();
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var d = new string('b', 64);
        var ok = ValidateTransferReadiness(new("ethereum", true, 100, 100, 12, d), new("polygon", true, 80, 80, 20, d),
            new("bridge", "ethereum", "polygon", true, true, true, d));
        var bad = ValidateTransferReadiness(new("ethereum", true, 99, 100, 12, d), new("polygon", true, 80, 80, 20, d),
            new("bridge", "ethereum", "polygon", true, false, true, d));
        var operational = ok.Count == 0 && bad.Contains("ethereum: observed-state-not-final") && bad.Contains("bridge: proof-verification-disabled");
        return Task.FromResult(new OmegaCapabilityProbe(Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["valid_findings"] = ok.Count.ToString(), ["invalid_findings"] = bad.Count.ToString() },
            operational ? [] : ["self-verification failed: non-final or unproved bridge state accepted"],
            OmegaProbeDigest.Of(ok.Concat(bad))));
    }
}

/// <summary>ΩA26 OmegaFinancialEngineering — non-executing validation of currency, rail, liquidity and accounting constraints.</summary>
public sealed class OmegaFinancialEngineeringService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new("OMEGA-A26", "OmegaFinancialEngineering",
        "§4 world-expert: financial-instrument, rail, liquidity and hedging constraint validation",
        ["currency-registry", "rail-registry", "liquidity-positions"], new Dictionary<string, string> { ["fineng.v1"] = "constraint-report" });

    public sealed record Instrument(string Symbol, string Currency, string Rail, decimal Notional);
    public IReadOnlyList<string> Validate(IReadOnlyList<Instrument> instruments,
        IReadOnlySet<string> currencies, IReadOnlySet<string> rails, IReadOnlyDictionary<string, decimal> liquidity)
    {
        var findings = instruments.SelectMany(i =>
        {
            var f = new List<string>();
            if (i.Notional <= 0) f.Add($"{i.Symbol}: invalid-notional");
            if (!currencies.Contains(i.Currency)) f.Add($"{i.Symbol}: unsupported-currency");
            if (!rails.Contains(i.Rail)) f.Add($"{i.Symbol}: unsupported-rail");
            return f;
        }).ToList();
        foreach (var group in instruments.Where(i => i.Notional > 0).GroupBy(i => i.Currency, StringComparer.Ordinal))
        {
            if (!liquidity.TryGetValue(group.Key, out var available) || available < group.Sum(i => i.Notional))
                findings.Add($"{group.Key}: insufficient-liquidity");
        }
        return findings.Order().ToList();
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var findings = Validate([new("good", "ZAR", "RTGS", 100), new("bad", "USD", "MISSING", 1000)],
            new HashSet<string> { "ZAR", "USD" }, new HashSet<string> { "RTGS" },
            new Dictionary<string, decimal> { ["ZAR"] = 200, ["USD"] = 10 });
        var operational = findings.Contains("USD: insufficient-liquidity")
            && findings.Contains("bad: unsupported-rail") && findings.Count == 2;
        return Task.FromResult(new OmegaCapabilityProbe(Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["findings"] = findings.Count.ToString() },
            operational ? [] : ["self-verification failed: unsupported rail or liquidity shortfall accepted"],
            OmegaProbeDigest.Of(findings)));
    }
}

/// <summary>ΩA27 OmegaGlobalCompliance — jurisdiction/framework control coverage requiring current evidence and screening coverage.</summary>
public sealed class OmegaGlobalComplianceService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new("OMEGA-A27", "OmegaGlobalCompliance",
        "§4 world-expert: jurisdictional compliance-control coverage and evidence-gap detection",
        ["jurisdiction-register", "control-evidence"], new Dictionary<string, string> { ["gcomp.v1"] = "coverage-report" });

    public sealed record ControlEvidence(string Jurisdiction, string Framework, bool Required, string? EvidenceDigest,
        bool EvidenceCurrent, double ScreeningCoverage);
<<<<<<< origin/main
    public IReadOnlyList<string> Gaps(IReadOnlyList<ControlEvidence> controls)
    {
        if (controls.Count == 0) return ["compliance-control-inventory-empty"];
        return controls.Where(c => c.Required).SelectMany(c =>
        {
            var f = new List<string>();
            if (!OmegaProbeDigest.IsSha256Hex(c.EvidenceDigest)) f.Add($"{c.Jurisdiction}/{c.Framework}: evidence-missing");
            if (!c.EvidenceCurrent) f.Add($"{c.Jurisdiction}/{c.Framework}: evidence-stale");
            if (!double.IsFinite(c.ScreeningCoverage) || c.ScreeningCoverage < 1.0 || c.ScreeningCoverage > 1.0)
                f.Add($"{c.Jurisdiction}/{c.Framework}: screening-incomplete");
            return f;
        }).Order().ToList();
    }
=======
    public IReadOnlyList<string> Gaps(IReadOnlyList<ControlEvidence> controls) =>
        controls.Where(c => c.Required).SelectMany(c =>
        {
            var f = new List<string>();
            if (c.EvidenceDigest?.Length != 64) f.Add($"{c.Jurisdiction}/{c.Framework}: evidence-missing");
            if (!c.EvidenceCurrent) f.Add($"{c.Jurisdiction}/{c.Framework}: evidence-stale");
            if (!double.IsFinite(c.ScreeningCoverage) || c.ScreeningCoverage < 1.0)
                f.Add($"{c.Jurisdiction}/{c.Framework}: screening-incomplete");
            return f;
        }).Order().ToList();
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var d = new string('c', 64);
        var gaps = Gaps([new("ZA", "FICA", true, d, true, 1.0), new("EU", "GDPR", true, d, false, 0.8)]);
        var operational = gaps.SequenceEqual(["EU/GDPR: evidence-stale", "EU/GDPR: screening-incomplete"]);
        return Task.FromResult(new OmegaCapabilityProbe(Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["gaps"] = gaps.Count.ToString() },
            operational ? [] : ["self-verification failed: stale evidence or incomplete screening accepted"],
            OmegaProbeDigest.Of(gaps)));
    }
}

/// <summary>ΩA28 OmegaAdvancedSecurity — critical security-control coverage with expiry-aware evidence validation.</summary>
public sealed class OmegaAdvancedSecurityService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new("OMEGA-A28", "OmegaAdvancedSecurity",
        "§4 world-expert: layered security-control validation, zero-trust posture and threat-control evidence",
        ["security-control-register", "control-evidence"], new Dictionary<string, string> { ["advsec.v1"] = "control-report" });

    public sealed record SecurityControl(string Name, bool Critical, bool Enabled, string? EvidenceDigest, DateTimeOffset ExpiresAt);
<<<<<<< origin/main
    public IReadOnlyList<string> Validate(IReadOnlyList<SecurityControl> controls, DateTimeOffset now)
    {
        if (controls.Count == 0) return ["security-control-inventory-empty"];
        return controls.SelectMany(c =>
        {
            var f = new List<string>();
            if (!c.Enabled) f.Add($"{c.Name}: disabled");
            if (!OmegaProbeDigest.IsSha256Hex(c.EvidenceDigest)) f.Add($"{c.Name}: evidence-missing");
            if (c.ExpiresAt <= now) f.Add($"{c.Name}: evidence-expired");
            return c.Critical || f.Count > 0 ? f : [];
        }).Order().ToList();
    }
=======
    public IReadOnlyList<string> Validate(IReadOnlyList<SecurityControl> controls, DateTimeOffset now) =>
        controls.SelectMany(c =>
        {
            var f = new List<string>();
            if (!c.Enabled) f.Add($"{c.Name}: disabled");
            if (c.EvidenceDigest?.Length != 64) f.Add($"{c.Name}: evidence-missing");
            if (c.ExpiresAt <= now) f.Add($"{c.Name}: evidence-expired");
            return c.Critical || f.Count > 0 ? f : [];
        }).Order().ToList();
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var now = new DateTimeOffset(2026, 12, 9, 0, 0, 0, TimeSpan.Zero); var d = new string('d', 64);
        var findings = Validate([new("mtls", true, true, d, now.AddDays(1)), new("hsm", true, false, d, now.AddDays(1))], now);
        var operational = findings.SequenceEqual(["hsm: disabled"]);
        return Task.FromResult(new OmegaCapabilityProbe(Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["findings"] = findings.Count.ToString() },
            operational ? [] : ["self-verification failed: disabled critical control accepted"],
            OmegaProbeDigest.Of(findings)));
    }
}

/// <summary>ΩA29 OmegaPredictiveAnalytics — forecast evidence validation. Forecasts require model/version lineage, evidence windows, uncertainty intervals and backtest digests.</summary>
public sealed class OmegaPredictiveAnalyticsService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new("OMEGA-A29", "OmegaPredictiveAnalytics",
        "§4 world-expert: evidence-bound predictive analytics and forecast integrity",
        ["model-registry", "backtest-evidence"], new Dictionary<string, string> { ["panalytics.v1"] = "forecast-validation" });

    public sealed record Forecast(string ModelId, string ModelVersion, DateTimeOffset GeneratedAt,
        DateTimeOffset EvidenceWindowStart, DateTimeOffset EvidenceWindowEnd,
        double Lower, double Point, double Upper, string? BacktestDigest);
    public IReadOnlyList<string> Validate(Forecast f, DateTimeOffset now, TimeSpan maxAge)
    {
        var r = new List<string>();
        if (string.IsNullOrWhiteSpace(f.ModelVersion)) r.Add("model-version-missing");
        if (f.GeneratedAt > now) r.Add("forecast-in-future");
        if (now - f.GeneratedAt > maxAge) r.Add("forecast-stale");
<<<<<<< origin/main
        if (f.EvidenceWindowEnd <= f.EvidenceWindowStart || f.EvidenceWindowEnd > f.GeneratedAt)
            r.Add("evidence-window-invalid");
        if (!(f.Lower <= f.Point && f.Point <= f.Upper)) r.Add("uncertainty-interval-invalid");
        if (!OmegaProbeDigest.IsSha256Hex(f.BacktestDigest)) r.Add("backtest-evidence-missing");
=======
        if (f.EvidenceWindowEnd <= f.EvidenceWindowStart) r.Add("evidence-window-invalid");
        if (!(f.Lower <= f.Point && f.Point <= f.Upper)) r.Add("uncertainty-interval-invalid");
        if (f.BacktestDigest?.Length != 64) r.Add("backtest-evidence-missing");
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        return r.Order().ToList();
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var now = new DateTimeOffset(2026, 12, 9, 12, 0, 0, TimeSpan.Zero); var d = new string('e', 64);
        var valid = Validate(new("liquidity", "v1", now, now.AddDays(-30), now, 90, 100, 110, d), now, TimeSpan.FromHours(1));
        var invalid = Validate(new("liquidity", "v1", now, now, now, 110, 100, 90, null), now, TimeSpan.FromHours(1));
        var operational = valid.Count == 0 && invalid.SequenceEqual(["backtest-evidence-missing", "evidence-window-invalid", "uncertainty-interval-invalid"]);
        return Task.FromResult(new OmegaCapabilityProbe(Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["valid_findings"] = valid.Count.ToString(), ["invalid_findings"] = invalid.Count.ToString() },
            operational ? [] : ["self-verification failed: unsupported forecast accepted"],
            OmegaProbeDigest.Of(valid.Concat(invalid))));
    }
}

/// <summary>ΩA30 OmegaCrossChain — proof-aware cross-chain route planning. Routes are plans only; no transfer is initiated.</summary>
public sealed class OmegaCrossChainService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new("OMEGA-A30", "OmegaCrossChain",
        "§4 world-expert: cross-chain route synthesis with proof, replay and liquidity constraints",
        ["bridge-registry", "route-evidence"], new Dictionary<string, string> { ["xchain.v1"] = "route-plan" });

    public sealed record Hop(string BridgeId, string From, string To, int FeeBps, int LatencyMs,
        bool Healthy, bool ProofVerified, bool ReplayProtected, decimal Liquidity);
    public sealed record RoutePlan(bool Found, IReadOnlyList<string> Path, int Cost, IReadOnlyList<string> Rejected);

    public RoutePlan Plan(string source, string target, decimal amount, IReadOnlyList<Hop> hops)
    {
<<<<<<< origin/main
        if (amount <= 0 || string.IsNullOrWhiteSpace(source) || string.IsNullOrWhiteSpace(target)
            || string.Equals(source, target, StringComparison.Ordinal))
            return new(false, [], 0, []);

        static bool Usable(Hop h, decimal amount) =>
            h.Healthy && h.ProofVerified && h.ReplayProtected
            && h.Liquidity >= amount && h.FeeBps >= 0 && h.LatencyMs >= 0;
        var rejected = hops.Where(h => !Usable(h, amount))
            .Select(h => h.BridgeId).Order().ToList();
        var edges = hops.Where(h => Usable(h, amount)).ToList();
=======
        var rejected = hops.Where(h => !(h.Healthy && h.ProofVerified && h.ReplayProtected
                && h.Liquidity >= amount && h.FeeBps >= 0 && h.LatencyMs >= 0))
            .Select(h => h.BridgeId).Order().ToList();
        var edges = hops.ExceptBy(rejected, h => h.BridgeId).ToList();
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        var dist = new Dictionary<string, int>(StringComparer.Ordinal) { [source] = 0 };
        var prev = new Dictionary<string, (string Node, Hop Hop)>(StringComparer.Ordinal);
        var settled = new HashSet<string>(StringComparer.Ordinal);
        while (true)
        {
            var current = dist.Where(kv => !settled.Contains(kv.Key))
                .OrderBy(kv => kv.Value).ThenBy(kv => kv.Key, StringComparer.Ordinal)
                .Select(kv => kv.Key).FirstOrDefault();
            if (current is null || current == target) break;
            settled.Add(current);
            foreach (var edge in edges.Where(e => e.From == current))
            {
                var candidate = dist[current] + edge.FeeBps * 100 + edge.LatencyMs;
                if (!dist.TryGetValue(edge.To, out var existing) || candidate < existing)
                {
                    dist[edge.To] = candidate;
                    prev[edge.To] = (current, edge);
                }
            }
        }
        if (!dist.ContainsKey(target) || (target != source && !prev.ContainsKey(target)))
            return new(false, [], 0, rejected);
        var path = new List<string>(); for (var n = target; n != source;) { var p = prev[n]; path.Add(p.Hop.BridgeId); n = p.Node; }
        path.Reverse();
        return new(true, path, dist[target], rejected);
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var plan = Plan("eth", "polygon", 100, [
            new("unsafe", "eth", "polygon", 1, 1, true, false, true, 1000),
            new("safe", "eth", "arb", 5, 10, true, true, true, 1000),
            new("safe2", "arb", "polygon", 5, 10, true, true, true, 1000),
        ]);
        var operational = plan.Found && plan.Path.SequenceEqual(["safe", "safe2"]) && plan.Rejected.SequenceEqual(["unsafe"]);
        return Task.FromResult(new OmegaCapabilityProbe(Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["path"] = string.Join(">", plan.Path), ["rejected"] = string.Join(",", plan.Rejected) },
            operational ? [] : ["self-verification failed: unsafe bridge selected"],
            OmegaProbeDigest.Of(plan.Path.Concat(plan.Rejected.Select(r => "rejected:" + r)))));
    }
}

/// <summary>ΩA31 OmegaSupreme — independent cross-domain synthesis. Supreme readiness requires every domain verdict, independent assessors, evidence digests and zero blockers; it never self-certifies.</summary>
public sealed class OmegaSupremeService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new("OMEGA-A31", "OmegaSupreme",
        "§4 world-expert capstone: independent cross-domain synthesis and supreme readiness evaluation",
        ["domain-verdicts", "independent-assurance"], new Dictionary<string, string> { ["supreme.v1"] = "readiness-verdict" });

<<<<<<< origin/main
    public OmegaSupremeDependencyPlanner.Plan PlanDependencies(string target, IReadOnlySet<string> independentlyVerified) =>
        new OmegaSupremeDependencyPlanner().AssessCanonical(target, independentlyVerified);

=======
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
    public sealed record DomainVerdict(string Domain, bool Complete, string? EvidenceDigest,
        string? IndependentAssessor, IReadOnlyList<string> Blockers);
    public sealed record SupremeVerdict(bool Ready, IReadOnlyList<string> Missing, IReadOnlyList<string> Domains);

    public SupremeVerdict Evaluate(IReadOnlyList<DomainVerdict> verdicts)
    {
        var missing = verdicts.SelectMany(v =>
        {
            var f = new List<string>();
            if (!v.Complete) f.Add($"{v.Domain}: incomplete");
<<<<<<< origin/main
            if (!OmegaProbeDigest.IsSha256Hex(v.EvidenceDigest)) f.Add($"{v.Domain}: evidence-missing");
=======
            if (v.EvidenceDigest?.Length != 64) f.Add($"{v.Domain}: evidence-missing");
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
            if (string.IsNullOrWhiteSpace(v.IndependentAssessor)) f.Add($"{v.Domain}: independent-assessor-missing");
            foreach (var b in v.Blockers) f.Add($"{v.Domain}: blocker:{b}");
            return f;
        }).Order().ToList();
        var assessors = verdicts.Select(v => v.IndependentAssessor).Where(a => !string.IsNullOrWhiteSpace(a)).Distinct().Count();
        if (verdicts.Count == 0) missing.Add("domain-verdicts-missing");
        if (verdicts.Select(v => v.Domain).Distinct(StringComparer.Ordinal).Count() != verdicts.Count)
            missing.Add("duplicate-domain-verdicts");
        if (verdicts.Count > 1 && assessors < 2) missing.Add("independent-assessor-diversity-insufficient");
        return new(missing.Count == 0, missing, verdicts.Select(v => v.Domain).Order().ToList());
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
<<<<<<< origin/main
        ct.ThrowIfCancellationRequested();
        var planner = new OmegaSupremeDependencyPlanner().SelfCheck();
=======
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        var d = new string('f', 64);
        var valid = Evaluate([
            new("quantum", true, d, "assurer-a", []), new("compliance", true, d, "assurer-b", []),
        ]);
        var invalid = Evaluate([
            new("quantum", true, d, "assurer-a", []), new("compliance", false, null, "assurer-a", ["audit-pending"]),
        ]);
<<<<<<< origin/main
        var operational = planner.Operational && valid.Ready && !invalid.Ready && invalid.Missing.Contains("compliance: incomplete")
            && invalid.Missing.Contains("compliance: evidence-missing") && invalid.Missing.Contains("independent-assessor-diversity-insufficient");
        return Task.FromResult(new OmegaCapabilityProbe(Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["ready"] = valid.Ready.ToString(), ["invalid_findings"] = invalid.Missing.Count.ToString(), ["dependency_plan_probe"] = planner.Operational.ToString() },
            operational ? [] : ["self-verification failed: supreme readiness accepted incomplete or non-independent evidence"],
            OmegaProbeDigest.Of(valid.Missing.Concat(invalid.Missing).Concat([valid.Ready.ToString(), planner.EvidenceDigest]))));
=======
        var operational = valid.Ready && !invalid.Ready && invalid.Missing.Contains("compliance: incomplete")
            && invalid.Missing.Contains("compliance: evidence-missing") && invalid.Missing.Contains("independent-assessor-diversity-insufficient");
        return Task.FromResult(new OmegaCapabilityProbe(Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["ready"] = valid.Ready.ToString(), ["invalid_findings"] = invalid.Missing.Count.ToString() },
            operational ? [] : ["self-verification failed: supreme readiness accepted incomplete or non-independent evidence"],
            OmegaProbeDigest.Of(valid.Missing.Concat(invalid.Missing).Concat([valid.Ready.ToString()]))));
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
    }
}
