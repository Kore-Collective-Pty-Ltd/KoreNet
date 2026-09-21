using System.Collections.Concurrent;
using System.Net.Http.Headers;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using System.Text.RegularExpressions;
using KoreNet.API.Messaging;

namespace KoreNet.API.Services.AbnAmro;

public sealed class AbnAmroAccountActivityRequest
{
    public string AccountNumber { get; set; } = string.Empty;
    [JsonConverter(typeof(JsonStringEnumConverter))]
    public AbnAmroRail Rail { get; set; } = AbnAmroRail.Sandbox;
    public DateOnly? DateFrom { get; set; }
    public DateOnly? DateTo { get; set; }
    public string? NextPageKey { get; set; }
    public string? ActivityType { get; set; }
    public string? Status { get; set; }
    public string? CorrelationId { get; set; }
}

public sealed class AbnAmroAccountInformationResult
{
    public bool Success { get; init; }
    public bool Transmitted { get; init; }
    public string Operation { get; init; } = string.Empty;
    public string AccountNumber { get; init; } = string.Empty;
    public string Rail { get; init; } = string.Empty;
    public string CorrelationId { get; init; } = string.Empty;
    public DateTimeOffset RetrievedAtUtc { get; init; } = DateTimeOffset.UtcNow;
    public JsonElement? BankData { get; init; }
    public string? Error { get; init; }
}

public sealed class AbnAmroPaymentActivityValidationRequest
{
    public string AccountNumber { get; set; } = string.Empty;
    [JsonConverter(typeof(JsonStringEnumConverter))]
    public AbnAmroRail Rail { get; set; } = AbnAmroRail.Sandbox;
    public DateOnly DateFrom { get; set; }
    public DateOnly DateTo { get; set; }
    public string? TransactionId { get; set; }
    public decimal? Amount { get; set; }
    public string? Currency { get; set; }
    public DateOnly? BookDate { get; set; }
    public string? Reference { get; set; }
    public string? CreditDebitIndicator { get; set; }
    public string? CounterpartyAccountNumber { get; set; }
    public int MaxPages { get; set; } = 20;
    public string? CorrelationId { get; set; }
}

public sealed class AbnAmroPaymentActivityValidationResult
{
    public bool Success { get; init; }
    public bool MatchFound { get; init; }
    public bool Ambiguous { get; init; }
    public int MatchCount { get; init; }
    public int PagesScanned { get; init; }
    public int RecordsScanned { get; init; }
    public string AccountNumber { get; init; } = string.Empty;
    public string Rail { get; init; } = string.Empty;
    public string CorrelationId { get; init; } = string.Empty;
    public string EvidenceClassification { get; init; } =
        "BANK_ORIGINATED_ACCOUNT_ACTIVITY";
    public bool ProvesSettlementFinality { get; init; }
    public DateTimeOffset RetrievedAtUtc { get; init; } = DateTimeOffset.UtcNow;
    public JsonElement? BankRecord { get; init; }
    public string? BankRecordSha256 { get; init; }
    public string? Error { get; init; }
}

public interface IAbnAmroAccountInformationService
{
    Task<AbnAmroAccountInformationResult> GetDetailsAsync(
        string accountNumber,
        AbnAmroRail rail,
        string? correlationId = null,
        CancellationToken cancellationToken = default);

    Task<AbnAmroAccountInformationResult> GetBalancesAsync(
        string accountNumber,
        AbnAmroRail rail,
        string? balanceType = null,
        string? correlationId = null,
        CancellationToken cancellationToken = default);

    Task<AbnAmroAccountInformationResult> GetActivitiesAsync(
        AbnAmroAccountActivityRequest request,
        CancellationToken cancellationToken = default);

    Task<AbnAmroAccountInformationResult> GetBatchTransactionsAsync(
        string accountNumber,
        string batchTransactionId,
        AbnAmroRail rail,
        string? nextPageKey = null,
        string? correlationId = null,
        CancellationToken cancellationToken = default);

    Task<AbnAmroPaymentActivityValidationResult> FindPaymentActivityAsync(
        AbnAmroPaymentActivityValidationRequest request,
        CancellationToken cancellationToken = default);
}

public sealed class AbnAmroAccountInformationService : IAbnAmroAccountInformationService
{
    public const string DefaultDirectScope =
        AbnAmroAccountInformationCredentialResolver.DirectScope;

