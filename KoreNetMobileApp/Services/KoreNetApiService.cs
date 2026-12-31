using System.Text.Json;
using KoreNetMobileApp.Configuration;
using KoreNetMobileApp.Models;
using KoreNetMobileApp.Services.Api;

namespace KoreNetMobileApp.Services;

/// <summary>
/// Typed KoreNet API surface for the app. All calls flow through
/// <see cref="KoreNetApiClient"/> so auth, correlation, idempotency, LICK
/// signing, retry and error classification are uniform. Principal-scoped
/// surfaces (profile, organisations, device enrolment, push registration,
/// remote config) live on the identity host — those calls pass absolute
/// IdentityBaseUrl paths, which ResolveUrl forwards through the same
/// pipeline unchanged.
/// </summary>
public class KoreNetApiService : IKoreNetApiService
{
    private readonly KoreNetApiClient _client;
    private readonly string _identityBase;
    private readonly Uri _apiBase;

    public KoreNetApiService(KoreNetApiClient client, MobileEnvironmentConfig config)
    {
        _client = client;
        _apiBase = new Uri(config.ApiBaseUrl.TrimEnd('/') + "/");
        _identityBase = config.IdentityBaseUrl.TrimEnd('/');
    }

    /// <summary>Verified route (GET /api/v1/auth/me on the identity host —
    /// the caller's own principal record).</summary>
    public Task<ApiResult<UserProfile>> GetUserProfileAsync(CancellationToken cancellationToken = default) =>
        _client.GetAsync<UserProfile>($"{_identityBase}/auth/me", cancellationToken);

    /// <summary>Verified route on the identity host — org scope derived from
    /// the caller's principal record (tenant + allowed_entities).</summary>
    public Task<ApiResult<List<OrganisationContext>>> GetOrganisationsAsync(CancellationToken cancellationToken = default) =>
        _client.GetAsync<List<OrganisationContext>>($"{_identityBase}/organisations", cancellationToken);

    /// <summary>Verified route — proxies the KoreNetTools banking/accounts surface.</summary>
    public Task<ApiResult<List<KoreAccount>>> GetAccountsAsync(CancellationToken cancellationToken = default) =>
        GetListAsync<KoreAccount>("korenet/banking/accounts", "accounts", "items", cancellationToken);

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
        // No verified upstream surface — sa-topology/ledger-entries is a
        // different (SA-topology) domain. Wired call fails closed NotFound.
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

    /// <summary>Verified route POST /beneficiaries — field names mapped to the
    /// upstream create_beneficiary contract (beneficiaries/create is absent).</summary>
    public Task<ApiResult<Beneficiary>> CreateBeneficiaryAsync(Beneficiary beneficiary, string idempotencyScope,
        CancellationToken cancellationToken = default) =>
        _client.PostAsync<Beneficiary>("beneficiaries", new
        {
            name = beneficiary.DisplayName,
            account_number = beneficiary.AccountIdentifier ?? string.Empty,
            bic = beneficiary.BankIdentifier ?? string.Empty,
            bank_name = string.Empty,
        }, idempotencyScope, requireLick: true, cancellationToken);

    // ApprovalController filters by authenticated aliases, maker and prior votes.
    // Never substitute the global queue when the scoped inbox is unavailable.
    public async Task<ApiResult<List<ApprovalItem>>> GetPendingApprovalsAsync(CancellationToken cancellationToken = default)
    {
        var inbox = await _client.GetAsync<MobileInbox>(
            new Uri(_apiBase, "/api/approval/pending").AbsoluteUri, cancellationToken);
        return inbox.Success
            ? MobileInbox.Read(inbox.Data)
            : ApiResult<List<ApprovalItem>>.Fail(inbox.Error!);
    }

