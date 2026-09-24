using System;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using KoreReconcile.Services.Connectors;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.ModelBinding;

namespace KoreNet.API.Controllers;

public sealed record BankObservationInput(string EntityId, string BankCode, string Uetr, decimal Amount, string Currency)
{
    public override string ToString() => nameof(BankObservationInput);
}

[ApiController]
[Authorize(Policy = "ZeroTrust")]
[Route("api/bank-observations")]
[RequestSizeLimit(16384)]
public sealed class BankObservationController : ControllerBase
{
    private readonly BankObservationCollector _collector;
    private readonly IBankObservationEntitlements _entitlements;
    private readonly IBankObservationAuditSink _audit;

    public BankObservationController(BankObservationCollector collector,
        IBankObservationEntitlements entitlements, IBankObservationAuditSink audit)
    {
        ArgumentNullException.ThrowIfNull(collector);
        ArgumentNullException.ThrowIfNull(entitlements);
        ArgumentNullException.ThrowIfNull(audit);
        _collector = collector;
        _entitlements = entitlements;
        _audit = audit;
    }

    [HttpPost("ack")]
    public Task<IActionResult> Ack([FromBody(EmptyBodyBehavior = EmptyBodyBehavior.Allow)] BankObservationInput? input,
        CancellationToken cancellationToken) => Collect(input, BankObservationOperation.Ack, cancellationToken);

    [HttpPost("nostro")]
    public Task<IActionResult> Nostro([FromBody(EmptyBodyBehavior = EmptyBodyBehavior.Allow)] BankObservationInput? input,
        CancellationToken cancellationToken) => Collect(input, BankObservationOperation.Nostro, cancellationToken);

    [HttpPost("gpi")]
    public Task<IActionResult> Gpi([FromBody(EmptyBodyBehavior = EmptyBodyBehavior.Allow)] BankObservationInput? input,
        CancellationToken cancellationToken) => Collect(input, BankObservationOperation.Gpi, cancellationToken);

    [HttpPost("inbound")]
    public Task<IActionResult> Inbound([FromBody(EmptyBodyBehavior = EmptyBodyBehavior.Allow)] BankObservationInput? input,
        CancellationToken cancellationToken) => Collect(input, BankObservationOperation.Inbound, cancellationToken);

    private async Task<IActionResult> Collect(BankObservationInput? input, BankObservationOperation operation,
        CancellationToken cancellationToken)
    {
        var correlationId = Guid.NewGuid().ToString("D");
        var causationId = Guid.NewGuid().ToString("D");
        Response.Headers["X-Correlation-ID"] = correlationId;
        var tenants = User.Identities.Where(identity => identity.IsAuthenticated)
            .SelectMany(identity => identity.FindAll("tenant")).Select(claim => claim.Value).ToArray();
        var tenant = tenants.Length == 1 ? SafeTenant(tenants[0]) : null;
        var context = new BankObservationContext(tenant, null, correlationId, causationId, null, operation,
            DateTimeOffset.UtcNow);

        if (input is null)
            return await Reject(context).ConfigureAwait(false)
                ? Failure(BankObservationFailure.InvalidRequest, correlationId)
                : Failure(BankObservationFailure.AuditUnavailable, correlationId);

        if (tenant is null)
            return await Reject(context).ConfigureAwait(false)
                ? Forbid() : Failure(BankObservationFailure.AuditUnavailable, correlationId);

        var request = new BankObservationRequest(tenant, input.EntityId, correlationId, causationId,
            input.BankCode, input.Uetr, input.Amount, input.Currency, operation);
        bool allowed;
        try
        {
            allowed = _entitlements.Allows(request);
        }
        catch (Exception)
        {
            await Reject(context).ConfigureAwait(false);
            return Failure(BankObservationFailure.AuditUnavailable, correlationId);
        }

        if (!allowed)
            return await Reject(context).ConfigureAwait(false)
                ? Forbid() : Failure(BankObservationFailure.AuditUnavailable, correlationId);

        try
        {
            var summary = await _collector.CollectAsync(request, cancellationToken).ConfigureAwait(false);
            cancellationToken.ThrowIfCancellationRequested();
            return Ok(summary);
        }
        catch (BankObservationCollectionException exception)
        {
            return Failure(exception.Failure, correlationId);
        }
        catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
        {
            throw new OperationCanceledException("Bank observation request cancelled.", cancellationToken);
        }
    }

    private async Task<bool> Reject(BankObservationContext context)
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(5));
        try
        {
            await _audit.WriteAsync(new BankObservationAuditEvent(context, BankObservationLifecycle.Rejected,
                DateTimeOffset.UtcNow, BankObservationFailure.InvalidRequest), deadline.Token)
                .WaitAsync(deadline.Token).ConfigureAwait(false);
            deadline.Token.ThrowIfCancellationRequested();
            return true;
        }
        catch (Exception)
        {
            return false;
        }
    }

    private static string? SafeTenant(string? value) => value is { Length: > 0 and <= 128 } &&
        value.Any(char.IsAsciiLetterOrDigit) &&
        value.All(character => char.IsAsciiLetterOrDigit(character) || character is '-' or '_' or '.' or ':')
            ? value : null;

    private static ObjectResult Failure(BankObservationFailure failure, string correlationId)
    {
        var status = failure switch
        {
            BankObservationFailure.InvalidRequest => 400,
            BankObservationFailure.UnknownBank or BankObservationFailure.AuditUnavailable => 503,
            _ => 502
        };
        var problem = new ProblemDetails
        {
            Status = status,
            Type = "about:blank",
            Title = status switch
            {
                400 => "Invalid bank observation request.",
                503 => "Bank observation service unavailable.",
                _ => "Bank observation retrieval failed."
            }
        };
        problem.Extensions["correlationId"] = correlationId;
        return new ObjectResult(problem) { StatusCode = status };
    }
}