using System;
using System.Collections.Generic;
using System.ComponentModel.DataAnnotations;
using System.Net.Mime;
using System.Threading.Tasks;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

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

        [HttpPost("release")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [Authorize(Policy = "TransfersWrite")]
        public ActionResult<object> Release([FromBody] ReleaseRequest req)
        {
            try
            {
                _guard.ValidateSingleRelease(req.TargetId, req.Type, req.Currency, req.Amount, req.CurrentBalance);
            }
            catch (PreservationViolationException ex)
            {
                return Conflict(new { error = "PreservationViolation", message = ex.Message, targetId = ex.TargetId, currency = ex.Currency, threshold = ex.Threshold, postBalance = ex.PostBalance, capacity = ex.CapacityBreach });
            }

            var opId = $"REL-{Guid.NewGuid():N}";
            return Accepted(new { operationId = opId, status = "QUEUED" });
        }

        [HttpPost("global-release")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [Authorize(Policy = "TransfersWrite")]
        public ActionResult<object> GlobalRelease([FromBody] BatchReleaseRequest req)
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

            var opId = $"GREL-{Guid.NewGuid():N}";
            return Accepted(new { operationId = opId, status = "QUEUED" });
        }

        [HttpPost("kip-resync")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [Authorize(Policy = "TransfersWrite")]
        public ActionResult<object> KipResync([FromBody] KipResyncRequest req)
        {
            var mode = req.Mode?.ToLowerInvariant();
            if (mode != "swift" && mode != "iso")
                return BadRequest(new { error = "ValidationError", message = "mode must be 'swift' or 'iso'" });

            var opId = $"KIPR-{Guid.NewGuid():N}";
            return Accepted(new { operationId = opId, status = "QUEUED" });
        }
    }
}
