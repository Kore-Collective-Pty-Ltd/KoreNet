using KoreNet.Payments.SA.Application.Contracts;
using KoreNet.Payments.SA.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.Payments.SA.Application.Services;

public sealed class TransactionQueryService
{
    private readonly IPaymentsUnitOfWork _unitOfWork;
    private readonly ILogger<TransactionQueryService> _logger;

    public TransactionQueryService(
        IPaymentsUnitOfWork unitOfWork,
        ILogger<TransactionQueryService> logger)
    {
        _unitOfWork = unitOfWork;
        _logger = logger;
    }

    public async Task<TransactionDto?> GetByIdAsync(Guid tenantId, Guid transactionId, CancellationToken ct = default)
    {
        var transaction = await _unitOfWork.Transactions.GetByIdAsync(transactionId, ct);
        if (transaction is null || transaction.TenantId != tenantId)
            return null;

        return MapToDto(transaction);
    }

    public async Task<TransactionDto?> GetByKoreIdAsync(Guid tenantId, string koreId, CancellationToken ct = default)
    {
        var transaction = await _unitOfWork.Transactions.GetByKoreIdAsync(koreId, ct);
        if (transaction is null || transaction.TenantId != tenantId)
            return null;

        return MapToDto(transaction);
    }

    public async Task<TransactionDto?> GetByUetrAsync(Guid tenantId, string uetr, CancellationToken ct = default)
    {
        var transaction = await _unitOfWork.Transactions.GetByUetrAsync(uetr, ct);
        if (transaction is null || transaction.TenantId != tenantId)
            return null;

        return MapToDto(transaction);
    }

    public async Task<TransactionListResult> QueryAsync(QueryTransactionsRequest request, CancellationToken ct = default)
    {
        if (request.KoreId is not null)
        {
            var byKoreId = await GetByKoreIdAsync(request.TenantId, request.KoreId, ct);
            return new TransactionListResult
            {
                Items = byKoreId is not null ? new[] { byKoreId } : Array.Empty<TransactionDto>(),
                TotalCount = byKoreId is not null ? 1 : 0
            };
        }

        if (request.Uetr is not null)
        {
            var byUetr = await GetByUetrAsync(request.TenantId, request.Uetr, ct);
            return new TransactionListResult
            {
                Items = byUetr is not null ? new[] { byUetr } : Array.Empty<TransactionDto>(),
                TotalCount = byUetr is not null ? 1 : 0
            };
        }

        if (request.Uip is not null)
        {
            var byUip = await _unitOfWork.Transactions.GetByUipAsync(request.Uip, ct);
            if (byUip is not null && byUip.TenantId == request.TenantId)
            {
                return new TransactionListResult { Items = new[] { MapToDto(byUip) }, TotalCount = 1 };
            }
            return new TransactionListResult { Items = Array.Empty<TransactionDto>(), TotalCount = 0 };
        }

        if (request.Beneficiary is not null)
        {
            var byBeneficiary = await _unitOfWork.Transactions.SearchByBeneficiaryAsync(request.TenantId, request.Beneficiary, ct);
            var items = byBeneficiary.Skip(request.Skip).Take(request.Take).Select(MapToDto).ToList();
            return new TransactionListResult { Items = items, TotalCount = byBeneficiary.Count };
        }

        if (request.BeneficiaryAccount is not null)
        {
            var byAccount = await _unitOfWork.Transactions.SearchByBeneficiaryAccountAsync(request.TenantId, request.BeneficiaryAccount, ct);
            var items = byAccount.Skip(request.Skip).Take(request.Take).Select(MapToDto).ToList();
            return new TransactionListResult { Items = items, TotalCount = byAccount.Count };
        }

        if (request.ExternalReference is not null)
        {
            var byRef = await _unitOfWork.Transactions.GetByExternalReferenceAsync(request.ExternalReference, ct);
            if (byRef is null || byRef.TenantId != request.TenantId)
            {
                return new TransactionListResult { Items = Array.Empty<TransactionDto>(), TotalCount = 0 };
            }
            return new TransactionListResult { Items = new[] { MapToDto(byRef) }, TotalCount = 1 };
        }

        if (request.VisibilityState.HasValue)
        {
            var byState = await _unitOfWork.Transactions.GetByVisibilityStateAsync(request.TenantId, request.VisibilityState.Value, ct);
            var items = byState.Skip(request.Skip).Take(request.Take).Select(MapToDto).ToList();
            return new TransactionListResult { Items = items, TotalCount = byState.Count };
        }

        if (request.Status.HasValue)
        {
            var byStatus = await _unitOfWork.Transactions.GetByStatusAsync(request.TenantId, request.Status.Value, ct);
            var items = byStatus.Skip(request.Skip).Take(request.Take).Select(MapToDto).ToList();
            return new TransactionListResult { Items = items, TotalCount = byStatus.Count };
        }

        var totalCount = await _unitOfWork.Transactions.CountByTenantAsync(request.TenantId, ct);
        var transactions = await _unitOfWork.Transactions.GetByTenantAsync(request.TenantId, request.Skip, request.Take, ct);

        return new TransactionListResult
        {
            Items = transactions.Select(MapToDto).ToList(),
            TotalCount = totalCount
        };
    }

    private static TransactionDto MapToDto(Core.Entities.Transaction t) => new()
    {
        Id = t.Id,
        TenantId = t.TenantId,
        KoreId = t.KoreId,
        Uetr = t.Uetr,
        Uip = t.Uip,
        ExternalReference = t.ExternalReference,
        TransactionType = t.TransactionType.ToString(),
        Status = t.Status.ToString(),
        VisibilityState = t.VisibilityState.ToString(),
        HoldState = t.HoldState.ToString(),
        Amount = t.Amount,
        Currency = t.Currency,
        SettlementAmount = t.SettlementAmount,
        SettlementCurrency = t.SettlementCurrency,
        DebtorAccountNumber = t.DebtorAccountNumber,
        DebtorBankName = t.DebtorBankName,
        DebtorAccountHolder = t.DebtorAccountHolder,
        CreditorAccountNumber = t.CreditorAccountNumber,
        CreditorBankName = t.CreditorBankName,
        CreditorAccountHolder = t.CreditorAccountHolder,
        ClearingRail = t.ClearingRail.ToString(),
        RemittanceInformation = t.RemittanceInformation,
        ValueDate = t.ValueDate,
        SettlementDate = t.SettlementDate,
        SettlementReference = t.SettlementReference,
        EscalationTier = t.EscalationTier,
        CreatedAt = t.CreatedAt,
        CreatedBy = t.CreatedBy,
        UpdatedAt = t.UpdatedAt
    };
}
