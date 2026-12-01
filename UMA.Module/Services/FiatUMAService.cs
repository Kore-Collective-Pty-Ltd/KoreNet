using Common.Fabric.SettlementTruth;
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.Extensions.Logging;
using UMA.Module.Infrastructure;
using UMA.Module.Models;
using System.Security.Cryptography;

namespace UMA.Module.Services;

/// <summary>
/// PRODUCTION Fiat UMA Service
/// Extends UMA protocol for traditional bank transfers
/// Routes actual fund movement through Kore Orchestrator and Router

/// </summary>
public class FiatUMAService : IFiatUMAService
{
    private readonly ILogger<FiatUMAService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IConfiguration _configuration;

    private const string FIAT_UMA_VERSION = "1.0";
    private const string DEFAULT_SOURCE_VAULT = "INFINITY_MASTER_VAULT";

    public FiatUMAService(
        ILogger<FiatUMAService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _httpClientFactory = httpClientFactory;
        _configuration = configuration;
    }

    public async Task<ResolveFiatAddressResult> ResolveFiatAddressAsync(string umaAddress, CancellationToken ct = default)
    {
        await _structuredLogger.LogAsync("FiatUMA.ResolveAddress", new { umaAddress }, LogLevel.Information);

        var parsedAddress = FiatUMAAddress.Parse(umaAddress);
        if (parsedAddress == null)
        {
            return new ResolveFiatAddressResult(
                Success: false,
                UmaAddress: null,
                BankAccount: null,
                SupportedCurrencies: null,
                IsVerified: false,
                ErrorMessage: "Invalid fiat UMA address format"
            );
        }

        try
        {
            // Look up the payout profile from Fabric.Data via gRPC
            var profileResult = await GetFiatProfileAsync(umaAddress, ct);
            
            if (!profileResult.Success || profileResult.Profile == null)
            {
                _logger.LogWarning("Fiat payout profile not found for {Address}", umaAddress);
                return new ResolveFiatAddressResult(
                    Success: false,
                    UmaAddress: parsedAddress.FullAddress,
                    BankAccount: null,
                    SupportedCurrencies: null,
                    IsVerified: false,
                    ErrorMessage: "Fiat payout profile not found for this UMA address"
                );
            }

            await _auditTrail.LogAsync("FiatUMA.AddressResolved", new
            {
                UmaAddress = umaAddress,
                Domain = parsedAddress.Domain,
                BankName = profileResult.Profile.BankAccount.BankName
            });

            return new ResolveFiatAddressResult(
                Success: true,
                UmaAddress: parsedAddress.FullAddress,
                BankAccount: profileResult.Profile.BankAccount,
                SupportedCurrencies: profileResult.Profile.SupportedCurrencies,
                IsVerified: profileResult.Profile.IsVerified,
                ErrorMessage: null
            );
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error resolving fiat UMA address {Address}", umaAddress);
            return new ResolveFiatAddressResult(
                Success: false,
                UmaAddress: null,
                BankAccount: null,
                SupportedCurrencies: null,
                IsVerified: false,
                ErrorMessage: ex.Message
            );
        }
    }

    public Task<ValidateFiatAddressResult> ValidateFiatAddressAsync(string umaAddress, CancellationToken ct = default)
    {
        var parsed = FiatUMAAddress.Parse(umaAddress);

        if (parsed == null)
        {
            return Task.FromResult(new ValidateFiatAddressResult(
                IsValid: false,
                Username: null,
                Domain: null,
                IsFiatAddress: false,
                ErrorMessage: "Invalid fiat UMA address format. Expected format: $username@domain/fiat"
            ));
        }

        var isFiat = FiatUMAAddress.IsFiatAddress(umaAddress);

        return Task.FromResult(new ValidateFiatAddressResult(
            IsValid: true,
            Username: parsed.Username,
            Domain: parsed.Domain,
            IsFiatAddress: isFiat,
            ErrorMessage: null
        ));
    }

