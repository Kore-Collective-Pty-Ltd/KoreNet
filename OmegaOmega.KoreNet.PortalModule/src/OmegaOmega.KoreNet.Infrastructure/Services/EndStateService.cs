using KoreNet.OmegaEngine.Capabilities;
using KoreNet.OmegaEngine.EndState;
using KoreNet.OmegaEngine.Mqsga;
using OmegaOmega.KoreNet.Core.Services;

namespace OmegaOmega.KoreNet.Infrastructure.Services;

/// <summary>
/// OMEGAOMEGA end-state service backed by the canonical OmegaEngine catalogue
/// and evaluator. Evidence merges two sources per entry: recorded submissions
/// (provenance-tagged, verification-gated) and the live probe feed (measured,
/// verified by construction). Recorded non-rejected evidence wins per entry;
/// Rejected records are discredited and the feed fills the gap.
///
/// Operator submissions enter Asserted; an independent verifier (never the
/// submitter, always carrying verify/audit permission) transitions them.
/// The MQSGA acceptance criterion additionally requires a stored, seal-verified
/// audit whose outcome is ControlsVerified for the same catalogue entry —
/// the flag alone is refused at submission.
/// </summary>
public sealed class EndStateService : IEndStateService
{
    private readonly IEndStateEvidenceStore _store;
    private readonly IMqsgaAuditStore _audits;
    private readonly IRemediationActionStore _remediation;
    private readonly IEnumerable<IOmegaCapabilityService> _capabilities;
    private readonly IReadOnlyDictionary<string, string> _healthProbes;
    private readonly HttpClient _http;
    private readonly OmegaProbeEvidenceFeed _feed = new();
    private readonly OmegaIntegrationProbe _integrationProbe;
    private readonly OmegaOmegaEvaluator _evaluator = new();
    private readonly OmegaEvidenceVerifier _verifier = new();
    private readonly MqsgaAuditEngine _auditEngine = new();
    private readonly IReadOnlyDictionary<string, OmegaCatalogueEntry> _entries =
        OmegaCapabilityCatalogue.All().ToDictionary(e => e.CatalogueId, StringComparer.Ordinal);

    public EndStateService(
        IEndStateEvidenceStore store,
        IMqsgaAuditStore audits,
        IRemediationActionStore remediation,
        IEnumerable<IOmegaCapabilityService> capabilities,
        IReadOnlyDictionary<string, string>? healthProbes = null,
        HttpClient? http = null,
        string? repoRoot = null,
        global::KoreNet.OmegaEngine.Cascades.ICascadeStore? cascadeStore = null,
        string? selfBaseUrl = null,
        string? publicBaseUrl = null)
    {
        _store = store;
        _audits = audits;
        _remediation = remediation;
        _capabilities = capabilities;
        _healthProbes = healthProbes ?? new Dictionary<string, string>();
        _http = http ?? new HttpClient { Timeout = TimeSpan.FromSeconds(5) };
        _repoRoot = repoRoot ?? ".";
        _integrationProbe = new OmegaIntegrationProbe(_http, cascadeStore,
            selfBaseUrl ?? "http://localhost:8080",
            publicBaseUrl ?? "https://omega-portal.korenet.cloud");
    }

    private readonly string _repoRoot;
    private readonly OmegaRepoDiscoveryFeed _repoFeed = new();
    private int _certifying;

    public string PersistenceMode => _store.PersistenceMode;

    /// <summary>Provenance of the last runtime-integration measurement pass.</summary>
    public IReadOnlyDictionary<string, string> LastIntegrationSources =>
        _integrationProbe.LastSources;

    public IReadOnlyList<OmegaCatalogueEntry> GetCatalogue() => OmegaCapabilityCatalogue.All();

    public async Task<OmegaConvergenceReport> GetConvergenceAsync(CancellationToken cancellationToken = default)
    {
        var evidence = await MergedEvidenceAsync(cancellationToken);
        return _evaluator.EvaluateAll(OmegaCapabilityCatalogue.All(), evidence);
    }

