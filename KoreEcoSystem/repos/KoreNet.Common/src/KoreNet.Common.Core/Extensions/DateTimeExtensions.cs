namespace KoreNet.Common.Core.Extensions;

/// <summary>Date/time utility extensions for SLA calculations and business day handling.</summary>
public static class DateTimeExtensions
{
    public static DateTimeOffset AddBusinessDays(this DateTimeOffset date, int days)
    {
        if (days < 0)
            throw new ArgumentOutOfRangeException(nameof(days), "Business days must be non-negative.");
        var result = date;
        while (days > 0)
        {
            result = result.AddDays(1);
            if (result.DayOfWeek != DayOfWeek.Saturday && result.DayOfWeek != DayOfWeek.Sunday)
                days--;
        }
        return result;
    }

    public static bool IsBusinessDay(this DateTimeOffset date) =>
        date.DayOfWeek != DayOfWeek.Saturday && date.DayOfWeek != DayOfWeek.Sunday;

    public static int BusinessDaysBetween(DateTimeOffset start, DateTimeOffset end)
    {
        if (end < start) return -BusinessDaysBetween(end, start);
        var count = 0;
        var current = start;
        while (current < end)
        {
            current = current.AddDays(1);
            if (current.IsBusinessDay()) count++;
        }
        return count;
    }
}
