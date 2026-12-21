using System;
using System.Globalization;
using KoreNet.API.Services.Fleet;
using Xunit;

namespace KoreNet.API.Fleet.Tests
{
    public class FleetHeartbeatEnvelopeParserTests
    {
        // ---- happy-path -------------------------------------------------------

        [Fact]
        public void TryParse_returns_envelope_for_minimal_valid_body()
        {
            const string body = @"{""agentId"":""admiral-togo""}";

            var envelope = FleetHeartbeatEnvelopeParser.TryParse(body);

            Assert.NotNull(envelope);
            Assert.Equal("admiral-togo", envelope!.AgentId);
            Assert.Null(envelope.Source);
            Assert.Equal(0, envelope.ErrorCount);
            Assert.Equal(0f, envelope.CurrentLoad);
            Assert.Null(envelope.EventsProcessed);
            Assert.Null(envelope.ReportedAt);
            Assert.Null(envelope.CorrelationId);
            Assert.Null(envelope.PublisherAgentId);
        }

        [Fact]
        public void TryParse_returns_envelope_with_all_fields()
        {
            const string body = @"{
                ""agentId"": ""sentinel"",
                ""source"": ""msteams-notification"",
                ""errorCount"": 7,
                ""currentLoad"": 0.42,
                ""eventsProcessed"": 1234,
                ""reportedAt"": ""2026-05-24T11:00:00Z"",
                ""correlationId"": ""4f9c2c8e-1f2d-4a7b-9e9c-2a3b4c5d6e7f""
            }";

            var envelope = FleetHeartbeatEnvelopeParser.TryParse(body);

            Assert.NotNull(envelope);
            Assert.Equal("sentinel", envelope!.AgentId);
            Assert.Equal("msteams-notification", envelope.Source);
            Assert.Equal(7, envelope.ErrorCount);
            Assert.Equal(0.42f, envelope.CurrentLoad, 3);
            Assert.Equal(1234, envelope.EventsProcessed);
            Assert.Equal(
                new DateTime(2026, 5, 24, 11, 0, 0, DateTimeKind.Utc),
                envelope.ReportedAt);
            Assert.Equal("4f9c2c8e-1f2d-4a7b-9e9c-2a3b4c5d6e7f", envelope.CorrelationId);
        }

        // ---- alternative property naming -------------------------------------

        [Theory]
        [InlineData("agent_id")]
        [InlineData("AgentId")]
        [InlineData("AGENTID")]
        public void TryParse_accepts_alternative_agentId_property_names(string propertyName)
        {
            var body = "{\"" + propertyName + "\":\"hachiko\"}";

            var envelope = FleetHeartbeatEnvelopeParser.TryParse(body);

            Assert.NotNull(envelope);
            Assert.Equal("hachiko", envelope!.AgentId);
        }

        [Theory]
        [InlineData("source")]
        [InlineData("Source")]
        [InlineData("X-Heartbeat-Source")]
        [InlineData("heartbeatSource")]
        public void TryParse_accepts_alternative_source_property_names(string propertyName)
        {
            var body = "{\"agentId\":\"mass\",\"" + propertyName + "\":\"fleet-pulse\"}";

            var envelope = FleetHeartbeatEnvelopeParser.TryParse(body);

            Assert.NotNull(envelope);
            Assert.Equal("fleet-pulse", envelope!.Source);
        }

        [Theory]
        [InlineData("publisherAgentId")]
        [InlineData("publisher_agent_id")]
        [InlineData("PublisherAgentId")]
        public void TryParse_accepts_alternative_publisherAgentId_property_names(string propertyName)
        {
            var body = "{\"agentId\":\"benjii-prime\",\"" + propertyName + "\":\"8d24ea6f-a117-424c-88e9-1cbf04b67cd3\"}";

            var envelope = FleetHeartbeatEnvelopeParser.TryParse(body);

            Assert.NotNull(envelope);
            Assert.Equal("8d24ea6f-a117-424c-88e9-1cbf04b67cd3", envelope!.PublisherAgentId);
        }

        [Theory]
        [InlineData("errorCount")]
        [InlineData("ErrorCount")]
        [InlineData("agentErrorCount")]
        [InlineData("X-Agent-Error-Count")]
        public void TryParse_accepts_alternative_errorCount_property_names(string propertyName)
        {
            var body = "{\"agentId\":\"king-kong\",\"" + propertyName + "\":12}";

            var envelope = FleetHeartbeatEnvelopeParser.TryParse(body);

            Assert.NotNull(envelope);
            Assert.Equal(12, envelope!.ErrorCount);
        }

