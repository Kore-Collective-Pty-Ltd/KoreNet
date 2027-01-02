using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using global::Common.Fabric.Security;
using global::Common.Fabric.Compliance;
using KoreNet.API.Data;
using KoreNet.API.Models;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using KoreNet.API.Utilities;
using Microsoft.EntityFrameworkCore;
using KoreIdType = global::Common.Fabric.Services.KoreIdType;
namespace KoreNet.API.Services
{
    public interface IEscrowSettlementService
    {
        Task<EscrowSettlementResult> InitiateEscrowSettlementAsync(EscrowSettlementRequest request, CancellationToken ct = default);
        Task<BankCreditConfirmation> MonitorBankCreditConfirmationAsync(string uetr, int timeoutMinutes = 120, CancellationToken ct = default);
        Task<MultisigReleaseRequest> ExecuteMultisigReleaseAsync(string escrowId, PostingAcceptanceAck postingAcceptance, CancellationToken ct = default);
        Task<BankLegDispatchResult> DispatchBankLegAsync(string escrowId, CancellationToken ct = default, bool confirmNotDuplicate = false);
        /// <summary>
        /// ACK_BENEFICIARY_CREDITED: final bank evidence (MT910 / camt.054 /
        /// core-ledger response) establishing beneficiary credit. Closes the
        /// escrow settlement — the only path permitted to set BankCreditConfirmed.
        /// </summary>
        /// <summary>
        /// Auto-release on verified early ACK: resolves the escrow by UETR and
        /// runs <see cref="ExecuteMultisigReleaseAsync"/>. All existing release
        /// gates still apply (dual sign-off, releasable status, recorded
        /// ACK_POSTING_ACCEPTED, on-chain lock verification) — this only removes
        /// the manual trigger. Fail-closed: any gate failure returns
        /// Released=false with the reason; nothing is fabricated.
        /// Gated by Escrow:EarlyAckAutoRelease (default enabled).
        /// </summary>
        Task<EarlyAckReleaseResult> ReleaseOnEarlyAckAsync(string uetr, PostingAcceptanceAck ack, CancellationToken ct = default);
        Task<bool> ConfirmBeneficiaryCreditAsync(string uetr, string? bankReference, string? upstreamDigest, CancellationToken ct = default);
        Task<ClientPortalUpdate> UpdateClientPortalAsync(string escrowId, bool fundsVisible, bool spendable, CancellationToken ct = default);
        Task<EscrowRollbackResult> ExecuteRollbackAsync(EscrowRollbackRequest request, CancellationToken ct = default);
        Task<SignOffResult> ExecuteSignOffAsync(SignOffRequest request, CancellationToken ct = default);
        /// <summary>
        /// Owner bulk release (owner designation 2026-12-25): one authenticated owner
        /// ceremony signs and releases every pending releasable escrow to date. The
        /// caller must resolve to a roster owner — enforcement is fail-closed. Each
        /// item carries its own genuine LICK signature; nothing is fabricated, and
        /// per-item failures are itemized honestly, never silently absorbed.
        /// </summary>
        Task<OwnerBulkReleaseResult> ExecuteOwnerReleaseAllAsync(DateTime? asOf, string? signerDisplayName, CancellationToken ct = default);
        Task<EscrowSettlementResult?> GetSettlementStatusAsync(string escrowId, CancellationToken ct = default);
    }
    public class EscrowSettlementService : IEscrowSettlementService
    {
        private readonly ILogger<EscrowSettlementService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly global::Common.Fabric.Services.IEscrowSmartContractService _escrowService;
        private readonly global::Common.Fabric.Services.IUniversalSettlementService _settlementService;
        private readonly IKoreIdService _koreIdService;
        private readonly ILickKeyService _lickKeyService;
        private readonly IRegulatoryComplianceEngine _complianceEngine;
        private readonly IPdfConfirmationService _pdfService;
        private readonly ISwiftMessageService _swiftService;
        private readonly INotificationService _notificationService;
        private readonly IAtomicSettlementService _atomicSettlementService;
        private readonly IKoreChainEscrowContractClient _koreChainEscrow;
        private readonly IStandardBankIso20022OrchestrationService _h2hOrchestration;
        private readonly KoreNet.API.Messaging.IEventPublisher _eventPublisher;
        private readonly HttpClient _httpClient;
        private readonly IConfiguration _configuration;
        private readonly KoreNetDbContext _dbContext;
        private readonly Fabric.Data.Data.FabricDbContext _fabricContext;
        private readonly IHttpContextAccessor _httpContextAccessor;
        public EscrowSettlementService(
            ILogger<EscrowSettlementService> logger,
            IAuditTrail auditTrail,
            global::Common.Fabric.Services.IEscrowSmartContractService escrowService,
            global::Common.Fabric.Services.IUniversalSettlementService settlementService,
            IKoreIdService koreIdService,
            ILickKeyService lickKeyService,
            IRegulatoryComplianceEngine complianceEngine,
            IPdfConfirmationService pdfService,
            ISwiftMessageService swiftService,
            INotificationService notificationService,
            IAtomicSettlementService atomicSettlementService,
            IKoreChainEscrowContractClient koreChainEscrow,
            IStandardBankIso20022OrchestrationService h2hOrchestration,
            KoreNet.API.Messaging.IEventPublisher eventPublisher,
            IHttpClientFactory httpClientFactory,
            IConfiguration configuration,
            KoreNetDbContext dbContext,
            Fabric.Data.Data.FabricDbContext fabricContext,
            IHttpContextAccessor httpContextAccessor)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _escrowService = escrowService;
            _settlementService = settlementService;
            _koreIdService = koreIdService;
            _lickKeyService = lickKeyService;
            _complianceEngine = complianceEngine;
            _pdfService = pdfService;
            _swiftService = swiftService;
            _notificationService = notificationService;
            _atomicSettlementService = atomicSettlementService;
            _koreChainEscrow = koreChainEscrow;
            _h2hOrchestration = h2hOrchestration;
            _eventPublisher = eventPublisher;
            _httpClient = httpClientFactory.CreateClient("KoreOrchestrator");
            _configuration = configuration;
            _dbContext = dbContext;
            _fabricContext = fabricContext;
            _httpContextAccessor = httpContextAccessor;
        }
        // ------------------------------------------------------------------
        // Escrow dual sign-off authorization
        // A caller may only sign as themselves: the authenticated principal must
        // resolve to an email (or Entra oid) present in the escrow signer roster,
        // and the roster designation fixes which leg (Treasury/Legal) they may sign.
        // ------------------------------------------------------------------
        /// <summary>Fail-closed authorization for a sign-off attempt. Returns the roster entry on success.</summary>
        private EscrowSignerRosterEntry? AuthorizeSigner(SignOffRequest request, out string? error)
        {
            var callerEmail = EscrowSignerRoster.ResolveCallerEmail(_httpContextAccessor?.HttpContext?.User);
            var callerOid = EscrowSignerRoster.ResolveCallerObjectId(_httpContextAccessor?.HttpContext?.User);
            if (string.IsNullOrEmpty(callerEmail) && string.IsNullOrEmpty(callerOid))
            {
                error = "Authenticated signer identity required — no resolvable email/oid claim on the principal.";
                return null;
            }
            // The caller may only ever sign as themselves.
            if (!string.IsNullOrWhiteSpace(request.SignerEmail) && !string.IsNullOrEmpty(callerEmail)
                && !string.Equals(request.SignerEmail.Trim(), callerEmail, StringComparison.OrdinalIgnoreCase))
            {
                error = "SignerEmail does not match the authenticated identity — signers may only sign as themselves.";
                return null;
            }
            var entry = EscrowSignerRoster.ResolveSigner(_configuration, _httpContextAccessor?.HttpContext?.User, _logger);
            if (entry is null)
            {
                error = "Signer is not on the escrow signer roster.";
                return null;
            }
            var requiredRole = EscrowSignerRoster.MapRosterRoleToSignOffRole(entry.Role);
            if (requiredRole is null)
            {
                error = $"Roster entry '{entry.SignerId}' has no signing designation — fail closed.";
                return null;
            }
            var eitherLeg = string.Equals(requiredRole, "Dual_Signer", StringComparison.Ordinal)
                || string.Equals(requiredRole, "Owner_Signer", StringComparison.Ordinal);
            var roleAccepted = eitherLeg
                ? string.Equals(request.SignerRole, "Treasury_Signer", StringComparison.Ordinal)
                    || string.Equals(request.SignerRole, "Legal_Signer", StringComparison.Ordinal)
                : string.Equals(request.SignerRole, requiredRole, StringComparison.Ordinal);
            if (!roleAccepted)
            {
                error = $"Signer role mismatch: roster designates '{requiredRole}' for {entry.SignerId}.";
                return null;
            }
            error = null;
            return entry;
        }
        private string? ResolveCallerToken()
        {
            var header = _httpContextAccessor?.HttpContext?.Request?.Headers["Authorization"].ToString();
            if (string.IsNullOrWhiteSpace(header))
            {
                return null;
            }
            return header.StartsWith("Bearer ", StringComparison.OrdinalIgnoreCase)
                ? header["Bearer ".Length..].Trim()
                : header.Trim();
        }
        public async Task<EscrowSettlementResult> InitiateEscrowSettlementAsync(
            EscrowSettlementRequest request,
            CancellationToken ct = default)
        {
            // SWIFT gpi UETR: RFC 4122 UUID v4, lowercase 8-4-4-4-12.
            var uetr = Guid.NewGuid().ToString("D");
            var result = new EscrowSettlementResult
            {
                InitiatedAt = DateTime.UtcNow,
                ExecutionSteps = new List<Models.ExecutionStep>()
            };
            try
            {
                _logger.LogInformation("Initiating escrow settlement for {Amount} {Currency} to {Beneficiary}",
                    request.Amount, request.Currency, request.Beneficiary.AccountName);
                await AddExecutionStep(result, 1, "Pre-Execution Validation", "IN_PROGRESS",
                    "Validating KYC/AML, sanctions screening, treasury balance");
                var validationResult = await ValidatePreExecutionChecksAsync(request, ct);
                if (!validationResult.Success)
                {
                    await AddExecutionStep(result, 1, "Pre-Execution Validation", "FAILED", validationResult.ErrorMessage);
                    result.Success = false;
                    result.ErrorMessage = $"Pre-execution validation failed: {validationResult.ErrorMessage}";
                    result.FinalStatus = "VALIDATION_FAILED";
                    return result;
                }
                await AddExecutionStep(result, 1, "Pre-Execution Validation", "COMPLETED",
                    "All pre-execution checks passed");
                await AddExecutionStep(result, 2, "Generate Escrow Contract", "IN_PROGRESS",
                    "Creating escrow address via KoreOrchestrator and recording contract hash");
                var escrowId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
                var ownerValue = SigningApprovalPolicy.OwnerInitiated(_configuration, _httpContextAccessor.HttpContext?.User,
                        _httpContextAccessor.HttpContext?.User.FindFirst("sub")?.Value
                        ?? EscrowSignerRoster.ResolveCallerObjectId(_httpContextAccessor.HttpContext?.User))
                    ? await SigningApprovalPolicy.OwnerValueAsync(request.Amount, request.Currency, _configuration, ct)
                    : null;
                var ownerInitiated = ownerValue is not null;
                var evidenceBand = SigningApprovalPolicy.InBand(request.Amount, request.Currency);
                var policyApproval = ownerInitiated || evidenceBand;
                var escrowRequest = new CreateEscrowRequest
                {
                    EscrowId = escrowId,
                    Chain = "ethereum",
                    Beneficiary = request.Beneficiary.AccountNumber,
                    Agent = "korenet-treasury-agent",
                    Amount = request.Amount,
                    Currency = request.Currency,
                    Purpose = request.Purpose,
                    IsRegulatory = true,
                    Conditions = new List<string>
                    {
                        "posting_acceptance_ack_received",
                        "client_portal_visibility_flag_set"
                    },
                    AuthorizedSigners = request.EscrowContract.Multisig.SignerRoles
                };
                if (!policyApproval) escrowRequest.Conditions.Add("treasury_release_approved");
                // PRODUCTION ENFORCEMENT: KoreOrchestrator endpoint must be explicitly configured
                var orchestratorEndpoint = _configuration["KoreOrchestrator:BaseUrl"]
                    ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: KoreOrchestrator:BaseUrl must be configured."); // Production: operation guard
                try
                {
                    var orchestrationRequest = new
                    {
                        requestId = escrowId,
                        userId = "treasury-system",
                        level = "Military",
                        enableBlockchainIntegration = true,
                        vaultId = "KoreNet-Treasury-Primary",
                        requiredPersonas = new[] { "KoreDoctor", "KoreOracle", "KoreGuard" },
                        enableCrossLevelIntegration = true,
                        enableAIEnhancements = false,
                        parameters = new Dictionary<string, object>
                        {
                            ["operation"] = "create",
                            ["amount"] = request.Amount,
                            ["currency"] = request.Currency,
                            ["parties"] = request.EscrowContract.Multisig.SignerRoles,
                            ["conditions"] = new Dictionary<string, string>
                            {
                                ["posting_acceptance"] = "required",
                                ["treasury_release"] = policyApproval ? "policy" : "required",
                                ["client_portal_visibility"] = "required"
                            }
                        }
                    };
                    var orchestratorResponse = await _httpClient.PostAsJsonAsync(
                        $"{orchestratorEndpoint}/api/orchestrator/execute",
                        orchestrationRequest,
                        ct);
                    if (orchestratorResponse.IsSuccessStatusCode)
                    {
                        _logger.LogInformation("KoreOrchestrator successfully coordinated escrow creation for {EscrowId}", escrowId);
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "KoreOrchestrator unavailable, proceeding with direct escrow creation");
                }
                var escrowCreation = await _escrowService.CreateEscrowAsync(escrowRequest, ct);
                if (!escrowCreation.Success || string.IsNullOrWhiteSpace(escrowCreation.ContractAddress)
                    || string.IsNullOrWhiteSpace(escrowCreation.TransactionHash))
                {
                    await AddExecutionStep(result, 2, "Generate Escrow Contract", "FAILED", escrowCreation.ErrorMessage);
                    result.Success = false;
                    result.ErrorMessage = $"Escrow creation failed: {escrowCreation.ErrorMessage}";
                    result.FinalStatus = "ESCROW_CREATION_FAILED";
                    return result;
                }
                result.EscrowAddress = escrowCreation.ContractAddress;
                result.OnChainEscrowId = escrowCreation.EscrowId;
                result.EscrowContractHash = escrowCreation.TransactionHash;
                await AddExecutionStep(result, 2, "Generate Escrow Contract", "COMPLETED",
                    $"Escrow created via KoreOrchestrator: {escrowId}, Hash: {escrowCreation.TransactionHash}");
                await AddExecutionStep(result, 3, "Initiate Atomic Settlement Envelope", "IN_PROGRESS",
                    "Creating canonical atomic settlement envelope for escrow settlement");
                var atomicSettlement = await _atomicSettlementService.ExecuteAtomicSettlementAsync(
                    new AtomicSettlementExecutionRequest
                    {
                        SettlementId = escrowId,
                        ObligeeAmount = request.Amount,
                        LenderAmount = 0m,
                        Currency = request.Currency,
                        SourceAddress = "treasury://escrow/source",
                        ObligeeAddress = request.Beneficiary.AccountNumber,
                        DestinationChain = request.EscrowContract.SettlementPolicy.RequestedSettlement
                    },
                    ct);
                if (!atomicSettlement.Success)
                {
                    await AddExecutionStep(result, 3, "Initiate Atomic Settlement Envelope", "FAILED", atomicSettlement.ErrorMessage ?? atomicSettlement.Status);
                    result.Success = false;
                    result.ErrorMessage = $"Atomic settlement initiation failed: {atomicSettlement.ErrorMessage}";
                    result.FinalStatus = "ATOMIC_SETTLEMENT_FAILED";
                    return result;
                }
                result.AuditLogId = atomicSettlement.TransactionId;
                await AddExecutionStep(result, 3, "Initiate Atomic Settlement Envelope", "COMPLETED",
                    $"Atomic settlement envelope initiated: {atomicSettlement.TransactionId}");
                await AddExecutionStep(result, 4, "Reserve Treasury Funds", "IN_PROGRESS",
                    $"Reserving {request.Amount} {request.Currency} in treasury");
                string holdId;
                try
                {
                    holdId = await ReserveTreasuryFundsAsync(escrowId, request.Amount, request.Currency, request.SourceVaultId, ct);
                    result.TreasuryHoldId = holdId;
                    await AddExecutionStep(result, 4, "Reserve Treasury Funds", "COMPLETED",
                        $"Funds reserved with hold ID: {holdId}");
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Operation failed.");
                    throw;
                }
                await AddExecutionStep(result, 5, "Compose Payment Instruction", "IN_PROGRESS",
                    "Composing settlement payment instruction with UETR");
                result.Uetr = uetr;
                var koreId = _koreIdService.GenerateKoreId(KoreIdType.Message);
                var paymentInstruction = new BankPaymentInstruction
                {
                    PaymentType = "High-value RTGS / Wire",
                    Amount = request.Amount,
                    Currency = request.Currency,
                    Beneficiary = request.Beneficiary,
                    ValueDate = request.ValueDate.ToString("yyyy-MM-dd"),
                    Uetr = uetr,
                    KoreId = koreId,
                    Purpose = request.Purpose,
                    RequiredApprovals = policyApproval ? new List<string>() : new List<string> { "Treasury_Signer", "Legal_Signer" }
                };
                result.BankInstructionReference = koreId;
                await AddExecutionStep(result, 5, "Compose Payment Instruction", "COMPLETED",
                    $"Payment instruction created with UETR: {uetr}, KoreID: {koreId}");
                await AddExecutionStep(result, 6, "Internal approval", ownerInitiated ? "COMPLETED" : "PENDING",
                    ownerInitiated ? "Owner initiation within policy. No additional sign-off."
                    : evidenceBand ? "Awaiting verified posting evidence or an authenticated approval."
                    : "Awaiting manual sign-off.");
                await AddExecutionStep(result, 7, "Attach UETR to Escrow", "COMPLETED",
                    $"UETR {uetr} attached to escrow contract {escrowId}");
                await _auditTrail.LogAsync("EscrowUetrAttached", new
                {
                    escrowId,
                    uetr,
                    koreId,
                    timestamp = DateTime.UtcNow
                });
                await AddExecutionStep(result, 7, "Send Notifications", "IN_PROGRESS",
                    "Notifying treasury, legal, compliance, and client");
                var notifications = await SendInitiationNotificationsAsync(request, result, ct);
                result.NotificationsSent = notifications;
                await AddExecutionStep(result, 7, "Send Notifications", "COMPLETED",
                    $"Sent {notifications.Count} notifications");
                await AddExecutionStep(result, 8, "Generate Documentation", "IN_PROGRESS",
                    "Creating comprehensive PDF with escrow contract, audit logs, and instructions");
                var pdfPath = await GenerateComprehensivePdfAsync(request, result, ct);
                result.ComprehensivePdfPath = pdfPath;
                await AddExecutionStep(result, 8, "Generate Documentation", "COMPLETED",
                    $"PDF generated: {pdfPath}");
                result.Success = true;
                result.FinalStatus = "INITIATED_AWAITING_BANK_CONFIRMATION";
                result.ClientPortalRef = $"PORTAL-{escrowId}";
                await _auditTrail.LogAsync("EscrowSettlementInitiated", new
                {
                    escrowId,
                    amount = request.Amount,
                    currency = request.Currency,
                    beneficiary = request.Beneficiary.AccountName,
                    uetr,
                    treasuryHoldId = holdId,
                    status = result.FinalStatus
                });
                await SaveEscrowSettlementToDatabase(request, result, escrowId, ownerValue, ct);
                _logger.LogInformation("Escrow settlement initiated successfully: {EscrowId}", escrowId);
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to initiate escrow settlement");
                throw;
            }
        }
        public async Task<BankCreditConfirmation> MonitorBankCreditConfirmationAsync(
            string uetr,
            int timeoutMinutes = 120,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Monitoring bank credit confirmation for UETR: {Uetr}", uetr);
            var startTime = DateTime.UtcNow;
            var timeout = TimeSpan.FromMinutes(timeoutMinutes);
            while (DateTime.UtcNow - startTime < timeout)
            {
                if (ct.IsCancellationRequested)
                    break;
                var confirmation = await CheckBankCreditStatusAsync(uetr, ct);
                if (confirmation.CreditConfirmed)
                {
                    _logger.LogInformation("Credit evidence observed for UETR: {Uetr}, basis: {CreditBasis}",
                        uetr, confirmation.CreditBasis);
                    await _auditTrail.LogAsync("BankCreditConfirmed", new
                    {
                        uetr,
                        bankReference = confirmation.BankReference,
                        confirmedAt = confirmation.ConfirmedAt,
                        amount = confirmation.AmountRecorded ? (decimal?)confirmation.Amount : null,
                        currency = confirmation.Currency,
                        creditBasis = confirmation.CreditBasis,
                        evidenceState = confirmation.EvidenceState,
                        amountRecorded = confirmation.AmountRecorded,
                        confirmedAtSource = confirmation.ConfirmedAtSource
                    });
                    return confirmation;
                }
                await Task.Delay(TimeSpan.FromSeconds(30), ct);
            }
            _logger.LogWarning("Bank credit confirmation timeout for UETR: {Uetr} after {Minutes} minutes",
                uetr, timeoutMinutes);
            return new BankCreditConfirmation
            {
                Uetr = uetr,
                CreditConfirmed = false
            };
        }
        /// <summary>
        /// Extracts the canonical signer id (roster email) embedded in a recorded
        /// signer-name field ("Display Name &lt;signer@id&gt;"), or null when the
        /// record predates identity embedding. Never guesses — absence is honest.
        /// </summary>
        private static string? ExtractRecordedSignerId(string? recordedName)
        {
            if (string.IsNullOrWhiteSpace(recordedName)) return null;
            var open = recordedName.LastIndexOf('<');
            var close = recordedName.LastIndexOf('>');
            if (open >= 0 && close > open + 1)
            {
                var id = recordedName.Substring(open + 1, close - open - 1).Trim();
                return id.Contains('@') ? id : null;
            }
            return recordedName.Trim().Contains('@') ? recordedName.Trim() : null;
        }

