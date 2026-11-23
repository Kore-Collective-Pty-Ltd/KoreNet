using System.Text.RegularExpressions;

namespace Rtn.Module.Validation
{
    /// <summary>
    /// Classification-only parser for SWIFT x99 free-format notices
    /// (MT199/MT299/MT999/MTn92). Complements <see cref="SwiftEnvelopeGate"/>:
    /// the gate correctly refuses x99 for settlement routing — this parser
    /// exists so inbound notices and acknowledgments can still be identified,
    /// matched to outbound references and attested. Parsed output is NEVER
    /// routed to settlement rails.
    /// </summary>
    public static class SwiftNoticeParser
    {
        private static readonly Regex Block1 = new(@"\{1:F01([A-Z0-9]{8,11})\}", RegexOptions.Compiled);
        private static readonly Regex Block2 = new(@"\{2:[IO](\d{3})([A-Z0-9]{8,11})?", RegexOptions.Compiled);
        private static readonly Regex Field = new(@":(\d{2}[A-Z]?):(.*?)(?=\r?\n:\d{2}[A-Z]?:|\r?\n-\}|\z)",
                                                  RegexOptions.Compiled | RegexOptions.Singleline);
        private static readonly Regex UetrPattern = new(
            @"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b",
            RegexOptions.Compiled);
        private static readonly Regex AckMarker = new(@"/ACK/|ACKNOWLEDG[E]?MENT|\bACK\b|\bACCP\b|\bRJCT\b|\bNACK\b",
                                                      RegexOptions.Compiled | RegexOptions.IgnoreCase);

        public sealed class ParsedNotice
        {
            public string MessageType = "";
            public string SenderBic = "";
            public string ReceiverBic = "";
            public string Reference20 = "";
            public string RelatedReference21 = "";
            public string Narrative79 = "";
            public List<string> Uetrs = new();
            public bool IsAck;
            public bool IsNack;
            public Dictionary<string, List<string>> Fields = new();
        }

        /// <summary>Parses an x99 envelope. Returns null when the payload is
        /// not an x99 notice (caller decides the refusal posture).</summary>
        public static ParsedNotice? Parse(string payload)
        {
            if (string.IsNullOrWhiteSpace(payload)) return null;
            var msg = new ParsedNotice();
            var m2 = Block2.Match(payload);
            msg.MessageType = m2.Success ? m2.Groups[1].Value
                : Regex.Match(payload, @"\bMT(\d{3})\b") is { Success: true } g ? g.Groups[1].Value : "";
            if (msg.MessageType.Length != 3 || !msg.MessageType.EndsWith("99", StringComparison.Ordinal)
                && msg.MessageType != "192" && msg.MessageType != "292" && msg.MessageType != "992")
            {
                // x99 series (199/299/999/n99) plus MTn92 queries/cancel answers
                // are the only notice families this parser claims.
                if (!msg.MessageType.EndsWith("99", StringComparison.Ordinal))
                    return null;
            }

            var m1 = Block1.Match(payload);
            msg.SenderBic = m1.Success ? m1.Groups[1].Value : "";
            msg.ReceiverBic = m2.Success && m2.Groups[2].Success ? m2.Groups[2].Value : "";

            foreach (Match f in Field.Matches(payload))
            {
                msg.Fields.TryAdd(f.Groups[1].Value, new List<string>());
                msg.Fields[f.Groups[1].Value].Add(f.Groups[2].Value.Trim());
            }
            msg.Reference20 = msg.Fields.GetValueOrDefault("20")?.FirstOrDefault() ?? "";
            msg.RelatedReference21 = msg.Fields.GetValueOrDefault("21")?.FirstOrDefault() ?? "";
            msg.Narrative79 = msg.Fields.TryGetValue("79", out var n) ? string.Join(" | ", n) : "";

            foreach (var hay in new[] { msg.Reference20, msg.RelatedReference21, msg.Narrative79 })
                msg.Uetrs.AddRange(UetrPattern.Matches(hay).Select(m => m.Value.ToLowerInvariant()));

            var all = string.Join(" ", msg.Reference20, msg.RelatedReference21, msg.Narrative79);
            msg.IsNack = Regex.IsMatch(all, @"\bRJCT\b|\bNACK\b|REJECT", RegexOptions.IgnoreCase);
            msg.IsAck = !msg.IsNack && AckMarker.IsMatch(all);
            return msg;
        }

        /// <summary>Parse tolerantly — also accepts notice-shaped payloads
        /// without full SWIFT blocks (e.g. reconstructed :20:/:21:/:79: rows
        /// from an ack store). Returns null only when nothing ref-like exists.</summary>
        public static ParsedNotice? ParseLenient(string payload)
        {
            var strict = Parse(payload);
            if (strict is not null) return strict;
            if (string.IsNullOrWhiteSpace(payload)) return null;
            var msg = new ParsedNotice();
            foreach (Match f in Field.Matches(payload))
            {
                msg.Fields.TryAdd(f.Groups[1].Value, new List<string>());
                msg.Fields[f.Groups[1].Value].Add(f.Groups[2].Value.Trim());
            }
            msg.Reference20 = msg.Fields.GetValueOrDefault("20")?.FirstOrDefault() ?? "";
            msg.RelatedReference21 = msg.Fields.GetValueOrDefault("21")?.FirstOrDefault() ?? "";
            msg.Narrative79 = msg.Fields.TryGetValue("79", out var n) ? string.Join(" | ", n) : "";
            foreach (var hay in new[] { payload, msg.Reference20, msg.RelatedReference21, msg.Narrative79 })
                msg.Uetrs.AddRange(UetrPattern.Matches(hay).Select(m => m.Value.ToLowerInvariant()));
            msg.IsNack = Regex.IsMatch(payload, @"\bRJCT\b|\bNACK\b|REJECT", RegexOptions.IgnoreCase);
            msg.IsAck = !msg.IsNack && AckMarker.IsMatch(payload);
            return (msg.Reference20.Length + msg.RelatedReference21.Length + msg.Uetrs.Count) > 0 ? msg : null;
        }
    }
}