    public async Task<ApiResult<ApprovalItem>> DecideApprovalAsync(string approvalId, bool approve, string? comment,
        string idempotencyScope, CancellationToken cancellationToken = default)
    {
        var route = MobileInbox.DecisionPath(approvalId, approve);
        if (route is null)
            return ApiResult<ApprovalItem>.Fail(new KoreNetError(ApiErrorKind.Validation,
                "Invalid approval id", "Refresh the approvals inbox before deciding."));

        var response = await _client.PostAsync<MobileVoteReceipt>(route, new { reason = comment },
            idempotencyScope, requireLick: true, cancellationToken);
        if (!response.Success) return ApiResult<ApprovalItem>.Fail(response.Error!);
        if (response.Data?.RequestId != approvalId || string.IsNullOrWhiteSpace(response.Data.Status))
            return ApiResult<ApprovalItem>.Fail(KoreNetError.Indeterminate("Unmatched vote receipt"));
        return ApiResult<ApprovalItem>.Ok(new ApprovalItem { Id = approvalId });
    }

    /// <summary>Verified route — settlement/confirmations/{kore_id}
    /// (confirmations/payments/* is absent upstream).</summary>
    public Task<ApiResult<PaymentConfirmation>> GetPaymentConfirmationAsync(string paymentId,
        CancellationToken cancellationToken = default) =>
        _client.GetAsync<PaymentConfirmation>($"settlement/confirmations/{Uri.EscapeDataString(paymentId)}", cancellationToken);

    /// <summary>Verified route — settlement/confirmations.</summary>
    public Task<ApiResult<List<PaymentConfirmation>>> GetConfirmationsListAsync(
        CancellationToken cancellationToken = default) =>
        GetListAsync<PaymentConfirmation>("settlement/confirmations", "confirmations", "items", cancellationToken);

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
    /// No verified upstream surface for chain data — authenticated probes
    /// 404 on chain/*. Wired calls fail closed with classified NotFound;
    /// the chain tracker dashboards are a different domain.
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
            if (!found && typeof(T) != typeof(Payment))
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

    /// <summary>Verified route on the identity host — remote capability map.</summary>
    public Task<ApiResult<MobileConfigResponse>> GetRemoteConfigAsync(CancellationToken cancellationToken = default) =>
        _client.GetAsync<MobileConfigResponse>($"{_identityBase}/mobile/config", cancellationToken);

    /// <summary>
    /// Device enrolment on the identity host — records the device and
    /// provisions the returned device-bound LICK key into platform secure
    /// storage (single choke point; no caller can forget to provision).
    /// Re-enrolling rotates the key.
    /// </summary>
    public async Task<ApiResult<DeviceEnrolmentResponse>> EnrollDeviceAsync(DeviceEnrolmentRequest request,
        string idempotencyScope, CancellationToken cancellationToken = default)
    {
        var result = await _client.PostAsync<DeviceEnrolmentResponse>(
            $"{_identityBase}/devices/enroll", request,
            idempotencyScope, requireLick: false, cancellationToken);
        if (result.Success && !string.IsNullOrEmpty(result.Data?.LickKey))
            await SecureLickKeyProvider.ProvisionAsync(result.Data!.LickKey!);
        return result;
    }

    public Task<ApiResult<DeviceEnrolmentResponse>> GetDeviceEnrolmentStatusAsync(
        CancellationToken cancellationToken = default) =>
        _client.GetAsync<DeviceEnrolmentResponse>($"{_identityBase}/devices/enroll/status", cancellationToken);

    public Task<ApiResult<List<KoreNotification>>> GetNotificationsAsync(CancellationToken cancellationToken = default) =>
        // Verified upstream route is notifications/history (exists; gated by
        // COMPLIANCE_READ) — bare notifications 404s post-auth.
        GetListAsync<KoreNotification>("notifications/history", "notifications", "items", cancellationToken);

    /// <summary>Verified route on the identity host — registration is stored
    /// state only; no delivery channel is provisioned.</summary>
    public Task<ApiResult<object>> RegisterPushTokenAsync(PushRegistration registration,
        string idempotencyScope, CancellationToken cancellationToken = default) =>
        _client.PostAsync<object>($"{_identityBase}/push/register", registration, idempotencyScope,
            requireLick: false, cancellationToken);

    /// <summary>
    /// Cross-module orchestration. State-changing: always idempotency-scoped
    /// and LICK-signed; the caller must surface Indeterminate outcomes honestly.
    /// No verified upstream surface exists — wired calls fail closed NotFound.
    /// </summary>
    public Task<ApiResult<WorkflowExecutionResult>> ExecuteWorkflowAsync(WorkflowExecutionRequest request,
        string idempotencyScope, CancellationToken cancellationToken = default) =>
        _client.PostAsync<WorkflowExecutionResult>("workflows/execute", request, idempotencyScope,
            requireLick: true, cancellationToken);

