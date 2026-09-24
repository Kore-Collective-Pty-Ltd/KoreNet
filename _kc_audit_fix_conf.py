"""Line-precise, CRLF-preserving updates for nullable ConfidenceScore aggregation."""
import pathlib
import re
import sys

ROOT = pathlib.Path(r"C:\Code\korenetnew")

AF = ROOT / "KoreChain.Validators/Services/AdvancedFeatures.cs"
raw = AF.read_bytes()
crlf = raw.count(b"\r\n") > 0
nl = "\r\n" if crlf else "\n"
text = raw.decode("utf-8")

old_avg = "ConfidenceScore = results.Any() ? results.Average(r => r.ConfidenceScore) : 1.0"
if text.count(old_avg) != 2:
    print(f"FAIL avg count={text.count(old_avg)}")
    sys.exit(1)
text = text.replace(old_avg, "ConfidenceScore = MeanMeasuredConfidence(results)")

old_min = "combinedResult.ConfidenceScore = Math.Min(combinedResult.ConfidenceScore, blockValidation.ConfidenceScore);"
if text.count(old_min) != 1:
    print(f"FAIL min count={text.count(old_min)}")
    sys.exit(1)
text = text.replace(
    old_min,
    "combinedResult.ConfidenceScore = LowerConfidence(combinedResult.ConfidenceScore, blockValidation.ConfidenceScore);",
)

HELPERS = nl.join(
    [
        "",
        "        /// <summary>Lowest measured confidence; null when neither side measured one.</summary>",
        "        private static double? LowerConfidence(double? left, double? right) =>",
        "            left.HasValue && right.HasValue ? Math.Min(left.Value, right.Value) : left ?? right;",
        "",
        "        /// <summary>Averages only the results that produced a score; null when none did.</summary>",
        "        private static double? MeanMeasuredConfidence(IEnumerable<ValidationResult> results)",
        "        {",
        "            var measured = results.Where(r => r.ConfidenceScore.HasValue)",
        "                .Select(r => r.ConfidenceScore!.Value).ToList();",
        "            return measured.Count == 0 ? null : measured.Average();",
        "        }",
        "",
    ]
)

marker = nl + "            return combinedResult;" + nl + "        }" + nl
if text.count(marker) != 2:
    print(f"FAIL marker count={text.count(marker)}")
    sys.exit(1)
text = text.replace(marker, marker + HELPERS)

AF.write_bytes(text.encode("utf-8"))
print(f"OK   AdvancedFeatures.cs ({'CRLF' if crlf else 'LF'})")

AV = ROOT / "KoreChain.Validators/Services/AdvancedValidator.cs"
raw = AV.read_bytes()
crlf = raw.count(b"\r\n") > 0
nl = "\r\n" if crlf else "\n"
text = raw.decode("utf-8")

old_min = "overallResult.ConfidenceScore = Math.Min(overallResult.ConfidenceScore, layerResult.ConfidenceScore);"
if text.count(old_min) != 2:
    print(f"FAIL AV min count={text.count(old_min)}")
    sys.exit(1)
text = text.replace(
    old_min,
    "overallResult.ConfidenceScore = LowerConfidence(overallResult.ConfidenceScore, layerResult.ConfidenceScore);",
)

tail = re.search(r"(\r?\n)(\s*\}\s*\r?\n\s*\}\s*)$", text)
if not tail:
    print("FAIL AV tail not found")
    sys.exit(1)
helper = nl.join(
    [
        "",
        "        /// <summary>Lowest measured confidence; null when neither side measured one.</summary>",
        "        private static double? LowerConfidence(double? left, double? right) =>",
        "            left.HasValue && right.HasValue ? Math.Min(left.Value, right.Value) : left ?? right;",
        "",
    ]
)
text = text[: tail.start()] + nl + helper + text[tail.start() + len(tail.group(1)) :]
AV.write_bytes(text.encode("utf-8"))
print(f"OK   AdvancedValidator.cs ({'CRLF' if crlf else 'LF'})")
