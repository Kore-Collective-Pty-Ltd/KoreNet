namespace KoreNet.Shared.Helpers;

/// <summary>
/// DateTime helper utilities
/// </summary>
public static class DateTimeHelper
{
    /// <summary>
    /// Gets the current UTC timestamp in ISO 8601 format
    /// </summary>
    public static string GetIso8601Timestamp()
    {
        return DateTime.UtcNow.ToString("O");
    }
    
    /// <summary>
    /// Gets the current Unix timestamp in seconds
    /// </summary>
    public static long GetUnixTimestamp()
    {
        return DateTimeOffset.UtcNow.ToUnixTimeSeconds();
    }
    
    /// <summary>
    /// Gets the current Unix timestamp in milliseconds
    /// </summary>
    public static long GetUnixTimestampMillis()
    {
        return DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
    }
    
    /// <summary>
    /// Converts Unix timestamp to DateTime
    /// </summary>
    public static DateTime FromUnixTimestamp(long unixTimestamp)
    {
        return DateTimeOffset.FromUnixTimeSeconds(unixTimestamp).UtcDateTime;
    }
    
    /// <summary>
    /// Converts Unix timestamp in milliseconds to DateTime
    /// </summary>
    public static DateTime FromUnixTimestampMillis(long unixTimestampMillis)
    {
        return DateTimeOffset.FromUnixTimeMilliseconds(unixTimestampMillis).UtcDateTime;
    }
    
    /// <summary>
    /// Checks if a datetime is within business hours (9 AM - 5 PM UTC)
    /// </summary>
    public static bool IsWithinBusinessHours(DateTime dateTime)
    {
        var utcTime = dateTime.ToUniversalTime();
        return utcTime.Hour >= 9 && utcTime.Hour < 17 && 
               utcTime.DayOfWeek != DayOfWeek.Saturday && 
               utcTime.DayOfWeek != DayOfWeek.Sunday;
    }
    
    /// <summary>
    /// Gets the next business day
    /// </summary>
    public static DateTime GetNextBusinessDay(DateTime fromDate)
    {
        var nextDay = fromDate.AddDays(1);
        while (nextDay.DayOfWeek == DayOfWeek.Saturday || nextDay.DayOfWeek == DayOfWeek.Sunday)
        {
            nextDay = nextDay.AddDays(1);
        }
        return nextDay;
    }
}
