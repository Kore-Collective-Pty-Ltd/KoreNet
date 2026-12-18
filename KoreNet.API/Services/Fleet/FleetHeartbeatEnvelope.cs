using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text.Json;

namespace KoreNet.API.Services.Fleet
{
    /// <summary>
    /// Heartbeat envelope received on the <c>sentinel-events</c> Service Bus topic.
    /// <para>
    /// Producers (e.g. <see cref="MSTeamsNotification.Module.Services.FleetHeartbeatReporterService"/>
    /// when bus publication is enabled, or any future fleet agent) emit a JSON message with
    /// subject <c>agent.heartbeat</c>.  This envelope is the parsed representation.
    /// </para>
    /// </summary>
    public sealed record FleetHeartbeatEnvelope(
        string AgentId,
        string? Source,
        int ErrorCount,
        float CurrentLoad,
        int? EventsProcessed,
        DateTime? ReportedAt,
        string? CorrelationId,
        /// <summary>Non-empty when the producer declares the heartbeat synthetic
        /// (e.g. <c>roster-sweep</c>) — emitted on the agent's behalf, never
        /// self-reported liveness.</summary>
        string? Synthetic,
        string? LickAgent,
        string? LickTimestamp,
        string? LickSignature);

    /// <summary>
    /// Pure parser for heartbeat envelopes.  No I/O, no DI — safe to unit-test
    /// in isolation.
    /// </summary>
    public static class FleetHeartbeatEnvelopeParser
    {
        public const string HeartbeatSubject = "agent.heartbeat";

        /// <summary>
        /// Parses a JSON heartbeat body.  Returns <c>null</c> when the body is
        /// empty, not valid JSON, or does not contain a non-empty
        /// <c>agentId</c> property.  Missing optional fields fall back to safe
        /// defaults (errorCount=0, currentLoad=0, etc.).
        /// </summary>
        public static FleetHeartbeatEnvelope? TryParse(string? body)
        {
            if (string.IsNullOrWhiteSpace(body))
                return null;

            JsonElement root;
            try
            {
                using var doc = JsonDocument.Parse(body);
                root = doc.RootElement.Clone();
            }
            catch (JsonException)
            {
                return null;
            }

            if (root.ValueKind != JsonValueKind.Object)
                return null;

            var agentId = ReadString(root, "agentId", "agent_id", "AgentId");
            if (string.IsNullOrWhiteSpace(agentId))
                return null;

            var source        = ReadString(root, "source", "Source", "X-Heartbeat-Source", "heartbeatSource");
            var correlationId = ReadString(root, "correlationId", "correlation_id", "CorrelationId");
            var errorCount    = ReadInt(root, 0, "errorCount", "ErrorCount", "agentErrorCount", "X-Agent-Error-Count");
            var currentLoad   = ReadFloat(root, 0f, "currentLoad", "CurrentLoad", "load", "Load");
            var eventsProcessed = ReadNullableInt(root, "eventsProcessed", "EventsProcessed");
            var reportedAt    = ReadDateTime(root, "reportedAt", "ReportedAt", "timestamp", "Timestamp", "lastHeartbeat");
            var synthetic     = ReadString(root, "synthetic", "Synthetic", "heartbeatMode");
            var lickAgent     = ReadString(root, "lickAgent", "lick_agent", "x-lick-agent");
            var lickTs        = ReadString(root, "lickTs", "lick_ts", "x-lick-ts");
            var lickSig       = ReadString(root, "lickSig", "lick_sig", "x-lick-sig");

            return new FleetHeartbeatEnvelope(
                AgentId: agentId!,
                Source: string.IsNullOrWhiteSpace(source) ? null : source,
                ErrorCount: errorCount,
                CurrentLoad: currentLoad,
                EventsProcessed: eventsProcessed,
                ReportedAt: reportedAt,
                CorrelationId: string.IsNullOrWhiteSpace(correlationId) ? null : correlationId,
                Synthetic: string.IsNullOrWhiteSpace(synthetic) ? null : synthetic,
                LickAgent: string.IsNullOrWhiteSpace(lickAgent) ? null : lickAgent,
                LickTimestamp: string.IsNullOrWhiteSpace(lickTs) ? null : lickTs,
                LickSignature: string.IsNullOrWhiteSpace(lickSig) ? null : lickSig);
        }

        private static string? ReadString(JsonElement root, params string[] names)
        {
            foreach (var name in names)
            {
                if (TryGetPropertyInsensitive(root, name, out var element))
                {
                    if (element.ValueKind == JsonValueKind.String)
                    {
                        var v = element.GetString();
                        if (!string.IsNullOrWhiteSpace(v))
                            return v;
                    }
                    else if (element.ValueKind is JsonValueKind.Number or JsonValueKind.True or JsonValueKind.False)
                    {
                        return element.ToString();
                    }
                }
            }
            return null;
        }

        private static int ReadInt(JsonElement root, int fallback, params string[] names)
        {
            foreach (var name in names)
            {
                if (TryGetPropertyInsensitive(root, name, out var element))
                {
                    if (element.ValueKind == JsonValueKind.Number && element.TryGetInt32(out var n))
                        return n;
                    if (element.ValueKind == JsonValueKind.String &&
                        int.TryParse(element.GetString(), NumberStyles.Integer, CultureInfo.InvariantCulture, out var parsed))
                        return parsed;
                }
            }
            return fallback;
        }

        private static int? ReadNullableInt(JsonElement root, params string[] names)
        {
            foreach (var name in names)
            {
                if (TryGetPropertyInsensitive(root, name, out var element))
                {
                    if (element.ValueKind == JsonValueKind.Number && element.TryGetInt32(out var n))
                        return n;
                    if (element.ValueKind == JsonValueKind.String &&
                        int.TryParse(element.GetString(), NumberStyles.Integer, CultureInfo.InvariantCulture, out var parsed))
                        return parsed;
                }
            }
            return null;
        }

        private static float ReadFloat(JsonElement root, float fallback, params string[] names)
        {
            foreach (var name in names)
            {
                if (TryGetPropertyInsensitive(root, name, out var element))
                {
                    if (element.ValueKind == JsonValueKind.Number && element.TryGetSingle(out var f))
                        return f;
                    if (element.ValueKind == JsonValueKind.String &&
                        float.TryParse(element.GetString(), NumberStyles.Float, CultureInfo.InvariantCulture, out var parsed))
                        return parsed;
                }
            }
            return fallback;
        }

        private static DateTime? ReadDateTime(JsonElement root, params string[] names)
        {
            foreach (var name in names)
            {
                if (!TryGetPropertyInsensitive(root, name, out var element))
                    continue;

                if (element.ValueKind == JsonValueKind.String)
                {
                    var s = element.GetString();
                    if (DateTime.TryParse(s, CultureInfo.InvariantCulture,
                            DateTimeStyles.AdjustToUniversal | DateTimeStyles.AssumeUniversal,
                            out var dt))
                        return dt.ToUniversalTime();
                }
                else if (element.ValueKind == JsonValueKind.Number &&
                         element.TryGetInt64(out var unix))
                {
                    return DateTimeOffset.FromUnixTimeSeconds(unix).UtcDateTime;
                }
            }
            return null;
        }

        private static bool TryGetPropertyInsensitive(JsonElement root, string name, out JsonElement value)
        {
            if (root.TryGetProperty(name, out value))
                return true;

            foreach (var prop in root.EnumerateObject())
            {
                if (string.Equals(prop.Name, name, StringComparison.OrdinalIgnoreCase))
                {
                    value = prop.Value;
                    return true;
                }
            }
            value = default;
            return false;
        }
    }
}
