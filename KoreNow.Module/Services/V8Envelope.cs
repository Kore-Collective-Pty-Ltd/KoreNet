using System;
using System.Text.Json.Nodes;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;

namespace KoreNow.Module.Services;

/// <summary>
/// Response envelope for the /v8 surface — every payload carries an explicit
/// data provenance tag: "declared" (spec-stated, not measured/attested) or
/// "live" (computed from the running platform).
/// </summary>
public static class V8Envelope
{
    public const string SourceDeclared = "declared";
    public const string SourceLive = "live";

    public static object Ok(object? data, string source, string specId, HttpRequest request) => new
    {
        data,
        source,
        specId,
        service = "KoreNow",
        version = "8.0.0-omniverse",
        correlationId = CorrelationId(request),
        timestamp = DateTimeOffset.UtcNow
    };

    /// <summary>Fail-closed response when a backing spec did not load.</summary>
    public static IActionResult SpecUnavailable(string specName) =>
        new ObjectResult(new
        {
            error = "SPEC_UNAVAILABLE",
            spec = specName,
            message = "Backing spec failed to load; refusing to fabricate data."
        })
        { StatusCode = 503 };

    public static string? CorrelationId(HttpRequest request) =>
        request.Headers["X-Correlation-Id"].FirstOrDefault()
        ?? request.HttpContext.TraceIdentifier;
}
