using System.Net.Http.Json;
using KoreNet.API.Models;

namespace KoreNet.API.Services.StandardBank;

public interface IStandardBankAckPcfPublisher
{
    Task PublishAsync(StandardBankIso20022InboundAckRequest ack, string family,
        BankAckIntakeResult evidence, CancellationToken ct);
}

/// <summary>Projects matched bank status observations; no settlement or ledger posting.</summary>
public sealed class StandardBankAckPcfPublisher : IStandardBankAckPcfPublisher
{
    private readonly HttpClient _http;
    private readonly IConfiguration _config;

    public StandardBankAckPcfPublisher(HttpClient http, IConfiguration config)
    {
        _http = http;
        _config = config;
    }

    public async Task PublishAsync(StandardBankIso20022InboundAckRequest ack, string family,
        BankAckIntakeResult evidence, CancellationToken ct)
    {
        var url = _config["AckRetrieval:PcfEvidenceUrl"];
        if (!Uri.TryCreate(url, UriKind.Absolute, out var baseUrl))
            throw new InvalidOperationException("PCF endpoint is not configured on a trusted transport");
        var trustedHttp = baseUrl.Host.Equals("payment-confirmation-fabric", StringComparison.OrdinalIgnoreCase)
            || baseUrl.Host.StartsWith("payment-confirmation-fabric.", StringComparison.OrdinalIgnoreCase);
        if (baseUrl.Scheme != Uri.UriSchemeHttps && !(baseUrl.Scheme == Uri.UriSchemeHttp && trustedHttp))
            throw new InvalidOperationException("PCF endpoint is not configured on a trusted transport");

        // The PCF module can fall back to volatile memory. Refuse to send bank evidence
        // unless the live readiness response explicitly attests to its durable SQL store.
        using var ready = await _http.GetAsync(new Uri(baseUrl, "/readyz"), ct);
        ready.EnsureSuccessStatusCode();
        var readiness = await ready.Content.ReadFromJsonAsync<PcfReadiness>(cancellationToken: ct);
        if (readiness?.Store != "sql")
            throw new InvalidOperationException("PCF is not using its durable SQL evidence store");

        var uetr = Guid.Parse(ack.Uetr).ToString("D");
        var body = new
        {
            reference = new { uetr, senderBic = "SBZAZAJJ", railIdentifier = "iso20022-pacs" },
            evidenceType = family == "pacs.002" ? "Pacs002" : "BankApiStatus",
            observation = new
            {
                observationId = $"sb-{family}-{evidence.Hash}",
                observerId = "standard-bank-iso20022-webhook",
                subjectRef = uetr,
                kind = "MessageAcknowledgment",
                source = "SBZAZAJJ",
                provenanceClass = "BankOriginated",
                payloadHash = evidence.Hash,
                capturedAtUtc = DateTimeOffset.UtcNow,
                receivedAtUtc = DateTimeOffset.UtcNow,
                channel = "standard-bank-authenticated-webhook",
                rawRef = evidence.EvidenceRef
            }
        };
        using var response = await _http.PostAsJsonAsync(new Uri(baseUrl, "/payments/evidence"), body, ct);
        response.EnsureSuccessStatusCode();
    }

    private sealed record PcfReadiness(string Store);
}
