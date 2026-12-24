using System.Net;
using System.Text;
using KoreNet.API.Models.TrueLayer;
using KoreNet.API.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.API.Tests;

/// <summary>
/// Guards the payment path. The controlling rule for this repository is that a payment is
/// only ever reported as created when TrueLayer says so — never inferred, never defaulted,
/// never forced. These tests exist because the previous generation of payment code in this
/// repo returned hardcoded POSITIVE acknowledgements without performing any I/O.
/// </summary>
public class TrueLayerPaymentServiceTests
{
    private sealed class StubHandler : HttpMessageHandler
    {
        private readonly Queue<HttpResponseMessage> _responses = new();

        public List<HttpRequestMessage> Requests { get; } = [];

        public void Enqueue(HttpStatusCode status, string body) =>
            _responses.Enqueue(new HttpResponseMessage(status)
            {
                Content = new StringContent(body, Encoding.UTF8, "application/json"),
            });

        protected override Task<HttpResponseMessage> SendAsync(
            HttpRequestMessage request, CancellationToken cancellationToken)
        {
            Requests.Add(request);
            return Task.FromResult(_responses.Count > 0
                ? _responses.Dequeue()
                : new HttpResponseMessage(HttpStatusCode.InternalServerError)
                {
                    Content = new StringContent("no stubbed response"),
                });
        }
    }

    private const string TokenResponse = """{"access_token":"tok-1","expires_in":3600}""";