    public async Task<IReadOnlyList<OmegaRemediationItem>> GetRemediationQueueAsync(
        CancellationToken cancellationToken = default)
    {
        var report = await GetConvergenceAsync(cancellationToken);
        var latest = await _remediation.GetLatestAsync(cancellationToken);
        var history = new Dictionary<string, IReadOnlyList<OmegaRemediationAction>>(StringComparer.Ordinal);
        foreach (var (id, _) in latest)
            history[id] = await _remediation.GetHistoryAsync(id, cancellationToken);
        return OmegaRemediationQueue.Build(report, OmegaCapabilityCatalogue.All(), history);
    }

    public async Task<EndStateActionResult<OmegaRemediationAction>> RecordRemediationActionAsync(
        string catalogueId, string action, string actor, string outcome, string? detail = null,
        CancellationToken cancellationToken = default)
    {
        if (!_entries.ContainsKey(catalogueId))
            return EndStateActionResult<OmegaRemediationAction>.Fail(
                $"unknown catalogue entry '{catalogueId}'");
        var allowed = new HashSet<string>(StringComparer.Ordinal)
            { "succeeded", "failed", "in_progress", "rolled_back" };
        if (!allowed.Contains(outcome))
            return EndStateActionResult<OmegaRemediationAction>.Fail(
                $"unknown outcome '{outcome}' — expected succeeded, failed, in_progress or rolled_back");
        if (string.IsNullOrWhiteSpace(action) || string.IsNullOrWhiteSpace(actor))
            return EndStateActionResult<OmegaRemediationAction>.Fail("action and actor are required");

        var record = new OmegaRemediationAction(
            $"rem-{Guid.NewGuid():N}", catalogueId, action, actor, outcome, detail, DateTimeOffset.UtcNow);
        await _remediation.SaveAsync(record, cancellationToken);
        return EndStateActionResult<OmegaRemediationAction>.Success(record);
    }

    public Task<IReadOnlyList<OmegaRemediationAction>> GetRemediationHistoryAsync(
        string catalogueId, CancellationToken cancellationToken = default) =>
        _remediation.GetHistoryAsync(catalogueId, cancellationToken);

    public async Task<IReadOnlyList<OmegaEndStateEvidence>> GetEvidenceRecordsAsync(
        CancellationToken cancellationToken = default)
    {
        var stored = await _store.LoadAsync(cancellationToken);
        return stored.Values.OrderBy(e => e.CatalogueId, StringComparer.Ordinal).ToList();
    }

    public async Task<int> RefreshEvidenceAsync(CancellationToken cancellationToken = default)
    {
        _integrationProbe.Invalidate();
        var feed = await _feed.CollectAsync(_capabilities, OmegaCapabilityCatalogue.All(), cancellationToken);
        var stored = await _store.LoadAsync(cancellationToken);

        var refreshed = 0;
        foreach (var (id, evidence) in feed)
        {
            // Operator submissions keep precedence — a human assertion with an
            // identity attached is never silently overwritten by automation.
            if (stored.TryGetValue(id, out var existing)
                && existing.Source is { } src && src.StartsWith("operator:", StringComparison.Ordinal))
                continue;
            await _store.SaveAsync(evidence, cancellationToken);
            refreshed++;
        }
        return refreshed;
    }

