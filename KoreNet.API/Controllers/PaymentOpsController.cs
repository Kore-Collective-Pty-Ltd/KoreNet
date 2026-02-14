using System;
using System.Net.Http;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Grpc.Net.Client;
using Fabric.Data.Protos;
using Fabric.Data.Entities;
using Fabric.Data.Repositories;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers
{
    [ApiController]
    public class PaymentOpsController : ControllerBase
    {
        private static GrpcChannel CreateFabricChannel()
        {
            var endpoint = Environment.GetEnvironmentVariable("FABRIC_GRPC_ENDPOINT");
            if (string.IsNullOrWhiteSpace(endpoint))
                endpoint = "http://fabric-grpc.korenet-prod.svc.cluster.local:50051";

            var handler = new SocketsHttpHandler
            {
                EnableMultipleHttp2Connections = true,
                PooledConnectionIdleTimeout = TimeSpan.FromMinutes(5),
                KeepAlivePingDelay = TimeSpan.FromSeconds(60),
                KeepAlivePingTimeout = TimeSpan.FromSeconds(30)
            };

            if (endpoint.StartsWith("https://", StringComparison.OrdinalIgnoreCase))
            {
                handler.SslOptions = new System.Net.Security.SslClientAuthenticationOptions
                {
                    RemoteCertificateValidationCallback = (_, _, _, _) => true
                };
            }

            return GrpcChannel.ForAddress(endpoint, new GrpcChannelOptions
            {
                HttpHandler = handler,
                HttpVersion = new Version(2, 0),
                ThrowOperationCanceledOnCancellation = true
            });
        }

        [HttpPost("api/universal-settlement/initiate")]
        [AllowAnonymous]
        public async Task<IActionResult> InitiateUniversalSettlement(
            [FromBody] JsonElement body, CancellationToken ct)
        {
            var logger = HttpContext.RequestServices.GetService<ILoggerFactory>()
                ?.CreateLogger("PaymentOps.Settlement");

            var koreId = "";
            decimal amount = 0;
            var currency = "EUR";
            string? settlementId = null;
            string? sourceAccount = null;
            string? destinationAccount = null;

            try
            {
                if (body.TryGetProperty("koreId", out var kid) || body.TryGetProperty("KoreId", out kid))
                    koreId = kid.GetString() ?? "";
                if (body.TryGetProperty("amount", out var amt) || body.TryGetProperty("Amount", out amt))
                    amount = amt.GetDecimal();
                if (body.TryGetProperty("currency", out var cur) || body.TryGetProperty("Currency", out cur))
                    currency = cur.GetString() ?? "EUR";
                if (body.TryGetProperty("settlementId", out var sid) || body.TryGetProperty("SettlementId", out sid))
                    settlementId = sid.GetString();
                if (body.TryGetProperty("sourceAccount", out var sa) || body.TryGetProperty("SourceAccount", out sa))
                    sourceAccount = sa.GetString();
                if (body.TryGetProperty("destinationAccount", out var da) || body.TryGetProperty("DestinationAccount", out da))
                    destinationAccount = da.GetString();
            }
            catch (Exception ex)
            {
                logger?.LogWarning(ex, "Error parsing settlement request body");
            }

            logger?.LogInformation("Universal settlement for KoreID: {KoreId}, Amount: {Amount} {Currency}",
                koreId, amount, currency);

            var repo = HttpContext.RequestServices.GetService<ISettlementTransactionRepository>();
            if (repo == null)
            {
                logger?.LogError("ISettlementTransactionRepository unavailable via DI");
                return StatusCode(503, new
                {
                    error = "ServiceUnavailable",
                    message = "Settlement service is temporarily unavailable. Infrastructure dependencies could not be resolved.",
                    koreId,
                    retryAfter = 30
                });
            }

            try
            {
                var paymentId = settlementId ?? koreId;
                var existing = await repo.GetByPaymentIdAsync(paymentId, ct);
                if (existing != null)
                {
                    logger?.LogInformation("Settlement already exists for {KoreId}, returning existing record", koreId);
                    return Ok(new
                    {
                        settlementId = existing.Id,
                        koreId,
                        status = existing.Status,
                        message = "Settlement already exists",
                        createdAt = existing.CreatedAt
                    });
                }

                var entity = new SettlementTransactionEntity
                {
                    PaymentId = paymentId,
                    Status = "PENDING_SETTLEMENT",
                    GlPosted = false,
                    Amount = amount,
                    Currency = currency,
                    AccountNumber = sourceAccount,
                    SettlementReference = destinationAccount,
                    Description = $"Settlement initiated for {koreId}",
                    Metadata = JsonSerializer.Serialize(new
                    {
                        koreId,
                        sourceAccount,
                        destinationAccount,
                        initiatedAt = DateTime.UtcNow
                    })
                };

                var created = await repo.CreateAsync(entity, ct);

                logger?.LogInformation("Settlement initiated: {SettlementId} for KoreID: {KoreId}",
                    created.Id, koreId);

                return Ok(new
                {
                    settlementId = created.Id,
                    koreId,
                    status = "PENDING_SETTLEMENT",
                    message = "Settlement initiated successfully",
                    createdAt = created.CreatedAt
                });
            }
            catch (Exception ex)
            {
                logger?.LogError(ex, "Error initiating settlement for KoreID: {KoreId}", koreId);
                return StatusCode(500, new { error = "Settlement initiation failed", details = ex.Message });
            }
        }

        [HttpPost("api/v1/workflows/kip-resync")]
        [AllowAnonymous]
        public async Task<IActionResult> KipResync(
            [FromBody] JsonElement body, CancellationToken ct)
        {
            var logger = HttpContext.RequestServices.GetService<ILoggerFactory>()
                ?.CreateLogger("PaymentOps.KipResync");

            var mode = "omnifinal-mx";
            string? bankStyle = null;
            string? idempotencyKey = null;

            try
            {
                if (body.TryGetProperty("mode", out var m) || body.TryGetProperty("Mode", out m))
                    mode = m.GetString()?.ToLowerInvariant() ?? "omnifinal-mx";
                if (body.TryGetProperty("bankStyle", out var bs) || body.TryGetProperty("BankStyle", out bs))
                    bankStyle = bs.GetString();
                if (body.TryGetProperty("idempotencyKey", out var ik) || body.TryGetProperty("IdempotencyKey", out ik))
                    idempotencyKey = ik.GetString();
            }
            catch (Exception ex)
            {
                logger?.LogWarning(ex, "Error parsing KIP resync request body");
            }

            if (string.IsNullOrEmpty(mode))
                return BadRequest(new { error = "ValidationError", message = "mode is required" });

            logger?.LogInformation("KIP resync in mode: {Mode}, bankStyle: {BankStyle}", mode, bankStyle);

            try
            {
                using var channel = CreateFabricChannel();
                var client = new FabricData.FabricDataClient(channel);
                var seq = await client.NextSeqAsync(
                    new NextSeqRequest { SequenceName = "kip_resync_ops" },
                    deadline: DateTime.UtcNow.AddSeconds(10),
                    cancellationToken: ct);

                var opId = $"KIPR-{seq.NextValue}";
                logger?.LogInformation("KIP resync operation created: {OpId}", opId);

                return Accepted(new
                {
                    operationId = opId,
                    status = "QUEUED",
                    mode,
                    bankStyle,
                    idempotencyKey,
                    queuedAt = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                logger?.LogError(ex, "gRPC Fabric.Data call failed for KIP resync");
                return StatusCode(503, new
                {
                    error = "ServiceUnavailable",
                    message = "Fabric.Data gRPC service is temporarily unavailable for KIP resync.",
                    mode,
                    details = ex.Message,
                    retryAfter = 30
                });
            }
        }
    }
}
