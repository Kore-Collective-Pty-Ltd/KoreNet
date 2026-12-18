using System;
using System.Buffers;
using System.Globalization;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using System.Collections.Generic;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Routing;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using KoreNet.JPM.CallbackUnifier.Models;
using KoreNet.JPM.CallbackUnifier.Services;

namespace KoreNet.JPM.CallbackUnifier.Endpoints
{
    /// <summary>
    /// Inbound counterparty callback ingress.
    ///
    /// Contract notes: the payload schema JPMorgan posts is not established in this repository,
    /// so nothing here assumes one. The body is archived verbatim and only two fields are read
    /// opportunistically (correlation id and transaction id) for indexing and routing. A callback
    /// is never acknowledged before it is durably on record, and a callback that cannot be
    /// verified or parsed is dead-lettered with an explicit reason rather than acknowledged.
    /// </summary>
    public static class CallbackIngressEndpoints
    {
        public const string IngressRoute = "/api/v1/callbacks";
        public const string LegacyIngressRoute = "/api/v1/callback";
        public const string RetrievalRoute = "/api/v1/callbacks/{correlationId}";
        public const string SignatureHeader = "X-Signature";
        public const string CorrelationHeader = "X-Correlation-Id";
        public const int MaxBodyBytes = 1024 * 1024;

        private static readonly string[] CorrelationFields = { "correlationId", "correlation_id", "CorrelationId" };
        private static readonly string[] TransactionFields = { "transactionId", "transaction_id", "TransactionId" };

        public static IEndpointRouteBuilder MapCallbackIngress(this IEndpointRouteBuilder app)
        {
            app.MapPost(IngressRoute, ReceiveAsync)
                .RequireAuthorization()
                .WithName("ReceiveCounterpartyCallback");

            app.MapPost(LegacyIngressRoute, ReceiveAsync)
                .RequireAuthorization()
                .WithName("ReceiveCounterpartyCallbackLegacyPath");

            app.MapGet(RetrievalRoute, GetByCorrelationIdAsync)
                .RequireAuthorization()
                .WithName("GetCallbackByCorrelationId");

            return app;
        }

