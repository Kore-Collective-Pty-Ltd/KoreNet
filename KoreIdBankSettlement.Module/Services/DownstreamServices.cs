<<<<<<< HEAD
using System.Text.Json;
using CommonKoreIdService = Common.Fabric.Services.IKoreIdService;
using CommonKoreIdType = Common.Fabric.Services.KoreIdType;
using KoreIdBankSettlement.Module.Config;
using KoreIdBankSettlement.Module.Models;
using KoreIdBankSettlement.Module.Util;

namespace KoreIdBankSettlement.Module.Services;

/// <summary>Resolves a KoreID to its linked bank account via the approved production service.</summary>
public sealed class AccountResolutionService(
    DownstreamHttpClient http,
    ModuleConfig config,
    CommonKoreIdService koreIdService,
    ILogger<AccountResolutionService> logger) : IAccountResolutionService
{
    private static readonly Lazy<IReadOnlyDictionary<string, CurrentKoreIdRecord>> CurrentRecords =
        new(LoadCurrentRecords);

    public async Task<AccountResult> ResolveAsync(string koreId, string? accountIdentifier, string correlationId, CancellationToken ct)
    {
        var koreIdType = koreIdService.GetKoreIdType(koreId);
        if (koreIdType == CommonKoreIdType.Payment && CurrentRecords.Value.TryGetValue(koreId, out var record))
        {
            var payment = record.Payment;
            if (payment is null || string.IsNullOrWhiteSpace(payment.BeneficiaryAccount))
            {
                logger.LogWarning(
                    "{CorrelationId} payment KoreID {KoreId} has no beneficiary account in canonical registry",
                    correlationId, koreId);
                return Unresolved(accountIdentifier, record, koreIdType);
            }

            if (!string.IsNullOrWhiteSpace(accountIdentifier) &&
                !string.Equals(accountIdentifier.Trim(), payment.BeneficiaryAccount, StringComparison.Ordinal))
            {
                logger.LogWarning(
                    "{CorrelationId} operator account does not match canonical payment beneficiary for {KoreId}",
                    correlationId, koreId);
                return Unresolved(accountIdentifier, record, koreIdType);
            }

            return new AccountResult
            {
                Resolved = true,
                Eligible = string.Equals(payment.TrustStatus, "ACTIVE", StringComparison.OrdinalIgnoreCase),
                BankName = payment.BankName ?? string.Empty,
                AccountIdentifierMasked = AccountMasking.Mask(payment.BeneficiaryAccount),
                Uetr = payment.Uetr,
                Currency = payment.Currency,
                BankBic = payment.BankSwift,
                CanonicalDisplayId = record.CanonicalDisplayId,
                KoreIdType = koreIdType.ToString(),
                ResolutionSource = record.Source,
            };
        }

        var res = await http.PostAsync(
            config.AccountResolutionBaseUrl,
            "/api/v1/accounts/resolve",
            new { koreId, accountIdentifier, correlationId },
            correlationId, ct);

        if (!res.IsSuccess)
        {
            logger.LogWarning(
                "{CorrelationId} account resolver returned HTTP {StatusCode} for KoreID type {KoreIdType}",
                correlationId, res.StatusCode, koreIdType);
            return Unresolved(accountIdentifier, null, koreIdType);
        }

        var resolvedAccount = res.GetString("accountIdentifier", "account_identifier", "linkedAccount");
        return new AccountResult
        {
            Resolved = res.GetBool("resolved") ?? (resolvedAccount is not null),
            Eligible = res.GetBool("eligible", "settlementEligible") ?? false,
            BankName = res.GetString("bankName", "bank_name") ?? string.Empty,
            AccountIdentifierMasked = AccountMasking.Mask(resolvedAccount ?? accountIdentifier),
            Uetr = res.GetString("uetr", "UETR"),
            Currency = res.GetString("currency"),
            BankBic = res.GetString("bankBic", "bankSwift", "swift", "bic"),
            KoreIdType = koreIdType.ToString(),
            ResolutionSource = config.AccountResolutionBaseUrl.ToString(),
        };
    }

    private static AccountResult Unresolved(
        string? accountIdentifier, CurrentKoreIdRecord? record, CommonKoreIdType koreIdType) => new()
    {
        Resolved = false,
        Eligible = false,
        BankName = string.Empty,
        AccountIdentifierMasked = AccountMasking.Mask(accountIdentifier),
        CanonicalDisplayId = record?.CanonicalDisplayId,
        KoreIdType = koreIdType.ToString(),
        ResolutionSource = record?.Source,
    };

    private static IReadOnlyDictionary<string, CurrentKoreIdRecord> LoadCurrentRecords()
    {
        var path = Path.Combine(AppContext.BaseDirectory, "Data", "current-koreid-records.json");
        using var stream = File.OpenRead(path);
        var registry = JsonSerializer.Deserialize<CurrentKoreIdRegistry>(stream, new JsonSerializerOptions
        {
            PropertyNameCaseInsensitive = true,
        });
        return registry?.Records
               ?? throw new InvalidOperationException("Canonical current KoreID registry is missing records.");
    }

    private sealed record CurrentKoreIdRegistry(Dictionary<string, CurrentKoreIdRecord> Records);
    private sealed record CurrentKoreIdRecord(
        string CanonicalDisplayId,
        string CanonicalTypeCode,
        string CanonicalType,
        string Source,
        CurrentPaymentRecord? Payment);
    private sealed record CurrentPaymentRecord(
        string? TransferId,
        string? Uetr,
        string? Amount,
        string? Currency,
        string? BeneficiaryAccount,
        string? BeneficiaryName,
        string? BankName,
        string? BankSwift,
        string? BranchCode,
        string? TrustStatus);
}

