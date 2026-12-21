namespace KoreNet.Ops.Workers.Tests;

using System.Text.Json;
using KoreNet.AzureSql.Grpc;
using KoreNet.Ops.Workers;
using Xunit;

/// <summary>
/// G-P0-007: JSON BankStatementIngest payload -> IngestBankStatementRequest.
/// </summary>
public sealed class BankStatementBridgeMapperTests
{
    private const string FullPayload = """
    {
      "eventType": "BankStatementIngest",
      "messageType": "BankStatementIngest",
      "bankId": "JPMORGAN",
      "bic": "CHASUS33XXX",
      "bankName": "JPMorgan Chase",
      "statementId": "STMT-1",
      "account": "123456789",
      "accountIdentifier": "123456789",
      "currency": "USD",
      "openingBalance": "1000.00",
      "closingBalance": "1150.25",
      "creditTotal": "150.25",
      "debitTotal": "0.00",
      "entryCount": 1,
      "balanced": true,
      "statementDate": "2026-11-18",
      "periodFrom": "2026-11-01",
      "periodTo": "2026-11-18",
      "sourceChannel": "h2h-statement:jpmorgan",
      "sourceFormat": "camt053",
      "sourceFileName": "stmt.xml",
      "sourceSha256": "abcdef0123456789",
      "collectedAt": "2026-11-18T22:00:00Z",
      "correlationId": "corr-1",
      "entries": [
        {
          "entryRef": "R1",
          "side": "CREDIT",
          "amount": "150.25",
          "currency": "USD",
          "valueDate": "2026-11-18",
          "bookingDate": "2026-11-17",
          "counterparty": "Payer Inc",
          "counterpartyAccount": "DE89370400440532013000",
          "remittance": "Invoice 42",
          "uetr": "UETR-1",
          "endToEndId": "E2E-1",
          "bankReference": "BANK-REF-1"
        }
      ]
    }
    """;

    private static JsonElement Parse(string json)
    {
        var doc = JsonDocument.Parse(json);
        return doc.RootElement.Clone();
    }

    [Fact]
    public void Full_payload_maps_every_statement_and_entry_field()
    {
        Assert.True(BankStatementBridgeMapper.TryMapStatementIngest(
            Parse(FullPayload), out var request));

        var s = request.Statement;
        Assert.NotNull(s);
        Assert.Equal("CHASUS33XXX", s.BankBic);
        Assert.Equal("STMT-1", s.StatementId);
        Assert.Equal("123456789", s.AccountIdentifier);
        Assert.Equal("JPMorgan Chase", s.AccountName);
        Assert.Equal("USD", s.Currency);
        Assert.Equal("1000.00", s.OpeningBalance);
        Assert.Equal("1150.25", s.ClosingBalance);
        Assert.Equal("150.25", s.CreditTotal);
        Assert.Equal("0.00", s.DebitTotal);
        Assert.Equal(1, s.EntryCount);
        Assert.True(s.Balanced);
        Assert.Equal("2026-11-18", s.StatementDate);
        Assert.Equal("2026-11-01", s.PeriodFrom);
        Assert.Equal("2026-11-18", s.PeriodTo);
        Assert.Equal("h2h-statement:jpmorgan", s.SourceChannel);
        Assert.Equal("camt053", s.SourceFormat);
        Assert.Equal("stmt.xml", s.SourceFileName);
        Assert.Equal("abcdef0123456789", s.SourceSha256);
        Assert.Equal("2026-11-18T22:00:00Z", s.CollectedAt);
        Assert.Equal("corr-1", s.CorrelationId);
        Assert.Equal("corr-1", request.CorrelationId);

        var e = Assert.Single(request.Entries);
        Assert.Equal("R1", e.EntryRef);
        Assert.Equal("CREDIT", e.Side);
        Assert.Equal("150.25", e.Amount);
        Assert.Equal("USD", e.Currency);
        Assert.Equal("2026-11-18", e.ValueDate);
        Assert.Equal("2026-11-17", e.BookingDate);
        Assert.Equal("Payer Inc", e.Counterparty);
        Assert.Equal("DE89370400440532013000", e.CounterpartyAccount);
        Assert.Equal("Invoice 42", e.Remittance);
        Assert.Equal("UETR-1", e.Uetr);
        Assert.Equal("E2E-1", e.EndToEndId);
        Assert.Equal("BANK-REF-1", e.BankReference);
    }

