namespace KoreNet.Ops.Workers;

using System.Globalization;
using System.Text.Json;
using KoreNet.AzureSql.Grpc;

/// <summary>
/// Maps the Python <c>BankStatementIngest</c> Service Bus payload
/// (korenet_infrastructure/banking_rails/bank_ledger_ingestion.py) onto the
/// <see cref="IngestBankStatementRequest"/> gRPC contract (G-P0-007).
/// </summary>
/// <remarks>
/// Tolerant by design: every optional field degrades to null/empty rather than
/// throwing — a statement with partial provenance is still evidence. Only a
/// payload that cannot identify the statement at all is rejected.
/// Money fields are decimal strings end-to-end; JSON numbers are rendered
/// invariantly, never through a binary float.
/// </remarks>
public static class BankStatementBridgeMapper
{
    /// <summary>True when the envelope carries the bridge message type.</summary>
    public static bool IsBridgeMessage(JsonElement root)
    {
        if (root.ValueKind != JsonValueKind.Object)
        {
            return false;
        }

        return StringOf(root, "messageType", "eventType", "event_type")
            is "BankStatementIngest";
    }

    /// <summary>
    /// Build the ingest request. Returns false when the payload lacks the
    /// minimum identity (bank BIC + statement id) — the caller dead-letters.
    /// </summary>
    public static bool TryMapStatementIngest(
        JsonElement root, out IngestBankStatementRequest request)
    {
        request = new IngestBankStatementRequest();
        if (root.ValueKind != JsonValueKind.Object || !IsBridgeMessage(root))
        {
            return false;
        }

        var statement = new BankStatement
        {
            BankBic = Required(root, "bic", "bankBic"),
            StatementId = Required(root, "statementId", "statement_id", "id"),
            AccountIdentifier = Optional(root, "accountIdentifier", "account", "account_id"),
            AccountName = Optional(root, "bankName", "accountName"),
            Currency = Optional(root, "currency"),
            OpeningBalance = Money(root, "openingBalance", "opening_balance"),
            ClosingBalance = Money(root, "closingBalance", "closing_balance"),
            CreditTotal = Money(root, "creditTotal", "credit_total"),
            DebitTotal = Money(root, "debitTotal", "debit_total"),
            EntryCount = (int)Number(root, "entryCount", "entry_count"),
            Balanced = Bool(root, "balanced"),
            StatementDate = Optional(root, "statementDate", "statement_date"),
            PeriodFrom = Optional(root, "periodFrom", "period_from"),
            PeriodTo = Optional(root, "periodTo", "period_to"),
            SourceChannel = Optional(root, "sourceChannel", "source_channel"),
            SourceFormat = Optional(root, "sourceFormat", "source_format"),
            SourceFileName = Optional(root, "sourceFileName", "source_file_name"),
            SourceSha256 = Optional(root, "sourceSha256", "source_sha256"),
            CollectedAt = Optional(root, "collectedAt", "collected_at"),
            CorrelationId = Optional(root, "correlationId", "correlation_id"),
        };

        if (string.IsNullOrWhiteSpace(statement.BankBic)
            || string.IsNullOrWhiteSpace(statement.StatementId))
        {
            return false;
        }

        request.Statement = statement;
        request.CorrelationId = statement.CorrelationId;

        if (root.TryGetProperty("entries", out var entries)
            && entries.ValueKind == JsonValueKind.Array)
        {
            foreach (var entry in entries.EnumerateArray())
            {
                if (entry.ValueKind != JsonValueKind.Object)
                {
                    continue;
                }

                request.Entries.Add(new StatementEntry
                {
                    EntryRef = Optional(entry, "entryRef", "entry_ref", "reference", "id"),
                    Side = Optional(entry, "side", "direction"),
                    Amount = Money(entry, "amount"),
                    Currency = Optional(entry, "currency"),
                    ValueDate = Optional(entry, "valueDate", "value_date", "date"),
                    BookingDate = Optional(entry, "bookingDate", "booking_date"),
                    Counterparty = Optional(entry, "counterparty", "creditorName", "debtorName"),
                    CounterpartyAccount = Optional(
                        entry, "counterpartyAccount", "counterparty_account",
                        "creditorAccount", "debtorAccount"),
                    Remittance = Optional(
                        entry, "remittance", "description", "narrative"),
                    Uetr = Optional(entry, "uetr", "UETR"),
                    EndToEndId = Optional(entry, "endToEndId", "end_to_end_id"),
                    BankReference = Optional(entry, "bankReference", "bank_reference"),
                });
            }
        }

        // entryCount is authoritative on the wire; reconcile defensively when
        // the producer omitted it so the store never records a wrong count.
        if (statement.EntryCount <= 0 && request.Entries.Count > 0)
        {
            statement.EntryCount = request.Entries.Count;
        }

        return true;
    }