/// <summary>Executes a real FORCE RESETTLE against the production settlement orchestrator.</summary>
public sealed class SettlementOrchestrationService(DownstreamHttpClient http, ModuleConfig config) : ISettlementOrchestrationService
{
    public async Task<SettlementResult> ForceResettleAsync(ForceBankSettlementRequest request, AccountResult account, CancellationToken ct)
    {
        var res = await http.PostAsync(
            config.SettlementOrchestrationBaseUrl,
            "/api/v1/settlement/force-settle",
            new
            {
                koreId = request.KoreId,
                bankRequestReference = request.BankRequestReference,
                bankName = request.BankName,
                settlementRail = request.SettlementRail,
                railId = request.SettlementRail,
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
            "/api/v1/resync/force-resync",
            new
            {
                koreId = request.KoreId,
                settlementRail = request.SettlementRail,
                railId = request.SettlementRail,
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
    public async Task<Pacs028Result> SubmitNudgeAsync(ForceBankSettlementRequest request, AccountResult account, SettlementResult settlement, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(account.BankBic))
        {
            return new Pacs028Result
            {
                Status = "UNSUPPORTED",
                Supported = false,
                BankOrNetworkResponse = "Beneficiary BIC is unavailable; PACS.028 was not transmitted.",
            };
        }

        if (string.IsNullOrWhiteSpace(config.PcrWebhookSecret))
        {
            return new Pacs028Result
            {
                Status = "UNSUPPORTED",
                Supported = false,
                BankOrNetworkResponse = "PCR webhook signing secret is not provisioned; authenticated PACS.028 nudge was not transmitted.",
            };
        }

        var res = await http.PostHmacAsync(
            config.PaymentReconcilerBaseUrl,
            "/api/v1/confirmations/nudge/historical",
            new
            {
                bankBics = new[] { account.BankBic },
                maxBatch = 1,
                execute = true,
                correlationId = request.CorrelationId,
            },
            request.CorrelationId, config.PcrWebhookSecret, ct);

        var supported = res.GetBool("supported") ?? (res.StatusCode != 501 && res.StatusCode != 415);
        return new Pacs028Result
        {
            Status = res.GetString("status") ?? (supported ? (res.IsSuccess ? "UNKNOWN" : "FAILED") : "UNSUPPORTED"),
            Supported = supported,
            MessageId = res.GetString("messageId", "message_id", "batchId"),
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
        var uetr = settlement.SettlementReference;
        if (string.IsNullOrWhiteSpace(uetr))
        {
            return new BankAcknowledgementResult
            {
                Status = "NOT_FOUND",
                ResponseMessage = "No UETR or settlement reference is available for bank acknowledgement lookup.",
            };
        }

        var res = await http.PostAsync(
            config.PaymentReconcilerBaseUrl,
            "/api/v1/confirmations/reconcile/historical",
            new { uetrs = new[] { uetr }, correlationId = request.CorrelationId },
            request.CorrelationId, ct);

        JsonElement? outcome = null;
        if (res.Body.ValueKind == JsonValueKind.Object &&
            res.Body.TryGetProperty("outcomes", out var outcomes) &&
            outcomes.ValueKind == JsonValueKind.Array)
        {
            outcome = outcomes.EnumerateArray().FirstOrDefault(item =>
                item.ValueKind == JsonValueKind.Object &&
                item.TryGetProperty("uetr", out var itemUetr) &&
                string.Equals(itemUetr.GetString(), uetr, StringComparison.OrdinalIgnoreCase));
        }

        string? GetOutcomeString(params string[] names)
        {
            if (outcome is not { ValueKind: JsonValueKind.Object } item) return null;
            foreach (var name in names)
                if (item.TryGetProperty(name, out var value) && value.ValueKind == JsonValueKind.String)
                    return value.GetString();
            return null;
        }

        return new BankAcknowledgementResult
        {
            Status = GetOutcomeString("status") ?? (res.IsSuccess ? "NOT_FOUND" : "FAILED"),
            TimestampUtc = GetOutcomeString("timestamp", "capturedAt"),
            BankReference = GetOutcomeString("bankReference"),
            BankSearchableReference = GetOutcomeString("bankReference"),
            ResponseCode = GetOutcomeString("evidenceSource"),
            ResponseMessage = GetOutcomeString("detail"),
            RawBankIssuedResponse = res.RawObject(),
        };
    }
}

/// <summary>Retrieves a real bank-issued confirmation / slip document.</summary>
public sealed class BankConfirmationSlipService(DownstreamHttpClient http, ModuleConfig config) : IBankConfirmationSlipService
{
    public async Task<BankConfirmationSlipResult> RetrieveAsync(RetrieveBankConfirmationRequest request, CancellationToken ct)
    {
        var uetr = request.Uetr ?? request.SettlementReference;
        if (string.IsNullOrWhiteSpace(uetr))
        {
            return new BankConfirmationSlipResult
            {
                KoreId = request.KoreId,
                CorrelationId = request.CorrelationId,
                Status = "NOT_FOUND",
                RawBankIssuedResponse = new { detail = "A UETR or settlement reference is required to retrieve bank confirmation evidence." },
            };
        }

        var res = await http.PostAsync(
            config.PaymentReconcilerBaseUrl,
            "/api/v1/confirmations/reconcile/historical",
            new { uetrs = new[] { uetr }, correlationId = request.CorrelationId },
            request.CorrelationId, ct);

        var outcome = TryGetConfirmationOutcome(res.Body, uetr);

        return new BankConfirmationSlipResult
        {
            KoreId = request.KoreId,
            CorrelationId = request.CorrelationId,
            Status = outcome?.Status ?? (res.IsSuccess ? "NOT_FOUND" : "FAILED"),
            BankReference = outcome?.BankReference,
            BankSearchableReference = outcome?.BankReference,
            SettlementReference = request.SettlementReference,
            ConfirmationTimestampUtc = outcome?.ConfirmedAt,
            RawBankIssuedResponse = res.RawObject(),
        };
    }

    private static ConfirmationOutcome? TryGetConfirmationOutcome(JsonElement body, string uetr)
    {
        if (body.ValueKind != JsonValueKind.Object ||
            !body.TryGetProperty("outcomes", out var outcomes) ||
            outcomes.ValueKind != JsonValueKind.Array)
        {
            return null;
        }

        foreach (var item in outcomes.EnumerateArray())
        {
            if (item.ValueKind != JsonValueKind.Object) continue;
            var itemUetr = GetString(item, "uetr");
            if (!string.Equals(itemUetr, uetr, StringComparison.OrdinalIgnoreCase)) continue;

            return new ConfirmationOutcome(
                GetString(item, "status") ?? "NOT_FOUND",
                GetString(item, "bankReference", "bank_reference", "confirmationReference"),
                GetString(item, "confirmedAt", "confirmationTimestampUtc", "timestampUtc"));
        }

        return null;
    }

    private static string? GetString(JsonElement item, params string[] names)
    {
        foreach (var name in names)
        {
            if (item.TryGetProperty(name, out var value) && value.ValueKind == JsonValueKind.String)
                return value.GetString();
        }
        return null;
    }

    private sealed record ConfirmationOutcome(string Status, string? BankReference, string? ConfirmedAt);
}
=======
using System.Text.Json;
using CommonKoreIdService = Common.Fabric.Services.IKoreIdService;
using CommonKoreIdType = Common.Fabric.Services.KoreIdType;
using KoreIdBankSettlement.Module.Config;
using KoreIdBankSettlement.Module.Models;
using KoreIdBankSettlement.Module.Util;

namespace KoreIdBankSettlement.Module.Services;

/// <summary>Resolves a KoreID to its linked bank account via the approved production service.</summary>
public sealed class AccountResolutionService(
    DownstreamHttpClient http,
    ModuleConfig config,
    CommonKoreIdService koreIdService,
    ILogger<AccountResolutionService> logger) : IAccountResolutionService
{
    private static readonly Lazy<IReadOnlyDictionary<string, CurrentKoreIdRecord>> CurrentRecords =
        new(LoadCurrentRecords);

    public async Task<AccountResult> ResolveAsync(string koreId, string? accountIdentifier, string correlationId, CancellationToken ct)
    {
        var koreIdType = koreIdService.GetKoreIdType(koreId);
        if (koreIdType == CommonKoreIdType.Payment && CurrentRecords.Value.TryGetValue(koreId, out var record))
        {
            var payment = record.Payment;
            if (payment is null || string.IsNullOrWhiteSpace(payment.BeneficiaryAccount))
            {
                logger.LogWarning(
                    "{CorrelationId} payment KoreID {KoreId} has no beneficiary account in canonical registry",
                    correlationId, koreId);
                return Unresolved(accountIdentifier, record, koreIdType);
            }

            if (!string.IsNullOrWhiteSpace(accountIdentifier) &&
                !string.Equals(accountIdentifier.Trim(), payment.BeneficiaryAccount, StringComparison.Ordinal))
            {
                logger.LogWarning(
                    "{CorrelationId} operator account does not match canonical payment beneficiary for {KoreId}",
                    correlationId, koreId);
                return Unresolved(accountIdentifier, record, koreIdType);
            }

            return new AccountResult
            {
                Resolved = true,
                Eligible = string.Equals(payment.TrustStatus, "ACTIVE", StringComparison.OrdinalIgnoreCase),
                BankName = payment.BankName ?? string.Empty,
                AccountIdentifierMasked = AccountMasking.Mask(payment.BeneficiaryAccount),
                Uetr = payment.Uetr,
                Currency = payment.Currency,
                BankBic = payment.BankSwift,
                CanonicalDisplayId = record.CanonicalDisplayId,
                KoreIdType = koreIdType.ToString(),
                ResolutionSource = record.Source,
            };
        }

        var res = await http.PostAsync(
            config.AccountResolutionBaseUrl,
            "/api/v1/accounts/resolve",
            new { koreId, accountIdentifier, correlationId },
            correlationId, ct);

        if (!res.IsSuccess)
        {
            logger.LogWarning(
                "{CorrelationId} account resolver returned HTTP {StatusCode} for KoreID type {KoreIdType}",
                correlationId, res.StatusCode, koreIdType);
            return Unresolved(accountIdentifier, null, koreIdType);
        }

        var resolvedAccount = res.GetString("accountIdentifier", "account_identifier", "linkedAccount");
        return new AccountResult
        {
            Resolved = res.GetBool("resolved") ?? (resolvedAccount is not null),
            Eligible = res.GetBool("eligible", "settlementEligible") ?? false,
            BankName = res.GetString("bankName", "bank_name") ?? string.Empty,
            AccountIdentifierMasked = AccountMasking.Mask(resolvedAccount ?? accountIdentifier),
            Uetr = res.GetString("uetr", "UETR"),
            Currency = res.GetString("currency"),
            BankBic = res.GetString("bankBic", "bankSwift", "swift", "bic"),
            KoreIdType = koreIdType.ToString(),
            ResolutionSource = config.AccountResolutionBaseUrl.ToString(),
        };
    }

    private static AccountResult Unresolved(
        string? accountIdentifier, CurrentKoreIdRecord? record, CommonKoreIdType koreIdType) => new()
    {
        Resolved = false,
        Eligible = false,
        BankName = string.Empty,
        AccountIdentifierMasked = AccountMasking.Mask(accountIdentifier),
        CanonicalDisplayId = record?.CanonicalDisplayId,
        KoreIdType = koreIdType.ToString(),
        ResolutionSource = record?.Source,
    };

    private static IReadOnlyDictionary<string, CurrentKoreIdRecord> LoadCurrentRecords()
    {
        var path = Path.Combine(AppContext.BaseDirectory, "Data", "current-koreid-records.json");
        using var stream = File.OpenRead(path);
        var registry = JsonSerializer.Deserialize<CurrentKoreIdRegistry>(stream, new JsonSerializerOptions
        {
            PropertyNameCaseInsensitive = true,
        });
        return registry?.Records
               ?? throw new InvalidOperationException("Canonical current KoreID registry is missing records.");
    }

    private sealed record CurrentKoreIdRegistry(Dictionary<string, CurrentKoreIdRecord> Records);
    private sealed record CurrentKoreIdRecord(
        string CanonicalDisplayId,
        string CanonicalTypeCode,
        string CanonicalType,
        string Source,
        CurrentPaymentRecord? Payment);
    private sealed record CurrentPaymentRecord(
        string? TransferId,
        string? Uetr,
        string? Amount,
        string? Currency,
        string? BeneficiaryAccount,
        string? BeneficiaryName,
        string? BankName,
        string? BankSwift,
        string? BranchCode,
        string? TrustStatus);
}

/// <summary>Executes a real FORCE RESETTLE against the production settlement orchestrator.</summary>
public sealed class SettlementOrchestrationService(DownstreamHttpClient http, ModuleConfig config) : ISettlementOrchestrationService
{
    public async Task<SettlementResult> ForceResettleAsync(ForceBankSettlementRequest request, AccountResult account, CancellationToken ct)
    {
        var res = await http.PostAsync(
            config.SettlementOrchestrationBaseUrl,
            "/api/v1/settlement/force-settle",
            new
            {
                koreId = request.KoreId,
                bankRequestReference = request.BankRequestReference,
                bankName = request.BankName,
                settlementRail = request.SettlementRail,
                railId = request.SettlementRail,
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
            "/api/v1/resync/force-resync",
            new
            {
                koreId = request.KoreId,
                settlementRail = request.SettlementRail,
                railId = request.SettlementRail,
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
    public async Task<Pacs028Result> SubmitNudgeAsync(ForceBankSettlementRequest request, AccountResult account, SettlementResult settlement, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(account.BankBic))
        {
            return new Pacs028Result
            {
                Status = "UNSUPPORTED",
                Supported = false,
                BankOrNetworkResponse = "Beneficiary BIC is unavailable; PACS.028 was not transmitted.",
            };
        }

        var res = await http.PostHmacAsync(
            config.PaymentReconcilerBaseUrl,
            "/api/v1/confirmations/nudge/historical",
            new
            {
                bankBics = new[] { account.BankBic },
                maxBatch = 1,
                execute = true,
                correlationId = request.CorrelationId,
            },
            request.CorrelationId, config.PcrWebhookSecret, ct);

        var supported = res.GetBool("supported") ?? (res.StatusCode != 501 && res.StatusCode != 415);
        return new Pacs028Result
        {
            Status = res.GetString("status") ?? (supported ? (res.IsSuccess ? "UNKNOWN" : "FAILED") : "UNSUPPORTED"),
            Supported = supported,
            MessageId = res.GetString("messageId", "message_id", "batchId"),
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
        var uetr = settlement.SettlementReference;
        if (string.IsNullOrWhiteSpace(uetr))
        {
            return new BankAcknowledgementResult
            {
                Status = "NOT_FOUND",
                ResponseMessage = "No UETR or settlement reference is available for bank acknowledgement lookup.",
            };
        }

        var res = await http.PostAsync(
            config.PaymentReconcilerBaseUrl,
            "/api/v1/confirmations/reconcile/historical",
            new { uetrs = new[] { uetr }, correlationId = request.CorrelationId },
            request.CorrelationId, ct);

        JsonElement? outcome = null;
        if (res.Body.ValueKind == JsonValueKind.Object &&
            res.Body.TryGetProperty("outcomes", out var outcomes) &&
            outcomes.ValueKind == JsonValueKind.Array)
        {
            outcome = outcomes.EnumerateArray().FirstOrDefault(item =>
                item.ValueKind == JsonValueKind.Object &&
                item.TryGetProperty("uetr", out var itemUetr) &&
                string.Equals(itemUetr.GetString(), uetr, StringComparison.OrdinalIgnoreCase));
        }

        string? GetOutcomeString(params string[] names)
        {
            if (outcome is not { ValueKind: JsonValueKind.Object } item) return null;
            foreach (var name in names)
                if (item.TryGetProperty(name, out var value) && value.ValueKind == JsonValueKind.String)
                    return value.GetString();
            return null;
        }

        return new BankAcknowledgementResult
        {
            Status = GetOutcomeString("status") ?? (res.IsSuccess ? "NOT_FOUND" : "FAILED"),
            TimestampUtc = GetOutcomeString("timestamp", "capturedAt"),
            BankReference = GetOutcomeString("bankReference"),
            BankSearchableReference = GetOutcomeString("bankReference"),
            ResponseCode = GetOutcomeString("evidenceSource"),
            ResponseMessage = GetOutcomeString("detail"),
            RawBankIssuedResponse = res.RawObject(),
        };
    }
}

/// <summary>Retrieves a real bank-issued confirmation / slip document.</summary>
public sealed class BankConfirmationSlipService(DownstreamHttpClient http, ModuleConfig config) : IBankConfirmationSlipService
{
    public async Task<BankConfirmationSlipResult> RetrieveAsync(RetrieveBankConfirmationRequest request, CancellationToken ct)
    {
        var uetr = request.Uetr ?? request.SettlementReference;
        if (string.IsNullOrWhiteSpace(uetr))
        {
            return new BankConfirmationSlipResult
            {
                KoreId = request.KoreId,
                CorrelationId = request.CorrelationId,
                Status = "NOT_FOUND",
                RawBankIssuedResponse = new { detail = "A UETR or settlement reference is required to retrieve bank confirmation evidence." },
            };
        }

        var res = await http.PostAsync(
            config.PaymentReconcilerBaseUrl,
            "/api/v1/confirmations/reconcile/historical",
            new { uetrs = new[] { uetr }, correlationId = request.CorrelationId },
            request.CorrelationId, ct);

        var outcome = TryGetConfirmationOutcome(res.Body, uetr);

        return new BankConfirmationSlipResult
        {
            KoreId = request.KoreId,
            CorrelationId = request.CorrelationId,
            Status = outcome?.Status ?? (res.IsSuccess ? "NOT_FOUND" : "FAILED"),
            BankReference = outcome?.BankReference,
            BankSearchableReference = outcome?.BankReference,
            SettlementReference = request.SettlementReference,
            ConfirmationTimestampUtc = outcome?.ConfirmedAt,
            RawBankIssuedResponse = res.RawObject(),
        };
    }

    private static ConfirmationOutcome? TryGetConfirmationOutcome(JsonElement body, string uetr)
    {
        if (body.ValueKind != JsonValueKind.Object ||
            !body.TryGetProperty("outcomes", out var outcomes) ||
            outcomes.ValueKind != JsonValueKind.Array)
        {
            return null;
        }

        foreach (var item in outcomes.EnumerateArray())
        {
            if (item.ValueKind != JsonValueKind.Object) continue;
            var itemUetr = GetString(item, "uetr");
            if (!string.Equals(itemUetr, uetr, StringComparison.OrdinalIgnoreCase)) continue;

            return new ConfirmationOutcome(
                GetString(item, "status") ?? "NOT_FOUND",
                GetString(item, "bankReference", "bank_reference", "confirmationReference"),
                GetString(item, "confirmedAt", "confirmationTimestampUtc", "timestampUtc"));
        }

        return null;
    }

    private static string? GetString(JsonElement item, params string[] names)
    {
        foreach (var name in names)
        {
            if (item.TryGetProperty(name, out var value) && value.ValueKind == JsonValueKind.String)
                return value.GetString();
        }
        return null;
    }

    private sealed record ConfirmationOutcome(string Status, string? BankReference, string? ConfirmedAt);
}
>>>>>>> origin/main
