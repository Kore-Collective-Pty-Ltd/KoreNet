using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Services.Expert.QuantumFinance;
using System;
using System.Threading;
using System.Threading.Tasks;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
[Authorize]
public class QuestFinancialController : ControllerBase
{
    private readonly IQuestFinancialService _quest;
    private readonly IUniversalLedgerService _ledger;
    private readonly IComprehensivePaymentDocumentationService _docs;

    public QuestFinancialController(
        IQuestFinancialService quest,
        IUniversalLedgerService ledger,
        IComprehensivePaymentDocumentationService docs)
    {
        _quest = quest;
        _ledger = ledger;
        _docs = docs;
    }

    // ════════ QUEST Financial ════════

    /// <summary>Process a quantum-secured payment.</summary>
    [HttpPost("payment/quantum")]
    public async Task<IActionResult> ProcessQuantumPayment([FromBody] QuantumPaymentRequest request, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(request?.PaymentId))
            return BadRequest(new { error = "PaymentId is required" });
        if (string.IsNullOrEmpty(request.Currency))
            return BadRequest(new { error = "Currency is required" });
        if (request.Amount <= 0)
            return BadRequest(new { error = "Amount must be positive" });
        try
        {
            var result = await _quest.ProcessQuantumSecuredPaymentAsync(request, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Execute multi-rail settlement.</summary>
    [HttpPost("settlement/multi-rail")]
    public async Task<IActionResult> ExecuteMultiRailSettlement([FromBody] SettlementRequest request, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(request?.TransactionId))
            return BadRequest(new { error = "TransactionId is required" });
        if (request.Rails == null || request.Rails.Count == 0)
            return BadRequest(new { error = "At least one Rail is required" });
        if (request.Amount <= 0)
            return BadRequest(new { error = "Amount must be positive" });
        try
        {
            var result = await _quest.ExecuteMultiRailSettlementAsync(request, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Execute KoreBridge cross-chain transfer.</summary>
    [HttpPost("bridge/cross-chain")]
    public async Task<IActionResult> ExecuteKoreBridgeTransfer([FromBody] CrossChainTransferRequest request, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(request?.TransferId))
            return BadRequest(new { error = "TransferId is required" });
        if (string.IsNullOrEmpty(request.SourceChain))
            return BadRequest(new { error = "SourceChain is required" });
        try
        {
            var result = await _quest.ExecuteCrossChainTransferAsync(request, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Perform advanced compliance check.</summary>
    [HttpPost("compliance/check")]
    public async Task<IActionResult> PerformComplianceCheck([FromBody] ComplianceRequest request, CancellationToken ct)
    {
        if (request == null)
            return BadRequest(new { error = "ComplianceRequest is required" });
        try
        {
            var result = await _quest.PerformAdvancedComplianceCheckAsync(request, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Manage quantum keys.</summary>
    [HttpPost("quantum-keys/manage")]
    public async Task<IActionResult> ManageQuantumKeys([FromBody] KeyManagementOperation operation, CancellationToken ct)
    {
        if (operation == null)
            return BadRequest(new { error = "KeyManagementOperation is required" });
        try
        {
            var result = await _quest.ManageQuantumKeysAsync(operation, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    // ════════ Universal Ledger ════════

    /// <summary>Sync transaction to universal ledger.</summary>
    [HttpPost("ledger/{transactionId}/sync")]
    public async Task<IActionResult> SyncToUniversalLedger(string transactionId, [FromBody] LedgerSyncRequest request, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(transactionId))
            return BadRequest(new { error = "transactionId is required" });
        if (request == null)
            return BadRequest(new { error = "LedgerSyncRequest is required" });
        try
        {
            var result = await _ledger.SyncToUniversalLedgerAsync(transactionId, request, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Sync with master vault.</summary>
    [HttpPost("vault/{vaultId}/sync")]
    public async Task<IActionResult> SyncWithMasterVault(string vaultId, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(vaultId))
            return BadRequest(new { error = "vaultId is required" });
        try
        {
            var result = await _ledger.SyncWithMasterVaultAsync(vaultId, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Integrate transaction with BALKC.</summary>
    [HttpPost("balkc/{transactionId}/integrate")]
    public async Task<IActionResult> IntegrateWithBALKC(string transactionId, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(transactionId))
            return BadRequest(new { error = "transactionId is required" });
        try
        {
            var result = await _ledger.IntegrateWithBALKCAsync(transactionId, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Force payment to ledger via airgap bridge.</summary>
    [HttpPost("payment/{paymentId}/airgap-bridge")]
    public async Task<IActionResult> ForcePaymentToLedger(string paymentId, [FromQuery] string targetLedger, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(paymentId))
            return BadRequest(new { error = "paymentId is required" });
        if (string.IsNullOrEmpty(targetLedger))
            return BadRequest(new { error = "targetLedger is required" });
        try
        {
            var result = await _ledger.ForcePaymentToLedgerAsync(paymentId, targetLedger, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    // ════════ Comprehensive Payment Documentation ════════

    /// <summary>Generate comprehensive payment documentation package.</summary>
    [HttpGet("payment/{paymentId}/package")]
    public async Task<IActionResult> GenerateDocumentationPackage(string paymentId, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(paymentId))
            return BadRequest(new { error = "paymentId is required" });
        try
        {
            var result = await _docs.GenerateComprehensivePackageAsync(paymentId, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Generate MT199 message for a payment.</summary>
    [HttpGet("payment/{paymentId}/mt199")]
    public async Task<IActionResult> GenerateMT199(string paymentId, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(paymentId))
            return BadRequest(new { error = "paymentId is required" });
        try
        {
            var result = await _docs.GenerateMT199MessageAsync(paymentId, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Generate ISO 20022 message for a payment.</summary>
    [HttpPost("payment/{paymentId}/iso20022")]
    public async Task<IActionResult> GenerateISO20022(string paymentId, [FromBody] ISO20022Request request, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(paymentId))
            return BadRequest(new { error = "paymentId is required" });
        if (string.IsNullOrEmpty(request?.MessageType))
            return BadRequest(new { error = "MessageType is required" });
        try
        {
            var result = await _docs.GenerateISO20022MessageAsync(paymentId, request.MessageType, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Generate granular payment metadata.</summary>
    [HttpGet("payment/{paymentId}/metadata")]
    public async Task<IActionResult> GenerateGranularMetadata(string paymentId, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(paymentId))
            return BadRequest(new { error = "paymentId is required" });
        try
        {
            var result = await _docs.GenerateGranularMetadataAsync(paymentId, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }
}

public class ISO20022Request { public string MessageType { get; set; } = string.Empty; }
