using System.Text.RegularExpressions;

namespace KoreWorkflow.Fabric.Api;

public static partial class Correlation
{
    public const string Header = "X-Correlation-Id";
    public const string IdempotencyHeader = "Idempotency-Key";

    /// <summary>Mutating API calls must carry a caller-supplied correlation id; reads get one generated.</summary>
    public static async Task Middleware(HttpContext http, Func<Task> next)
    {
        var supplied = http.Request.Headers[Header].ToString();
        var mutating = !HttpMethods.IsGet(http.Request.Method) && !HttpMethods.IsHead(http.Request.Method);
        if (http.Request.Path.StartsWithSegments("/api") && mutating && !Valid(supplied))
        {
            http.Response.StatusCode = StatusCodes.Status400BadRequest;
            await http.Response.WriteAsJsonAsync(new { error = "correlation_id_required", detail = $"{Header} header (8-128 chars, [A-Za-z0-9._:-]) is required" });
            return;
        }
        var id = Valid(supplied) ? supplied : Guid.NewGuid().ToString("D");
        http.Items[Header] = id;
        http.Response.Headers[Header] = id;
        await next();
    }

    public static string Of(HttpContext http) => (string)http.Items[Header]!;

    public static bool Valid(string? value) => value is not null && Pattern().IsMatch(value);

    [GeneratedRegex("^[A-Za-z0-9._:-]{8,128}$")]
    private static partial Regex Pattern();
}
