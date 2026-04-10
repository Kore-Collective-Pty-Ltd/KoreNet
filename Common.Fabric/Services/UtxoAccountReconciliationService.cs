using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;

namespace Common.Fabric.Services
{
    public interface IUtxoAccountReconciliationService
    {
        Task<UtxoReconciliationResult> ReconcileUtxoToAccountAsync(UtxoReconciliationRequest request);
        Task<AccountState> GetAccountStateAsync(string accountId);
        Task<UtxoState> GetUtxoStateAsync(string txid, int outputIndex);
        Task<bool> MarkUtxoAsSpentAsync(string txid, int outputIndex, string spendingTxid);
        Task<bool> CreditAccountAsync(string accountId, double amount, string reference);
        Task<bool> DebitAccountAsync(string accountId, double amount, string reference);
        Task<List<PendingReconciliation>> GetPendingReconciliationsAsync();
        Task<bool> ResolvePendingReconciliationAsync(string reconciliationId, ReconciliationStatus status);
    }

    public class UtxoAccountReconciliationService : IUtxoAccountReconciliationService
    {
        private readonly ILogger<UtxoAccountReconciliationService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;
        private readonly HttpClient _httpClient;
        private readonly IConfiguration _configuration;

        private static readonly JsonSerializerOptions CaseInsensitiveJson = new() { PropertyNameCaseInsensitive = true };

        public UtxoAccountReconciliationService(
            ILogger<UtxoAccountReconciliationService> logger,
            IAuditTrail auditTrail,
            IKoreIdService koreIdService,
            IHttpClientFactory httpClientFactory,
            IConfiguration configuration)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
            _httpClient = httpClientFactory.CreateClient("FabricGateway");
            _configuration = configuration;
        }

        private string VaultEndpoint => _configuration["KoreVault:Endpoint"]
            ?? Environment.GetEnvironmentVariable("KOREVAULT_API_ENDPOINT")
            ?? "https://api.korenet.cloud/api/v1/vault";

        private string KoreChainEndpoint => _configuration["KoreChain:Endpoint"]
            ?? Environment.GetEnvironmentVariable("KORECHAIN_API_ENDPOINT")
            ?? "http://korenet-korechain.default.svc.cluster.local";

