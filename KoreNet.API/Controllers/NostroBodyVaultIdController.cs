using Common.Fabric.Audit;
using KoreNet.API.Authorization;
using KoreNet.API.Models;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

[ApiController]
[Route("api/institutional/vaults/nostro")]
[Authorize(Policy = NostroAuthorization.ManagePolicy)]
public sealed class NostroBodyVaultIdController : ControllerBase
{
    private readonly INostroAccountService _nostroService;
    private readonly INostroPartialFundingRecoveryService _recoveryService;
    private readonly IAuditTrail _auditTrail;

    public NostroBodyVaultIdController(
        INostroAccountService nostroService,
        INostroPartialFundingRecoveryService recoveryService,
        IAuditTrail auditTrail)
    {
        _nostroService = nostroService;
        _recoveryService = recoveryService;
        _auditTrail = auditTrail;
    }

    [HttpPost("validate")]
    public async Task<IActionResult> ValidateNostroAccount([FromBody] NostroValidateRequest request)
    {
        await _auditTrail.LogAsync("NostroValidationRequested", new
        {
            vaultId = request.VaultId,
            bankName = request.BankName,
            swiftCode = request.SwiftCode,
            currency = request.Currency
        });

        var response = await _nostroService.ValidateNostroAccountAsync(request);

        return Ok(new
        {
            success = response.IsValid && response.IsCompliant,
            isValid = response.IsValid,
            isCompliant = response.IsCompliant,
            validationIssues = response.ValidationIssues,
            complianceIssues = response.ComplianceIssues,
            nostroAccountId = response.NostroAccountId,
            message = response.Message
        });
    }

    [HttpPost("assign")]
    public async Task<IActionResult> AssignNostroAccount([FromBody] NostroAssignRequest request)
    {
        await _auditTrail.LogAsync("NostroAssignmentRequested", new
        {
            vaultId = request.VaultId,
            bankName = request.BankName,
            swiftCode = request.SwiftCode,
            currency = request.Currency,
            initialBalance = request.InitialBalance
        });

        var response = await _nostroService.AssignNostroAccountAsync(request);

        return Ok(new
        {
            success = response.Success,
            nostroAccountId = response.NostroAccountId,
            vaultId = response.VaultId,
            bankName = response.BankName,
            swiftCode = response.SwiftCode,
            accountNumber = response.AccountNumber,
            currency = response.Currency,
            initialBalance = response.InitialBalance,
            status = response.Status,
            assignedAt = response.AssignedAt,
            message = response.Message
        });
    }

    [HttpPost("status")]
    public async Task<IActionResult> GetNostroAccountStatus([FromBody] NostroStatusByBodyRequest request)
    {
        await _auditTrail.LogAsync("NostroStatusRequested", new
        {
            vaultId = request.VaultId,
            nostroAccountId = request.NostroAccountId
        });

        var response = await _nostroService.GetNostroAccountStatusAsync(
            request.VaultId,
            request.NostroAccountId);

        return Ok(response);
    }

    [HttpPost("funding/deposits")]
    public async Task<IActionResult> ExecuteNostroFundingDeposit(
        [FromBody] NostroFundingDepositsRequest request)
    {
        await _auditTrail.LogAsync("NostroFundingDepositRequested", new
        {
            sourceVaultId = request.SourceVaultId,
            targetNostroAccountId = request.TargetNostroAccountId,
            amount = request.Amount,
            currency = request.Currency,
            paymentReference = request.PaymentReference
        });

        var response = await _nostroService.ExecuteNostroFundingDepositAsync(request);

        return Ok(response);
    }

    [HttpPost("funding/recover-partial-credit")]
    public async Task<IActionResult> RecoverPartialFundingCredit(
        [FromBody] NostroPartialFundingRecoveryRequest request,
        CancellationToken cancellationToken)
    {
        try
        {
            var result = await _recoveryService.RecoverAsync(request, cancellationToken);
            await _auditTrail.LogAsync("NostroPartialFundingCreditRecovered", new
            {
                result.TransactionId,
                result.PaymentId,
                result.Uetr,
                request.SourceVaultId,
                request.TargetNostroAccountId,
                request.Amount,
                request.Currency,
                result.SourceBalance,
                result.TargetBalance,
                result.AlreadyRecovered
            });

            return Ok(result);
        }
        catch (ArgumentException exception)
        {
            return BadRequest(new { message = exception.Message });
        }
        catch (InvalidOperationException exception)
        {
            return Conflict(new { message = exception.Message });
        }
    }
}

public sealed class NostroStatusByBodyRequest
{
    public required string VaultId { get; init; }
    public required string NostroAccountId { get; init; }
}