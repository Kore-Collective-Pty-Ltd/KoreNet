using System.Text.Json;
using KoreNetMobileApp.Models;
using KoreNetMobileApp.Services.Api;

namespace KoreNetMobileApp.Services;

/// <summary>
/// Typed KoreNet API surface for the app. All calls flow through
/// <see cref="KoreNetApiClient"/> so auth, correlation, idempotency, LICK
/// signing, retry and error classification are uniform.
/// </summary>
public class KoreNetApiService : IKoreNetApiService
{
    private readonly KoreNetApiClient _client;

    public KoreNetApiService(KoreNetApiClient client)
    {
        _client = client;
    }

    public Task<ApiResult<UserProfile>> GetUserProfileAsync(CancellationToken cancellationToken = default) =>
        _client.GetAsync<UserProfile>("user/profile", cancellationToken);

    public Task<ApiResult<List<OrganisationContext>>> GetOrganisationsAsync(CancellationToken cancellationToken = default) =>
        _client.GetAsync<List<OrganisationContext>>("organisations", cancellationToken);

    public Task<ApiResult<List<KoreAccount>>> GetAccountsAsync(CancellationToken cancellationToken = default) =>
        _client.GetAsync<List<KoreAccount>>("accounts", cancellationToken);

    /// <summary>Verified route (200, paginated envelope).</summary>
    public Task<ApiResult<VaultListResponse>> GetVaultsAsync(CancellationToken cancellationToken = default) =>
        _client.GetAsync<VaultListResponse>("vaults", cancellationToken);

    public Task<ApiResult<Vault>> GetVaultByIdAsync(string vaultId, CancellationToken cancellationToken = default) =>
        _client.GetAsync<Vault>($"vaults/{Uri.EscapeDataString(vaultId)}", cancellationToken);

    public Task<ApiResult<Vault>> CreateVaultAsync(string name, string currency, string idempotencyScope,
        CancellationToken cancellationToken = default) =>
        _client.PostAsync<Vault>("vaults/create", new { name, currency }, idempotencyScope,
            requireLick: true, cancellationToken);

    public Task<ApiResult<object>> FundVaultAsync(string vaultId, decimal amount, string currency,
        string idempotencyScope, CancellationToken cancellationToken = default) =>
        _client.PostAsync<object>($"vaults/{Uri.EscapeDataString(vaultId)}/fund", new { amount, currency }, idempotencyScope,
            requireLick: true, cancellationToken);

    public Task<ApiResult<List<LedgerEntry>>> GetLedgerEntriesAsync(LedgerKind? ledger = null,
        string? correlationId = null, string? uetr = null, CancellationToken cancellationToken = default)
    {
        var query = new List<string>();
        if (ledger is not null) query.Add($"ledger={ledger.Value}");
        if (!string.IsNullOrEmpty(correlationId)) query.Add($"correlationId={Uri.EscapeDataString(correlationId)}");
        if (!string.IsNullOrEmpty(uetr)) query.Add($"uetr={Uri.EscapeDataString(uetr)}");
        var suffix = query.Count > 0 ? "?" + string.Join("&", query) : string.Empty;
        // Verified route family exists under `ledgerentries`/`ledger-entries`
        // (zero-trust gated); keep both filter params.
        return GetListAsync<LedgerEntry>($"ledgerentries{suffix}", "entries", "ledgerEntries", cancellationToken);
    }

    public Task<ApiResult<List<Payment>>> GetPaymentsAsync(CancellationToken cancellationToken = default) =>
        GetListAsync<Payment>("payments", "payments", "items", cancellationToken);

    public Task<ApiResult<Payment>> GetPaymentByIdAsync(Guid paymentId, CancellationToken cancellationToken = default) =>
        _client.GetAsync<Payment>($"payments/{paymentId}", cancellationToken);

    /// <summary>
    /// Payment creation. The caller supplies a stable idempotency scope derived
    /// from the composer session, so retries, double-taps and process restarts
    /// cannot create duplicate instructions. Client-set status/timestamps are
    /// stripped — the backend is authoritative for lifecycle.
    /// </summary>
    public Task<ApiResult<Payment>> CreatePaymentAsync(Payment payment, string idempotencyScope,
        CancellationToken cancellationToken = default)
    {
        var instruction = new
        {
            payment.KoreId,
            payment.FromVaultId,
            payment.ToAddress,
            payment.Amount,
            payment.Currency,
            payment.Type
        };
        return _client.PostAsync<Payment>("payments/create", instruction, idempotencyScope,
            requireLick: true, cancellationToken);
    }