    private static readonly Regex DutchIbanPattern = new(
        "^NL[0-9]{2}[A-Z]{4}[0-9]{10}$",
        RegexOptions.CultureInvariant);
    private static readonly Regex BatchIdPattern = new(
        "^[0-9A-Z]{8,64}$",
        RegexOptions.CultureInvariant);
    private static readonly HashSet<string> BalanceTypes = new(StringComparer.Ordinal)
    {
        "BOOKBALANCE",
        "VALUEBALANCE",
        "BOOKBALANCEINCLUDINGRESERVATION",
    };
    private static readonly HashSet<string> ActivityTypes = new(StringComparer.Ordinal)
    {
        "BOOKED",
        "RESERVATION",
    };
    private static readonly HashSet<string> ActivityStatuses = new(StringComparer.Ordinal)
    {
        "ACTIVE",
        "CANCELLED",
        "BOOKED",
    };
    private static readonly TimeSpan TokenSkew = TimeSpan.FromMinutes(1);

    private readonly IConfiguration _configuration;
    private readonly IAbnAmroAccountInformationCredentialProvider _credentials;
    private readonly IAbnAmroMtlsTransport _transport;
    private readonly IEventPublisher _events;
    private readonly ILogger<AbnAmroAccountInformationService> _logger;
    private readonly ConcurrentDictionary<string, TokenEntry> _tokens = new(StringComparer.Ordinal);
    private readonly ConcurrentDictionary<string, SemaphoreSlim> _tokenLocks = new(StringComparer.Ordinal);

    public AbnAmroAccountInformationService(
        IConfiguration configuration,
        IAbnAmroAccountInformationCredentialProvider credentials,
        IAbnAmroMtlsTransport transport,
        IEventPublisher events,
        ILogger<AbnAmroAccountInformationService> logger)
    {
        _configuration = configuration;
        _credentials = credentials;
        _transport = transport;
        _events = events;
        _logger = logger;
    }

    public Task<AbnAmroAccountInformationResult> GetDetailsAsync(
        string accountNumber,
        AbnAmroRail rail,
        string? correlationId = null,
        CancellationToken cancellationToken = default) =>
        GetAsync(
            "details",
            accountNumber,
            rail,
            $"/v1/accounts/{NormalizeAccountNumber(accountNumber)}/details",
            correlationId,
            cancellationToken);

    public Task<AbnAmroAccountInformationResult> GetBalancesAsync(
        string accountNumber,
        AbnAmroRail rail,
        string? balanceType = null,
        string? correlationId = null,
        CancellationToken cancellationToken = default)
    {
        var normalizedType = NormalizeOptional(balanceType);
        if (normalizedType is not null && !BalanceTypes.Contains(normalizedType))
        {
            return Task.FromResult(Failure(
                "balances",
                accountNumber,
                rail,
                correlationId,
                "balanceType is invalid."));
        }

        var query = normalizedType is null
            ? string.Empty
            : $"?balanceType={Uri.EscapeDataString(normalizedType)}";
        return GetAsync(
            "balances",
            accountNumber,
            rail,
            $"/v1/accounts/{NormalizeAccountNumber(accountNumber)}/balances{query}",
            correlationId,
            cancellationToken);
    }

    public Task<AbnAmroAccountInformationResult> GetActivitiesAsync(
        AbnAmroAccountActivityRequest request,
        CancellationToken cancellationToken = default)
    {
        var today = DateOnly.FromDateTime(DateTime.UtcNow);
        if (request.DateFrom.HasValue
            && request.DateTo.HasValue
            && request.DateFrom.Value > request.DateTo.Value)
        {
            return Task.FromResult(Failure(
                "activities",
                request.AccountNumber,
                request.Rail,
                request.CorrelationId,
                "dateFrom must not be after dateTo."));
        }

        if (request.DateFrom.HasValue && request.DateFrom.Value < today.AddMonths(-18))
        {
            return Task.FromResult(Failure(
                "activities",
                request.AccountNumber,
                request.Rail,
                request.CorrelationId,
                "dateFrom must be within the last 18 months."));
        }

        if (request.DateTo.HasValue && request.DateTo.Value > today)
        {
            return Task.FromResult(Failure(
                "activities",
                request.AccountNumber,
                request.Rail,
                request.CorrelationId,
                "dateTo must not be in the future."));
        }

        if (!string.IsNullOrWhiteSpace(request.NextPageKey)
            && request.NextPageKey.Trim().Length > 512)
        {
            return Task.FromResult(Failure(
                "activities",
                request.AccountNumber,
                request.Rail,
                request.CorrelationId,
                "nextPageKey must not exceed 512 characters."));
        }

        var activityType = NormalizeOptional(request.ActivityType);
        if (activityType is not null && !ActivityTypes.Contains(activityType))
        {
            return Task.FromResult(Failure(
                "activities",
                request.AccountNumber,
                request.Rail,
                request.CorrelationId,
                "activityType is invalid."));
        }

        var status = NormalizeOptional(request.Status);
        if (status is not null && !ActivityStatuses.Contains(status))
        {
            return Task.FromResult(Failure(
                "activities",
                request.AccountNumber,
                request.Rail,
                request.CorrelationId,
                "status is invalid."));
        }

        var query = new List<KeyValuePair<string, string>>();
        AddQuery(query, "dateFrom", request.DateFrom?.ToString("yyyy-MM-dd"));
        AddQuery(query, "dateTo", request.DateTo?.ToString("yyyy-MM-dd"));
        AddQuery(query, "nextPageKey", request.NextPageKey);
        AddQuery(query, "activityType", activityType);
        AddQuery(query, "status", status);

        return GetAsync(
            "activities",
            request.AccountNumber,
            request.Rail,
            $"/v1/accounts/{NormalizeAccountNumber(request.AccountNumber)}/activities{BuildQuery(query)}",
            request.CorrelationId,
            cancellationToken);
    }