    /// <summary>
    /// The collections-table attempt record for this ingest. Outcome is one of
    /// INGESTED / TRANSPORT_FAILED per the G-P0-007 contract.
    /// </summary>
    public static RecordCollectionAttemptRequest BuildCollectionAttempt(
        IngestBankStatementRequest request, string outcome, string detail)
    {
        var s = request.Statement;
        return new RecordCollectionAttemptRequest
        {
            BankBic = s?.BankBic ?? string.Empty,
            AccountIdentifier = s?.AccountIdentifier ?? string.Empty,
            SourceChannel = string.IsNullOrWhiteSpace(s?.SourceChannel)
                ? "bank-ledger-ingestion"
                : s.SourceChannel,
            Outcome = outcome,
            FilesFound = 1,
            StatementsIngested = string.Equals(outcome, "INGESTED", StringComparison.Ordinal)
                ? 1
                : 0,
            Detail = detail ?? string.Empty,
            CorrelationId = request.CorrelationId ?? s?.CorrelationId ?? string.Empty,
        };
    }

    // ---------- tolerant field readers ----------

    private static string Optional(JsonElement el, params string[] names)
        => StringOf(el, names) ?? string.Empty;

    private static string Required(JsonElement el, params string[] names)
        => StringOf(el, names) ?? string.Empty;

    private static string? StringOf(JsonElement el, params string[] names)
    {
        foreach (var name in names)
        {
            if (!el.TryGetProperty(name, out var prop))
            {
                continue;
            }

            switch (prop.ValueKind)
            {
                case JsonValueKind.String:
                    var text = prop.GetString()?.Trim();
                    if (!string.IsNullOrEmpty(text))
                    {
                        return text;
                    }

                    break;
                case JsonValueKind.Number:
                    return prop.GetRawText();
                case JsonValueKind.True:
                case JsonValueKind.False:
                    return prop.GetRawText();
            }
        }

        return null;
    }

    /// <summary>
    /// Money as an invariant decimal string. Accepts a JSON string verbatim
    /// (producer already emits exact decimals) or a JSON number rendered via
    /// GetDecimal — never through double.
    /// </summary>
    private static string Money(JsonElement el, params string[] names)
    {
        foreach (var name in names)
        {
            if (!el.TryGetProperty(name, out var prop))
            {
                continue;
            }

            switch (prop.ValueKind)
            {
                case JsonValueKind.String:
                    var text = prop.GetString()?.Trim();
                    if (!string.IsNullOrEmpty(text))
                    {
                        return text;
                    }

                    break;
                case JsonValueKind.Number:
                    try
                    {
                        return prop.GetDecimal().ToString(CultureInfo.InvariantCulture);
                    }
                    catch (FormatException)
                    {
                        return prop.GetRawText();
                    }
            }
        }

        return string.Empty;
    }

    private static double Number(JsonElement el, params string[] names)
    {
        foreach (var name in names)
        {
            if (el.TryGetProperty(name, out var prop)
                && prop.ValueKind == JsonValueKind.Number
                && prop.TryGetDouble(out var value))
            {
                return value;
            }

            if (prop.ValueKind == JsonValueKind.String
                && double.TryParse(prop.GetString(), NumberStyles.Any,
                    CultureInfo.InvariantCulture, out var parsed))
            {
                return parsed;
            }
        }

        return 0;
    }

    private static bool Bool(JsonElement el, params string[] names)
    {
        foreach (var name in names)
        {
            if (!el.TryGetProperty(name, out var prop))
            {
                continue;
            }

            if (prop.ValueKind is JsonValueKind.True or JsonValueKind.False)
            {
                return prop.GetBoolean();
            }

            if (prop.ValueKind == JsonValueKind.String
                && bool.TryParse(prop.GetString(), out var parsed))
            {
                return parsed;
            }
        }

        return false;
    }
}