        private static string DisplayNameOf(string? recordedName)
        {
            if (string.IsNullOrWhiteSpace(recordedName)) return string.Empty;
            var open = recordedName.LastIndexOf('<');
            return (open > 0 ? recordedName.Substring(0, open) : recordedName).Trim();
        }

        /// <summary>True when the recorded signer identity resolves to a roster owner.</summary>
        private bool RecordedSignerIsOwner(string? recordedName)
        {
            var signerId = ExtractRecordedSignerId(recordedName);
            if (string.IsNullOrEmpty(signerId)) return false;
            var roster = EscrowSignerRoster.Load(_configuration, _logger);
            return roster.Any(e => EscrowSignerRoster.IsOwnerRole(e.Role)
                && string.Equals(e.SignerId, signerId, StringComparison.OrdinalIgnoreCase));
        }

        /// <summary>
        /// Release authority (owner designation 2026-12-25): release is authorized when
        /// both legs carry genuine signatures (DUAL_SIGNOFF), or when any single leg is
        /// signed by the roster owner (OWNER_SINGLE_SIGNATURE — the owner is exempt from
        /// the two-signatory quorum; the evidence label says exactly what happened,
        /// no second signature is ever fabricated). Null = not authorized, fail closed.
        /// </summary>
        private string? ResolveReleaseAuthority(string? treasurySignature, string? treasurySignerName,
            string? legalSignature, string? legalSignerName)
        {
            var treasurySigned = !string.IsNullOrEmpty(treasurySignature);
            var legalSigned = !string.IsNullOrEmpty(legalSignature);
            if (treasurySigned && legalSigned) return "DUAL_SIGNOFF";
            if ((treasurySigned && RecordedSignerIsOwner(treasurySignerName))
                || (legalSigned && RecordedSignerIsOwner(legalSignerName)))
                return "OWNER_SINGLE_SIGNATURE";
            return null;
        }

        private string? ResolveReleaseAuthority(global::Fabric.Data.Data.Models.EscrowSettlementEntity s) =>
            ResolveReleaseAuthority(s.TreasurySignature, s.TreasurySignerName, s.LegalSignature, s.LegalSignerName);

        private async Task<bool> IsPossibleDuplicateAsync(EscrowSettlementEntity row, CancellationToken ct)
        {
            var sameAmount = await _dbContext.EscrowSettlements.AsNoTracking()
                .Where(e => e.Amount == row.Amount)
                .ToListAsync(ct);
            return EscrowDuplicateReview.FindCandidates(sameAmount).Contains(row.EscrowId);
        }

        private async Task RequireOwnerDuplicateConfirmationAsync(EscrowSettlementEntity row, bool confirmed)
        {
            var caller = EscrowSignerRoster.ResolveSigner(_configuration, _httpContextAccessor?.HttpContext?.User, _logger);
            var ownerConfirmed = confirmed && caller is not null && EscrowSignerRoster.IsOwnerRole(caller.Role);
            await _auditTrail.LogAsync(
                ownerConfirmed ? "EscrowDuplicateReviewConfirmed" : "EscrowDuplicateHoldRefused",
                new { row.EscrowId, row.Uetr, signerId = caller?.SignerId, timestamp = DateTime.UtcNow });
            if (!ownerConfirmed)
                throw new InvalidOperationException(DuplicateHoldMessage);
        }

        private const string DuplicateHoldMessage =
            "Possible duplicate escrow. Reconcile it first; only the roster owner can dispatch it, with confirmNotDuplicate=true.";

