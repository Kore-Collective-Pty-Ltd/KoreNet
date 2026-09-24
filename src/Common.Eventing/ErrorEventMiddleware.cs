using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Logging;

namespace KoreNet.Common.Eventing;

/// <summary>
/// ASP.NET Core middleware: catches every unhandled exception, publishes an ErrorEvent,
/// and returns 500 — never swallows.
/// </summary>
public sealed class ErrorEventMiddleware
{
    private readonly RequestDelegate _next;
    private readonly IEventPublisher _publisher;
    private readonly ILogger _log;
    private readonly string _component;
    private readonly string _errorTopic;

    public ErrorEventMiddleware(
        RequestDelegate next,
        IEventPublisher publisher,
        ILogger log,
        string component,
        string errorTopic = ServiceBusTopics.InfrastructureErrors)
    {
        _next       = next;
        _publisher  = publisher;
        _log        = log;
        _component  = component;
        _errorTopic = errorTopic;
    }

    public async Task InvokeAsync(HttpContext ctx)
    {
        try
        {
            await _next(ctx);
        }
        catch (Exception ex)
        {
            var correlationId = ctx.TraceIdentifier;
            _log.LogCritical(ex,
                "Unhandled exception in {Component}. CorrelationId={CorrelationId}",
                _component, correlationId);

            var error = new ErrorEvent
            {
                ErrorCode     = ErrorCodes.UnhandledException,
                Message       = ex.Message,
                Component     = _component,
                Severity      = ErrorSeverity.Critical,
                Stack         = ex.ToString(),
                CorrelationId = correlationId
            };

            // Publish to Service Bus — fire best-effort, log if it fails
            try
            {
                await _publisher.PublishErrorAsync(error, _errorTopic);
            }
            catch (Exception pubEx)
            {
                _log.LogCritical(pubEx,
                    "Failed to publish ErrorEvent for unhandled exception in {Component}", _component);
            }

            ctx.Response.StatusCode  = 500;
            ctx.Response.ContentType = "application/json";
            await ctx.Response.WriteAsync(
                $"{{\"error\":\"internal_server_error\",\"correlationId\":\"{correlationId}\"}}");
        }
    }
}