    public Task<ApiResult<Transfer>> CreateTransferAsync(Transfer transfer, string idempotencyScope,
        CancellationToken cancellationToken = default)
    {
        var instruction = new
        {
            transfer.KoreId,
            transfer.FromVaultId,
            transfer.ToVaultId,
            transfer.ToAddress,
            transfer.Amount,
            transfer.Currency,
            transfer.Network
        };
        return _client.PostAsync<Transfer>("transfers/create", instruction, idempotencyScope,
            requireLick: true, cancellationToken);
    }

    public Task<ApiResult<List<Beneficiary>>> GetBeneficiariesAsync(CancellationToken cancellationToken = default) =>
        GetListAsync<Beneficiary>("beneficiaries", "beneficiaries", "items", cancellationToken);

    public Task<ApiResult<Beneficiary>> CreateBeneficiaryAsync(Beneficiary beneficiary, string idempotencyScope,
        CancellationToken cancellationToken = default) =>
        _client.PostAsync<Beneficiary>("beneficiaries/create", beneficiary, idempotencyScope,
            requireLick: true, cancellationToken);

    public Task<ApiResult<List<ApprovalItem>>> GetPendingApprovalsAsync(CancellationToken cancellationToken = default) =>
        GetListAsync<ApprovalItem>("approvals/pending", "approvals", "items", cancellationToken);

    public Task<ApiResult<ApprovalItem>> DecideApprovalAsync(string approvalId, bool approve, string? comment,
        string idempotencyScope, CancellationToken cancellationToken = default) =>
        _client.PostAsync<ApprovalItem>($"approvals/{approvalId}/decision",
            new { approve, comment }, idempotencyScope, requireLick: true, cancellationToken);

    public Task<ApiResult<PaymentConfirmation>> GetPaymentConfirmationAsync(string paymentId,
        CancellationToken cancellationToken = default) =>
        _client.GetAsync<PaymentConfirmation>($"confirmations/payments/{Uri.EscapeDataString(paymentId)}", cancellationToken);

    /// <summary>Verified route family (403 = exists, policy-gated).</summary>
    public Task<ApiResult<List<PaymentConfirmation>>> GetConfirmationsListAsync(
        CancellationToken cancellationToken = default) =>
        GetListAsync<PaymentConfirmation>("confirmations", "confirmations", "items", cancellationToken);

    public Task<ApiResult<SettlementRecord>> GetSettlementStatusAsync(string instructionId,
        CancellationToken cancellationToken = default) =>
        _client.GetAsync<SettlementRecord>($"settlement/instructions/{Uri.EscapeDataString(instructionId)}", cancellationToken);

    /// <summary>Verified route (200 anonymous). Never claim settlement is proven from this — it is KoreNet-side state.</summary>
    public Task<ApiResult<List<SettlementRecord>>> GetSettlementsAsync(
        CancellationToken cancellationToken = default) =>
        GetListAsync<SettlementRecord>("settlements", "settlements", "items", cancellationToken);

    public Task<ApiResult<SettlementRecord>> GetSettlementByIdAsync(string settlementId,
        CancellationToken cancellationToken = default) =>
        _client.GetAsync<SettlementRecord>($"settlements/{Uri.EscapeDataString(settlementId)}", cancellationToken);

    public Task<ApiResult<List<ReconciliationRecord>>> GetReconciliationExceptionsAsync(
        CancellationToken cancellationToken = default) =>
        // Verified upstream route is reconciliation/discrepancies (exists; gated
        // by COMPLIANCE_READ) — reconciliation/exceptions 404s post-auth.
        GetListAsync<ReconciliationRecord>("reconciliation/discrepancies", "discrepancies", "items", cancellationToken);

    /// <summary>
    /// Verified family: chain data lives under `chain/*` (401 = gated).
    /// `blockchain/*` returned 404 in the probe.
    /// </summary>
    public Task<ApiResult<List<BlockchainTransaction>>> GetBlockchainTransactionsAsync(string network,
        CancellationToken cancellationToken = default) =>
        GetListAsync<BlockchainTransaction>(
            $"chain/transactions?network={Uri.EscapeDataString(network)}", "transactions", "items", cancellationToken);