    public Task<AbnAmroAccountInformationResult> GetBatchTransactionsAsync(
        string accountNumber,
        string batchTransactionId,
        AbnAmroRail rail,
        string? nextPageKey = null,
        string? correlationId = null,
        CancellationToken cancellationToken = default)
    {
        var normalizedBatchId = batchTransactionId.Trim().ToUpperInvariant();
        if (!BatchIdPattern.IsMatch(normalizedBatchId))
        {
            return Task.FromResult(Failure(
                "batch-transactions",
                accountNumber,
                rail,
                correlationId,
                "batchTransactionId is invalid."));
        }

        var query = new List<KeyValuePair<string, string>>();
        AddQuery(query, "nextPageKey", nextPageKey);
        return GetAsync(
            "batch-transactions",
            accountNumber,
            rail,
            $"/v1/accounts/{NormalizeAccountNumber(accountNumber)}/batch-transactions/{Uri.EscapeDataString(normalizedBatchId)}{BuildQuery(query)}",
            correlationId,
            cancellationToken);
    }

    public async Task<AbnAmroPaymentActivityValidationResult> FindPaymentActivityAsync(
        AbnAmroPaymentActivityValidationRequest request,
        CancellationToken cancellationToken = default)
    {
        var correlationId = string.IsNullOrWhiteSpace(request.CorrelationId)
            ? Guid.NewGuid().ToString()
            : request.CorrelationId.Trim();
        var accountNumber = NormalizeAccountNumber(request.AccountNumber);
        var validationError = ValidatePaymentActivityRequest(request, accountNumber);
        if (validationError is not null)
        {
            return ValidationFailure(request, accountNumber, correlationId, validationError);
        }

        var matches = new List<JsonElement>();
        var seenPageKeys = new HashSet<string>(StringComparer.Ordinal);
        string? nextPageKey = null;
        var pagesScanned = 0;
        var recordsScanned = 0;

        do
        {
            var page = await GetActivitiesAsync(
                new AbnAmroAccountActivityRequest
                {
                    AccountNumber = accountNumber,
                    Rail = request.Rail,
                    DateFrom = request.DateFrom,
                    DateTo = request.DateTo,
                    NextPageKey = nextPageKey,
                    ActivityType = "BOOKED",
                    CorrelationId = correlationId,
                },
                cancellationToken);
            if (!page.Success || !page.BankData.HasValue)
            {
                return ValidationFailure(
                    request,
                    accountNumber,
                    correlationId,
                    page.Error ?? "ABN AMRO account activity retrieval failed.",
                    pagesScanned,
                    recordsScanned);
            }

            pagesScanned++;
            if (!TryReadBookedActivities(page.BankData.Value, out var booked, out nextPageKey))
            {
                const string error =
                    "ABN AMRO account activity response omitted the activities.booked array.";
                await PublishErrorAsync(
                    "ABNAMRO_ACCOUNT_ACTIVITY_SCHEMA_INVALID",
                    error,
                    "payment-validation",
                    request.Rail,
                    correlationId);
                return ValidationFailure(
                    request,
                    accountNumber,
                    correlationId,
                    error,
                    pagesScanned,
                    recordsScanned);
            }

            foreach (var record in booked.EnumerateArray())
            {
                recordsScanned++;
                if (MatchesPaymentActivity(record, request))
                {
                    matches.Add(record.Clone());
                }
            }

            if (matches.Count > 1)
            {
                const string error =
                    "Multiple ABN AMRO account activities matched; validation is ambiguous.";
                await PublishErrorAsync(
                    "ABNAMRO_ACCOUNT_ACTIVITY_MATCH_AMBIGUOUS",
                    error,
                    "payment-validation",
                    request.Rail,
                    correlationId);
                return new AbnAmroPaymentActivityValidationResult
                {
                    Success = false,
                    MatchFound = false,
                    Ambiguous = true,
                    MatchCount = matches.Count,
                    PagesScanned = pagesScanned,
                    RecordsScanned = recordsScanned,
                    AccountNumber = accountNumber,
                    Rail = AbnAmroApiCredentialResolver.RailName(request.Rail),
                    CorrelationId = correlationId,
                    Error = error,
                };
            }

            if (string.IsNullOrWhiteSpace(nextPageKey))
            {
                break;
            }

            if (!seenPageKeys.Add(nextPageKey))
            {
                const string error = "ABN AMRO pagination returned a repeated nextPageKey.";
                await PublishErrorAsync(
                    "ABNAMRO_ACCOUNT_ACTIVITY_PAGINATION_LOOP",
                    error,
                    "payment-validation",
                    request.Rail,
                    correlationId);
                return ValidationFailure(
                    request,
                    accountNumber,
                    correlationId,
                    error,
                    pagesScanned,
                    recordsScanned);
            }

            if (pagesScanned >= request.MaxPages)
            {
                var error =
                    $"ABN AMRO account activity pagination exceeded maxPages={request.MaxPages}; evidence is incomplete.";
                await PublishErrorAsync(
                    "ABNAMRO_ACCOUNT_ACTIVITY_PAGINATION_LIMIT",
                    error,
                    "payment-validation",
                    request.Rail,
                    correlationId);
                return ValidationFailure(
                    request,
                    accountNumber,
                    correlationId,
                    error,
                    pagesScanned,
                    recordsScanned);
            }
        }
        while (true);

        if (matches.Count == 0)
        {
            return new AbnAmroPaymentActivityValidationResult
            {
                Success = true,
                MatchFound = false,
                MatchCount = 0,
                PagesScanned = pagesScanned,
                RecordsScanned = recordsScanned,
                AccountNumber = accountNumber,
                Rail = AbnAmroApiCredentialResolver.RailName(request.Rail),
                CorrelationId = correlationId,
                Error = "No matching ABN AMRO booked account activity was found.",
            };
        }

        var match = matches[0];
        var evidenceBytes = Encoding.UTF8.GetBytes(match.GetRawText());
        return new AbnAmroPaymentActivityValidationResult
        {
            Success = true,
            MatchFound = true,
            MatchCount = 1,
            PagesScanned = pagesScanned,
            RecordsScanned = recordsScanned,
            AccountNumber = accountNumber,
            Rail = AbnAmroApiCredentialResolver.RailName(request.Rail),
            CorrelationId = correlationId,
            RetrievedAtUtc = DateTimeOffset.UtcNow,
            BankRecord = match,
            BankRecordSha256 = Convert.ToHexString(SHA256.HashData(evidenceBytes)).ToLowerInvariant(),
        };
    }

