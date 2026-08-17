using KoreNet.Payments.SA.Application.Contracts;
using KoreNet.Payments.SA.Application.Validators;
using KoreNet.Payments.SA.Core.Entities;
using KoreNet.Payments.SA.Core.Enums;
using KoreNet.Payments.SA.Core.Interfaces;
using KoreNet.Payments.SA.Core.ValueObjects;
using Microsoft.Extensions.Logging;

namespace KoreNet.Payments.SA.Application.Services;

public sealed class TransactionService
{
    private readonly IPaymentsUnitOfWork _unitOfWork;
    private readonly ILogger<TransactionService> _logger;
    private readonly CreateTransactionValidator _createValidator;
    private readonly AdvanceVisibilityValidator _visibilityValidator;
    private readonly SettleTransactionValidator _settleValidator;

    public TransactionService(
        IPaymentsUnitOfWork unitOfWork,
        ILogger<TransactionService> logger)
    {
        _unitOfWork = unitOfWork;
        _logger = logger;
        _createValidator = new CreateTransactionValidator();
        _visibilityValidator = new AdvanceVisibilityValidator();
        _settleValidator = new SettleTransactionValidator();
    }

    public async Task<CommandResult> CreateAsync(CreateTransactionCommand command, CancellationToken ct = default)
    {
        var validation = await _createValidator.ValidateAsync(command, ct);
        if (!validation.IsValid)
            return CommandResult.ValidationFailure(validation.Errors.Select(e => e.ErrorMessage).ToList());

        var koreId = GenerateKoreId();

        BankAccount? debtor = null;
        if (command.DebtorAccountNumber is not null)
        {
            debtor = new BankAccount(
                command.DebtorAccountNumber,
                command.DebtorBranchCode!,
                command.DebtorBankName!,
                command.DebtorAccountHolder!);
        }

        BankAccount? creditor = null;
        if (command.CreditorAccountNumber is not null)
        {
            creditor = new BankAccount(
                command.CreditorAccountNumber,
                command.CreditorBranchCode!,
                command.CreditorBankName!,
                command.CreditorAccountHolder!,
                command.CreditorSwiftBic);
        }

        var transaction = Transaction.Create(
            tenantId: command.TenantId,
            koreId: koreId,
            transactionType: command.TransactionType,
            amount: command.Amount,
            currency: command.Currency,
            clearingRail: command.ClearingRail,
            uetr: command.Uetr,
            debtor: debtor,
            creditor: creditor,
            externalReference: command.ExternalReference,
            remittanceInformation: command.RemittanceInformation,
            valueDate: command.ValueDate,
            actor: command.Actor);

        await _unitOfWork.Transactions.AddAsync(transaction, ct);
        await _unitOfWork.SaveChangesAsync(ct);

        _logger.LogInformation(
            "Transaction created: {TransactionId} KoreId={KoreId} Amount={Amount} {Currency} Tenant={TenantId}",
            transaction.Id, koreId, command.Amount, command.Currency, command.TenantId);

        return CommandResult.Success(transaction.Id);
    }

    public async Task<CommandResult> UpdateAsync(UpdateTransactionCommand command, CancellationToken ct = default)
    {
        var transaction = await _unitOfWork.Transactions.GetByIdAsync(command.TransactionId, ct);
        if (transaction is null)
            return CommandResult.Failure($"Transaction {command.TransactionId} not found.");

        if (transaction.TenantId != command.TenantId)
            return CommandResult.Failure("Tenant mismatch.");

        if (transaction.Status is TransactionStatus.Completed or TransactionStatus.Cancelled or TransactionStatus.Failed)
            return CommandResult.Failure($"Cannot update transaction in status {transaction.Status}.");

        _unitOfWork.Transactions.Update(transaction);
        await _unitOfWork.SaveChangesAsync(ct);

        _logger.LogInformation("Transaction updated: {TransactionId}", transaction.Id);
        return CommandResult.Success(transaction.Id);
    }

