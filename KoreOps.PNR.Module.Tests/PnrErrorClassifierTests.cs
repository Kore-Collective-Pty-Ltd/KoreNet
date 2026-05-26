using KoreOps.PNR.Module.Services;
using Xunit;

namespace KoreOps.PNR.Module.Tests;

public sealed class PnrErrorClassifierTests
{
    [Theory]
    [InlineData("CRITICAL", PnrErrorSeverity.Critical)]
    [InlineData("critical", PnrErrorSeverity.Critical)]
    [InlineData("FATAL", PnrErrorSeverity.Critical)]
    [InlineData("KILL_SWITCH", PnrErrorSeverity.Critical)]
    [InlineData("HIGH", PnrErrorSeverity.High)]
    [InlineData("error", PnrErrorSeverity.High)]
    [InlineData("FAILED", PnrErrorSeverity.High)]
    [InlineData("BREACH", PnrErrorSeverity.High)]
    [InlineData("MEDIUM", PnrErrorSeverity.Medium)]
    [InlineData("WARN", PnrErrorSeverity.Medium)]
    [InlineData("LOW", PnrErrorSeverity.Low)]
    [InlineData("info", PnrErrorSeverity.Low)]
    public void MapSeverity_recognised_keywords(string input, PnrErrorSeverity expected)
    {
        Assert.Equal(expected, PnrErrorClassifier.MapSeverity(input));
    }

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    [InlineData("   ")]
    [InlineData("not-a-known-severity")]
    public void MapSeverity_unknown_defaults_to_Medium(string? input)
    {
        // Unknown severities still tick a counter so operators can see the
        // event in the SITREP; they just don't trigger the flood detector.
        Assert.Equal(PnrErrorSeverity.Medium, PnrErrorClassifier.MapSeverity(input));
    }

    [Fact]
    public void Classify_extracts_correlation_and_severity()
    {
        var body = """
        {
          "severity": "CRITICAL",
          "source": "payments.engine",
          "event": "PAYMENT_REJECTED",
          "correlationId": "11111111-1111-1111-1111-111111111111",
          "reason": "Compliance pre-screen failed"
        }
        """;

        var c = PnrErrorClassifier.Classify("korenet-payment-errors", body);

        Assert.Equal(PnrErrorSeverity.Critical, c.Severity);
        Assert.Equal("korenet-payment-errors", c.SourceTopic);
        Assert.Equal("payments.engine", c.Source);
        Assert.Equal("PAYMENT_REJECTED", c.Event);
        Assert.Equal("11111111-1111-1111-1111-111111111111", c.CorrelationId);
        Assert.Equal("Compliance pre-screen failed", c.Reason);
        Assert.True(c.ParseSucceeded);
    }

    [Fact]
    public void Classify_supports_camel_and_snake_correlation_ids()
    {
        var snake = PnrErrorClassifier.Classify(
            "korenet-settlement-errors",
            """{"severity":"HIGH","correlation_id":"abc-123","message":"boom"}""");

        Assert.Equal("abc-123", snake.CorrelationId);
        Assert.Equal("boom", snake.Reason);
        Assert.Equal(PnrErrorSeverity.High, snake.Severity);
    }

    [Fact]
    public void Classify_eventType_alias_for_event()
    {
        var c = PnrErrorClassifier.Classify(
            "korenet-payment-errors",
            """{"severity":"CRITICAL","eventType":"PAYMENT_REJECTED"}""");

        Assert.Equal("PAYMENT_REJECTED", c.Event);
    }

    [Fact]
    public void Classify_malformed_JSON_falls_back_to_High_and_marks_parseFailed()
    {
        var c = PnrErrorClassifier.Classify("korenet-payment-errors", "{not-valid-json");

        Assert.Equal(PnrErrorSeverity.High, c.Severity);
        Assert.False(c.ParseSucceeded);
        Assert.Equal("malformed JSON", c.Reason);
    }

    [Fact]
    public void Classify_empty_body_falls_back_to_High_and_marks_parseFailed()
    {
        var c = PnrErrorClassifier.Classify("korenet-settlement-errors", "");

        Assert.Equal(PnrErrorSeverity.High, c.Severity);
        Assert.False(c.ParseSucceeded);
        Assert.Equal("empty body", c.Reason);
    }

    [Fact]
    public void Classify_missing_severity_defaults_to_Medium()
    {
        var c = PnrErrorClassifier.Classify(
            "korenet-payment-errors",
            """{"source":"payments.engine","correlationId":"abc"}""");

        Assert.Equal(PnrErrorSeverity.Medium, c.Severity);
        Assert.True(c.ParseSucceeded);
    }

    [Fact]
    public void Classify_handles_numeric_severity_field_gracefully()
    {
        // A producer could emit severity as a number; we ignore it and fall
        // back to Medium rather than crashing.
        var c = PnrErrorClassifier.Classify(
            "korenet-payment-errors",
            """{"severity":42,"correlationId":"abc"}""");

        // numeric is converted to its string form ("42") which is not a
        // recognised keyword -> Medium.
        Assert.Equal(PnrErrorSeverity.Medium, c.Severity);
        Assert.True(c.ParseSucceeded);
    }

    [Fact]
    public void IsFloodCondition_threshold_met_returns_true()
    {
        var now = new DateTime(2025, 1, 1, 12, 0, 0, DateTimeKind.Utc);
        var window = TimeSpan.FromSeconds(60);
        var timestamps = new[]
        {
            now.AddSeconds(-50),
            now.AddSeconds(-30),
            now.AddSeconds(-10),
        };

        Assert.True(PnrErrorClassifier.IsFloodCondition(timestamps, now, window, threshold: 3));
    }

    [Fact]
    public void IsFloodCondition_below_threshold_returns_false()
    {
        var now = new DateTime(2025, 1, 1, 12, 0, 0, DateTimeKind.Utc);
        var timestamps = new[] { now.AddSeconds(-30), now.AddSeconds(-10) };

        Assert.False(PnrErrorClassifier.IsFloodCondition(
            timestamps, now, TimeSpan.FromSeconds(60), threshold: 3));
    }

    [Fact]
    public void IsFloodCondition_excludes_outside_window()
    {
        var now = new DateTime(2025, 1, 1, 12, 0, 0, DateTimeKind.Utc);
        var timestamps = new[]
        {
            now.AddSeconds(-90),  // outside 60s window
            now.AddSeconds(-80),  // outside 60s window
            now.AddSeconds(-10),  // inside
        };

        Assert.False(PnrErrorClassifier.IsFloodCondition(
            timestamps, now, TimeSpan.FromSeconds(60), threshold: 2));
    }

    [Fact]
    public void IsFloodCondition_zero_threshold_returns_false()
    {
        var now = DateTime.UtcNow;
        Assert.False(PnrErrorClassifier.IsFloodCondition(
            new[] { now }, now, TimeSpan.FromSeconds(60), threshold: 0));
    }

    [Fact]
    public void IsFloodCondition_zero_window_returns_false()
    {
        var now = DateTime.UtcNow;
        Assert.False(PnrErrorClassifier.IsFloodCondition(
            new[] { now }, now, TimeSpan.Zero, threshold: 1));
    }
}