    private async Task<AbnAmroAccountInformationResult> GetAsync(
        string operation,
        string accountNumber,
        AbnAmroRail rail,
        string path,
        string? correlationId,
        CancellationToken cancellationToken)
    {
        var normalizedAccount = NormalizeAccountNumber(accountNumber);
        var resolvedCorrelationId = string.IsNullOrWhiteSpace(correlationId)
            ? Guid.NewGuid().ToString()
            : correlationId.Trim();
        if (!IsValidDutchIban(normalizedAccount))
        {
            return Failure(
                operation,
                normalizedAccount,
                rail,
                resolvedCorrelationId,
                "accountNumber must be a Dutch IBAN for Business Account Insight.");
        }

        var credentials = await _credentials.GetAsync(rail, cancellationToken);
        if (!credentials.IsConfigured)
        {
            return Failure(
                operation,
                normalizedAccount,
                rail,
                resolvedCorrelationId,
                $"ABN AMRO {AbnAmroApiCredentialResolver.RailName(rail)} account-information rail is not configured.");
        }

        try
        {
            var token = await GetAccessTokenAsync(rail, credentials, cancellationToken);
            var transportCredentials = credentials.ToTransportSnapshot();
            using var response = await SendGetWithRetryAsync(
                rail,
                transportCredentials,
                path,
                token,
                resolvedCorrelationId,
                cancellationToken);
            var body = await response.Content.ReadAsStringAsync(cancellationToken);
            if (!response.IsSuccessStatusCode)
            {
                var error = $"ABN AMRO returned HTTP {(int)response.StatusCode}.";
                await PublishErrorAsync(
                    "ABNAMRO_ACCOUNT_INFORMATION_REJECTED",
                    error,
                    operation,
                    rail,
                    resolvedCorrelationId);
                return Failure(
                    operation,
                    normalizedAccount,
                    rail,
                    resolvedCorrelationId,
                    error,
                    transmitted: true);
            }

            JsonElement bankData;
            try
            {
                using var document = JsonDocument.Parse(body);
                bankData = document.RootElement.Clone();
            }
            catch (JsonException)
            {
                const string error = "ABN AMRO returned a non-JSON account-information response.";
                await PublishErrorAsync(
                    "ABNAMRO_ACCOUNT_INFORMATION_RESPONSE_INVALID",
                    error,
                    operation,
                    rail,
                    resolvedCorrelationId);
                return Failure(
                    operation,
                    normalizedAccount,
                    rail,
                    resolvedCorrelationId,
                    error,
                    transmitted: true);
            }

            if (!ResponseAccountMatches(bankData, normalizedAccount))
            {
                const string error =
                    "ABN AMRO account-information response accountNumber did not match the requested account.";
                await PublishErrorAsync(
                    "ABNAMRO_ACCOUNT_INFORMATION_ACCOUNT_MISMATCH",
                    error,
                    operation,
                    rail,
                    resolvedCorrelationId);
                return Failure(
                    operation,
                    normalizedAccount,
                    rail,
                    resolvedCorrelationId,
                    error,
                    transmitted: true);
            }

            return new AbnAmroAccountInformationResult
            {
                Success = true,
                Transmitted = true,
                Operation = operation,
                AccountNumber = normalizedAccount,
                Rail = AbnAmroApiCredentialResolver.RailName(rail),
                CorrelationId = resolvedCorrelationId,
                RetrievedAtUtc = DateTimeOffset.UtcNow,
                BankData = bankData,
            };
        }
        catch (Exception ex)
        {
            _logger.LogWarning(
                ex,
                "ABN AMRO account-information request failed. Operation={Operation} Rail={Rail} CorrelationId={CorrelationId}",
                operation,
                rail,
                resolvedCorrelationId);
            await PublishErrorAsync(
                "ABNAMRO_ACCOUNT_INFORMATION_FAILED",
                ex.Message,
                operation,
                rail,
                resolvedCorrelationId);
            return Failure(
                operation,
                normalizedAccount,
                rail,
                resolvedCorrelationId,
                "ABN AMRO account-information request failed.");
        }
    }

