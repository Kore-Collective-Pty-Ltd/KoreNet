using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json.Serialization;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Messaging;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.ULL
{
    /// <summary>
    /// The CoreLedgerEntryPosted envelope broadcast by LedgerLayerOrchestrator on the
    /// core-ledger-entries topic. ULL consumes the same envelope the oracle does.
    /// </summary>
    public sealed class ULLCoreLedgerEntry
    {
        [JsonPropertyName("eventType")] public string? EventType { get; set; }
        [JsonPropertyName("trn")] public string? Trn { get; set; }
        [JsonPropertyName("koreId")] public string? KoreId { get; set; }
        [JsonPropertyName("orchestrationId")] public string? OrchestrationId { get; set; }
        [JsonPropertyName("transactionId")] public string? TransactionId { get; set; }
        [JsonPropertyName("correlationId")] public string? CorrelationId { get; set; }
        [JsonPropertyName("amount")] public decimal Amount { get; set; }
        [JsonPropertyName("currency")] public string? Currency { get; set; }
        [JsonPropertyName("debitAccountId")] public string? DebitAccountId { get; set; }
        [JsonPropertyName("creditAccountId")] public string? CreditAccountId { get; set; }
        [JsonPropertyName("vaultId")] public string? VaultId { get; set; }
        [JsonPropertyName("debtorBank")] public string? DebtorBank { get; set; }
        [JsonPropertyName("creditorBank")] public string? CreditorBank { get; set; }
        [JsonPropertyName("rail")] public string? Rail { get; set; }
        [JsonPropertyName("settlementRef")] public string? SettlementRef { get; set; }
        [JsonPropertyName("requestedBy")] public string? RequestedBy { get; set; }
        [JsonPropertyName("postedAt")] public DateTimeOffset? PostedAt { get; set; }
    }

    public sealed class ULLIngestResult
    {
        public bool Accepted { get; set; }
        public string Outcome { get; set; } = string.Empty;
        public string Trn { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
    }

    public interface IULLLedgerIngestionService
    {
        Task<ULLIngestResult> IngestAsync(ULLCoreLedgerEntry entry, string source, CancellationToken ct = default);
        bool Subscribed { get; }
        DateTime? SubscribedAt { get; }
        string? SubscriptionError { get; }
        void MarkSubscribed();
        void MarkSubscriptionFailed(string error);
    }

    /// <summary>
    /// Applies core-ledger postings to ULL institution positions. Validation is strict and
    /// fail-closed: an entry without TRN, positive amount, ISO currency, both banks and both
    /// accounts is rejected and counted, never partially applied. Application is atomic and
    /// idempotent per TRN in the state store.
    /// </summary>
    public sealed class ULLLedgerIngestionService : IULLLedgerIngestionService
    {
        private readonly IULLStateStore _store;
        private readonly IULLInstitutionRegistry _registry;
        private readonly ILogger<ULLLedgerIngestionService> _logger;

        public ULLLedgerIngestionService(IULLStateStore store, IULLInstitutionRegistry registry, ILogger<ULLLedgerIngestionService> logger)
        {
            _store = store;
            _registry = registry;
            _logger = logger;
        }

        public bool Subscribed { get; private set; }
        public DateTime? SubscribedAt { get; private set; }
        public string? SubscriptionError { get; private set; }

        public void MarkSubscribed()
        {
            Subscribed = true;
            SubscribedAt = DateTime.UtcNow;
            SubscriptionError = null;
        }

        public void MarkSubscriptionFailed(string error)
        {
            Subscribed = false;
            SubscriptionError = error;
        }

        public async Task<ULLIngestResult> IngestAsync(ULLCoreLedgerEntry entry, string source, CancellationToken ct = default)
        {
            var trn = (entry.Trn ?? entry.KoreId ?? string.Empty).Trim();
            var error = Validate(entry, trn);
            if (error != null)
            {
                await _store.RecordRejectionAsync($"{trn} {error}");
                _logger.LogWarning("ULL: rejected core-ledger entry {Trn} from {Source}: {Error}", trn, source, error);
                return new ULLIngestResult { Accepted = false, Outcome = "REJECTED", Trn = trn, Error = error };
            }

            await _registry.EnsureRegisteredAsync(entry.DebtorBank!, ct);
            await _registry.EnsureRegisteredAsync(entry.CreditorBank!, ct);

            var outcome = await _store.ApplyLedgerEntryAsync(new ULLJournalEntry
            {
                Trn = trn,
                TransactionId = entry.TransactionId ?? string.Empty,
                Amount = entry.Amount,
                Currency = entry.Currency!.Trim().ToUpperInvariant(),
                DebtorBank = entry.DebtorBank!.Trim().ToLowerInvariant(),
                CreditorBank = entry.CreditorBank!.Trim().ToLowerInvariant(),
                DebitAccountId = entry.DebitAccountId!.Trim(),
                CreditAccountId = entry.CreditAccountId!.Trim(),
                Source = source
            });

            _logger.LogInformation("ULL: core-ledger TRN {Trn} {Outcome} — {Amount} {Currency} {Debtor}->{Creditor} (source={Source})",
                trn, outcome, entry.Amount, entry.Currency, entry.DebtorBank, entry.CreditorBank, source);

            return new ULLIngestResult
            {
                Accepted = true,
                Outcome = outcome == ULLApplyOutcome.Applied ? "APPLIED" : "DUPLICATE",
                Trn = trn
            };
        }

        private static string? Validate(ULLCoreLedgerEntry e, string trn)
        {
            if (string.IsNullOrWhiteSpace(trn)) return "missing trn/koreId";
            if (e.Amount <= 0) return "amount must be positive";
            if (string.IsNullOrWhiteSpace(e.Currency) || e.Currency.Trim().Length != 3 || !e.Currency.Trim().All(char.IsLetter))
                return "currency must be a 3-letter ISO 4217 code";
            if (string.IsNullOrWhiteSpace(e.DebtorBank)) return "missing debtorBank";
            if (string.IsNullOrWhiteSpace(e.CreditorBank)) return "missing creditorBank";
            if (string.IsNullOrWhiteSpace(e.DebitAccountId)) return "missing debitAccountId";
            if (string.IsNullOrWhiteSpace(e.CreditAccountId)) return "missing creditAccountId";
            if (!string.IsNullOrWhiteSpace(e.EventType) && !string.Equals(e.EventType, "CoreLedgerEntryPosted", StringComparison.Ordinal))
                return $"unsupported eventType {e.EventType}";
            return null;
        }
    }

    /// <summary>
    /// Subscribes ULL to core-ledger-entries on its own subscription so every TRN the core
    /// ledger mints becomes ULL liquidity state. Retries forever with backoff; while not
    /// subscribed, ULL status reports ingestion DOWN.
    /// </summary>
    public sealed class ULLLedgerIngestionWorker : BackgroundService
    {
        public const string TopicName = "core-ledger-entries";
        public const string DefaultSubscriptionName = "ull-liquidity";

        private readonly IMessageBus _bus;
        private readonly IULLLedgerIngestionService _ingestion;
        private readonly ILogger<ULLLedgerIngestionWorker> _logger;
        private readonly string _subscription;

        public ULLLedgerIngestionWorker(IMessageBus bus, IULLLedgerIngestionService ingestion, IConfiguration configuration, ILogger<ULLLedgerIngestionWorker> logger)
        {
            _bus = bus;
            _ingestion = ingestion;
            _logger = logger;
            _subscription = configuration["ULL:Ingestion:Subscription"] ?? DefaultSubscriptionName;
        }

        protected override async Task ExecuteAsync(CancellationToken stoppingToken)
        {
            var delay = TimeSpan.FromSeconds(15);
            while (!stoppingToken.IsCancellationRequested)
            {
                try
                {
                    await _bus.SubscribeToTopicAsync<ULLCoreLedgerEntry>(TopicName, _subscription, async evt =>
                    {
                        var result = await _ingestion.IngestAsync(evt, $"servicebus:{TopicName}/{_subscription}", stoppingToken);
                        if (!result.Accepted)
                            throw new InvalidOperationException($"ULL rejected core-ledger entry {result.Trn}: {result.Error}");
                    });
                    _ingestion.MarkSubscribed();
                    _logger.LogInformation("ULL: subscribed to {Topic}/{Subscription} — core-ledger TRNs now feed ULL liquidity", TopicName, _subscription);
                    break;
                }
                catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
                {
                    return;
                }
                catch (Exception ex)
                {
                    _ingestion.MarkSubscriptionFailed(ex.Message);
                    _logger.LogError(ex, "ULL: subscription to {Topic}/{Subscription} failed; retrying in {Delay}s — ULL is NOT ingesting core-ledger entries", TopicName, _subscription, delay.TotalSeconds);
                    try { await Task.Delay(delay, stoppingToken); }
                    catch (OperationCanceledException) { return; }
                    delay = TimeSpan.FromSeconds(Math.Min(delay.TotalSeconds * 2, 300));
                }
            }

            try { await Task.Delay(Timeout.Infinite, stoppingToken); }
            catch (OperationCanceledException) { }
        }
    }

    public interface IULLInstitutionRegistry
    {
        Task<ULLInstitution> EnsureRegisteredAsync(string institutionId, CancellationToken ct = default);
        ULLInstitutionReference? Resolve(string institutionId);
        IReadOnlyCollection<ULLInstitutionReference> References { get; }
    }

    public sealed class ULLInstitutionReference
    {
        public string Id { get; set; } = string.Empty;
        public string Bic { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public string Region { get; set; } = string.Empty;
        public string Jurisdiction { get; set; } = string.Empty;
        public string Type { get; set; } = "BANK";
    }

    /// <summary>
    /// Reference data for institutions ULL tracks. Seeded with the USETTL member banks'
    /// published BICs and overridable/extendable via configuration ULL:Institutions:{id}:*.
    /// Unknown institutions are still tracked (positions are real) but carry UNREGISTERED
    /// reference data so nothing is invented about them.
    /// </summary>
    public sealed class ULLInstitutionRegistry : IULLInstitutionRegistry
    {
        private static readonly ULLInstitutionReference[] Seed =
        {
            new() { Id = "mercantile", Bic = "LISAZAJJ", Name = "Mercantile Bank Limited", Region = "southafricanorth", Jurisdiction = "ZA" },
            new() { Id = "standardbank", Bic = "SBZAZAJJ", Name = "The Standard Bank of South Africa Limited", Region = "southafricanorth", Jurisdiction = "ZA" },
            new() { Id = "capitec", Bic = "CABLZAJJ", Name = "Capitec Bank Limited", Region = "southafricanorth", Jurisdiction = "ZA" },
            new() { Id = "fnb", Bic = "FIRNZAJJ", Name = "FirstRand Bank Limited (FNB)", Region = "southafricanorth", Jurisdiction = "ZA" },
            new() { Id = "absa", Bic = "ABSAZAJJ", Name = "Absa Bank Limited", Region = "southafricanorth", Jurisdiction = "ZA" },
            new() { Id = "nedbank", Bic = "NEDSZAJJ", Name = "Nedbank Limited", Region = "southafricanorth", Jurisdiction = "ZA" },
            new() { Id = "investec", Bic = "IVESZAJJ", Name = "Investec Bank Limited", Region = "southafricanorth", Jurisdiction = "ZA" },
            new() { Id = "sarb", Bic = "SARBZAJP", Name = "South African Reserve Bank", Region = "southafricanorth", Jurisdiction = "ZA", Type = "SOVEREIGN" }
        };

        private readonly Dictionary<string, ULLInstitutionReference> _refs;
        private readonly IULLStateStore _store;

        public ULLInstitutionRegistry(IConfiguration configuration, IULLStateStore store)
        {
            _store = store;
            _refs = Seed.ToDictionary(r => r.Id, StringComparer.OrdinalIgnoreCase);
            foreach (var section in configuration.GetSection("ULL:Institutions").GetChildren())
            {
                var id = section.Key.ToLowerInvariant();
                var r = _refs.TryGetValue(id, out var existing) ? existing : new ULLInstitutionReference { Id = id };
                r.Bic = section["Bic"] ?? r.Bic;
                r.Name = section["Name"] ?? r.Name;
                r.Region = section["Region"] ?? r.Region;
                r.Jurisdiction = section["Jurisdiction"] ?? r.Jurisdiction;
                r.Type = section["Type"] ?? r.Type;
                _refs[id] = r;
            }
        }

        public IReadOnlyCollection<ULLInstitutionReference> References => _refs.Values;

        public ULLInstitutionReference? Resolve(string institutionId) =>
            _refs.TryGetValue((institutionId ?? string.Empty).Trim(), out var r) ? r : null;

        public async Task<ULLInstitution> EnsureRegisteredAsync(string institutionId, CancellationToken ct = default)
        {
            var id = institutionId.Trim().ToLowerInvariant();
            var existing = await _store.GetInstitutionAsync(id);
            var r = Resolve(id);
            if (existing != null && (r == null || existing.Bic == r.Bic))
                return existing;

            var inst = new ULLInstitution
            {
                InstitutionId = id,
                Bic = r?.Bic ?? string.Empty,
                Name = r?.Name ?? "UNREGISTERED",
                Region = r?.Region ?? "UNREGISTERED",
                Jurisdiction = r?.Jurisdiction ?? "UNREGISTERED",
                Type = r?.Type ?? "BANK"
            };
            await _store.UpsertInstitutionAsync(inst);
            return inst;
        }
    }
}