        private static async Task<IResult> ReceiveAsync(
            HttpContext http,
            ICallbackArchive archive,
            ICallbackSignatureVerifier verifier,
            ICallbackUnifierService unifier,
            ILoggerFactory loggerFactory,
            CancellationToken ct)
        {
            var logger = loggerFactory.CreateLogger("KoreNet.JPM.CallbackUnifier.Ingress");
            var receivedAt = DateTime.UtcNow;

            var (bodyRead, body) = await TryReadBodyAsync(http.Request.Body, ct);
            if (!bodyRead)
            {
                Log(logger, LogLevel.Warning, "unknown", "callback.rejected",
                    $"request body exceeded {MaxBodyBytes} bytes");
                return Results.StatusCode(StatusCodes.Status413PayloadTooLarge);
            }

            var payloadSha256 = Convert.ToHexString(SHA256.HashData(body)).ToLowerInvariant();
            var contentType = http.Request.ContentType ?? "application/octet-stream";
            var source = http.Request.Headers["X-Callback-Source"].ToString();
            if (string.IsNullOrWhiteSpace(source))
            {
                source = "JPM";
            }

            var presentedSignature = http.Request.Headers[SignatureHeader].ToString();
            var headerCorrelationId = http.Request.Headers[CorrelationHeader].ToString();
            if (string.IsNullOrWhiteSpace(headerCorrelationId))
            {
                headerCorrelationId = http.Request.Headers["X-Request-Id"].ToString();
            }

            JsonDocument? document = null;
            string? parseError = null;
            try
            {
                document = JsonDocument.Parse(body);
            }
            catch (JsonException ex)
            {
                parseError = ex.Message;
            }

            using (document)
            {
                var bodyCorrelationId = ReadStringField(document, CorrelationFields);
                var declaredCorrelationId = !string.IsNullOrWhiteSpace(headerCorrelationId)
                    ? headerCorrelationId.Trim()
                    : bodyCorrelationId;

                // Every outcome must be filed under something retrievable, including the
                // rejections. A payload that declared no correlation id is filed under a
                // deterministic digest-derived id so the same redelivery lands on the same row.
                var correlationId = string.IsNullOrWhiteSpace(declaredCorrelationId)
                    ? $"UNCORRELATED-{payloadSha256[..16].ToUpperInvariant()}"
                    : declaredCorrelationId!;

                var verdict = verifier.Verify(body, presentedSignature);
                if (verdict == SignatureVerdict.SecretUnavailable)
                {
                    // Nothing can be authenticated. Refuse loudly so the counterparty retries;
                    // acknowledging here would be accept-and-drop.
                    Log(logger, LogLevel.Critical, correlationId, "callback.unverifiable",
                        "callback signing secret is not configured; ingress is failing closed",
                        payloadSha256);
                    await DeadLetterAsync(archive, logger, correlationId, payloadSha256, source, contentType,
                        verifier.Algorithm, presentedSignature, body, receivedAt, "signing-secret-unconfigured", ct);
                    return Problem(StatusCodes.Status503ServiceUnavailable, correlationId,
                        "Callback signature verification is unavailable; no callback can be accepted.");
                }

                if (verdict != SignatureVerdict.Verified)
                {
                    var reason = verdict switch
                    {
                        SignatureVerdict.Missing => "signature-header-absent",
                        SignatureVerdict.Malformed => "signature-not-hex",
                        _ => "signature-mismatch"
                    };
                    Log(logger, LogLevel.Error, correlationId, "callback.dead-lettered", reason, payloadSha256);
                    var dlId = await DeadLetterAsync(archive, logger, correlationId, payloadSha256, source, contentType,
                        verifier.Algorithm, presentedSignature, body, receivedAt, reason, ct);
                    return Problem(StatusCodes.Status401Unauthorized, correlationId,
                        $"Callback rejected and dead-lettered: {reason}.", dlId);
                }

                if (parseError is not null)
                {
                    Log(logger, LogLevel.Error, correlationId, "callback.dead-lettered",
                        "payload-not-valid-json", payloadSha256);
                    var dlId = await DeadLetterAsync(archive, logger, correlationId, payloadSha256, source, contentType,
                        verifier.Algorithm, presentedSignature, body, receivedAt, "payload-not-valid-json", ct);
                    return Problem(StatusCodes.Status400BadRequest, correlationId,
                        "Callback rejected and dead-lettered: payload-not-valid-json.", dlId);
                }

                if (string.IsNullOrWhiteSpace(declaredCorrelationId))
                {
                    Log(logger, LogLevel.Error, correlationId, "callback.dead-lettered",
                        "correlation-id-absent", payloadSha256);
                    var dlId = await DeadLetterAsync(archive, logger, correlationId, payloadSha256, source, contentType,
                        verifier.Algorithm, presentedSignature, body, receivedAt, "correlation-id-absent", ct);
                    return Problem(StatusCodes.Status400BadRequest, correlationId,
                        $"Callback rejected and dead-lettered: correlation-id-absent. Supply {CorrelationHeader}.",
                        dlId);
                }

                // Durable commit happens here and nowhere later: no 2xx is produced above this line.
                string persistedCallbackId;
                try
                {
                    persistedCallbackId = await archive.AppendAsync(new ArchivedCallback
                    {
                        CallbackId = NewCallbackId(),
                        CorrelationId = correlationId,
                        PayloadSha256 = payloadSha256,
                        Source = source,
                        ContentType = contentType,
                        SignatureAlgorithm = verifier.Algorithm,
                        SignatureHex = presentedSignature,
                        RawPayload = Encoding.UTF8.GetString(body),
                        ReceivedAtUtc = receivedAt,
                        Disposition = CallbackDisposition.Accepted,
                        DeadLetterReason = null
                    }, ct);
                }
                catch (Exception ex)
                {
                    // Unacknowledged on purpose: the counterparty must retry rather than believe
                    // we hold a record we do not.
                    Log(logger, LogLevel.Critical, correlationId, "callback.persist-failed",
                        ex.Message, payloadSha256);
                    return Problem(StatusCodes.Status503ServiceUnavailable, correlationId,
                        "Callback could not be durably recorded; it has not been accepted. Retry.");
                }

                Log(logger, LogLevel.Information, correlationId, "callback.persisted",
                    $"durably recorded as {persistedCallbackId}", payloadSha256);

                await RouteAsync(unifier, logger, document, correlationId, persistedCallbackId, source, http, ct);

                return Results.Json(new
                {
                    status = "persisted",
                    callbackId = persistedCallbackId,
                    correlationId,
                    payloadSha256,
                    receivedAtUtc = receivedAt.ToString("o", CultureInfo.InvariantCulture)
                }, statusCode: StatusCodes.Status202Accepted);
            }
        }

        private static async Task<IResult> GetByCorrelationIdAsync(
            string correlationId,
            ICallbackArchive archive,
            CancellationToken ct)
        {
            var record = await archive.GetByCorrelationIdAsync(correlationId, ct);
            if (record is null)
            {
                return Results.NotFound(new { correlationId, error = "No callback on record for this correlation id." });
            }

            return Results.Json(new
            {
                callbackId = record.CallbackId,
                correlationId = record.CorrelationId,
                source = record.Source,
                contentType = record.ContentType,
                payloadSha256 = record.PayloadSha256,
                disposition = record.Disposition,
                deadLetterReason = record.DeadLetterReason,
                receivedAtUtc = record.ReceivedAtUtc.ToString("o", CultureInfo.InvariantCulture),
                rawPayload = record.RawPayload
            });
        }

