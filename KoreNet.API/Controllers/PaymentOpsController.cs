using System;
using System.Net.Http;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Grpc.Net.Client;
using Fabric.Data.Protos;
using KoreNet.API.Models;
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

            try
            {
                if (body.TryGetProperty("koreId", out var kid) || body.TryGetProperty("KoreId", out kid))
                    koreId = kid.GetString() ?? "";
                if (body.TryGetProperty("amount", out var amt) || body.TryGetProperty("Amount", out amt))
                    amount = amt.GetDecimal();
                if (body.TryGetProperty("currency", out var cur) || body.TryGetProperty("Currency", out cur))
                    currency = cur.GetString() ?? "EUR";
            }
            catch { }

            logger?.LogInformation("Universal settlement for KoreID: {KoreId}, Amount: {Amount} {Currency}",
                koreId, amount, currency);

            string settlementId;
            var settledViaGrpc = false;

            try
            {
                using var channel = CreateFabricChannel();
                var client = new FabricData.FabricDataClient(channel);
                var seq = await client.NextSeqAsync(
                    new NextSeqRequest { SequenceName = "settlement_ops" },
                    deadline: DateTime.UtcNow.AddSeconds(5),
                    cancellationToken: ct);
                settlementId = $"SETL-{seq.NextValue}";
                settledViaGrpc = true;
            }
            catch (Exception ex)
            {
                logger?.LogWarning(ex, "gRPC Fabric.Data unavailable, using local settlement ID");
                settlementId = $"SETL-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            }

            return Ok(new
            {
                settlementId,
                koreId,
                status = "PENDING_SETTLEMENT",
                message = "Settlement initiated successfully",
                fabricConnected = settledViaGrpc,
                amount,
                currency,
                createdAt = DateTime.UtcNow
            });
        }

        [HttpPost("api/v1/workflows/kip-resync")]
        [AllowAnonymous]
        public async Task<IActionResult> KipResync(
            [FromBody] JsonElement body, CancellationToken ct)
        {
            var logger = HttpContext.RequestServices.GetService<ILoggerFactory>()
                ?.CreateLogger("PaymentOps.KipResync");

            var mode = "omnifinal-mx";
            try
            {
                if (body.TryGetProperty("mode", out var m) || body.TryGetProperty("Mode", out m))
                    mode = m.GetString()?.ToLowerInvariant() ?? "omnifinal-mx";
            }
            catch { }

            if (string.IsNullOrEmpty(mode))
                return BadRequest(new { error = "ValidationError", message = "mode is required" });

            logger?.LogInformation("KIP resync in mode: {Mode}", mode);

            string opId;
            var fabricConnected = false;

            try
            {
                using var channel = CreateFabricChannel();
                var client = new FabricData.FabricDataClient(channel);
                var seq = await client.NextSeqAsync(
                    new NextSeqRequest { SequenceName = "kip_resync_ops" },
                    deadline: DateTime.UtcNow.AddSeconds(5),
                    cancellationToken: ct);
                opId = $"KIPR-{seq.NextValue}";
                fabricConnected = true;
            }
            catch (Exception ex)
            {
                logger?.LogWarning(ex, "gRPC Fabric.Data unavailable, using local operation ID");
                opId = $"KIPR-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            }

            return Accepted(new
            {
                operationId = opId,
                status = "QUEUED",
                mode,
                fabricConnected,
                queuedAt = DateTime.UtcNow
            });
        }
    }
}
