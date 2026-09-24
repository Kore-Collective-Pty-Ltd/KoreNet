using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using Sentinel.Core.Services;
using Sentinel.Core.Models;
using System;
using System.Threading.Tasks;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
public class BPERForcedCreditController : ControllerBase
{
    private readonly ILogger<BPERForcedCreditController> _logger;
    private readonly IVaultBankWithdrawalService _vaultBankWithdrawal;
    private readonly IVaultManagementService _vaultManagement;
    private readonly IKoreIDValidationService _koreIDValidation;

    public BPERForcedCreditController(
        ILogger<BPERForcedCreditController> logger,
        IVaultBankWithdrawalService vaultBankWithdrawal,
        IVaultManagementService vaultManagement,
        IKoreIDValidationService koreIDValidation)
    {
        _logger = logger;
        _vaultBankWithdrawal = vaultBankWithdrawal;
        _vaultManagement = vaultManagement;
        _koreIDValidation = koreIDValidation;
    }

    /// <summary>
    /// Execute Immediate BPER Credit.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("execute-immediate-credit")]
    public async Task<IActionResult> ExecuteImmediateBPERCredit([FromBody] BPERForcedCreditRequest request)
    {
        var transactionId = $"TXN-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString()[..8]}";
        try
        {
            _logger.LogInformation("Processing immediate T+0 forced credit to BPER: {Amount} {Currency} to {Beneficiary}",
                request.Amount, request.Currency, request.Beneficiary);

            if (request.Amount <= 0)
            {
                return BadRequest(new { error = "Amount must be greater than zero" });
            }

            if (string.IsNullOrEmpty(request.IBAN) || !request.IBAN.StartsWith("IT17K0538710703000047263666"))
            {
                return BadRequest(new { error = "Invalid BPER IBAN - must be Stefano's account IT17K0538710703000047263666" });
            }

            if (request.Beneficiary != "RAVERA STEFANO")
            {
                return BadRequest(new { error = "Invalid beneficiary - must be RAVERA STEFANO" });
            }

            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..12].ToUpperInvariant()}";

            var forcedWithdrawalRequest = new VaultToBankWithdrawalRequest
            {
                VaultId = "bper_italy_institutional",
                BankAccountId = "000047263666",
                Amount = request.Amount,
                Currency = request.Currency,
                Signature = new byte[64],
                Reference = $"T+0 FORCED CREDIT - {request.Reference ?? "IMMEDIATE SETTLEMENT"}",
                Priority = "EMERGENCY",
                BypassApproval = true,
                ForceImmediate = true
            };

            var withdrawalId = await _vaultBankWithdrawal.ExecuteForcedWithdrawal(forcedWithdrawalRequest);

            var emergencyPaymentResult = await _vaultManagement.ExecuteEmergencyPaymentAsync(
                request.Amount,
                request.IBAN,
                "BPER_T0_FORCED_CREDIT"
            );

            var creditResult = new
            {
                success = true,
                transactionId = transactionId,
                withdrawalId = withdrawalId,
                emergencyPaymentId = emergencyPaymentResult,
                amount = request.Amount,
                currency = request.Currency,
                beneficiary = request.Beneficiary,
                iban = request.IBAN,
                bankName = "BPER Banca S.p.A.",
                swiftCode = "BPMOIT22XXX",
                bankAddress = "Corso Nazionale n. 252 - La Spezia 19100 - ITALY",
                processingMode = "T+0_IMMEDIATE",
                settlementType = "FORCED_CREDIT",
                executedAt = DateTime.UtcNow,
                status = "EXECUTED_IMMEDIATELY",
                bypassedApprovals = true,
                settlementDelay = "NONE - T+0 IMMEDIATE"
            };

            _logger.LogInformation("BPER forced credit executed successfully: {TransactionId}", transactionId);

            return Ok(creditResult);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing BPER forced credit");
            return StatusCode(500, new { error = "Failed to execute forced credit", details = ex.Message });
        }
    }

    /// <summary>
    /// Emergency Vault To BPER.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("emergency-vault-to-bper")]
    public async Task<IActionResult> EmergencyVaultToBPER([FromBody] EmergencyBPERTransferRequest request)
    {
        try
        {
            _logger.LogInformation("Processing emergency vault to BPER transfer: {Amount} {Currency}",
                request.Amount, request.Currency);

            var emergencyCode = $"BPER_EMERGENCY_{DateTime.UtcNow:yyyyMMddHHmmss}";
            
            var emergencyResult = await _vaultManagement.ExecuteEmergencyPaymentAsync(
                request.Amount,
                "IT17K0538710703000047263666",
                emergencyCode
            );

            var transferResult = new
            {
                success = true,
                emergencyCode = emergencyCode,
                emergencyPaymentId = emergencyResult,
                amount = request.Amount,
                currency = request.Currency,
                destination = "RAVERA STEFANO - BPER Bank",
                iban = "IT17K0538710703000047263666",
                executedAt = DateTime.UtcNow,
                processingMode = "EMERGENCY_IMMEDIATE",
                approvalsBypassed = true,
                settlementRail = "TARGET2_EMERGENCY"
            };

            _logger.LogInformation("Emergency BPER transfer completed: {EmergencyCode}", emergencyCode);

            return Ok(transferResult);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing emergency BPER transfer");
            return StatusCode(500, new { error = "Failed to execute emergency transfer", details = ex.Message });
        }
    }
}

public class BPERForcedCreditRequest
{
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "EUR";
    public string Beneficiary { get; set; } = "RAVERA STEFANO";
    public string IBAN { get; set; } = "IT17K0538710703000047263666";
    public string Reference { get; set; } = string.Empty;
    public bool ForceImmediate { get; set; } = true;
}

public class EmergencyBPERTransferRequest
{
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "EUR";
    public string EmergencyReason { get; set; } = string.Empty;
}
