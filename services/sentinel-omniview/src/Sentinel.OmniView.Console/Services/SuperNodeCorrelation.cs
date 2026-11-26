namespace Sentinel.OmniView.Console.Services;

/// <summary>Propagates X-Correlation-Id on SuperNode read endpoints (generated when absent).</summary>
public static class SuperNodeCorrelation
{
    public const string Header = "X-Correlation-Id";

    public static string Apply(HttpContext context)
    {
        var supplied = context.Request.Headers[Header].FirstOrDefault();
        var correlationId = !string.IsNullOrWhiteSpace(supplied) && supplied.Length <= 128
            ? supplied
            : Guid.NewGuid().ToString("N");
        context.Response.Headers[Header] = correlationId;
        return correlationId;
    }
}