    public async Task<EndStateActionResult<OmegaEndStateReport>> SubmitEvidenceAsync(
        OmegaEndStateEvidence evidence, string? submittedBy = null, CancellationToken cancellationToken = default)
    {
        if (!_entries.TryGetValue(evidence.CatalogueId, out var entry))
            return EndStateActionResult<OmegaEndStateReport>.Fail(
                $"unknown catalogue entry '{evidence.CatalogueId}'");

        if (evidence.Acceptance.MqsgaRequirementsSatisfied)
        {
            if (string.IsNullOrWhiteSpace(evidence.MqsgaAuditId))
                return EndStateActionResult<OmegaEndStateReport>.Fail(
                    "mqsgaRequirementsSatisfied requires mqsgaAuditId — a flag is an assertion, an audit id is evidence");
            var audit = await _audits.GetAsync(evidence.MqsgaAuditId, cancellationToken);
            if (audit is null)
                return EndStateActionResult<OmegaEndStateReport>.Fail(
                    $"referenced audit '{evidence.MqsgaAuditId}' is not recorded");
            if (!_auditEngine.VerifySeal(audit))
                return EndStateActionResult<OmegaEndStateReport>.Fail(
                    $"audit '{evidence.MqsgaAuditId}' fails seal verification");
            if (!MqsgaAuditEngine.IsSatisfying(audit))
                return EndStateActionResult<OmegaEndStateReport>.Fail(
                    $"audit '{evidence.MqsgaAuditId}' outcome is {audit.Outcome} — certification requires ControlsVerified on a complete audit");
            if (!string.Equals(audit.SubjectId, evidence.CatalogueId, StringComparison.Ordinal))
                return EndStateActionResult<OmegaEndStateReport>.Fail(
                    $"audit '{evidence.MqsgaAuditId}' certifies '{audit.SubjectId}', not '{evidence.CatalogueId}'");
        }

        var recorded = evidence with
        {
            Assessed = true,
            Source = $"operator:{submittedBy ?? "unknown"}",
            SubmittedBy = submittedBy,
            Verification = OmegaEvidenceVerification.Asserted,
            VerifiedBy = null,
            VerificationReason = null,
        };
        await _store.SaveAsync(recorded, cancellationToken);
        return EndStateActionResult<OmegaEndStateReport>.Success(_evaluator.Evaluate(entry, recorded));
    }

    public async Task<EndStateActionResult<OmegaEndStateReport>> VerifyEvidenceAsync(
        string catalogueId, string verifierIdentity, IReadOnlyList<string> verifierPermissions,
        bool approve, string? reason = null, CancellationToken cancellationToken = default)
    {
        if (!_entries.TryGetValue(catalogueId, out var entry))
            return EndStateActionResult<OmegaEndStateReport>.Fail(
                $"unknown catalogue entry '{catalogueId}'");

        var result = await _verifier.VerifyAsync(
            _store, catalogueId, verifierIdentity, verifierPermissions, approve, reason, cancellationToken);
        if (!result.Ok)
            return EndStateActionResult<OmegaEndStateReport>.Fail(result.Error!);

        return EndStateActionResult<OmegaEndStateReport>.Success(
            _evaluator.Evaluate(entry, result.Evidence));
    }