    public Task<ApiResult<BlockchainTransaction>> GetChainTransactionAsync(string transactionId,
        CancellationToken cancellationToken = default) =>
        _client.GetAsync<BlockchainTransaction>($"chain/transactions/{Uri.EscapeDataString(transactionId)}", cancellationToken);

    public Task<ApiResult<List<string>>> GetChainNetworksAsync(CancellationToken cancellationToken = default) =>
        GetListAsync<string>("chain/networks", "networks", "items", cancellationToken);

    /// <summary>
    /// Broadcast request. Only a response containing a real transaction hash
    /// from the backend means "broadcast" — anything else is not broadcast.
    /// </summary>
    public Task<ApiResult<BlockchainTransaction>> SendBlockchainTransactionAsync(string network,
        string fromAddress, string toAddress, decimal amount, string idempotencyScope,
        CancellationToken cancellationToken = default) =>
        _client.PostAsync<BlockchainTransaction>("chain/send",
            new { network, fromAddress, toAddress, amount }, idempotencyScope,
            requireLick: true, cancellationToken);

    public async Task<ApiResult<int>> GetConfirmationsAsync(string network, string transactionHash,
        CancellationToken cancellationToken = default)
    {
        var result = await _client.GetAsync<JsonElement>(
            $"chain/confirmations/{Uri.EscapeDataString(transactionHash)}?network={Uri.EscapeDataString(network)}",
            cancellationToken);
        if (!result.Success) return ApiResult<int>.Fail(result.Error!);
        var el = result.Data;
        if (el.ValueKind == JsonValueKind.Number && el.TryGetInt32(out var n))
            return ApiResult<int>.Ok(n);
        if (el.ValueKind == JsonValueKind.Object && el.TryGetProperty("confirmations", out var c) && c.TryGetInt32(out n))
            return ApiResult<int>.Ok(n);
        return ApiResult<int>.Fail(new KoreNetError(ApiErrorKind.Server,
            "Unparseable confirmations response", "Received an unexpected response from KoreNet services."));
    }

    public Task<ApiResult<object>> CreateEscrowAsync(Guid transactionId, decimal amount, string currency,
        string idempotencyScope, CancellationToken cancellationToken = default) =>
        _client.PostAsync<object>("escrow/create", new { transactionId, amount, currency },
            idempotencyScope, requireLick: true, cancellationToken);

    public Task<ApiResult<object>> ReleaseEscrowAsync(Guid escrowId, string idempotencyScope,
        CancellationToken cancellationToken = default) =>
        _client.PostAsync<object>($"escrow/{escrowId}/release", null,
            idempotencyScope, requireLick: true, cancellationToken);

    public Task<ApiResult<object>> RefundEscrowAsync(Guid escrowId, string idempotencyScope,
        CancellationToken cancellationToken = default) =>
        _client.PostAsync<object>($"escrow/{escrowId}/refund", null,
            idempotencyScope, requireLick: true, cancellationToken);

    public async Task<ApiResult<string>> GetEscrowStatusAsync(Guid escrowId, CancellationToken cancellationToken = default)
    {
        var result = await _client.GetAsync<object>($"escrow/{escrowId}/status", cancellationToken);
        return result.Success
            ? ApiResult<string>.Ok(result.Data?.ToString() ?? "Unknown")
            : ApiResult<string>.Fail(result.Error!);
    }

    public Task<ApiResult<object>> ApprovePaymentAsync(Guid paymentId, string idempotencyScope,
        CancellationToken cancellationToken = default) =>
        _client.PostAsync<object>($"payments/{paymentId}/approve", null,
            idempotencyScope, requireLick: true, cancellationToken);

    public Task<ApiResult<List<DocumentDescriptor>>> GetDocumentsAsync(CancellationToken cancellationToken = default) =>
        GetListAsync<DocumentDescriptor>("documents", "documents", "items", cancellationToken);

