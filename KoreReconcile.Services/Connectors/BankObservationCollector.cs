using Microsoft.Extensions.Logging;

namespace KoreReconcile.Services.Connectors
{
    public enum BankObservationOperation { Ack, Nostro, Gpi, Inbound }
    public enum BankObservationLifecycle { Started, Retrieved, Rejected, Cancelled }
    public enum BankObservationFailure { InvalidRequest, UnknownBank, InvalidRecord, RetrievalFailed, AuditUnavailable, Cancelled }
    public enum BankObservedGpiStatus { ACTC, ACSP, ACWC, ACWP, ACCC, ACSC, ACFC, PDNG, RJCT, RCVD }

    public sealed record BankObservationRequest(
        string TenantId, string EntityId, string CorrelationId, string CausationId,
        string BankCode, string Uetr, decimal Amount, string Currency, BankObservationOperation Operation)
    {
        public override string ToString() => nameof(BankObservationRequest);
    }

    public sealed record BankObservationContext(
        string? TenantId, string? EntityId, string? CorrelationId, string? CausationId,
        string? BankCode, BankObservationOperation? Operation, DateTimeOffset CollectionStartedAtUtc);

    public sealed record BankObservationSource(string BankCode, BankObservationOperation Operation)
    {
        public string Provider => nameof(GenericHttpBankConnector);
        public string Method => "GET";
        public bool AuthenticityVerified => false;
        public bool SettlementVerified => false;
    }

    public sealed record BankObservationFacts
    {
        public bool? ProviderReportedAckReceived { get; init; }
        public bool? ProviderReportedDebitConfirmed { get; init; }
        public BankObservedGpiStatus? ProviderReportedGpiStatus { get; init; }
        public bool? ProviderReportedCorrespondentHold { get; init; }
        public bool? ProviderReportedInboundVisible { get; init; }
        public bool? ProviderReportedCreditPosted { get; init; }
        public decimal? ProviderReportedAmount { get; init; }
        public string? ProviderReportedCurrency { get; init; }
        public DateTime? ProviderReportedTimestampUtc { get; init; }
        public DateTime? ProviderReportedCompletionTimestampUtc { get; init; }
        public bool? IdentifiersMatch { get; init; }
    }

    public sealed record BankObservationSummary(
        BankObservationContext Context, BankObservationSource Source,
        DateTimeOffset CollectedAtUtc, BankObservationFacts Facts)
    {
        public bool RetrievalSucceeded => true;
    }

    public sealed record BankObservationAuditEvent(
        BankObservationContext Context, BankObservationLifecycle Lifecycle,
        DateTimeOffset TimestampUtc, BankObservationFailure? Failure = null, bool LoggingFailed = false)
    {
        public string Source => nameof(BankObservationCollector);
        public string EventType => "bank.observation." + Lifecycle.ToString().ToLowerInvariant();
        public string Severity => Lifecycle is BankObservationLifecycle.Rejected or BankObservationLifecycle.Cancelled ? "HIGH" : "LOW";
    }

    public interface IBankObservationAuditSink
    {
        Task WriteAsync(BankObservationAuditEvent auditEvent, CancellationToken cancellationToken);
    }

    public sealed class BankObservationCollectionException : Exception
    {
        public BankObservationFailure Failure { get; }

        public BankObservationCollectionException(BankObservationFailure failure)
            : base("Bank observation collection refused: " + failure + ".")
        {
            Failure = failure;
        }
    }

    public sealed class BankObservationCollector
    {
        private static readonly TimeSpan AuditDeadline = TimeSpan.FromSeconds(5);
        private readonly BankConnectorRegistry _registry;
        private readonly IBankObservationAuditSink _auditSink;
        private readonly TimeProvider _timeProvider;
        private readonly ILogger<BankObservationCollector>? _logger;