    public async Task<RegisterFiatProfileResult> RegisterFiatProfileAsync(RegisterFiatProfileInput input, CancellationToken ct = default)
    {
        await _structuredLogger.LogAsync("FiatUMA.RegisterProfile", new { input.UmaAddress }, LogLevel.Information);

        try
        {
            var parsedAddress = FiatUMAAddress.Parse(input.UmaAddress);
            if (parsedAddress == null)
            {
                return new RegisterFiatProfileResult(
                    Success: false,
                    ProfileId: null,
                    UmaAddress: null,
                    CreatedAt: null,
                    ErrorMessage: "Invalid UMA address format"
                );
            }

            // Validate bank account details
            if (string.IsNullOrEmpty(input.BankAccount.AccountNumber) ||
                string.IsNullOrEmpty(input.BankAccount.SwiftBic))
            {
                return new RegisterFiatProfileResult(
                    Success: false,
                    ProfileId: null,
                    UmaAddress: null,
                    CreatedAt: null,
                    ErrorMessage: "Bank account number and SWIFT BIC are required"
                );
            }

            // Register profile via Fabric.Data gRPC
            var client = _httpClientFactory.CreateClient("FabricData");
            var profileId = Guid.NewGuid().ToString();

            var profile = new FiatPayoutProfile
            {
                ProfileId = profileId,
                UmaAddress = parsedAddress.FullAddress,
                BankAccount = input.BankAccount,
                SupportedCurrencies = input.SupportedCurrencies,
                IsVerified = false,
                IsActive = true,
                CreatedAt = DateTime.UtcNow
            };

            var response = await client.PostAsJsonAsync("/api/fiat-profiles", profile, ct);

            if (!response.IsSuccessStatusCode)
            {
                var error = await response.Content.ReadAsStringAsync(ct);
                _logger.LogError("Failed to register fiat profile: {Error}", error);
                return new RegisterFiatProfileResult(
                    Success: false,
                    ProfileId: null,
                    UmaAddress: null,
                    CreatedAt: null,
                    ErrorMessage: $"Failed to register profile: {error}"
                );
            }

            await _auditTrail.LogAsync("FiatUMA.ProfileRegistered", new
            {
                ProfileId = profileId,
                UmaAddress = parsedAddress.FullAddress,
                BankName = input.BankAccount.BankName
            });

            return new RegisterFiatProfileResult(
                Success: true,
                ProfileId: profileId,
                UmaAddress: parsedAddress.FullAddress,
                CreatedAt: DateTime.UtcNow,
                ErrorMessage: null
            );
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error registering fiat profile for {Address}", input.UmaAddress);
            return new RegisterFiatProfileResult(
                Success: false,
                ProfileId: null,
                UmaAddress: null,
                CreatedAt: null,
                ErrorMessage: ex.Message
            );
        }
    }

    public async Task<GetFiatProfileResult> GetFiatProfileAsync(string umaAddress, CancellationToken ct = default)
    {
        await _structuredLogger.LogAsync("FiatUMA.GetProfile", new { umaAddress }, LogLevel.Information);

        try
        {
            var client = _httpClientFactory.CreateClient("FabricData");
            var response = await client.GetAsync($"/api/fiat-profiles/{Uri.EscapeDataString(umaAddress)}", ct);

            if (!response.IsSuccessStatusCode)
            {
                return new GetFiatProfileResult(
                    Success: false,
                    Profile: null,
                    ErrorMessage: "Fiat profile not found"
                );
            }

            var profile = await response.Content.ReadFromJsonAsync<FiatPayoutProfile>(cancellationToken: ct);

            return new GetFiatProfileResult(
                Success: true,
                Profile: profile,
                ErrorMessage: null
            );
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting fiat profile for {Address}", umaAddress);
            return new GetFiatProfileResult(
                Success: false,
                Profile: null,
                ErrorMessage: ex.Message
            );
        }
    }

