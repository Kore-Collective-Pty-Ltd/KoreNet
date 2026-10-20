using System.Net;
using System.Text;
using Common.Fabric.Compliance;
using Common.Fabric.Messaging;
using Common.Fabric.Security;
using Common.Fabric.Services;
using FluentAssertions;
using KoreSwiftNet.Module.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreSwiftNet.Module.Tests;

public sealed class PaymentConfirmationEscalationTests
{
    private const string Uetr = "12345678-1234-4234-8234-123456789abc";
    private const string CorrelationId = "correlation-123";

    [Theory]
    [InlineData("{108:MESSAGE-REF}{121:12345678-1234-4234-8234-123456789abc}", Uetr)]
    [InlineData("{108:MESSAGE-REF}", null)]
    [InlineData("{121:12345678-1234-4234-8234-123456789abc}{108:MESSAGE-REF}", Uetr)]
    public void Fin_parser_reads_uetr_only_from_block3_tag121(string headers, string? expectedUetr)
    {
        var service = new SwiftAllianceLite2Service(
            NullLogger<SwiftAllianceLite2Service>.Instance,
            Mock.Of<IKoreIdService>());
        var message = "{1:F01AAAAGB2LAXXX0000000000}{2:I103BBBBUS33XXXXN}{3:" + headers
            + "}{4:\n:20:TRANSACTION-REF\n:70:REMITTANCE\n-}";

        var result = service.ParseSwiftFinMessage(message);

        result.Uetr.Should().Be(expectedUetr);
        result.UserHeader!.Uetr.Should().Be(expectedUetr);
        result.UserHeader.MessageUserReference.Should().Be("MESSAGE-REF");
        result.ConversionMetadata.ComplianceFlags.Block3UetrPresent.Should().Be(expectedUetr != null);
        result.MessageType.Should().Be("MT103");
        result.ParsedFields!.TransactionReference.Should().Be("TRANSACTION-REF");
        result.RawMessage.Should().Be(message);
    }

    [Fact]
    public void Fin_parser_does_not_use_text_tag121_without_block3()
    {
        var service = new SwiftAllianceLite2Service(
            NullLogger<SwiftAllianceLite2Service>.Instance,
            Mock.Of<IKoreIdService>());

        var result = service.ParseSwiftFinMessage("{2:I202BBBBUS33XXXXN}{4:\n:121:" + Uetr + "\n-}");

        result.Uetr.Should().BeNull();
        result.UserHeader.Should().BeNull();
        result.ConversionMetadata.ComplianceFlags.Block3UetrPresent.Should().BeFalse();
        result.MessageType.Should().Be("MT202");
    }

    [Fact]
    public async Task Gateway_accepts_fresh_authorized_status_request_with_real_message_id()
    {
        var fixture = CreateGateway(gateEnabled: true, responseBody: "{\"messageId\":\"swift-message-1\"}");
        var request = CreateSignedRequest(fixture.Signer);

        var response = await fixture.Gateway.SendStatusRequestAsync(request);

        response.Success.Should().BeTrue();
        response.Status.Should().Be("TRANSMITTED");
        response.MessageId.Should().Be("swift-message-1");
        fixture.Handler.LastRequest.Should().NotBeNull();
        fixture.Handler.LastRequest!.Content!.Headers.GetValues("X-Non-Value-Bearing").Should().ContainSingle("true");
        fixture.Handler.LastRequest.Content.Headers.GetValues("X-LICK-Timestamp")
            .Should().ContainSingle(request.LickTimestamp!.Value.ToString());
    }

    [Fact]
    public async Task Gateway_rejects_stale_timestamp()
    {
        var fixture = CreateGateway(gateEnabled: true);
        var staleTimestamp = DateTimeOffset.UtcNow.AddMinutes(-10).ToUnixTimeSeconds();
        var request = CreateSignedRequest(fixture.Signer, staleTimestamp);

        var response = await fixture.Gateway.SendStatusRequestAsync(request);

        response.Status.Should().Be("REJECTED");
        response.ErrorMessage.Should().Contain("Invalid or stale LICK");
        fixture.Handler.LastRequest.Should().BeNull();
    }

