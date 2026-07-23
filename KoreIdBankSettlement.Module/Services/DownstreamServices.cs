using KoreIdBankSettlement.Module.Config;
using KoreIdBankSettlement.Module.Models;
using KoreIdBankSettlement.Module.Util;

namespace KoreIdBankSettlement.Module.Services;

/// <summary>Resolves a KoreID to its linked bank account via the approved production service.</summary>
public sealed class AccountResolutionService(DownstreamHttpClient http, ModuleConfig config) : IAccountResolutionService
{
    public async Task<AccountResult> ResolveAsync(string koreId, string? accountIdentifier, string correlationId, CancellationToken ct)
    {
        var res = await http.PostAsync(
            config.AccountResolutionBaseUrl,
            "/api/v1/accounts/resolve",
            new { koreId, accountIdentifier, correlationId },
            correlationId, ct);

        if (!res.IsSuccess)
        {
            return new AccountResult
            {
                Resolved = false,
                Eligible = false,
                BankName = string.Empty,
                AccountIdentifierMasked = AccountMasking.Mask(accountIdentifier),
            };
        }

        var resolvedAccount = res.GetString("accountIdentifier", "account_identifier", "linkedAccount");
        return new AccountResult
        {
            Resolved = res.GetBool("resolved") ?? (resolvedAccount is not null),
            Eligible = res.GetBool("eligible", "settlementEligible") ?? false,
            BankName = res.GetString("bankName", "bank_name") ?? string.Empty,
            AccountIdentifierMasked = AccountMasking.Mask(resolvedAccount ?? accountIdentifier),
            Uetr = res.GetString("uetr", "UETR"),
        };
    }
}

/// <summary>Executes a real FORCE RESETTLE against the production settlement orchestrator.</summary>
public sealed class SettlementOrchestrationService(DownstreamHttpClient http, ModuleConfig config) : ISettlementOrchestrationService
{
    public async Task<SettlementResult> ForceResettleAsync(ForceBankSettlementRequest request, AccountResult account, CancellationToken ct)
    {
        var res = await http.PostAsync(
            config.SettlementOrchestrationBaseUrl,
            "/api/v1/settlement/force-resettle",
            new
            {
                koreId = request.KoreId,
                bankRequestReference = request.BankRequestReference,
                bankName = request.BankName,
                uetr = account.Uetr,
                forceResettle = request.ForceResettle,
                idempotencyKey = request.IdempotencyKey,
                correlationId = request.CorrelationId,
            },
            request.CorrelationId, ct);

        return new SettlementResult
        {
            // Surface the ACTUAL status; never assume success.
            Status = res.GetString("status") ?? (res.IsSuccess ? "UNKNOWN" : "FAILED"),
            TimestampUtc = res.GetString("timestampUtc", "settlementTimestampUtc"),
            Amount = res.GetString("amount"),
            Currency = res.GetString("currency"),
            SettlementReference = res.GetString("settlementReference", "settlement_reference"),
            BankSearchableReference = res.GetString("bankSearchableReference", "bank_searchable_reference"),
            CorrelationId = res.GetString("correlationId") ?? request.CorrelationId,
            RawResponse = res.RawObject(),
        };
    }
}

/// <summary>Forces KoreNet state back to the linked bank account via the production resync service.</summary>
public sealed class ResyncService(DownstreamHttpClient http, ModuleConfig config) : IResyncService
{
    public async Task<ResyncResult> ForceResyncAsync(ForceBankSettlementRequest request, AccountResult account, CancellationToken ct)
    {
        var res = await http.PostAsync(
            config.ResyncBaseUrl,
            "/api/v1/resync/force",
            new
            {
                koreId = request.KoreId,
                syncToLinkedBankAccount = request.SyncToLinkedBankAccount,
                uetr = account.Uetr,
                idempotencyKey = request.IdempotencyKey,
                correlationId = request.CorrelationId,
            },
            request.CorrelationId, ct);

        return new ResyncResult
        {
            Status = res.GetString("status") ?? (res.IsSuccess ? "UNKNOWN" : "FAILED"),
            TimestampUtc = res.GetString("timestampUtc"),
            TargetAccountMasked = AccountMasking.Mask(res.GetString("targetAccount", "target_account") ?? account.AccountIdentifierMasked),
            CorrelationId = res.GetString("correlationId") ?? request.CorrelationId,
            RawResponse = res.RawObject(),
        };
    }
}

