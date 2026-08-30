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
    private readonly IAuditTrail _auditTrail;

    public NostroBodyVaultIdController(INostroAccountService nostroService, IAuditTrail auditTrail)
    {
        _nostroService = nostroService;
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
}