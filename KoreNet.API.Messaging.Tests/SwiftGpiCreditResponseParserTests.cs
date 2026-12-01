using System.Text.Json;
using KoreNet.API.Services;
using Xunit;

namespace KoreNet.API.Messaging.Tests;

public sealed class SwiftGpiCreditResponseParserTests
{
    [Theory]
    [InlineData("\"12345678901234567890.12345678\"", "12345678901234567890.12345678")]
    [InlineData("12345678901234567890.12345678", "12345678901234567890.12345678")]
    [InlineData("\"1.25\"", "1.25")]
    [InlineData("1.25e2", "125")]
    [InlineData("\"0.0000000000000000000000000001\"", "0.0000000000000000000000000001")]
    [InlineData("\"-1.25\"", "-1.25")]
    public void ReadsExactDecimalStringsAndNumbers(string amount, string expected)
    {
        var result = SwiftGpiCreditResponseParser.Parse("test-uetr",
            "{\"credited\":true,\"amount\":" + amount + "}");
        Assert.Equal(decimal.Parse(expected, System.Globalization.CultureInfo.InvariantCulture), result.Amount);
    }

    [Theory]
    [InlineData("\"NaN\"")]
    [InlineData("\"Infinity\"")]
    [InlineData("\"1,234.50\"")]
    [InlineData("\" 1.25 \"")]
    [InlineData("true")]
    [InlineData("{}")]
    [InlineData("\"79228162514264337593543950336\"")]
    [InlineData("\"0.12345678901234567890123456789\"")]
    [InlineData("0.12345678901234567890123456789")]
    [InlineData("\"1e-100\"")]
    public void RejectsInvalidOrRoundedAmounts(string amount)
    {
        Assert.Throws<JsonException>(() => SwiftGpiCreditResponseParser.Parse("test-uetr",
            "{\"credited\":true,\"amount\":" + amount + "}"));
    }

    [Fact]
    public void PreservesInternalEscrowEvidenceAndSourceTimestamp()
    {
        var result = SwiftGpiCreditResponseParser.Parse("test-uetr",
            "{\"uetr\":\"test-uetr\",\"credited\":true,\"creditBasis\":\"escrow_lock\","
            + "\"evidenceState\":\"partial\",\"amount\":\"25.00\",\"currency\":\"ZAR\","
            + "\"confirmedAt\":\"2026-10-14T10:00:00+02:00\"}");
        Assert.True(result.Credited);
        Assert.Equal("escrow_lock", result.CreditBasis);
        Assert.Equal("partial", result.EvidenceState);
        Assert.Equal(new DateTime(2026, 10, 14, 8, 0, 0, DateTimeKind.Utc), result.ConfirmedAt);
        Assert.Equal(DateTimeKind.Utc, result.ConfirmedAt!.Value.Kind);
        Assert.Equal("2026-10-14T10:00:00+02:00", result.ConfirmedAtSource);
    }

    [Fact]
    public void DoesNotInferTimezoneForUnspecifiedSourceTimestamp()
    {
        var result = SwiftGpiCreditResponseParser.Parse("test-uetr",
            "{\"credited\":true,\"confirmedAt\":\"2026-10-14T10:00:00\"}");
        Assert.Equal(new DateTime(2026, 10, 14, 10, 0, 0), result.ConfirmedAt);
        Assert.Equal(DateTimeKind.Unspecified, result.ConfirmedAt!.Value.Kind);
        Assert.Equal("2026-10-14T10:00:00", result.ConfirmedAtSource);
    }

    [Theory]
    [InlineData("{\"credited\":false,\"amount\":null}")]
    [InlineData("{\"credited\":false}")]
    [InlineData("{\"credited\":false,\"confirmedAt\":\"\"}")]
    [InlineData("{\"credited\":true,\"creditBasis\":\"bank_ack\",\"amount\":null}")]
    [InlineData("{\"credited\":true,\"creditBasis\":\"bank_ack\",\"confirmedAt\":\"\"}")]
    public void DoesNotInventMissingAmountsOrTimestamps(string body)
    {
        var result = SwiftGpiCreditResponseParser.Parse("test-uetr", body);
        Assert.Null(result.Amount);
        Assert.Null(result.ConfirmedAt);
    }

    [Theory]
    [InlineData("{\"credited\":\"true\"}")]
    [InlineData("{}")]
    [InlineData("[]")]
    [InlineData("{\"credited\":false,\"credited\":true}")]
    [InlineData("{\"credited\":true,\"uetr\":\"different-uetr\"}")]
    [InlineData("{\"credited\":true,\"creditBasis\":42}")]
    [InlineData("{\"credited\":true,\"confirmedAt\":\"invalid\"}")]
    public void RejectsMalformedOrMismatchedEvidence(string body)
    {
        Assert.Throws<JsonException>(() => SwiftGpiCreditResponseParser.Parse("test-uetr", body));
    }
}