/// <summary>Submits a real PACS.028 nudge where supported; surfaces unsupported verbatim.</summary>
public sealed class Pacs028InvestigationService(DownstreamHttpClient http, ModuleConfig config) : IPacs028InvestigationService
{
    public async Task<Pacs028Result> SubmitNudgeAsync(ForceBankSettlementRequest request, SettlementResult settlement, CancellationToken ct)
    {
        var res = await http.PostAsync(
            config.Pacs028BaseUrl,
            "/api/v1/pacs028/status-request",
            new
            {
                koreId = request.KoreId,
                settlementReference = settlement.SettlementReference,
                bankName = request.BankName,
                correlationId = request.CorrelationId,
            },
            request.CorrelationId, ct);

        var supported = res.GetBool("supported") ?? (res.StatusCode != 501 && res.StatusCode != 415);
        return new Pacs028Result
        {
            Status = res.GetString("status") ?? (supported ? (res.IsSuccess ? "UNKNOWN" : "FAILED") : "UNSUPPORTED"),
            Supported = supported,
            MessageId = res.GetString("messageId", "message_id"),
            InvestigationReference = res.GetString("investigationReference", "investigation_reference"),
            TimestampUtc = res.GetString("timestampUtc"),
            BankOrNetworkResponse = res.GetString("bankOrNetworkResponse", "networkResponse"),
            RawResponse = res.RawObject(),
        };
    }
}

/// <summary>Captures the actual bank acknowledgement / bank-issued response.</summary>
public sealed class BankAcknowledgementService(DownstreamHttpClient http, ModuleConfig config) : IBankAcknowledgementService
{
    public async Task<BankAcknowledgementResult> CaptureAsync(ForceBankSettlementRequest request, SettlementResult settlement, CancellationToken ct)
    {
        var res = await http.PostAsync(
            config.BankAckBaseUrl,
            "/api/v1/bank-ack/capture",
            new
            {
                koreId = request.KoreId,
                bankName = request.BankName,
                bankRequestReference = request.BankRequestReference,
                settlementReference = settlement.SettlementReference,
                correlationId = request.CorrelationId,
            },
            request.CorrelationId, ct);

        return new BankAcknowledgementResult
        {
            Status = res.GetString("status") ?? (res.IsSuccess ? "UNKNOWN" : "FAILED"),
            TimestampUtc = res.GetString("timestampUtc"),
            BankReference = res.GetString("bankReference", "bank_reference"),
            BankSearchableReference = res.GetString("bankSearchableReference", "bank_searchable_reference"),
            ResponseCode = res.GetString("responseCode", "response_code"),
            ResponseMessage = res.GetString("responseMessage", "response_message"),
            RawBankIssuedResponse = res.RawObject(),
        };
    }
}

/// <summary>Retrieves a real bank-issued confirmation / slip document.</summary>
public sealed class BankConfirmationSlipService(DownstreamHttpClient http, ModuleConfig config) : IBankConfirmationSlipService
{
    public async Task<BankConfirmationSlipResult> RetrieveAsync(RetrieveBankConfirmationRequest request, CancellationToken ct)
    {
        var res = await http.PostAsync(
            config.BankConfirmationBaseUrl,
            "/api/v1/bank-confirmation/retrieve",
            new
            {
                koreId = request.KoreId,
                bankName = request.BankName,
                bankRequestReference = request.BankRequestReference,
                settlementReference = request.SettlementReference,
                uetr = request.Uetr,
                correlationId = request.CorrelationId,
            },
            request.CorrelationId, ct);

        return new BankConfirmationSlipResult
        {
            KoreId = request.KoreId,
            CorrelationId = request.CorrelationId,
            Status = res.GetString("status") ?? (res.IsSuccess ? "UNKNOWN" : "NOT_FOUND"),
            BankReference = res.GetString("bankReference", "bank_reference"),
            BankSearchableReference = res.GetString("bankSearchableReference", "bank_searchable_reference"),
            SettlementReference = res.GetString("settlementReference", "settlement_reference"),
            ConfirmationTimestampUtc = res.GetString("confirmationTimestampUtc", "timestampUtc"),
            DocumentContentType = res.GetString("documentContentType", "contentType"),
            DocumentBase64 = res.GetString("documentBase64", "document_base64"),
            RawBankIssuedResponse = res.RawObject(),
        };
    }
}
