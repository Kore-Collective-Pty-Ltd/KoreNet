using KoreNet.Workspace.Core.FailGate;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.Workspace.Host.Middleware;

public sealed class WorkspaceFailGateMiddleware
{
    private readonly RequestDelegate _next;
    private readonly ILogger<WorkspaceFailGateMiddleware> _logger;

    public WorkspaceFailGateMiddleware(RequestDelegate next, ILogger<WorkspaceFailGateMiddleware> logger)
    {
        _next = next;
        _logger = logger;
    }

    public async Task InvokeAsync(HttpContext context, IWorkspaceFailGateAuditPublisher auditPublisher)
    {
        try
        {
            await _next(context);
        }
        catch (WorkspaceFailGateException ex)
        {
            await EmitAuditEventSafeAsync(context, ex, auditPublisher, context.RequestAborted);
            await WriteProblemAsync(context, ex.StatusCode, ex.Code, ex.Message, ex.CorrelationId, ex.Severity, context.RequestAborted);
        }
        catch (Exception ex)
        {
            var correlationId = ResolveCorrelationId(context);
            var failGate = new WorkspaceFailGateException(
                WorkspaceFailGateCodes.UnhandledError,
                "Unhandled workspace exception.",
                correlationId,
                StatusCodes.Status500InternalServerError,
                "CRITICAL",
                ex);

            _logger.LogError(ex,
                "Unhandled workspace exception. correlationId={CorrelationId}",
                correlationId);

            await EmitAuditEventSafeAsync(context, failGate, auditPublisher, context.RequestAborted);
            await WriteProblemAsync(context, failGate.StatusCode, failGate.Code, failGate.Message, failGate.CorrelationId, failGate.Severity, context.RequestAborted);
        }
    }

    private async Task EmitAuditEventSafeAsync(HttpContext context, WorkspaceFailGateException ex, IWorkspaceFailGateAuditPublisher auditPublisher, CancellationToken ct)
    {
        var auditEvent = new WorkspaceFailGateAuditEvent(
            ex.CorrelationId,
            ex.Code,
            ex.Severity,
            "KoreNet.Workspace.Host",
            ex.Message,
            DateTime.UtcNow,
            new Dictionary<string, string>
            {
                ["path"] = context.Request.Path,
                ["method"] = context.Request.Method,
                ["traceId"] = context.TraceIdentifier
            });

        try
        {
            _logger.LogError(
                "Workspace failgate triggered. code={Code}, severity={Severity}, correlationId={CorrelationId}, path={Path}",
                ex.Code,
                ex.Severity,
                ex.CorrelationId,
                context.Request.Path);

            await auditPublisher.PublishAsync(auditEvent, ct);
        }
        catch (Exception publishEx)
        {
            _logger.LogCritical(publishEx,
                "Workspace failgate audit publish failed. code={Code}, correlationId={CorrelationId}",
                ex.Code,
                ex.CorrelationId);
        }
    }

    private static async Task WriteProblemAsync(
        HttpContext context,
        int statusCode,
        string code,
        string detail,
        string correlationId,
        string severity,
        CancellationToken ct)
    {
        if (context.Response.HasStarted)
        {
            return;
        }

        context.Response.Clear();
        context.Response.StatusCode = statusCode;

        var problem = new ProblemDetails
        {
            Status = statusCode,
            Title = "Workspace failgate rejection",
            Detail = detail,
            Type = "https://korenet.cloud/errors/failgate"
        };

        problem.Extensions["code"] = code;
        problem.Extensions["correlationId"] = correlationId;
        problem.Extensions["severity"] = severity;

        await context.Response.WriteAsJsonAsync(problem, cancellationToken: ct);
    }

    private static string ResolveCorrelationId(HttpContext context)
    {
        if (context.Request.Headers.TryGetValue("x-correlation-id", out var correlation) && !string.IsNullOrWhiteSpace(correlation))
        {
            return correlation.ToString();
        }

        return context.TraceIdentifier;
    }
}