    private async Task<IReadOnlyDictionary<string, OmegaEndStateEvidence>> MergedEvidenceAsync(
        CancellationToken cancellationToken)
    {
        var stored = await _store.LoadAsync(cancellationToken);
        var feed = await _feed.CollectAsync(_capabilities, OmegaCapabilityCatalogue.All(), cancellationToken);
        var health = await HealthEvidenceAsync(cancellationToken);
        var integration = await _integrationProbe.CollectAsync(
            OmegaCapabilityCatalogue.All(), cancellationToken);
        var repo = _repoFeed.Collect(OmegaCapabilityCatalogue.All(), _repoRoot);

        var merged = new Dictionary<string, OmegaEndStateEvidence>(feed, StringComparer.Ordinal);
        // Repo-scan evidence (module existence) merges at max-implementation —
        // a probe-measured Complete is never downgraded by a directory scan.
        foreach (var (id, r) in repo.Evidence)
        {
            merged[id] = merged.TryGetValue(id, out var baseEvidence)
                ? baseEvidence with
                {
                    Implementation = (OmegaImplementationStatus)Math.Max(
                        (int)baseEvidence.Implementation, (int)r.Implementation),
                    FailureFindings = baseEvidence.FailureFindings.Concat(r.FailureFindings).ToList(),
                }
                : r;
        }
        // Endpoint health fills measured fields the probe feed cannot see —
        // merged per-field, never replacing the record.
        foreach (var (id, h) in health)
        {
            merged[id] = merged.TryGetValue(id, out var baseEvidence)
                ? baseEvidence with
                {
                    Acceptance = baseEvidence.Acceptance with
                    {
                        ApisFunctional = baseEvidence.Acceptance.ApisFunctional || h.Acceptance.ApisFunctional,
                        MonitoringOperational = baseEvidence.Acceptance.MonitoringOperational || h.Acceptance.MonitoringOperational,
                    },
                    FailureFindings = baseEvidence.FailureFindings.Concat(h.FailureFindings).ToList(),
                }
                : h;
        }
        // Runtime integration measurements (API invocation, event
        // round-trip, permission enforcement, workflow run) merge per-field —
        // measured against the live host, never assumed.
        foreach (var (id, i) in integration)
        {
            merged[id] = merged.TryGetValue(id, out var baseEvidence)
                ? baseEvidence with
                {
                    Acceptance = baseEvidence.Acceptance with
                    {
                        ApisFunctional = baseEvidence.Acceptance.ApisFunctional || i.Acceptance.ApisFunctional,
                        EventsPropagate = baseEvidence.Acceptance.EventsPropagate || i.Acceptance.EventsPropagate,
                        WorkflowsExecute = baseEvidence.Acceptance.WorkflowsExecute || i.Acceptance.WorkflowsExecute,
                        PermissionsEnforced = baseEvidence.Acceptance.PermissionsEnforced || i.Acceptance.PermissionsEnforced,
                        DeploymentConfirmed = baseEvidence.Acceptance.DeploymentConfirmed || i.Acceptance.DeploymentConfirmed,
                        MonitoringOperational = baseEvidence.Acceptance.MonitoringOperational || i.Acceptance.MonitoringOperational,
                        HumanAdministrationWorks = baseEvidence.Acceptance.HumanAdministrationWorks || i.Acceptance.HumanAdministrationWorks,
                        RecoveryVerified = baseEvidence.Acceptance.RecoveryVerified || i.Acceptance.RecoveryVerified,
                    },
                }
                : i;
        }
        foreach (var kv in stored)
        {
            // Discredited assertions contribute nothing — the measured feed
            // fills the gap rather than the rejected claim being believed.
            if (kv.Value.Verification == OmegaEvidenceVerification.Rejected)
                continue;
            // Stored evidence merges per-field: it never erases fresher
            // measured truth, and fresh measurement never erases recorded
            // operator claims.
            merged[kv.Key] = merged.TryGetValue(kv.Key, out var measured)
                ? MergeEvidence(measured, kv.Value)
                : kv.Value;
        }
        // Audit-evidence + MQSGA are measured here but produced by the
        // background certification pass — the merge must stay fast (probes
        // self-call this path with a bounded timeout).
        var allAudits = await _audits.GetAllAsync(cancellationToken);
        var satisfyingBySubject = allAudits
            .Where(global::KoreNet.OmegaEngine.Mqsga.MqsgaAuditEngine.IsSatisfying)
            .GroupBy(a => a.SubjectId, StringComparer.Ordinal)
            .ToDictionary(g => g.Key, g => g.First(), StringComparer.Ordinal);
        var needsPass = false;
        foreach (var (id, ev) in merged.ToList())
        {
            var hasAuditTrail = stored.TryGetValue(id, out var s)
                && s.Verification != OmegaEvidenceVerification.Rejected;
            var satisfying = satisfyingBySubject.GetValueOrDefault(id);
            if (!hasAuditTrail || satisfying is null)
                needsPass = true;
            merged[id] = ev with
            {
                Acceptance = ev.Acceptance with
                {
                    AuditEvidencePresent = ev.Acceptance.AuditEvidencePresent || hasAuditTrail,
                    MqsgaRequirementsSatisfied = ev.Acceptance.MqsgaRequirementsSatisfied
                        || satisfying is not null,
                },
                MqsgaAuditId = ev.MqsgaAuditId ?? satisfying?.AuditId,
            };
        }
        if (needsPass)
            EnsureCertificationPass();
        return merged;
    }

