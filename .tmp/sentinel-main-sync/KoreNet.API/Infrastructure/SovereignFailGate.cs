using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Infrastructure;

/// <summary>Consistent fail-gated HTTP responses � no synthetic success, no override bypass.</summary>
public static class SovereignFailGate
{
    public static IActionResult Fail(
        int statusCode,
        string failGate,
        string error,
        object? context = null) =>
        new ObjectResult(new
        {
            success = false,
            failGated = true,
            failGate,
            error,
            context,
            timestamp = DateTime.UtcNow.ToString("O")
        })
        { StatusCode = statusCode };

    public static IActionResult BadRequest(string failGate, string error, object? context = null) =>
        Fail(400, failGate, error, context);

    public static IActionResult Forbidden(string failGate, string error, object? context = null) =>
        Fail(403, failGate, error, context);

    public static IActionResult ServiceUnavailable(string failGate, string error, object? context = null) =>
        Fail(503, failGate, error, context);

    public static IActionResult Gateway(string failGate, string error, object? context = null) =>
        Fail(502, failGate, error, context);
}
