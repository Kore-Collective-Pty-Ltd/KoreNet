using System.Globalization;
using System.Numerics;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace KoreNet.API.Services;

internal static class SwiftGpiCreditResponseParser
{
    internal sealed record CreditEvidence(bool Credited, string CreditBasis, string EvidenceState,
        decimal? Amount, string Currency, string BankReference, string BankName,
        DateTime? ConfirmedAt, string ConfirmedAtSource);

    internal static CreditEvidence Parse(string uetr, string body)
    {
        using var document = JsonDocument.Parse(body);
        var root = document.RootElement;
        if (root.ValueKind != JsonValueKind.Object)
            throw new JsonException("GPI response must be an object");

        var names = new HashSet<string>(StringComparer.Ordinal);
        foreach (var property in root.EnumerateObject())
            if (!names.Add(property.Name))
                throw new JsonException("Duplicate GPI response field");

        if (!root.TryGetProperty("credited", out var credited)
            || credited.ValueKind is not (JsonValueKind.True or JsonValueKind.False))
            throw new JsonException("GPI response requires a boolean credit result");

        if (root.TryGetProperty("uetr", out var responseUetr)
            && (responseUetr.ValueKind != JsonValueKind.String
                || !string.Equals(responseUetr.GetString(), uetr, StringComparison.OrdinalIgnoreCase)))
            throw new JsonException("GPI response UETR does not match the request");

        DateTime? confirmedAt = null;
        var confirmedAtSource = "";
        if (root.TryGetProperty("confirmedAt", out var timestamp)
            && timestamp.ValueKind != JsonValueKind.Null)
        {
            if (timestamp.ValueKind != JsonValueKind.String)
                throw new JsonException("GPI confirmation timestamp is invalid");
            confirmedAtSource = timestamp.GetString() ?? "";
            if (!string.IsNullOrEmpty(confirmedAtSource))
            {
                if (!timestamp.TryGetDateTime(out var parsedTimestamp))
                    throw new JsonException("GPI confirmation timestamp is invalid");
                if (parsedTimestamp.Kind == DateTimeKind.Local)
                {
                    if (!timestamp.TryGetDateTimeOffset(out var offsetTimestamp))
                        throw new JsonException("GPI confirmation timestamp is invalid");
                    confirmedAt = offsetTimestamp.UtcDateTime;
                }
                else
                {
                    confirmedAt = parsedTimestamp;
                }
            }
        }

        return new CreditEvidence(credited.GetBoolean(), ReadString(root, "creditBasis", "unknown"),
            ReadString(root, "evidenceState", "unknown"), ReadAmount(root),
            ReadString(root, "currency"), ReadString(root, "bankReference"),
            ReadString(root, "bankName"), confirmedAt, confirmedAtSource);
    }

    private static string ReadString(JsonElement root, string name, string fallback = "")
    {
        if (!root.TryGetProperty(name, out var value) || value.ValueKind == JsonValueKind.Null)
            return fallback;
        if (value.ValueKind != JsonValueKind.String)
            throw new JsonException("GPI response contains an invalid text field");
        return value.GetString() ?? fallback;
    }

    private static decimal? ReadAmount(JsonElement root)
    {
        if (!root.TryGetProperty("amount", out var value) || value.ValueKind == JsonValueKind.Null)
            return null;
        var text = value.ValueKind switch
        {
            JsonValueKind.String => value.GetString()!,
            JsonValueKind.Number => value.GetRawText(),
            _ => throw new JsonException("GPI amount must be a decimal string or number")
        };
        if (text.Length > 200)
            throw new JsonException("GPI amount is outside the supported decimal range");

        var match = Regex.Match(text,
            @"\A(?<sign>[+-]?)(?<whole>[0-9]+)(?:\.(?<fraction>[0-9]+))?(?:[eE](?<exponent>[+-]?[0-9]+))?\z",
            RegexOptions.CultureInvariant, TimeSpan.FromMilliseconds(100));
        if (!match.Success
            || !decimal.TryParse(text, NumberStyles.AllowLeadingSign | NumberStyles.AllowDecimalPoint
                | NumberStyles.AllowExponent, CultureInfo.InvariantCulture, out var amount))
            throw new JsonException("GPI amount is not a finite supported decimal");

        var exponent = 0;
        if (match.Groups["exponent"].Success
            && (!int.TryParse(match.Groups["exponent"].Value, NumberStyles.AllowLeadingSign,
                CultureInfo.InvariantCulture, out exponent) || exponent is < -1000 or > 1000))
            throw new JsonException("GPI amount exponent is outside the supported range");

        var coefficient = BigInteger.Parse(match.Groups["whole"].Value + match.Groups["fraction"].Value,
            CultureInfo.InvariantCulture);
        var sourceScale = match.Groups["fraction"].Length - exponent;
        var bits = decimal.GetBits(amount);
        var decimalCoefficient = new BigInteger((uint)bits[0])
            + (new BigInteger((uint)bits[1]) << 32) + (new BigInteger((uint)bits[2]) << 64);
        var decimalScale = (bits[3] >> 16) & 0xff;
        if (sourceScale >= decimalScale)
            decimalCoefficient *= BigInteger.Pow(10, sourceScale - decimalScale);
        else
            coefficient *= BigInteger.Pow(10, decimalScale - sourceScale);
        if (coefficient != decimalCoefficient)
            throw new JsonException("GPI amount cannot be represented without rounding");
        return amount;
    }
}