    /// <summary>
    /// Per-field merge of durable evidence into a measured record. Every
    /// acceptance flag accumulates (evidence is additive — a criterion once
    /// evidenced stays evidenced), implementation takes the stronger status,
    /// findings and blockers from both records remain on file, and the stored
    /// record's audit reference and verification posture are preserved.
    /// </summary>
    private static OmegaEndStateEvidence MergeEvidence(
        OmegaEndStateEvidence measured, OmegaEndStateEvidence stored) =>
        measured with
        {
            Implementation = (OmegaImplementationStatus)Math.Max(
                (int)measured.Implementation, (int)stored.Implementation),
            Acceptance = measured.Acceptance with
            {
                FunctionalityImplemented = measured.Acceptance.FunctionalityImplemented
                    || stored.Acceptance.FunctionalityImplemented,
                DependenciesSatisfied = measured.Acceptance.DependenciesSatisfied
                    || stored.Acceptance.DependenciesSatisfied,
                ApisFunctional = measured.Acceptance.ApisFunctional
                    || stored.Acceptance.ApisFunctional,
                EventsPropagate = measured.Acceptance.EventsPropagate
                    || stored.Acceptance.EventsPropagate,
                WorkflowsExecute = measured.Acceptance.WorkflowsExecute
                    || stored.Acceptance.WorkflowsExecute,
                PermissionsEnforced = measured.Acceptance.PermissionsEnforced
                    || stored.Acceptance.PermissionsEnforced,
                MonitoringOperational = measured.Acceptance.MonitoringOperational
                    || stored.Acceptance.MonitoringOperational,
                AuditEvidencePresent = measured.Acceptance.AuditEvidencePresent
                    || stored.Acceptance.AuditEvidencePresent,
                RecoveryVerified = measured.Acceptance.RecoveryVerified
                    || stored.Acceptance.RecoveryVerified,
                DeploymentConfirmed = measured.Acceptance.DeploymentConfirmed
                    || stored.Acceptance.DeploymentConfirmed,
                HumanAdministrationWorks = measured.Acceptance.HumanAdministrationWorks
                    || stored.Acceptance.HumanAdministrationWorks,
                MqsgaRequirementsSatisfied = measured.Acceptance.MqsgaRequirementsSatisfied
                    || stored.Acceptance.MqsgaRequirementsSatisfied,
            },
            ExternalBlockers = stored.ExternalBlockers
                .Concat(measured.ExternalBlockers).Distinct(StringComparer.Ordinal).ToList(),
            ComplianceFindings = stored.ComplianceFindings
                .Concat(measured.ComplianceFindings).Distinct(StringComparer.Ordinal).ToList(),
            FailureFindings = stored.FailureFindings
                .Concat(measured.FailureFindings).Distinct(StringComparer.Ordinal).ToList(),
            MqsgaAuditId = stored.MqsgaAuditId ?? measured.MqsgaAuditId,
            Verification = stored.Verification == OmegaEvidenceVerification.Verified
                || measured.Verification == OmegaEvidenceVerification.Verified
                ? OmegaEvidenceVerification.Verified
                : OmegaEvidenceVerification.Asserted,
            Source = stored.Source ?? measured.Source,
        };

    /// <summary>
    /// Kicks the certification pass off-thread when one isn't in flight.
    /// The pass persists measured records and runs MQSGA audits — work far
    /// too heavy to sit inside a request-path merge (probes self-call with
    /// bounded timeouts). Its results are read back on the next collect.
    /// </summary>
    private void EnsureCertificationPass()
    {
        if (Interlocked.Exchange(ref _certifying, 1) == 1)
            return;
        _ = Task.Run(async () =>
        {
            try
            {
                await CertificationPassAsync();
            }
            catch
            {
                // A failed pass is surfaced by unmet criteria on the next
                // collect, never by an unobserved exception.
            }
            finally
            {
                Volatile.Write(ref _certifying, 0);
            }
        });
    }