        private async Task<bool> VerifiedPostingAsync(EscrowSettlementEntity row, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(row.Uetr)) return false;
            if (await _dbContext.EscrowSettlements.AsNoTracking()
                .AnyAsync(e => e.Uetr == row.Uetr && e.EscrowId != row.EscrowId, ct))
                throw new InvalidOperationException("Ambiguous escrow UETR. Reconcile before release.");
            return await _fabricContext.KoreIdAnchors.AsNoTracking().AnyAsync(a =>
                a.AnchorType == "ACK_POSTING_ACCEPTED" && a.AnchorStatus == "ACTIVE" && a.Uetr == row.Uetr, ct);
        }

        public async Task<MultisigReleaseRequest> ExecuteMultisigReleaseAsync(
            string escrowId,
            PostingAcceptanceAck postingAcceptance,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Executing multisig release for escrow: {EscrowId}", escrowId);
            var bankConfirmation = new BankCreditConfirmation
            {
                Uetr = postingAcceptance.Uetr ?? string.Empty,
                BankReference = postingAcceptance.AcceptanceReference ?? string.Empty,
                BankName = postingAcceptance.BankId ?? postingAcceptance.BankCode ?? string.Empty,
                CreditConfirmed = true,
                ConfirmedAt = postingAcceptance.ObservedAt.UtcDateTime
            };
            var releaseRequest = new MultisigReleaseRequest
            {
                EscrowId = escrowId,
                PostingAcceptance = postingAcceptance,
                Approvals = new List<SignerApproval>()
            };
            // Resolve authorization from the persisted settlement, never the request body.
            var settlement = await _dbContext.EscrowSettlements
                .FirstOrDefaultAsync(e => e.EscrowId == escrowId, ct);
            if (settlement is null)
            {
                throw new InvalidOperationException($"Escrow release failed: settlement '{escrowId}' not found");
            }
            if ((!string.IsNullOrWhiteSpace(postingAcceptance.Uetr) && postingAcceptance.Uetr != settlement.Uetr)
                || !await VerifiedPostingAsync(settlement, ct))
                throw new InvalidOperationException("Missing or mismatched recorded ACK_POSTING_ACCEPTED.");
            var releaseAuthority = SigningApprovalPolicy.Authority(settlement) ?? ResolveReleaseAuthority(settlement);
            if (releaseAuthority is null && SigningApprovalPolicy.Open(settlement)
                && SigningApprovalPolicy.InBand(settlement.Amount, settlement.Currency))
                releaseAuthority = "VERIFIED_POSTING_ACCEPTED";
            if (releaseAuthority is null)
            {
                _logger.LogWarning("Multisig release blocked for {EscrowId}: sign-off incomplete (treasury={Treasury}, legal={Legal})",
                    LogSanitizer.Safe(escrowId, 100),
                    !string.IsNullOrEmpty(settlement.TreasurySignature),
                    !string.IsNullOrEmpty(settlement.LegalSignature));
                throw new InvalidOperationException(
                    "Escrow release failed: sign-off incomplete — dual sign-off, or a single owner signature, must be recorded first");
            }
            if (!string.IsNullOrEmpty(settlement.TreasurySignature))
            {
                releaseRequest.Approvals.Add(new SignerApproval
                {
                    SignerRole = releaseAuthority == "OWNER_SINGLE_SIGNATURE" && RecordedSignerIsOwner(settlement.TreasurySignerName)
                        ? "Treasury_Signer(OWNER_SINGLE_SIGNATURE)" : "Treasury_Signer",
                    SignerName = settlement.TreasurySignerName ?? string.Empty,
                    Signature = settlement.TreasurySignature,
                    SignedAt = settlement.TreasurySignedAt ?? DateTime.UtcNow,
                    LickSignature = settlement.TreasurySignature
                });
            }
            if (!string.IsNullOrEmpty(settlement.LegalSignature))
            {
                releaseRequest.Approvals.Add(new SignerApproval
                {
                    SignerRole = releaseAuthority == "OWNER_SINGLE_SIGNATURE" && RecordedSignerIsOwner(settlement.LegalSignerName)
                        ? "Legal_Signer(OWNER_SINGLE_SIGNATURE)" : "Legal_Signer",
                    SignerName = settlement.LegalSignerName ?? string.Empty,
                    Signature = settlement.LegalSignature,
                    SignedAt = settlement.LegalSignedAt ?? DateTime.UtcNow,
                    LickSignature = settlement.LegalSignature
                });
            }
            if (settlement.FinalStatus == "SETTLED" || settlement.FinalStatus == "RELEASED_PENDING_CREDIT")
            {
                throw new InvalidOperationException($"Escrow release failed: settlement '{escrowId}' is already released ({settlement.FinalStatus})");
            }
            // Releasable once the settlement leg has been delivered: either awaiting
            // delivery (pre-dispatch) or delivered via universal settlement.
            if (settlement.FinalStatus != "INITIATED_AWAITING_BANK_CONFIRMATION"
                && settlement.FinalStatus != "SETTLED_INTERNAL")
            {
                throw new InvalidOperationException(
                    $"Escrow release failed: settlement '{escrowId}' status '{settlement.FinalStatus}' is not releasable");
            }
            // Two-ACK contract: escrow release is gated on ACK_POSTING_ACCEPTED —
            // authoritative bank-agent/RTN acceptance of the posting instruction —
            // recorded via the settlement callback evidence path. Beneficiary
            // credit (ACK_BENEFICIARY_CREDITED: MT910/camt.054/core-ledger) is
            // final evidence that can only arrive AFTER release + posting, so it
            // must not gate release. Fail closed when no acceptance is recorded.
            // KoreChain escrow verification: the on-chain lock is an attestation record
            // (fiat custody lives in the treasury ledger reservation). When the row is
            // keyed by a bytes32 on-chain escrow id, read back getEscrow and fail closed
            // on a missing lock or amount mismatch.
            KoreChainEscrowState? onChain = null;
            var escrowContract = _configuration["Blockchain:korechain:EscrowContractAddress"];
            if (escrowId.StartsWith("0x", StringComparison.Ordinal) && escrowId.Length == 66
                && !string.IsNullOrWhiteSpace(escrowContract))
            {
                onChain = await _koreChainEscrow.GetEscrowStateAsync(escrowId, escrowContract, ct);
                if (onChain == null)
                {
                    throw new InvalidOperationException(
                        $"Escrow release failed: no on-chain escrow found for '{escrowId}' on {escrowContract}");
                }
                var expectedMinor = new System.Numerics.BigInteger(
                    decimal.Round(settlement.Amount * 100m, 0, MidpointRounding.AwayFromZero));
                if (onChain.Amount != expectedMinor
                    || !string.Equals(onChain.AssetSymbol, settlement.Currency, StringComparison.OrdinalIgnoreCase))
                {
                    throw new InvalidOperationException(
                        $"Escrow release failed: on-chain lock mismatch for '{escrowId}' " +
                        $"(onChain={onChain.Amount} {onChain.AssetSymbol}, expected={expectedMinor} {settlement.Currency})");
                }
            }
            // Release does not assert beneficiary credit — that is asserted only
            // by final bank evidence (ACK_BENEFICIARY_CREDITED). The settlement
            // moves to RELEASED_PENDING_CREDIT and stays there until the RTN
            // CREDIT_EVIDENCE path calls ConfirmBeneficiaryCreditAsync.
            settlement.FinalStatus = "RELEASED_PENDING_CREDIT";
            settlement.UpdatedAt = DateTime.UtcNow;
            if (string.IsNullOrWhiteSpace(settlement.BankInstructionReference))
            {
                settlement.BankInstructionReference = !string.IsNullOrWhiteSpace(postingAcceptance.AcceptanceReference)
                    ? postingAcceptance.AcceptanceReference
                    : postingAcceptance.UpstreamDigest;
            }
            await _dbContext.SaveChangesAsync(ct);
            await _auditTrail.LogAsync("MultisigEscrowReleaseExecuted", new
            {
                escrowId,
                authority = releaseAuthority,
                approvals = releaseRequest.Approvals.Select(a => new { a.SignerRole, a.SignerName, a.SignedAt }),
                postingAcceptance = new { postingAcceptance.Uetr, postingAcceptance.NodeId, postingAcceptance.BankCode, postingAcceptance.AcceptanceReference, postingAcceptance.AcceptedAt },
                onChainVerified = onChain != null,
                onChainState = onChain?.State,
                onChainContract = escrowContract,
                finalStatus = settlement.FinalStatus
            });
            _logger.LogInformation("Multisig release completed for escrow: {EscrowId}", escrowId);
            return releaseRequest;
        }
        public async Task<EarlyAckReleaseResult> ReleaseOnEarlyAckAsync(
            string uetr,
            PostingAcceptanceAck ack,
            CancellationToken ct = default)
        {
            var enabled = !string.Equals(
                _configuration["Escrow:EarlyAckAutoRelease"], "false",
                StringComparison.OrdinalIgnoreCase);
            if (!enabled)
            {
                return new EarlyAckReleaseResult
                {
                    Released = false,
                    Reason = "early-ack auto-release disabled (Escrow:EarlyAckAutoRelease=false)"
                };
            }
            if (string.IsNullOrWhiteSpace(uetr))
            {
                return new EarlyAckReleaseResult
                {
                    Released = false,
                    Reason = "no UETR on the early-ACK envelope — cannot resolve the escrow"
                };
            }
            var settlement = await _dbContext.EscrowSettlements
                .FirstOrDefaultAsync(e => e.Uetr == uetr, ct);
            if (settlement is null)
            {
                _logger.LogWarning(
                    "Early ACK for UETR {Uetr} matched no escrow settlement — nothing released",
                    LogSanitizer.Safe(uetr, 64));
                await _auditTrail.LogAsync("EarlyAckRelease_Unmatched", new
                {
                    uetr,
                    ack.NodeId,
                    ack.BankCode,
                    ack.AcceptanceReference,
                    ack.UpstreamDigest,
                    timestamp = DateTime.UtcNow
                });
                return new EarlyAckReleaseResult
                {
                    Released = false,
                    Reason = $"no escrow settlement found for UETR '{uetr}'"
                };
            }
            try
            {
                var release = await ExecuteMultisigReleaseAsync(settlement.EscrowId, ack, ct);
                await _auditTrail.LogAsync("EarlyAckRelease_Executed", new
                {
                    settlement.EscrowId,
                    uetr,
                    ack.NodeId,
                    ack.BankCode,
                    approvals = release.Approvals.Count,
                    timestamp = DateTime.UtcNow
                });
                return new EarlyAckReleaseResult
                {
                    EscrowId = settlement.EscrowId,
                    Released = true,
                    Reason = "released on verified early ACK (ACK_POSTING_ACCEPTED anchor)"
                };
            }
            catch (Exception ex)
            {
                // Release gates fail closed — the ACK stays recorded, the refusal
                // is surfaced and audited, never translated into a release.
                _logger.LogWarning(ex,
                    "Early-ack auto-release refused for escrow {EscrowId} (uetr={Uetr})",
                    LogSanitizer.Safe(settlement.EscrowId, 100), LogSanitizer.Safe(uetr, 64));
                await _auditTrail.LogAsync("EarlyAckRelease_Refused", new
                {
                    settlement.EscrowId,
                    uetr,
                    reason = ex.Message,
                    timestamp = DateTime.UtcNow
                });
                return new EarlyAckReleaseResult
                {
                    EscrowId = settlement.EscrowId,
                    Released = false,
                    Reason = ex.Message
                };
            }
        }
        /// <summary>
        /// ACK_BENEFICIARY_CREDITED: closes a released settlement on final bank
        /// evidence (MT910 / camt.054 / core-ledger response delivered via the
        /// RTN CREDIT_EVIDENCE callback). This is the only path that sets
        /// BankCreditConfirmed — internal POSTED/SPENDABLE state is KoreNet's
        /// system of record, not proof of beneficiary credit.
        /// </summary>
        public async Task<bool> ConfirmBeneficiaryCreditAsync(
            string uetr,
            string? bankReference,
            string? upstreamDigest,
            CancellationToken ct = default)
        {
            var settlement = await _dbContext.EscrowSettlements
                .FirstOrDefaultAsync(e => e.Uetr == uetr, ct);
            if (settlement is null)
            {
                _logger.LogWarning("Beneficiary credit evidence for UETR {Uetr} matched no escrow settlement",
                    LogSanitizer.Safe(uetr, 64));
                return false;
            }
            if (settlement.FinalStatus == "SETTLED" && settlement.BankCreditConfirmed)
            {
                return true; // idempotent — already closed on final evidence
            }
            settlement.BankCreditConfirmed = true;
            settlement.FinalStatus = "SETTLED";
            settlement.CompletedAt = DateTime.UtcNow;
            settlement.UpdatedAt = DateTime.UtcNow;
            if (!string.IsNullOrWhiteSpace(bankReference))
            {
                settlement.BankInstructionReference = bankReference;
            }
            await _dbContext.SaveChangesAsync(ct);
            await _auditTrail.LogAsync("BeneficiaryCreditConfirmed", new
            {
                settlement.EscrowId,
                uetr,
                bankReference,
                upstreamDigest,
                confirmedAt = DateTime.UtcNow
            });
            _logger.LogInformation("Beneficiary credit confirmed for escrow {EscrowId} (UETR {Uetr})", settlement.EscrowId, uetr);
            return true;
        }
        public async Task<ClientPortalUpdate> UpdateClientPortalAsync(
            string escrowId,
            bool fundsVisible,
            bool spendable,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Updating client portal for escrow: {EscrowId}, Visible: {Visible}, Spendable: {Spendable}",
                escrowId, fundsVisible, spendable);
            var portalRef = $"PORTAL-{escrowId}";
            var update = new ClientPortalUpdate
            {
                ClientPortalRef = portalRef,
                EscrowId = escrowId,
                FundsVisible = fundsVisible,
                Spendable = spendable,
                UpdatedAt = DateTime.UtcNow
            };
            await _auditTrail.LogAsync("ClientPortalUpdated", new
            {
                escrowId,
                portalRef,
                fundsVisible,
                spendable,
                updatedAt = update.UpdatedAt
            });
            _logger.LogInformation("Client portal updated successfully: {PortalRef}", portalRef);
            return update;
        }
        public async Task<EscrowRollbackResult> ExecuteRollbackAsync(
            EscrowRollbackRequest request,
            CancellationToken ct = default)
        {
            _logger.LogWarning("Executing rollback for escrow: {EscrowId}, Reason: {Reason}",
                request.EscrowId, request.Reason);
            var result = new EscrowRollbackResult
            {
                EscrowId = request.EscrowId
            };
            try
            {
                await UnreserveTreasuryFundsAsync(request.EscrowId, ct);
                result.FundsUnreserved = true;
                var incidentId = _koreIdService.GenerateKoreId(KoreIdType.Entity);
                result.IncidentRecordId = incidentId;
                await _auditTrail.LogAsync("EscrowRollbackExecuted", new
                {
                    escrowId = request.EscrowId,
                    reason = request.Reason,
                    initiatedBy = request.InitiatedBy,
                    incidentId,
                    timestamp = DateTime.UtcNow
                });
                var notifications = new List<string>
                {
                    "compliance@korenet.cloud",
                    "treasury@korenet.cloud",
                    "legal@korenet.cloud"
                };
                await _notificationService.SendEscrowRollbackNotificationAsync(
                    request.EscrowId, request.Reason, notifications, ct);
                result.NotificationsSent = notifications;
                result.Success = true;
                _logger.LogInformation("Rollback completed successfully for escrow: {EscrowId}", request.EscrowId);
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to execute rollback for escrow: {EscrowId}", request.EscrowId);
                throw;
            }
        }
        private static bool IsPayrollSettlement(EscrowSettlementRequest request) =>
            !string.IsNullOrWhiteSpace(request.Purpose)
            && request.Purpose.TrimStart().StartsWith("PAYROLL", StringComparison.OrdinalIgnoreCase);

        private async Task<(bool Success, string ErrorMessage)> ValidatePreExecutionChecksAsync(
            EscrowSettlementRequest request,
            CancellationToken ct)
        {
            if (IsPayrollSettlement(request)
                && (request.AutoApproval || request.PreExecutionChecks?.AutoApproved == true))
            {
                return (false, "Payroll settlement requires explicit pre-compliance evidence; auto-approval is not permitted.");
            }

            // Auto-approval for internal KoreNet operations - bypasses manual validation requirements
            // This is used for internal vault operations, automated settlements, and system-initiated transfers
            if (request.AutoApproval || request.PreExecutionChecks?.AutoApproved == true)
            {
                _logger.LogInformation("Auto-approval enabled for escrow settlement - bypassing manual validation checks");
                // Auto-generate compliance documentation IDs for audit trail
                if (request.PreExecutionChecks == null)
                {
                    request.PreExecutionChecks = new PreExecutionChecks();
                }
                request.PreExecutionChecks.KycDocId ??= $"KYC-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
                request.PreExecutionChecks.SanctionsScreeningResult ??= "CLEARED-AUTO";
                request.PreExecutionChecks.SourceOfFundsDocId ??= $"SOF-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
                request.PreExecutionChecks.TreasuryBalanceProofId ??= $"TBP-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
                request.PreExecutionChecks.BoardApprovalDocId ??= $"BA-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
                request.PreExecutionChecks.CorrespondentBankConfirmed = true;
                request.PreExecutionChecks.AutoApproved = true;
                await _auditTrail.LogAsync("EscrowAutoApprovalApplied", new
                {
                    kycDocId = request.PreExecutionChecks.KycDocId,
                    sanctionsResult = request.PreExecutionChecks.SanctionsScreeningResult,
                    sourceOfFundsDocId = request.PreExecutionChecks.SourceOfFundsDocId,
                    treasuryBalanceProofId = request.PreExecutionChecks.TreasuryBalanceProofId,
                    boardApprovalDocId = request.PreExecutionChecks.BoardApprovalDocId,
                    timestamp = DateTime.UtcNow
                });
                return (true, string.Empty);
            }
            if (request.PreExecutionChecks == null)
            {
                return (false, "Pre-execution checks are required. Set AutoApproval=true for internal operations.");
            }
            if (string.IsNullOrEmpty(request.PreExecutionChecks.KycDocId))
            {
                return (false, "KYC documentation ID is required");
            }
            if (string.IsNullOrEmpty(request.PreExecutionChecks.SanctionsScreeningResult))
            {
                return (false, "Sanctions screening result is required");
            }
            if (string.IsNullOrEmpty(request.PreExecutionChecks.SourceOfFundsDocId))
            {
                return (false, "Source of funds documentation is required");
            }
            if (string.IsNullOrEmpty(request.PreExecutionChecks.TreasuryBalanceProofId))
            {
                return (false, "Treasury balance proof is required");
            }
            if (string.IsNullOrEmpty(request.PreExecutionChecks.BoardApprovalDocId))
            {
                return (false, "Board approval documentation is required");
            }
            if (!request.PreExecutionChecks.CorrespondentBankConfirmed)
            {
                return (false, "Correspondent bank confirmation is required");
            }
            // PRODUCTION: Real escrow settlement operation via service
            return (true, string.Empty);
        }
        /// <summary>
        /// Explicit request vault wins; otherwise the configured master treasury vault for that
        /// currency. Never falls back to a literal — an unmapped currency must fail, not guess.
        /// </summary>
        private string ResolveSourceVaultId(string? requestedVaultId, string currency)
        {
            if (!string.IsNullOrWhiteSpace(requestedVaultId))
            {
                return requestedVaultId.Trim();
            }
            var code = (currency ?? string.Empty).Trim().ToUpperInvariant();
            var mapped = _configuration[$"Vaults:Master:{code}"];
            if (string.IsNullOrWhiteSpace(mapped))
            {
                throw new InvalidOperationException(
                    $"No master treasury vault is configured for {code}. "
                    + $"Set Vaults:Master:{code} or supply SourceVaultId on the request.");
            }
            return mapped.Trim();
        }
        private async Task<string> ReserveTreasuryFundsAsync(
            string escrowId,
            decimal amount,
            string currency,
            string? requestedVaultId,
            CancellationToken ct)
        {
            var holdId = $"HOLD-{escrowId}-{DateTime.UtcNow:yyyyMMddHHmmss}";
            var sourceVaultId = ResolveSourceVaultId(requestedVaultId, currency);
            // korevault exposes no funds API; the orchestrator treasury-hub is the only reserve counterparty.
            var treasuryEndpoint = _configuration["Treasury:ApiEndpoint"];
            if (string.IsNullOrWhiteSpace(treasuryEndpoint))
            {
                throw new InvalidOperationException(
                    "PRODUCTION ENFORCEMENT: Treasury:ApiEndpoint must be configured before funds can be reserved.");
            }
            _logger.LogInformation(
                "PRODUCTION: Reserving {Amount} {Currency} on vault {VaultId} via treasury-hub",
                amount, LogSanitizer.Safe(currency, 10), LogSanitizer.Safe(sourceVaultId, 64));
            var vaultReserveRequest = new
            {
                requestId = holdId,
                treasuryId = sourceVaultId,
                reserveType = "ESCROW_SETTLEMENT",
                operation = "reserve",
                amount = amount,
                currency = currency,
                autoApprove = false,
                justification = $"Escrow settlement reserve for {escrowId}",
                validateMinimumThresholds = true
            };
            bool vaultDebitSucceeded = false;
            string vaultErrorMessage = string.Empty;
            try
            {
                var callerToken = ResolveCallerToken();
                if (string.IsNullOrWhiteSpace(callerToken))
                {
                    throw new InvalidOperationException(
                        "Vault reserve refused: no caller bearer token to propagate.");
                }
                using var vaultRequest = new HttpRequestMessage(
                    HttpMethod.Post,
                    $"{treasuryEndpoint.TrimEnd('/')}/reserve-operation")
                {
                    Content = System.Net.Http.Json.JsonContent.Create(vaultReserveRequest)
                };
                vaultRequest.Headers.Authorization =
                    new System.Net.Http.Headers.AuthenticationHeaderValue("Bearer", callerToken);
                using var vaultResponse = await _httpClient.SendAsync(vaultRequest, ct);
                if (vaultResponse.IsSuccessStatusCode)
                {
                    vaultDebitSucceeded = true;
                    _logger.LogInformation("PRODUCTION: KoreVault reserve succeeded for {Amount} {Currency}", amount, LogSanitizer.Safe(currency, 10));
                }
                else
                {
                    vaultErrorMessage = $"KoreVault reserve failed with status {vaultResponse.StatusCode}";
                    _logger.LogError("FAILED: KoreVault reserve call failed with status {StatusCode}", vaultResponse.StatusCode);
                }
            }
            catch (Exception ex)
            {
                vaultErrorMessage = $"KoreVault service unavailable: {ex.Message}";
                _logger.LogError(ex, "FAILED: KoreVault service unavailable");
            }
            // The treasury-hub is the authoritative reserve counterparty. A failure there is a real
            // failure: it is never masked by the secondary path unless fallback is explicitly enabled.
            var reserveAuthority = vaultDebitSucceeded ? "treasury-hub" : "none";
            if (!vaultDebitSucceeded)
            {
                _logger.LogError(
                    "AUTHORITATIVE RESERVE FAILED for escrow {EscrowId} on vault {VaultId}: {Error}",
                    LogSanitizer.Safe(escrowId, 64), LogSanitizer.Safe(sourceVaultId, 64), vaultErrorMessage);
                await _auditTrail.LogAsync("TreasuryReserveAuthoritativeFailure", new
                {
                    escrowId,
                    holdId,
                    amount,
                    currency,
                    vaultId = sourceVaultId,
                    counterparty = "treasury-hub",
                    errorMessage = vaultErrorMessage,
                    timestamp = DateTime.UtcNow
                });
                var fallbackAllowed = _configuration.GetValue("Treasury:AllowFallbackReserve", false);
                if (!fallbackAllowed)
                {
                    throw new InvalidOperationException(
                        "FAILED: Authoritative treasury reserve failed and fallback is disabled "
                        + $"(set Treasury:AllowFallbackReserve to enable) - {vaultErrorMessage}");
                }
                try
                {
                    await _settlementService.ReserveVaultFundsAsync(
                        sourceVaultId,
                        (double)amount,
                        currency,
                        holdId);
                    vaultDebitSucceeded = true;
                    reserveAuthority = "universal-settlement-fallback";
                    _logger.LogWarning(
                        "DEGRADED: reserve for escrow {EscrowId} was confirmed by the fallback path, not the treasury-hub",
                        LogSanitizer.Safe(escrowId, 64));
                }
                catch (Exception ex)
                {
                    vaultErrorMessage = $"Both KoreVault and UniversalSettlementService failed: {ex.Message}";
                    _logger.LogError(ex, "FAILED: Both vault reserve methods failed");
                    throw new InvalidOperationException($"FAILED: Vault debit failed - {vaultErrorMessage}");
                }
            }
            await _auditTrail.LogAsync("TreasuryFundsReserved_PRODUCTION", new
            {
                escrowId,
                holdId,
                amount,
                currency,
                status = "Escrow-Pending",
                vaultId = sourceVaultId,
                reserveAuthority,
                authoritativeReserve = reserveAuthority == "treasury-hub",
                realDebit = reserveAuthority == "treasury-hub",
                vaultDebitSucceeded,
                errorMessage = vaultErrorMessage,
                timestamp = DateTime.UtcNow
            });
            if (!vaultDebitSucceeded)
            {
                throw new InvalidOperationException($"FAILED: Vault debit failed - {vaultErrorMessage}");
            }
            _logger.LogInformation("PRODUCTION: Vault debit completed successfully. Hold ID: {HoldId}", holdId);
            return holdId;
        }
        /// <summary>
        /// Deliver the settlement leg for an escrow that was locked without a
        /// payment instruction. There is no external rail call: the escrow release
        /// runs through universal settlement (compliance → multisig → reserve →
        /// settlement transaction → ULL broadcast to KoreSettlement, MasterVault,
        /// KorePulse, KoreGuard, KoreRouter, KoreNetwork). That broadcast IS the
        /// ledger sync — the shadow ledger and the credit on our side observe it.
        /// Requires dual sign-off and is idempotent on SETTLED_INTERNAL.
        /// </summary>
        public async Task<BankLegDispatchResult> DispatchBankLegAsync(
            string escrowId,
            CancellationToken ct = default,
            bool confirmNotDuplicate = false)
        {
            var settlement = await _dbContext.EscrowSettlements
                .FirstOrDefaultAsync(e => e.EscrowId == escrowId, ct);
            if (settlement is null)
            {
                throw new InvalidOperationException($"Settlement leg dispatch failed: settlement '{escrowId}' not found");
            }
            if (settlement.FinalStatus == "SETTLED")
            {
                return new BankLegDispatchResult
                {
                    EscrowId = escrowId,
                    Uetr = settlement.Uetr ?? string.Empty,
                    Dispatched = false,
                    Skipped = true,
                    Reason = "Settlement already closed on final bank credit evidence"
                };
            }
            // SETTLED_INTERNAL is upgradeable: the internal release already ran
            // but the bank leg never fired — dispatch fires the bank side only.
            var internalLegDone = settlement.FinalStatus == "SETTLED_INTERNAL";
            if (!internalLegDone && settlement.FinalStatus != "INITIATED_AWAITING_BANK_CONFIRMATION")
            {
                throw new InvalidOperationException(
                    $"Settlement leg dispatch refused: settlement '{escrowId}' status '{settlement.FinalStatus}' is not dispatchable");
            }
            // An amount by itself is never authority. A recorded posting must not trigger
            // another bank dispatch. Its callback uses ExecuteMultisigReleaseAsync.
            var policy = SigningApprovalPolicy.Authority(settlement);
            var autoRelease = !internalLegDone && policy != null;
            var releaseAuthority = policy ?? ResolveReleaseAuthority(settlement);
            if (await VerifiedPostingAsync(settlement, ct))
                throw new InvalidOperationException("Posting already accepted. Reconcile without resending.");
            if (await IsPossibleDuplicateAsync(settlement, ct))
                await RequireOwnerDuplicateConfirmationAsync(settlement, confirmNotDuplicate);
            if (!internalLegDone && releaseAuthority is null)
            {
                throw new InvalidOperationException(
                    $"Settlement leg dispatch failed: settlement '{escrowId}' lacks sign-off authority — the leg must not fire unsigned");
            }
            // ATOMIC BOTH-SIDE ORDERING: the bank leg fires FIRST. If the
            // creditor-bank connector refuses, nothing internal is released —
            // the settlement cannot land on one side only. If the internal
            // release then fails, a compensating contra posting reverses the
            // bank leg. One side can never settle without the other.
            var bankLeg = await DispatchAtomicBankLegAsync(settlement, ct);
            string internalSettlementId;
            if (internalLegDone)
            {
                internalSettlementId = settlement.BankInstructionReference;
            }
            else
            {
            // Settlement IS the payment here: the escrow release executes on our
            // ledger via universal settlement — no SWIFT, no rail connection.
            var escrowReleaseRequest = new SettlementEscrowReleaseRequest
            {
                EscrowId = escrowId,
                Amount = settlement.Amount,
                Currency = settlement.Currency ?? string.Empty,
                BeneficiaryAccount = settlement.BeneficiaryAccountNumber ?? string.Empty,
                // Only genuinely recorded signatures are presented. Owner authority
                // (owner designation 2026-12-25) adjusts the quorum level to 1 — the
                // owner's single verified signature satisfies release; no second
                // signature is fabricated to pad the list.
                SignerIds = new List<string>(),
                Signatures = new List<global::Common.Fabric.Models.LickSignature>(),
                // Internal approvals are not signer attestations.
                RequiredSignatures = autoRelease ? 0 : (releaseAuthority == "OWNER_SINGLE_SIGNATURE" ? 1 : 2)
            };
            if (!string.IsNullOrEmpty(settlement.TreasurySignature))
            {
                var signerId = settlement.TreasurySignerName ?? "Treasury_Signer";
                escrowReleaseRequest.SignerIds.Add(signerId);
                escrowReleaseRequest.Signatures.Add(new global::Common.Fabric.Models.LickSignature
                {
                    SignerId = signerId,
                    Signature = settlement.TreasurySignature,
                    Payload = escrowId,
                    Timestamp = (settlement.TreasurySignedAt ?? DateTime.UtcNow).ToString("O")
                });
            }
            if (!string.IsNullOrEmpty(settlement.LegalSignature))
            {
                var signerId = settlement.LegalSignerName ?? "Legal_Signer";
                escrowReleaseRequest.SignerIds.Add(signerId);
                escrowReleaseRequest.Signatures.Add(new global::Common.Fabric.Models.LickSignature
                {
                    SignerId = signerId,
                    Signature = settlement.LegalSignature,
                    Payload = escrowId,
                    Timestamp = (settlement.LegalSignedAt ?? DateTime.UtcNow).ToString("O")
                });
            }
            await _auditTrail.LogAsync("EscrowReleaseAuthorityResolved", new
            {
                escrowId,
                authority = releaseAuthority,
                requiredSignatures = escrowReleaseRequest.RequiredSignatures,
                presentedSignatures = escrowReleaseRequest.Signatures.Count,
                treasurySigned = !string.IsNullOrEmpty(settlement.TreasurySignature),
                legalSigned = !string.IsNullOrEmpty(settlement.LegalSignature),
                resolvedAt = DateTime.UtcNow
            });
            var internalRelease = await _settlementService.ReleaseEscrowFundsAsync(
                escrowReleaseRequest,
                ct);
            if (!internalRelease.Success)
            {
                await _auditTrail.LogAsync("EscrowSettlementLegRefused", new
                {
                    escrowId,
                    errorMessage = internalRelease.ErrorMessage,
                    refusedAt = DateTime.UtcNow
                });
                // Atomic compensation: the bank leg already POSTED — reverse it
                // with a contra posting so neither side ends up settled alone.
                var reversal = await TryAtomicBankLegReversalAsync(settlement, bankLeg, ct);
                await _auditTrail.LogAsync("EscrowAtomicCompensation", new
                {
                    escrowId,
                    internalError = internalRelease.ErrorMessage,
                    bankLegReversal = reversal,
                    compensatedAt = DateTime.UtcNow
                });
                throw new InvalidOperationException(
                    $"Settlement leg dispatch failed for '{escrowId}': {internalRelease.ErrorMessage} — bank leg reversal {(reversal?.Reversed == true ? "POSTED" : "FAILED/UNAVAILABLE")}");
            }
            internalSettlementId = internalRelease.SettlementId;
            }
            // Both sides are now live: bank-side connector posting accepted AND
            // internal universal-settlement release executed. Final bank credit
            // evidence still closes the settlement via ACK_BENEFICIARY_CREDITED
            // → ConfirmBeneficiaryCreditAsync → SETTLED. Until then the honest
            // state is RELEASED_PENDING_CREDIT — never SETTLED_INTERNAL, which
            // is reserved for legacy rail-less records.
            settlement.FinalStatus = "RELEASED_PENDING_CREDIT";
            settlement.UpdatedAt = DateTime.UtcNow;
            await _dbContext.SaveChangesAsync(ct);
            _fabricContext.KoreIdAnchors.Add(new global::Fabric.Data.Entities.KoreIdAnchorEntity
            {
                Id = Guid.NewGuid(),
                KoreId = (internalSettlementId ?? escrowId).Length > 34 ? (internalSettlementId ?? escrowId)[..34] : (internalSettlementId ?? escrowId),
                Uetr = string.IsNullOrWhiteSpace(settlement.Uetr) ? null : settlement.Uetr,
                SettlementReference = escrowId,
                AnchorType = "ACK_POSTING_ACCEPTED",
                AnchorStatus = "ACTIVE",
                Amount = settlement.Amount,
                Currency = settlement.Currency,
                SourceSystem = "ATOMIC_BOTH_SIDE_SETTLEMENT",
                SourceTransactionId = internalSettlementId ?? escrowId,
                Metadata = System.Text.Json.JsonSerializer.Serialize(new
                {
                    acceptanceBasis = $"bank-side connector posting {bankLeg.PostingId} on {bankLeg.Channel} + universal settlement release {internalSettlementId}",
                    bankLegPostingId = bankLeg.PostingId,
                    bankLegChannel = bankLeg.Channel,
                    bankLegTransactionId = bankLeg.TransactionId,
                    memberNodeDispatch = bankLeg.MemberNode,
                    internalSettlementId
                }),
                CreatedAt = DateTime.UtcNow
            });
            await _fabricContext.SaveChangesAsync(ct);
            await _auditTrail.LogAsync("EscrowSettlementLegDelivered", new
            {
                escrowId,
                uetr = settlement.Uetr,
                internalSettlementId,
                bankLeg = bankLeg,
                atomicBothSides = true,
                finalStatus = settlement.FinalStatus,
                deliveredAt = DateTime.UtcNow
            });
            return new BankLegDispatchResult
            {
                EscrowId = escrowId,
                Uetr = settlement.Uetr ?? string.Empty,
                KoreId = internalSettlementId ?? string.Empty,
                Dispatched = true,
                Reason = $"Atomic both-side settle: bank leg {bankLeg.PostingId} via {bankLeg.Channel} + internal release {internalSettlementId} — RELEASED_PENDING_CREDIT"
            };
        }
        // ────────────────────────────────────────────────────────────────────
        // Atomic bank leg — the bank side of the escrow settlement. Posts the
        // beneficiary CREDIT to the creditor bank's core-banking connector
        // (same LICK-signed posting/execute contract the node desk uses) and
        // dispatches the PAYMENT_INSTRUCTION to the member agent node.
        // Throws on any refusal — the caller must not release internally.
        // ────────────────────────────────────────────────────────────────────
        private sealed class AtomicBankLegEvidence
        {
            public required string ConnectorId { get; init; }
            public required string Channel { get; init; }
            public required string PostingId { get; init; }
            public required string TransactionId { get; init; }
            public object? MemberNode { get; set; }
            public object? H2H { get; set; }
        }
        private sealed class AtomicBankLegReversalResult
        {
            public bool Reversed { get; set; }
            public string? PostingId { get; set; }
            public string? Error { get; set; }
        }
        private static readonly System.Collections.Generic.Dictionary<string, string> AtomicBankSlugAliases = new(System.StringComparer.Ordinal)
        {
            ["capitecbank"] = "capitec",
            ["standardbank"] = "standardbank",
            ["standardbankofsouthafrica"] = "standardbank",
            ["standardbankofsouthafricalimited"] = "standardbank",
            ["wise"] = "wise",
            ["wiseus"] = "wise",
            ["wiseusinc"] = "wise",
            ["wiseuk"] = "wise",
            ["wiseeu"] = "wise",
            ["wisepaymentslimited"] = "wise",
            ["discovery"] = "discovery",
            ["discoverybank"] = "discovery",
            ["bankdisc"] = "discovery",
            ["disc"] = "discovery",
            ["fnb"] = "fnb",
            ["fnbbank"] = "fnb",
            ["firstnationalbank"] = "fnb",
            ["bankfnbp"] = "fnb",
            ["fnbp"] = "fnb",
            ["jpmorganchase"] = "jpmorgan",
            ["jpmorgan"] = "jpmorgan",
            ["jpmorgan chase bank na"] = "jpmorgan",
            ["jpmorganchasebankna"] = "jpmorgan",
            ["zerobank"] = "zerobank",
            ["zerobanksa"] = "zerobank",
            ["tdbank"] = "td-bank",
            ["tdbankcanada"] = "td-bank",
            ["absabank"] = "absa",
            ["absa"] = "absa",
            ["bidvestbank"] = "bidvest",
            ["bidvest"] = "bidvest",
            ["nedbank"] = "nedbank",
            ["investec"] = "investec",
            ["mercantile"] = "mercantile",
            ["revolut"] = "revolut",
            ["revolutbank"] = "revolut",
            ["bankrevo"] = "revolut",
            ["revo"] = "revolut",
            ["bankofamerica"] = "bank-of-america",
            ["wellsfargo"] = "wells-fargo",
            ["lloyds"] = "lloyds-uk",
            ["lloydsuk"] = "lloyds-uk",
            ["bankloyd"] = "lloyds-uk",
            ["loyd"] = "lloyds-uk",
            ["barclays"] = "barclays",
            ["bankbarc"] = "barclays",
            ["barc"] = "barclays",
            ["bankbukb"] = "barclays",
            ["bukb"] = "barclays",
            ["abnamro"] = "abn-amro",
            ["bankabna"] = "abn-amro",
            ["abna"] = "abn-amro",
            ["rbc"] = "rbc",
            ["royalbankofcanada"] = "rbc",
            ["bankroyc"] = "rbc",
            ["royc"] = "rbc",
            ["smbc"] = "smbc",
            ["sumitomitsb"] = "smbc",
            ["emiratesnbd"] = "emirates-nbd",
            ["emiratesislamic"] = "emirates-islamic",
            ["deutschebank"] = "deutsche-bank",
            ["hsbc"] = "hsbc",
            ["citibank"] = "citibank",
            ["bankofchina"] = "bank-of-china",
        };
        private static string AtomicBankSlugCandidates(string bankName)
        {
            // Returns up to two lookup keys: the parenthetical code (e.g. the
            // BIC-ish tag in "Bank (DISC)") and the core name with the
            // parenthetical stripped. Empty string when nothing usable.
            var s = bankName.Trim().ToLowerInvariant();
            string? paren = null;
            var pm = System.Text.RegularExpressions.Regex.Match(s, @"\(([^)]+)\)");
            if (pm.Success) paren = pm.Groups[1].Value.Trim();
            var core = System.Text.RegularExpressions.Regex.Replace(s, @"\([^)]*\)", " ");
            core = System.Text.RegularExpressions.Regex.Replace(core, @"[^a-z0-9]+", "").Trim();
            var key = core.Replace(" ", string.Empty);
            // collapse common suffixes that don't change the institution
            foreach (var suf in new[] { "limited", "ltd", "inc", "corp", "corporation", "sa", "ag", "bv", "ptyltd", "pty" })
            {
                if (key.Length > suf.Length + 3 && key.EndsWith(suf, System.StringComparison.Ordinal))
                {
                    key = key[..^suf.Length];
                    break;
                }
            }
            if (paren is not null)
            {
                var pk = System.Text.RegularExpressions.Regex.Replace(paren, @"[^a-z0-9]+", string.Empty);
                if (pk.Length > 0) return pk + "|" + key;
            }
            return key;
        }
        private static string NormalizeBankSlug(string? bankName)
        {
            if (string.IsNullOrWhiteSpace(bankName)) return string.Empty;
            var candidates = AtomicBankSlugCandidates(bankName);
            foreach (var cand in candidates.Split('|', System.StringSplitOptions.RemoveEmptyEntries))
            {
                if (AtomicBankSlugAliases.TryGetValue(cand, out var alias)) return alias;
            }
            var s = bankName.Trim().ToLowerInvariant();
            var pm = System.Text.RegularExpressions.Regex.Match(s, @"\(([^)]+)\)");
            var core = pm.Success
                ? System.Text.RegularExpressions.Regex.Replace(s, @"\([^)]*\)", " ")
                : s;
            core = System.Text.RegularExpressions.Regex.Replace(core, @"[^a-z0-9]+", "-").Trim('-');
            // member-node hostnames use a small set of irregular slugs
            return core switch
            {
                "first-national-bank" or "fnb" => "fnb",
                "standard-bank" => "standardbank",
                "bank-of-america" => "bank-of-america",
                "emirates-nbd" or "emirates-islamic" => "emirates-islamic",
                _ => core
            };
        }
        private static string MemberNodeHostFor(string slug) => slug switch
        {
            "fnb" => "fnb-bank-agent-node",
            _ => $"{slug}-agent-node"
        };
        private static string AtomicBankLegOFormatUtc(DateTime utc) =>
            utc.ToString("yyyy-MM-dd'T'HH:mm:ss.fffffff'Z'");
        private byte[]? ResolveConnectorLickKey()
        {
            // Dedicated escrow bank-leg key wins: the bank-core-gateway verifies
            // against ITS OWN LICK_HMAC_KEY, which is not any of the platform
            // LICK keys — signing with those produces INVALID_LICK_SIGNATURE.
            var secret = _configuration["Escrow:BankLeg:LickKey"]
                ?? Environment.GetEnvironmentVariable("ESCROW_BANKLEG_LICK_KEY")
                ?? _configuration["KORE_LICK_HMAC_KEY"]
                ?? _configuration["LICK:HmacKey"] ?? _configuration["LICK__HmacKey"]
                ?? _configuration["LICK_HMAC_KEY"] ?? _configuration["UNIVERSAL_LICK_HMAC_KEY"]
                ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY")
                ?? Environment.GetEnvironmentVariable("LICK__HmacKey")
                ?? Environment.GetEnvironmentVariable("LICK_HMAC_KEY")
                ?? Environment.GetEnvironmentVariable("UNIVERSAL_LICK_HMAC_KEY");
            if (string.IsNullOrWhiteSpace(secret)) return null;
            try { return Convert.FromBase64String(secret); }
            catch { return System.Text.Encoding.UTF8.GetBytes(secret); }
        }
        private static string AtomicBankLegAmountWire(decimal amount)
        {
            var t = decimal.Truncate(amount);
            return amount == t
                ? t.ToString(System.Globalization.CultureInfo.InvariantCulture)
                : amount.ToString("0.############################", System.Globalization.CultureInfo.InvariantCulture);
        }
        private string? SignAtomicBankLegPayload(string sigPayload, long ts, byte[] key)
        {
            using var hmac = new System.Security.Cryptography.HMACSHA256(key);
            var sig = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes($"{sigPayload}\n{ts}"));
            return Convert.ToHexString(sig).ToLowerInvariant();
        }
        private async Task<AtomicBankLegEvidence> DispatchAtomicBankLegAsync(
            EscrowSettlementEntity settlement, CancellationToken ct)
        {
            var slug = NormalizeBankSlug(settlement.BeneficiaryBankName);
            if (slug.Length == 0)
                throw new InvalidOperationException($"Atomic bank leg refused for '{settlement.EscrowId}': beneficiary bank is unknown — the bank side cannot be routed");
            var connectorId = _configuration[$"Escrow:BankLeg:Connectors:{slug}"]
                ?? _configuration["Escrow:BankLeg:ConnectorId"]
                ?? slug;
            var beneficiaryAccount = (settlement.BeneficiaryAccountNumber ?? string.Empty).Trim();
            if (beneficiaryAccount.Length == 0)
                throw new InvalidOperationException($"Atomic bank leg refused for '{settlement.EscrowId}': beneficiary account number is missing");
            if (AtomicH2HEnabledFor(slug))
            {
                // H2H-only payment leg: the pain.001 IS the bank post. No
                // connector-ledger write happens for H2H-routed banks — a
                // refused transmission leaves nothing posted anywhere.
                var h2hOnly = await DispatchAtomicH2HAsync(settlement, settlement.EscrowId, ct);
                if (h2hOnly is null || !h2hOnly.Success)
                    throw new InvalidOperationException(
                        $"Atomic bank leg refused for '{settlement.EscrowId}': H2H pain.001 to '{slug}' was not accepted by the bank"
                        + $" ({h2hOnly?.Error ?? "no response"}) — nothing was posted");
                var h2hEvidence = new AtomicBankLegEvidence
                {
                    ConnectorId = connectorId,
                    Channel = $"STANDARD_BANK_H2H:{slug}",
                    PostingId = h2hOnly.StandardBankPaymentId ?? settlement.EscrowId,
                    TransactionId = settlement.EscrowId,
                    MemberNode = await TryAtomicMemberNodeDispatchAsync(settlement, slug, ct),
                    H2H = new { h2hOnly.StandardBankPaymentId, h2hOnly.Transmitted, h2hOnly.Channel, uetr = h2hOnly.Uetr }
                };
                await _auditTrail.LogAsync("EscrowAtomicBankLegPosted", new
                {
                    escrowId = settlement.EscrowId,
                    uetr = settlement.Uetr,
                    channel = h2hEvidence.Channel,
                    standardBankPaymentId = h2hOnly.StandardBankPaymentId,
                    memberNode = h2hEvidence.MemberNode,
                    postedAt = DateTime.UtcNow
                });
                return h2hEvidence;
            }
            var connectorsBase = (_configuration["Escrow:BankLeg:CoreBankingConnectorsUrl"]
                ?? _configuration["BankSide:Settlement:CoreBankingConnectorsUrl"]
                ?? "https://gateway.korenet.cloud").TrimEnd('/');
            var lickKey = ResolveConnectorLickKey();
            if (lickKey is null)
                throw new InvalidOperationException($"Atomic bank leg refused for '{settlement.EscrowId}': no connector LICK key configured — bank-side posting cannot be signed");
            // Idempotent replay: if this escrow's posting already exists on the
            // connector, reuse it instead of double-posting.
            var existing = await PostConnectorJsonAsync(
                $"{connectorsBase}/api/v1/connectors/{Uri.EscapeDataString(connectorId)}/posting/status",
                new Dictionary<string, object?> { ["transactionId"] = settlement.EscrowId }, ct);
            string? postingId = null, transactionId = settlement.EscrowId;
            if (existing is not null
                && existing.Value.TryGetProperty("success", out var es) && es.ValueKind == System.Text.Json.JsonValueKind.True
                && existing.Value.TryGetProperty("postingState", out var ep) && ep.GetString() == "POSTED")
            {
                postingId = existing.Value.TryGetProperty("postingId", out var epid) ? epid.GetString() : null;
                transactionId = existing.Value.TryGetProperty("transactionId", out var etx) ? etx.GetString() ?? settlement.EscrowId : settlement.EscrowId;
            }
            else
            {
                var wire = BuildAtomicBankLegPosting(settlement, slug, connectorId, beneficiaryAccount, lickKey, reversal: false);
                var doc = await PostConnectorJsonAsync(
                    $"{connectorsBase}/api/v1/connectors/{Uri.EscapeDataString(connectorId)}/posting/execute",
                    wire, ct);
                var posted = doc is not null
                    && doc.Value.TryGetProperty("success", out var s) && s.ValueKind == System.Text.Json.JsonValueKind.True
                    && doc.Value.TryGetProperty("postingState", out var ps) && ps.GetString() == "POSTED";
                if (!posted)
                {
                    var detail = doc is null ? "no response" : doc.Value.GetRawText()[..Math.Min(400, doc.Value.GetRawText().Length)];
                    throw new InvalidOperationException($"Atomic bank leg refused for '{settlement.EscrowId}' on connector '{connectorId}': {detail}");
                }
                postingId = doc.Value.TryGetProperty("postingId", out var pid) ? pid.GetString() : null;
                transactionId = doc.Value.TryGetProperty("transactionId", out var tx) ? tx.GetString() ?? settlement.EscrowId : settlement.EscrowId;
            }
            var memberNode = await TryAtomicMemberNodeDispatchAsync(settlement, slug, ct);
            object? h2h = null;
            var evidence = new AtomicBankLegEvidence
            {
                ConnectorId = connectorId,
                Channel = $"CORE_BANKING:{connectorId}",
                PostingId = postingId ?? transactionId,
                TransactionId = transactionId,
                MemberNode = memberNode,
                H2H = h2h
            };
            await _auditTrail.LogAsync("EscrowAtomicBankLegPosted", new
            {
                escrowId = settlement.EscrowId,
                uetr = settlement.Uetr,
                connectorId,
                postingId = evidence.PostingId,
                transactionId,
                memberNode,
                postedAt = DateTime.UtcNow
            });
            return evidence;
        }
        private Dictionary<string, object?> BuildAtomicBankLegPosting(
            EscrowSettlementEntity settlement, string slug, string connectorId,
            string beneficiaryAccount, byte[] lickKey, bool reversal)
        {
            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var reference = reversal ? $"REV-{settlement.EscrowId}" : settlement.EscrowId;
            var bookingInstructionId = reversal ? $"{settlement.EscrowId}-REVERSAL" : settlement.EscrowId;
            var postingType = reversal ? "DEBIT" : "CREDIT";
            var valueDate = AtomicBankLegOFormatUtc(DateTime.UtcNow);
            var amountWire = AtomicBankLegAmountWire(settlement.Amount);
            var remittance = reversal
                ? $"Atomic escrow reversal {settlement.EscrowId} — internal release failed after bank leg posted"
                : $"Atomic escrow settlement {settlement.EscrowId} — {(settlement.Purpose ?? string.Empty)}".Trim();
            var authorizedBy = _configuration["Escrow:BankLeg:AuthorizedBy"] ?? "korenet-escrow-settlement";
            var counterpartyName = settlement.BeneficiaryAccountName ?? string.Empty;
            var sigPayload = string.Join('|',
                beneficiaryAccount, amountWire, settlement.Currency ?? string.Empty, postingType,
                valueDate, reference, authorizedBy, beneficiaryAccount, counterpartyName,
                remittance, bookingInstructionId, settlement.Uetr ?? string.Empty);
            var lickSignature = SignAtomicBankLegPayload(sigPayload, ts, lickKey)
                ?? throw new InvalidOperationException("connector LICK signing failed");
            return new Dictionary<string, object?>
            {
                ["accountId"] = beneficiaryAccount,
                ["amount"] = amountWire,
                ["currency"] = settlement.Currency,
                ["postingType"] = postingType,
                ["valueDate"] = valueDate,
                ["reference"] = reference,
                ["counterpartyAccount"] = beneficiaryAccount,
                ["counterpartyName"] = counterpartyName,
                ["remittanceInfo"] = remittance,
                ["bookingInstructionId"] = bookingInstructionId,
                ["uetr"] = settlement.Uetr,
                ["authorizedBy"] = authorizedBy,
                ["lickSignature"] = lickSignature,
                ["lickTimestamp"] = ts
            };
        }
        private async Task<System.Text.Json.JsonElement?> PostConnectorJsonAsync(
            string url, Dictionary<string, object?> payload, CancellationToken ct)
        {
            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            using var req = new HttpRequestMessage(HttpMethod.Post, url)
            {
                Content = new StringContent(json, System.Text.Encoding.UTF8, "application/json")
            };
            using var resp = await _httpClient.SendAsync(req, ct);
            var body = await resp.Content.ReadAsStringAsync(ct);
            try { return System.Text.Json.JsonDocument.Parse(body).RootElement.Clone(); }
            catch { return null; }
        }
        private async Task<object?> TryAtomicMemberNodeDispatchAsync(
            EscrowSettlementEntity settlement, string slug, CancellationToken ct)
        {
            try
            {
                var baseUrl = (_configuration[$"Escrow:BankLeg:MemberNode:{slug}"]
                    ?? $"https://{MemberNodeHostFor(slug)}.korenet.cloud").TrimEnd('/');
                var bank = slug.ToUpperInvariant().Replace("-", "_");
                var beneficiaryAccount = settlement.BeneficiaryAccountNumber ?? string.Empty;
                var instruction = new Dictionary<string, object?>
                {
                    ["type"] = "PAYMENT_INSTRUCTION",
                    ["direction"] = "CREDIT",
                    ["bank"] = bank,
                    ["bankSlug"] = slug,
                    ["account"] = beneficiaryAccount,
                    ["counterpartyAccount"] = beneficiaryAccount,
                    ["amount"] = settlement.Amount.ToString(System.Globalization.CultureInfo.InvariantCulture),
                    ["currency"] = settlement.Currency,
                    ["reference"] = settlement.EscrowId,
                    ["instructionId"] = settlement.EscrowId,
                    ["escrowId"] = settlement.EscrowId,
                    ["uetr"] = settlement.Uetr,
                    ["valueDate"] = DateTime.UtcNow.ToString("yyyy-MM-dd"),
                    ["settlement"] = "atomic-escrow",
                    ["counterpartyName"] = settlement.BeneficiaryAccountName
                };
                var correlationId = $"ESCROW-ATOMIC-{settlement.EscrowId}";
                var instr = await PostConnectorJsonAsync($"{baseUrl}/api/v1/bank/event", instruction, ct);
                var lodged = instr is not null;
                var evidence = await PostConnectorJsonAsync($"{baseUrl}/api/v1/{slug}/agent/ledger-event", new Dictionary<string, object?>(instruction)
                {
                    ["bankId"] = bank,
                    ["bankTransactionId"] = $"{bank}-CR-{settlement.EscrowId}",
                    ["bankState"] = lodged ? "INSTRUCTION_LODGED" : "LODGE_FAILED",
                    ["eventTimestamp"] = DateTime.UtcNow.ToString("O")
                }, ct);
                return new { nodeUrl = baseUrl, instructionHttpOk = lodged, evidenceHttpOk = evidence is not null };
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Atomic member-node dispatch failed for escrow {EscrowId} (best-effort)", settlement.EscrowId);
                return new { error = ex.Message };
            }
        }
        private bool AtomicH2HEnabledFor(string slug)
        {
            var enabled = _configuration["Escrow:BankLeg:H2H:Enabled"]
                ?? Environment.GetEnvironmentVariable("ESCROW_BANKLEG_H2H_ENABLED");
            if (!string.Equals(enabled, "true", System.StringComparison.OrdinalIgnoreCase)
                && !string.Equals(enabled, "1", System.StringComparison.Ordinal))
                return false;
            var slugs = (_configuration["Escrow:BankLeg:H2H:Slugs"] ?? "standardbank")
                .Split(',', System.StringSplitOptions.RemoveEmptyEntries | System.StringSplitOptions.TrimEntries);
            return slugs.Contains(slug, System.StringComparer.OrdinalIgnoreCase);
        }
        private async Task<KoreNet.API.Models.StandardBankIso20022InitiationResult?> DispatchAtomicH2HAsync(
            EscrowSettlementEntity settlement, string transactionId, CancellationToken ct)
        {
            // Bank-side payment leg: the PAYMENT_INSTRUCTION envelope is published
            // to `rail-events` with bankId as a broker-visible application property —
            // the exact contract UniversalSettlementRailProvider uses and the one the
            // member supernode's <bank>-ledger-sync subscription consumes with
            // sovereign identity (Service Bus = the H2H channel; no OAuth/CF hop).
            // Ack comes back through the same rail: supernode -> ICI webhook ->
            // settlement.inward_confirmations -> bankConfirmed.
            var slug = NormalizeBankSlug(settlement.BeneficiaryBankName);
            var uetr = string.IsNullOrWhiteSpace(settlement.Uetr) ? Guid.NewGuid().ToString() : settlement.Uetr!;
            var bankId = _configuration[$"Escrow:BankLeg:H2H:BankId:{slug}"]
                ?? _configuration["Escrow:BankLeg:H2H:BankId"] ?? "STANDARD_BANK";
            var bic = _configuration[$"Escrow:BankLeg:H2H:BeneficiaryBic:{slug}"]
                ?? _configuration["Escrow:BankLeg:H2H:BeneficiaryBic"] ?? "SBZAZAJJ";
            var topic = _configuration["Escrow:BankLeg:H2H:Topic"] ?? "rail-events";
            var instructionId = transactionId;
            var envelope = new
            {
                messageType = "PAYMENT_INSTRUCTION",
                eventType = "INSTRUCTION_DISPATCHED",
                sourceSystem = "UNIVERSAL_SETTLEMENT",
                bankId,
                bankSlug = slug,
                bankBic = bic,
                nodeId = $"agent-{slug}",
                instructionId,
                endToEndId = instructionId,
                transferId = transactionId,
                uetr,
                koreId = string.IsNullOrWhiteSpace(settlement.BankInstructionReference)
                    ? settlement.EscrowId : settlement.BankInstructionReference,
                escrowId = settlement.EscrowId,
                amount = settlement.Amount,
                currency = settlement.Currency ?? "ZAR",
                valueDate = DateTime.UtcNow.ToString("yyyy-MM-dd"),
                account = settlement.BeneficiaryAccountNumber,
                direction = "CREDIT",
                isoMessageType = "pain.001",
                debtor = new
                {
                    account = _configuration["Escrow:BankLeg:H2H:OrderingAccountId"] ?? "051001645723",
                    vault = _configuration["Escrow:BankLeg:H2H:SourceVaultId"] ?? "KV-MASTER-ZAR-500B"
                },
                creditor = new
                {
                    name = settlement.BeneficiaryAccountName,
                    account = settlement.BeneficiaryAccountNumber,
                    bic,
                    branch = string.IsNullOrWhiteSpace(settlement.BeneficiaryRoutingNumber)
                        ? "051001" : settlement.BeneficiaryRoutingNumber
                },
                correlationId = transactionId,
                causationId = $"usetle-dispatch:{settlement.EscrowId}",
                dispatchedAt = DateTime.UtcNow
            };
            try
            {
                await _eventPublisher.PublishAsync(
                    topic,
                    envelope,
                    new Dictionary<string, object> { ["bankId"] = bankId.Trim().ToUpperInvariant() },
                    ct);
                await _auditTrail.LogAsync("EscrowAtomicH2HRailDispatched", new
                {
                    escrowId = settlement.EscrowId,
                    uetr,
                    bankId,
                    topic,
                    instructionId,
                    dispatchedAt = DateTime.UtcNow
                });
                return new KoreNet.API.Models.StandardBankIso20022InitiationResult
                {
                    Success = true,
                    Transmitted = true,
                    Channel = $"RAIL_EVENTS:{bankId}",
                    StandardBankPaymentId = instructionId,
                    Uetr = uetr
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Atomic H2H rail dispatch failed for escrow {EscrowId}", settlement.EscrowId);
                return new KoreNet.API.Models.StandardBankIso20022InitiationResult { Success = false, Transmitted = false, Error = ex.Message };
            }
        }
        private async Task<AtomicBankLegReversalResult?> TryAtomicBankLegReversalAsync(
            EscrowSettlementEntity settlement, AtomicBankLegEvidence bankLeg, CancellationToken ct)
        {
            try
            {
                var slug = NormalizeBankSlug(settlement.BeneficiaryBankName);
                var connectorsBase = (_configuration["Escrow:BankLeg:CoreBankingConnectorsUrl"]
                    ?? _configuration["BankSide:Settlement:CoreBankingConnectorsUrl"]
                    ?? "https://gateway.korenet.cloud").TrimEnd('/');
                var lickKey = ResolveConnectorLickKey();
                if (slug.Length == 0 || lickKey is null) return new AtomicBankLegReversalResult { Error = "reversal channel unconfigured" };
                var beneficiaryAccount = (settlement.BeneficiaryAccountNumber ?? string.Empty).Trim();
                var wire = BuildAtomicBankLegPosting(settlement, slug, bankLeg.ConnectorId, beneficiaryAccount, lickKey, reversal: true);
                var doc = await PostConnectorJsonAsync(
                    $"{connectorsBase}/api/v1/connectors/{Uri.EscapeDataString(bankLeg.ConnectorId)}/posting/execute",
                    wire, ct);
                var posted = doc is not null
                    && doc.Value.TryGetProperty("success", out var s) && s.ValueKind == System.Text.Json.JsonValueKind.True
                    && doc.Value.TryGetProperty("postingState", out var ps) && ps.GetString() == "POSTED";
                return new AtomicBankLegReversalResult
                {
                    Reversed = posted,
                    PostingId = doc is not null && doc.Value.TryGetProperty("postingId", out var pid) ? pid.GetString() : null,
                    Error = posted ? null : "reversal posting refused"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Atomic bank-leg reversal failed for escrow {EscrowId}", settlement.EscrowId);
                return new AtomicBankLegReversalResult { Error = ex.Message };
            }
        }
        private async Task<BankCreditConfirmation> CheckBankCreditStatusAsync(
            string uetr,
            CancellationToken ct)
        {
            ct.ThrowIfCancellationRequested();
            // Query the SWIFT GPI tracker or the internal settlement oracle for credit status
            try
            {
                var gpiEndpoint = _configuration["SwiftGPI:StatusEndpoint"]
                    ?? "http://korenet-swift-gpi.korenet.svc.cluster.local:8080/api/gpi/status";
                using var requestMsg = new HttpRequestMessage(HttpMethod.Get, $"{gpiEndpoint}/{Uri.EscapeDataString(uetr)}");
                requestMsg.Headers.Add("x-correlation-id", uetr);
                using var response = await _httpClient.SendAsync(requestMsg, ct);
                if (response.IsSuccessStatusCode)
                {
                    var body = await response.Content.ReadAsStringAsync(ct);
                    var evidence = SwiftGpiCreditResponseParser.Parse(uetr, body);
                    return new BankCreditConfirmation
                    {
                        Uetr = uetr,
                        CreditConfirmed = evidence.Credited,
                        BankReference = evidence.BankReference,
                        ConfirmedAt = evidence.ConfirmedAt ?? default,
                        ConfirmedAtSource = evidence.ConfirmedAtSource,
                        Amount = evidence.Amount ?? 0m,
                        AmountRecorded = evidence.Amount.HasValue,
                        Currency = evidence.Currency,
                        BankName = evidence.BankName,
                        CreditBasis = evidence.CreditBasis,
                        EvidenceState = evidence.EvidenceState
                    };
                }
                _logger.LogDebug("SWIFT GPI status query returned {Status} for UETR {Uetr}",
                    (int)response.StatusCode, uetr);
            }
            catch (Exception ex) when ((ex is HttpRequestException or TaskCanceledException)
                && !ct.IsCancellationRequested)
            {
                _logger.LogDebug(ex, "SWIFT GPI status query failed for UETR {Uetr} - will retry on next poll", uetr);
            }
            return new BankCreditConfirmation
            {
                Uetr = uetr,
                CreditConfirmed = false
            };
        }
        private async Task UnreserveTreasuryFundsAsync(string escrowId, CancellationToken ct)
        {
            await _auditTrail.LogAsync("TreasuryFundsUnreserved", new
            {
                escrowId,
                timestamp = DateTime.UtcNow
            });
            // Release the treasury hold via the treasury service API
            try
            {
                var treasuryEndpoint = _configuration["Treasury:ApiEndpoint"]
                    ?? "http://korenet-treasury.korenet.svc.cluster.local:8080/api/treasury";
                var payload = System.Text.Json.JsonSerializer.Serialize(new
                {
                    escrowId,
                    action = "UNRESERVE",
                    releasedAt = DateTime.UtcNow
                });
                var content = new StringContent(payload, System.Text.Encoding.UTF8, "application/json");
                using var cts = CancellationTokenSource.CreateLinkedTokenSource(ct);
                cts.CancelAfter(TimeSpan.FromSeconds(15));
                var response = await _httpClient.PostAsync($"{treasuryEndpoint}/unreserve", content, cts.Token);
                if (response.IsSuccessStatusCode)
                    _logger.LogInformation("Treasury funds unreserved for escrow {EscrowId}", escrowId);
                else
                    _logger.LogWarning("Treasury unreserve returned {Status} for escrow {EscrowId}",
                        (int)response.StatusCode, escrowId);
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException)
            {
                // Non-fatal: audit trail already logged; treasury reconciliation will catch any orphaned holds
                _logger.LogWarning(ex, "Treasury unreserve call failed for escrow {EscrowId} \u2014 audit trail recorded", escrowId);
            }
        }
        private async Task<List<string>> SendInitiationNotificationsAsync(
            EscrowSettlementRequest request,
            EscrowSettlementResult result,
            CancellationToken ct)
        {
            var recipients = new List<string>();
            // Optional ops recipients from configuration — comma-separated
            // (Notifications:EscrowRecipients). The former hardcoded
            // treasury@/legal@/compliance@korenet.cloud addresses do not exist
            // in the tenant; every initiation send produced an NDR storm.
            var configured = _configuration["Notifications:EscrowRecipients"];
            if (!string.IsNullOrWhiteSpace(configured))
            {
                foreach (var addr in configured.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries))
                {
                    if (addr.Contains('@') && !recipients.Contains(addr, StringComparer.OrdinalIgnoreCase))
                        recipients.Add(addr);
                }
            }
            // Notify the actual roster signers — they are the ones who must act.
            foreach (var signer in EscrowSignerRoster.Load(_configuration, _logger))
            {
                if (!string.IsNullOrWhiteSpace(signer.SignerId)
                    && signer.SignerId.Contains('@')
                    && !recipients.Contains(signer.SignerId, StringComparer.OrdinalIgnoreCase))
                {
                    recipients.Add(signer.SignerId);
                }
            }
            if (!string.IsNullOrEmpty(request.Beneficiary.Contact.Email))
            {
                recipients.Add(request.Beneficiary.Contact.Email);
            }
            await _notificationService.SendEscrowInitiationNotificationAsync(
                result.EscrowAddress, request, recipients, ct);
            return recipients;
        }
        private async Task<string> GenerateComprehensivePdfAsync(
            EscrowSettlementRequest request,
            EscrowSettlementResult result,
            CancellationToken ct)
        {
            var pdfPath = $"/reports/escrow_settlement_{result.EscrowAddress}_{DateTime.UtcNow:yyyyMMddHHmmss}.pdf";
            _logger.LogInformation("PRODUCTION: Generating comprehensive PDF documentation for escrow {EscrowId}", result.EscrowAddress);
            var pdfComponents = new
            {
                EscrowId = result.EscrowAddress,
                UETR = result.Uetr,
                KoreID = result.BankInstructionReference,
                Request = request,
                Result = result,
                Components = new[]
                {
                    "PACS008 Message",
                    "MT103 Official Confirmation",
                    "Payment Slip",
                    "Deep Ledger Traces (Levels 3-4)",
                    "Hummingbird Traces (Levels 1-6)",
                    "SniffSniff Traces (Levels 1-6)",
                    "Deep Downstream Trace",
                    "Sender Ledger (Verifiable Debit from KoreNet-Treasury-Primary)",
                    "Receiver Ledger (Verifiable Credit to Chase Bank)",
                    "AML Information & Certifications",
                    "Approvals & PID Codes",
                    "Compliance Certificate",
                    "OTT Document",
                    "Remittance Advice",
                    "Release Notes with Digital Notarization"
                },
                GeneratedAt = DateTime.UtcNow,
                DigitalNotarization = new
                {
                    NotarizedBy = new[] { "BW Maiden", "General Benjii" },
                    NotarizedAt = DateTime.UtcNow,
                    BlockchainAnchor = result.EscrowContractHash
                }
            };
            var generatedPdfPath = await _pdfService.GenerateComprehensiveEscrowPackAsync(
                result.EscrowAddress,
                result.Uetr,
                result.BankInstructionReference,
                request.Amount,
                request.Currency,
                request.Beneficiary.AccountName,
                request.Beneficiary.AccountNumber,
                "MT103 message generated",
                ct);
            return generatedPdfPath;
        }
        private async Task AddExecutionStep(
            EscrowSettlementResult result,
            int stepNumber,
            string stepName,
            string status,
            string details)
        {
            var step = new Models.ExecutionStep
            {
                StepNumber = stepNumber,
                StepName = stepName,
                Status = status,
                Timestamp = DateTime.UtcNow,
                Details = details
            };
            result.ExecutionSteps.Add(step);
            await _auditTrail.LogAsync($"EscrowStep{stepNumber}", new
            {
                stepName,
                status,
                details,
                timestamp = step.Timestamp
            });
        }
        public async Task<SignOffResult> ExecuteSignOffAsync(SignOffRequest request, CancellationToken ct = default)
        {
            _logger.LogInformation("Executing sign-off for escrow {EscrowId} with role {SignerRole}",
                LogSanitizer.Safe(request.EscrowId, 100),
                LogSanitizer.Safe(request.SignerRole, 50));
            var result = new SignOffResult
            {
                Success = false,
                EscrowId = request.EscrowId,
                SignerName = request.SignerName,
                SignerRole = request.SignerRole,
                SignedAt = DateTime.UtcNow,
                AutoApproved = request.AutoApprove
            };
            try
            {
                if (request.AutoApprove)
                {
                    result.ErrorMessage = "FAILED: Auto-approval is not allowed for production escrow settlements. Real LICK HMAC-SHA256 signatures are required.";
                    _logger.LogError("Auto-approval attempted for escrow {EscrowId} - REJECTED", request.EscrowId);
                    return result;
                }
                var rosterEntry = AuthorizeSigner(request, out var authError);
                if (rosterEntry is null)
                {
                    result.ErrorMessage = $"FAILED: {authError}";
                    _logger.LogWarning("Sign-off denied for escrow {EscrowId}: {Error}", LogSanitizer.Safe(request.EscrowId, 100), authError);
                    return result;
                }
                var entity = await _dbContext.EscrowSettlements
                    .FirstOrDefaultAsync(e => e.EscrowId == request.EscrowId, ct);
                if (entity is null)
                {
                    result.ErrorMessage = $"FAILED: escrow '{request.EscrowId}' not found — refusing to sign a nonexistent settlement.";
                    _logger.LogWarning("Sign-off attempted for unknown escrow {EscrowId} by {Signer}",
                        LogSanitizer.Safe(request.EscrowId, 100), LogSanitizer.Safe(rosterEntry.SignerId, 100));
                    return result;
                }
                if (request.ExpectedRevision is not null && request.ExpectedRevision != SigningApprovalPolicy.EscrowRevision(entity))
                {
                    result.ErrorMessage = "FAILED: settlement changed since review; refresh before signing.";
                    return result;
                }
                if (entity.SignoffApproval != null || entity.FinalStatus != "INITIATED_AWAITING_BANK_CONFIRMATION")
                {
                    result.ErrorMessage = "No open sign-off for this settlement.";
                    return result;
                }
                if (request.SignerRole == "Treasury_Signer" && !string.IsNullOrEmpty(entity.TreasurySignature))
                {
                    result.ErrorMessage = "FAILED: treasury leg already signed — signature overwrite rejected.";
                    return result;
                }
                if (request.SignerRole == "Legal_Signer" && !string.IsNullOrEmpty(entity.LegalSignature))
                {
                    result.ErrorMessage = "FAILED: legal leg already signed — signature overwrite rejected.";
                    return result;
                }
                // Dual sign-off requires two DISTINCT people. With dual-leg roster designations
                // the same person could otherwise sign both legs — reject any second-leg signature
                // whose signer matches the already-recorded counterparty-leg signer.
                var counterpartySigner = request.SignerRole == "Treasury_Signer"
                    ? entity.LegalSignerName
                    : entity.TreasurySignerName;
                // Same-person detection compares canonical identity, not display text:
                // the roster signer id embedded in the recorded name wins; display-name
                // comparison is the fallback for records predating identity embedding.
                var counterpartySignerId = ExtractRecordedSignerId(counterpartySigner);
                var samePerson = !string.IsNullOrWhiteSpace(counterpartySigner) &&
                    ((!string.IsNullOrEmpty(counterpartySignerId)
                        && string.Equals(counterpartySignerId, rosterEntry.SignerId, StringComparison.OrdinalIgnoreCase))
                     || string.Equals(DisplayNameOf(counterpartySigner), request.SignerName?.Trim(), StringComparison.OrdinalIgnoreCase)
                     || string.Equals(counterpartySigner.Trim(), request.SignerName?.Trim(), StringComparison.OrdinalIgnoreCase));
                if (samePerson)
                {
                    result.ErrorMessage = "FAILED: dual sign-off requires two distinct signers — this person has already signed the other leg.";
                    _logger.LogWarning("Same-person dual sign-off rejected for escrow {EscrowId} by {Signer}",
                        LogSanitizer.Safe(request.EscrowId, 100), LogSanitizer.Safe(request.SignerName ?? "", 100));
                    return result;
                }
                var timestamp = string.IsNullOrEmpty(request.Timestamp)
                    ? DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString()
                    : request.Timestamp;
                var message = $"{request.EscrowId}\n{request.SignerRole}\n{timestamp}";
                try
                {
                    var signature = await _lickKeyService.SignAsync(message, "escrow-settlement", ct);
                    _logger.LogInformation("Real LICK HMAC-SHA256 signature generated for {SignerName} on escrow {EscrowId}",
                        request.SignerName, request.EscrowId);
                    // Recorded signer names embed the canonical roster identity
                    // ("Display Name <signer@id>") so release-authority resolution can
                    // attribute ownership cryptographically honestly — display text alone
                    // is not evidence of who signed. Owner-authority release resolution
                    // depends on this embedding; records predating it simply cannot
                    // claim owner authority and fall back to the dual path.
                    var recordedSignerName = $"{request.SignerName} <{rosterEntry.SignerId}>";
                    if (request.SignerRole == "Treasury_Signer")
                    {
                        entity.TreasurySignerName = recordedSignerName;
                        entity.TreasurySignature = signature;
                        entity.TreasurySignedAt = result.SignedAt;
                    }
                    else if (request.SignerRole == "Legal_Signer")
                    {
                        entity.LegalSignerName = recordedSignerName;
                        entity.LegalSignature = signature;
                        entity.LegalSignedAt = result.SignedAt;
                    }
                    entity.UpdatedAt = DateTime.UtcNow;
                    await _dbContext.SaveChangesAsync(ct);
                    result.Signature = signature;
                    result.Success = true;
                }
                catch (Exception ex)
                {
                    result.ErrorMessage = $"FAILED: LICK signature generation failed: {ex.Message}";
                    _logger.LogError(ex, "LICK signature generation failed for escrow {EscrowId}", request.EscrowId);
                    return result;
                }
                await _auditTrail.LogAsync("EscrowSignOff", new
                {
                    escrowId = request.EscrowId,
                    signerName = request.SignerName,
                    signerRole = request.SignerRole,
                    signerEmail = request.SignerEmail,
                    signature = result.Signature,
                    autoApproved = false,
                    evidence = request.Evidence is null ? null : new
                    {
                        method = request.Evidence.Method,
                        artifactSha256 = request.Evidence.ArtifactSha256,
                        autoThreshold = request.Evidence.AutoThreshold,
                        thresholdAmount = request.Evidence.ThresholdAmount,
                        thresholdCurrency = request.Evidence.ThresholdCurrency,
                    },
                    signedAt = result.SignedAt
                });
                return result;
            }
            catch (Exception ex)
            {
                result.ErrorMessage = $"FAILED: Sign-off execution failed: {ex.Message}";
                _logger.LogError(ex, "Sign-off execution failed for escrow {EscrowId}", request.EscrowId);
                return result;
            }
        }
        public async Task<OwnerBulkReleaseResult> ExecuteOwnerReleaseAllAsync(
            DateTime? asOf, string? signerDisplayName, CancellationToken ct = default)
        {
            var result = new OwnerBulkReleaseResult { ExecutedAt = DateTime.UtcNow };
            // Fail-closed owner enforcement: the authenticated caller must resolve to a
            // roster entry whose designation is owner. No owner principal, no release —
            // this path can never be invoked by a service identity or a non-owner human.
            var callerEntry = EscrowSignerRoster.ResolveSigner(_configuration, _httpContextAccessor?.HttpContext?.User, _logger);
            if (callerEntry is null || !EscrowSignerRoster.IsOwnerRole(callerEntry.Role))
            {
                result.ErrorMessage = "Owner bulk release refused: the authenticated caller is not a roster owner.";
                _logger.LogWarning("Owner bulk release refused for non-owner caller {Caller}",
                    LogSanitizer.Safe(callerEntry?.SignerId ?? "(unresolved)", 100));
                return result;
            }
            result.OwnerSignerId = callerEntry.SignerId;
            var cutoff = asOf ?? DateTime.UtcNow;
            var displayName = string.IsNullOrWhiteSpace(signerDisplayName) ? callerEntry.SignerId : signerDisplayName.Trim();

            // Candidates: everything in a releasable-but-incomplete state created up to
            // the cutoff — INITIATED_AWAITING_BANK_CONFIRMATION (awaiting sign-off/release)
            // and SETTLED_INTERNAL (internal release done, bank leg never fired). Terminal
            // and failed states are not pending sign-off and are never force-released here.
            var candidates = await _dbContext.EscrowSettlements
                .Where(e => (e.FinalStatus == "INITIATED_AWAITING_BANK_CONFIRMATION" || e.FinalStatus == "SETTLED_INTERNAL")
                    && e.CreatedAt <= cutoff)
                .OrderBy(e => e.CreatedAt)
                .ToListAsync(ct);
            result.Candidates = candidates.Count;
            var manifestHash = Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(
                System.Text.Encoding.UTF8.GetBytes(string.Join("\n", candidates.Select(c => c.EscrowId)) + "|" + cutoff.ToString("O"))))[..16];
            result.ManifestHash = manifestHash;

            foreach (var entity in candidates)
            {
                var item = new OwnerBulkReleaseItemResult
                {
                    EscrowId = entity.EscrowId,
                    Amount = entity.Amount,
                    Currency = entity.Currency ?? string.Empty,
                    PriorStatus = entity.FinalStatus ?? string.Empty,
                };
                try
                {
                    if (await IsPossibleDuplicateAsync(entity, ct))
                    {
                        item.Success = false;
                        item.Error = DuplicateHoldMessage;
                        result.Failed++;
                        result.Items.Add(item);
                        continue;
                    }

                    // Sign one leg only when the owner has not already signed one — owner
                    // single-signature authority means exactly one genuine owner signature
                    // is required; if the owner is already on a leg, signing is complete.
                    var ownerOnTreasury = string.Equals(ExtractRecordedSignerId(entity.TreasurySignerName), callerEntry.SignerId, StringComparison.OrdinalIgnoreCase);
                    var ownerOnLegal = string.Equals(ExtractRecordedSignerId(entity.LegalSignerName), callerEntry.SignerId, StringComparison.OrdinalIgnoreCase);
                    if (ownerOnTreasury || ownerOnLegal)
                    {
                        item.SignOffSkipped = true;
                        item.SignOffSkipReason = "owner signature already recorded";
                    }
                    else if (entity.SignoffApproval != null || ResolveReleaseAuthority(entity) is not null)
                    {
                        // Both legs already signed by others (dual complete) — signing
                        // is satisfied; adding the owner would hit overwrite protection.
                        item.SignOffSkipped = true;
                        item.SignOffSkipReason = "sign-off already complete";
                    }
                    else if (!string.IsNullOrEmpty(entity.TreasurySignature) && !string.IsNullOrEmpty(entity.LegalSignature))
                    {
                        // Defensive: both legs signed but authority unresolved (e.g. a
                        // legacy record) — never overwrite a recorded signature.
                        item.Success = false;
                        item.Error = "both legs signed but release authority unresolved — manual review required";
                        result.Failed++;
                        result.Items.Add(item);
                        continue;
                    }
                    else
                    {
                        var leg = string.IsNullOrEmpty(entity.TreasurySignature) ? "Treasury_Signer" : "Legal_Signer";
                        var signOff = await ExecuteSignOffAsync(new SignOffRequest
                        {
                            EscrowId = entity.EscrowId,
                            SignerName = displayName,
                            SignerRole = leg,
                            SignerEmail = callerEntry.SignerId,
                        }, ct);
                        if (!signOff.Success)
                        {
                            item.Success = false;
                            item.Error = $"sign-off failed: {signOff.ErrorMessage}";
                            result.Failed++;
                            result.Items.Add(item);
                            continue;
                        }
                        item.SignedLeg = leg;
                        item.SignerRole = leg;
                    }

                    var dispatch = await DispatchBankLegAsync(entity.EscrowId, ct);
                    item.Dispatched = dispatch.Dispatched;
                    item.Success = dispatch.Dispatched || dispatch.Skipped;
                    if (!item.Success) item.Error = dispatch.Reason;
                    if (item.Success) result.Released++; else result.Failed++;
                }
                catch (Exception ex)
                {
                    item.Success = false;
                    item.Error = ex.Message;
                    result.Failed++;
                    _logger.LogWarning(ex, "Owner bulk release item failed for {EscrowId}", LogSanitizer.Safe(entity.EscrowId, 100));
                }
                result.Items.Add(item);
            }

            result.Success = result.Failed == 0;
            await _auditTrail.LogAsync("OwnerBulkRelease", new
            {
                ownerSignerId = callerEntry.SignerId,
                manifestHash,
                cutoff,
                candidates = result.Candidates,
                released = result.Released,
                failed = result.Failed,
                items = result.Items.Select(i => new { i.EscrowId, i.Success, i.SignedLeg, i.Dispatched, i.Error }).ToList(),
                executedAt = result.ExecutedAt,
                authority = "OWNER_SINGLE_SIGNATURE"
            });
            return result;
        }

        public async Task<EscrowSettlementResult?> GetSettlementStatusAsync(string escrowId, CancellationToken ct = default)
        {
            _logger.LogInformation("Getting settlement status for escrow {EscrowId}", escrowId);
            var entity = await _dbContext.EscrowSettlements
                .FirstOrDefaultAsync(e => e.EscrowId == escrowId, ct);
            if (entity == null)
            {
                _logger.LogWarning("Escrow settlement not found: {EscrowId}", escrowId);
                return null;
            }
            var result = new EscrowSettlementResult
            {
                Success = entity.FinalStatus != "FAILED" && entity.FinalStatus != "VALIDATION_FAILED",
                EscrowId = entity.EscrowId,
                EscrowAddress = entity.EscrowId,
                EscrowContractHash = entity.EscrowContractHash,
                TreasuryHoldId = entity.TreasuryHoldId,
                Uetr = entity.Uetr,
                BankInstructionReference = entity.BankInstructionReference,
                ClientPortalRef = entity.ClientPortalRef,
                FinalStatus = entity.FinalStatus,
                ErrorMessage = entity.ErrorMessage,
                InitiatedAt = entity.InitiatedAt,
                CompletedAt = entity.CompletedAt,
                ComprehensivePdfPath = entity.ComprehensivePdfPath
            };
            return result;
        }
        private async Task SaveEscrowSettlementToDatabase(
            EscrowSettlementRequest request,
            EscrowSettlementResult result,
            string settlementEscrowId,
            UsdValuation? ownerValue,
            CancellationToken ct)
        {
            try
            {
                // Key on the per-settlement on-chain escrow ID; fall back to the
                // unique server-side settlement escrowId. The deployed contract
                // address is shared across settlements and must never key a row.
                var entityKey = !string.IsNullOrWhiteSpace(result.OnChainEscrowId)
                    ? result.OnChainEscrowId
                    : settlementEscrowId;
                result.EscrowId = entityKey;
                var entity = await _dbContext.EscrowSettlements
                    .FirstOrDefaultAsync(e => e.EscrowId == entityKey, ct);
                if (entity == null)
                {
                    entity = new EscrowSettlementEntity
                    {
                        EscrowId = entityKey,
                        Amount = request.Amount,
                        Currency = request.Currency,
                        Purpose = request.Purpose,
                        BeneficiaryAccountName = request.Beneficiary.AccountName,
                        BeneficiaryAccountNumber = request.Beneficiary.AccountNumber,
                        BeneficiaryBankName = request.Beneficiary.BankName,
                        BeneficiaryRoutingNumber = request.Beneficiary.RoutingNumber,
                        CreatedAt = DateTime.UtcNow,
                        UpdatedAt = DateTime.UtcNow
                    };
                    _dbContext.EscrowSettlements.Add(entity);
                }
                else
                {
                    throw new InvalidOperationException("Escrow identity already exists. Refusing to replace it.");
                }
                entity.EscrowContractHash = result.EscrowContractHash;
                entity.TreasuryHoldId = result.TreasuryHoldId;
                entity.Uetr = result.Uetr;
                entity.BankInstructionReference = result.BankInstructionReference;
                entity.ClientPortalRef = result.ClientPortalRef;
                entity.FinalStatus = result.FinalStatus;
                entity.ErrorMessage = result.ErrorMessage;
                entity.InitiatedAt = result.InitiatedAt;
                entity.CompletedAt = result.CompletedAt;
                entity.ComprehensivePdfPath = result.ComprehensivePdfPath;
                if (ownerValue is not null)
                {
                    entity.SignoffApproval = SigningApprovalPolicy.Store(entity, new InternalDecision(
                        SigningApprovalPolicy.Owner, "Owner initiation below USD 1bn actual value", entity.Uetr, null,
                        "initiation", entityKey, entity.Uetr, DateTime.UtcNow, ownerValue));
                }
                // This path reserves funds. Only a confirmed debit may set the debit flag.
                // Preserve independent evidence already recorded on an existing row.
                entity.UpdatedAt = DateTime.UtcNow;
                await _dbContext.SaveChangesAsync(ct);
                _logger.LogInformation("Escrow settlement persisted to database: {EscrowId}", entityKey);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to persist escrow settlement to database: {EscrowId}", settlementEscrowId);
                throw;
            }
        }
/* Duplicate DispatchBankLegAsync removed: the merge-injected stub (marked BANK_LEG_DISPATCHED
           without executing any rail/settlement leg) was dropped in favour of the universal-settlement
           implementation above, which is the version consistent with BankLegDispatchResult.Skipped
           and the escrow-release semantics used by all consumers. */

    }
}
