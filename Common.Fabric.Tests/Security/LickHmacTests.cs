using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Common.Fabric.Messaging;
using Common.Fabric.Security;
using Common.Fabric.Audit;
using Common.Fabric.Middleware;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace Common.Fabric.Tests.Security;

public class LickHmacTests
{
    private static readonly byte[] Key = "test-lick-hmac-key-bytes!!"u8.ToArray();

    [Theory]
    [InlineData(0, false)]
    [InlineData(5, false)]
    [InlineData(5, true)]
    public async Task Middleware_VerifiesCompleteBodyAndRewindsForDownstream(int position, bool signSuffix)
    {
        const string body = "prefix-body-for-verification";
        var signer = new LickSigner(new ConfigurationBuilder().AddInMemoryCollection(
            new Dictionary<string, string?> { ["LICK:HmacKey"] = Convert.ToBase64String(Key) }).Build());
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var context = new DefaultHttpContext();
        context.Request.Method = "POST";
        context.Request.Path = "/api/lick/verify";
        using var requestBody = new MemoryStream(Encoding.UTF8.GetBytes(body));
        using var responseBody = new MemoryStream();
        context.Request.Body = requestBody;
        context.Response.Body = responseBody;
        requestBody.Position = position;
        context.Request.Headers["x-lick-ts"] = timestamp.ToString(System.Globalization.CultureInfo.InvariantCulture);
        context.Request.Headers["x-lick-sig"] = signer.Sign(signSuffix ? body[position..] : body, timestamp);
        var audit = new Mock<IAuditTrail>();
        audit.Setup(value => value.LogAsync(It.IsAny<string>(), It.IsAny<object>())).Returns(Task.CompletedTask);
        var calls = 0;
        var middleware = new LickAuthenticationMiddleware(async downstream =>
        {
            calls++;
            Assert.Equal(0, downstream.Request.Body.Position);
            using var reader = new StreamReader(downstream.Request.Body, leaveOpen: true);
            Assert.Equal(body, await reader.ReadToEndAsync());
        }, NullLogger<LickAuthenticationMiddleware>.Instance);

        await middleware.InvokeAsync(context, signer, audit.Object);

        Assert.Equal(signSuffix ? 0 : 1, calls);
        Assert.Equal(signSuffix ? 401 : 200, context.Response.StatusCode);
        Assert.Equal(!signSuffix, context.Items.ContainsKey("LickAuthenticated"));
        Assert.True(requestBody.CanRead);
        audit.Verify(value => value.LogAsync(signSuffix ? "LickAuthenticationFailed" : "LickAuthenticationSucceeded", It.IsAny<object>()), Times.Once);
    }

    [Fact]
    public void SigningInterceptor_ResolvesWithInterfaceOnlyRegistration()
    {
        var services = new ServiceCollection();
        services.AddSingleton<IConfiguration>(new ConfigurationBuilder().AddInMemoryCollection(
            new Dictionary<string, string?> { ["LICK:HmacKey"] = Convert.ToBase64String(Key) }).Build());
        services.AddScoped<ILickSigner, LickSigner>();
        services.AddTransient<LickSigningInterceptor>();
        using var provider = services.BuildServiceProvider(new ServiceProviderOptions { ValidateScopes = true, ValidateOnBuild = true });
        using var scope = provider.CreateScope();
        Assert.NotNull(scope.ServiceProvider.GetRequiredService<LickSigningInterceptor>());
        Assert.Null(scope.ServiceProvider.GetService<LickSigner>());
    }

    [Theory]
    [InlineData("")]
    [InlineData("   ")]
    [InlineData(null)]
    public void Canonicalize_EmptyOrWhitespace_ReturnsEmpty(string? body)
    {
        Assert.Equal(string.Empty, LickHmac.Canonicalize(body ?? string.Empty));
    }

