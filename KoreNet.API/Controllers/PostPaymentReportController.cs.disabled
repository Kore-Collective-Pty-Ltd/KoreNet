using System;
using System.Linq;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;
using Grpc.Net.Client;
using KoreNet.API.Models;
using KoreNet.API.Services;
using KoreSettlement.Proto;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/postpaymentreport")]
    public class PostPaymentReportController : ControllerBase
    {
        private readonly SettlementCompletionService _settlement;
        private readonly IDocumentPackConsolidator _consolidator;

        public PostPaymentReportController(SettlementCompletionService settlement, IDocumentPackConsolidator consolidator)
        {
            _settlement = settlement;
            _consolidator = consolidator;
        }

        public record PostPaymentReportRequest(string Uetr, string Pid, bool ForceComplete = false);

        [HttpPost]
        public async Task<IActionResult> Generate([FromBody] PostPaymentReportRequest req, CancellationToken ct)
        {
            var orchestration = await _settlement.CompleteAsync(
                new SettlementCompleteRequest(req.Uetr, req.Pid, req.ForceComplete, false), ct);

            var consolidated = await _consolidator.BuildConsolidatedPdfAsync(orchestration, req.Uetr, req.Pid, ct);

            var resp = new PostPaymentReportResponse(
                orchestration.Status,
                orchestration.KoreId,
                orchestration.Artifacts,
                orchestration.Events,
                orchestration.Meta,
                consolidated.uri,
                consolidated.filename
            );
            return Ok(resp);
        }
    }
}