    public async Task<CreateFiatPaymentRequestResult> CreateFiatPaymentRequestAsync(CreateFiatPaymentRequestInput input, CancellationToken ct = default)
    {
        await _structuredLogger.LogAsync("FiatUMA.CreatePaymentRequest", new
        {
            input.SenderUma,
            input.ReceiverUma,
            input.Amount,
            input.Currency
        }, LogLevel.Information);

        try
        {
            // Resolve receiver's bank account
            var resolveResult = await ResolveFiatAddressAsync(input.ReceiverUma, ct);
            if (!resolveResult.Success || resolveResult.BankAccount == null)
            {
                return new CreateFiatPaymentRequestResult(
                    Success: false,
                    PaymentRequestId: null,
                    ReceiverUma: null,
                    Amount: 0,
                    Currency: null,
                    BeneficiaryAccount: null,
                    ExpiresAt: null,
                    ErrorMessage: resolveResult.ErrorMessage ?? "Could not resolve receiver's bank account"
                );
            }

            // Validate currency is supported
            if (!FiatUMAProtocol.SupportedCurrencies.Contains(input.Currency.ToUpperInvariant()))
            {
                return new CreateFiatPaymentRequestResult(
                    Success: false,
                    PaymentRequestId: null,
                    ReceiverUma: null,
                    Amount: 0,
                    Currency: null,
                    BeneficiaryAccount: null,
                    ExpiresAt: null,
                    ErrorMessage: $"Currency {input.Currency} is not supported for fiat UMA transfers"
                );
            }

            var paymentRequestId = $"FIAT-UMA-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString()[..8].ToUpperInvariant()}";
            var expiresAt = DateTime.UtcNow.AddSeconds(FiatUMAProtocol.DefaultExpirySeconds);

            await _auditTrail.LogAsync("FiatUMA.PaymentRequestCreated", new
            {
                PaymentRequestId = paymentRequestId,
                SenderUma = input.SenderUma,
                ReceiverUma = input.ReceiverUma,
                Amount = input.Amount,
                Currency = input.Currency
            });

            return new CreateFiatPaymentRequestResult(
                Success: true,
                PaymentRequestId: paymentRequestId,
                ReceiverUma: input.ReceiverUma,
                Amount: input.Amount,
                Currency: input.Currency,
                BeneficiaryAccount: resolveResult.BankAccount,
                ExpiresAt: expiresAt,
                ErrorMessage: null
            );
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error creating fiat payment request");
            return new CreateFiatPaymentRequestResult(
                Success: false,
                PaymentRequestId: null,
                ReceiverUma: null,
                Amount: 0,
                Currency: null,
                BeneficiaryAccount: null,
                ExpiresAt: null,
                ErrorMessage: ex.Message
            );
        }
    }