        public BankObservationCollector(BankConnectorRegistry registry, IBankObservationAuditSink auditSink,
            TimeProvider? timeProvider = null, ILogger<BankObservationCollector>? logger = null)
        {
            ArgumentNullException.ThrowIfNull(registry);
            ArgumentNullException.ThrowIfNull(auditSink);
            _registry = registry;
            _auditSink = auditSink;
            _timeProvider = timeProvider ?? TimeProvider.System;
            _logger = logger;
        }

        public async Task<BankObservationSummary> CollectAsync(BankObservationRequest request,
            CancellationToken cancellationToken = default)
        {
            var snapshot = request is null ? null : request with { };
            var context = new BankObservationContext(
                SafeToken(snapshot?.TenantId), SafeToken(snapshot?.EntityId),
                SafeToken(snapshot?.CorrelationId), SafeToken(snapshot?.CausationId),
                SafeToken(snapshot?.BankCode, 32),
                snapshot is not null && Enum.IsDefined(snapshot.Operation) ? snapshot.Operation : null,
                _timeProvider.GetUtcNow().ToUniversalTime());
            BankObservationFailure failure;
            try
            {
                ValidateRequest(snapshot);
                cancellationToken.ThrowIfCancellationRequested();
                await AuditAsync(context, BankObservationLifecycle.Started, null, cancellationToken).ConfigureAwait(false);
                cancellationToken.ThrowIfCancellationRequested();
                GenericHttpBankConnector connector;
                try
                {
                    connector = _registry.Resolve(snapshot!.BankCode);
                }
                catch (KeyNotFoundException)
                {
                    throw new BankObservationCollectionException(BankObservationFailure.UnknownBank);
                }
                if (!connector.IsEnabled || !string.Equals(connector.BankCode, snapshot!.BankCode, StringComparison.Ordinal))
                    throw new BankObservationCollectionException(BankObservationFailure.UnknownBank);

                var facts = await RetrieveAsync(connector, snapshot, cancellationToken).ConfigureAwait(false);
                cancellationToken.ThrowIfCancellationRequested();
                ValidateFacts(facts);
                var summary = new BankObservationSummary(context,
                    new BankObservationSource(snapshot.BankCode, snapshot.Operation),
                    _timeProvider.GetUtcNow().ToUniversalTime(), facts);
                await AuditAsync(context, BankObservationLifecycle.Retrieved, null, CancellationToken.None).ConfigureAwait(false);
                cancellationToken.ThrowIfCancellationRequested();
                return summary;
            }
            catch (BankObservationCollectionException exception) when (exception.Failure == BankObservationFailure.AuditUnavailable)
            {
                throw new BankObservationCollectionException(BankObservationFailure.AuditUnavailable);
            }
            catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
            {
                await AuditAsync(context, BankObservationLifecycle.Cancelled, BankObservationFailure.Cancelled,
                    CancellationToken.None).ConfigureAwait(false);
                throw new OperationCanceledException("Bank observation collection cancelled.", cancellationToken);
            }
            catch (BankObservationCollectionException exception)
            {
                failure = exception.Failure;
            }
            catch (Exception)
            {
                failure = BankObservationFailure.RetrievalFailed;
            }

            await AuditAsync(context, BankObservationLifecycle.Rejected, failure, CancellationToken.None).ConfigureAwait(false);
            throw new BankObservationCollectionException(failure);
        }

