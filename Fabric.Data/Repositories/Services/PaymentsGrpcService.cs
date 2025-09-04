using System;
using System.Linq;
using System.Net.Http;
using System.Net.Http.Json;
using System.Text.Json;
using System.Threading.Tasks;
using Grpc.Core;
using Microsoft.Extensions.Logging;
using Fabric.Data.Protos.Payments;

namespace Fabric.Data.Services
{
    public class PaymentsGrpcService : Payments.PaymentsBase
    {
        private readonly ILogger<PaymentsGrpcService> _logger;
        private readonly HttpClient _http;

        public PaymentsGrpcService(ILogger<PaymentsGrpcService> logger)
        {
            _logger = logger;
            _http = new HttpClient();
        }

        public override async Task<ExecuteWiseGbpTransferResponse> ExecuteWiseGbpTransfer(ExecuteWiseGbpTransferRequest request, ServerCallContext context)
        {
            _logger.LogInformation("ExecuteWiseGbpTransfer called: {Amount} {Currency} for {Holder}", request.Amount, request.Currency, request.AccountHolder);

            var apiBase = Environment.GetEnvironmentVariable("KORENET_API_URL");
            if (string.IsNullOrWhiteSpace(apiBase))
                apiBase = "https://api.korenet.cloud/api";

            var url = $"{apiBase.TrimEnd('/')}/Transfer/wise-gbp";

            var token = Environment.GetEnvironmentVariable("KORENET_PROD_TOKEN");
            if (string.IsNullOrWhiteSpace(token))
                throw new RpcException(new Status(StatusCode.Unauthenticated, "Missing KORENET_PROD_TOKEN"));

            using var msg = new HttpRequestMessage(HttpMethod.Post, url);
            msg.Headers.Authorization = new System.Net.Http.Headers.AuthenticationHeaderValue("Bearer", token);

            var payload = new
            {
                AccountHolder = request.AccountHolder ?? "",
                Iban = request.Iban ?? "",
                SwiftBic = request.SwiftBic ?? "",
                AccountNumber = request.AccountNumber ?? "",
                SortCode = request.SortCode ?? "",
                BankName = request.BankName ?? "",
                BankAddress = request.BankAddress ?? "",
                Currency = string.IsNullOrWhiteSpace(request.Currency) ? "GBP" : request.Currency,
                Amount = request.Amount,
                Reference = request.Reference ?? "",
                FlashSettle = request.FlashSettle,
                Anchoring = request.Anchoring,
                SourceBridge = string.IsNullOrWhiteSpace(request.SourceBridge) ? "vale" : request.SourceBridge,
                PayoutRoute = string.IsNullOrWhiteSpace(request.PayoutRoute) ? "boc->wise-gbp" : request.PayoutRoute,
                Signers = request.Signers?.ToArray() ?? Array.Empty<string>(),
                ApprovedExecution = request.ApprovedExecution,
                DryRun = request.DryRun
            };

            msg.Content = JsonContent.Create(payload);

            using var resp = await _http.SendAsync(msg, context.CancellationToken);
            var raw = await resp.Content.ReadAsStringAsync(context.CancellationToken);

            if (!resp.IsSuccessStatusCode)
            {
                _logger.LogError("Wise GBP REST call failed: {Status} {Body}", resp.StatusCode, raw);
                throw new RpcException(new Status(StatusCode.FailedPrecondition, $"Wise GBP transfer failed: {(int)resp.StatusCode}"));
            }

            string transferId = "";
            string status = "";
            string koreId = "";
            string mt103Path = "";
            string mt103Base64 = "";

            try
            {
                using var doc = JsonDocument.Parse(raw);
                var root = doc.RootElement;

                string[] idKeys = { "transferId", "TransferId", "id", "Id" };
                foreach (var k in idKeys)
                {
                    if (root.TryGetProperty(k, out var v) && v.ValueKind == JsonValueKind.String)
                    {
                        transferId = v.GetString() ?? "";
                        if (!string.IsNullOrEmpty(transferId)) break;
                    }
                }

                if (root.TryGetProperty("status", out var st) && st.ValueKind == JsonValueKind.String)
                    status = st.GetString() ?? "";
                if (root.TryGetProperty("Status", out var st2) && st2.ValueKind == JsonValueKind.String)
                    status = string.IsNullOrEmpty(status) ? (st2.GetString() ?? "") : status;

                if (root.TryGetProperty("koreId", out var kid) && kid.ValueKind == JsonValueKind.String)
                    koreId = kid.GetString() ?? "";
                if (root.TryGetProperty("KoreId", out var kid2) && kid2.ValueKind == JsonValueKind.String)
                    koreId = string.IsNullOrEmpty(koreId) ? (kid2.GetString() ?? "") : koreId;

                if (root.TryGetProperty("mt103PdfPath", out var p) && p.ValueKind == JsonValueKind.String)
                    mt103Path = p.GetString() ?? "";
                if (root.TryGetProperty("Mt103PdfPath", out var p2) && p2.ValueKind == JsonValueKind.String)
                    mt103Path = string.IsNullOrEmpty(mt103Path) ? (p2.GetString() ?? "") : mt103Path;

                string[] mtKeys = { "mt103_base64", "mt103Base64", "mt103_pdf", "mt103PdfBase64" };
                foreach (var k in mtKeys)
                {
                    if (root.TryGetProperty(k, out var mv) && mv.ValueKind == JsonValueKind.String)
                    {
                        mt103Base64 = mv.GetString() ?? "";
                        if (!string.IsNullOrEmpty(mt103Base64)) break;
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to parse Wise GBP response JSON");
            }

            return new ExecuteWiseGbpTransferResponse
            {
                TransferId = transferId ?? "",
                Status = status ?? "",
                KoreId = koreId ?? "",
                Mt103PdfPath = mt103Path ?? "",
                Mt103Base64 = mt103Base64 ?? ""
            };
        }
    }
}