    // ---------- Network operations (read-only, routes verified against the
    // deployed swagger spec + korenet_infrastructure/api/app.py contracts) ----------

    /// <summary>GET /api/v1/topology/corridors → { corridors: [...], dashboard }.</summary>
    public Task<ApiResult<List<CorridorInfo>>> GetCorridorsAsync(CancellationToken cancellationToken = default) =>
        GetEnvelopeListAsync<CorridorInfo>("topology/corridors", "corridors", cancellationToken);

    /// <summary>GET /api/v1/pipeline/dashboard → orchestrator counters + step map.</summary>
    public Task<ApiResult<PipelineDashboardInfo>> GetPipelineDashboardAsync(CancellationToken cancellationToken = default) =>
        _client.GetAsync<PipelineDashboardInfo>("pipeline/dashboard", cancellationToken);

    /// <summary>GET /api/v1/pipeline/executions → { total, executions: [...] }.</summary>
    public Task<ApiResult<List<PipelineExecutionInfo>>> GetPipelineExecutionsAsync(CancellationToken cancellationToken = default) =>
        GetEnvelopeListAsync<PipelineExecutionInfo>("pipeline/executions", "executions", cancellationToken);

    /// <summary>GET /api/v1/fleet/dashboard → agent-fleet counters.</summary>
    public Task<ApiResult<FleetDashboardInfo>> GetFleetDashboardAsync(CancellationToken cancellationToken = default) =>
        _client.GetAsync<FleetDashboardInfo>("fleet/dashboard", cancellationToken);

    /// <summary>GET /api/v1/fleet/agents → { agents: [...], manifestHealth, ... }.</summary>
    public Task<ApiResult<List<FleetAgentInfo>>> GetFleetAgentsAsync(CancellationToken cancellationToken = default) =>
        GetEnvelopeListAsync<FleetAgentInfo>("fleet/agents", "agents", cancellationToken);

    /// <summary>GET /api/v1/fleet/campaigns → bare array of marketing campaigns.</summary>
    public Task<ApiResult<List<MarketingCampaignInfo>>> GetMarketingCampaignsAsync(CancellationToken cancellationToken = default) =>
        GetEnvelopeListAsync<MarketingCampaignInfo>("fleet/campaigns", "campaigns", cancellationToken);

    /// <summary>Fetch a JSON payload and deserialize the first recognisable array
    /// under the given envelope keys (or a bare array) — never fabricates items.</summary>
    private async Task<ApiResult<List<T>>> GetEnvelopeListAsync<T>(string path, string envelopeKey,
        CancellationToken cancellationToken)
    {
        var result = await _client.GetAsync<JsonElement>(path, cancellationToken);
        if (!result.Success) return ApiResult<List<T>>.Fail(result.Error!);

        var el = result.Data;
        JsonElement array = default;
        var found = el.ValueKind == JsonValueKind.Array;
        if (found) array = el;
        else if (el.ValueKind == JsonValueKind.Object)
        {
            foreach (var key in new[] { envelopeKey, "data", "items", "results" })
            {
                if (el.TryGetProperty(key, out var inner) && inner.ValueKind == JsonValueKind.Array)
                {
                    array = inner;
                    found = true;
                    break;
                }
            }
        }

        if (!found)
            return ApiResult<List<T>>.Fail(new KoreNetError(ApiErrorKind.Server,
                $"Endpoint {path} returned no recognisable array.",
                "Received an unexpected response from KoreNet services."));

        try
        {
            var items = array.Deserialize<List<T>>(new JsonSerializerOptions
            { PropertyNameCaseInsensitive = true }) ?? new List<T>();
            return ApiResult<List<T>>.Ok(items);
        }
        catch (JsonException ex)
        {
            return ApiResult<List<T>>.Fail(new KoreNetError(ApiErrorKind.Server,
                $"List endpoint {path} parse failure: {ex.Message}",
                "Received an unexpected response from KoreNet services."));
        }
    }
}
