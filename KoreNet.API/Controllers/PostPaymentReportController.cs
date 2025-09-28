using System;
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
            try
            {
                var endpoint = Environment.GetEnvironmentVariable("FABRIC_GRPC_ENDPOINT");
                if (string.IsNullOrWhiteSpace(endpoint))
                    endpoint = "https://fabric.korenet.cloud";

                var httpHandler = new HttpClientHandler
                {
                    ServerCertificateCustomValidationCallback = HttpClientHandler.DangerousAcceptAnyServerCertificateValidator
                };

                using var channel = GrpcChannel.ForAddress(endpoint, new GrpcChannelOptions
                {
                    HttpHandler = httpHandler,
                    HttpVersion = System.Net.HttpVersion.Version20
                });

                var client = new PostPaymentReportService.PostPaymentReportServiceClient(channel);
                var grpcResp = await client.GeneratePostPaymentReportAsync(new GeneratePostPaymentReportRequest
                {
                    Uetr = req.Uetr ?? "",
                    Pid = req.Pid ?? "",
                    ForceComplete = req.ForceComplete
                }, cancellationToken: ct);

                var resp = new PostPaymentReportResponse(
                    grpcResp.Status,
                    grpcResp.KoreId,
                    grpcResp.Artifacts,
                    grpcResp.Events,
                    grpcResp.Meta,
                    grpcResp.ConsolidatedPdfUri,
                    grpcResp.ConsolidatedPdfFilename
                );

                return Ok(resp);
            }
            catch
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
}
