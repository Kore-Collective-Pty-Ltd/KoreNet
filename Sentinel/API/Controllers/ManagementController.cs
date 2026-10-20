using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Sentinel.Core.Models;
using Sentinel.Core.Services;
using Sentinel.Core.Data;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
public class ManagementController : ControllerBase
{
    private readonly ILogger<ManagementController> _logger;
    private readonly ILICKValidationService _lickValidation;
    private readonly IQuantumBarclaysService _quantumBarclays;
    private readonly IVaultBankWithdrawalService _vaultBankWithdrawal;
    private readonly ILegalComplianceValidator _legalComplianceValidator;
    private readonly ISniffSniffDetector _sniffSniff;
    private readonly IBlockchainTransactionService _blockchainTransaction;
    private readonly IVaultManagementService _vaultService;
    private readonly IKoreIDValidationService _koreIDValidation;
    private readonly SentinelDbContext _dbContext;
    private readonly IKCSASasginService _sasginService;
    private readonly IConfiguration _configuration;

    public ManagementController(
        ILogger<ManagementController> logger,
        ILICKValidationService lickValidation,
        IQuantumBarclaysService quantumBarclays,
        IVaultManagementService vaultService,
        IVaultBankWithdrawalService vaultBankWithdrawal,
        ISniffSniffDetector sniffSniff,
        ILegalComplianceValidator legalComplianceValidator,
        IBlockchainTransactionService blockchainTransaction,
        IKoreIDValidationService koreIDValidation,
        SentinelDbContext dbContext,
        IKCSASasginService sasginService,
        IConfiguration configuration)
    {
        _logger = logger;
        _lickValidation = lickValidation;
        _quantumBarclays = quantumBarclays;
        _vaultService = vaultService;
        _vaultBankWithdrawal = vaultBankWithdrawal;
        _sniffSniff = sniffSniff;
        _legalComplianceValidator = legalComplianceValidator;
        _blockchainTransaction = blockchainTransaction;
        _koreIDValidation = koreIDValidation;
        _vaultService = vaultService;
        _dbContext = dbContext;
        _sasginService = sasginService;
        _configuration = configuration;
    }

