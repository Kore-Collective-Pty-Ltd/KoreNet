using System.Net;
using System.Text;
using KoreNet.OmegaEngine.Cascades;
using KoreNet.OmegaEngine.EndState;
using Xunit;

namespace KoreNet.OmegaEngine.Tests;

/// <summary>
/// The integration probe measures the deployed host: each acceptance flag is
/// earned by a real HTTP/status observation or a durable event round-trip.
/// These tests pin the measured-vs-asserted boundary.
/// </summary>
public class OmegaIntegrationProbeTests
{
    private static OmegaCatalogueEntry Entry(string id) =>
        new(id, id, OmegaTier.Omega20, "scope", null, [], []);

    [Fact]
    public async Task CollectAsync_operational_probe_plus_401_earns_all_four()
    {
        var digest = new string('a', 64);
        var http = new HttpClient(new StubHandler(
            ("/omega/capabilities/OMEGA-01/probe", HttpStatusCode.OK,
                $"{{\"capabilityId\":\"OMEGA-01\",\"operational\":true,\"dataPoints\":{{}},\"findings\":[],\"evidenceDigest\":\"{digest}\"}}"),
            ("/omega/endstate/refresh", HttpStatusCode.Unauthorized, "")));

        var probe = new OmegaIntegrationProbe(http, new InMemoryCascadeStore());
        var evidence = await probe.CollectAsync([Entry("OMEGA-01")]);

        var ev = evidence["OMEGA-01"];
        Assert.True(ev.Acceptance.ApisFunctional);
        Assert.True(ev.Acceptance.WorkflowsExecute);
        Assert.True(ev.Acceptance.EventsPropagate);
        Assert.True(ev.Acceptance.PermissionsEnforced);
    }

    [Fact]
    public async Task CollectAsync_200_but_nonoperational_probe_does_not_earn_api()
    {
        var http = new HttpClient(new StubHandler(
            ("/omega/capabilities/OMEGA-02/probe", HttpStatusCode.OK,
                $"{{\"capabilityId\":\"OMEGA-02\",\"operational\":false,\"dataPoints\":{{}},\"findings\":[],\"evidenceDigest\":\"{new string('b', 64)}\"}}"),
            ("/omega/endstate/refresh", HttpStatusCode.Forbidden, "")));

        var probe = new OmegaIntegrationProbe(http, new InMemoryCascadeStore());
        var evidence = await probe.CollectAsync([Entry("OMEGA-02")]);

        Assert.False(evidence["OMEGA-02"].Acceptance.ApisFunctional);
        Assert.False(evidence["OMEGA-02"].Acceptance.WorkflowsExecute);
        Assert.True(evidence["OMEGA-02"].Acceptance.PermissionsEnforced);
    }

    [Fact]
    public async Task CollectAsync_unauthenticated_write_admitted_fails_permissions()
    {
        var http = new HttpClient(new StubHandler(
            ("/omega/capabilities/OMEGA-03/probe", HttpStatusCode.OK,
                $"{{\"capabilityId\":\"OMEGA-03\",\"operational\":true,\"dataPoints\":{{}},\"findings\":[],\"evidenceDigest\":\"{new string('c', 64)}\"}}"),
            ("/omega/endstate/refresh", HttpStatusCode.OK, "{}")));

        var probe = new OmegaIntegrationProbe(http, new InMemoryCascadeStore());
        var evidence = await probe.CollectAsync([Entry("OMEGA-03")]);

        Assert.False(evidence["OMEGA-03"].Acceptance.PermissionsEnforced);
    }

    [Fact]
    public async Task CollectAsync_no_event_store_reports_events_unmet()
    {
        var http = new HttpClient(new StubHandler(
            ("/omega/capabilities/OMEGA-04/probe", HttpStatusCode.OK,
                $"{{\"capabilityId\":\"OMEGA-04\",\"operational\":true,\"dataPoints\":{{}},\"findings\":[],\"evidenceDigest\":\"{new string('d', 64)}\"}}"),
            ("/omega/endstate/refresh", HttpStatusCode.Unauthorized, "")));

        var probe = new OmegaIntegrationProbe(http, events: null);
        var evidence = await probe.CollectAsync([Entry("OMEGA-04")]);

        Assert.False(evidence["OMEGA-04"].Acceptance.EventsPropagate);
    }

    [Fact]
    public async Task CollectAsync_unreachable_endpoint_reports_unmet_not_crash()
    {
        var http = new HttpClient(new StubHandler(
            ("/omega/capabilities/OMEGA-05/probe", HttpStatusCode.ServiceUnavailable, ""),
            ("/omega/endstate/refresh", HttpStatusCode.Unauthorized, "")));

        var probe = new OmegaIntegrationProbe(http, new InMemoryCascadeStore());
        var evidence = await probe.CollectAsync([Entry("OMEGA-05")]);

        var ev = evidence["OMEGA-05"];
        Assert.False(ev.Acceptance.ApisFunctional);
        Assert.False(ev.Acceptance.WorkflowsExecute);
        Assert.True(ev.Acceptance.EventsPropagate);
    }

