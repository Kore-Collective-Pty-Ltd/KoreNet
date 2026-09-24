using System;
using System.Linq;
using System.Net.Http;
using System.Net.Http.Json;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Grpc.Core;
using Microsoft.AspNetCore.Authorization;
using Microsoft.Extensions.Logging;
using Fabric.Data.Protos.MuntahaDepositRail;

namespace Fabric.Data.Services
{
    /// <summary>
    /// gRPC service for the Muntaha System M1 Deposit Rail.
    /// Proxies gRPC calls to the KoreNet API REST endpoints for Muntaha operations.
    /// Internal module-to-module communication uses this gRPC service via Fabric.
    /// </summary>
    [AllowAnonymous]
    public class MuntahaDepositRailGrpcService : MuntahaDepositRail.MuntahaDepositRailBase
    {
        private readonly ILogger<MuntahaDepositRailGrpcService> _logger;
        private readonly HttpClient _http;

        public MuntahaDepositRailGrpcService(
            ILogger<MuntahaDepositRailGrpcService> logger,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _http = httpClientFactory.CreateClient();
        }

        public override async Task<MuntahaFullDepositResponse> ExecuteFullDeposit(
            MuntahaFullDepositRequest request, ServerCallContext context)
        {
            try
            {

                _logger.LogInformation(
                    "ExecuteFullDeposit called: {Amount} {Currency} UETR={Uetr}",
                    request.Amount, request.Currency, request.Uetr);

                var apiBase = GetApiBase();
                var token = GetAuthToken(context);

                var url = $"{apiBase}/muntaha/deposit/full-lifecycle";

                var payload = new
                {
                    uetr = request.Uetr,
                    amount = request.Amount,
                    currency = string.IsNullOrWhiteSpace(request.Currency) ? "EUR" : request.Currency,
                    toAccountNumber = string.IsNullOrWhiteSpace(request.ToAccountNumber) ? "VAULT_EUR" : request.ToAccountNumber,
                    sourceBridge = string.IsNullOrWhiteSpace(request.SourceBridge) ? "vale" : request.SourceBridge,
                    payoutRoute = string.IsNullOrWhiteSpace(request.PayoutRoute) ? "muntaha->vale->boc" : request.PayoutRoute,
                    signers = request.Signers.ToArray(),
                    approvedExecution = request.ApprovedExecution,
                    dryRun = request.DryRun
                };

                using var msg = CreateAuthorizedRequest(HttpMethod.Post, url, token);
                msg.Content = JsonContent.Create(payload);

                using var resp = await _http.SendAsync(msg, context.CancellationToken);
                var raw = await resp.Content.ReadAsStringAsync(context.CancellationToken);

                if (!resp.IsSuccessStatusCode)
                {
                    _logger.LogError("Muntaha full deposit REST call failed: {Status} {Body}",
                        resp.StatusCode, raw);
                    throw new RpcException(new Status(StatusCode.FailedPrecondition,
                        $"Muntaha full deposit failed: {(int)resp.StatusCode}"));
                }

                return ParseFullDepositResponse(raw, request.Uetr);
                    }
            catch (RpcException) { throw; }
            catch (Exception ex)
            {
                _logger?.LogError(ex, "ExecuteFullDeposit failed");
                throw new RpcException(new Status(StatusCode.Internal, $"ExecuteFullDeposit failed: {ex.Message}"));
            }
        }

        public override async Task<MuntahaRecordReceiptResponse> RecordReceipt(
            MuntahaRecordReceiptRequest request, ServerCallContext context)
        {
            try
            {

                _logger.LogInformation(
                    "RecordReceipt called: {Amount} {Currency} UETR={Uetr}",
                    request.Amount, request.Currency, request.Uetr);

                var apiBase = GetApiBase();
                var token = GetAuthToken(context);

                var url = $"{apiBase}/muntaha/deposit/record";

                var payload = new
                {
                    uetr = request.Uetr,
                    amount = request.Amount,
                    currency = string.IsNullOrWhiteSpace(request.Currency) ? "EUR" : request.Currency,
                    toAccountNumber = string.IsNullOrWhiteSpace(request.ToAccountNumber) ? "VAULT_EUR" : request.ToAccountNumber
                };

                using var msg = CreateAuthorizedRequest(HttpMethod.Post, url, token);
                msg.Content = JsonContent.Create(payload);

                using var resp = await _http.SendAsync(msg, context.CancellationToken);
                var raw = await resp.Content.ReadAsStringAsync(context.CancellationToken);

                if (!resp.IsSuccessStatusCode)
                {
                    _logger.LogError("Muntaha record receipt failed: {Status} {Body}",
                        resp.StatusCode, raw);

                    return new MuntahaRecordReceiptResponse
                    {
                        Success = false,
                        Error = $"Record receipt failed: {(int)resp.StatusCode}"
                    };
                }

                return ParseRecordReceiptResponse(raw, request.Uetr);
                    }
            catch (RpcException) { throw; }
            catch (Exception ex)
            {
                _logger?.LogError(ex, "RecordReceipt failed");
                throw new RpcException(new Status(StatusCode.Internal, $"RecordReceipt failed: {ex.Message}"));
            }
        }

