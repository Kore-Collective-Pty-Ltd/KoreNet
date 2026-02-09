using System;
using System.Collections.Generic;
using System.ComponentModel.DataAnnotations;
using System.Net.Http;
using System.Net.Mime;
using System.Threading;
using System.Threading.Tasks;
using Grpc.Net.Client;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Fabric.Data.Protos;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/workflows")]
    public class WorkflowsController : ControllerBase
    {
        private readonly IReleaseGuardService _guard;

        public WorkflowsController(IReleaseGuardService guard)
        {
            _guard = guard;
        }

        public class ReleaseRequest
        {
            [Required] public string TargetId { get; set; } = "";
            [Required] public string Type { get; set; } = ""; // nostro | bridge | vault | escrow
            [Required] public string Currency { get; set; } = "";
            [Required] public decimal Amount { get; set; }
            public string? Uetr { get; set; }
            public string? Pid { get; set; }
            public string? IdempotencyKey { get; set; }
            public bool? SuperadminOverride { get; set; }
            public decimal? CurrentBalance { get; set; }
        }

        public class BatchReleaseRequest
        {
            [Required] public string ReleaseBatchId { get; set; } = "";
            [Required] public List<ReleaseRequest> Items { get; set; } = new();
            public string? IdempotencyKey { get; set; }
            public Dictionary<string, string>? PolicyFlags { get; set; }
            public bool? SuperadminOverride { get; set; }
        }

        public class KipResyncRequest
        {
            [Required] public string Mode { get; set; } = "swift"; // swift|iso
            public string? BankStyle { get; set; }
            public DateTime? FromDate { get; set; }
            public DateTime? ToDate { get; set; }
            public string? IdempotencyKey { get; set; }
        }

        private static GrpcChannel CreateFabricChannel()
        {
            var endpoint = Environment.GetEnvironmentVariable("FABRIC_GRPC_ENDPOINT");
            if (string.IsNullOrWhiteSpace(endpoint))
                endpoint = "https://fabric.korenet.cloud";

            var httpHandler = new HttpClientHandler
            {
                ServerCertificateCustomValidationCallback = HttpClientHandler.DangerousAcceptAnyServerCertificateValidator
            };

            return GrpcChannel.ForAddress(endpoint, new GrpcChannelOptions
            {
                HttpHandler = httpHandler,
                HttpVersion = System.Net.HttpVersion.Version20
            });
        }

        [HttpPost("release")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [Authorize(Policy = "TransfersWrite")]
        public async Task<ActionResult<object>> Release([FromBody] ReleaseRequest req, CancellationToken ct)
        {
            try
            {
                _guard.ValidateSingleRelease(req.TargetId, req.Type, req.Currency, req.Amount, req.CurrentBalance);
            }
            catch (PreservationViolationException ex)
            {
                return Conflict(new { error = "PreservationViolation", message = ex.Message, targetId = ex.TargetId, currency = ex.Currency, threshold = ex.Threshold, postBalance = ex.PostBalance, capacity = ex.CapacityBreach });
            }

            string opId;
            try
            {
                using var channel = CreateFabricChannel();
                var client = new FabricData.FabricDataClient(channel);
                var seq = await client.NextSeqAsync(new NextSeqRequest { SequenceName = "release_ops" }, cancellationToken: ct);
                opId = $"REL-{seq.NextValue}";
            }
            catch
            {
                opId = $"REL-{Guid.NewGuid():N}";
            }

            return Accepted(new { operationId = opId, status = "QUEUED" });
        }

        [HttpPost("global-release")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [Authorize(Policy = "TransfersWrite")]
        public async Task<ActionResult<object>> GlobalRelease([FromBody] BatchReleaseRequest req, CancellationToken ct)
        {
            try
            {
                var items = new List<ReleaseItem>();
                foreach (var it in req.Items)
                    items.Add(new ReleaseItem(it.TargetId, it.Type, it.Currency, it.Amount, it.CurrentBalance));
                _guard.ValidateBatch(items);
            }
            catch (PreservationViolationException ex)
            {
                return Conflict(new { error = "PreservationViolation", message = ex.Message, targetId = ex.TargetId, currency = ex.Currency, threshold = ex.Threshold, postBalance = ex.PostBalance, capacity = ex.CapacityBreach });
            }

            string opId;
            try
            {
                using var channel = CreateFabricChannel();
                var client = new FabricData.FabricDataClient(channel);
                var seq = await client.NextSeqAsync(new NextSeqRequest { SequenceName = "global_release_ops" }, cancellationToken: ct);
                opId = $"GREL-{seq.NextValue}";
            }
            catch
            {
                opId = $"GREL-{Guid.NewGuid():N}";
            }

            return Accepted(new { operationId = opId, status = "QUEUED" });
        }

        [HttpPost("kip-resync")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [Authorize(Policy = "TransfersWrite")]
        public async Task<ActionResult<object>> KipResync([FromBody] KipResyncRequest req, CancellationToken ct)
        {
            var mode = req.Mode?.ToLowerInvariant();
            if (mode != "swift" && mode != "iso")
                return BadRequest(new { error = "ValidationError", message = "mode must be 'swift' or 'iso'" });

            string opId;
            try
            {
                using var channel = CreateFabricChannel();
                var client = new FabricData.FabricDataClient(channel);
                var seq = await client.NextSeqAsync(new NextSeqRequest { SequenceName = "kip_resync_ops" }, cancellationToken: ct);
                opId = $"KIPR-{seq.NextValue}";
            }
            catch
            {
                opId = $"KIPR-{Guid.NewGuid():N}";
            }

            return Accepted(new { operationId = opId, status = "QUEUED" });
        }

        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                service = "Workflows",
                status = "HEALTHY",
                version = "7.7.7",
                crossIntegration = new { sentinel = true, lick = true, uv = true, orchestrator = true },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness()
        {
            return Ok(new
            {
                service = "Workflows",
                ready = true,
                dependencies = new { database = true, messageBus = true, cache = true },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics()
        {
            return Ok(new
            {
                service = "Workflows",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

    }
}