        private static async Task<BankObservationFacts> RetrieveAsync(GenericHttpBankConnector connector,
            BankObservationRequest request, CancellationToken cancellationToken)
        {
            switch (request.Operation)
            {
                case BankObservationOperation.Ack:
                    var ack = await ((IMessageAckProvider)connector).GetAckStatusAsync(request.Uetr, cancellationToken).ConfigureAwait(false);
                    RequireRetrieved(ack?.Success, ack?.ErrorCode);
                    return new BankObservationFacts
                    {
                        ProviderReportedAckReceived = ack!.AckReceived,
                        ProviderReportedTimestampUtc = ack.AckTimestamp,
                        IdentifiersMatch = MatchIdentifier(request.Uetr, ack.ObservedUetr)
                    };
                case BankObservationOperation.Nostro:
                    var nostro = await ((INostroProvider)connector).GetNostroStatusAsync(request.Uetr, request.Amount, request.Currency, cancellationToken).ConfigureAwait(false);
                    RequireRetrieved(nostro?.Success, nostro?.ErrorCode);
                    return new BankObservationFacts
                    {
                        ProviderReportedDebitConfirmed = nostro!.DebitConfirmed,
                        ProviderReportedAmount = nostro.DebitAmount,
                        ProviderReportedCurrency = nostro.DebitCurrency,
                        ProviderReportedTimestampUtc = nostro.DebitTimestamp,
                        IdentifiersMatch = MatchIdentifier(request.Uetr, nostro.ObservedUetr)
                    };
                case BankObservationOperation.Gpi:
                    var gpi = await ((IGpiProvider)connector).GetGpiStatusAsync(request.Uetr, cancellationToken).ConfigureAwait(false);
                    RequireRetrieved(gpi?.Success, gpi?.ErrorCode);
                    if (!Enum.TryParse<BankObservedGpiStatus>(gpi!.GpiStatus, out var status) ||
                        !Enum.IsDefined(status) || status.ToString() != gpi.GpiStatus)
                        throw new BankObservationCollectionException(BankObservationFailure.InvalidRecord);
                    return new BankObservationFacts
                    {
                        ProviderReportedGpiStatus = status,
                        ProviderReportedCorrespondentHold = gpi.CorrespondentHold,
                        ProviderReportedAmount = gpi.SettledAmount,
                        ProviderReportedCurrency = gpi.SettledCurrency,
                        ProviderReportedTimestampUtc = gpi.LastUpdateTimestamp,
                        ProviderReportedCompletionTimestampUtc = gpi.SettledTimestamp,
                        IdentifiersMatch = MatchIdentifier(request.Uetr, gpi.ObservedUetr)
                    };
                case BankObservationOperation.Inbound:
                    var inbound = await ((IInboundVisibilityProvider)connector).GetInboundVisibilityAsync(request.Uetr, request.Amount, request.Currency, cancellationToken).ConfigureAwait(false);
                    RequireRetrieved(inbound?.Success, inbound?.ErrorCode);
                    return new BankObservationFacts
                    {
                        ProviderReportedInboundVisible = inbound!.InboundVisible,
                        ProviderReportedCreditPosted = inbound.CreditPosted,
                        ProviderReportedAmount = inbound.CreditAmount,
                        ProviderReportedCurrency = inbound.CreditCurrency,
                        ProviderReportedTimestampUtc = inbound.InboundTimestamp,
                        ProviderReportedCompletionTimestampUtc = inbound.CreditTimestamp,
                        IdentifiersMatch = MatchIdentifier(request.Uetr, inbound.ObservedUetr)
                    };
                default:
                    throw new BankObservationCollectionException(BankObservationFailure.InvalidRequest);
            }
        }

        private async Task AuditAsync(BankObservationContext context, BankObservationLifecycle lifecycle,
            BankObservationFailure? failure, CancellationToken cancellationToken)
        {
            var auditEvent = new BankObservationAuditEvent(context, lifecycle,
                _timeProvider.GetUtcNow().ToUniversalTime(), failure);
            auditEvent = auditEvent with { LoggingFailed = !TryLog(auditEvent) };
            if (auditEvent.LoggingFailed)
                auditEvent = auditEvent with { Lifecycle = BankObservationLifecycle.Rejected, Failure = BankObservationFailure.AuditUnavailable };
            using var deadline = new CancellationTokenSource(AuditDeadline, _timeProvider);
            using var bounded = CancellationTokenSource.CreateLinkedTokenSource(deadline.Token, cancellationToken);
            try
            {
                bounded.Token.ThrowIfCancellationRequested();
                await _auditSink.WriteAsync(auditEvent, bounded.Token).WaitAsync(bounded.Token).ConfigureAwait(false);
                bounded.Token.ThrowIfCancellationRequested();
                if (auditEvent.LoggingFailed)
                    throw new BankObservationCollectionException(BankObservationFailure.AuditUnavailable);
            }
            catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
            {
                throw new OperationCanceledException("Bank observation audit cancelled.", cancellationToken);
            }
            catch (Exception)
            {
                TryLog(auditEvent with { Lifecycle = BankObservationLifecycle.Rejected, Failure = BankObservationFailure.AuditUnavailable });
                throw new BankObservationCollectionException(BankObservationFailure.AuditUnavailable);
            }
        }