        public override async Task<MuntahaStageResponse> VerifyReceipt(
            MuntahaVerifyRequest request, ServerCallContext context)
        {
            try
            {

                return await ExecuteStageOperation("verify", request.Uetr, context);
                    }
            catch (RpcException) { throw; }
            catch (Exception ex)
            {
                _logger?.LogError(ex, "VerifyReceipt failed");
                throw new RpcException(new Status(StatusCode.Internal, $"VerifyReceipt failed: {ex.Message}"));
            }
        }

        public override async Task<MuntahaStageResponse> PostReceipt(
            MuntahaPostRequest request, ServerCallContext context)
        {
            try
            {

                return await ExecuteStageOperation("post", request.Uetr, context);
                    }
            catch (RpcException) { throw; }
            catch (Exception ex)
            {
                _logger?.LogError(ex, "PostReceipt failed");
                throw new RpcException(new Status(StatusCode.Internal, $"PostReceipt failed: {ex.Message}"));
            }
        }

        public override async Task<MuntahaStageResponse> CompleteReceipt(
            MuntahaCompleteRequest request, ServerCallContext context)
        {
            try
            {

                return await ExecuteStageOperation("complete", request.Uetr, context);
                    }
            catch (RpcException) { throw; }
            catch (Exception ex)
            {
                _logger?.LogError(ex, "CompleteReceipt failed");
                throw new RpcException(new Status(StatusCode.Internal, $"CompleteReceipt failed: {ex.Message}"));
            }
        }

