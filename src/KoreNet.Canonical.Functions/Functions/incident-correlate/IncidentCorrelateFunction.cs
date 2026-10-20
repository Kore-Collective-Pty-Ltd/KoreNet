using System.Text.Json.Nodes;
using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Incident;

/// <summary>
/// Attaches a correlation key (error fingerprint, correlationId, external ref) to an open
/// incident. Correlation is evidence gathering - it never closes or resolves the incident.
/// </summary>
public sealed class IncidentCorrelateFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "incident-correlate";

    [Function("incident-correlate")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/incident-correlate")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var incidentId = Require(body, "incidentId");
            var key = Require(body, "correlationKey");
            var record = await Store.GetAsync(IncidentCreateFunction.Kind, incidentId, ct)
                ?? throw new CanonicalRefusalException("INCIDENT_NOT_FOUND");
            if (record["state"]!.GetValue<string>() == "CLOSED")
            {
                return CanonicalOutcome.Refuse("INCIDENT_CLOSED", new { incidentId });
            }

            var correlations = (JsonArray)record["correlations"]!;
            if (correlations.Any(c => c?.GetValue<string>() == key))
            {
                return CanonicalOutcome.Ok("ALREADY_CORRELATED", new { incidentId, key });
            }

            correlations.Add(key);
            await Store.PutAsync(IncidentCreateFunction.Kind, incidentId, record, ct);
            return CanonicalOutcome.Ok("CORRELATION_ATTACHED",
                new { incidentId, key, correlationCount = correlations.Count });
        }, ct);
}
