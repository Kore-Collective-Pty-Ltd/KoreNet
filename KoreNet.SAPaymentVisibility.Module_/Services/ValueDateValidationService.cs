using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using KoreNet.SAPaymentVisibility.Module.Configuration;
using KoreNet.SAPaymentVisibility.Module.Models;
using KoreNet.SAPaymentVisibility.Module.Telemetry;

namespace KoreNet.SAPaymentVisibility.Module.Services;

public interface IValueDateValidationService
{
    ValueDateValidationResult Validate(DateOnly valueDate, PasaRailType rail, DateTime? submissionTimestamp = null);
    bool IsBusinessDay(DateOnly date);
    DateOnly GetNextBusinessDay(DateOnly date);
    bool IsWithinCutoff(PasaRailType rail, DateTime timestamp);
}

public sealed class ValueDateValidationService : IValueDateValidationService
{
    private readonly SAPaymentVisibilityConfig _config;
    private readonly SAVisibilityTelemetry _telemetry;
    private readonly ILogger<ValueDateValidationService> _logger;

    private static readonly TimeZoneInfo SastTimezone = TimeZoneInfo.FindSystemTimeZoneById("Africa/Johannesburg");

    private static readonly HashSet<DateOnly> SouthAfricanPublicHolidays2026 = new()
    {
        new DateOnly(2026, 1, 1),
        new DateOnly(2026, 3, 21),
        new DateOnly(2026, 4, 3),
        new DateOnly(2026, 4, 6),
        new DateOnly(2026, 4, 27),
        new DateOnly(2026, 5, 1),
        new DateOnly(2026, 6, 16),
        new DateOnly(2026, 8, 10),
        new DateOnly(2026, 9, 24),
        new DateOnly(2026, 12, 16),
        new DateOnly(2026, 12, 25),
        new DateOnly(2026, 12, 26),
    };

    private static readonly HashSet<DateOnly> SouthAfricanPublicHolidays2027 = new()
    {
        new DateOnly(2027, 1, 1),
        new DateOnly(2027, 3, 21),
        new DateOnly(2027, 3, 22),
        new DateOnly(2027, 3, 26),
        new DateOnly(2027, 3, 29),
        new DateOnly(2027, 4, 27),
        new DateOnly(2027, 5, 1),
        new DateOnly(2027, 6, 16),
        new DateOnly(2027, 8, 9),
        new DateOnly(2027, 9, 24),
        new DateOnly(2027, 12, 16),
        new DateOnly(2027, 12, 25),
        new DateOnly(2027, 12, 26),
    };

    private static readonly Dictionary<PasaRailType, TimeOnly> CutoffTimes = new()
    {
        [PasaRailType.EFT] = new TimeOnly(16, 0),
        [PasaRailType.RTC] = new TimeOnly(23, 59),
        [PasaRailType.SAMOS] = new TimeOnly(17, 0),
        [PasaRailType.PAYSHAP] = new TimeOnly(23, 59),
        [PasaRailType.SASWITCH] = new TimeOnly(23, 59),
    };

    public ValueDateValidationService(
        IOptions<SAPaymentVisibilityConfig> config,
        SAVisibilityTelemetry telemetry,
        ILogger<ValueDateValidationService> logger)
    {
        _config = config.Value;
        _telemetry = telemetry;
        _logger = logger;
    }