        public override async Task<MuntahaBalanceResponse> CheckBalance(
            MuntahaBalanceRequest request, ServerCallContext context)
        {
            _logger.LogInformation("CheckBalance called");

            var apiBase = GetApiBase();
            var token = GetAuthToken(context);

            var url = $"{apiBase}/muntaha/balance";

            using var msg = CreateAuthorizedRequest(HttpMethod.Get, url, token);

            using var resp = await _http.SendAsync(msg, context.CancellationToken);
            var raw = await resp.Content.ReadAsStringAsync(context.CancellationToken);

            if (!resp.IsSuccessStatusCode)
            {
                _logger.LogError("Muntaha balance check failed: {Status} {Body}",
                    resp.StatusCode, raw);

                return new MuntahaBalanceResponse
                {
                    Success = false,
                    Error = $"Balance check failed: {(int)resp.StatusCode}"
                };
            }

            try
            {
                using var doc = JsonDocument.Parse(raw);
                var root = doc.RootElement;

                return new MuntahaBalanceResponse
                {
                    Success = true,
                    Balance = GetStringProperty(root, "balance"),
                    Currency = GetStringProperty(root, "currency"),
                    AccountReference = GetStringProperty(root, "accountReference", "account_reference"),
                    Timestamp = GetStringProperty(root, "timestamp")
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        public override async Task<MuntahaStatusResponse> GetEntryStatus(
            MuntahaStatusRequest request, ServerCallContext context)
        {
            _logger.LogInformation("GetEntryStatus called: UETR={Uetr}", request.Uetr);

            var apiBase = GetApiBase();
            var token = GetAuthToken(context);

            var url = $"{apiBase}/muntaha/status/{request.Uetr}";

            using var msg = CreateAuthorizedRequest(HttpMethod.Get, url, token);

            using var resp = await _http.SendAsync(msg, context.CancellationToken);
            var raw = await resp.Content.ReadAsStringAsync(context.CancellationToken);

            if (!resp.IsSuccessStatusCode)
            {
                _logger.LogError("Muntaha status check failed: {Status} {Body}",
                    resp.StatusCode, raw);

                return new MuntahaStatusResponse
                {
                    Success = false,
                    Uetr = request.Uetr,
                    Error = $"Status check failed: {(int)resp.StatusCode}"
                };
            }

            try
            {
                using var doc = JsonDocument.Parse(raw);
                var root = doc.RootElement;

                return new MuntahaStatusResponse
                {
                    Success = true,
                    Uetr = request.Uetr,
                    TxId = GetStringProperty(root, "txId", "tx_id"),
                    Amount = GetStringProperty(root, "amount"),
                    Currency = GetStringProperty(root, "currency"),
                    ToAccountNumber = GetStringProperty(root, "toAccountNumber", "to_account_number"),
                    State = GetStringProperty(root, "state", "ledgerState", "ledger_state"),
                    CreatedAt = GetStringProperty(root, "createdAt", "created_at"),
                    VerifiedAt = GetStringProperty(root, "verifiedAt", "verified_at"),
                    PostedAt = GetStringProperty(root, "postedAt", "posted_at"),
                    CompletedAt = GetStringProperty(root, "completedAt", "completed_at")
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        // ─── Helper Methods ──────────────────────────────────────────────

        private async Task<MuntahaStageResponse> ExecuteStageOperation(
            string stage, string uetr, ServerCallContext context)
        {
            _logger.LogInformation("Muntaha {Stage} called: UETR={Uetr}", stage, uetr);

            var apiBase = GetApiBase();
            var token = GetAuthToken(context);

            var url = $"{apiBase}/muntaha/deposit/{stage}";

            var payload = new { uetr };

            using var msg = CreateAuthorizedRequest(HttpMethod.Post, url, token);
            msg.Content = JsonContent.Create(payload);

            using var resp = await _http.SendAsync(msg, context.CancellationToken);
            var raw = await resp.Content.ReadAsStringAsync(context.CancellationToken);

            if (!resp.IsSuccessStatusCode)
            {
                _logger.LogError("Muntaha {Stage} failed: {Status} {Body}",
                    stage, resp.StatusCode, raw);

                return new MuntahaStageResponse
                {
                    Success = false,
                    Operation = stage,
                    Uetr = uetr,
                    Error = $"{stage} failed: {(int)resp.StatusCode}",
                    Timestamp = DateTime.UtcNow.ToString("O")
                };
            }

            try
            {
                using var doc = JsonDocument.Parse(raw);
                var root = doc.RootElement;

                return new MuntahaStageResponse
                {
                    Success = true,
                    Operation = stage,
                    Uetr = uetr,
                    LedgerState = GetStringProperty(root, "ledgerState", "ledger_state"),
                    Timestamp = DateTime.UtcNow.ToString("O")
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        private static string GetApiBase()
        {
            var apiBase = Environment.GetEnvironmentVariable("KORENET_API_URL");
            if (string.IsNullOrWhiteSpace(apiBase))
                apiBase = "https://api.korenet.cloud/api";
            return apiBase.TrimEnd('/');
        }

        private static string GetAuthToken(ServerCallContext context)
        {
            var token = Environment.GetEnvironmentVariable("KORENET_PROD_TOKEN");
            if (string.IsNullOrWhiteSpace(token))
            {
                // Try to get from gRPC metadata
                var authEntry = context.RequestHeaders.Get("authorization");
                if (authEntry != null)
                {
                    token = authEntry.Value.Replace("Bearer ", "");
                }
            }
            return token ?? "";
        }

        private static HttpRequestMessage CreateAuthorizedRequest(
            HttpMethod method, string url, string token)
        {
            var msg = new HttpRequestMessage(method, url);
            if (!string.IsNullOrWhiteSpace(token))
            {
                msg.Headers.Authorization =
                    new System.Net.Http.Headers.AuthenticationHeaderValue("Bearer", token);
            }
            msg.Headers.Add("x-sentinel-trace", $"TRACE-{DateTime.UtcNow:yyyyMMddHHmmssffff}");
            return msg;
        }

        private MuntahaFullDepositResponse ParseFullDepositResponse(string raw, string uetr)
        {
            try
            {
                using var doc = JsonDocument.Parse(raw);
                var root = doc.RootElement;

                var response = new MuntahaFullDepositResponse
                {
                    Success = root.TryGetProperty("success", out var s) && s.GetBoolean(),
                    Uetr = uetr,
                    LifecycleId = GetStringProperty(root, "lifecycleId", "lifecycle_id"),
                    TxId = GetStringProperty(root, "txId", "tx_id"),
                    FinalState = GetStringProperty(root, "finalState", "final_state"),
                    KoreId = GetStringProperty(root, "koreId", "kore_id"),
                    Timestamp = DateTime.UtcNow.ToString("O")
                };

                if (!response.Success)
                {
                    response.Error = GetStringProperty(root, "error");
                }

                return response;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        private MuntahaRecordReceiptResponse ParseRecordReceiptResponse(string raw, string uetr)
        {
            try
            {
                using var doc = JsonDocument.Parse(raw);
                var root = doc.RootElement;

                return new MuntahaRecordReceiptResponse
                {
                    Success = root.TryGetProperty("success", out var s) && s.GetBoolean(),
                    Status = GetStringProperty(root, "status"),
                    TxId = GetStringProperty(root, "txId", "tx_id"),
                    CreatedAt = GetStringProperty(root, "createdAt", "created_at"),
                    Uetr = uetr,
                    LedgerState = GetStringProperty(root, "ledgerState", "ledger_state")
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        private static string GetStringProperty(JsonElement root, params string[] keys)
        {
            foreach (var key in keys)
            {
                if (root.TryGetProperty(key, out var value) && value.ValueKind == JsonValueKind.String)
                {
                    var str = value.GetString();
                    if (!string.IsNullOrEmpty(str))
                        return str;
                }
            }
            return "";
        }
    }
}