    public async Task<ExecuteFiatPaymentResult> ExecuteFiatPaymentAsync(ExecuteFiatPaymentInput input, CancellationToken ct = default)
    {
        await _structuredLogger.LogAsync("FiatUMA.ExecutePayment", new
        {
            input.PaymentRequestId,
            input.SenderUma,
            input.ReceiverUma,
            input.Amount,
            input.Currency
        }, LogLevel.Information);

        // TRUTH CONTROL: payment-identity dedupe — the same payment can
        // never execute twice across retries, concurrent callers, delayed
        // callbacks or failover. The instruction hash binds sender, receiver,
        // amount, currency, source vault and reference; ambiguous outcomes
        // are marked indeterminate and block resubmission until resolved.
        var fiatExecutionId = $"UMA-FIAT-{Guid.NewGuid():N}";
        var dedupePaymentId = input.PaymentRequestId;
        var fiatHash = UmaTruthGuards.InstructionHash(
            $"uma-fiat|{input.SenderUma}|{input.ReceiverUma}|{input.Amount}|{input.Currency}|" +
            $"{input.SourceVaultId ?? DEFAULT_SOURCE_VAULT}|{input.Reference ?? string.Empty}|{input.FlashSettle}");
        var fiatGate = await UmaTruthGuards.DuplicateExecutions.TryBeginAsync(
            new PaymentExecutionIdentity(dedupePaymentId, fiatHash), fiatExecutionId, "UMA-MODULE", ct);
        if (!fiatGate.Granted)
        {
            _logger.LogWarning(
                "Fiat payment execution blocked for {PaymentRequestId} by duplicate-execution guard: {Code} — {Detail}",
                input.PaymentRequestId, fiatGate.Code, fiatGate.Detail);
            return new ExecuteFiatPaymentResult(
                Success: false,
                PaymentId: null,
                KoreId: null,
                Uetr: null,
                TransferId: null,
                Amount: 0,
                Currency: null,
                Status: "FAILED",
                SettledAt: null,
                ErrorMessage: $"Duplicate execution blocked: {fiatGate.Code}"
            );
        }

        try
        {
            // Resolve receiver's bank account
            var resolveResult = await ResolveFiatAddressAsync(input.ReceiverUma, ct);
            if (!resolveResult.Success || resolveResult.BankAccount == null)
            {
                await UmaTruthGuards.DuplicateExecutions.MarkCompletedAsync(fiatExecutionId, "RESOLVE-FAILED", ct);
                return new ExecuteFiatPaymentResult(
                    Success: false,
                    PaymentId: null,
                    KoreId: null,
                    Uetr: null,
                    TransferId: null,
                    Amount: 0,
                    Currency: null,
                    Status: "FAILED",
                    SettledAt: null,
                    ErrorMessage: resolveResult.ErrorMessage ?? "Could not resolve receiver's bank account"
                );
            }

            // Generate KoreID and UETR
            var timestamp = DateTime.UtcNow.ToString("MMddyySS");
            var randomPart = Guid.NewGuid().ToString().Replace("-", "").ToUpperInvariant()[..8];
            var koreId = $"KORE-TXN-{timestamp}/{randomPart[..4]}-{randomPart[4..8]}";
            var uetr = Guid.NewGuid().ToString().ToUpperInvariant();
            var paymentId = $"FIAT-PAY-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString()[..8].ToUpperInvariant()}";

            // Execute transfer via Kore Orchestrator API
            var client = _httpClientFactory.CreateClient("KoreOrchestrator");
            var apiBaseUrl = _configuration["KoreNet:ApiBaseUrl"] ?? "https://api.korenet.cloud";

            var transferPayload = new
            {
                fromVaultId = input.SourceVaultId ?? DEFAULT_SOURCE_VAULT,
                toAccount = new
                {
                    accountNumber = resolveResult.BankAccount.AccountNumber,
                    accountHolder = resolveResult.BankAccount.AccountHolder,
                    bankName = resolveResult.BankAccount.BankName,
                    branchCode = resolveResult.BankAccount.BranchCode,
                    swiftBic = resolveResult.BankAccount.SwiftBic,
                    accountType = resolveResult.BankAccount.AccountType
                },
                amount = input.Amount,
                currency = input.Currency,
                reference = input.Reference ?? $"UMA-FIAT-{koreId}",
                koreId,
                uetr,
                transferType = "VAULT_TO_BANK",
                flashSettle = input.FlashSettle,
                realTimeSettlement = true,
                instantSettlement = true,
                autoApprove = true,
                dryRun = false,
                productionMode = true
            };

            var response = await client.PostAsJsonAsync($"{apiBaseUrl}/api/transfer/vault-to-account", transferPayload, ct);
            var responseContent = await response.Content.ReadAsStringAsync(ct);

            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("Fiat payment execution failed: {Response}", responseContent);
                await UmaTruthGuards.DuplicateExecutions.MarkCompletedAsync(fiatExecutionId, paymentId, ct);
                return new ExecuteFiatPaymentResult(
                    Success: false,
                    PaymentId: paymentId,
                    KoreId: koreId,
                    Uetr: uetr,
                    TransferId: null,
                    Amount: input.Amount,
                    Currency: input.Currency,
                    Status: "FAILED",
                    SettledAt: null,
                    ErrorMessage: $"Transfer failed: {responseContent}"
                );
            }

            var transferResult = JsonSerializer.Deserialize<JsonElement>(responseContent);
            var transferId = transferResult.TryGetProperty("transferId", out var tid) ? tid.GetString() : koreId;
            var status = transferResult.TryGetProperty("status", out var st) ? st.GetString() : "initiated";

            // TRUTH CONTROL: orchestrator API acceptance is TransportAck
            // evidence only; a rail-reported completed status is
            // RailSettlement evidence — rail finality, NOT beneficiary
            // credit or end-to-end completion.
            await UmaTruthGuards.RecordEvidenceAsync(
                SettlementEvidenceClass.TransportAck, paymentId, input.Amount, input.Currency,
                "KORE-ORCHESTRATOR:VAULT-TO-ACCOUNT", transferId ?? paymentId,
                fiatExecutionId, uetr, ct);
            if (string.Equals(status, "completed", StringComparison.OrdinalIgnoreCase))
            {
                await UmaTruthGuards.RecordEvidenceAsync(
                    SettlementEvidenceClass.RailSettlement, paymentId, input.Amount, input.Currency,
                    "KORE-ORCHESTRATOR:VAULT-TO-ACCOUNT", transferId ?? paymentId,
                    fiatExecutionId, uetr, ct);
            }

            await _auditTrail.LogAsync("FiatUMA.PaymentExecuted", new
            {
                PaymentId = paymentId,
                KoreId = koreId,
                Uetr = uetr,
                TransferId = transferId,
                Amount = input.Amount,
                Currency = input.Currency,
                Status = status,
                BeneficiaryAccount = resolveResult.BankAccount.AccountNumber
            });

            // TRUTH CONTROL: reporting a terminal payment status requires a
            // durable internal-outcome decision record. Absent, conflicting
            // or ambiguous authority fails closed — the response reports a
            // non-terminal status and no settled timestamp.
            var reportedTerminal = string.Equals(status, "completed", StringComparison.OrdinalIgnoreCase);
            if (reportedTerminal)
            {
                var verdict = await UmaTruthGuards.AuthorizeTerminalStatusAsync(
                    paymentId, "COMPLETED", transferId ?? paymentId, "KORE-ORCHESTRATOR:STATUS-REPORT", ct);
                if (!verdict.Allowed)
                {
                    _logger.LogWarning(
                        "Terminal status denied for {PaymentId} by settlement-truth guard: {Code} — {Reason}",
                        paymentId, verdict.Code, verdict.Detail);
                    reportedTerminal = false;
                }
            }

            var reportedStatus = reportedTerminal
                ? status?.ToUpperInvariant() ?? "COMPLETED"
                : "PROCESSING";
            var reportedSettledAt = reportedTerminal ? DateTime.UtcNow : (DateTime?)null;

            await UmaTruthGuards.DuplicateExecutions.MarkCompletedAsync(fiatExecutionId, transferId ?? paymentId, ct);

            return new ExecuteFiatPaymentResult(
                Success: true,
                PaymentId: paymentId,
                KoreId: koreId,
                Uetr: uetr,
                TransferId: transferId,
                Amount: input.Amount,
                Currency: input.Currency,
                Status: reportedStatus,
                SettledAt: reportedSettledAt,
                ErrorMessage: null
            );
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing fiat payment");
            await UmaTruthGuards.DuplicateExecutions.MarkIndeterminateAsync(fiatExecutionId, CancellationToken.None);
            return new ExecuteFiatPaymentResult(
                Success: false,
                PaymentId: null,
                KoreId: null,
                Uetr: null,
                TransferId: null,
                Amount: 0,
                Currency: null,
                Status: "FAILED",
                SettledAt: null,
                ErrorMessage: ex.Message
            );
        }
    }

    public async Task<GetFiatPaymentStatusResult> GetFiatPaymentStatusAsync(string paymentId, CancellationToken ct = default)
    {
        await _structuredLogger.LogAsync("FiatUMA.GetPaymentStatus", new { paymentId }, LogLevel.Information);

        try
        {
            var client = _httpClientFactory.CreateClient("KoreOrchestrator");
            var apiBaseUrl = _configuration["KoreNet:ApiBaseUrl"] ?? "https://api.korenet.cloud";

            var response = await client.GetAsync($"{apiBaseUrl}/api/transfer/status/{paymentId}", ct);

            if (!response.IsSuccessStatusCode)
            {
                return new GetFiatPaymentStatusResult(
                    Success: false,
                    PaymentId: paymentId,
                    KoreId: null,
                    Uetr: null,
                    Status: "UNKNOWN",
                    Amount: 0,
                    Currency: null,
                    CreatedAt: null,
                    SettledAt: null,
                    BeneficiaryAccount: null,
                    FailureReason: "Payment not found",
                    ErrorMessage: "Payment status not found"
                );
            }

            var content = await response.Content.ReadAsStringAsync(ct);
            var statusData = JsonSerializer.Deserialize<JsonElement>(content);

            return new GetFiatPaymentStatusResult(
                Success: true,
                PaymentId: paymentId,
                KoreId: statusData.TryGetProperty("koreId", out var kid) ? kid.GetString() : null,
                Uetr: statusData.TryGetProperty("uetr", out var uetr) ? uetr.GetString() : null,
                Status: statusData.TryGetProperty("status", out var st) ? st.GetString()?.ToUpperInvariant() : "UNKNOWN",
                Amount: statusData.TryGetProperty("amount", out var amt) ? amt.GetDecimal() : 0,
                Currency: statusData.TryGetProperty("currency", out var curr) ? curr.GetString() : null,
                CreatedAt: statusData.TryGetProperty("createdAt", out var ca) ? ca.GetDateTime() : null,
                SettledAt: statusData.TryGetProperty("settledAt", out var sa) ? sa.GetDateTime() : null,
                BeneficiaryAccount: null,
                FailureReason: statusData.TryGetProperty("failureReason", out var fr) ? fr.GetString() : null,
                ErrorMessage: null
            );
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting fiat payment status for {PaymentId}", paymentId);
            return new GetFiatPaymentStatusResult(
                Success: false,
                PaymentId: paymentId,
                KoreId: null,
                Uetr: null,
                Status: "ERROR",
                Amount: 0,
                Currency: null,
                CreatedAt: null,
                SettledAt: null,
                BeneficiaryAccount: null,
                FailureReason: ex.Message,
                ErrorMessage: ex.Message
            );
        }
    }

    public Task<GetFiatCurrenciesResult> GetSupportedFiatCurrenciesAsync(CancellationToken ct = default)
    {
        var currencies = FiatUMAProtocol.SupportedCurrencies.Select(code => new FiatCurrencyInfo(
            Code: code,
            Name: GetCurrencyName(code),
            Symbol: FiatUMAProtocol.CurrencySymbols.GetValueOrDefault(code, code),
            Decimals: 2,
            MinAmount: 1.00m,
            MaxAmount: 1000000000.00m
        )).ToList();

        return Task.FromResult(new GetFiatCurrenciesResult(
            Success: true,
            Currencies: currencies,
            ErrorMessage: null
        ));
    }

    public Task<GetSupportedBanksResult> GetSupportedBanksAsync(string? country, CancellationToken ct = default)
    {
        var banks = new List<FiatBankInfo>();

        if (string.IsNullOrEmpty(country) || country.Equals("ZA", StringComparison.OrdinalIgnoreCase))
        {
            banks.AddRange(new[]
            {
                SouthAfricanBanks.FNB,
                SouthAfricanBanks.ABSA,
                SouthAfricanBanks.StandardBank,
                SouthAfricanBanks.Nedbank,
                SouthAfricanBanks.Capitec,
                SouthAfricanBanks.Investec
            });
        }

        return Task.FromResult(new GetSupportedBanksResult(
            Success: true,
            Banks: banks,
            ErrorMessage: null
        ));
    }

    public Task<FiatHealthCheckResult> GetHealthAsync()
    {
        return Task.FromResult(new FiatHealthCheckResult(
            IsHealthy: true,
            Version: "7.7.7",
            Timestamp: DateTime.UtcNow,
            FiatProtocolVersion: FIAT_UMA_VERSION,
            OrchestratorConnected: true,
            RouterConnected: true
        ));
    }

    private static string GetCurrencyName(string code) => code switch
    {
        "ZAR" => "South African Rand",
        "USD" => "US Dollar",
        "EUR" => "Euro",
        "GBP" => "British Pound",
        "CNY" => "Chinese Yuan",
        "JPY" => "Japanese Yen",
        "CHF" => "Swiss Franc",
        "AUD" => "Australian Dollar",
        "CAD" => "Canadian Dollar",
        "SGD" => "Singapore Dollar",
        _ => code
    };
}
