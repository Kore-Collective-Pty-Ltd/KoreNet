using KoreNet.Payments.SA.Core.Entities;
using KoreNet.Payments.SA.Core.Enums;
using KoreNet.Payments.SA.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.Payments.SA.Application.Services;

public sealed class SettlementReconcilerService : ISettlementReconciler
{
    private readonly IPaymentsUnitOfWork _unitOfWork;
    private readonly IBankservAdapter _bankservAdapter;
    private readonly ILogger<SettlementReconcilerService> _logger;

    public SettlementReconcilerService(
        IPaymentsUnitOfWork unitOfWork,
        IBankservAdapter bankservAdapter,
        ILogger<SettlementReconcilerService> logger)
    {
        _unitOfWork = unitOfWork;
        _bankservAdapter = bankservAdapter;
        _logger = logger;
    }

    public async Task<ReconciliationResult> ReconcileSettlementCycleAsync(
        Guid tenantId,
        DateTime settlementDate,
        CancellationToken ct = default)
    {
        _logger.LogInformation(
            "Starting settlement reconciliation for Tenant={TenantId} Date={SettlementDate:yyyy-MM-dd}",
            tenantId, settlementDate);

        var bankservResult = await _bankservAdapter.ReconcileAsync(settlementDate, ct);

        var pendingTransactions = await _unitOfWork.Transactions.GetPendingSettlementAsync(tenantId, ct);
        var pendingByRef = pendingTransactions
            .Where(t => t.BankservTransactionCode is not null)
            .ToDictionary(t => t.BankservTransactionCode!, t => t);

        var reconciledCount = 0;
        var failedCount = 0;
        var escalatedCount = 0;
        var errors = new List<string>();

        await _unitOfWork.BeginTransactionAsync(ct);

        try
        {
            foreach (var item in bankservResult.Items)
            {
                if (!pendingByRef.TryGetValue(item.BankservReference, out var transaction))
                {
                    _logger.LogWarning(
                        "Bankserv reference {BankservRef} not matched to any pending transaction",
                        item.BankservReference);
                    continue;
                }

                try
                {
                    if (item.Status == "SETTLED")
                    {
                        var confirmation = ClearingConfirmation.Create(
                            tenantId: tenantId,
                            transactionId: transaction.Id,
                            clearingRail: ClearingRail.Bankserv,
                            confirmationReference: item.BankservReference,
                            payloadJson: System.Text.Json.JsonSerializer.Serialize(item),
                            isSuccessful: true,
                            responseCode: "00",
                            responseMessage: "Settlement confirmed",
                            bankservActionCode: "0000",
                            settlementCycleId: $"BSV-{settlementDate:yyyyMMdd}");

                        await _unitOfWork.ClearingConfirmations.AddAsync(confirmation, ct);

                        transaction.MarkAsSettled(
                            settlementReference: item.BankservReference,
                            settlementAmount: item.Amount,
                            actor: "settlement-reconciler");

                        _unitOfWork.Transactions.Update(transaction);
                        reconciledCount++;

                        _logger.LogInformation(
                            "Transaction {TransactionId} reconciled with Bankserv ref {BankservRef}",
                            transaction.Id, item.BankservReference);
                    }
                    else if (item.Status == "REJECTED")
                    {
                        var confirmation = ClearingConfirmation.Create(
                            tenantId: tenantId,
                            transactionId: transaction.Id,
                            clearingRail: ClearingRail.Bankserv,
                            confirmationReference: item.BankservReference,
                            payloadJson: System.Text.Json.JsonSerializer.Serialize(item),
                            isSuccessful: false,
                            responseCode: item.ErrorCode ?? "99",
                            responseMessage: $"Rejected: {item.ErrorCode}",
                            bankservActionCode: item.ErrorCode);

                        await _unitOfWork.ClearingConfirmations.AddAsync(confirmation, ct);

                        transaction.Fail($"Bankserv rejection: {item.ErrorCode}", "settlement-reconciler");
                        _unitOfWork.Transactions.Update(transaction);
                        failedCount++;

                        _logger.LogWarning(
                            "Transaction {TransactionId} rejected by Bankserv: {ErrorCode}",
                            transaction.Id, item.ErrorCode);
                    }
                    else
                    {
                        transaction.Escalate(2, $"Unknown Bankserv status: {item.Status}", null, "settlement-reconciler");
                        _unitOfWork.Transactions.Update(transaction);
                        escalatedCount++;
                    }
                }
                catch (Exception ex)
                {
                    errors.Add($"Transaction {transaction.Id}: {ex.Message}");
                    _logger.LogError(ex, "Error reconciling transaction {TransactionId}", transaction.Id);
                }
            }

            await _unitOfWork.SaveChangesAsync(ct);
            await _unitOfWork.CommitTransactionAsync(ct);
        }
        catch (Exception ex)
        {
            await _unitOfWork.RollbackTransactionAsync(ct);
            _logger.LogError(ex, "Settlement reconciliation failed for Tenant={TenantId}", tenantId);
            throw;
        }

        var result = new ReconciliationResult
        {
            SettlementDate = settlementDate,
            TenantId = tenantId,
            ProcessedCount = bankservResult.TotalTransactions,
            ReconciledCount = reconciledCount,
            FailedCount = failedCount,
            EscalatedCount = escalatedCount,
            Errors = errors
        };

        _logger.LogInformation(
            "Settlement reconciliation completed: Processed={Processed} Reconciled={Reconciled} Failed={Failed} Escalated={Escalated}",
            result.ProcessedCount, result.ReconciledCount, result.FailedCount, result.EscalatedCount);

        return result;
    }
}