    private async Task<string> GetAccessTokenAsync(
        AbnAmroRail rail,
        AbnAmroAccountInformationCredentialSnapshot credentials,
        CancellationToken cancellationToken)
    {
        var tokenCacheKey = BuildTokenCacheKey(rail, credentials);
        if (_tokens.TryGetValue(tokenCacheKey, out var cached)
            && cached.ExpiresAt - TokenSkew > DateTimeOffset.UtcNow)
        {
            return cached.AccessToken;
        }

        var gate = _tokenLocks.GetOrAdd(tokenCacheKey, _ => new SemaphoreSlim(1, 1));
        await gate.WaitAsync(cancellationToken);
        try
        {
            if (_tokens.TryGetValue(tokenCacheKey, out cached)
                && cached.ExpiresAt - TokenSkew > DateTimeOffset.UtcNow)
            {
                return cached.AccessToken;
            }

            using var response = await SendTokenRequestWithRetryAsync(
                rail,
                credentials,
                cancellationToken);
            var body = await response.Content.ReadAsStringAsync(cancellationToken);
            if (!response.IsSuccessStatusCode)
            {
                throw new InvalidOperationException(
                    $"ABN AMRO account-information authentication failed with HTTP {(int)response.StatusCode}.");
            }

            using var document = JsonDocument.Parse(body);
            var accessToken = document.RootElement.TryGetProperty("access_token", out var token)
                ? token.GetString()
                : null;
            if (string.IsNullOrWhiteSpace(accessToken))
            {
                throw new InvalidOperationException(
                    "ABN AMRO account-information authentication response omitted access_token.");
            }

            var expiresIn = document.RootElement.TryGetProperty("expires_in", out var expiry)
                && expiry.TryGetInt32(out var seconds)
                    ? seconds
                    : 300;
            _tokens[tokenCacheKey] = new TokenEntry(
                accessToken,
                DateTimeOffset.UtcNow.AddSeconds(expiresIn));
            return accessToken;
        }
        finally
        {
            gate.Release();
        }
    }