    /// <summary>
    /// Tolerant list fetch: the estate returns some lists bare and others in a
    /// paginated envelope. Accepts a bare array, a named envelope key, or the
    /// first array-valued property — never fabricates entries on mismatch.
    /// </summary>
    private async Task<ApiResult<List<T>>> GetListAsync<T>(string path,
        string envelopeKey1, string envelopeKey2, CancellationToken cancellationToken)
    {
        var result = await _client.GetAsync<System.Text.Json.JsonElement>(path, cancellationToken);
        if (!result.Success)
            return ApiResult<List<T>>.Fail(result.Error!);

        var el = result.Data;
        System.Text.Json.JsonElement array = default;
        var found = false;

        if (el.ValueKind == System.Text.Json.JsonValueKind.Array)
        {
            array = el;
            found = true;
        }
        else if (el.ValueKind == System.Text.Json.JsonValueKind.Object)
        {
            foreach (var key in new[] { envelopeKey1, envelopeKey2, "data", "results" })
            {
                if (el.TryGetProperty(key, out var inner)
                    && inner.ValueKind == System.Text.Json.JsonValueKind.Array)
                {
                    array = inner;
                    found = true;
                    break;
                }
            }
            if (!found)
            {
                foreach (var prop in el.EnumerateObject())
                {
                    if (prop.Value.ValueKind == System.Text.Json.JsonValueKind.Array)
                    {
                        array = prop.Value;
                        found = true;
                        break;
                    }
                }
            }
        }

        if (!found)
            return ApiResult<List<T>>.Fail(new KoreNetError(
                ApiErrorKind.Server,
                $"List endpoint {path} returned no recognisable array.",
                "Received an unexpected response from KoreNet services."));

        try
        {
            var items = array.Deserialize<List<T>>(new System.Text.Json.JsonSerializerOptions
            { PropertyNameCaseInsensitive = true }) ?? new List<T>();
            return ApiResult<List<T>>.Ok(items);
        }
        catch (System.Text.Json.JsonException ex)
        {
            return ApiResult<List<T>>.Fail(new KoreNetError(ApiErrorKind.Server,
                $"List endpoint {path} parse failure: {ex.Message}",
                "Received an unexpected response from KoreNet services."));
        }
    }

    /// <summary>Download a server-issued document (receipt/statement/evidence).</summary>
    public async Task<byte[]?> DownloadDocumentAsync(string documentUrl, CancellationToken cancellationToken = default)
    {
        var result = await _client.GetBytesAsync(documentUrl, cancellationToken);
        return result.Success ? result.Data : null;
    }

    // ---------- Mobile platform (routes verified auth-gated 2026-10-03) ----------

    public Task<ApiResult<MobileConfigResponse>> GetRemoteConfigAsync(CancellationToken cancellationToken = default) =>
        _client.GetAsync<MobileConfigResponse>("mobile/config", cancellationToken);

    /// <summary>
    /// Device enrolment — the path that provisions this device's LICK signing
    /// key. Until enrolment succeeds, LICK-protected mutations fail closed.
    /// </summary>
    public Task<ApiResult<DeviceEnrolmentResponse>> EnrollDeviceAsync(DeviceEnrolmentRequest request,
        string idempotencyScope, CancellationToken cancellationToken = default) =>
        _client.PostAsync<DeviceEnrolmentResponse>("devices/enroll", request, idempotencyScope,
            requireLick: false, cancellationToken);

    public Task<ApiResult<DeviceEnrolmentResponse>> GetDeviceEnrolmentStatusAsync(
        CancellationToken cancellationToken = default) =>
        _client.GetAsync<DeviceEnrolmentResponse>("devices/enroll/status", cancellationToken);

    public Task<ApiResult<List<KoreNotification>>> GetNotificationsAsync(CancellationToken cancellationToken = default) =>
        // Verified upstream route is notifications/history (exists; gated by
        // COMPLIANCE_READ) — bare notifications 404s post-auth.
        GetListAsync<KoreNotification>("notifications/history", "notifications", "items", cancellationToken);

    public Task<ApiResult<object>> RegisterPushTokenAsync(PushRegistration registration,
        string idempotencyScope, CancellationToken cancellationToken = default) =>
        _client.PostAsync<object>("push/register", registration, idempotencyScope,
            requireLick: false, cancellationToken);

    /// <summary>
    /// Cross-module orchestration. State-changing: always idempotency-scoped
    /// and LICK-signed; the caller must surface Indeterminate outcomes honestly.
    /// </summary>
    public Task<ApiResult<WorkflowExecutionResult>> ExecuteWorkflowAsync(WorkflowExecutionRequest request,
        string idempotencyScope, CancellationToken cancellationToken = default) =>
        _client.PostAsync<WorkflowExecutionResult>("workflows/execute", request, idempotencyScope,
            requireLick: true, cancellationToken);
}
