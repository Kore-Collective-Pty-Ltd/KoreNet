using System.Globalization;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using CoreBanking.Connectors.Module.Abstractions;

namespace CoreBanking.Connectors.Module.Services;

public static class CoreBankingReadPayloadValidator
{
    internal const int MaximumBodyBytes = 1024 * 1024;
    private const int MaximumArrayRecords = 10000;
    private static readonly UTF8Encoding StrictUtf8 = new(false, true);
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNameCaseInsensitive = true,
        Converters = { new ExactDecimalConverter(), new ExactTimestampConverter() }
    };

    public static bool IsValid(string relativePathAndQuery, string body)
    {
        if (!IsApprovedRoute(relativePathAndQuery) || body == null || body.Length > MaximumBodyBytes)
            return false;

        try
        {
            if (StrictUtf8.GetByteCount(body) > MaximumBodyBytes)
                return false;
            using var document = JsonDocument.Parse(body);
            var root = document.RootElement;
            RejectDuplicateFields(root);
            var path = relativePathAndQuery.Split('?', 2)[0];
            var segments = path.Split('/');
            if (path.Equals("health", StringComparison.OrdinalIgnoreCase))
                return Text(root, "status")?.Equals("healthy", StringComparison.OrdinalIgnoreCase) == true
                    && Field(root, "success").ValueKind is JsonValueKind.Undefined or JsonValueKind.True;

            if (path.Equals("api/v1/accounts/discover", StringComparison.OrdinalIgnoreCase))
                return ArrayMatches(root, account => account.Deserialize<DiscoveredAccount>(JsonOptions) != null
                    && Text(account, "accountId") != null
                    && Text(account, "accountNumber") != null && Text(account, "accountType") != null
                    && Currency(account) && Text(account, "status") != null);

            var requestedId = Uri.UnescapeDataString(segments[3]);
            if (segments.Length == 5 && segments[2].Equals("transactions", StringComparison.OrdinalIgnoreCase))
            {
                if (segments[4].Equals("artifacts", StringComparison.OrdinalIgnoreCase))
                    return ArrayMatches(root, artifact => artifact.Deserialize<BankingArtifact>(JsonOptions) != null
                        && Text(artifact, "transactionId") == requestedId
                        && Text(artifact, "artifactId") != null && Text(artifact, "artifactType") != null
                        && Date(artifact, "retrievedAt")
                        && (Text(artifact, "content") != null || Text(artifact, "contentUrl") != null));
                if (segments[4].Equals("status", StringComparison.OrdinalIgnoreCase))
                    return Boolean(root, "success") && root.Deserialize<PostingStatusResult>(JsonOptions) != null
                        && Text(root, "transactionId") == requestedId
                        && Text(root, "postingState") is PostingStates.PENDING or PostingStates.POSTED
                            or PostingStates.REJECTED or PostingStates.REVERSED or PostingStates.HELD
                            or PostingStates.SUSPENSE or PostingStates.UNKNOWN;
            }
            if (segments.Length == 5 && segments[2].Equals("accounts", StringComparison.OrdinalIgnoreCase))
            {
                if (segments[4].Equals("balance", StringComparison.OrdinalIgnoreCase))
                    return Boolean(root, "success") && root.Deserialize<LedgerStateResult>(JsonOptions) != null
                        && Text(root, "accountId") == requestedId
                        && Number(root, "bookBalance") && Number(root, "availableBalance")
                        && Currency(root) && Date(root, "asOfDate") && Date(root, "lastUpdated");
                if (segments[4].Equals("transactions", StringComparison.OrdinalIgnoreCase))
                    return ArrayMatches(root, transaction => transaction.Deserialize<CoreBankingTransaction>(JsonOptions) != null
                        && Text(transaction, "accountId") == requestedId
                        && Text(transaction, "transactionId") != null && Text(transaction, "transactionType") != null
                        && Number(transaction, "amount") && Currency(transaction)
                        && Date(transaction, "valueDate") && Date(transaction, "bookingDate")
                        && Text(transaction, "postingStatus") != null);
            }
            if (segments.Length == 4 && segments[2].Equals("nostro", StringComparison.OrdinalIgnoreCase))
                return Boolean(root, "success") && root.Deserialize<NostroQueryResult>(JsonOptions) != null
                    && Text(root, "nostroAccountId") == requestedId
                    && Number(root, "openingBalance") && Number(root, "closingBalance")
                    && Currency(root) && Date(root, "asOfDate");
            return false;
        }
        catch (JsonException)
        {
            return false;
        }
        catch (OverflowException)
        {
            return false;
        }
        catch (EncoderFallbackException)
        {
            return false;
        }
    }

    /// <summary>
    /// Returns true when the relative path/query is an approved read route.
    /// Public so upstream callers (e.g. KORS go-live discovery) can pre-flight
    /// whether an identifier is expressible as a single safe path segment
    /// before issuing a request that would be rejected fail-closed.
    /// </summary>
    public static bool IsApprovedRoute(string relativePathAndQuery)
    {
        if (string.IsNullOrWhiteSpace(relativePathAndQuery)
            || relativePathAndQuery.Any(character => char.IsWhiteSpace(character) || char.IsControl(character)
                || character is '\\' or '#')
            || !Uri.TryCreate(relativePathAndQuery, UriKind.Relative, out _))
            return false;

        for (var index = 0; index < relativePathAndQuery.Length; index++)
        {
            if (relativePathAndQuery[index] != '%') continue;
            if (index + 2 >= relativePathAndQuery.Length || !Uri.IsHexDigit(relativePathAndQuery[index + 1])
                || !Uri.IsHexDigit(relativePathAndQuery[index + 2]))
                return false;
            index += 2;
        }

        var path = relativePathAndQuery.Split('?', 2)[0];
        var segments = path.Split('/');
        foreach (var segment in segments)
        {
            var decoded = Uri.UnescapeDataString(segment);
            if (decoded.Length == 0 || decoded is "." or ".."
                || decoded.Any(character => char.IsWhiteSpace(character) || char.IsControl(character)
                    || character is '/' or '\\' or '?' or '#' or '%' or ':'))
                return false;
        }

        if (path.Equals("health", StringComparison.OrdinalIgnoreCase)
            || path.Equals("api/v1/accounts/discover", StringComparison.OrdinalIgnoreCase))
            return true;
        if (segments.Length is not (4 or 5)
            || !segments[0].Equals("api", StringComparison.OrdinalIgnoreCase)
            || !segments[1].Equals("v1", StringComparison.OrdinalIgnoreCase))
            return false;
        if (segments.Length == 4)
            return segments[2].Equals("nostro", StringComparison.OrdinalIgnoreCase);
        return (segments[2].Equals("accounts", StringComparison.OrdinalIgnoreCase)
                && (segments[4].Equals("balance", StringComparison.OrdinalIgnoreCase)
                    || segments[4].Equals("transactions", StringComparison.OrdinalIgnoreCase)))
            || (segments[2].Equals("transactions", StringComparison.OrdinalIgnoreCase)
                && (segments[4].Equals("status", StringComparison.OrdinalIgnoreCase)
                    || segments[4].Equals("artifacts", StringComparison.OrdinalIgnoreCase)));
    }

    private static void RejectDuplicateFields(JsonElement value)
    {
        if (value.ValueKind == JsonValueKind.Object)
        {
            var names = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            foreach (var property in value.EnumerateObject())
            {
                if (!names.Add(property.Name)) throw new JsonException("Ambiguous provider response field");
                RejectDuplicateFields(property.Value);
            }
        }
        else if (value.ValueKind == JsonValueKind.Array)
        {
            if (value.GetArrayLength() > MaximumArrayRecords)
                throw new JsonException("Provider record limit exceeded");
            foreach (var item in value.EnumerateArray()) RejectDuplicateFields(item);
        }
    }

    private static JsonElement Field(JsonElement value, string name)
    {
        if (value.ValueKind != JsonValueKind.Object)
            return default;
        foreach (var property in value.EnumerateObject())
        {
            if (property.Name.Equals(name, StringComparison.OrdinalIgnoreCase))
                return property.Value;
        }
        return default;
    }

    private static string? Text(JsonElement value, string name) =>
        Field(value, name) is var field && field.ValueKind == JsonValueKind.String
            && !string.IsNullOrWhiteSpace(field.GetString()) ? field.GetString() : null;

    private static bool Boolean(JsonElement value, string name) =>
        Field(value, name).ValueKind is JsonValueKind.True or JsonValueKind.False;

    private static bool Number(JsonElement value, string name) =>
        Field(value, name) is var field && field.ValueKind == JsonValueKind.Number
            && field.TryGetDecimal(out var amount)
            && NormalizeNumber(field.GetRawText()) == NormalizeNumber(amount.ToString(CultureInfo.InvariantCulture));

    private static bool Date(JsonElement value, string name) =>
        IsExactTimestamp(Field(value, name));

    private static bool IsExactTimestamp(JsonElement value)
    {
        if (value.ValueKind != JsonValueKind.String)
            return false;
        var timestamp = value.GetString()!;
        var offsetLength = timestamp.EndsWith('Z') ? 1 :
            timestamp.Length >= 6 && timestamp[^6] is '+' or '-' && timestamp[^3] == ':' ? 6 : 0;
        var timeLength = timestamp.Length - offsetLength;
        return offsetLength != 0 && !timestamp.EndsWith("-00:00", StringComparison.Ordinal)
            && (timeLength == 19 || (timeLength is >= 21 and <= 27 && timestamp[19] == '.'))
            && value.TryGetDateTimeOffset(out _);
    }

    private static (string Digits, long Exponent) NormalizeNumber(string number)
    {
        var exponentIndex = number.IndexOfAny(new[] { 'e', 'E' });
        long exponent = 0;
        if (exponentIndex >= 0)
        {
            if (!long.TryParse(number.AsSpan(exponentIndex + 1), NumberStyles.AllowLeadingSign,
                CultureInfo.InvariantCulture, out exponent))
                throw new JsonException("Amount exponent is out of range");
            number = number[..exponentIndex];
        }
        var negative = number.StartsWith('-');
        if (negative) number = number[1..];
        var decimalIndex = number.IndexOf('.');
        if (decimalIndex >= 0)
        {
            exponent = checked(exponent - (number.Length - decimalIndex - 1));
            number = number.Remove(decimalIndex, 1);
        }
        number = number.TrimStart('0');
        if (number.Length == 0) return ("0", 0);
        var digits = number.TrimEnd('0');
        exponent = checked(exponent + number.Length - digits.Length);
        return (negative ? "-" + digits : digits, exponent);
    }

    private static bool Currency(JsonElement value) =>
        Text(value, "currency") is { Length: 3 } currency && currency.All(character => character is >= 'A' and <= 'Z');

    private static bool ArrayMatches(JsonElement value, Func<JsonElement, bool> predicate) =>
        value.ValueKind == JsonValueKind.Array && value.GetArrayLength() <= MaximumArrayRecords
            && value.EnumerateArray().All(predicate);

    private sealed class ExactDecimalConverter : JsonConverter<decimal>
    {
        public override decimal Read(ref Utf8JsonReader reader, Type typeToConvert, JsonSerializerOptions options)
        {
            using var document = JsonDocument.ParseValue(ref reader);
            var value = document.RootElement;
            if (value.ValueKind != JsonValueKind.Number || !value.TryGetDecimal(out var amount)
                || NormalizeNumber(value.GetRawText()) != NormalizeNumber(amount.ToString(CultureInfo.InvariantCulture)))
                throw new JsonException("Amount is not an exact decimal");
            return amount;
        }

        public override void Write(Utf8JsonWriter writer, decimal value, JsonSerializerOptions options) =>
            writer.WriteNumberValue(value);
    }

    private sealed class ExactTimestampConverter : JsonConverter<DateTime>
    {
        public override DateTime Read(ref Utf8JsonReader reader, Type typeToConvert, JsonSerializerOptions options)
        {
            using var document = JsonDocument.ParseValue(ref reader);
            if (!IsExactTimestamp(document.RootElement))
                throw new JsonException("Timestamp must have an explicit offset and exact tick precision");
            return document.RootElement.GetDateTimeOffset().UtcDateTime;
        }

        public override void Write(Utf8JsonWriter writer, DateTime value, JsonSerializerOptions options) =>
            writer.WriteStringValue(value);
    }
}