    private static string? ValidatePaymentActivityRequest(
        AbnAmroPaymentActivityValidationRequest request,
        string accountNumber)
    {
        if (!IsValidDutchIban(accountNumber))
        {
            return "accountNumber must be a Dutch IBAN for Business Account Insight.";
        }

        if (request.DateFrom == default || request.DateTo == default)
        {
            return "dateFrom and dateTo are required.";
        }

        if (request.DateFrom > request.DateTo)
        {
            return "dateFrom must not be after dateTo.";
        }

        var today = DateOnly.FromDateTime(DateTime.UtcNow);
        if (request.DateFrom < today.AddMonths(-18))
        {
            return "dateFrom must be within the last 18 months.";
        }

        if (request.DateTo > today)
        {
            return "dateTo must not be in the future.";
        }

        if (request.MaxPages is < 1 or > 100)
        {
            return "maxPages must be between 1 and 100.";
        }

        if (!string.IsNullOrWhiteSpace(request.TransactionId))
        {
            return request.TransactionId.Trim().Length <= 128
                ? null
                : "transactionId must not exceed 128 characters.";
        }

        if (!request.Amount.HasValue
            || request.Amount.Value == decimal.Zero
            || !request.BookDate.HasValue
            || string.IsNullOrWhiteSpace(request.Currency)
            || !Regex.IsMatch(request.Currency.Trim(), "^[A-Za-z]{3}$", RegexOptions.CultureInvariant)
            || string.IsNullOrWhiteSpace(request.Reference))
        {
            return "Provide transactionId, or provide non-zero amount, currency, bookDate, and reference.";
        }

        if (request.Reference.Trim().Length > 140)
        {
            return "reference must not exceed 140 characters.";
        }

        var indicator = NormalizeOptional(request.CreditDebitIndicator);
        if (indicator is not null && indicator is not "CRDT" and not "DBIT")
        {
            return "creditDebitIndicator must be CRDT or DBIT.";
        }

        return null;
    }

    private static bool TryReadBookedActivities(
        JsonElement root,
        out JsonElement booked,
        out string? nextPageKey)
    {
        nextPageKey = root.ValueKind == JsonValueKind.Object
            && root.TryGetProperty("nextPageKey", out var pageKey)
            && pageKey.ValueKind == JsonValueKind.String
                ? pageKey.GetString()
                : null;
        if (root.ValueKind == JsonValueKind.Object
            && root.TryGetProperty("activities", out var activities)
            && activities.ValueKind == JsonValueKind.Object
            && activities.TryGetProperty("booked", out booked)
            && booked.ValueKind == JsonValueKind.Array)
        {
            return true;
        }

        booked = default;
        return false;
    }

    private static bool MatchesPaymentActivity(
        JsonElement record,
        AbnAmroPaymentActivityValidationRequest request)
    {
        if (record.ValueKind != JsonValueKind.Object)
        {
            return false;
        }

        if (!string.IsNullOrWhiteSpace(request.TransactionId))
        {
            var expectedId = request.TransactionId.Trim();
            return PropertyEquals(record, expectedId, "transactionId", "id");
        }

        if (!TryReadDecimal(record, "amount", out var amount)
            || amount != request.Amount!.Value
            || !PropertyEquals(record, request.Currency!.Trim().ToUpperInvariant(), "currency")
            || !DatePropertyEquals(record, request.BookDate!.Value)
            || !ReferenceEquals(record, request.Reference!.Trim()))
        {
            return false;
        }

        var indicator = NormalizeOptional(request.CreditDebitIndicator);
        if (indicator is not null
            && !PropertyEquals(record, indicator, "creditDebitIndicator", "balanceCreditDebitIndicator"))
        {
            return false;
        }

        var counterparty = NormalizeAccountNumber(request.CounterpartyAccountNumber);
        return string.IsNullOrEmpty(counterparty)
            || PropertyEquals(
                record,
                counterparty,
                "counterPartyAccountNumber",
                "counterpartyAccountNumber");
    }

    private static bool TryReadDecimal(JsonElement record, string name, out decimal value)
    {
        value = default;
        if (!record.TryGetProperty(name, out var property))
        {
            return false;
        }

        return property.ValueKind switch
        {
            JsonValueKind.Number => property.TryGetDecimal(out value),
            JsonValueKind.String => decimal.TryParse(
                property.GetString(),
                System.Globalization.NumberStyles.Number,
                System.Globalization.CultureInfo.InvariantCulture,
                out value),
            _ => false,
        };
    }

    private static bool PropertyEquals(
        JsonElement record,
        string expected,
        params string[] propertyNames)
    {
        foreach (var name in propertyNames)
        {
            if (record.TryGetProperty(name, out var property)
                && property.ValueKind == JsonValueKind.String
                && string.Equals(
                    property.GetString()?.Trim(),
                    expected,
                    StringComparison.OrdinalIgnoreCase))
            {
                return true;
            }
        }

        return false;
    }

    private static bool DatePropertyEquals(JsonElement record, DateOnly expected)
    {
        foreach (var name in new[] { "bookDate", "transactionDate", "transactionTimestamp", "timestamp" })
        {
            if (!record.TryGetProperty(name, out var property)
                || property.ValueKind != JsonValueKind.String)
            {
                continue;
            }

            var value = property.GetString();
            if (!string.IsNullOrWhiteSpace(value)
                && value.Length >= 10
                && DateOnly.TryParseExact(
                    value[..10],
                    "yyyy-MM-dd",
                    System.Globalization.CultureInfo.InvariantCulture,
                    System.Globalization.DateTimeStyles.None,
                    out var parsed)
                && parsed == expected)
            {
                return true;
            }
        }

        return false;
    }