    [Fact]
    public void Missing_optional_fields_degrade_to_empty_not_throw()
    {
        const string sparse = """
        {
          "eventType": "BankStatementIngest",
          "bic": "TESTBICXXX",
          "statementId": "STMT-SPARSE",
          "entries": []
        }
        """;

        Assert.True(BankStatementBridgeMapper.TryMapStatementIngest(
            Parse(sparse), out var request));

        var s = request.Statement;
        Assert.Equal("TESTBICXXX", s.BankBic);
        Assert.Equal(string.Empty, s.Currency);
        Assert.Equal(string.Empty, s.SourceChannel);
        Assert.Equal(string.Empty, s.SourceSha256);
        Assert.Empty(request.Entries);
    }

    [Fact]
    public void Non_bridge_message_is_rejected()
    {
        Assert.False(BankStatementBridgeMapper.IsBridgeMessage(
            Parse("""{"eventType":"StatementIngested","bic":"X"}""")));
        Assert.False(BankStatementBridgeMapper.TryMapStatementIngest(
            Parse("""{"eventType":"BankCreditObserved"}"""), out _));
    }

    [Fact]
    public void Missing_statement_identity_is_rejected_for_deadletter()
    {
        Assert.False(BankStatementBridgeMapper.TryMapStatementIngest(
            Parse("""{"eventType":"BankStatementIngest","bic":"","statementId":"S"}"""),
            out _));
        Assert.False(BankStatementBridgeMapper.TryMapStatementIngest(
            Parse("""{"eventType":"BankStatementIngest","bic":"B"}"""), out _));
    }

    [Fact]
    public void Json_numbers_are_rendered_as_invariant_decimal_strings()
    {
        const string numeric = """
        {
          "eventType": "BankStatementIngest",
          "bic": "NBBUBEBBXXX",
          "statementId": "STMT-NUM",
          "openingBalance": 1000.5,
          "closingBalance": 1150.75,
          "entryCount": 2,
          "entries": [
            { "entryRef": "E1", "side": "CREDIT", "amount": 150.25, "currency": "EUR" }
          ]
        }
        """;

        Assert.True(BankStatementBridgeMapper.TryMapStatementIngest(
            Parse(numeric), out var request));

        Assert.Equal("1000.5", request.Statement.OpeningBalance);
        Assert.Equal("1150.75", request.Statement.ClosingBalance);
        Assert.Equal("150.25", request.Entries[0].Amount);
        // entryCount was supplied; no reconciliation needed.
        Assert.Equal(2, request.Statement.EntryCount);
    }

    [Fact]
    public void Entry_count_falls_back_to_mapped_entries_when_absent()
    {
        const string noCount = """
        {
          "eventType": "BankStatementIngest",
          "bic": "BIC",
          "statementId": "S1",
          "entries": [
            { "entryRef": "E1", "amount": "1.00" },
            { "entryRef": "E2", "amount": "2.00" }
          ]
        }
        """;

        Assert.True(BankStatementBridgeMapper.TryMapStatementIngest(
            Parse(noCount), out var request));
        Assert.Equal(2, request.Statement.EntryCount);
    }

    [Fact]
    public void Collection_attempt_records_ingested_and_transport_failed()
    {
        Assert.True(BankStatementBridgeMapper.TryMapStatementIngest(
            Parse(FullPayload), out var request));

        var ingested = BankStatementBridgeMapper.BuildCollectionAttempt(
            request, "INGESTED", "ingested");
        Assert.Equal("CHASUS33XXX", ingested.BankBic);
        Assert.Equal("123456789", ingested.AccountIdentifier);
        Assert.Equal("h2h-statement:jpmorgan", ingested.SourceChannel);
        Assert.Equal("INGESTED", ingested.Outcome);
        Assert.Equal(1, ingested.FilesFound);
        Assert.Equal(1, ingested.StatementsIngested);
        Assert.Equal("corr-1", ingested.CorrelationId);

        var failed = BankStatementBridgeMapper.BuildCollectionAttempt(
            request, "TRANSPORT_FAILED", "Unavailable");
        Assert.Equal("TRANSPORT_FAILED", failed.Outcome);
        Assert.Equal(0, failed.StatementsIngested);
    }

    [Fact]
    public void Collection_attempt_defaults_channel_when_source_absent()
    {
        Assert.True(BankStatementBridgeMapper.TryMapStatementIngest(
            Parse("""{"eventType":"BankStatementIngest","bic":"B","statementId":"S"}"""),
            out var request));

        var attempt = BankStatementBridgeMapper.BuildCollectionAttempt(
            request, "INGESTED", "ok");
        Assert.Equal("bank-ledger-ingestion", attempt.SourceChannel);
    }
}