    [Fact]
    public async Task Gateway_rejects_invalid_purpose()
    {
        var fixture = CreateGateway(gateEnabled: true);
        var request = CreateSignedRequest(fixture.Signer, purpose: "CONFIRMATION_ESCALATION_EXCEPTION");

        var response = await fixture.Gateway.SendStatusRequestAsync(request);

        response.Status.Should().Be("REJECTED");
        response.ErrorMessage.Should().Contain("Invalid purpose");
        fixture.Handler.LastRequest.Should().BeNull();
    }

    [Fact]
    public async Task Gateway_returns_not_sent_when_status_request_gate_is_disabled()
    {
        var fixture = CreateGateway(gateEnabled: false);
        var request = CreateSignedRequest(fixture.Signer);

        var response = await fixture.Gateway.SendStatusRequestAsync(request);

        response.Status.Should().Be("NOT_SENT");
        response.MessageId.Should().BeNull();
        fixture.Handler.LastRequest.Should().BeNull();
    }

    [Fact]
    public async Task Gateway_fails_closed_when_channel_omits_message_id()
    {
        var fixture = CreateGateway(gateEnabled: true, responseBody: "{}");
        var request = CreateSignedRequest(fixture.Signer);

        var response = await fixture.Gateway.SendStatusRequestAsync(request);

        response.Success.Should().BeFalse();
        response.Status.Should().Be("NOT_CONFIRMED");
        response.MessageId.Should().BeNull();
    }

    [Fact]
    public void Worker_builds_allowed_fresh_signature_over_exact_gateway_payload()
    {
        var signer = CreateSigner();
        var now = DateTimeOffset.UtcNow;
        var item = new UnconfirmedPayment
        {
            Uetr = Uetr,
            SenderBic = "AAAAGB2LXXX",
            ReceiverBic = "BBBBUS33XXX",
            CreatedAtUtc = now.AddHours(-3).UtcDateTime,
        };

        var request = SwiftConfirmationEscalationWorker.CreateStatusRequest(
            item,
            "MT199",
            CorrelationId,
            now,
            signer);

        request.Purpose.Should().Be("REQUEST_ACKNOWLEDGMENT");
        request.LickTimestamp.Should().Be(now.ToUnixTimeSeconds());
        var payload = SwiftNetStatusRequest.CreateAuthorizationPayload(CorrelationId, request.Purpose, Uetr);
        signer.Verify(payload, request.LickTimestamp!.Value, request.LickSignature!).Should().BeTrue();
    }

    [Fact]
    public async Task Canonical_source_delegates_bounded_read_and_zero_max_returns_empty()
    {
        var expected = new[] { new UnconfirmedPayment { Uetr = Uetr } };
        var reader = new Mock<ICanonicalUnconfirmedPaymentReader>();
        reader.Setup(value => value.ReadAsync(25, It.IsAny<CancellationToken>()))
            .ReturnsAsync(expected);
        var source = new CanonicalUnconfirmedConfirmationSource(reader.Object);

        var result = await source.GetUnconfirmedAsync(25, CancellationToken.None);
        var empty = await source.GetUnconfirmedAsync(0, CancellationToken.None);

        result.Should().BeEquivalentTo(expected);
        empty.Should().BeEmpty();
        reader.Verify(value => value.ReadAsync(25, It.IsAny<CancellationToken>()), Times.Once);
        reader.VerifyNoOtherCalls();
    }

    [Fact]
    public async Task Sql_source_returns_empty_when_canonical_persistence_is_not_configured()
    {
        var reader = new SqlCanonicalUnconfirmedPaymentReader(
            BuildConfiguration(new Dictionary<string, string?>()),
            NullLogger<SqlCanonicalUnconfirmedPaymentReader>.Instance);

        var result = await reader.ReadAsync(10, CancellationToken.None);

        result.Should().BeEmpty();
    }

