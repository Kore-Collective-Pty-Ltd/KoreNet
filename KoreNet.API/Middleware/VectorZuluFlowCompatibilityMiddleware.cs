using System.Text;
using System.Text.Json;
using System.Security.Cryptography;
using Common.Fabric.Security;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using KoreNet.API.Messaging;
using Microsoft.AspNetCore.Authentication;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.API.Middleware;

public sealed class VectorZuluFlowCompatibilityMiddleware
{
    private sealed record OperationRoute(string Operation, string Provider, string Method, string Topic);

    private static readonly IReadOnlyDictionary<string, OperationRoute> Routes =
        new Dictionary<string, OperationRoute>(StringComparer.OrdinalIgnoreCase)
        {
            ["/api/v1/treasury/reservations/prepare"] = new("treasury.reservation.prepare", "TREASURY", "RESERVATION", "sentinel-events"),
            ["/api/v1/ach/submit"] = new("ach.submit", "ACH", "SUBMIT", "sentinel-events"),
            ["/api/v1/payment-mirror/mint"] = new("payment-mirror.mint", "PAYMENT_MIRROR", "MINT", "sentinel-events"),
            ["/api/swift/pacs008/submit"] = new("pacs008.submit", "SWIFT", "PACS008", "sentinel-events"),
            ["/api/swift/pacs008"] = new("pacs008.submit", "SWIFT", "PACS008", "sentinel-events"),
            ["/api/v1/swift/pacs008/submit"] = new("pacs008.submit", "SWIFT", "PACS008", "sentinel-events"),
            ["/api/v1/swift/pacs008"] = new("pacs008.submit", "SWIFT", "PACS008", "sentinel-events"),
            ["/api/v1/pacs008/submit"] = new("pacs008.submit", "SWIFT", "PACS008", "sentinel-events"),
            ["/api/v1/oracle/sanctions-screen"] = new("sanctions.screen", "COMPLIANCE", "SANCTIONS", "sentinel-events"),
            ["/api/v1/oracle/sanctions"] = new("sanctions.screen", "COMPLIANCE", "SANCTIONS", "sentinel-events"),
        };

    private readonly RequestDelegate _next;
    private readonly ILogger<VectorZuluFlowCompatibilityMiddleware> _logger;

    public VectorZuluFlowCompatibilityMiddleware(
        RequestDelegate next,
        ILogger<VectorZuluFlowCompatibilityMiddleware> logger)
    {
        _next = next;
        _logger = logger;
    }

    public async Task InvokeAsync(HttpContext context)
    {
        if (!HttpMethods.IsPost(context.Request.Method)
            || !Routes.TryGetValue(context.Request.Path.Value ?? string.Empty, out var route))
        {
            await _next(context);
            return;
        }

        var correlationId = context.Request.Headers["X-Correlation-ID"].FirstOrDefault()
            ?? context.Request.Headers["x-sentinel-trace"].FirstOrDefault()
            ?? Guid.NewGuid().ToString("N");
        var causationId = context.Request.Headers["Idempotency-Key"].FirstOrDefault()
            ?? $"http:{correlationId}";

        try
        {
            var authorization = context.Request.Headers.Authorization.FirstOrDefault();
            var tenant = context.Request.Headers["X-Tenant-Id"].FirstOrDefault();
            var vectorZuluAuthentication = await context.AuthenticateAsync("VectorZulu");
            context.User = vectorZuluAuthentication.Succeeded && vectorZuluAuthentication.Principal is not null
                ? vectorZuluAuthentication.Principal
                : new System.Security.Claims.ClaimsPrincipal(new System.Security.Claims.ClaimsIdentity());
            var authenticatedTenant = context.User.FindFirst("tenant")?.Value;
            if (string.IsNullOrWhiteSpace(authorization)
                || !authorization.StartsWith("Bearer ", StringComparison.OrdinalIgnoreCase)
                || !string.Equals(tenant, "vector-zulu", StringComparison.OrdinalIgnoreCase)
                || !string.Equals(authenticatedTenant, "vector-zulu", StringComparison.OrdinalIgnoreCase)
                || context.User.Identity?.IsAuthenticated != true)
            {
                await WriteJsonAsync(context, StatusCodes.Status401Unauthorized, new
                {
                    success = false,
                    eventType = "vector-zulu.flow.authentication.rejected",
                    correlationId,
                    causationId,
                    timestampUtc = DateTimeOffset.UtcNow,
                    error = "Bearer authentication and X-Tenant-Id=vector-zulu are required"
                });
                return;
            }

            context.Request.EnableBuffering();
            context.Request.Body.Position = 0;
            using var reader = new StreamReader(context.Request.Body, Encoding.UTF8, leaveOpen: true);
            var body = await reader.ReadToEndAsync(context.RequestAborted);
            context.Request.Body.Position = 0;

            if (!await ValidateLickAsync(context, body))
            {
                await WriteJsonAsync(context, StatusCodes.Status401Unauthorized, new
                {
                    success = false,
                    eventType = "vector-zulu.flow.lick.rejected",
                    correlationId,
                    causationId,
                    timestampUtc = DateTimeOffset.UtcNow,
                    error = "LICK authentication failed: invalid signature"
                });
                return;
            }

            using var document = JsonDocument.Parse(string.IsNullOrWhiteSpace(body) ? "{}" : body);
            var payload = document.RootElement;

            if (string.Equals(route.Operation, "sanctions.screen", StringComparison.Ordinal))
            {
                var entityName = GetString(payload, "entityName");
                if (string.IsNullOrWhiteSpace(entityName))
                {
                    await WriteJsonAsync(context, StatusCodes.Status400BadRequest, new
                    {
                        success = false,
                        correlationId,
                        causationId,
                        timestampUtc = DateTimeOffset.UtcNow,
                        error = "entityName is required"
                    });
                    return;
                }

                await PublishAsync(context, route.Topic, new
                {
                    eventType = "compliance.sanctions.screening.requested",
                    correlationId,
                    causationId,
                    timestampUtc = DateTimeOffset.UtcNow,
                    tenantId = "vector-zulu",
                    entityReference = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(entityName))),
                    jurisdiction = GetString(payload, "jurisdiction") ?? "GLOBAL",
                    status = "PENDING_EXTERNAL_SCREENING"
                });

                await WriteJsonAsync(context, StatusCodes.Status202Accepted, new
                {
                    success = false,
                    accepted = true,
                    eventType = "compliance.sanctions.screening.requested",
                    correlationId,
                    causationId,
                    timestampUtc = DateTimeOffset.UtcNow,
                    status = "PENDING_EXTERNAL_SCREENING",
                    requiresHumanReview = true
                });
                return;
            }