    private static bool ReferenceEquals(JsonElement record, string expected)
    {
        foreach (var name in new[]
        {
            "reference",
            "referenceId",
            "remittanceInformation",
            "endToEndIdentification",
            "endToEndIdentificationId",
        })
        {
            if (PropertyEquals(record, expected, name))
            {
                return true;
            }
        }

        if (record.TryGetProperty("descriptionLines", out var descriptions)
            && descriptions.ValueKind == JsonValueKind.Array)
        {
            return descriptions.EnumerateArray().Any(description =>
                description.ValueKind == JsonValueKind.String
                && string.Equals(
                    description.GetString()?.Trim(),
                    expected,
                    StringComparison.OrdinalIgnoreCase));
        }

        return false;
    }

    private static AbnAmroPaymentActivityValidationResult ValidationFailure(
        AbnAmroPaymentActivityValidationRequest request,
        string accountNumber,
        string correlationId,
        string error,
        int pagesScanned = 0,
        int recordsScanned = 0) => new()
        {
            Success = false,
            MatchFound = false,
            PagesScanned = pagesScanned,
            RecordsScanned = recordsScanned,
            AccountNumber = accountNumber,
            Rail = AbnAmroApiCredentialResolver.RailName(request.Rail),
            CorrelationId = correlationId,
            Error = error,
        };

    private async Task PublishErrorAsync(
        string errorCode,
        string message,
        string operation,
        AbnAmroRail rail,
        string correlationId)
    {
        try
        {
            await _events.PublishAsync("korenet-infrastructure-errors", new
            {
                correlationId,
                causationId = Guid.NewGuid().ToString(),
                timestampUtc = DateTimeOffset.UtcNow,
                eventType = errorCode,
                severity = "HIGH",
                component = "KoreNet.API.AbnAmroAccountInformation",
                errorCode,
                error = new { message },
                context = new
                {
                    operation,
                    rail = AbnAmroApiCredentialResolver.RailName(rail),
                },
            }, CancellationToken.None);
        }
        catch (Exception publishException)
        {
            _logger.LogError(
                publishException,
                "ABN AMRO account-information error publication failed. ErrorCode={ErrorCode} CorrelationId={CorrelationId}",
                errorCode,
                correlationId);
        }
    }

    private static AbnAmroAccountInformationResult Failure(
        string operation,
        string accountNumber,
        AbnAmroRail rail,
        string? correlationId,
        string error,
        bool transmitted = false) => new()
        {
            Success = false,
            Transmitted = transmitted,
            Operation = operation,
            AccountNumber = NormalizeAccountNumber(accountNumber),
            Rail = AbnAmroApiCredentialResolver.RailName(rail),
            CorrelationId = string.IsNullOrWhiteSpace(correlationId)
                ? Guid.NewGuid().ToString()
                : correlationId.Trim(),
            Error = error,
        };

    private static string NormalizeAccountNumber(string? accountNumber) =>
        (accountNumber ?? string.Empty).Replace(" ", string.Empty, StringComparison.Ordinal).ToUpperInvariant();

    private static string? NormalizeOptional(string? value) =>
        string.IsNullOrWhiteSpace(value) ? null : value.Trim().ToUpperInvariant();

    private static void AddQuery(
        ICollection<KeyValuePair<string, string>> query,
        string name,
        string? value)
    {
        if (!string.IsNullOrWhiteSpace(value))
        {
            query.Add(new KeyValuePair<string, string>(name, value.Trim()));
        }
    }

    private static string BuildQuery(IEnumerable<KeyValuePair<string, string>> query)
    {
        var values = query
            .Select(pair => $"{Uri.EscapeDataString(pair.Key)}={Uri.EscapeDataString(pair.Value)}")
            .ToArray();
        return values.Length == 0 ? string.Empty : "?" + string.Join("&", values);
    }

    private async Task<HttpResponseMessage> SendGetWithRetryAsync(
        AbnAmroRail rail,
        AbnAmroCredentialSnapshot credentials,
        string path,
        string token,
        string correlationId,
        CancellationToken cancellationToken)
    {
        var maxAttempts = ResolveMaxAttempts();
        for (var attempt = 1; attempt <= maxAttempts; attempt++)
        {
            using var request = new HttpRequestMessage(
                HttpMethod.Get,
                new Uri(new Uri(credentials.BaseUrl.TrimEnd('/') + "/"), path.TrimStart('/')));
            request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", token);
            request.Headers.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));
            request.Headers.TryAddWithoutValidation("API-Key", credentials.ApiKey);
            request.Headers.TryAddWithoutValidation("X-Request-Id", correlationId);
            var response = await _transport.SendAsync(
                rail,
                credentials,
                request,
                cancellationToken);
            if (!IsTransient(response.StatusCode) || attempt == maxAttempts)
            {
                return response;
            }