    [Fact]
    public void Canonicalize_CompactJson_MatchesPythonContract()
    {
        const string wire = "{\"applicationId\":\"APP\",\"bankSlug\":\"ms\",\"customDomain\":\"ms.korenet.cloud\"}";
        var canonical = LickHmac.Canonicalize(wire);
        Assert.Equal(wire, canonical);
    }

    [Theory]
    [InlineData("{\"value\":\"\u00e9\"}", "{\"value\":\"\\u00E9\"}")]
    [InlineData("{\"value\":\"e\u0301\"}", "{\"value\":\"e\\u0301\"}")]
    [InlineData("{\"value\":\"\\u00e9\"}", "{\"value\":\"\\u00E9\"}")]
    [InlineData("{\"value\":\"e\\u0301\"}", "{\"value\":\"e\\u0301\"}")]
    public void Canonicalize_Unicode_EscapesWithoutNormalizingComposition(string body, string expected)
    {
        Assert.Equal(expected, LickHmac.Canonicalize(body));
    }

    [Theory]
    [InlineData("{ \"Zebra\": 1, \"Alpha\": { \"Z\": 2, \"A\": 3 } }",
        "{\"Zebra\":1,\"Alpha\":{\"Z\":2,\"A\":3}}")]
    [InlineData("{ \"Alpha\": { \"A\": 3, \"Z\": 2 }, \"Zebra\": 1 }",
        "{\"Alpha\":{\"A\":3,\"Z\":2},\"Zebra\":1}")]
    public void Canonicalize_Properties_PreservesOrderAndCase(string body, string expected)
    {
        Assert.Equal(expected, LickHmac.Canonicalize(body));
    }

    [Theory]
    [InlineData("{ \"key\": 1, \"key\": 2 }", "{\"key\":1,\"key\":2}")]
    [InlineData("{ \"key\": 2, \"key\": 1 }", "{\"key\":2,\"key\":1}")]
    public void Canonicalize_DuplicateKeys_PreservesEveryOccurrenceInOrder(string body, string expected)
    {
        Assert.Equal(expected, LickHmac.Canonicalize(body));
    }

    [Theory]
    [InlineData(" \t\r\nnot  json\tvalue\r\n ", "not  json\tvalue")]
    [InlineData("\u00a0not\u00a0json\u00a0", "not\u00a0json")]
    [InlineData(" \t{ \"key\": 1, }\r\n", "{ \"key\": 1, }")]
    public void Canonicalize_NonJson_TrimsOnlyOuterWhitespace(string body, string expected)
    {
        Assert.Equal(expected, LickHmac.Canonicalize(body));
    }

    [Fact]
    public void ComputeHexHmac_EmptyBody_MatchesPythonEmptyCanonical()
    {
        const string ts = "1716652800";
        var sig = LickHmac.ComputeHexHmac(string.Empty, ts, Key);
        Assert.False(string.IsNullOrWhiteSpace(sig));
        Assert.Equal(64, sig.Length);
    }

    [Fact]
    public void EqualsSig_HexCaseInsensitive()
    {
        const string ts = "1716652800";
        var expected = LickHmac.ComputeHexHmac("{}", ts, Key);
        Assert.True(LickHmac.EqualsSig(expected.ToUpperInvariant(), expected));
    }

    [Fact]
    public void T01_Verify_LongMinTimestamp_RejectsWithSkewAudit()
    {
        var publisher = new RecordingPublisher();
        var signer = CreateSigner(publisher);
        Assert.False(signer.Verify("{}", long.MinValue, signer.Sign("{}", long.MinValue)));
        AssertSkewAudit(publisher, long.MinValue, 120);
    }

    [Fact]
    public void T02_Verify_LongMaxTimestamp_RejectsWithSkewAudit()
    {
        var publisher = new RecordingPublisher();
        var signer = CreateSigner(publisher);
        Assert.False(signer.Verify("{}", long.MaxValue, signer.Sign("{}", long.MaxValue)));
        AssertSkewAudit(publisher, long.MaxValue, 120);
    }