            var uetr = GetString(payload, "uetr");
            var koreId = GetString(payload, "koreId");
            var amount = GetDecimal(payload, "amount");
            var currency = GetString(payload, "currency") ?? GetString(payload, "asset");
            if (!Guid.TryParse(uetr, out _) || string.IsNullOrWhiteSpace(koreId))
            {
                await WriteJsonAsync(context, StatusCodes.Status400BadRequest, new
                {
                    success = false,
                    correlationId,
                    causationId,
                    timestampUtc = DateTimeOffset.UtcNow,
                    error = "A valid RFC4122 uetr and non-empty koreId are required"
                });
                return;
            }

            if (amount <= 0 || string.IsNullOrWhiteSpace(currency))
            {
                await WriteJsonAsync(context, StatusCodes.Status400BadRequest, new
                {
                    success = false,
                    correlationId,
                    causationId,
                    timestampUtc = DateTimeOffset.UtcNow,
                    error = "A positive amount and non-empty currency or asset are required"
                });
                return;
            }

            var db = context.RequestServices.GetRequiredService<FabricDbContext>();
            var fromVaultId = GetString(payload, "vaultId")
                ?? GetString(payload, "fromVaultId")
                ?? "VECTOR-ZULU-PROPOSAL";

            // Scoped to the requesting vault: matching on UETR alone returns another party's transfer id.
            var existing = await db.TreasuryTransfers
                .AsNoTracking()
                .FirstOrDefaultAsync(
                    transfer => transfer.Uetr == uetr
                        && transfer.Provider == route.Provider
                        && transfer.Method == route.Method
                        && transfer.FromVaultId == fromVaultId,
                    context.RequestAborted);

            var transferId = existing?.TransferId ?? $"VZ-PROP-{Guid.NewGuid():N}"[..32];
            if (existing is null)
            {
                var proposal = new TreasuryTransfer
                {
                    TransferId = transferId,
                    FromVaultId = fromVaultId,
                    ToRecipientCode = GetString(payload, "destinationVault")
                        ?? GetString(payload, "beneficiaryAccount")
                        ?? "PENDING-APPROVAL",
                    Amount = amount,
                    Currency = currency,
                    TransferType = route.Operation,
                    Status = "PENDING_APPROVAL",
                    Provider = route.Provider,
                    Method = route.Method,
                    Metadata = JsonSerializer.Serialize(new
                    {
                        eventType = "transfer.approval.required",
                        correlationId,
                        causationId,
                        operation = route.Operation,
                        koreId,
                        tenantId = "vector-zulu"
                    }),
                    Uetr = uetr,
                    InitiatedBy = "vector-zulu",
                    MovementStatus = "PENDING_APPROVAL",
                    CreatedAt = DateTime.UtcNow
                };
                db.TreasuryTransfers.Add(proposal);
                await db.SaveChangesAsync(context.RequestAborted);
            }

            await PublishAsync(context, route.Topic, new
            {
                eventType = "transfer.approval.required",
                correlationId,
                causationId,
                timestampUtc = DateTimeOffset.UtcNow,
                tenantId = "vector-zulu",
                operation = route.Operation,
                transferId,
                koreId,
                uetr,
                status = "PENDING_APPROVAL",
                idempotent = existing is not null
            });