            var delay = ResolveRetryDelay(response, attempt);
            response.Dispose();
            await Task.Delay(delay, cancellationToken);
        }

        throw new InvalidOperationException("ABN AMRO GET retry loop terminated unexpectedly.");
    }

    private async Task<HttpResponseMessage> SendTokenRequestWithRetryAsync(
        AbnAmroRail rail,
        AbnAmroAccountInformationCredentialSnapshot credentials,
        CancellationToken cancellationToken)
    {
        var maxAttempts = ResolveMaxAttempts();
        for (var attempt = 1; attempt <= maxAttempts; attempt++)
        {
            using var request = new HttpRequestMessage(HttpMethod.Post, credentials.AuthUrl);
            request.Content = new FormUrlEncodedContent(new Dictionary<string, string>
            {
                ["grant_type"] = "client_credentials",
                ["client_id"] = credentials.ClientId!,
                ["scope"] = credentials.Scope,
            });
            var response = await _transport.SendAsync(
                rail,
                credentials.ToTransportSnapshot(),
                request,
                cancellationToken);
            if (!IsTransient(response.StatusCode) || attempt == maxAttempts)
            {
                return response;
            }

            var delay = ResolveRetryDelay(response, attempt);
            response.Dispose();
            await Task.Delay(delay, cancellationToken);
        }

        throw new InvalidOperationException("ABN AMRO token retry loop terminated unexpectedly.");
    }

    private int ResolveMaxAttempts()
    {
        var configured = _configuration.GetValue<int?>(
            "AbnAmroAccountInformation:Retry:MaxAttempts");
        return Math.Clamp(configured ?? 3, 1, 5);
    }

    private TimeSpan ResolveRetryDelay(HttpResponseMessage response, int attempt)
    {
        if (response.Headers.RetryAfter?.Delta is { } retryAfter
            && retryAfter > TimeSpan.Zero
            && retryAfter <= TimeSpan.FromSeconds(30))
        {
            return retryAfter;
        }

        var baseDelayMs = Math.Clamp(
            _configuration.GetValue<int?>(
                "AbnAmroAccountInformation:Retry:BaseDelayMilliseconds") ?? 200,
            1,
            5000);
        return TimeSpan.FromMilliseconds(baseDelayMs * Math.Pow(2, attempt - 1));
    }

    private static bool IsTransient(System.Net.HttpStatusCode statusCode) =>
        statusCode == System.Net.HttpStatusCode.RequestTimeout
        || (int)statusCode == StatusCodes.Status429TooManyRequests
        || (int)statusCode >= StatusCodes.Status500InternalServerError;

    private static bool ResponseAccountMatches(JsonElement bankData, string expectedAccount)
    {
        if (bankData.ValueKind != JsonValueKind.Object
            || !bankData.TryGetProperty("accountNumber", out var accountNumber))
        {
            return true;
        }

        return accountNumber.ValueKind == JsonValueKind.String
            && string.Equals(
                NormalizeAccountNumber(accountNumber.GetString()),
                expectedAccount,
                StringComparison.Ordinal);
    }

    private static string BuildTokenCacheKey(
        AbnAmroRail rail,
        AbnAmroAccountInformationCredentialSnapshot credentials)
    {
        var identity = string.Join(
            "|",
            AbnAmroApiCredentialResolver.RailName(rail),
            credentials.ClientId,
            credentials.ApiKey,
            credentials.AuthUrl,
            credentials.Scope,
            credentials.TransportCertificateBase64);
        return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(identity)));
    }

    private static bool IsValidDutchIban(string accountNumber)
    {
        if (!DutchIbanPattern.IsMatch(accountNumber))
        {
            return false;
        }

        var rearranged = accountNumber[4..] + accountNumber[..4];
        var remainder = 0;
        foreach (var character in rearranged)
        {
            if (char.IsDigit(character))
            {
                remainder = (remainder * 10 + (character - '0')) % 97;
                continue;
            }

            var numeric = character - 'A' + 10;
            remainder = (remainder * 10 + numeric / 10) % 97;
            remainder = (remainder * 10 + numeric % 10) % 97;
        }

        return remainder == 1;
    }

    private sealed record TokenEntry(string AccessToken, DateTimeOffset ExpiresAt);
}