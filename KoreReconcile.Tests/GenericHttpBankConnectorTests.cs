using System.Globalization;
using System.Net;
using System.Text;
using KoreReconcile.Services.Connectors;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace KoreReconcile.Tests
{
    public class GenericHttpBankConnectorTests
    {
        private const string Identifier = "local-test-reference";
        private const int ResponseLimit = 1024 * 1024;

        [Theory]
        [InlineData("fr-FR")]
        [InlineData("de-DE")]
        public async Task AmountQueries_PreserveExactInvariantDecimals(string culture)
        {
            var previous = CultureInfo.CurrentCulture;
            try
            {
                CultureInfo.CurrentCulture = CultureInfo.GetCultureInfo(culture);
                using var fixture = new Fixture();
                fixture.Config.NostroEndpoint!.Path = "nostro/{uetr}?amount={amount}&currency={currency}";
                fixture.Config.InboundVisibilityEndpoint!.Path = "inbound/{uetr}?amount={amount}&currency={currency}";
                fixture.Enqueue("{\"debitConfirmed\":true,\"amount\":1234.56789}");
                fixture.Enqueue("{\"visible\":true,\"credited\":true,\"amount\":1234.56789}");

                var nostro = await fixture.Connector.GetNostroStatusAsync(Identifier, 1234.56789m, "ZAR");
                var inbound = await fixture.Connector.GetInboundVisibilityAsync(Identifier, 1234.56789m, "ZAR");

                Assert.True(nostro.Success);
                Assert.True(inbound.Success);
                Assert.Equal(1234.56789m, nostro.DebitAmount);
                Assert.Equal(1234.56789m, inbound.CreditAmount);
                Assert.All(fixture.Handler.Requests, request =>
                {
                    Assert.Equal(HttpMethod.Get, request.Method);
                    Assert.Contains("amount=1234.56789&currency=ZAR", request.RequestUri!.Query);
                    Assert.Null(request.Content);
                });
            }
            finally
            {
                CultureInfo.CurrentCulture = previous;
            }
        }

        [Fact]
        public async Task NegativeEvidence_IsSuccessfulAndMissingEvidenceStaysMissing()
        {
            using var fixture = new Fixture();
            fixture.Enqueue("{\"ackReceived\":false}");
            fixture.Enqueue("{\"debitConfirmed\":false}");
            fixture.Enqueue("{\"status\":\"RJCT\",\"onHold\":false}");
            fixture.Enqueue("{\"visible\":false,\"credited\":false}");

            var ack = await fixture.Connector.GetAckStatusAsync(Identifier);
            var nostro = await fixture.Connector.GetNostroStatusAsync(Identifier, 1m, "ZAR");
            var gpi = await fixture.Connector.GetGpiStatusAsync(Identifier);
            var inbound = await fixture.Connector.GetInboundVisibilityAsync(Identifier, 1m, "ZAR");

            Assert.True(ack.Success);
            Assert.False(ack.AckReceived);
            Assert.Null(ack.AckTimestamp);
            Assert.Null(ack.AckReference);
            Assert.True(nostro.Success);
            Assert.False(nostro.DebitConfirmed);
            Assert.Null(nostro.DebitAmount);
            Assert.Null(nostro.ObservedUetr);
            Assert.True(gpi.Success);
            Assert.Equal("RJCT", gpi.GpiStatus);
            Assert.False(gpi.CorrespondentHold);
            Assert.Null(gpi.SettledAmount);
            Assert.Null(gpi.Legs);
            Assert.True(inbound.Success);
            Assert.False(inbound.InboundVisible);
            Assert.False(inbound.CreditPosted);
            Assert.Null(inbound.CreditTimestamp);
            Assert.Null(inbound.CreditAmount);
            Assert.Null(inbound.ErrorCode);
        }

        [Theory]
        [InlineData("")]
        [InlineData("not json")]
        [InlineData("null")]
        [InlineData("[]")]
        [InlineData("true")]
        [InlineData("{}")]
        [InlineData("{\"ackReceived\":null}")]
        [InlineData("{\"ackReceived\":\"true\"}")]
        [InlineData("{\"ackReceived\":1}")]
        [InlineData("{\"ackReceived\":{}}")]
        [InlineData("{\"ackReceived\":true,\"ackReference\":123}")]
        [InlineData("{\"ackReceived\":true,\"ackTimestamp\":\"yesterday\"}")]
        [InlineData("{\"ackReceived\":true,\"ackTimestamp\":12}")]
        public async Task Ack_InvalidResponseNeverBecomesEvidence(string json)
        {
            using var fixture = new Fixture();
            var content = fixture.Enqueue(json);
            var result = await fixture.Connector.GetAckStatusAsync(Identifier);
            Assert.False(result.Success);
            Assert.False(result.AckReceived);
            Assert.Equal("INVALID_RESPONSE", result.ErrorCode);
            Assert.Null(result.RawPayload);
            Assert.Null(result.ParsedFields);
            Assert.True(content.Disposed);
        }

        [Theory]
        [InlineData("{}")]
        [InlineData("{\"debitConfirmed\":\"false\"}")]
        [InlineData("{\"debitConfirmed\":true,\"amount\":\"1.00\"}")]
        [InlineData("{\"debitConfirmed\":true,\"amount\":1.00000000000000000000000000001}")]
        [InlineData("{\"debitConfirmed\":true,\"amount\":1e-29}")]
        [InlineData("{\"debitConfirmed\":true,\"amount\":79228162514264337593543950336}")]
        [InlineData("{\"debitConfirmed\":true,\"currency\":false}")]
        public async Task Nostro_RejectsMissingPrimaryAndInexactAmounts(string json)
        {
            using var fixture = new Fixture();
            fixture.Enqueue(json);
            var result = await fixture.Connector.GetNostroStatusAsync(Identifier, 1m, "ZAR");
            Assert.False(result.Success);
            Assert.Equal("INVALID_RESPONSE", result.ErrorCode);
            Assert.Null(result.DebitAmount);
            Assert.False(result.DebitConfirmed);
        }

        [Theory]
        [InlineData("1.2300e2", "123")]
        [InlineData("0.0000000000000000000000000001", "0.0000000000000000000000000001")]
        [InlineData("79228162514264337593543950335", "79228162514264337593543950335")]
        [InlineData("-0.000", "0")]
        public async Task Nostro_ExactRepresentableNumbersArePreserved(string number, string expected)
        {
            using var fixture = new Fixture();
            fixture.Enqueue("{\"debitConfirmed\":true,\"amount\":" + number + "}");
            var result = await fixture.Connector.GetNostroStatusAsync(Identifier, 1m, "ZAR");
            Assert.True(result.Success);
            Assert.Equal(decimal.Parse(expected, CultureInfo.InvariantCulture), result.DebitAmount);
        }

        [Theory]
        [InlineData("{}")]
        [InlineData("{\"status\":null,\"onHold\":false}")]
        [InlineData("{\"status\":\" \",\"onHold\":false}")]
        [InlineData("{\"status\":42,\"onHold\":false}")]
        [InlineData("{\"status\":\"ACSP\"}")]
        [InlineData("{\"status\":\"ACSP\",\"onHold\":null}")]
        [InlineData("{\"status\":\"ACSP\",\"onHold\":0}")]
        [InlineData("{\"status\":\"ACSP\",\"onHold\":\"false\"}")]
        [InlineData("{\"status\":\"ACSP\",\"onHold\":false,\"legs\":{}}")]
        [InlineData("{\"status\":\"ACSP\",\"onHold\":false,\"legs\":null}")]
        [InlineData("{\"status\":\"ACSP\",\"onHold\":false,\"legs\":[null]}")]
        [InlineData("{\"status\":\"ACSP\",\"onHold\":false,\"legs\":[{\"amount\":\"10\"}]}")]
        public async Task Gpi_RejectsMissingStatusAndMalformedLegs(string json)
        {
            using var fixture = new Fixture();
            fixture.Enqueue(json);
            var result = await fixture.Connector.GetGpiStatusAsync(Identifier);
            Assert.False(result.Success);
            Assert.Equal("INVALID_RESPONSE", result.ErrorCode);
            Assert.Null(result.GpiStatus);
        }

        [Theory]
        [InlineData("2026-09-13T10:20:30.12345678Z")]
        [InlineData("2026-09-13T10:20:30.12345670+02:00")]
        [InlineData("2026-09-13T10:20:30")]
        [InlineData("2026-09-13T10:20:30.1234567")]
        [InlineData("2026-09-13T10:20:30-00:00")]
        [InlineData("2026-09-13")]
        [InlineData("0001-01-01T00:00:00+01:00")]
        [InlineData("9999-12-31T23:59:59-01:00")]
        public async Task Timestamps_RejectLossyOrUnresolvedInstantsAcrossAllFields(string timestamp)
        {
            using var fixture = new Fixture();
            fixture.Config.MessageAckEndpoint!.ResponseMapping = new() { ["ackTimestamp"] = "data.time" };
            fixture.Enqueue("{\"ackReceived\":true,\"data\":{\"time\":\"" + timestamp + "\"}}");
            fixture.Enqueue("{\"debitConfirmed\":true,\"debitTimestamp\":\"" + timestamp + "\"}");
            Assert.Equal("INVALID_RESPONSE", (await fixture.Connector.GetAckStatusAsync(Identifier)).ErrorCode);
            Assert.Equal("INVALID_RESPONSE", (await fixture.Connector.GetNostroStatusAsync(Identifier, 1m, "ZAR")).ErrorCode);
            foreach (var field in new[] { "lastUpdate", "settledAt" })
            {
                fixture.Enqueue("{\"status\":\"ACSP\",\"onHold\":false,\"" + field + "\":\"" + timestamp + "\"}");
                Assert.Equal("INVALID_RESPONSE", (await fixture.Connector.GetGpiStatusAsync(Identifier)).ErrorCode);
            }
            fixture.Enqueue("{\"status\":\"ACSP\",\"onHold\":false,\"legs\":[{\"timestamp\":\"" + timestamp + "\"}]}");
            Assert.Equal("INVALID_RESPONSE", (await fixture.Connector.GetGpiStatusAsync(Identifier)).ErrorCode);
            foreach (var field in new[] { "visibleAt", "creditedAt" })
            {
                fixture.Enqueue("{\"visible\":true,\"credited\":true,\"" + field + "\":\"" + timestamp + "\"}");
                Assert.Equal("INVALID_RESPONSE", (await fixture.Connector.GetInboundVisibilityAsync(Identifier, 1m, "ZAR")).ErrorCode);
            }
        }

        [Theory]
        [InlineData("2026-09-13T10:20:30.1234567Z", 1234567)]
        [InlineData("2026-09-13T12:20:30.1234567+02:00", 1234567)]
        [InlineData("2026-09-13T04:50:30.1234567-05:30", 1234567)]
        [InlineData("2026-09-13T10:20:30Z", 0)]
        [InlineData("2026-09-13T10:20:30+00:00", 0)]
        public async Task Timestamps_PreserveExactUtcTicksAcrossAllFields(string timestamp, int fractionalTicks)
        {
            using var fixture = new Fixture();
            fixture.Config.MessageAckEndpoint!.ResponseMapping = new() { ["ackTimestamp"] = "data.time" };
            fixture.Enqueue("{\"ackReceived\":false,\"data\":{\"time\":\"" + timestamp + "\"}}");
            fixture.Enqueue("{\"debitConfirmed\":false,\"debitTimestamp\":\"" + timestamp + "\"}");
            fixture.Enqueue("{\"status\":\"ACSP\",\"onHold\":false,\"lastUpdate\":\"" + timestamp + "\",\"settledAt\":\"" + timestamp + "\",\"legs\":[{\"timestamp\":\"" + timestamp + "\"}]}");
            fixture.Enqueue("{\"visible\":false,\"credited\":false,\"visibleAt\":\"" + timestamp + "\",\"creditedAt\":\"" + timestamp + "\"}");
            var ack = await fixture.Connector.GetAckStatusAsync(Identifier);
            var nostro = await fixture.Connector.GetNostroStatusAsync(Identifier, 1m, "ZAR");
            var gpi = await fixture.Connector.GetGpiStatusAsync(Identifier);
            var inbound = await fixture.Connector.GetInboundVisibilityAsync(Identifier, 1m, "ZAR");
            Assert.True(ack.Success);
            Assert.True(nostro.Success);
            Assert.True(gpi.Success);
            Assert.True(inbound.Success);
            var expected = new DateTime(2026, 9, 13, 10, 20, 30, DateTimeKind.Utc).AddTicks(fractionalTicks);
            Assert.All(new[] { ack.AckTimestamp, nostro.DebitTimestamp, gpi.LastUpdateTimestamp, gpi.SettledTimestamp,
                Assert.Single(gpi.Legs!).Timestamp, inbound.InboundTimestamp, inbound.CreditTimestamp }, actual =>
            {
                Assert.NotNull(actual);
                Assert.Equal(expected.Ticks, actual.Value.Ticks);
                Assert.Equal(DateTimeKind.Utc, actual.Value.Kind);
            });
            Assert.Equal(timestamp, ack.ParsedFields!["data.time"]);
        }

        [Theory]
        [InlineData("legs", "{\"data\":{\"steps\":[{\"bic\":\"mapped-bank\",\"amount\":1.2300}]}}")]
        [InlineData("paymentLegs", "{\"data\":{\"steps\":[{\"bic\":\"mapped-bank\",\"amount\":1.2300}]}}")]
        [InlineData("legs", "{\"paymentLegs\":[{\"bic\":\"mapped-bank\",\"amount\":1.2300}]}")]
        public async Task Gpi_LegsSupportMappedPathsAndFallback(string mappingKey, string fields)
        {
            using var fixture = new Fixture();
            fixture.Config.GpiEndpoint!.ResponseMapping = new() { [mappingKey] = "data.steps", ["correspondentHold"] = "hold.active" };
            fixture.Enqueue("{\"status\":\"ACSP\",\"hold\":{\"active\":false}," + fields[1..]);
            var result = await fixture.Connector.GetGpiStatusAsync(Identifier);
            Assert.True(result.Success);
            Assert.False(result.CorrespondentHold);
            var leg = Assert.Single(result.Legs!);
            Assert.Equal(1, leg.LegNumber);
            Assert.Equal("mapped-bank", leg.BankCode);
            Assert.Equal(1.23m, leg.Amount);
        }

        [Theory]
        [InlineData("{\"data\":{\"steps\":[{\"bankCode\":\"primary\"}]},\"paymentLegs\":[{\"bankCode\":\"fallback\"}]}", 1)]
        [InlineData("{\"data\":{\"steps\":[]},\"paymentLegs\":[{\"bankCode\":\"fallback\"}]}", 0)]
        public async Task Gpi_MappedLegsTakePrecedenceEvenWhenEmpty(string fields, int expectedCount)
        {
            using var fixture = new Fixture();
            fixture.Config.GpiEndpoint!.ResponseMapping = new() { ["legs"] = "data.steps" };
            fixture.Enqueue("{\"status\":\"ACSP\",\"onHold\":true," + fields[1..]);
            var result = await fixture.Connector.GetGpiStatusAsync(Identifier);
            Assert.True(result.Success);
            Assert.True(result.CorrespondentHold);
            Assert.Equal(expectedCount, result.Legs!.Count);
            if (expectedCount != 0) Assert.Equal("primary", Assert.Single(result.Legs).BankCode);
        }

        [Theory]
        [InlineData("{\"data\":[]}")]
        [InlineData("{\"data\":null}")]
        [InlineData("{\"data\":{\"steps\":null},\"paymentLegs\":[]}")]
        [InlineData("{\"data\":{\"steps\":{}},\"paymentLegs\":[]}")]
        [InlineData("{\"data\":{\"steps\":[null]}}")]
        [InlineData("{\"data\":{\"steps\":[false]}}")]
        [InlineData("{\"data\":{\"steps\":[{\"amount\":1e-29}]}}")]
        [InlineData("{\"data\":{\"steps\":[]},\"paymentLegs\":null}")]
        [InlineData("{\"data\":{\"steps\":[]},\"paymentLegs\":{}}")]
        [InlineData("{\"data\":{\"steps\":[]},\"paymentLegs\":[null]}")]
        [InlineData("{\"data\":{\"steps\":[]},\"paymentLegs\":[{\"amount\":\"1\"}]}")]
        public async Task Gpi_MalformedMappedOrFallbackLegsCannotBeHidden(string fields)
        {
            using var fixture = new Fixture();
            fixture.Config.GpiEndpoint!.ResponseMapping = new() { ["legs"] = "data.steps" };
            fixture.Enqueue("{\"status\":\"ACSP\",\"onHold\":false," + fields[1..]);
            var result = await fixture.Connector.GetGpiStatusAsync(Identifier);
            Assert.False(result.Success);
            Assert.Equal("INVALID_RESPONSE", result.ErrorCode);
            Assert.Null(result.Legs);
            Assert.Null(result.RawPayload);
        }

        [Theory]
        [InlineData("{}")]
        [InlineData("{\"visible\":false}")]
        [InlineData("{\"credited\":false}")]
        [InlineData("{\"visible\":null,\"credited\":false}")]
        [InlineData("{\"visible\":false,\"credited\":\"true\"}")]
        [InlineData("{\"visible\":true,\"credited\":true,\"amount\":\"1\"}")]
        public async Task Inbound_RequiresBothTypedPrimaryFields(string json)
        {
            using var fixture = new Fixture();
            fixture.Enqueue(json);
            var result = await fixture.Connector.GetInboundVisibilityAsync(Identifier, 1m, "ZAR");
            Assert.False(result.Success);
            Assert.Equal("INVALID_RESPONSE", result.ErrorCode);
            Assert.False(result.CreditPosted);
        }

        [Fact]
        public async Task Mappings_UseExistingDottedPathsAndRejectWrongIntermediateTypes()
        {
            using var fixture = new Fixture();
            fixture.Config.MessageAckEndpoint!.ResponseMapping = new() { ["ackReceived"] = "data.ack", ["ackReference"] = "data.reference" };
            fixture.Enqueue("{\"data\":{\"ack\":false,\"reference\":\"bank-ref\"}}");
            fixture.Enqueue("{\"data\":[]}");
            fixture.Enqueue("{\"data\":{\"ack\":false,\"reference\":[]}}");
            var valid = await fixture.Connector.GetAckStatusAsync(Identifier);
            Assert.True(valid.Success);
            Assert.False(valid.AckReceived);
            Assert.Equal("bank-ref", valid.AckReference);
            Assert.False((await fixture.Connector.GetAckStatusAsync(Identifier)).Success);
            Assert.False((await fixture.Connector.GetAckStatusAsync(Identifier)).Success);
        }

        [Fact]
        public async Task Interpolations_AreEscapedUnderConfiguredBasePath()
        {
            using var fixture = new Fixture();
            const string value = "id /?&other=value#fragment%";
            const string currency = "ZAR&extra=1";
            var escaped = Uri.EscapeDataString(value);
            fixture.Config.MessageAckEndpoint!.Path = "/ack/{uetr}?ref={uetr}";
            fixture.Config.NostroEndpoint!.Path = "nostro/{nostroRef}?ref={nostroRef}";
            fixture.Config.GpiEndpoint!.Path = "gpi/{uetr}";
            fixture.Config.InboundVisibilityEndpoint!.Path = "inbound/{uetr}?currency={currency}&amount={amount}";
            fixture.Enqueue("{\"ackReceived\":false}");
            fixture.Enqueue("{\"debitConfirmed\":false}");
            fixture.Enqueue("{\"status\":\"ACSP\",\"onHold\":false}");
            fixture.Enqueue("{\"visible\":false,\"credited\":false}");

            Assert.True((await fixture.Connector.GetAckStatusAsync(value)).Success);
            var nostro = await fixture.Connector.GetNostroStatusByReferenceAsync(value);
            Assert.True(nostro.Success);
            Assert.Null(nostro.NostroReference);
            Assert.True((await fixture.Connector.GetGpiStatusAsync(value)).Success);
            Assert.True((await fixture.Connector.GetInboundVisibilityAsync(value, 1.234m, currency)).Success);
            Assert.Equal("https://bank.example/approved/ack/" + escaped + "?ref=" + escaped, fixture.Handler.Requests[0].RequestUri!.AbsoluteUri);
            Assert.Contains("nostro/" + escaped + "?ref=" + escaped, fixture.Handler.Requests[1].RequestUri!.AbsoluteUri);
            Assert.Contains("gpi/" + escaped, fixture.Handler.Requests[2].RequestUri!.AbsoluteUri);
            Assert.Contains("currency=" + Uri.EscapeDataString(currency) + "&amount=1.234", fixture.Handler.Requests[3].RequestUri!.Query);
        }

        [Theory]
        [InlineData("POST")]
        [InlineData("PUT")]
        [InlineData("DELETE")]
        [InlineData("PATCH")]
        [InlineData("HEAD")]
        public async Task AllEndpoints_RejectNonGetBeforeTransport(string method)
        {
            using var fixture = new Fixture();
            fixture.Config.MessageAckEndpoint!.Method = method;
            fixture.Config.NostroEndpoint!.Method = method;
            fixture.Config.GpiEndpoint!.Method = method;
            fixture.Config.InboundVisibilityEndpoint!.Method = method;
            Assert.Equal("INVALID_CONFIGURATION", (await fixture.Connector.GetAckStatusAsync(Identifier)).ErrorCode);
            Assert.Equal("INVALID_CONFIGURATION", (await fixture.Connector.GetNostroStatusAsync(Identifier, 1m, "ZAR")).ErrorCode);
            Assert.Equal("INVALID_CONFIGURATION", (await fixture.Connector.GetNostroStatusByReferenceAsync(Identifier)).ErrorCode);
            Assert.Equal("INVALID_CONFIGURATION", (await fixture.Connector.GetGpiStatusAsync(Identifier)).ErrorCode);
            Assert.Equal("INVALID_CONFIGURATION", (await fixture.Connector.GetInboundVisibilityAsync(Identifier, 1m, "ZAR")).ErrorCode);
            Assert.Empty(fixture.Handler.Requests);
        }

        [Fact]
        public async Task DisabledConnector_DoesNotSendAnyRequestIncludingHealthAndBatches()
        {
            using var fixture = new Fixture();
            fixture.Config.Enabled = false;
            Assert.False(await fixture.Connector.TestConnectionAsync());
            Assert.Equal("DISABLED", (await fixture.Connector.GetAckStatusAsync(Identifier)).ErrorCode);
            Assert.Equal("DISABLED", (await fixture.Connector.GetNostroStatusAsync(Identifier, 1m, "ZAR")).ErrorCode);
            Assert.Equal("DISABLED", (await fixture.Connector.GetNostroStatusByReferenceAsync(Identifier)).ErrorCode);
            Assert.Equal("DISABLED", (await fixture.Connector.GetGpiStatusAsync(Identifier)).ErrorCode);
            Assert.Equal("DISABLED", (await fixture.Connector.GetInboundVisibilityAsync(Identifier, 1m, "ZAR")).ErrorCode);
            Assert.False(Assert.Single(await fixture.Connector.GetAckStatusBatchAsync(new[] { Identifier })).Success);
            Assert.False(Assert.Single(await fixture.Connector.GetGpiStatusBatchAsync(new[] { Identifier })).Success);
            Assert.False(Assert.Single(await fixture.Connector.GetNostroStatusBatchAsync(new[] { new NostroQuery() })).Success);
            Assert.False(Assert.Single(await fixture.Connector.GetInboundVisibilityBatchAsync(new[] { new InboundVisibilityQuery() })).Success);
            Assert.Empty(fixture.Handler.Requests);
        }

        [Theory]
        [InlineData("https://bank.example/approved/", "https://other.example/ack")]
        [InlineData("https://bank.example/approved/", "https://bank.example/ack")]
        [InlineData("https://bank.example/approved/", "//other.example/ack")]
        [InlineData("https://bank.example/approved/", "\\\\other.example\\ack")]
        [InlineData("https://bank.example/approved/", "ack#fragment")]
        [InlineData("https://bank.example/approved/", "../ack")]
        [InlineData("https://bank.example/approved/", "%2e%2e/ack")]
        [InlineData("https://bank.example/approved/", "ack/{unknown}")]
        [InlineData("http://bank.example/", "ack")]
        [InlineData("https://user:password@bank.example/", "ack")]
        [InlineData("https://bank.example/#fragment", "ack")]
        [InlineData("https://bank.example/?query=1", "ack")]
        public async Task InvalidOriginOrPath_IsRejectedBeforeTransport(string baseUrl, string path)
        {
            using var fixture = new Fixture();
            fixture.Config.BaseUrl = baseUrl;
            fixture.Config.MessageAckEndpoint!.Path = path;
            Assert.Equal("INVALID_CONFIGURATION", (await fixture.Connector.GetAckStatusAsync(Identifier)).ErrorCode);
            Assert.Empty(fixture.Handler.Requests);
        }

        [Fact]
        public async Task MissingEndpoint_ReportsNotConfigured()
        {
            using var fixture = new Fixture();
            fixture.Config.MessageAckEndpoint = null;
            Assert.Equal("NOT_CONFIGURED", (await fixture.Connector.GetAckStatusAsync(Identifier)).ErrorCode);
            Assert.Empty(fixture.Handler.Requests);
        }

        [Theory]
        [InlineData("Host")]
        [InlineData("X-HTTP-Method-Override")]
        [InlineData("X-HTTP-Method")]
        [InlineData("X-Method-Override")]
        public async Task RequestOverrides_AreRejectedBeforeTransport(string header)
        {
            using var fixture = new Fixture();
            fixture.Config.CustomHeaders = new() { [header] = "POST" };
            Assert.False((await fixture.Connector.GetAckStatusAsync(Identifier)).Success);
            Assert.Empty(fixture.Handler.Requests);
        }

        [Fact]
        public async Task InvalidUtf8_IsRejectedWithoutEvidence()
        {
            using var fixture = new Fixture();
            fixture.Handler.Reply = (request, token) => Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
            {
                Content = new ByteArrayContent(new byte[] { 0xff, 0xfe, 0xff })
            });
            var result = await fixture.Connector.GetAckStatusAsync(Identifier);
            Assert.False(result.Success);
            Assert.Equal("INVALID_RESPONSE", result.ErrorCode);
            Assert.Null(result.RawPayload);
        }

        [Fact]
        public async Task RetryThenSuccess_DisposesFailedAndSuccessfulResponses()
        {
            using var fixture = new Fixture(config => config.RetryCount = 1);
            var failed = fixture.Enqueue("unavailable", HttpStatusCode.ServiceUnavailable);
            var success = fixture.Enqueue("{\"ackReceived\":false}");
            var result = await fixture.Connector.GetAckStatusAsync(Identifier);
            Assert.True(result.Success);
            Assert.False(result.AckReceived);
            Assert.Equal(2, fixture.Handler.Requests.Count);
            Assert.True(failed.Disposed);
            Assert.True(success.Disposed);
        }

        [Fact]
        public async Task RedirectResponse_IsNotFollowedOrTreatedAsEvidence()
        {
            using var fixture = new Fixture();
            var content = new TrackedContent("private provider message");
            fixture.Handler.Reply = (request, token) => Task.FromResult(new HttpResponseMessage(HttpStatusCode.Redirect)
            {
                Content = content,
                Headers = { Location = new Uri("https://other.example/") }
            });
            var result = await fixture.Connector.GetAckStatusAsync(Identifier);
            Assert.False(result.Success);
            Assert.Equal("HTTP_302", result.ErrorCode);
            Assert.Single(fixture.Handler.Requests);
            Assert.Equal(0, content.Body.BytesRead);
            Assert.True(content.Disposed);
        }

        [Fact]
        public async Task ChangedFinalUri_IsRejectedAndDisposed()
        {
            using var fixture = new Fixture();
            var content = new TrackedContent("{\"ackReceived\":true}");
            using var redirectedRequest = new HttpRequestMessage(HttpMethod.Get, "https://other.example/");
            fixture.Handler.Reply = (request, token) => Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
            {
                Content = content,
                RequestMessage = redirectedRequest
            });
            Assert.False((await fixture.Connector.GetAckStatusAsync(Identifier)).Success);
            Assert.True(content.Disposed);
        }

        [Fact]
        public async Task ErrorsAndLogs_NeverContainIdentifiersProviderBodiesOrExceptions()
        {
            using var fixture = new Fixture();
            const string secret = "private-provider-detail";
            var content = fixture.Enqueue(secret, HttpStatusCode.BadRequest);
            var failed = await fixture.Connector.GetAckStatusAsync(Identifier);
            Assert.Equal("HTTP_400", failed.ErrorCode);
            Assert.DoesNotContain(secret, failed.ErrorMessage!);
            Assert.Null(failed.RawPayload);
            Assert.Equal(0, content.Body.BytesRead);
            fixture.Handler.Reply = (request, token) => throw new HttpRequestException(secret);
            var exception = await fixture.Connector.GetAckStatusAsync(Identifier);
            Assert.Equal("TRANSPORT_ERROR", exception.ErrorCode);
            Assert.DoesNotContain(secret, exception.ErrorMessage!);
            Assert.All(fixture.Logger.Messages, message =>
            {
                Assert.DoesNotContain(secret, message);
                Assert.DoesNotContain(Identifier, message);
                Assert.DoesNotContain("bank.example", message);
            });
            Assert.All(fixture.Logger.Exceptions, error => Assert.Null(error));
        }

        [Fact]
        public async Task Cancellation_IsFreshSanitizedAndPropagates()
        {
            using var fixture = new Fixture();
            using var cancellation = new CancellationTokenSource();
            var original = new OperationCanceledException("private cancellation", new Exception("private inner"), cancellation.Token);
            fixture.Handler.Reply = (request, token) =>
            {
                cancellation.Cancel();
                throw original;
            };
            var actual = await Assert.ThrowsAsync<OperationCanceledException>(() => fixture.Connector.GetAckStatusAsync(Identifier, cancellation.Token));
            Assert.NotSame(original, actual);
            Assert.Null(actual.InnerException);
            Assert.Equal(cancellation.Token, actual.CancellationToken);
            Assert.Equal("Bank observation cancelled.", actual.Message);
            Assert.All(fixture.Logger.Messages, message => Assert.DoesNotContain("private", message));
        }

        [Fact]
        public async Task PreCancellation_PropagatesAcrossEveryEntryPointWithoutTransport()
        {
            using var fixture = new Fixture();
            using var cancellation = new CancellationTokenSource();
            cancellation.Cancel();
            var token = cancellation.Token;
            await Assert.ThrowsAsync<OperationCanceledException>(() => fixture.Connector.TestConnectionAsync(token));
            await Assert.ThrowsAsync<OperationCanceledException>(() => fixture.Connector.GetAckStatusAsync(Identifier, token));
            await Assert.ThrowsAsync<OperationCanceledException>(() => fixture.Connector.GetNostroStatusAsync(Identifier, 1m, "ZAR", token));
            await Assert.ThrowsAsync<OperationCanceledException>(() => fixture.Connector.GetNostroStatusByReferenceAsync(Identifier, token));
            await Assert.ThrowsAsync<OperationCanceledException>(() => fixture.Connector.GetGpiStatusAsync(Identifier, token));
            await Assert.ThrowsAsync<OperationCanceledException>(() => fixture.Connector.GetInboundVisibilityAsync(Identifier, 1m, "ZAR", token));
            await Assert.ThrowsAsync<OperationCanceledException>(() => fixture.Connector.GetAckStatusBatchAsync(new[] { Identifier }, token));
            await Assert.ThrowsAsync<OperationCanceledException>(() => fixture.Connector.GetGpiStatusBatchAsync(new[] { Identifier }, token));
            await Assert.ThrowsAsync<OperationCanceledException>(() => fixture.Connector.GetNostroStatusBatchAsync(new[] { new NostroQuery() }, token));
            await Assert.ThrowsAsync<OperationCanceledException>(() => fixture.Connector.GetInboundVisibilityBatchAsync(new[] { new InboundVisibilityQuery() }, token));
            Assert.Empty(fixture.Handler.Requests);
        }

        [Fact]
        public async Task RequestTimeout_IsItemFailureAndBatchContinues()
        {
            using var fixture = new Fixture(config => config.TimeoutSeconds = 1);
            using var caller = new CancellationTokenSource();
            fixture.Handler.Reply = async (request, token) =>
            {
                if (fixture.Handler.Requests.Count == 1)
                    await Task.Delay(Timeout.InfiniteTimeSpan, token);
                return new HttpResponseMessage(HttpStatusCode.OK) { Content = new TrackedContent("{\"ackReceived\":false}") };
            };
            var results = (await fixture.Connector.GetAckStatusBatchAsync(new[] { "first", "second" }, caller.Token)).ToArray();
            Assert.False(caller.IsCancellationRequested);
            Assert.Equal(2, results.Length);
            Assert.Equal("first", results[0].Uetr);
            Assert.False(results[0].Success);
            Assert.Equal("TIMEOUT", results[0].ErrorCode);
            Assert.Null(results[0].RawPayload);
            Assert.Equal("second", results[1].Uetr);
            Assert.True(results[1].Success);
            Assert.Equal(2, fixture.Handler.Requests.Count);
            Assert.Contains(fixture.Logger.Messages, message => message.EndsWith("TIMEOUT", StringComparison.Ordinal));
        }

        [Theory]
        [InlineData(false)]
        [InlineData(true)]
        public async Task InternalCancellation_IsSanitizedTimeoutDuringTransportOrRead(bool duringRead)
        {
            using var fixture = new Fixture();
            using var caller = new CancellationTokenSource();
            var original = new TaskCanceledException("private timeout", new Exception("private inner"));
            var content = fixture.Enqueue("{\"ackReceived\":true}", knownLength: false);
            if (duringRead) content.Body.BeforeRead = () => throw original;
            else fixture.Handler.Reply = (request, token) => throw original;
            var result = await fixture.Connector.GetAckStatusAsync(Identifier, caller.Token);
            Assert.False(result.Success);
            Assert.False(caller.IsCancellationRequested);
            Assert.Equal("TIMEOUT", result.ErrorCode);
            Assert.Equal("Bank observation unavailable.", result.ErrorMessage);
            Assert.Null(result.RawPayload);
            Assert.Null(result.ParsedFields);
            Assert.All(fixture.Logger.Messages, message => Assert.DoesNotContain("private", message));
            Assert.All(fixture.Logger.Exceptions, exception => Assert.Null(exception));
            if (duringRead)
            {
                Assert.True(content.Disposed);
                Assert.True(content.Body.Disposed);
            }
        }

        [Fact]
        public async Task CallerCancellation_AbortsBatchWithFreshSanitizedException()
        {
            using var fixture = new Fixture();
            using var cancellation = new CancellationTokenSource();
            var original = new OperationCanceledException("private cancellation", new Exception("private inner"), cancellation.Token);
            fixture.Handler.Reply = (request, token) =>
            {
                cancellation.Cancel();
                throw original;
            };
            var actual = await Assert.ThrowsAsync<OperationCanceledException>(() =>
                fixture.Connector.GetAckStatusBatchAsync(new[] { "first", "second" }, cancellation.Token));
            Assert.NotSame(original, actual);
            Assert.Equal(cancellation.Token, actual.CancellationToken);
            Assert.Equal("Bank observation cancelled.", actual.Message);
            Assert.Null(actual.InnerException);
            Assert.Single(fixture.Handler.Requests);
        }

        [Theory]
        [InlineData("ack")]
        [InlineData("nostro")]
        [InlineData("gpi")]
        [InlineData("inbound")]
        public async Task EmptyEnumerable_CancellingFinalMoveNextAbortsBatch(string provider)
        {
            using var fixture = new Fixture();
            using var cancellation = new CancellationTokenSource();
            IEnumerable<TQuery> CancelOnMoveNext<TQuery>()
            {
                cancellation.Cancel();
                yield break;
            }
            var actual = await Assert.ThrowsAsync<OperationCanceledException>(async () =>
            {
                switch (provider)
                {
                    case "ack":
                        await fixture.Connector.GetAckStatusBatchAsync(CancelOnMoveNext<string>(), cancellation.Token);
                        break;
                    case "nostro":
                        await fixture.Connector.GetNostroStatusBatchAsync(CancelOnMoveNext<NostroQuery>(), cancellation.Token);
                        break;
                    case "gpi":
                        await fixture.Connector.GetGpiStatusBatchAsync(CancelOnMoveNext<string>(), cancellation.Token);
                        break;
                    case "inbound":
                        await fixture.Connector.GetInboundVisibilityBatchAsync(CancelOnMoveNext<InboundVisibilityQuery>(), cancellation.Token);
                        break;
                }
            });
            Assert.Equal(cancellation.Token, actual.CancellationToken);
            Assert.Equal("Bank observation cancelled.", actual.Message);
            Assert.Null(actual.InnerException);
            Assert.Empty(fixture.Handler.Requests);
        }

        [Fact]
        public async Task CancellationDuringRead_DisposesResponseAndStream()
        {
            using var fixture = new Fixture();
            using var cancellation = new CancellationTokenSource();
            var content = fixture.Enqueue("{\"ackReceived\":true}", knownLength: false);
            content.Body.BeforeRead = () => cancellation.Cancel();
            var actual = await Assert.ThrowsAsync<OperationCanceledException>(() => fixture.Connector.GetAckStatusAsync(Identifier, cancellation.Token));
            Assert.Equal("Bank observation cancelled.", actual.Message);
            Assert.Null(actual.InnerException);
            Assert.True(content.Disposed);
            Assert.True(content.Body.Disposed);
        }

        [Fact]
        public async Task CancellationDuringRetry_DoesNotSendAnotherRequest()
        {
            using var fixture = new Fixture(config => { config.RetryCount = 5; config.RetryDelayMs = 30000; });
            using var cancellation = new CancellationTokenSource();
            var content = fixture.Enqueue("private retry body", HttpStatusCode.ServiceUnavailable);
            content.OnDispose = () => cancellation.Cancel();
            await Assert.ThrowsAsync<OperationCanceledException>(() => fixture.Connector.GetAckStatusAsync(Identifier, cancellation.Token));
            Assert.Single(fixture.Handler.Requests);
            Assert.True(content.Disposed);
        }

        [Fact]
        public async Task Retries_AreBoundedAndEveryResponseAndRequestIsDisposed()
        {
            using var fixture = new Fixture(config => { config.RetryCount = int.MaxValue; config.CircuitBreakerThreshold = 100; });
            var contents = Enumerable.Range(0, 6).Select(_ => fixture.Enqueue("unavailable", HttpStatusCode.ServiceUnavailable)).ToArray();
            Assert.Equal("HTTP_503", (await fixture.Connector.GetAckStatusAsync(Identifier)).ErrorCode);
            Assert.Equal(6, fixture.Handler.Requests.Count);
            Assert.All(contents, content => Assert.True(content.Disposed));
            Assert.All(fixture.Handler.Requests, request => Assert.Throws<ObjectDisposedException>(() => request.Content = null));
        }

        [Theory]
        [InlineData(true)]
        [InlineData(false)]
        public async Task ResponsesLargerThanOneMiB_AreRejectedAndDisposed(bool knownLength)
        {
            using var fixture = new Fixture();
            var content = fixture.Enqueue(new string(' ', ResponseLimit + 1), knownLength: knownLength);
            var result = await fixture.Connector.GetAckStatusAsync(Identifier);
            Assert.False(result.Success);
            Assert.Equal("RESPONSE_TOO_LARGE", result.ErrorCode);
            Assert.Null(result.RawPayload);
            Assert.True(content.Disposed);
            Assert.True(content.Body.BytesRead <= ResponseLimit + 1);
            if (knownLength) Assert.Equal(0, content.Body.BytesRead);
        }

        [Fact]
        public async Task ExactlyOneMiB_IsAcceptedAndDisposed()
        {
            using var fixture = new Fixture();
            const string json = "{\"ackReceived\":false}";
            var content = fixture.Enqueue(json + new string(' ', ResponseLimit - Encoding.UTF8.GetByteCount(json)), knownLength: false);
            Assert.True((await fixture.Connector.GetAckStatusAsync(Identifier)).Success);
            Assert.Equal(ResponseLimit, content.Body.BytesRead);
            Assert.True(content.Disposed);
        }

        [Fact]
        public async Task OversizedBatches_AreRejectedBeforeAnyTransport()
        {
            using var fixture = new Fixture();
            await Assert.ThrowsAsync<ArgumentException>(() => fixture.Connector.GetAckStatusBatchAsync(Enumerable.Repeat(Identifier, 1001)));
            await Assert.ThrowsAsync<ArgumentException>(() => fixture.Connector.GetGpiStatusBatchAsync(Enumerable.Repeat(Identifier, 1001)));
            await Assert.ThrowsAsync<ArgumentException>(() => fixture.Connector.GetNostroStatusBatchAsync(Enumerable.Repeat(new NostroQuery(), 1001)));
            await Assert.ThrowsAsync<ArgumentException>(() => fixture.Connector.GetInboundVisibilityBatchAsync(Enumerable.Repeat(new InboundVisibilityQuery(), 1001)));
            Assert.Empty(fixture.Handler.Requests);
        }

        [Fact]
        public async Task ThousandItemBatch_IsSequentialAndPreservesOrder()
        {
            using var fixture = new Fixture();
            var active = 0;
            var maximum = 0;
            fixture.Handler.Reply = async (request, token) =>
            {
                active++;
                maximum = Math.Max(maximum, active);
                await Task.Yield();
                active--;
                return new HttpResponseMessage(HttpStatusCode.OK) { Content = new TrackedContent("{\"ackReceived\":false}") };
            };
            var identifiers = Enumerable.Range(0, 1000).Select(index => index.ToString(CultureInfo.InvariantCulture)).ToArray();
            var results = (await fixture.Connector.GetAckStatusBatchAsync(identifiers)).ToArray();
            Assert.Equal(identifiers, results.Select(result => result.Uetr));
            Assert.All(results, result => Assert.True(result.Success));
            Assert.Equal(1, maximum);
            Assert.Equal(1000, fixture.Handler.Requests.Count);
        }

        private sealed class Fixture : IDisposable
        {
            private readonly Queue<HttpResponseMessage> _responses = new();
            private readonly HttpClient _client;
            public BankConnectorConfiguration Config { get; } = new()
            {
                BaseUrl = "https://bank.example/approved/",
                RetryCount = 0,
                RetryDelayMs = 0,
                MessageAckEndpoint = new(),
                NostroEndpoint = new(),
                GpiEndpoint = new(),
                InboundVisibilityEndpoint = new()
            };
            public FakeHandler Handler { get; } = new();
            public CapturingLogger Logger { get; } = new();
            public GenericHttpBankConnector Connector { get; }

            public Fixture(Action<BankConnectorConfiguration>? configure = null)
            {
                configure?.Invoke(Config);
                Handler.Reply = (request, token) => Task.FromResult(_responses.Dequeue());
                _client = new HttpClient(Handler);
                Connector = new GenericHttpBankConnector(_client, Options.Create(Config), Logger);
            }

            public TrackedContent Enqueue(string json, HttpStatusCode status = HttpStatusCode.OK, bool knownLength = true)
            {
                var content = new TrackedContent(json, knownLength);
                _responses.Enqueue(new HttpResponseMessage(status) { Content = content });
                return content;
            }

            public void Dispose()
            {
                _client.Dispose();
                foreach (var response in _responses) response.Dispose();
            }
        }

        private sealed class FakeHandler : HttpMessageHandler
        {
            public List<HttpRequestMessage> Requests { get; } = new();
            public Func<HttpRequestMessage, CancellationToken, Task<HttpResponseMessage>> Reply { get; set; } =
                (request, token) => throw new InvalidOperationException("Unexpected fake request.");

            protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
            {
                Requests.Add(request);
                return Reply(request, cancellationToken);
            }
        }

        private sealed class TrackedContent : HttpContent
        {
            private readonly byte[] _bytes;
            private readonly bool _knownLength;
            public TrackedStream Body { get; }
            public bool Disposed { get; private set; }
            public Action? OnDispose { get; set; }

            public TrackedContent(string content, bool knownLength = true)
            {
                _bytes = Encoding.UTF8.GetBytes(content);
                _knownLength = knownLength;
                Body = new TrackedStream(_bytes);
            }

            protected override bool TryComputeLength(out long length)
            {
                length = _bytes.Length;
                return _knownLength;
            }

            protected override Task SerializeToStreamAsync(Stream stream, TransportContext? context) => stream.WriteAsync(_bytes).AsTask();
            protected override Task<Stream> CreateContentReadStreamAsync() => Task.FromResult<Stream>(Body);
            protected override Task<Stream> CreateContentReadStreamAsync(CancellationToken cancellationToken) => Task.FromResult<Stream>(Body);

            protected override void Dispose(bool disposing)
            {
                if (disposing && !Disposed)
                {
                    Disposed = true;
                    Body.Dispose();
                    OnDispose?.Invoke();
                }
                base.Dispose(disposing);
            }
        }

        private sealed class TrackedStream : MemoryStream
        {
            public int BytesRead { get; private set; }
            public bool Disposed { get; private set; }
            public Action? BeforeRead { get; set; }
            public TrackedStream(byte[] bytes) : base(bytes) { }

            public override async ValueTask<int> ReadAsync(Memory<byte> buffer, CancellationToken cancellationToken = default)
            {
                BeforeRead?.Invoke();
                cancellationToken.ThrowIfCancellationRequested();
                var read = await base.ReadAsync(buffer, cancellationToken);
                BytesRead += read;
                return read;
            }

            protected override void Dispose(bool disposing)
            {
                Disposed = true;
                base.Dispose(disposing);
            }
        }

        private sealed class CapturingLogger : ILogger<GenericHttpBankConnector>
        {
            public List<string> Messages { get; } = new();
            public List<Exception?> Exceptions { get; } = new();
            public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
            public bool IsEnabled(LogLevel logLevel) => true;
            public void Log<TState>(LogLevel logLevel, EventId eventId, TState state, Exception? exception, Func<TState, Exception?, string> formatter)
            {
                Messages.Add(formatter(state, exception));
                Exceptions.Add(exception);
            }
        }
    }
}