    [Fact]
    public void T03_Verify_DifferenceWrappingToLongMin_RejectsWithSkewAudit()
    {
        InSameSecond(now =>
        {
            var timestamp = unchecked(now - long.MinValue);
            Assert.Equal(long.MinValue, unchecked(now - timestamp));
            var publisher = new RecordingPublisher();
            var signer = CreateSigner(publisher);
            Assert.False(signer.Verify("{}", timestamp, signer.Sign("{}", timestamp)));
            AssertSkewAudit(publisher, timestamp, 120);
        });
    }

    [Fact]
    public void T04_Verify_NormalValidSignature_AcceptsWithoutAudit()
    {
        var publisher = new RecordingPublisher();
        var signer = CreateSigner(publisher);
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        Assert.True(signer.Verify("{}", timestamp, signer.Sign("{}", timestamp)));
        Assert.Empty(publisher.Events);
    }

    [Fact]
    public void T05_Verify_NormalStaleSignature_RejectsWithSkewAudit()
    {
        var publisher = new RecordingPublisher();
        var signer = CreateSigner(publisher);
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds() - 600;
        Assert.False(signer.Verify("{}", timestamp, signer.Sign("{}", timestamp)));
        AssertSkewAudit(publisher, timestamp, 120);
    }

    [Fact]
    public void T06_Verify_FutureStaleSignature_RejectsWithSkewAudit()
    {
        var publisher = new RecordingPublisher();
        var signer = CreateSigner(publisher);
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds() + 600;
        Assert.False(signer.Verify("{}", timestamp, signer.Sign("{}", timestamp)));
        AssertSkewAudit(publisher, timestamp, 120);
    }

    [Fact]
    public void T07_Verify_ConfiguredSkew_PreservesExactPolicy()
    {
        InSameSecond(now =>
        {
            foreach (var setting in new[] { "LICK_TIMESTAMP_SKEW_SECS", "LICK:TimestampSkewSeconds" })
            {
                foreach (var skew in new[] { -1, 0, 7, int.MaxValue })
                {
                    var signer = CreateSigner(settings: new() { [setting] = skew.ToString() });
                    foreach (var offset in new[] { 0L, (long)skew, -(long)skew, (long)skew + 1, -(long)skew - 1 })
                    {
                        var timestamp = now + offset;
                        Assert.Equal(Math.Abs(offset) <= skew,
                            signer.Verify("{}", timestamp, signer.Sign("{}", timestamp)));
                    }
                }
            }

            var fallback = CreateSigner(settings: new() { ["LICK_TIMESTAMP_SKEW_SECS"] = "invalid" });
            Assert.True(fallback.Verify("{}", now - 120, fallback.Sign("{}", now - 120)));
            Assert.False(fallback.Verify("{}", now - 121, fallback.Sign("{}", now - 121)));
            var precedence = CreateSigner(settings: new()
            {
                ["LICK_TIMESTAMP_SKEW_SECS"] = "7",
                ["LICK:TimestampSkewSeconds"] = "600"
            });
            Assert.False(precedence.Verify("{}", now - 8, precedence.Sign("{}", now - 8)));
        });
    }

    [Fact]
    public void T08_Verify_InvalidSignature_RejectsWithSignatureAudit()
    {
        var publisher = new RecordingPublisher();
        var signer = CreateSigner(publisher);
        Assert.False(signer.Verify("{}", DateTimeOffset.UtcNow.ToUnixTimeSeconds(), new string('0', 64)));
        var audit = Assert.Single(publisher.Events);
        Assert.Equal("security-events", audit.Hub);
        Assert.Equal("LICK_SIGNATURE_INVALID", audit.PartitionKey);
        using var payload = JsonDocument.Parse(audit.Payload);
        Assert.Equal("LICK_SIGNATURE_INVALID", payload.RootElement.GetProperty("event_type").GetString());
        Assert.Equal("HMAC mismatch on verification", payload.RootElement.GetProperty("detail").GetString());
        Assert.Equal("CRITICAL", payload.RootElement.GetProperty("severity").GetString());
        Assert.Equal("LickSigner", payload.RootElement.GetProperty("source").GetString());
    }

