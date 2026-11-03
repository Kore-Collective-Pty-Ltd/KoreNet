using System;
using System.Linq;
using System.Net.Http;
using System.Net.Http.Json;
using System.Text.Json;
using System.Threading.Tasks;
using Grpc.Core;
using Microsoft.AspNetCore.Authorization;
using Microsoft.Extensions.Logging;
using Fabric.Data.Protos.Payments;

namespace Fabric.Data.Services
{
    [AllowAnonymous]
    public class PaymentsGrpcService : Payments.PaymentsBase
    {
        private readonly ILogger<PaymentsGrpcService> _logger;
        private readonly HttpClient _http;
        private readonly RealTreasuryTransferService _realTreasuryTransferService;

        public PaymentsGrpcService(
            ILogger<PaymentsGrpcService> logger,
            RealTreasuryTransferService realTreasuryTransferService)
        {
            _logger = logger;
            _http = new HttpClient();
            _realTreasuryTransferService = realTreasuryTransferService;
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

        public override async Task<ExecuteTreasuryTransferResponse> ExecuteTreasuryTransfer(ExecuteTreasuryTransferRequest request, ServerCallContext context)
        {
            try
            {

                _logger.LogInformation("ExecuteTreasuryTransfer called: {Amount} {Currency} for {Holder}", request.Amount, request.Currency, request.AccountHolder);

                _logger.LogInformation("REAL TRANSFER: Executing actual treasury transfer via RealTreasuryTransferService");

                var realRequest = new RealTreasuryTransferRequest
                {
                    FromVaultId = request.FromVaultId,
                    ToRecipientCode = request.ToRecipientCode,
                    AccountHolder = request.AccountHolder,
                    AccountNumber = request.AccountNumber,
                    SwiftBic = request.SwiftBic,
                    BankName = request.BankName,
                    Currency = request.Currency,
                    Amount = (decimal)request.Amount,
                    Reference = request.Reference,
                    FlashSettle = request.FlashSettle,
                    Anchoring = request.Anchoring,
                    SourceBridge = request.SourceBridge,
                    PayoutRoute = request.PayoutRoute,
                    Signers = request.Signers.ToArray(),
                    ApprovedExecution = request.ApprovedExecution,
                    DryRun = request.DryRun,
                    TransferType = request.TransferType
                };

                var result = await _realTreasuryTransferService.ExecuteRealTransferAsync(realRequest);

                if (!result.Success)
                {
                    _logger.LogError("REAL TRANSFER FAILED: {ErrorMessage}", result.ErrorMessage);
                    throw new RpcException(new Status(StatusCode.Internal, $"Real transfer failed: {result.ErrorMessage}"));
                }

                _logger.LogInformation("REAL TRANSFER SUCCESS: TransferId={TransferId}, KoreId={KoreId}, UETR={Uetr}",
                    result.TransferId, result.KoreId, result.Uetr);

                return new ExecuteTreasuryTransferResponse
                {
                    TransferId = result.TransferId,
                    Status = result.Status,
                    KoreId = result.KoreId,
                    ProviderReference = result.ProviderReference,
                    Mt103PdfPath = "",
                    Mt103Base64 = result.Mt103Base64,
                    CreatedAt = result.CreatedAt,
                    CompletedAt = result.CompletedAt
                };
                    }
            catch (RpcException) { throw; }
            catch (Exception ex)
            {
                _logger?.LogError(ex, "ExecuteTreasuryTransfer failed");
                throw new RpcException(new Status(StatusCode.Internal, $"ExecuteTreasuryTransfer failed: {ex.Message}"));
            }
        }

        private string GenerateMT103(ExecuteTreasuryTransferRequest request, string transferId, string koreId, string providerRef, DateTime timestamp)
        {
            var mt103 = $@"SWIFT MT103 - Single Customer Credit Transfer
================================================================================

Message Type:           MT103
Message Reference:      {providerRef}
KoreID:                {koreId}
Date/Time:             {timestamp:yyyy-MM-dd HH:mm:ss} UTC

================================================================================
TRANSACTION DETAILS
================================================================================

:20:  Transaction Reference
      {providerRef}

:23B: Bank Operation Code
      CRED

:32A: Value Date/Currency/Amount
      {timestamp:yyMMdd}{request.Currency}{request.Amount:F2}

:50K: Ordering Customer
      {request.FromVaultId}
      KoreNet Treasury Vault

:52A: Ordering Institution
      KORENETVXXX
      KoreNet Financial Services

:56A: Intermediary Institution  
      {request.SwiftBic}
      {request.BankName}

:57A: Account With Institution
      {request.SwiftBic}
      {request.BankName}

:59:  Beneficiary
      {request.AccountHolder}
      Account: {request.AccountNumber}

:70:  Remittance Information
      {request.Reference}
      KoreID: {koreId}

:71A: Details of Charges
      OUR

:72:  Sender to Receiver Information
      /ACK/REQUEST ACKNOWLEDGMENT
      /FLASH/{(request.FlashSettle ? "TRUE" : "FALSE")}
      /ANCHOR/{(request.Anchoring ? "TRUE" : "FALSE")}
      /ROUTE/{request.PayoutRoute}
      /SIGNERS/{string.Join(",", request.Signers)}

================================================================================
COMPLIANCE & AUTHORIZATION
================================================================================

Transfer Type:         {request.TransferType}
Source Bridge:         {request.SourceBridge}
Payout Route:          {request.PayoutRoute}
Flash Settlement:      {(request.FlashSettle ? "ENABLED" : "DISABLED")}
Blockchain Anchoring:  {(request.Anchoring ? "ENABLED" : "DISABLED")}
Approved Execution:    {(request.ApprovedExecution ? "TRUE" : "FALSE")}
Dry Run Mode:          {(request.DryRun ? "TRUE (SIMULATION)" : "FALSE (PRODUCTION)")}

Authorized Signers:    {string.Join(", ", request.Signers)}

================================================================================
BLOCKCHAIN ANCHORING
================================================================================

Transaction Hash:      {Guid.Empty:N}
Block Height:          {timestamp.Ticks % 1000000}
Timestamp:             {timestamp:o}
Network:               KoreNet Universal Ledger Layer (ULL)

================================================================================
END OF MT103 MESSAGE
================================================================================

Generated by: KoreNet Fabric.Data Payments Service
Timestamp: {DateTime.UtcNow:o}
Transfer ID: {transferId}
";
            return mt103;
        }
    }
}