        private bool TryLog(BankObservationAuditEvent auditEvent)
        {
            if (_logger is null) return true;
            try
            {
                _logger.Log(auditEvent.Failure.HasValue ? LogLevel.Error : LogLevel.Information,
                    "{Source} {EventType} {Severity} {TimestampUtc} {CorrelationId} {CausationId} {Failure}",
                    auditEvent.Source, auditEvent.EventType, auditEvent.Severity, auditEvent.TimestampUtc,
                    auditEvent.Context.CorrelationId, auditEvent.Context.CausationId, auditEvent.Failure);
                return true;
            }
            catch (Exception)
            {
                return false;
            }
        }

        private static void ValidateRequest(BankObservationRequest? request)
        {
            if (request is null || SafeToken(request.TenantId) is null || SafeToken(request.EntityId) is null ||
                SafeToken(request.CorrelationId) is null || SafeToken(request.CausationId) is null ||
                SafeToken(request.BankCode, 32) is null || !IsIdentifier(request.Uetr) ||
                request.Amount <= 0 || !IsCurrency(request.Currency) || !Enum.IsDefined(request.Operation))
                throw new BankObservationCollectionException(BankObservationFailure.InvalidRequest);
        }

        private static string? SafeToken(string? value, int maximumLength = 128) =>
            value is { Length: > 0 } && value.Length <= maximumLength &&
            value.Any(char.IsAsciiLetterOrDigit) &&
            value.All(character => char.IsAsciiLetterOrDigit(character) || character is '-' or '_' or '.' or ':')
                ? value : null;

        private static bool IsCurrency(string? currency) => currency is { Length: 3 } &&
            currency.All(character => character is >= 'A' and <= 'Z');

        private static bool IsIdentifier(string? identifier) => identifier is { Length: 36 } &&
            Guid.TryParseExact(identifier, "D", out var parsed) && parsed != Guid.Empty;

        private static bool? MatchIdentifier(string requested, string? observed)
        {
            if (observed is null) return null;
            if (!IsIdentifier(observed))
                throw new BankObservationCollectionException(BankObservationFailure.InvalidRecord);
            return Guid.Parse(requested) == Guid.Parse(observed);
        }

        private static void RequireRetrieved(bool? success, string? errorCode)
        {
            if (success is null || errorCode == "INVALID_RESPONSE")
                throw new BankObservationCollectionException(BankObservationFailure.InvalidRecord);
            if (success != true || errorCode is not null)
                throw new BankObservationCollectionException(BankObservationFailure.RetrievalFailed);
        }

        private static void ValidateFacts(BankObservationFacts facts)
        {
            if (facts.ProviderReportedAmount < 0 ||
                (facts.ProviderReportedCurrency is not null && !IsCurrency(facts.ProviderReportedCurrency)) ||
                (facts.ProviderReportedTimestampUtc.HasValue && facts.ProviderReportedTimestampUtc.Value.Kind != DateTimeKind.Utc) ||
                (facts.ProviderReportedCompletionTimestampUtc.HasValue && facts.ProviderReportedCompletionTimestampUtc.Value.Kind != DateTimeKind.Utc))
                throw new BankObservationCollectionException(BankObservationFailure.InvalidRecord);
        }
    }
}