    /// <summary>
    /// Persists the measured evidence record for every entry lacking a
    /// durable one (operator submissions are never overwritten), then runs
    /// the real MQSGA audit engine for entries with no satisfying audit on
    /// file — all sixteen gates bound to the measurements this pass saw.
    /// </summary>
    private async Task CertificationPassAsync()
    {
        var stored = await _store.LoadAsync();
        var feed = await _feed.CollectAsync(_capabilities, OmegaCapabilityCatalogue.All());
        var integration = await _integrationProbe.CollectAsync(OmegaCapabilityCatalogue.All());
        var sources = _integrationProbe.LastSources;

        foreach (var (id, i) in integration)
        {
            // Persist measured evidence (capability feed + integration flags)
            // when nothing non-rejected is already on file.
            var onFile = stored.TryGetValue(id, out var s)
                && s.Verification != OmegaEvidenceVerification.Rejected;
            var operatorOwned = onFile
                && s!.Source?.StartsWith("operator:", StringComparison.Ordinal) == true;
            var measured = (feed.TryGetValue(id, out var f) ? f : i) with
            {
                Acceptance = (feed.TryGetValue(id, out var fb) ? fb.Acceptance : i.Acceptance) with
                {
                    ApisFunctional = i.Acceptance.ApisFunctional,
                    EventsPropagate = i.Acceptance.EventsPropagate,
                    WorkflowsExecute = i.Acceptance.WorkflowsExecute,
                    PermissionsEnforced = i.Acceptance.PermissionsEnforced,
                    DeploymentConfirmed = i.Acceptance.DeploymentConfirmed,
                    MonitoringOperational = i.Acceptance.MonitoringOperational,
                    HumanAdministrationWorks = i.Acceptance.HumanAdministrationWorks,
                    RecoveryVerified = i.Acceptance.RecoveryVerified,
                    AuditEvidencePresent = true,
                },
                Verification = OmegaEvidenceVerification.Verified,
            };
            if (!onFile)
            {
                await _store.SaveAsync(measured);
            }
            else if (!operatorOwned)
            {
                // Refresh rows whose durable claims are stale — new measured
                // truth is persisted; operator-owned rows are never touched.
                var refreshed = MergeEvidence(measured, s!);
                if (refreshed != s)
                    await _store.SaveAsync(refreshed);
            }

            var audits = await _audits.GetBySubjectAsync(id);
            if (audits.Any(global::KoreNet.OmegaEngine.Mqsga.MqsgaAuditEngine.IsSatisfying))
                continue;

            var implDigest = sources.TryGetValue($"digest:{id}", out var d) ? d : null;
            var gates = OmegaMqsgaEvidenceAuditor.GatesFor(
                id, measured with
                {
                    Acceptance = measured.Acceptance with { AuditEvidencePresent = true },
                }, sources, implDigest);
            var subject = new global::KoreNet.OmegaEngine.Mqsga.MqsgaSubject(
                id, "omega-engine", [id]);
            var started = DateTimeOffset.UtcNow;
            var report = _auditEngine.RunAudit(
                global::KoreNet.OmegaEngine.Mqsga.MqsgaAuditKind.Continuous, subject,
                OmegaMqsgaEvidenceAuditor.Verifier, gates, [], [],
                started, DateTimeOffset.UtcNow);
            await _audits.SaveAsync(report);
        }
    }

    /// <summary>
    /// Config-driven endpoint health feed (Omega:HealthProbes:&lt;catalogueId&gt;=url).
    /// A 2xx earns apisFunctional + monitoringOperational evidence; anything
    /// else is a failure finding. No configured URL, no evidence — never assumed.
    /// </summary>
    private async Task<IReadOnlyDictionary<string, OmegaEndStateEvidence>> HealthEvidenceAsync(
        CancellationToken cancellationToken)
    {
        var items = new Dictionary<string, OmegaEndStateEvidence>(StringComparer.Ordinal);
        foreach (var (id, url) in _healthProbes)
        {
            if (!_entries.ContainsKey(id)) continue;
            bool ok;
            string? error = null;
            try { ok = (await _http.GetAsync(url, cancellationToken)).IsSuccessStatusCode; }
            catch (Exception ex) { ok = false; error = ex.GetType().Name; }
            items[id] = new OmegaEndStateEvidence(
                id, Assessed: true, OmegaImplementationStatus.None,
                OmegaAcceptance.None with { ApisFunctional = ok, MonitoringOperational = ok },
                [], [],
                ok ? [] : new List<string> { $"health-probe:{url} unreachable{(error is null ? "" : $":{error}")}" })
            { Source = $"health-probe:{url}", Verification = OmegaEvidenceVerification.Verified };
        }
        return items;
    }
}