            await WriteJsonAsync(context, StatusCodes.Status202Accepted, new
            {
                success = false,
                accepted = true,
                eventType = "transfer.approval.required",
                correlationId,
                causationId,
                timestampUtc = DateTimeOffset.UtcNow,
                operation = route.Operation,
                transferId,
                koreId,
                uetr,
                status = "PENDING_APPROVAL",
                requiresApproval = true,
                proposalOnly = true,
                executionEnabled = false,
                approvalProcess = new
                {
                    mode = "PROGRAMMATIC_AUTH_THEN_RUNBOOK",
                    authorizationEndpoint = $"/api/v1/vector-zulu/proposals/{transferId}/authorize",
                    directExecutionSupported = false,
                    runbookRegistered = false,
                    nextAction = "Submit a JWT+LICK-signed authorization request. Authentication is evaluated programmatically; execution still requires a registered rail-specific runbook, RS256 approval envelope, exact confirmation phrase, and PNR preflight."
                },
                idempotent = existing is not null
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Vector Zulu compatibility flow failed. CorrelationId={CorrelationId}", correlationId);
            try
            {
                await PublishAsync(context, "korenet-infrastructure-errors", new
                {
                    eventType = "vector-zulu.flow.failed",
                    correlationId,
                    causationId,
                    timestampUtc = DateTimeOffset.UtcNow,
                    severity = "HIGH",
                    source = "vector-zulu-flow-compatibility",
                    error = new { code = "VECTOR_ZULU_FLOW_FAILED", message = ex.Message, category = "infrastructure" }
                });
            }
            catch (Exception publishException)
            {
                _logger.LogError(publishException, "Vector Zulu error publication failed. CorrelationId={CorrelationId}", correlationId);
            }

            await WriteJsonAsync(context, StatusCodes.Status503ServiceUnavailable, new
            {
                success = false,
                eventType = "vector-zulu.flow.failed",
                correlationId,
                causationId,
                timestampUtc = DateTimeOffset.UtcNow,
                error = "Flow unavailable; no financial instruction was executed"
            });
        }
    }

    private static async Task<bool> ValidateLickAsync(HttpContext context, string body)
    {
        var timestamp = context.Request.Headers["x-lick-ts"].FirstOrDefault();
        var signature = context.Request.Headers["x-lick-sig"].FirstOrDefault()
            ?? context.Request.Headers["x-lick-signature"].FirstOrDefault();
        var signer = context.Request.Headers["x-lick-signer"].FirstOrDefault();
        var nonce = context.Request.Headers["x-lick-nonce"].FirstOrDefault();
        var variant = context.Request.Headers["x-lick-variant"].FirstOrDefault();

        if (string.IsNullOrWhiteSpace(timestamp)
            || string.IsNullOrWhiteSpace(signature)
            || string.IsNullOrWhiteSpace(signer)
            || !long.TryParse(timestamp, out var seconds)
            || Math.Abs(DateTimeOffset.UtcNow.ToUnixTimeSeconds() - seconds) > 300)
        {
            return false;
        }

        var keys = context.RequestServices.GetRequiredService<ILickKeyService>();
        return string.Equals(variant, "universal", StringComparison.OrdinalIgnoreCase)
            ? !string.IsNullOrWhiteSpace(nonce)
                && await keys.ValidateUniversalLickSignatureAsync(body, signature, timestamp, nonce, signer, context.RequestAborted)
            : await keys.ValidateLickSignatureAsync(body, signature, timestamp, signer, context.RequestAborted);
    }

    private static string? GetString(JsonElement payload, string propertyName)
    {
        foreach (var property in payload.EnumerateObject())
        {
            if (string.Equals(property.Name, propertyName, StringComparison.OrdinalIgnoreCase))
                return property.Value.ValueKind == JsonValueKind.String
                    ? property.Value.GetString()
                    : property.Value.ToString();
        }
        return null;
    }

    private static decimal GetDecimal(JsonElement payload, string propertyName)
    {
        foreach (var property in payload.EnumerateObject())
        {
            if (!string.Equals(property.Name, propertyName, StringComparison.OrdinalIgnoreCase))
                continue;
            if (property.Value.TryGetDecimal(out var numeric))
                return numeric;
            if (decimal.TryParse(property.Value.ToString(), out var parsed))
                return parsed;
        }
        return 0m;
    }

    private static Task PublishAsync(HttpContext context, string topic, object payload) =>
        context.RequestServices.GetRequiredService<IEventPublisher>()
            .PublishAsync(topic, payload, context.RequestAborted);

    private static async Task WriteJsonAsync(HttpContext context, int statusCode, object payload)
    {
        context.Response.StatusCode = statusCode;
        context.Response.ContentType = "application/json";
        await context.Response.WriteAsJsonAsync(payload, context.RequestAborted);
    }
}