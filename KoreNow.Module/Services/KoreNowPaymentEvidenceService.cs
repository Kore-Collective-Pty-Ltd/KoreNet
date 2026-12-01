using System.Text.Json;
using System.Security.Cryptography;
using System.Text;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.SettlementTruth;
using KoreNet.Messaging.Abstractions;
using KoreNet.Messaging.Models;
using KoreNet.Messaging.Extensions;
using KoreNet.Messaging.ServiceBus;

namespace KoreNow.Module.Services;

public interface IKoreNowPaymentEvidenceService
{
    Task<PaymentStatus> GetStatusAsync(string paymentId, string correlationId, CancellationToken ct = default);
}

public static class KoreNowPaymentEvidenceServiceRegistration
{
    public static IServiceCollection AddKoreNowPaymentEvidence(
        this IServiceCollection services, IConfiguration configuration)
    {
        ServiceBusAuthenticationConfiguration.Resolve(configuration);
        var key = configuration["Messaging:EncryptionKey"]
            ?? Environment.GetEnvironmentVariable("MESSAGING_ENCRYPTION_KEY");
        if (string.IsNullOrWhiteSpace(key) || key.StartsWith("${", StringComparison.Ordinal)
            || key.StartsWith("#{", StringComparison.Ordinal)
            || key.StartsWith("@Microsoft.KeyVault(", StringComparison.OrdinalIgnoreCase)
            || key.StartsWith("https://", StringComparison.OrdinalIgnoreCase)
            || key.StartsWith("http://", StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("KoreNow evidence messaging requires a projected encryption key");

        services.AddKoreNetServiceBusOnly(configuration);
        services.AddHttpClient("KoreNowEvidence", client =>
        {
            client.Timeout = TimeSpan.FromSeconds(15);
            var endpoint = configuration["KORENOW_EVIDENCE_URL"]
                ?? Environment.GetEnvironmentVariable("KORENOW_EVIDENCE_URL");
            if (Uri.TryCreate(endpoint, UriKind.Absolute, out var uri) && uri.Scheme == "https")
                client.BaseAddress = new Uri(uri.AbsoluteUri.TrimEnd('/') + "/");
        }).ConfigurePrimaryHttpMessageHandler(() => new HttpClientHandler { AllowAutoRedirect = false });
        services.AddScoped<IKoreNowPaymentEvidenceService, KoreNowPaymentEvidenceService>();
        return services;
    }
}

public sealed class KoreNowPaymentEvidenceService : IKoreNowPaymentEvidenceService
{
    private readonly IHttpClientFactory _clients;
    private readonly ILickSigner _lick;
    private readonly IAuditTrail _audit;
    private readonly IEventPublisher _events;
    private readonly ILogger<KoreNowPaymentEvidenceService> _logger;

    public KoreNowPaymentEvidenceService(IHttpClientFactory clients, ILickSigner lick,
        IAuditTrail audit, IEventPublisher events, ILogger<KoreNowPaymentEvidenceService> logger)
    {
        _clients = clients;
        _lick = lick;
        _audit = audit;
        _events = events;
        _logger = logger;
    }

    public async Task<PaymentStatus> GetStatusAsync(string paymentId, string correlationId, CancellationToken ct = default)
    {
        try
        {
            ArgumentException.ThrowIfNullOrWhiteSpace(paymentId);
            ArgumentException.ThrowIfNullOrWhiteSpace(correlationId);
            var client = _clients.CreateClient("KoreNowEvidence");
            if (client.BaseAddress is not { Scheme: "https" })
                throw new InvalidOperationException("KORENOW_EVIDENCE_URL must configure an authorized HTTPS confirmation-fabric endpoint");

            using var request = new HttpRequestMessage(HttpMethod.Get,
                $"payments/{Uri.EscapeDataString(paymentId)}/convergence");
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            request.Headers.Add("X-Correlation-Id", correlationId);
            request.Headers.Add("x-lick-ts", timestamp.ToString(System.Globalization.CultureInfo.InvariantCulture));
            request.Headers.Add("x-lick-sig", _lick.Sign(string.Empty, timestamp));
            using var response = await client.SendAsync(request, ct);
            response.EnsureSuccessStatusCode();
            using var document = JsonDocument.Parse(await response.Content.ReadAsStringAsync(ct));
            var evidence = document.RootElement;
            if (evidence.GetProperty("paymentId").GetString() != paymentId)
                throw new InvalidDataException("Payment evidence identity mismatch");
            var convergence = evidence.GetProperty("convergenceState").GetString();
            if (convergence is not ("NOT_CONVERGED" or "PARTIALLY_CONVERGED" or
                "CONVERGENCE_PENDING" or "CONVERGENCE_EXCEPTION" or "DELIVERY_FINAL"))
                throw new InvalidDataException("Unknown convergence state");

            var vector = evidence.GetProperty("deliveryFinalityVector");
            string Leg(string name)
            {
                var state = vector.GetProperty(name).GetString();
                if (state is not ("PROVEN" or "REFUTED" or "UNOBSERVED" or "UNAVAILABLE" or "RESTRICTED"))
                    throw new InvalidDataException("Invalid evidence leg state");
                var detail = evidence.GetProperty("deliveryFinalityVectorDetail").GetProperty(name);
                if (detail.GetProperty("status").GetString() != state)
                    throw new InvalidDataException("Evidence leg detail mismatch");
                if (state == "PROVEN" &&
                    (string.IsNullOrWhiteSpace(detail.GetProperty("source").GetString()) ||
                     string.IsNullOrWhiteSpace(detail.GetProperty("evidenceReference").GetString())))
                    throw new InvalidDataException("Proven evidence leg has no source reference");
                return state;
            }

            var settlement = Leg("settlementFinal");
            var received = Leg("bankReceived");
            var accepted = Leg("bankAccepted");
            string[] remaining = ["bankGlPosted", "customerLedgerPosted", "visible", "available",
                "spendable", "sourceReconciled", "destinationReconciled", "endToEndReconciled"];
            var validatedRemaining = remaining.Select(Leg).ToArray();
            var allProven = validatedRemaining.Append(settlement).Append(received)
                .Append(accepted).All(state => state == "PROVEN");
            var final = evidence.GetProperty("deliveryFinal").GetBoolean();
            if (final != (convergence == "DELIVERY_FINAL") || (final && !allProven))
                throw new InvalidDataException("Contradictory delivery finality evidence");

            await _audit.LogAsync("KoreNow.PaymentEvidenceRead", new
            {
                correlationId, causationId = correlationId, paymentId,
                timestampUtc = DateTimeOffset.UtcNow, eventType = "korenow.payment.evidence.read",
                convergenceState = convergence, settlementFinal = settlement,
                bankReceived = received, bankAccepted = accepted
            });
            if (!await _events.HealthCheckAsync(ct))
                throw new InvalidOperationException("Payment evidence event transport is unavailable");
            var eventId = Convert.ToHexString(SHA256.HashData(
                Encoding.UTF8.GetBytes(paymentId + "\n" + evidence.GetRawText())));
            foreach (var topic in new[] { KoreNetTopics.LedgerEvents, KoreNetTopics.AgentSync })
            {
                await _events.PublishAsync(topic, new KoreNetEvent
                {
                    EventId = eventId, Source = "KoreNow", Topic = topic,
                    EventType = "korenow.payment.evidence.read", CorrelationId = correlationId,
                    Payload = new { paymentId, convergenceState = convergence,
                        settlementFinal = settlement, bankReceived = received, bankAccepted = accepted,
                        causationId = correlationId, timestampUtc = DateTimeOffset.UtcNow,
                        evidence = evidence.Clone() }
                }, ct);
            }

            // Truth projection: the upstream convergence document is
            // transport-reported evidence, not a settlement fact. The true
            // evidence class is the highest SettlementEvidenceClass honestly
            // supported — BeneficiaryCredit/EndToEndCompletion are never
            // minted from reported legs; they require authenticated,
            // authoritative evidence facts in the settlement-evidence
            // register (validated for payment identity + amount + currency at
            // record time).
            var projection = await KoreNowTruthGuards.EvidenceRegister
                .ProjectAsync(paymentId, ct);
            var creditVerified = projection.BeneficiaryCredited;

            bool LegProven(string name) => vector.GetProperty(name).GetString() == "PROVEN";
            var anyLegProven = settlement == "PROVEN" || received == "PROVEN" ||
                accepted == "PROVEN" || validatedRemaining.Any(s => s == "PROVEN");

            // Highest class honestly supported by PROVEN upstream legs.
            // BeneficiaryCredit / EndToEndCompletion are never derived from
            // reported legs — they come only from the evidence register.
            string ReportedLegClass()
            {
                if (LegProven("bankGlPosted") || LegProven("customerLedgerPosted") ||
                    LegProven("visible") || LegProven("available") || LegProven("spendable") ||
                    LegProven("destinationReconciled") || LegProven("endToEndReconciled"))
                    return nameof(SettlementEvidenceClass.DestinationPosting);
                if (settlement == "PROVEN" || received == "PROVEN" || accepted == "PROVEN" ||
                    LegProven("sourceReconciled"))
                    return nameof(SettlementEvidenceClass.RailSettlement);
                return nameof(SettlementEvidenceClass.TransportAck);
            }

            var evidenceClass =
                projection.EndToEndComplete ? nameof(SettlementEvidenceClass.EndToEndCompletion) :
                creditVerified ? nameof(SettlementEvidenceClass.BeneficiaryCredit) :
                !anyLegProven ? "UNOBSERVED" :
                ReportedLegClass();

            var beneficiaryCredit = creditVerified ? "VERIFIED" : "UNVERIFIED";

            return new PaymentStatus(paymentId, convergence, null, null, null, null, null,
                settlement, received, accepted, evidence.Clone(), correlationId,
                evidenceClass, beneficiaryCredit);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw;
        }
        catch (Exception ex)
        {
            _logger.LogError("KoreNow payment evidence failed; correlationId={CorrelationId}, severity=HIGH, timestampUtc={TimestampUtc}, source=KoreNow, errorType={ErrorType}",
                correlationId, DateTimeOffset.UtcNow, ex.GetType().Name);
            var error = new KoreNetEvent
            {
                Source = "KoreNow", Topic = "korenet-payment-errors",
                EventType = "korenow.payment.evidence.failed", CorrelationId = correlationId,
                Payload = new { correlationId, causationId = correlationId,
                    timestampUtc = DateTimeOffset.UtcNow, severity = "HIGH",
                    error = new { code = "PAYMENT_EVIDENCE_UNAVAILABLE", type = ex.GetType().Name } }
            };
            try
            {
                await _events.PublishAsync(error, CancellationToken.None);
            }
            finally
            {
                await _events.PublishAsync(new TeamsNotificationEvent
                {
                    Source = "KoreNow", CorrelationId = correlationId, Priority = "High",
                    Title = "KoreNow payment evidence unavailable",
                    Message = "Cannot determine payment delivery or bank acknowledgement from available evidence.",
                    Payload = error.Payload
                }, CancellationToken.None);
            }
            throw;
        }
    }
}
