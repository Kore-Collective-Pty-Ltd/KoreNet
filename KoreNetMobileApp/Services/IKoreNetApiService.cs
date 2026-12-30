using KoreNetMobileApp.Models;
using KoreNetMobileApp.Services.Api;

namespace KoreNetMobileApp.Services;

public interface IKoreNetApiService
{
    // Identity & organisations
    Task<ApiResult<UserProfile>> GetUserProfileAsync(CancellationToken cancellationToken = default);
    Task<ApiResult<List<OrganisationContext>>> GetOrganisationsAsync(CancellationToken cancellationToken = default);

    // Accounts, vaults & ledger
    Task<ApiResult<List<KoreAccount>>> GetAccountsAsync(CancellationToken cancellationToken = default);
    Task<ApiResult<VaultListResponse>> GetVaultsAsync(CancellationToken cancellationToken = default);
    Task<ApiResult<Vault>> GetVaultByIdAsync(string vaultId, CancellationToken cancellationToken = default);
    Task<ApiResult<Vault>> CreateVaultAsync(string name, string currency, string idempotencyScope,
        CancellationToken cancellationToken = default);
    Task<ApiResult<object>> FundVaultAsync(string vaultId, decimal amount, string currency,
        string idempotencyScope, CancellationToken cancellationToken = default);
    Task<ApiResult<List<LedgerEntry>>> GetLedgerEntriesAsync(LedgerKind? ledger = null,
        string? correlationId = null, string? uetr = null, CancellationToken cancellationToken = default);

    // Payments & transfers
    Task<ApiResult<List<Payment>>> GetPaymentsAsync(CancellationToken cancellationToken = default);
    Task<ApiResult<Payment>> GetPaymentByIdAsync(Guid paymentId, CancellationToken cancellationToken = default);
    Task<ApiResult<Payment>> CreatePaymentAsync(Payment payment, string idempotencyScope,
        CancellationToken cancellationToken = default);
    Task<ApiResult<Transfer>> CreateTransferAsync(Transfer transfer, string idempotencyScope,
        CancellationToken cancellationToken = default);

    // Beneficiaries & approvals
    Task<ApiResult<List<Beneficiary>>> GetBeneficiariesAsync(CancellationToken cancellationToken = default);
    Task<ApiResult<Beneficiary>> CreateBeneficiaryAsync(Beneficiary beneficiary, string idempotencyScope,
        CancellationToken cancellationToken = default);
    Task<ApiResult<List<ApprovalItem>>> GetPendingApprovalsAsync(CancellationToken cancellationToken = default);
    Task<ApiResult<ApprovalItem>> DecideApprovalAsync(string approvalId, bool approve, string? comment,
        string idempotencyScope, CancellationToken cancellationToken = default);

    // Confirmation, settlement & reconciliation
    Task<ApiResult<PaymentConfirmation>> GetPaymentConfirmationAsync(string paymentId,
        CancellationToken cancellationToken = default);
    Task<ApiResult<List<PaymentConfirmation>>> GetConfirmationsListAsync(
        CancellationToken cancellationToken = default);
    Task<ApiResult<SettlementRecord>> GetSettlementStatusAsync(string instructionId,
        CancellationToken cancellationToken = default);
    /// <summary>Verified route (200 anonymous). Settlement records list.</summary>
    Task<ApiResult<List<SettlementRecord>>> GetSettlementsAsync(
        CancellationToken cancellationToken = default);
    Task<ApiResult<SettlementRecord>> GetSettlementByIdAsync(string settlementId,
        CancellationToken cancellationToken = default);
    Task<ApiResult<List<ReconciliationRecord>>> GetReconciliationExceptionsAsync(
        CancellationToken cancellationToken = default);

    // Blockchain — verified under `chain/*` (401 gated); `blockchain/*` is 404
    Task<ApiResult<List<BlockchainTransaction>>> GetBlockchainTransactionsAsync(string network,
        CancellationToken cancellationToken = default);
    Task<ApiResult<BlockchainTransaction>> GetChainTransactionAsync(string transactionId,
        CancellationToken cancellationToken = default);
    Task<ApiResult<List<string>>> GetChainNetworksAsync(CancellationToken cancellationToken = default);
    Task<ApiResult<BlockchainTransaction>> SendBlockchainTransactionAsync(string network,
        string fromAddress, string toAddress, decimal amount, string idempotencyScope,
        CancellationToken cancellationToken = default);
    Task<ApiResult<int>> GetConfirmationsAsync(string network, string transactionHash,
        CancellationToken cancellationToken = default);

    // Escrow
    Task<ApiResult<object>> CreateEscrowAsync(Guid transactionId, decimal amount, string currency,
        string idempotencyScope, CancellationToken cancellationToken = default);
    Task<ApiResult<object>> ReleaseEscrowAsync(Guid escrowId, string idempotencyScope,
        CancellationToken cancellationToken = default);
    Task<ApiResult<object>> RefundEscrowAsync(Guid escrowId, string idempotencyScope,
        CancellationToken cancellationToken = default);
    Task<ApiResult<string>> GetEscrowStatusAsync(Guid escrowId, CancellationToken cancellationToken = default);

    // Payment approval (payment-scoped decision endpoint)
    Task<ApiResult<object>> ApprovePaymentAsync(Guid paymentId, string idempotencyScope,
        CancellationToken cancellationToken = default);

    // Documents
    Task<ApiResult<List<DocumentDescriptor>>> GetDocumentsAsync(CancellationToken cancellationToken = default);
    Task<byte[]?> DownloadDocumentAsync(string documentUrl, CancellationToken cancellationToken = default);

    // Mobile platform — verified route names (all auth-gated: 401)
    Task<ApiResult<MobileConfigResponse>> GetRemoteConfigAsync(CancellationToken cancellationToken = default);
    Task<ApiResult<DeviceEnrolmentResponse>> EnrollDeviceAsync(DeviceEnrolmentRequest request,
        string idempotencyScope, CancellationToken cancellationToken = default);
    Task<ApiResult<DeviceEnrolmentResponse>> GetDeviceEnrolmentStatusAsync(
        CancellationToken cancellationToken = default);
    Task<ApiResult<List<KoreNotification>>> GetNotificationsAsync(CancellationToken cancellationToken = default);
    Task<ApiResult<object>> RegisterPushTokenAsync(PushRegistration registration,
        string idempotencyScope, CancellationToken cancellationToken = default);

    // Orchestration — POST /api/v1/workflows/execute (401 gated)
    Task<ApiResult<WorkflowExecutionResult>> ExecuteWorkflowAsync(WorkflowExecutionRequest request,
        string idempotencyScope, CancellationToken cancellationToken = default);

    // Network operations — corridors, pipelines, fleet missions, campaigns (read-only)
    Task<ApiResult<List<CorridorInfo>>> GetCorridorsAsync(CancellationToken cancellationToken = default);
    Task<ApiResult<PipelineDashboardInfo>> GetPipelineDashboardAsync(CancellationToken cancellationToken = default);
    Task<ApiResult<List<PipelineExecutionInfo>>> GetPipelineExecutionsAsync(CancellationToken cancellationToken = default);
    Task<ApiResult<FleetDashboardInfo>> GetFleetDashboardAsync(CancellationToken cancellationToken = default);
    Task<ApiResult<List<FleetAgentInfo>>> GetFleetAgentsAsync(CancellationToken cancellationToken = default);
    Task<ApiResult<List<MarketingCampaignInfo>>> GetMarketingCampaignsAsync(CancellationToken cancellationToken = default);
}