    private static (TrueLayerPaymentService Service, StubHandler Handler) NewService()
    {
        var ecdsa = System.Security.Cryptography.ECDsa.Create(
            System.Security.Cryptography.ECCurve.NamedCurves.nistP521);
        var config = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["OpenBanking:TrueLayer:ClientId"] = "korenet-test",
            ["OpenBanking:TrueLayer:ClientSecret"] = "secret",
            ["OpenBanking:TrueLayer:SigningPrivateKeyPem"] = ecdsa.ExportECPrivateKeyPem(),
            ["OpenBanking:TrueLayer:SigningKeyId"] = "kid-1",
        }).Build();

        var handler = new StubHandler();
        var http = new HttpClient(handler) { BaseAddress = new Uri("https://api.truelayer.com") };
        var service = new TrueLayerPaymentService(
            http, config, new TrueLayerRequestSigner(config),
            NullLogger<TrueLayerPaymentService>.Instance);
        return (service, handler);
    }

    private static TrueLayerPaymentAuthorization ValidAuthorization => new()
    {
        AuthorizationReference = "APPROVAL-1",
        RunbookId = "RB-TEST-001",
        ApprovedBy = "operator@korenet.cloud",
        CorrelationId = "corr-1",
    };

    private static TrueLayerPaymentRequest ValidRequest => new()
    {
        AmountInMinor = 10_00,
        Currency = "GBP",
        BeneficiaryName = "Acme Ltd",
        BeneficiaryAccountNumber = "12345678",
        BeneficiarySortCode = "010203",
        Reference = "INV-1",
        IdempotencyKey = "idem-1",
    };

    [Fact]
    public async Task Payment_without_authorization_is_refused()
    {
        var (service, handler) = NewService();

        await Assert.ThrowsAsync<ArgumentNullException>(
            () => service.CreatePaymentAsync(ValidRequest, null!));
        Assert.Empty(handler.Requests);
    }

    [Theory]
    [InlineData("", "RB-1", "op", "corr")]
    [InlineData("APPROVAL-1", "", "op", "corr")]
    [InlineData("APPROVAL-1", "RB-1", "", "corr")]
    [InlineData("APPROVAL-1", "RB-1", "op", "")]
    public async Task Incomplete_authorization_is_refused_before_any_network_call(
        string reference, string runbookId, string approvedBy, string correlationId)
    {
        var (service, handler) = NewService();
        var authorization = new TrueLayerPaymentAuthorization
        {
            AuthorizationReference = reference,
            RunbookId = runbookId,
            ApprovedBy = approvedBy,
            CorrelationId = correlationId,
        };

        await Assert.ThrowsAsync<InvalidOperationException>(
            () => service.CreatePaymentAsync(ValidRequest, authorization));
        Assert.Empty(handler.Requests);
    }

    [Fact]
    public async Task Missing_idempotency_key_is_refused()
    {
        var (service, handler) = NewService();
        var request = ValidRequest with { IdempotencyKey = "" };

        await Assert.ThrowsAsync<ArgumentException>(
            () => service.CreatePaymentAsync(request, ValidAuthorization));
        Assert.Empty(handler.Requests);
    }

    [Theory]
    [InlineData(0)]
    [InlineData(-1)]
    public async Task Non_positive_amount_is_refused(long amount)
    {
        var (service, handler) = NewService();
        var request = ValidRequest with { AmountInMinor = amount };

        await Assert.ThrowsAsync<ArgumentException>(
            () => service.CreatePaymentAsync(request, ValidAuthorization));
        Assert.Empty(handler.Requests);
    }

    [Fact]
    public async Task Successful_payment_returns_truelayer_own_id_and_status()
    {
        var (service, handler) = NewService();
        handler.Enqueue(HttpStatusCode.OK, TokenResponse);
        handler.Enqueue(HttpStatusCode.Created, """{"id":"pay-123","status":"authorization_required"}""");

        var result = await service.CreatePaymentAsync(ValidRequest, ValidAuthorization);

        Assert.Equal("pay-123", result.PaymentId);
        Assert.Equal("authorization_required", result.Status);
        Assert.Equal("corr-1", result.CorrelationId);
    }

    [Fact]
    public async Task Payment_request_carries_signature_and_idempotency_key()
    {
        var (service, handler) = NewService();
        handler.Enqueue(HttpStatusCode.OK, TokenResponse);
        handler.Enqueue(HttpStatusCode.Created, """{"id":"pay-123","status":"pending"}""");

        await service.CreatePaymentAsync(ValidRequest, ValidAuthorization);

        var paymentRequest = handler.Requests.Last();
        Assert.True(paymentRequest.Headers.Contains("Tl-Signature"));
        Assert.Equal("idem-1", paymentRequest.Headers.GetValues("Idempotency-Key").Single());
        var signature = paymentRequest.Headers.GetValues("Tl-Signature").Single();
        Assert.Contains("..", signature);
    }

    [Fact]
    public async Task Rejected_payment_raises_and_states_it_was_not_created()
    {
        var (service, handler) = NewService();
        handler.Enqueue(HttpStatusCode.OK, TokenResponse);
        handler.Enqueue(HttpStatusCode.BadRequest, """{"error":"invalid_beneficiary"}""");

        var ex = await Assert.ThrowsAsync<InvalidOperationException>(
            () => service.CreatePaymentAsync(ValidRequest, ValidAuthorization));

        Assert.Contains("NOT", ex.Message);
        Assert.Contains("invalid_beneficiary", ex.Message);
    }

    /// <summary>A 2xx with no id must not be read as a created payment.</summary>
    [Fact]
    public async Task Success_status_with_missing_id_is_treated_as_unknown_not_success()
    {
        var (service, handler) = NewService();
        handler.Enqueue(HttpStatusCode.OK, TokenResponse);
        handler.Enqueue(HttpStatusCode.Created, """{"status":"pending"}""");

        var ex = await Assert.ThrowsAsync<InvalidOperationException>(
            () => service.CreatePaymentAsync(ValidRequest, ValidAuthorization));

        Assert.Contains("UNKNOWN", ex.Message);
    }

    [Fact]
    public async Task Unparseable_success_body_is_treated_as_unknown()
    {
        var (service, handler) = NewService();
        handler.Enqueue(HttpStatusCode.OK, TokenResponse);
        handler.Enqueue(HttpStatusCode.Created, "not-json");

        var ex = await Assert.ThrowsAsync<InvalidOperationException>(
            () => service.CreatePaymentAsync(ValidRequest, ValidAuthorization));

        Assert.Contains("UNKNOWN", ex.Message);
    }

    [Fact]
    public async Task Failed_status_lookup_does_not_infer_success()
    {
        var (service, handler) = NewService();
        handler.Enqueue(HttpStatusCode.OK, TokenResponse);
        handler.Enqueue(HttpStatusCode.NotFound, """{"error":"not_found"}""");

        var ex = await Assert.ThrowsAsync<InvalidOperationException>(
            () => service.GetPaymentAsync("pay-123", "corr-1"));

        Assert.Contains("UNKNOWN", ex.Message);
    }

    [Fact]
    public async Task Unconfigured_signing_prevents_transmission()
    {
        var config = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["OpenBanking:TrueLayer:ClientId"] = "korenet-test",
            ["OpenBanking:TrueLayer:ClientSecret"] = "secret",
        }).Build();
        var handler = new StubHandler();
        var service = new TrueLayerPaymentService(
            new HttpClient(handler) { BaseAddress = new Uri("https://api.truelayer.com") },
            config,
            new TrueLayerRequestSigner(config),
            NullLogger<TrueLayerPaymentService>.Instance);

        await Assert.ThrowsAsync<InvalidOperationException>(
            () => service.CreatePaymentAsync(ValidRequest, ValidAuthorization));
        Assert.Empty(handler.Requests);
    }
}
