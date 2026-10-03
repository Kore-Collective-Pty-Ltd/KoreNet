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

    public Task<ApiResult<List<Vault>>> GetVaultsAsync(CancellationToken cancellationToken = default) =>
        _client.GetAsync<List<Vault>>("vault/list", cancellationToken);

    public Task<ApiResult<Vault>> GetVaultByIdAsync(Guid vaultId, CancellationToken cancellationToken = default) =>
        _client.GetAsync<Vault>($"vault/{vaultId}", cancellationToken);

    public Task<ApiResult<Vault>> CreateVaultAsync(string name, string currency, string idempotencyScope,
        CancellationToken cancellationToken = default) =>
        _client.PostAsync<Vault>("vault/create", new { name, currency }, idempotencyScope,
            requireLick: true, cancellationToken);

    public Task<ApiResult<object>> FundVaultAsync(Guid vaultId, decimal amount, string currency,
        string idempotencyScope, CancellationToken cancellationToken = default) =>
        _client.PostAsync<object>($"vault/{vaultId}/fund", new { amount, currency }, idempotencyScope,
            requireLick: true, cancellationToken);

    public Task<ApiResult<List<LedgerEntry>>> GetLedgerEntriesAsync(LedgerKind? ledger = null,
        string? correlationId = null, string? uetr = null, CancellationToken cancellationToken = default)
    {
        var query = new List<string>();
        if (ledger is not null) query.Add($"ledger={ledger.Value}");
        if (!string.IsNullOrEmpty(correlationId)) query.Add($"correlationId={Uri.EscapeDataString(correlationId)}");
        if (!string.IsNullOrEmpty(uetr)) query.Add($"uetr={Uri.EscapeDataString(uetr)}");
        var suffix = query.Count > 0 ? "?" + string.Join("&", query) : string.Empty;
        return _client.GetAsync<List<LedgerEntry>>($"ledger/entries{suffix}", cancellationToken);
    }

    public Task<ApiResult<List<Payment>>> GetPaymentsAsync(CancellationToken cancellationToken = default) =>
        _client.GetAsync<List<Payment>>("payments/list", cancellationToken);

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
        return _client.PostAsync<Transfer>("transfer/create", instruction, idempotencyScope,
            requireLick: true, cancellationToken);
    }

    public Task<ApiResult<List<Beneficiary>>> GetBeneficiariesAsync(CancellationToken cancellationToken = default) =>
        _client.GetAsync<List<Beneficiary>>("beneficiaries", cancellationToken);

    public Task<ApiResult<Beneficiary>> CreateBeneficiaryAsync(Beneficiary beneficiary, string idempotencyScope,
        CancellationToken cancellationToken = default) =>
        _client.PostAsync<Beneficiary>("beneficiaries", beneficiary, idempotencyScope,
            requireLick: true, cancellationToken);

    public Task<ApiResult<List<ApprovalItem>>> GetPendingApprovalsAsync(CancellationToken cancellationToken = default) =>
        _client.GetAsync<List<ApprovalItem>>("approvals/pending", cancellationToken);

    public Task<ApiResult<ApprovalItem>> DecideApprovalAsync(string approvalId, bool approve, string? comment,
        string idempotencyScope, CancellationToken cancellationToken = default) =>
        _client.PostAsync<ApprovalItem>($"approvals/{approvalId}/decision",
            new { approve, comment }, idempotencyScope, requireLick: true, cancellationToken);

    public Task<ApiResult<PaymentConfirmation>> GetPaymentConfirmationAsync(string paymentId,
        CancellationToken cancellationToken = default) =>
        _client.GetAsync<PaymentConfirmation>($"confirmations/payments/{Uri.EscapeDataString(paymentId)}", cancellationToken);

    public Task<ApiResult<SettlementRecord>> GetSettlementStatusAsync(string instructionId,
        CancellationToken cancellationToken = default) =>
        _client.GetAsync<SettlementRecord>($"settlement/instructions/{Uri.EscapeDataString(instructionId)}", cancellationToken);

    public Task<ApiResult<List<ReconciliationRecord>>> GetReconciliationExceptionsAsync(
        CancellationToken cancellationToken = default) =>
        _client.GetAsync<List<ReconciliationRecord>>("reconciliation/exceptions", cancellationToken);

    public Task<ApiResult<List<BlockchainTransaction>>> GetBlockchainTransactionsAsync(string network,
        CancellationToken cancellationToken = default) =>
        _client.GetAsync<List<BlockchainTransaction>>(
            $"blockchain/transactions?network={Uri.EscapeDataString(network)}", cancellationToken);

    /// <summary>
    /// Broadcast request. Only a response containing a real transaction hash
    /// from the backend means "broadcast" — anything else is not broadcast.
    /// </summary>
    public Task<ApiResult<BlockchainTransaction>> SendBlockchainTransactionAsync(string network,
        string fromAddress, string toAddress, decimal amount, string idempotencyScope,
        CancellationToken cancellationToken = default) =>
        _client.PostAsync<BlockchainTransaction>("blockchain/send",
            new { network, fromAddress, toAddress, amount }, idempotencyScope,
            requireLick: true, cancellationToken);

    public Task<ApiResult<int>> GetConfirmationsAsync(string network, string transactionHash,
        CancellationToken cancellationToken = default) =>
        _client.GetAsync<int>($"blockchain/{Uri.EscapeDataString(network)}/confirmations/{Uri.EscapeDataString(transactionHash)}",
            cancellationToken);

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
        _client.GetAsync<List<DocumentDescriptor>>("documents", cancellationToken);

    /// <summary>Download a server-issued document (receipt/statement/evidence).</summary>
    public async Task<byte[]?> DownloadDocumentAsync(string documentUrl, CancellationToken cancellationToken = default)
    {
        var result = await _client.GetBytesAsync(documentUrl, cancellationToken);
        return result.Success ? result.Data : null;
    }
}