    public ValueDateValidationResult Validate(DateOnly valueDate, PasaRailType rail, DateTime? submissionTimestamp = null)
    {
        var result = new ValueDateValidationResult { ValueDate = valueDate, Rail = rail };
        var now = submissionTimestamp ?? DateTime.UtcNow;
        var sastNow = TimeZoneInfo.ConvertTimeFromUtc(now, SastTimezone);
        var todaySast = DateOnly.FromDateTime(sastNow);

        if (valueDate < todaySast)
        {
            result.IsValid = false;
            result.Reason = $"Value date {valueDate} is in the past (current SAST date: {todaySast})";
            result.SuggestedValueDate = GetNextBusinessDay(todaySast);
            _telemetry.RecordValueDateValidationFailure("past_date");
            _logger.LogWarning("Value date validation failed: {Reason}", result.Reason);
            return result;
        }

        if (!IsBusinessDay(valueDate))
        {
            var nextBizDay = GetNextBusinessDay(valueDate);
            result.IsValid = false;
            result.Reason = $"Value date {valueDate} is not a business day (weekend or SA public holiday)";
            result.SuggestedValueDate = nextBizDay;
            _telemetry.RecordValueDateValidationFailure("non_business_day");
            _logger.LogWarning("Value date validation failed: {Reason}", result.Reason);
            return result;
        }

        if (valueDate == todaySast && !IsWithinCutoff(rail, now))
        {
            var nextBizDay = GetNextBusinessDay(todaySast.AddDays(1));
            result.IsValid = false;
            var cutoff = CutoffTimes.TryGetValue(rail, out var ct) ? ct : new TimeOnly(17, 0);
            result.Reason = $"Past cutoff time for {rail} same-day processing (cutoff: {cutoff:HH:mm} SAST, current: {TimeOnly.FromDateTime(sastNow):HH:mm} SAST)";
            result.SuggestedValueDate = nextBizDay;
            _telemetry.RecordValueDateValidationFailure("past_cutoff");
            _logger.LogWarning("Value date validation failed: {Reason}", result.Reason);
            return result;
        }

        var maxForwardDays = rail switch
        {
            PasaRailType.RTC => 0,
            PasaRailType.PAYSHAP => 0,
            PasaRailType.SAMOS => 0,
            PasaRailType.EFT => 5,
            PasaRailType.SASWITCH => 2,
            _ => 5
        };

        var businessDaysForward = CountBusinessDays(todaySast, valueDate);
        if (businessDaysForward > maxForwardDays)
        {
            result.IsValid = false;
            result.Reason = $"Value date {valueDate} is {businessDaysForward} business days forward, max allowed for {rail}: {maxForwardDays}";
            _telemetry.RecordValueDateValidationFailure("too_far_forward");
            _logger.LogWarning("Value date validation failed: {Reason}", result.Reason);
            return result;
        }

        result.IsValid = true;
        result.Reason = "Value date validated successfully";
        _telemetry.RecordValueDateValidationSuccess();
        return result;
    }

    public bool IsBusinessDay(DateOnly date)
    {
        if (_config.ValueDate.ExcludeWeekends &&
            (date.DayOfWeek == DayOfWeek.Saturday || date.DayOfWeek == DayOfWeek.Sunday))
            return false;

        if (_config.ValueDate.ExcludePublicHolidays && IsPublicHoliday(date))
            return false;

        return true;
    }

    public DateOnly GetNextBusinessDay(DateOnly date)
    {
        var candidate = date;
        while (!IsBusinessDay(candidate))
        {
            candidate = candidate.AddDays(1);
        }
        return candidate;
    }

    public bool IsWithinCutoff(PasaRailType rail, DateTime timestamp)
    {
        var sastTime = TimeZoneInfo.ConvertTimeFromUtc(
            timestamp.Kind == DateTimeKind.Utc ? timestamp : timestamp.ToUniversalTime(),
            SastTimezone);
        var currentTime = TimeOnly.FromDateTime(sastTime);

        if (!CutoffTimes.TryGetValue(rail, out var cutoff))
            cutoff = new TimeOnly(17, 0);

        return currentTime <= cutoff;
    }

    private static bool IsPublicHoliday(DateOnly date)
    {
        return SouthAfricanPublicHolidays2026.Contains(date)
            || SouthAfricanPublicHolidays2027.Contains(date);
    }

    private int CountBusinessDays(DateOnly start, DateOnly end)
    {
        if (end <= start) return 0;
        var count = 0;
        var current = start.AddDays(1);
        while (current <= end)
        {
            if (IsBusinessDay(current)) count++;
            current = current.AddDays(1);
        }
        return count;
    }
}

public sealed class ValueDateValidationResult
{
    public DateOnly ValueDate { get; set; }
    public PasaRailType Rail { get; set; }
    public bool IsValid { get; set; }
    public string Reason { get; set; } = string.Empty;
    public DateOnly? SuggestedValueDate { get; set; }
}