    [Fact]
    public void Readiness_is_config_based_and_reports_missing_dependencies()
    {
        var missing = SwiftNetReadiness.Evaluate(BuildConfiguration(new Dictionary<string, string?>
        {
            ["SwiftConfirmationEscalation:Enabled"] = "true",
            ["SwiftConfirmationEscalation:MessageType"] = "MT103",
            ["SwiftNet:StatusRequestOutbound"] = "true",
        }));

        missing.Ready.Should().BeFalse();
        missing.Reasons.Should().Contain("canonical persistence is not configured");
        missing.Reasons.Should().Contain("LICK HMAC key is not configured");
        missing.Reasons.Should().Contain("confirmation escalation message type is unsupported");
        missing.Reasons.Should().Contain("status-request outbound is enabled without an endpoint");

        var ready = SwiftNetReadiness.Evaluate(BuildConfiguration(new Dictionary<string, string?>
        {
            ["SwiftConfirmationEscalation:Enabled"] = "true",
            ["SwiftConfirmationEscalation:MessageType"] = "pacs.028.001.03",
            ["KORENET_SQL_CONNECTION_STRING"] = "Host=localhost;Database=korenet_persistence",
            ["LICK:HmacKey"] = "test-key",
            ["SwiftNet:StatusRequestOutbound"] = "false",
        }));

        ready.Ready.Should().BeTrue();
        ready.StatusRequestGateEnabled.Should().BeFalse();
        ready.MessageTypeSupported.Should().BeTrue();
    }

    private static SignedGatewayFixture CreateGateway(bool gateEnabled, string responseBody = "{\"messageId\":\"unused\"}")
    {
        var signer = CreateSigner();
        var handler = new RecordingHandler(responseBody);
        var client = new HttpClient(handler);
        var httpFactory = new Mock<IHttpClientFactory>();
        httpFactory.Setup(value => value.CreateClient("SwiftNet")).Returns(client);
        var koreId = new Mock<IKoreIdService>();
        koreId.Setup(value => value.GenerateKoreId(KoreIdType.Message)).Returns("KORE-MSG-12345678-1234");
        var bus = new Mock<IMessageBus>();
        bus.Setup(value => value.PublishAsync(It.IsAny<string>(), It.IsAny<object>())).Returns(Task.CompletedTask);
        var configuration = BuildConfiguration(new Dictionary<string, string?>
        {
            ["SwiftNet:StatusRequestOutbound"] = gateEnabled.ToString(),
            ["SwiftNet:Endpoint"] = "https://swift.test/status",
            ["LICK:HmacKey"] = Convert.ToBase64String(Encoding.UTF8.GetBytes("test-signing-key")),
        });
        var gateway = new SwiftNetGatewayService(
            NullLogger<SwiftNetGatewayService>.Instance,
            koreId.Object,
            Mock.Of<IRegulatoryComplianceEngine>(),
            bus.Object,
            configuration,
            httpFactory.Object,
            signer);
        return new SignedGatewayFixture(gateway, signer, handler);
    }

    private static SwiftNetStatusRequest CreateSignedRequest(
        ILickSigner signer,
        long? timestamp = null,
        string purpose = "REQUEST_ACKNOWLEDGMENT")
    {
        var lickTimestamp = timestamp ?? DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var payload = SwiftNetStatusRequest.CreateAuthorizationPayload(CorrelationId, purpose, Uetr);
        return new SwiftNetStatusRequest
        {
            Uetr = Uetr,
            SenderBic = "AAAAGB2LXXX",
            ReceiverBic = "BBBBUS33XXX",
            MessageType = "MT199",
            Purpose = purpose,
            CorrelationId = CorrelationId,
            LickTimestamp = lickTimestamp,
            LickSignature = signer.Sign(payload, lickTimestamp),
        };
    }

    private static ILickSigner CreateSigner()
    {
        var configuration = BuildConfiguration(new Dictionary<string, string?>
        {
            ["LICK:HmacKey"] = Convert.ToBase64String(Encoding.UTF8.GetBytes("test-signing-key")),
            ["LICK:TimestampSkewSeconds"] = "120",
        });
        return new LickSigner(configuration);
    }

    private static IConfiguration BuildConfiguration(Dictionary<string, string?> values)
    {
        return new ConfigurationBuilder().AddInMemoryCollection(values).Build();
    }

    private sealed record SignedGatewayFixture(
        SwiftNetGatewayService Gateway,
        ILickSigner Signer,
        RecordingHandler Handler);

    private sealed class RecordingHandler : HttpMessageHandler
    {
        private readonly string _responseBody;

        public RecordingHandler(string responseBody)
        {
            _responseBody = responseBody;
        }

        public HttpRequestMessage? LastRequest { get; private set; }

        protected override Task<HttpResponseMessage> SendAsync(
            HttpRequestMessage request,
            CancellationToken cancellationToken)
        {
            LastRequest = request;
            return Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
            {
                Content = new StringContent(_responseBody, Encoding.UTF8, "application/json"),
            });
        }
    }
}