    [Fact]
    public async Task CollectAsync_event_write_actually_round_trips_through_store()
    {
        var store = new RecordingCascadeStore();
        var http = new HttpClient(new StubHandler(
            ("/omega/capabilities/OMEGA-06/probe", HttpStatusCode.OK,
                $"{{\"capabilityId\":\"OMEGA-06\",\"operational\":true,\"dataPoints\":{{}},\"findings\":[],\"evidenceDigest\":\"{new string('e', 64)}\"}}"),
            ("/omega/endstate/refresh", HttpStatusCode.Unauthorized, "")));

        var probe = new OmegaIntegrationProbe(http, store);
        var evidence = await probe.CollectAsync([Entry("OMEGA-06")]);

        Assert.True(evidence["OMEGA-06"].Acceptance.EventsPropagate);
        // The probe event is durable in the store — recorded and audited,
        // not just claimed.
        Assert.Single(store.RecordedEventIds);
        Assert.StartsWith("endstate-probe-", store.RecordedEventIds[0]);
        Assert.Contains(store.AuditEntries, a =>
            a.EventId == store.RecordedEventIds[0] && a.Action == "emit");
    }

    [Fact]
    public async Task CollectAsync_lights_health_and_console_earn_operational_flags()
    {
        var http = new HttpClient(new StubHandler(
            ("/omega/capabilities/OMEGA-07/probe", HttpStatusCode.OK,
                $"{{\"capabilityId\":\"OMEGA-07\",\"operational\":true,\"dataPoints\":{{}},\"findings\":[],\"evidenceDigest\":\"{new string('f', 64)}\"}}"),
            ("/omega/endstate/refresh", HttpStatusCode.Unauthorized, ""),
            ("/omega/lights", HttpStatusCode.OK,
                "{\"converged\":false,\"total\":76,\"certified\":0,\"byState\":{\"Integrated\":76}}"),
            ("/health", HttpStatusCode.OK, "{\"status\":\"Healthy\"}"),
            ("/", HttpStatusCode.OK, "<html><script src=\"_framework/blazor.server.js\"></script></html>")));

        var probe = new OmegaIntegrationProbe(http, new InMemoryCascadeStore());
        var evidence = await probe.CollectAsync([Entry("OMEGA-07")]);

        var ev = evidence["OMEGA-07"];
        Assert.True(ev.Acceptance.MonitoringOperational);
        Assert.True(ev.Acceptance.HumanAdministrationWorks);
        Assert.Equal("monitoring:lights+health", probe.LastSources["monitoring"]);
        Assert.Equal("human-admin:console-rendered", probe.LastSources["humanAdmin"]);
    }

    /// <summary>Delegates to the real in-memory store while capturing calls.</summary>
    private sealed class RecordingCascadeStore : ICascadeStore
    {
        private readonly InMemoryCascadeStore _inner = new();
        public List<string> RecordedEventIds { get; } = [];
        public List<CascadeAuditEntry> AuditEntries { get; } = [];

        public Task<bool> TryRecordEventAsync(string eventId)
        {
            RecordedEventIds.Add(eventId);
            return _inner.TryRecordEventAsync(eventId);
        }

        public Task AppendAuditAsync(CascadeAuditEntry entry)
        {
            AuditEntries.Add(entry);
            return _inner.AppendAuditAsync(entry);
        }

        public Task DeadLetterAsync(CascadeEvent evt, CascadeStage stage, string reason) =>
            _inner.DeadLetterAsync(evt, stage, reason);
        public Task SaveRunAsync(CascadeRun run) => _inner.SaveRunAsync(run);
        public Task<CascadeRun?> GetRunAsync(string eventId) => _inner.GetRunAsync(eventId);
        public Task<IReadOnlyList<CascadeAuditEntry>> AuditTrailAsync(string eventId) =>
            _inner.AuditTrailAsync(eventId);
        public Task<IReadOnlyList<(CascadeEvent Event, CascadeStage Stage, string Reason)>> DeadLettersAsync() =>
            _inner.DeadLettersAsync();
    }

    private sealed class StubHandler : HttpMessageHandler
    {
        private readonly IReadOnlyDictionary<string, (HttpStatusCode, string)> _routes;

        public StubHandler(params (string Path, HttpStatusCode Status, string Body)[] routes) =>
            _routes = routes.ToDictionary(r => r.Path, r => (r.Status, r.Body));

        protected override Task<HttpResponseMessage> SendAsync(
            HttpRequestMessage request, CancellationToken cancellationToken)
        {
            var key = request.RequestUri!.AbsolutePath;
            if (!_routes.TryGetValue(key, out var route))
                return Task.FromResult(new HttpResponseMessage(HttpStatusCode.NotFound));
            return Task.FromResult(new HttpResponseMessage(route.Item1)
            {
                Content = new StringContent(route.Item2, Encoding.UTF8, "application/json"),
            });
        }
    }
}