        // ---- malformed input --------------------------------------------------

        [Theory]
        [InlineData(null)]
        [InlineData("")]
        [InlineData("   ")]
        public void TryParse_returns_null_for_empty_body(string? body)
        {
            Assert.Null(FleetHeartbeatEnvelopeParser.TryParse(body));
        }

        [Theory]
        [InlineData("not valid json at all")]
        [InlineData("{")]
        [InlineData("{ unclosed")]
        [InlineData("[1,2,3]")]            // valid JSON, wrong kind
        [InlineData("\"just a string\"")]   // valid JSON, wrong kind
        [InlineData("42")]                  // valid JSON number
        [InlineData("null")]                // valid JSON null
        public void TryParse_returns_null_for_malformed_or_non_object_json(string body)
        {
            Assert.Null(FleetHeartbeatEnvelopeParser.TryParse(body));
        }

        [Fact]
        public void TryParse_returns_null_when_agentId_is_missing()
        {
            const string body = @"{""source"":""bus"",""errorCount"":3}";

            Assert.Null(FleetHeartbeatEnvelopeParser.TryParse(body));
        }

        [Theory]
        [InlineData(@"{""agentId"":""""}")]
        [InlineData(@"{""agentId"":""   ""}")]
        [InlineData(@"{""agentId"":null}")]
        public void TryParse_returns_null_for_empty_or_null_agentId(string body)
        {
            Assert.Null(FleetHeartbeatEnvelopeParser.TryParse(body));
        }

        // ---- type coercion ----------------------------------------------------

        [Fact]
        public void TryParse_coerces_numeric_string_errorCount_to_int()
        {
            const string body = @"{""agentId"":""benjii"",""errorCount"":""5""}";

            var envelope = FleetHeartbeatEnvelopeParser.TryParse(body);

            Assert.NotNull(envelope);
            Assert.Equal(5, envelope!.ErrorCount);
        }

        [Fact]
        public void TryParse_falls_back_to_zero_for_nonnumeric_errorCount_string()
        {
            const string body = @"{""agentId"":""lex"",""errorCount"":""not-a-number""}";

            var envelope = FleetHeartbeatEnvelopeParser.TryParse(body);

            Assert.NotNull(envelope);
            Assert.Equal(0, envelope!.ErrorCount);
        }

        [Fact]
        public void TryParse_coerces_numeric_string_currentLoad_to_float()
        {
            const string body = @"{""agentId"":""copilot-prime"",""currentLoad"":""0.85""}";

            var envelope = FleetHeartbeatEnvelopeParser.TryParse(body);

            Assert.NotNull(envelope);
            Assert.Equal(0.85f, envelope!.CurrentLoad, 3);
        }

        [Fact]
        public void TryParse_accepts_unix_seconds_for_reportedAt()
        {
            // 2026-05-24T11:00:00Z == 1779620400
            const string body = @"{""agentId"":""the-scribe"",""reportedAt"":1779620400}";

            var envelope = FleetHeartbeatEnvelopeParser.TryParse(body);

            Assert.NotNull(envelope);
            Assert.Equal(
                new DateTime(2026, 5, 24, 11, 0, 0, DateTimeKind.Utc),
                envelope!.ReportedAt);
        }

        [Fact]
        public void TryParse_normalises_local_reportedAt_to_utc()
        {
            // a non-UTC offset
            const string body = @"{""agentId"":""inspector-gadget"",""reportedAt"":""2026-05-24T13:00:00+02:00""}";

            var envelope = FleetHeartbeatEnvelopeParser.TryParse(body);

            Assert.NotNull(envelope);
            Assert.Equal(
                new DateTime(2026, 5, 24, 11, 0, 0, DateTimeKind.Utc),
                envelope!.ReportedAt);
        }

        // ---- empty / whitespace optional fields ------------------------------

        [Fact]
        public void TryParse_drops_whitespace_source_to_null()
        {
            const string body = @"{""agentId"":""koremesh"",""source"":""   ""}";

            var envelope = FleetHeartbeatEnvelopeParser.TryParse(body);

            Assert.NotNull(envelope);
            Assert.Null(envelope!.Source);
        }

        [Fact]
        public void TryParse_drops_whitespace_correlationId_to_null()
        {
            const string body = @"{""agentId"":""quantum-satellite-mesh"",""correlationId"":""""}";

            var envelope = FleetHeartbeatEnvelopeParser.TryParse(body);

            Assert.NotNull(envelope);
            Assert.Null(envelope!.CorrelationId);
        }
    }
}