        private void AddLickHeaders(HttpRequestMessage request, string body)
        {
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
            if (string.IsNullOrEmpty(lickKey)) return;
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var canonical = body + "\n" + timestamp;
            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(lickKey));
            var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(canonical));
            var signature = BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant();
            request.Headers.Add("x-lick-ts", timestamp);
            request.Headers.Add("x-lick-sig", signature);
        }

        public async Task<UtxoReconciliationResult> ReconcileUtxoToAccountAsync(UtxoReconciliationRequest request)
        {
            var reconciliationId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
            var startTime = DateTime.UtcNow;

            await _auditTrail.LogAsync("UtxoReconciliationStarted", new
            {
                reconciliationId,
                bitcoinTxId = request.BitcoinTxId,
                outputIndex = request.OutputIndex,
                targetAccount = request.TargetAccountId,
                amount = request.Amount,
                confirmations = request.Confirmations
            });

            try
            {
                var utxoKey = $"{request.BitcoinTxId}:{request.OutputIndex}";
                var utxoState = await GetUtxoStateAsync(request.BitcoinTxId, request.OutputIndex);

                if (utxoState == null)
                {
                    // Register new UTXO via KoreChain API
                    var registerPayload = JsonSerializer.Serialize(new
                    {
                        txId = request.BitcoinTxId,
                        outputIndex = request.OutputIndex,
                        amount = request.Amount,
                        confirmations = request.Confirmations,
                        createdAt = DateTime.UtcNow
                    });

                    using var registerRequest = new HttpRequestMessage(HttpMethod.Post,
                        $"{KoreChainEndpoint}/utxo/register");
                    registerRequest.Content = new StringContent(registerPayload, Encoding.UTF8, "application/json");
                    AddLickHeaders(registerRequest, registerPayload);

                    var registerResp = await _httpClient.SendAsync(registerRequest);
                    if (!registerResp.IsSuccessStatusCode)
                    {
                        _logger.LogError("Failed to register UTXO {TxId}:{OutputIndex}, status {StatusCode}. Aborting reconciliation.",
                            request.BitcoinTxId, request.OutputIndex, registerResp.StatusCode);

                        return new UtxoReconciliationResult
                        {
                            ReconciliationId = reconciliationId,
                            Status = ReconciliationStatus.Failed,
                            Success = false,
                            Message = $"Failed to register UTXO {request.BitcoinTxId}:{request.OutputIndex} in KoreChain (HTTP {(int)registerResp.StatusCode})",
                            ProcessingTimeMs = (DateTime.UtcNow - startTime).TotalMilliseconds
                        };
                    }

                    utxoState = new UtxoState
                    {
                        TxId = request.BitcoinTxId,
                        OutputIndex = request.OutputIndex,
                        Amount = request.Amount,
                        IsSpent = false,
                        Confirmations = request.Confirmations,
                        CreatedAt = DateTime.UtcNow,
                        LastUpdated = DateTime.UtcNow
                    };
                }

                if (request.Confirmations < 3)
                {
                    var pending = new PendingReconciliation
                    {
                        ReconciliationId = reconciliationId,
                        BitcoinTxId = request.BitcoinTxId,
                        OutputIndex = request.OutputIndex,
                        TargetAccountId = request.TargetAccountId,
                        Amount = request.Amount,
                        CurrentConfirmations = request.Confirmations,
                        RequiredConfirmations = 3,
                        Status = ReconciliationStatus.PendingConfirmations,
                        CreatedAt = DateTime.UtcNow,
                        Uetr = request.Uetr
                    };

                    // Persist pending reconciliation via KoreChain API
                    var pendingPayload = JsonSerializer.Serialize(pending);
                    using var pendingRequest = new HttpRequestMessage(HttpMethod.Post,
                        $"{KoreChainEndpoint}/reconciliation/pending");
                    pendingRequest.Content = new StringContent(pendingPayload, Encoding.UTF8, "application/json");
                    AddLickHeaders(pendingRequest, pendingPayload);
                    using var pendingResp = await _httpClient.SendAsync(pendingRequest);

                    if (!pendingResp.IsSuccessStatusCode)
                    {
                        _logger.LogError(
                            "Failed to persist pending reconciliation {ReconciliationId} for UTXO {TxId}:{OutputIndex}. Status: {StatusCode}",
                            reconciliationId, request.BitcoinTxId, request.OutputIndex, pendingResp.StatusCode);

                        return new UtxoReconciliationResult
                        {
                            ReconciliationId = reconciliationId,
                            Status = ReconciliationStatus.Failed,
                            Success = false,
                            Message = $"Failed to persist pending reconciliation record: {pendingResp.StatusCode}",
                            UtxoState = utxoState,
                            AccountState = await GetAccountStateAsync(request.TargetAccountId),
                            ProcessingTimeMs = (DateTime.UtcNow - startTime).TotalMilliseconds
                        };
                    }

                    _logger.LogWarning(
                        "UTXO {TxId}:{OutputIndex} has insufficient confirmations ({Current}/{Required}). Creating pending reconciliation {ReconciliationId}",
                        request.BitcoinTxId, request.OutputIndex, request.Confirmations, 3, reconciliationId);

                    return new UtxoReconciliationResult
                    {
                        ReconciliationId = reconciliationId,
                        Status = ReconciliationStatus.PendingConfirmations,
                        Success = false,
                        Message = $"Waiting for confirmations: {request.Confirmations}/3",
                        UtxoState = utxoState,
                        AccountState = await GetAccountStateAsync(request.TargetAccountId),
                        ProcessingTimeMs = (DateTime.UtcNow - startTime).TotalMilliseconds
                    };
                }

                if (utxoState.IsSpent)
                {
                    _logger.LogError(
                        "UTXO {TxId}:{OutputIndex} is already spent in transaction {SpendingTxId}",
                        request.BitcoinTxId, request.OutputIndex, utxoState.SpendingTxId);

                    return new UtxoReconciliationResult
                    {
                        ReconciliationId = reconciliationId,
                        Status = ReconciliationStatus.Failed,
                        Success = false,
                        Message = $"UTXO already spent in transaction {utxoState.SpendingTxId}",
                        UtxoState = utxoState,
                        ProcessingTimeMs = (DateTime.UtcNow - startTime).TotalMilliseconds
                    };
                }

                var accountState = await GetAccountStateAsync(request.TargetAccountId);
                if (accountState == null)
                {
                    _logger.LogWarning("Account {AccountId} not found during UTXO reconciliation", request.TargetAccountId);
                    return new UtxoReconciliationResult
                    {
                        ReconciliationId = reconciliationId,
                        Status = ReconciliationStatus.Failed,
                        Success = false,
                        Message = $"Account {request.TargetAccountId} not found",
                        UtxoState = utxoState,
                        ProcessingTimeMs = (DateTime.UtcNow - startTime).TotalMilliseconds
                    };
                }

                var creditSuccess = await CreditAccountAsync(
                    request.TargetAccountId, 
                    request.Amount, 
                    $"Bitcoin UTXO {request.BitcoinTxId}:{request.OutputIndex}");

                if (!creditSuccess)
                {
                    _logger.LogError(
                        "Failed to credit account {AccountId} with amount {Amount}",
                        request.TargetAccountId, request.Amount);

                    return new UtxoReconciliationResult
                    {
                        ReconciliationId = reconciliationId,
                        Status = ReconciliationStatus.Failed,
                        Success = false,
                        Message = "Failed to credit account",
                        UtxoState = utxoState,
                        AccountState = accountState,
                        ProcessingTimeMs = (DateTime.UtcNow - startTime).TotalMilliseconds
                    };
                }

                var markSpentSuccess = await MarkUtxoAsSpentAsync(request.BitcoinTxId, request.OutputIndex, reconciliationId);
                if (!markSpentSuccess)
                {
                    _logger.LogError(
                        "CRITICAL: Account {AccountId} credited but UTXO {TxId}:{OutputIndex} not marked as spent. Attempting compensating debit.",
                        request.TargetAccountId, request.BitcoinTxId, request.OutputIndex);

                    var debitSuccess = await DebitAccountAsync(
                        request.TargetAccountId,
                        request.Amount,
                        $"COMPENSATING_REVERSAL: UTXO {request.BitcoinTxId}:{request.OutputIndex} mark-spent failed");

                    await _auditTrail.LogAsync("UtxoReconciliationCompensatingReversal", new
                    {
                        reconciliationId,
                        bitcoinTxId = request.BitcoinTxId,
                        outputIndex = request.OutputIndex,
                        targetAccount = request.TargetAccountId,
                        amount = request.Amount,
                        debitSuccess
                    });

                    return new UtxoReconciliationResult
                    {
                        ReconciliationId = reconciliationId,
                        Status = ReconciliationStatus.Failed,
                        Success = false,
                        Message = debitSuccess
                            ? "UTXO mark-spent failed; compensating debit applied"
                            : "CRITICAL: UTXO mark-spent failed AND compensating debit failed — manual intervention required",
                        UtxoState = utxoState,
                        AccountState = await GetAccountStateAsync(request.TargetAccountId),
                        ProcessingTimeMs = (DateTime.UtcNow - startTime).TotalMilliseconds
                    };
                }

                accountState = await GetAccountStateAsync(request.TargetAccountId);

                await _auditTrail.LogAsync("UtxoReconciliationCompleted", new
                {
                    reconciliationId,
                    bitcoinTxId = request.BitcoinTxId,
                    outputIndex = request.OutputIndex,
                    targetAccount = request.TargetAccountId,
                    amount = request.Amount,
                    newBalance = accountState?.Balance ?? 0,
                    processingTimeMs = (DateTime.UtcNow - startTime).TotalMilliseconds
                });

                _logger.LogInformation(
                    "Successfully reconciled UTXO {TxId}:{OutputIndex} to account {AccountId}. New balance: {Balance}",
                    request.BitcoinTxId, request.OutputIndex, request.TargetAccountId, accountState?.Balance ?? 0);

                return new UtxoReconciliationResult
                {
                    ReconciliationId = reconciliationId,
                    Status = ReconciliationStatus.Completed,
                    Success = true,
                    Message = "Reconciliation completed successfully",
                    UtxoState = utxoState,
                    AccountState = accountState,
                    ProcessingTimeMs = (DateTime.UtcNow - startTime).TotalMilliseconds
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "An error occurred.");
                throw;
            }
        }

        public async Task<AccountState> GetAccountStateAsync(string accountId)
        {
            try
            {
                using var request = new HttpRequestMessage(HttpMethod.Get,
                    $"{VaultEndpoint}/accounts/{Uri.EscapeDataString(accountId)}/state");
                AddLickHeaders(request, accountId);

                var response = await _httpClient.SendAsync(request);
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync();
                    return JsonSerializer.Deserialize<AccountState>(content, CaseInsensitiveJson);
                }

                _logger.LogWarning("GetAccountState returned {StatusCode} for {AccountId}", response.StatusCode, accountId);
                return null;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get account state for {AccountId}", accountId);
                return null;
            }
        }

        public async Task<UtxoState> GetUtxoStateAsync(string txid, int outputIndex)
        {
            try
            {
                using var request = new HttpRequestMessage(HttpMethod.Get,
                    $"{KoreChainEndpoint}/utxo/{Uri.EscapeDataString(txid)}/{outputIndex}");
                AddLickHeaders(request, $"{txid}:{outputIndex}");

                var response = await _httpClient.SendAsync(request);
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync();
                    return JsonSerializer.Deserialize<UtxoState>(content, CaseInsensitiveJson);
                }

                if (response.StatusCode == System.Net.HttpStatusCode.NotFound)
                    return null;

                // Non-404 errors must throw to prevent caller from treating transient failures as "not found"
                // which could lead to double-credit of the same UTXO
                var errorBody = await response.Content.ReadAsStringAsync();
                throw new HttpRequestException(
                    $"GetUtxoState returned {response.StatusCode} for {txid}:{outputIndex}. Body: {errorBody}");
            }
            catch (HttpRequestException)
            {
                throw; // Re-throw HTTP errors to caller — do not swallow
            }
            catch (Exception ex)
            {
                throw new HttpRequestException(
                    $"Failed to get UTXO state for {txid}:{outputIndex}", ex);
            }
        }

        public async Task<bool> MarkUtxoAsSpentAsync(string txid, int outputIndex, string spendingTxid)
        {
            try
            {
                var payload = JsonSerializer.Serialize(new
                {
                    txid,
                    outputIndex,
                    spendingTxid,
                    spentAt = DateTime.UtcNow
                });

                using var request = new HttpRequestMessage(HttpMethod.Post,
                    $"{KoreChainEndpoint}/utxo/mark-spent");
                request.Content = new StringContent(payload, Encoding.UTF8, "application/json");
                AddLickHeaders(request, payload);

                var response = await _httpClient.SendAsync(request);

                if (response.IsSuccessStatusCode)
                {
                    await _auditTrail.LogAsync("UtxoMarkedAsSpent", new
                    {
                        txid,
                        outputIndex,
                        spendingTxid
                    });
                    return true;
                }

                _logger.LogWarning("MarkUtxoAsSpent returned {StatusCode} for {TxId}:{OutputIndex}", response.StatusCode, txid, outputIndex);
                return false;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to mark UTXO as spent for {TxId}:{OutputIndex}", txid, outputIndex);
                return false;
            }
        }

        public async Task<bool> CreditAccountAsync(string accountId, double amount, string reference)
        {
            try
            {
                var transactionId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
                var payload = JsonSerializer.Serialize(new
                {
                    accountId,
                    amount,
                    reference,
                    transactionId,
                    type = "CREDIT",
                    timestamp = DateTime.UtcNow
                });

                using var request = new HttpRequestMessage(HttpMethod.Post,
                    $"{VaultEndpoint}/accounts/{Uri.EscapeDataString(accountId)}/credit");
                request.Content = new StringContent(payload, Encoding.UTF8, "application/json");
                AddLickHeaders(request, payload);

                var response = await _httpClient.SendAsync(request);

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync();
                    var result = JsonSerializer.Deserialize<JsonElement>(content, CaseInsensitiveJson);
                    var newBalance = result.TryGetProperty("balance", out var b) ? b.GetDouble() : 0.0;

                    await _auditTrail.LogAsync("AccountCredited", new
                    {
                        accountId,
                        amount,
                        reference,
                        newBalance
                    });
                    return true;
                }

                _logger.LogWarning("CreditAccount returned {StatusCode} for {AccountId}", response.StatusCode, accountId);
                return false;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to credit account {AccountId}", accountId);
                return false;
            }
        }

        public async Task<bool> DebitAccountAsync(string accountId, double amount, string reference)
        {
            try
            {
                var transactionId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
                var payload = JsonSerializer.Serialize(new
                {
                    accountId,
                    amount,
                    reference,
                    transactionId,
                    type = "DEBIT",
                    timestamp = DateTime.UtcNow
                });

                using var request = new HttpRequestMessage(HttpMethod.Post,
                    $"{VaultEndpoint}/accounts/{Uri.EscapeDataString(accountId)}/debit");
                request.Content = new StringContent(payload, Encoding.UTF8, "application/json");
                AddLickHeaders(request, payload);

                var response = await _httpClient.SendAsync(request);

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync();
                    var result = JsonSerializer.Deserialize<JsonElement>(content, CaseInsensitiveJson);
                    var newBalance = result.TryGetProperty("balance", out var b) ? b.GetDouble() : 0.0;

                    await _auditTrail.LogAsync("AccountDebited", new
                    {
                        accountId,
                        amount,
                        reference,
                        newBalance
                    });
                    return true;
                }

                if (response.StatusCode == System.Net.HttpStatusCode.Conflict)
                {
                    _logger.LogWarning("Insufficient balance in account {AccountId} for debit of {Amount}", accountId, amount);
                    return false;
                }

                _logger.LogWarning("DebitAccount returned {StatusCode} for {AccountId}", response.StatusCode, accountId);
                return false;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to debit account {AccountId}", accountId);
                return false;
            }
        }

        public async Task<List<PendingReconciliation>> GetPendingReconciliationsAsync()
        {
            try
            {
                using var request = new HttpRequestMessage(HttpMethod.Get,
                    $"{KoreChainEndpoint}/reconciliation/pending");
                AddLickHeaders(request, "pending");

                var response = await _httpClient.SendAsync(request);
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync();
                    return JsonSerializer.Deserialize<List<PendingReconciliation>>(content, CaseInsensitiveJson)
                        ?? new List<PendingReconciliation>();
                }

                _logger.LogWarning("GetPendingReconciliations returned {StatusCode}", response.StatusCode);
                return new List<PendingReconciliation>();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get pending reconciliations");
                return new List<PendingReconciliation>();
            }
        }

        public async Task<bool> ResolvePendingReconciliationAsync(string reconciliationId, ReconciliationStatus status)
        {
            try
            {
                var payload = JsonSerializer.Serialize(new
                {
                    reconciliationId,
                    status = status.ToString(),
                    resolvedAt = DateTime.UtcNow
                });

                using var request = new HttpRequestMessage(HttpMethod.Post,
                    $"{KoreChainEndpoint}/reconciliation/resolve");
                request.Content = new StringContent(payload, Encoding.UTF8, "application/json");
                AddLickHeaders(request, payload);

                var response = await _httpClient.SendAsync(request);

                if (response.IsSuccessStatusCode)
                {
                    await _auditTrail.LogAsync("PendingReconciliationResolved", new
                    {
                        reconciliationId,
                        status
                    });
                    return true;
                }

                _logger.LogWarning("ResolvePendingReconciliation returned {StatusCode} for {ReconciliationId}",
                    response.StatusCode, reconciliationId);
                return false;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to resolve pending reconciliation {ReconciliationId}", reconciliationId);
                return false;
            }
        }
    }

    public class UtxoReconciliationRequest
    {
        public string BitcoinTxId { get; set; } = string.Empty;
        public int OutputIndex { get; set; }
        public string TargetAccountId { get; set; } = string.Empty;
        public double Amount { get; set; }
        public int Confirmations { get; set; }
        public string Uetr { get; set; } = string.Empty;
    }

    public class UtxoReconciliationResult
    {
        public string ReconciliationId { get; set; } = string.Empty;
        public ReconciliationStatus Status { get; set; }
        public bool Success { get; set; }
        public string Message { get; set; } = string.Empty;
        public UtxoState UtxoState { get; set; }
        public AccountState AccountState { get; set; }
        public double ProcessingTimeMs { get; set; }
    }

    public class UtxoState
    {
        public string TxId { get; set; } = string.Empty;
        public int OutputIndex { get; set; }
        public double Amount { get; set; }
        public bool IsSpent { get; set; }
        public string SpendingTxId { get; set; } = string.Empty;
        public int Confirmations { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? SpentAt { get; set; }
        public DateTime LastUpdated { get; set; }
    }

    public class AccountState
    {
        public string AccountId { get; set; } = string.Empty;
        public double Balance { get; set; }
        public double PendingCredits { get; set; }
        public double PendingDebits { get; set; }
        public DateTime LastUpdated { get; set; }
        public List<AccountTransaction> TransactionHistory { get; set; } = new();
    }

    public class AccountTransaction
    {
        public string TransactionId { get; set; } = string.Empty;
        public string Type { get; set; } = string.Empty; // CREDIT or DEBIT
        public double Amount { get; set; }
        public string Reference { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public double BalanceAfter { get; set; }
    }

    public class PendingReconciliation
    {
        public string ReconciliationId { get; set; } = string.Empty;
        public string BitcoinTxId { get; set; } = string.Empty;
        public int OutputIndex { get; set; }
        public string TargetAccountId { get; set; } = string.Empty;
        public double Amount { get; set; }
        public int CurrentConfirmations { get; set; }
        public int RequiredConfirmations { get; set; }
        public ReconciliationStatus Status { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? ResolvedAt { get; set; }
        public string Uetr { get; set; } = string.Empty;
    }

    public enum ReconciliationStatus
    {
        PendingConfirmations,
        Completed,
        Failed,
        Cancelled
    }
}