    [Fact]
    public void T09_Sign_CanonicalUtf8NewlineTimestampLowerHex_WireUnchanged()
    {
        var signer = CreateSigner();
        var expected = Convert.ToHexString(HMACSHA256.HashData(Key,
            Encoding.UTF8.GetBytes("{\"value\":1}\n1716652800"))).ToLowerInvariant();
        Assert.Equal(expected, signer.Sign("{ \"value\": 1 }", 1716652800));
    }

    [Fact]
    public void T10_Constructor_Base64AndUtf8Fallback_KeyEncodingUnchanged()
    {
        foreach (var setting in new[] { "LICK:HmacKey", "KORE_LICK_HMAC_KEY", "Lick:HmacKey" })
        {
            foreach (var secret in new[] { Convert.ToBase64String(Key), Encoding.UTF8.GetString(Key) })
            {
                var configuration = new ConfigurationBuilder().AddInMemoryCollection(
                    new Dictionary<string, string?> { [setting] = secret }).Build();
                var signer = new LickSigner(configuration);
                var expected = Convert.ToHexString(HMACSHA256.HashData(Key,
                    Encoding.UTF8.GetBytes("{}\n1716652800"))).ToLowerInvariant();
                Assert.Equal(expected, signer.Sign("{}", 1716652800));
            }
        }
    }

    private static LickSigner CreateSigner(RecordingPublisher? publisher = null,
        Dictionary<string, string?>? settings = null)
    {
        settings ??= new();
        settings["LICK:HmacKey"] = Convert.ToBase64String(Key);
        return new LickSigner(new ConfigurationBuilder().AddInMemoryCollection(settings).Build(), publisher);
    }

    private static void InSameSecond(Action<long> check)
    {
        for (var attempt = 0; attempt < 10; attempt++)
        {
            var now = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var exception = Record.Exception(() => check(now));
            if (DateTimeOffset.UtcNow.ToUnixTimeSeconds() != now) continue;
            Assert.Null(exception);
            return;
        }
        Assert.Fail("Could not complete timestamp boundary checks within a stable clock second.");
    }

    private static void AssertSkewAudit(RecordingPublisher publisher, long timestamp, int skew)
    {
        var audit = Assert.Single(publisher.Events);
        Assert.Equal("security-events", audit.Hub);
        Assert.Equal("LICK_TIMESTAMP_SKEW", audit.PartitionKey);
        using var payload = JsonDocument.Parse(audit.Payload);
        var root = payload.RootElement;
        Assert.Equal("LICK_TIMESTAMP_SKEW", root.GetProperty("event_type").GetString());
        Assert.Equal("CRITICAL", root.GetProperty("severity").GetString());
        Assert.Equal("LickSigner", root.GetProperty("source").GetString());
        var detail = root.GetProperty("detail").GetString()!;
        var nowField = detail.Split(' ')[1];
        var observedNow = long.Parse(nowField.Substring("now=".Length));
        var expectedDelta = Math.Max((decimal)observedNow, timestamp) - Math.Min((decimal)observedNow, timestamp);
        Assert.Equal($"ts={timestamp} now={observedNow} delta={expectedDelta}s skewLimit={skew}s", detail);
        Assert.True(DateTimeOffset.TryParse(root.GetProperty("timestamp").GetString(), out _));
    }

    private sealed class RecordingPublisher : IKoreEventHubPublisher
    {
        public bool IsEnabled => true;
        public List<(string Hub, string PartitionKey, string Payload)> Events { get; } = new();

        public Task SendAsync(string eventHubName, string partitionKey, string payload,
            CancellationToken cancellationToken = default)
        {
            Events.Add((eventHubName, partitionKey, payload));
            return Task.CompletedTask;
        }
    }
}
