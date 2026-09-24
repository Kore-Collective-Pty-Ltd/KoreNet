using KoreCard.Module.Models;
using System;
using System.Collections.Generic;
using System.Threading.Tasks;

namespace KoreCard.Module.Services
{
    public interface ICardIssuanceService
    {
        Task<CardProduct> CreateCardProductAsync(CreateCardProductRequest request);
        Task<Card> IssueVirtualCardAsync(IssueVirtualCardRequest request);
        Task<Card> IssuePhysicalCardAsync(IssuePhysicalCardRequest request);
        Task<Card> PairExternalCardAsync(PairExternalCardRequest request);
        Task<Dictionary<string, object>> Configure3DSecureAsync(string cardKoreId, Configure3DSecureRequest request);
        Task<Dictionary<string, object>> RegisterFundingSourceAsync(string cardKoreId, RegisterFundingSourceRequest request);
        Task<Card> ImportCardAsync(Card card);
        Task<Card> GetCardAsync(string cardKoreId);
    }

    public interface ICardLifecycleService
    {
        Task<Card> ActivateCardAsync(ActivateCardRequest request);
        Task<Card> UpdateCardStatusAsync(string cardKoreId, UpdateCardStatusRequest request);
        Task<Card> ReplaceCardAsync(ReplaceCardRequest request);
        Task<Card> UpdateCardMetadataAsync(string cardKoreId, Dictionary<string, object> updates);
        Task<Card?> GetCardAsync(string cardKoreId);
    }

    public interface ICardSecurityService
    {
        Task SetPinAsync(string cardKoreId, SetPinRequest request);
        Task<string> GenerateDynamicCvvAsync(string cardKoreId);
        Task SetCardControlsAsync(string cardKoreId, CardControlsRequest request);
    }

    public interface ICardTokenizationService
    {
        Task<Dictionary<string, object>> ProvisionTokenAsync(ProvisionTokenRequest request);
        Task SuspendTokenAsync(string tokenId);
        Task<Dictionary<string, object>> ValidateTokenTransactionAsync(string tokenId, Dictionary<string, object> cryptogram);
    }

    public interface ICardAuthorizationService
    {
        Task<AuthorizationResponse> AuthorizeTransactionAsync(AuthorizationRequest request);
        Task<Dictionary<string, object>> CaptureAuthorizationAsync(string authId, CaptureAuthorizationRequest request);
        Task ReverseAuthorizationAsync(string authId);
    }

    public interface ICardTransactionService
    {
        Task<List<CardTransaction>> GetTransactionsAsync(string? cardId, DateTime? startDate, DateTime? endDate, int page, int pageSize);
        Task<CardTransaction> GetTransactionAsync(string transactionKoreId);
        Task<Dictionary<string, object>> RefundTransactionAsync(string transactionKoreId, RefundRequest request);
        Task<Dictionary<string, object>> CreateDisputeAsync(DisputeRequest request);
    }

    public interface ICardBalanceService
    {
        Task<Dictionary<string, object>> GetAccountBalanceAsync(string accountKoreId);
        Task<Dictionary<string, object>> LoadAccountAsync(LoadAccountRequest request);
        Task<Dictionary<string, object>> UnloadAccountAsync(UnloadAccountRequest request);
    }

    public interface ICardSettlementService
    {
        Task<Dictionary<string, object>> GetSettlementFilesAsync(string date);
        Task<Dictionary<string, object>> ReconcileSettlementAsync(Dictionary<string, object> reconciliationData);
        Task<Dictionary<string, object>> GetDailySettlementReportAsync(string? date);
    }

    public interface ICardComplianceService
    {
        Task<Dictionary<string, object>> SubmitKycCheckAsync(KycCheckRequest request);
        Task<Dictionary<string, object>> GetKycCheckStatusAsync(string checkId);
        Task<Dictionary<string, object>> ScreenAmlAsync(AmlScreeningRequest request);
    }

    public interface ICardholderControlService
    {
        Task FreezeCardAsync(string cardKoreId, FreezeCardRequest request);
        Task UnfreezeCardAsync(string cardKoreId);
        Task SetSpendLimitsAsync(string cardKoreId, SpendLimitsRequest request);
        Task SetChannelControlsAsync(string cardKoreId, ChannelControlsRequest request);
        Task<Card> CreateOneTimeCardAsync(CreateOneTimeCardRequest request);
    }

    public interface ICardReportingService
    {
        Task<List<Dictionary<string, object>>> GetAuditLogsAsync(string? entityType, string? entityId, DateTime? startDate, int page, int pageSize);
        Task<Dictionary<string, object>> GetFraudReportAsync(DateTime? startDate, DateTime? endDate);
        Task<Dictionary<string, object>> GetDisputesReportAsync(DateTime? startDate, DateTime? endDate);
        Task<List<Card>> GetCardsByEmailAsync(string email);
    }
}