        private static async Task<string?> DeadLetterAsync(
            ICallbackArchive archive,
            ILogger logger,
            string correlationId,
            string payloadSha256,
            string source,
            string contentType,
            string algorithm,
            string presentedSignature,
            byte[] body,
            DateTime receivedAt,
            string reason,
            CancellationToken ct)
        {
            try
            {
                return await archive.AppendAsync(new ArchivedCallback
                {
                    CallbackId = NewCallbackId(),
                    CorrelationId = correlationId,
                    PayloadSha256 = payloadSha256,
                    Source = source,
                    ContentType = contentType,
                    SignatureAlgorithm = algorithm,
                    SignatureHex = presentedSignature,
                    RawPayload = Encoding.UTF8.GetString(body),
                    ReceivedAtUtc = receivedAt,
                    Disposition = CallbackDisposition.DeadLettered,
                    DeadLetterReason = reason
                }, ct);
            }
            catch (Exception ex)
            {
                // The rejection still stands; surface the archive failure rather than hiding it.
                Log(logger, LogLevel.Critical, correlationId, "callback.dead-letter-persist-failed",
                    ex.Message, payloadSha256);
                return null;
            }
        }

        private static async Task RouteAsync(
            ICallbackUnifierService unifier,
            ILogger logger,
            JsonDocument? document,
            string correlationId,
            string callbackId,
            string source,
            HttpContext http,
            CancellationToken ct)
        {
            try
            {
                var transactionId = ReadStringField(document, TransactionFields) ?? correlationId;
                var callbackType = ResolveCallbackType(http, document);

                await unifier.ProcessCallbackAsync(new CallbackRequest
                {
                    TransactionId = transactionId,
                    CallbackType = callbackType,
                    Source = source,
                    Payload = ToPayload(document),
                    Metadata = new Dictionary<string, string>
                    {
                        ["correlationId"] = correlationId,
                        ["archiveCallbackId"] = callbackId
                    }
                }, ct);
            }
            catch (Exception ex)
            {
                // The record is already durable; routing is retryable and must not retract the
                // acknowledgement, but it is never swallowed silently.
                Log(logger, LogLevel.Error, correlationId, "callback.routing-failed", ex.Message);
            }
        }

        private static CallbackType ResolveCallbackType(HttpContext http, JsonDocument? document)
        {
            var declared = http.Request.Headers["X-Callback-Type"].ToString();
            if (string.IsNullOrWhiteSpace(declared))
            {
                declared = ReadStringField(document, new[] { "callbackType", "callback_type", "eventType" }) ?? string.Empty;
            }

            return Enum.TryParse<CallbackType>(declared, ignoreCase: true, out var parsed)
                ? parsed
                : CallbackType.Unknown;
        }

        private static Dictionary<string, object>? ToPayload(JsonDocument? document)
        {
            if (document is null || document.RootElement.ValueKind != JsonValueKind.Object)
            {
                return null;
            }

            var payload = new Dictionary<string, object>();
            foreach (var property in document.RootElement.EnumerateObject())
            {
                payload[property.Name] = property.Value.Clone();
            }

            return payload.Count == 0 ? null : payload;
        }

        private static string? ReadStringField(JsonDocument? document, string[] candidates)
        {
            if (document is null || document.RootElement.ValueKind != JsonValueKind.Object)
            {
                return null;
            }

            foreach (var candidate in candidates)
            {
                if (document.RootElement.TryGetProperty(candidate, out var value) &&
                    value.ValueKind == JsonValueKind.String)
                {
                    var text = value.GetString();
                    if (!string.IsNullOrWhiteSpace(text))
                    {
                        return text.Trim();
                    }
                }
            }

            return null;
        }

        private static string NewCallbackId() =>
            $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..12].ToUpperInvariant()}";

        private static IResult Problem(int statusCode, string correlationId, string detail, string? deadLetterId = null) =>
            Results.Json(new { status = "rejected", correlationId, detail, deadLetterId }, statusCode: statusCode);

        private static async Task<(bool Ok, byte[] Body)> TryReadBodyAsync(Stream stream, CancellationToken ct)
        {
            var buffer = ArrayPool<byte>.Shared.Rent(8192);
            try
            {
                using var accumulator = new MemoryStream();
                while (true)
                {
                    var read = await stream.ReadAsync(buffer.AsMemory(0, buffer.Length), ct);
                    if (read == 0)
                    {
                        break;
                    }

                    if (accumulator.Length + read > MaxBodyBytes)
                    {
                        return (false, Array.Empty<byte>());
                    }

                    accumulator.Write(buffer, 0, read);
                }

                return (true, accumulator.ToArray());
            }
            finally
            {
                ArrayPool<byte>.Shared.Return(buffer);
            }
        }

        private static void Log(
            ILogger logger,
            LogLevel level,
            string correlationId,
            string eventType,
            string message,
            string? payloadSha256 = null)
        {
            logger.Log(level,
                "{{\"source\":\"kore-jpm-callback-unifier\",\"eventType\":\"{EventType}\",\"correlationId\":\"{CorrelationId}\"," +
                "\"severity\":\"{Severity}\",\"timestamp\":\"{Timestamp}\",\"payloadSha256\":\"{PayloadSha256}\",\"message\":\"{Message}\"}}",
                eventType,
                correlationId,
                level.ToString().ToUpperInvariant(),
                DateTime.UtcNow.ToString("o", CultureInfo.InvariantCulture),
                payloadSha256 ?? string.Empty,
                message);
        }
    }
}