    public async Task<CommandResult> AdvanceVisibilityAsync(AdvanceVisibilityCommand command, CancellationToken ct = default)
    {
        var validation = await _visibilityValidator.ValidateAsync(command, ct);
        if (!validation.IsValid)
            return CommandResult.ValidationFailure(validation.Errors.Select(e => e.ErrorMessage).ToList());

        await _unitOfWork.BeginTransactionAsync(ct);
        try
        {
            var transaction = await _unitOfWork.Transactions.GetByIdAsync(command.TransactionId, ct);
            if (transaction is null)
            {
                await _unitOfWork.RollbackTransactionAsync(ct);
                return CommandResult.Failure($"Transaction {command.TransactionId} not found.");
            }

            if (transaction.TenantId != command.TenantId)
            {
                await _unitOfWork.RollbackTransactionAsync(ct);
                return CommandResult.Failure("Tenant mismatch.");
            }

            var previousState = transaction.VisibilityState;

            transaction.AdvanceVisibility(command.TargetState, command.Reason, command.Actor);
            _unitOfWork.Transactions.Update(transaction);

            var stateLog = VisibilityStateLog.Record(
                tenantId: command.TenantId,
                transactionId: transaction.Id,
                previousState: previousState,
                newState: command.TargetState,
                reason: command.Reason,
                actor: command.Actor,
                triggerSource: "TransactionService.AdvanceVisibility");

            await _unitOfWork.VisibilityStateLogs.AddAsync(stateLog, ct);
            await _unitOfWork.SaveChangesAsync(ct);
            await _unitOfWork.CommitTransactionAsync(ct);

            _logger.LogInformation(
                "Visibility advanced: {TransactionId} {Previous} -> {New} Reason={Reason}",
                transaction.Id, previousState, command.TargetState, command.Reason);

            return CommandResult.Success(transaction.Id);
        }
        catch (Exception ex)
        {
            await _unitOfWork.RollbackTransactionAsync(ct);
            _logger.LogError(ex, "Failed to advance visibility for {TransactionId}", command.TransactionId);
            return CommandResult.Failure(ex.Message);
        }
    }

    public async Task<CommandResult> SettleAsync(SettleTransactionCommand command, CancellationToken ct = default)
    {
        var validation = await _settleValidator.ValidateAsync(command, ct);
        if (!validation.IsValid)
            return CommandResult.ValidationFailure(validation.Errors.Select(e => e.ErrorMessage).ToList());

        await _unitOfWork.BeginTransactionAsync(ct);
        try
        {
            var transaction = await _unitOfWork.Transactions.GetByIdAsync(command.TransactionId, ct);
            if (transaction is null)
            {
                await _unitOfWork.RollbackTransactionAsync(ct);
                return CommandResult.Failure($"Transaction {command.TransactionId} not found.");
            }

            if (transaction.TenantId != command.TenantId)
            {
                await _unitOfWork.RollbackTransactionAsync(ct);
                return CommandResult.Failure("Tenant mismatch.");
            }

            transaction.MarkAsSettled(
                command.SettlementReference,
                command.SettlementAmount,
                command.SettlementCurrency,
                command.Actor);

            _unitOfWork.Transactions.Update(transaction);
            await _unitOfWork.SaveChangesAsync(ct);
            await _unitOfWork.CommitTransactionAsync(ct);

            _logger.LogInformation(
                "Transaction settled: {TransactionId} Ref={SettlementReference}",
                transaction.Id, command.SettlementReference);

            return CommandResult.Success(transaction.Id);
        }
        catch (Exception ex)
        {
            await _unitOfWork.RollbackTransactionAsync(ct);
            _logger.LogError(ex, "Failed to settle {TransactionId}", command.TransactionId);
            return CommandResult.Failure(ex.Message);
        }
    }

    public async Task<CommandResult> RecordComplianceCheckAsync(RecordComplianceCheckCommand command, CancellationToken ct = default)
    {
        var transaction = await _unitOfWork.Transactions.GetByIdAsync(command.TransactionId, ct);
        if (transaction is null)
            return CommandResult.Failure($"Transaction {command.TransactionId} not found.");

        if (transaction.TenantId != command.TenantId)
            return CommandResult.Failure("Tenant mismatch.");

        var complianceEvent = ComplianceEvent.Record(
            tenantId: command.TenantId,
            transactionId: command.TransactionId,
            eventType: command.EventType,
            outcome: command.Outcome,
            ruleId: command.RuleId,
            ruleName: command.RuleName,
            details: command.Details,
            riskScore: command.RiskScore,
            screeningProvider: command.ScreeningProvider,
            screeningReference: command.ScreeningReference,
            jurisdictionCode: command.JurisdictionCode,
            actor: command.Actor);

        await _unitOfWork.ComplianceEvents.AddAsync(complianceEvent, ct);

        if (command.Outcome == ComplianceOutcome.Failed)
        {
            transaction.ApplyHold(HoldState.AmlHold, command.Actor);
            _unitOfWork.Transactions.Update(transaction);
        }

        await _unitOfWork.SaveChangesAsync(ct);

        _logger.LogInformation(
            "Compliance check recorded: {TransactionId} Type={EventType} Outcome={Outcome}",
            command.TransactionId, command.EventType, command.Outcome);

        return CommandResult.Success(complianceEvent.Id);
    }

    private static string GenerateKoreId()
    {
        var hex = Guid.CreateVersion7().ToString("N");
        return $"KORE-TXN-{hex[..8].ToUpperInvariant()}-{hex[8..12].ToUpperInvariant()}";
    }
}
