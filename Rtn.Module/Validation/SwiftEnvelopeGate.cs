using System.Text.RegularExpressions;
using Rtn.Module.Models;

namespace Rtn.Module.Validation
{
    /// <summary>
    /// Envelope gating for SWIFT MT traffic. Only executable settlement
    /// envelopes (MT103/MT202) may proceed. The x99 series (MT199, MT299,
    /// MT999 …) is free-format narrative and is refused at the gate.
    /// Terminal hops are extracted only from executable fields (:52A:,
    /// :56A:, :57A: + block 1/2 BICs); node-like strings inside :79: are
    /// flagged, never routed.
    /// </summary>
    public static class SwiftEnvelopeGate
    {
        private static readonly Regex Block1 = new(@"\{1:F01([A-Z0-9]{8,11})\}", RegexOptions.Compiled);
        private static readonly Regex Block2 = new(@"\{2:[IO](\d{3})([A-Z0-9]{8,11})?", RegexOptions.Compiled);
        private static readonly Regex Field = new(@":(\d{2}[A-Z]?):(.*?)(?=\r?\n:\d{2}[A-Z]?:|\r?\n-\}|\z)",
                                                  RegexOptions.Compiled | RegexOptions.Singleline);
        private static readonly Regex Bic = new(@"\b[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}(?:[A-Z0-9]{3})?\b", RegexOptions.Compiled);
        private static readonly Regex AbaRef = new(@"//US(\d{9})\b", RegexOptions.Compiled);

        public sealed class ParsedMessage
        {
            public string MessageType = "";
            public string SenderBic = "";
            public string ReceiverBic = "";
            public List<string> Hops = new();
            public List<string> UnstructuredRefs = new();
            public Dictionary<string, List<string>> Fields = new();
        }

        /// <summary>Parses and gates. Throws RtnEnvelopeException for
        /// non-executable envelopes.</summary>
        public static ParsedMessage Gate(string payload)
        {
            var msg = new ParsedMessage();
            var m2 = Block2.Match(payload);
            msg.MessageType = m2.Success ? m2.Groups[1].Value
                : Regex.Match(payload, @"\bMT(\d{3})\b") is { Success: true } g
                    ? g.Groups[1].Value
                    : throw new RtnEnvelopeException("not a recognizable SWIFT MT message");
            var m1 = Block1.Match(payload);
            msg.SenderBic = m1.Success ? m1.Groups[1].Value : "";
            msg.ReceiverBic = m2.Success && m2.Groups[2].Success ? m2.Groups[2].Value : "";

            if (msg.MessageType.EndsWith("99"))
                throw new RtnEnvelopeException(
                    $"non-executable envelope: MT{msg.MessageType} is a free-format " +
                    "(x99) notice, not a settlement message");
            if (msg.MessageType is not ("103" or "202"))
                throw new RtnEnvelopeException(
                    $"unsupported MT{msg.MessageType}: settlement requires MT103/MT202");

            foreach (Match f in Field.Matches(payload))
            {
                msg.Fields.TryAdd(f.Groups[1].Value, new List<string>());
                msg.Fields[f.Groups[1].Value].Add(f.Groups[2].Value.Trim());
            }

            msg.Hops.AddRange(
                new[] { msg.SenderBic }
                    .Concat(msg.Fields.GetValueOrDefault("56A") ?? new())
                    .Concat(msg.Fields.GetValueOrDefault("57A") ?? new())
                    .Concat(new[] { msg.ReceiverBic })
                    .Where(h => !string.IsNullOrWhiteSpace(h)));

            if (msg.Fields.TryGetValue("79", out var freeText))
            {
                foreach (var line in freeText)
                {
                    msg.UnstructuredRefs.AddRange(Bic.Matches(line).Select(m => m.Value));
                    msg.UnstructuredRefs.AddRange(
                        AbaRef.Matches(line).Select(m => $"//US{m.Groups[1].Value}"));
                }
            }
            return msg;
        }
    }

    public sealed class RtnEnvelopeException : Exception
    {
        public RtnEnvelopeException(string message) : base(message) { }
    }
}