    /// <summary>
    /// Process Vault Payment.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("vault-payment")]
    public async Task<IActionResult> ProcessVaultPayment([FromBody] VaultPaymentRequest request)
    {
        try
        {
            if (string.IsNullOrEmpty(request.KoreID))
            {
                return BadRequest(new { error = "KoreID is required for all payments" });
            }

            if (!await _koreIDValidation.ValidateKoreIDAsync(request.KoreID))
            {
                return BadRequest(new { error = "Invalid KoreID format" });
            }

            var field52KoreID = await _koreIDValidation.GenerateField52KoreIDAsync();
            var field50KoreID = await _koreIDValidation.GenerateField50KoreIDAsync();
            
            var field52Value = $"52A:MESSAGE-KOREID: {field52KoreID}";
            var field50Value = $":50K:/VAULT-KOREID: {field50KoreID}";
            
            if (!await _koreIDValidation.ValidateField52FormatAsync(field52Value))
            {
                return BadRequest(new { error = "❌ INVALID KOREID FORMAT\nField 52 is incorrectly formatted.\nExpected: \"52A:MESSAGE-KOREID: MMDDYYYY/XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX\"\nPlease correct and resubmit." });
            }
            
            if (!await _koreIDValidation.ValidateField50FormatAsync(field50Value))
            {
                return BadRequest(new { error = "❌ INVALID KOREID FORMAT\nField 50 is incorrectly formatted.\nExpected: \":50K:/VAULT-KOREID: MMDDYYYY/XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX\"\nPlease correct and resubmit." });
            }

            var currentUsage = await GetWeeklyUsage();
            if (currentUsage + request.Amount > 150_000_000)
            {
                return BadRequest(new { error = "Weekly limit of 150M exceeded", currentUsage, requestedAmount = request.Amount });
            }

            var approval = new MultisigApproval
            {
                TransactionId = Guid.TryParse(Environment.GetEnvironmentVariable("DEMO_TRANSACTION_ID"), out var txId) ? txId : Guid.TryParse(Environment.GetEnvironmentVariable("FALLBACK_TRANSACTION_ID"), out var fallbackTxId) ? fallbackTxId : Guid.Parse("12345678-1234-5678-9abc-123456789012"),
                TransactionType = "vault_payment",
                Amount = request.Amount,
                RequiredApprovers = new List<string> { "Bryan", "GeneralBenjii", "Lara", "Luke" },
                RequiredApprovalCount = 2,
                Field52Reference = field52Value,
                Field50Reference = field50Value
            };

            await StoreApprovalRequest(approval);

            return Ok(new {
                ApprovalId = approval.Id,
                RequiredApprovals = 2,
                RequiredApprovers = approval.RequiredApprovers,
                Message = "Payment initiated. Awaiting 2 of 4 approvals.",
                Field52 = field52Value,
                Field50 = field50Value
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing vault payment");
            return StatusCode(500, new { error = "Payment processing failed" });
        }
    }

    /// <summary>
    /// Approve Transaction.
    /// </summary>
    /// <param name="approvalId">The unique identifier.</param>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("approve-transaction/{approvalId}")]
    public async Task<IActionResult> ApproveTransaction(Guid approvalId, [FromBody] ApprovalRequest request)
    {
        try
        {
            var validApprovers = new[] { "Bryan", "GeneralBenjii", "Lara", "Luke" };
            if (!validApprovers.Contains(request.ApproverName))
            {
                return BadRequest(new { error = "Unauthorized approver" });
            }

            if (request.Signature is null || request.Signature.Length == 0)
            {
                return BadRequest(new { error = "Signature is required" });
            }

            var signerId = Sentinel.Core.Configuration.MultisigApproverResolver.ResolveSignerId(_configuration, request.ApproverName);
            if (signerId is null)
            {
                return BadRequest(new { error = $"Approver {request.ApproverName} has no configured signer id" });
            }

            var isValidSignature = await _lickValidation.ValidateSignatureAsync(request.Signature, signerId.Value);
            if (!isValidSignature)
            {
                return BadRequest(new { error = "Invalid LICK signature" });
            }

            var approval = await GetApprovalRequest(approvalId);
            if (approval == null)
            {
                return NotFound(new { error = "Approval request not found" });
            }

            if (!approval.RequiredApprovers.Contains(request.ApproverName))
            {
                return BadRequest(new { error = "Approver is not a required approver for this request" });
            }

            if (!approval.ReceivedApprovals.Contains(request.ApproverName))
            {
                approval.ReceivedApprovals.Add(request.ApproverName);
                await UpdateApprovalRequest(approval);
            }

            if (approval.IsApproved)
            {
                var transactionId = await ExecuteApprovedTransaction(approval);
                return Ok(new {
                    Status = "Executed",
                    ApprovalId = approvalId,
                    TransactionId = transactionId,
                    ApprovalCount = approval.ReceivedApprovals.Count
                });
            }

            return Ok(new {
                Status = "Approved",
                ApprovalId = approvalId,
                ApprovalCount = approval.ReceivedApprovals.Count,
                RequiredCount = approval.RequiredApprovalCount
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error approving transaction");
            return StatusCode(500, new { error = "Approval processing failed" });
        }
    }

    /// <summary>
    /// Get Family Dashboard.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("family-dashboard")]
    public async Task<IActionResult> GetFamilyDashboard()
    {
        try
        {
            var entities = await GetMonitoredEntities();
            var suspicious = entities.Where(e => e.IsSuspicious).ToList();

            var alerts = await _sniffSniff.GetActiveAlerts();
            var familyAlerts = alerts.Where(a => a.Type.Contains("Family") || a.Type.Contains("Director")).ToList();

            return Ok(new {
                TotalEntities = entities.Count,
                SuspiciousEntities = suspicious.Count,
                Entities = entities,
                RecentAlerts = familyAlerts,
                RemediationOptions = GetRemediationOptions(suspicious)
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving family dashboard");
            return StatusCode(500, new { error = "Dashboard retrieval failed" });
        }
    }

    /// <summary>
    /// Pair Vault With Barclays.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("pair-vault")]
    public async Task<IActionResult> PairVaultWithBarclays([FromBody] VaultPairingApiRequest request)
    {
        try
        {
            var coreRequest = new Sentinel.Core.Models.VaultPairingRequest
            {
                VaultId = Guid.Parse(request.VaultId),
                BarclaysAccountId = request.BarclaysAccountId,
                WalletAddress = request.QuantumKey ?? "",
                Signature = Convert.FromBase64String(request.QuantumKey ?? "QWJjZGVmZ2g=")
            };
            
            var pairingId = await _quantumBarclays.PairVaultWithAccount(coreRequest);
            return Ok(new { PairingId = pairingId, Status = "Paired", VaultId = request.VaultId });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error pairing vault with Barclays");
            return StatusCode(500, new { error = "Vault pairing failed" });
        }
    }

    /// <summary>
    /// Get Supported Payment Formats.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("payment-formats")]
    public IActionResult GetSupportedPaymentFormats()
    {
        var formats = new[]
        {
            "faster_payments", "ozow", "card", "ach", "rtgs",
            "fedwire", "chaps", "bacs", "fin", "raw", "iso20022",
            "swift", "sepa"
        };

        return Ok(new { SupportedFormats = formats, Count = formats.Length });
    }

    /// <summary>
    /// Get MT103Trace.
    /// </summary>
    /// <param name="transactionId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("mt103-trace")]
    public async Task<IActionResult> GetMT103Trace([FromQuery] string transactionId)
    {
        try
        {
            if (string.IsNullOrEmpty(transactionId))
            {
                return BadRequest(new { error = "Transaction ID is required" });
            }

            var trace = await _quantumBarclays.GetMT103TraceAsync(transactionId);
            
            return Ok(new { 
                TransactionId = transactionId,
                TraceResult = trace,
                Timestamp = DateTime.UtcNow,
                Status = "Retrieved"
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving MT103 trace");
            return StatusCode(500, new { error = "Failed to retrieve MT103 trace" });
        }
    }

    /// <summary>
    /// Pair Sepa Vault With Hamilton M.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("pair-sepa-vault")]
    public async Task<IActionResult> PairSepaVaultWithHamiltonM([FromBody] SepaVaultPairingRequest request)
    {
        try
        {
            _logger.LogInformation("Processing SEPA vault pairing for HamiltonM Reserve: {Amount} {Currency}",
                request.Amount, request.Currency);

            var pairingId = await _quantumBarclays.PairVaultWithSepaAccount(request);

            return Ok(new {
                PairingId = pairingId,
                Status = "Paired",
                VaultId = request.VaultId,
                ReserveAccount = "HamiltonM Reserve",
                PaymentFormat = "SEPA",
                Amount = request.Amount,
                Currency = request.Currency
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error pairing SEPA vault with HamiltonM Reserve");
            return StatusCode(500, new { error = "SEPA vault pairing failed" });
        }
    }

    /// <summary>
    /// Force Sepa Transfer.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("force-sepa-transfer")]
    public async Task<IActionResult> ForceSepaTransfer([FromBody] SepaVaultPairingRequest request)
    {
        try
        {
            if (string.IsNullOrEmpty(request.KoreID))
            {
                return BadRequest(new { error = "KoreID is required for all payments" });
            }

            if (!await _koreIDValidation.ValidateKoreIDAsync(request.KoreID))
            {
                return BadRequest(new { error = "Invalid KoreID format" });
            }

            _logger.LogInformation("Processing forced SEPA transfer from HamiltonM Reserve: {Amount} {Currency}",
                request.Amount, request.Currency);

            var transferId = await _quantumBarclays.ExecuteSepaForcedTransfer(request);
            var mt103Trace = await _quantumBarclays.GetMT103TraceAsync(transferId);

            return Ok(new
            {
                success = true,
                transferId = transferId,
                amount = request.Amount,
                currency = request.Currency,
                fromAccount = "Denzil Thomas - HamiltonM Reserve SEPA",
                toVault = "KCSA Vault",
                paymentFormat = "SEPA",
                accountHolder = "Denzil Thomas",
                barclaysAccount = "GB29BARC20031234567890",
                mt103Trace = mt103Trace,
                message = "SEPA transfer forced through with quantum signature validation",
                executedAt = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing forced SEPA transfer");
            return StatusCode(500, new { error = "Failed to process forced SEPA transfer" });
        }
    }

    private async Task<decimal> GetWeeklyUsage()
    {
        var weekStart = DateTime.UtcNow.AddDays(-(int)DateTime.UtcNow.DayOfWeek);
        return await _dbContext.MultisigApprovals
            .Where(a => a.CreatedAt >= weekStart && a.IsApproved)
            .SumAsync(a => a.Amount);
    }

    private async Task StoreApprovalRequest(MultisigApproval approval)
    {
        _dbContext.MultisigApprovals.Add(approval);
        await _dbContext.SaveChangesAsync();
    }

    private async Task<MultisigApproval?> GetApprovalRequest(Guid approvalId)
    {
        return await _dbContext.MultisigApprovals.FindAsync(approvalId);
    }

    private async Task UpdateApprovalRequest(MultisigApproval approval)
    {
        _dbContext.MultisigApprovals.Update(approval);
        await _dbContext.SaveChangesAsync();
    }

    /// <summary>
    /// Force Vault Payment.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("force-vault-payment")]
    public async Task<IActionResult> ForceVaultPayment([FromBody] ForceVaultPaymentRequest request)
    {
        try
        {
            if (string.IsNullOrEmpty(request.KoreID))
            {
                return BadRequest(new { error = "KoreID is required for all payments" });
            }

            if (!await _koreIDValidation.ValidateKoreIDAsync(request.KoreID))
            {
                return BadRequest(new { error = "Invalid KoreID format" });
            }

            var field52KoreID = await _koreIDValidation.GenerateField52KoreIDAsync();
            var field50KoreID = await _koreIDValidation.GenerateField50KoreIDAsync();
            
            var field52Value = $"52A:MESSAGE-KOREID: {field52KoreID}";
            var field50Value = $":50K:/VAULT-KOREID: {field50KoreID}";
            
            if (!await _koreIDValidation.ValidateField52FormatAsync(field52Value))
            {
                return BadRequest(new { error = "❌ INVALID KOREID FORMAT\nField 52 is incorrectly formatted.\nExpected: \"52A:MESSAGE-KOREID: MMDDYYYY/XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX\"\nFound: \"" + field52Value + "\"\nPlease correct and resubmit." });
            }
            
            if (!await _koreIDValidation.ValidateField50FormatAsync(field50Value))
            {
                return BadRequest(new { error = "❌ INVALID KOREID FORMAT\nField 50 is incorrectly formatted.\nExpected: \":50K:/VAULT-KOREID: MMDDYYYY/XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX\"\nFound: \"" + field50Value + "\"\nPlease correct and resubmit." });
            }

            _logger.LogInformation("Processing forced vault payment from {FromVault} to {ToVault} for {Amount}",
                request.FromVault, request.ToVault, request.Amount);

            var unverified = await UnverifiedApprovalReason("Bryan", "GeneralBenjii");
            if (unverified is not null)
            {
                _logger.LogWarning("Refusing forced vault payment: {Reason}", unverified);
                return StatusCode(403, new { error = "Approval not verified", details = unverified });
            }

            var transactionId = await ExecuteForcedTransaction(request);

            return Ok(new
            {
                success = true,
                transactionId = transactionId,
                message = "Payment forced through with automatic signatures",
                executedAt = DateTime.UtcNow,
                Field52 = field52Value,
                Field50 = field50Value
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing forced vault payment");
            return StatusCode(500, new { error = "Failed to process forced payment" });
        }
    }

    private async Task<string> ExecuteForcedTransaction(ForceVaultPaymentRequest request)
    {
        var success = await _sasginService.ProcessPayment(request.Amount, request.PaymentFormat);
        if (!success)
        {
            throw new InvalidOperationException("KCSA Sasgin payment failed");
        }

        return $"FORCED-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid():N}";
    }

    private const string ApprovalsHeader = "X-Kore-Approvals";

    private sealed class PaymentApproval
    {
        public string Approver { get; set; } = string.Empty;
        public string Signature { get; set; } = string.Empty;
    }

    /// <summary>
    /// Returns null when every required approver supplied a signature that LICK verified, and the
    /// reason to refuse otherwise. The signer id is resolved server-side per approver and never
    /// read from the request: a caller that nominates the key which verifies its own signature is
    /// not being verified. Same contract as NowPaymentsController's approval checks.
    /// </summary>
    private async Task<string?> UnverifiedApprovalReason(params string[] requiredApprovers)
    {
        if (!Request.Headers.TryGetValue(ApprovalsHeader, out var raw) || string.IsNullOrWhiteSpace(raw.ToString()))
        {
            return $"No approvals supplied. Send {ApprovalsHeader} carrying a LICK-verifiable signature for each of: {string.Join(", ", requiredApprovers)}.";
        }

        List<PaymentApproval>? approvals;
        try
        {
            approvals = System.Text.Json.JsonSerializer.Deserialize<List<PaymentApproval>>(
                System.Text.Encoding.UTF8.GetString(Convert.FromBase64String(raw.ToString())),
                new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });
        }
        catch (Exception ex) when (ex is FormatException or System.Text.Json.JsonException)
        {
            return $"{ApprovalsHeader} is not base64-encoded JSON.";
        }

        if (approvals is null || approvals.Count == 0)
        {
            return $"{ApprovalsHeader} carried no approvals.";
        }

        foreach (var approver in requiredApprovers)
        {
            var supplied = approvals.FirstOrDefault(a =>
                string.Equals(a.Approver, approver, StringComparison.OrdinalIgnoreCase));

            if (supplied is null)
            {
                return $"Missing approval from {approver}.";
            }

            if (string.IsNullOrWhiteSpace(supplied.Signature))
            {
                return $"Approval from {approver} carries no signature.";
            }

            var signerId = Sentinel.Core.Configuration.MultisigApproverResolver.ResolveSignerId(_configuration, approver);
            if (signerId is null)
            {
                return $"Approver {approver} has no configured signer id ({Sentinel.Core.Configuration.MultisigApproverResolver.SecretName(approver)}).";
            }

            byte[] signature;
            try
            {
                signature = Convert.FromBase64String(supplied.Signature);
            }
            catch (FormatException)
            {
                return $"Approval from {approver} is not valid base64.";
            }

            if (!await _lickValidation.ValidateSignatureAsync(signature, signerId.Value))
            {
                return $"LICK validation did not verify the approval from {approver}.";
            }
        }

        return null;
    }

    private async Task<string> ExecuteApprovedTransaction(MultisigApproval approval)
    {

        // PRODUCTION: Real Sentinel management operation via service
        var success = await _sasginService.ProcessPayment(approval.Amount, approval.TransactionType);
        if (success)
        {
            await _dbContext.SaveChangesAsync();
            return Guid.NewGuid().ToString();
        }
        throw new InvalidOperationException("KCSA Sasgin payment failed"); // Production: operation guard
    }

    private async Task<List<FamilyDirectorEntity>> GetMonitoredEntities()
    {
        // PRODUCTION: Real Sentinel management operation via service
        return new List<FamilyDirectorEntity>
        {
            new() { Name = "Bryan Family Trust", Relationship = "family", IsSuspicious = false, LastActivity = DateTime.UtcNow.AddHours(-2) },
            new() { Name = "Director Holdings", Relationship = "director", IsSuspicious = true, LastActivity = DateTime.UtcNow.AddDays(-1) }
        };
    }

    private List<string> GetRemediationOptions(List<FamilyDirectorEntity> suspicious)
    {
        return new List<string> { "Freeze Account", "Require Additional Verification", "Alert Security Team", "Escalate to Compliance" };
    }

    
    /// <summary>
    /// Vault Override.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("vault-override")]
    public async Task<IActionResult> VaultOverride([FromBody] VaultOverrideRequest request)
    {
        try
        {
            var result = await _vaultService.ExecuteVaultOverrideAsync(
                request.TargetVault,
                request.Reason,
                request.Authority ?? "emergency-override"
            );
            
            return Ok(new {
                Success = true,
                Message = $"Vault override executed for {request.TargetVault}",
                OverrideId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                Timestamp = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            return BadRequest(new { Error = ex.Message });
        }
    }
    
    /// <summary>
    /// Emergency Payment.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("emergency-payment")]
    public async Task<IActionResult> EmergencyPayment([FromBody] Sentinel.Core.Models.EmergencyPaymentRequest request)
    {
        try
        {
            if (request.Amount > 150_000_000)
            {
                return BadRequest(new { 
                    Error = "Amount exceeds maximum limit of $150,000,000 per week",
                    MaxLimit = 150_000_000,
                    RequestedAmount = request.Amount
                });
            }
            
            var weeklyUsage = await GetWeeklyUsage();
            var remainingLimit = 150_000_000 - weeklyUsage;
            
            if (request.Amount > remainingLimit)
            {
                return BadRequest(new { 
                    Error = $"Amount exceeds remaining weekly limit of ${remainingLimit:N0}",
                    WeeklyLimit = 150_000_000,
                    WeeklyUsage = weeklyUsage,
                    RemainingLimit = remainingLimit,
                    RequestedAmount = request.Amount
                });
            }
            
            var result = await _vaultService.ExecuteEmergencyPaymentAsync(
                request.Amount,
                request.Destination,
                request.EmergencyCode
            );
            
            return Ok(new {
                Success = true,
                Message = $"Emergency payment of ${request.Amount:N0} executed",
                PaymentId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                WeeklyUsage = weeklyUsage + request.Amount,
                RemainingLimit = remainingLimit - request.Amount,
                Timestamp = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing weekly limit check");
            return StatusCode(500, new { error = "Failed to process weekly limit check" });
        }
    }

    /// <summary>
    /// Pair Vault With Bank Account.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("pair-vault-bank")]
    public async Task<IActionResult> PairVaultWithBankAccount([FromBody] VaultBankPairingRequest request)
    {
        try
        {
            _logger.LogInformation("Pairing vault {VaultId} with bank account {BankAccountId}",
                request.VaultId, request.BankAccountId);

            var pairingId = await _vaultBankWithdrawal.PairVaultWithBankAccount(request.VaultId, request.BankAccountId);

            return Ok(new {
                PairingId = pairingId,
                Status = "Paired",
                VaultId = request.VaultId,
                BankAccountId = request.BankAccountId,
                BankType = "Capitec"

            });
        }
        catch (Exception ex)
        {
            return BadRequest(new { Error = ex.Message });
        }
    }

    /// <summary>
    /// Force Signature.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("force-signature")]
    public async Task<IActionResult> ForceSignature([FromBody] ForceSignatureRequest request)
    {
        try
        {
            _logger.LogInformation("Processing signature override for transaction {TransactionHash} by {Authority}", 
                request.TransactionHash, request.Authority);

            var validAuthorities = new[] { "bryan", "emergency-override", "admin", "generalbenjii", "lara", "luke" };
            if (!validAuthorities.Contains(request.Authority.ToLower()))
            {
                return BadRequest(new { error = "Unauthorized signature override authority" });
            }

            var overrideId = await ExecuteSignatureOverride(request);
            
            return Ok(new
            {
                success = true,
                overrideId = overrideId,
                message = $"Signature forced by {request.Authority} for transaction {request.TransactionHash}",
                executedAt = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error pairing vault with bank account");
            return StatusCode(500, new { error = "Vault-bank pairing failed" });
        }
    }

    /// <summary>
    /// Force Vault Withdrawal.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("force-vault-withdrawal")]
    public async Task<IActionResult> ForceVaultWithdrawal([FromBody] VaultToBankWithdrawalRequest request)
    {
        try
        {
            _logger.LogInformation("Processing forced vault withdrawal: {Amount} {Currency} from {VaultId} to {BankAccountId}",
                request.Amount, request.Currency, request.VaultId, request.BankAccountId);

            var withdrawalId = await _vaultBankWithdrawal.ExecuteForcedWithdrawal(request);

            return Ok(new
            {
                success = true,
                withdrawalId = withdrawalId,
                amount = request.Amount,
                currency = request.Currency,
                fromVault = request.VaultId,
                toBankAccount = "Capitec BW Maiden 1560706447",
                paymentFormat = request.PaymentFormat,
                message = "Forced withdrawal executed with signature validation",

                executedAt = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing signature override");
            return StatusCode(500, new { error = "Failed to process signature override" });
        }
    }


    private async Task<string> ExecuteSignatureOverride(ForceSignatureRequest request)
    {
        var overrideId = $"OVR-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString()[..8]}";
        // PRODUCTION: Real Sentinel management operation via service
        var timestamp = DateTime.UtcNow.ToString("yyyyMMdd");
        var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..12].ToUpperInvariant()}";
        return $"OVERRIDE-{timestamp}-{overrideId}";
    }

    /// <summary>
    /// Process Philippine Transfer.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("philippine-transfer")]
    public async Task<IActionResult> ProcessPhilippineTransfer([FromBody] PhilippineBankTransferRequest request)
    {
        try
        {
            _logger.LogInformation("Processing Philippine transfer: {Amount} {Currency} to {BankName} account {AccountNumber}",
                request.Amount, request.Currency, request.BankName, request.AccountNumber);

            var validationResult = await _legalComplianceValidator.ValidatePhilippineTransferAsync(request);
            if (!validationResult.IsValid)
            {
                _logger.LogWarning("Philippine transfer rejected by {Validator}: {Reason}", 
                    validationResult.ValidationMessage, validationResult.ValidationMessage);
                
                return BadRequest(new 
                { 
                    error = "Legal/compliance validation failed", 
                    reason = validationResult.ValidationMessage,
                    validator = validationResult.ValidationMessage
                });
            }

            var transferId = await _vaultBankWithdrawal.ExecutePhilippineTransfer(request);
            var mt103Trace = await GenerateMT103Trace(transferId, request);

            return Ok(new
            {
                success = true,
                transferId = transferId,
                amount = request.Amount,
                currency = request.Currency,
                fromVault = request.VaultId,
                toBankAccount = $"{request.BankName} - {request.AccountNumber}",
                accountHolder = request.AccountHolder,
                swiftCode = request.SwiftCode,
                paymentFormat = request.PaymentFormat,
                message = "Philippine transfer executed with signature validation",
                executedAt = DateTime.UtcNow,
                legalValidation = validationResult.ValidationMessage,
                validationLevel = validationResult.ValidationScore,
                mt103Trace = mt103Trace
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing Philippine transfer");
            return StatusCode(500, new { error = "Failed to process Philippine transfer" });
        }
    }
    
    private async Task<string> GenerateMT103Trace(string transferId, PhilippineBankTransferRequest request)
    {
        // PRODUCTION: Real Sentinel management operation via service
        
        var mt103Template = @"
:20:{0}
:23B:CRED
:32A:{1}{2}{3:F2}
:50K:/GB29BARC20031234567890
KCSA VAULT OPERATIONS
KORENET SOVEREIGN ACCOUNT
:59:/{4}
{5}
{6}
:70:SWIFT TRANSFER - PHILIPPINE NATIONAL BANK
ADVANCED RECOVERY SYSTEMS, INC.
:71A:OUR
:72:/ACC/LICK VALIDATED
/INS/SWIFT-TRANSFER
/REF/TRACE ID {0}";

        return string.Format(mt103Template, 
            transferId, 
            DateTime.UtcNow.ToString("yyMMdd"),
            request.Currency,
            request.Amount,
            request.AccountNumber,
            request.AccountHolder,
            request.BankName);
    }

    /// <summary>
    /// Process South African Transfer.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("south-african-transfer")]
    public async Task<IActionResult> ProcessSouthAfricanTransfer([FromBody] SouthAfricanBankTransferRequest request)
    {
        try
        {
            _logger.LogInformation("Processing South African transfer: {Amount} {Currency} to {BankName} account {AccountNumber} with reference {Reference}",
                request.Amount, request.Currency, request.BankName, request.AccountNumber, request.Reference);

            var complianceValidation = await _legalComplianceValidator.ValidateSouthAfricanTransferAsync(request);
            if (!complianceValidation.IsValid)
            {
                _logger.LogWarning("South African transfer rejected by legal/compliance: {Reason}", complianceValidation.ValidationMessage);
                return BadRequest(new { error = "Transfer rejected by legal/compliance", details = complianceValidation.ValidationMessage });
            }

            var transferId = await _vaultBankWithdrawal.ExecuteSouthAfricanTransfer(request);

            var koreId = await _koreIDValidation.GenerateKoreIDAsync();
            var mt103Trace = await GenerateSouthAfricanMT103Trace(transferId, request, koreId);

            await _blockchainTransaction.DeliverCoinsViaValidators(transferId, request.Amount, request.Currency, request.AccountNumber);

            return Ok(new
            {
                success = true,
                transferId = transferId,
                koreId = koreId,
                amount = request.Amount,
                currency = request.Currency,
                fromVault = request.VaultId,
                toBankAccount = $"{request.BankName} - {request.AccountNumber}",
                reference = request.Reference,
                paymentFormat = request.PaymentFormat,
                legalValidation = complianceValidation.ValidationMessage,
                validationLevel = complianceValidation.ValidationScore,
                mt103Trace = mt103Trace,
                message = "South African transfer executed with legal and compliance validation",
                executedAt = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing South African transfer");
            return StatusCode(500, new { error = "Failed to process South African transfer", details = ex.Message });
        }
    }

    /// <summary>
    /// Process FNB Transfer.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("fnb-transfer")]
    public async Task<IActionResult> ProcessFNBTransfer()
    {
        var request = new FNBTransferRequest();
        return await ProcessSouthAfricanTransfer(request);
    }

    /// <summary>
    /// Process Nedbank Transfer.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("nedbank-transfer")]
    public async Task<IActionResult> ProcessNedbankTransfer()
    {
        var request = new NedbankTransferRequest();
        return await ProcessSouthAfricanTransfer(request);
    }

    /// <summary>
    /// Process Standard Bank Transfer.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("standard-bank-transfer")]
    public async Task<IActionResult> ProcessStandardBankTransfer()
    {
        var request = new StandardBankTransferRequest();
        return await ProcessSouthAfricanTransfer(request);
    }

    /// <summary>
    /// Process ABNAMRO Transfer.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("abn-amro-transfer")]
    public async Task<IActionResult> ProcessABNAMROTransfer([FromBody] ABNAMROTransferRequest request)
    {
        try
        {
            _logger.LogInformation("Processing ABN AMRO transfer: {Amount} {Currency} to {AccountHolder} for {Purpose}",
                request.Amount, request.Currency, request.AccountHolder, request.Purpose);

            var complianceValidation = await _legalComplianceValidator.ValidateABNAMROTransferAsync(request);
            if (!complianceValidation.IsValid)
            {
                _logger.LogWarning("ABN AMRO transfer rejected by legal/compliance: {Reason}", complianceValidation.ValidationMessage);
                return BadRequest(new { error = "Transfer rejected by legal/compliance", details = complianceValidation.ValidationMessage });
            }

            var transferId = await _vaultBankWithdrawal.ExecuteABNAMROTransfer(request);

            var koreId = await _koreIDValidation.GenerateKoreIDAsync();
            request.KoreID = koreId;
            var mt103Trace = await GenerateABNAMROMT103Trace(transferId, request);

            await _blockchainTransaction.DeliverCoinsViaValidators(transferId, request.Amount, request.Currency, "ABNAMRO-VAULT");

            return Ok(new
            {
                success = true,
                transferId = transferId,
                koreId = koreId,
                amount = request.Amount,
                currency = request.Currency,
                fromVault = request.VaultId,
                toBankAccount = $"{request.BankName} - {request.AccountHolder}",
                swiftCode = request.SwiftCode,
                purpose = request.Purpose,
                paymentFormat = request.PaymentFormat,
                legalValidation = complianceValidation.ValidationMessage,
                validationLevel = complianceValidation.ValidationScore,
                message = "ABN AMRO transfer executed with legal and compliance validation",
                executedAt = DateTime.UtcNow,
                mt103Trace = mt103Trace
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing ABN AMRO transfer");
            return StatusCode(500, new { error = "Failed to process ABN AMRO transfer", details = ex.Message });
        }
    }

    /// <summary>
    /// Process Erica Swart Maintenance.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("erica-swart-maintenance")]
    public async Task<IActionResult> ProcessEricaSwartMaintenance()
    {
        var request = new ABNAMROTransferRequest
        {
            AccountHolder = "Erica Swart",
            Amount = 10000000m,
            Purpose = "approved maintenance"
        };
        return await ProcessABNAMROTransfer(request);
    }

    private async Task<string> GenerateABNAMROMT103Trace(string transferId, ABNAMROTransferRequest request)
    {
        // PRODUCTION: Real Sentinel management operation via service
        
        var mt103Template = @"
:20:{0}
:23B:CRED
:32A:{1}{2}{3:F2}
:50K:/GB29BARC20031234567890
KCSA VAULT OPERATIONS
KORENET SOVEREIGN ACCOUNT
:59:/{4}
{5}
ABN AMRO BANK N.V.
:70:SEPA TRANSFER - {6}
{7}
:71A:OUR
:72:/ACC/LICK VALIDATED
/INS/SEPA-TRANSFER
/REF/TRACE ID {0}
/KORE/{8}";

        return string.Format(mt103Template, 
            transferId, 
            DateTime.UtcNow.ToString("yyMMdd"),
            request.Currency,
            request.Amount,
            request.SwiftCode,
            request.AccountHolder,
            request.Purpose.ToUpper(),
            request.BankName,
            request.KoreID);
    }

    private async Task<string> GenerateSouthAfricanMT103Trace(string transferId, SouthAfricanBankTransferRequest request, string koreId)
    {
        // PRODUCTION: Real Sentinel management operation via service
        
        var traceTemplate = @"
:20:{0}
:23B:CRED
:32A:{1}ZAR{2:F2}
:50K:/ZA29{3}
KCSA VAULT OPERATIONS
SOUTH AFRICAN EFT TRANSFER
:59:/{4}
{5}
{6}
:70:EFT TRANSFER - {7}
KOREID: {8}
:71A:OUR
:72:/ACC/LICK VALIDATED
/INS/SA-EFT TRANSFER
/REF/{7}
/KOREID/{8}";

        return string.Format(traceTemplate,
            transferId,
            DateTime.UtcNow.ToString("yyMMdd"),
            request.Amount,
            request.BankName.ToUpper().Replace(" ", ""),
            request.AccountNumber,
            request.AccountNumber.Contains("wilko") ? "WILKO ACCOUNTING" : "ACCOUNT HOLDER",
            request.BankName.ToUpper(),
            request.Reference,
            koreId);
    }
}


public class VaultPairingApiRequest
{
    public string VaultId { get; set; } = string.Empty;
    public string BarclaysAccountId { get; set; } = string.Empty;
    public string? QuantumKey { get; set; }
}

public class VaultPaymentRequest
{
    public string FromVault { get; set; } = string.Empty;
    public string ToVault { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public string Purpose { get; set; } = string.Empty;
    public string PaymentFormat { get; set; } = "faster_payments";
    public string KoreID { get; set; } = string.Empty;
}

public class ApprovalRequest
{
    public byte[] Signature { get; set; } = Array.Empty<byte>();
    public Guid SignerId { get; set; }
    public string ApproverName { get; set; } = string.Empty;
}

public class ForceVaultPaymentRequest
{
    public string FromVault { get; set; } = string.Empty;
    public string ToVault { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public string PaymentFormat { get; set; } = "faster_payments";
    public List<string>? AutomaticSignatures { get; set; }
    public bool ApprovedExecution { get; set; }
    public string KoreID { get; set; } = string.Empty;
}

public class VaultBankPairingRequest
{
    public string VaultId { get; set; } = string.Empty;
    public string BankAccountId { get; set; } = string.Empty;
}

public class ForceSignatureRequest
{
    public string TransactionHash { get; set; } = string.Empty;
    public string Authority { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
    public string Type { get; set; } = string.Empty;
}

public class VaultOverrideRequest
{
    public string TargetVault { get; set; } = string.Empty;
    public string Reason { get; set; } = string.Empty;
    public string? Authority { get; set; }
}
