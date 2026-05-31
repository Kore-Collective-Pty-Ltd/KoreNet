using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Sentinel.Core.Services.Infinity;

/// <summary>
/// Infinity Ledger + Universal Oracle Network + Infinity Payment Router
/// Universal cross-chain ledger, multi-source oracle aggregator, infinite payment rails
/// Covers: SWIFT, SEPA, RTGS, CBDC, Blockchain, KoreChain, BALKC, Internal
/// Codename: INFINITY-LEDGER-ORACLE-ROUTER — KoreNet Universal Financial Fabric
/// Authority: INFINITY-PRIME | Clearance: SOVEREIGN-UNIVERSAL
/// </summary>
public interface IInfinityLedgerService
{
    Task<InfinityLedgerEntry> RecordInfinityTransactionAsync(InfinityTransactionRequest req, CancellationToken ct = default);
    Task<InfinityLedgerSnapshot> GetLedgerSnapshotAsync(string ledgerId, DateTime? asOf = null, CancellationToken ct = default);
    Task<LedgerSyncUniversal> SyncUniversalLedgerAsync(LedgerSyncUniversalRequest req, CancellationToken ct = default);
    Task<CrossChainLedgerResult> ReconcileCrossChainAsync(string[] chainIds, DateTime from, DateTime to, CancellationToken ct = default);
    Task<InfinitySettlementResult> SettleInfinityAsync(InfinitySettlementRequest req, CancellationToken ct = default);
    Task<LedgerProofBundle> GenerateLedgerProofBundleAsync(string ledgerId, string[] entryIds, CancellationToken ct = default);
    Task<InfinityLedgerAudit> AuditInfinityLedgerAsync(string ledgerId, DateTime from, DateTime to, CancellationToken ct = default);
    Task<UniversalBalanceSheet> GetUniversalBalanceSheetAsync(string entityId, CancellationToken ct = default);
    Task<KoreChainLedgerSync> SyncKoreChainAsync(string koreChainId, CancellationToken ct = default);
    Task<BALKCIntegrationResult> SyncBALKCAsync(BALKCLedgerRequest req, CancellationToken ct = default);
    Task<LedgerComplianceResult> ValidateLedgerComplianceAsync(string ledgerId, string[] frameworks, CancellationToken ct = default);
    Task<QuantumSettlementProof> GenerateQuantumSettlementProofAsync(string settlementId, CancellationToken ct = default);
    Task<InfinityLedgerHealth> GetLedgerHealthAsync(CancellationToken ct = default);
    Task<CrossJurisdictionLedger> GetCrossJurisdictionLedgerAsync(string entityId, string[] jurisdictions, CancellationToken ct = default);
    Task<LedgerImmutabilityProof> VerifyLedgerImmutabilityAsync(string ledgerId, CancellationToken ct = default);
    Task<InfinityLedgerStats> GetLedgerStatsAsync(DateTime from, DateTime to, CancellationToken ct = default);
    Task<SovereignLedgerAttestation> AttestSovereignLedgerAsync(string ledgerId, string sovereignAuth, CancellationToken ct = default);
    Task<LedgerReplayResult> ReplayLedgerAsync(string ledgerId, DateTime from, DateTime to, CancellationToken ct = default);
    Task<InfinityLedgerExport> ExportLedgerAsync(string ledgerId, string format, CancellationToken ct = default);
    Task<MultiRailReconciliation> ReconcileAllRailsAsync(string entityId, DateTime date, CancellationToken ct = default);
}

public interface IUniversalOracleNetworkService
{
    Task<UniversalOracleResult> FetchOracleDataAsync(OracleNetworkQuery query, CancellationToken ct = default);
    Task<PriceFeedResult> GetUniversalPriceFeedAsync(string[] instruments, string currency, CancellationToken ct = default);
    Task<LegalOracleResult> FetchLegalDataAsync(LegalOracleQuery query, CancellationToken ct = default);
    Task<SovereignOracleResult> FetchSovereignDataAsync(SovereignOracleQuery query, CancellationToken ct = default);
    Task<RegulatoryOracleResult> FetchRegulatoryDataAsync(RegulatoryOracleQuery query, CancellationToken ct = default);
    Task<OracleNetworkHealth> GetOracleNetworkHealthAsync(CancellationToken ct = default);
    Task<OracleConsensusResult> GetOracleConsensusAsync(string[] oracleIds, string dataKey, CancellationToken ct = default);
    Task<OracleProofBundle> GenerateOracleProofBundleAsync(string queryId, CancellationToken ct = default);
    Task<AggregatedOracleResult> AggregateMultiSourceAsync(MultiSourceOracleRequest req, CancellationToken ct = default);
    Task<OracleSubscription> SubscribeToOracleFeedAsync(OracleFeedSubscription subscription, CancellationToken ct = default);
    Task<OracleHistoryResult> GetOracleHistoryAsync(string dataKey, DateTime from, DateTime to, CancellationToken ct = default);
    Task<KoreChainOracleResult> FetchKoreChainOracleAsync(string dataType, string koreChainId, CancellationToken ct = default);
    Task<CrossChainPriceResult> GetCrossChainPricesAsync(string[] chainIds, string[] symbols, CancellationToken ct = default);
    Task<OracleReliabilityScore> GetOracleReliabilityScoreAsync(string oracleId, CancellationToken ct = default);
    Task<OracleAnomalyAlert> DetectOracleAnomaliesAsync(string dataKey, CancellationToken ct = default);
}

public interface IInfinityPaymentRouterService
{
    Task<InfinityRouteResult> RoutePaymentAsync(InfinityPaymentRequest req, CancellationToken ct = default);
    Task<RailSelectionResult> SelectOptimalRailAsync(PaymentRailQuery query, CancellationToken ct = default);
    Task<SWIFTRouteResult> RouteSWIFTAsync(SWIFTPaymentRequest req, CancellationToken ct = default);
    Task<SEPARouteResult> RouteSEPAAsync(SEPAPaymentRequest req, CancellationToken ct = default);
    Task<RTGSRouteResult> RouteRTGSAsync(RTGSPaymentRequest req, CancellationToken ct = default);
    Task<CBDCRouteResult> RouteCBDCAsync(CBDCPaymentRequest req, CancellationToken ct = default);
    Task<BlockchainRouteResult> RouteBlockchainAsync(BlockchainPaymentRequest req, CancellationToken ct = default);
    Task<KoreChainRouteResult> RouteKoreChainAsync(KoreChainPaymentRequest req, CancellationToken ct = default);
    Task<MultiRailRouteResult> RouteMultiRailAsync(MultiRailPaymentRequest req, CancellationToken ct = default);
    Task<PaymentRouterHealth> GetRouterHealthAsync(CancellationToken ct = default);
    Task<RailAvailability> GetRailAvailabilityAsync(string[] railIds, CancellationToken ct = default);
    Task<FeeEstimateResult> EstimateRoutingFeesAsync(InfinityPaymentRequest req, CancellationToken ct = default);
    Task<RoutingAnalytics> GetRoutingAnalyticsAsync(DateTime from, DateTime to, CancellationToken ct = default);
    Task<PaymentTrackingResult> TrackPaymentAsync(string paymentId, CancellationToken ct = default);
    Task<FailoverRouteResult> ExecuteFailoverRouteAsync(string paymentId, string reason, CancellationToken ct = default);
}

// ═══════════════════════════════════════════════════════════════════
// INFINITY LEDGER MODELS
// ═══════════════════════════════════════════════════════════════════

public class InfinityTransactionRequest
{
    public string TransactionId { get; set; } = Guid.NewGuid().ToString();
    public string LedgerId { get; set; } = string.Empty;
    public string TransactionType { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string FromAccountId { get; set; } = string.Empty;
    public string ToAccountId { get; set; } = string.Empty;
    public string Rail { get; set; } = string.Empty;
    public string ChainId { get; set; } = string.Empty;
    public string JurisdictionCode { get; set; } = string.Empty;
    public Dictionary<string, string> ComplianceFlags { get; set; } = new();
    public string SovereignAuth { get; set; } = string.Empty;
    public string LICKSignature { get; set; } = string.Empty;
    public bool QuantumSecured { get; set; } = true;
}

public class InfinityLedgerEntry
{
    public string EntryId { get; set; } = $"ILE-{Guid.NewGuid():N}".ToUpper();
    public string LedgerId { get; set; } = string.Empty;
    public string TransactionId { get; set; } = string.Empty;
    public string EntryType { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string FromAccountId { get; set; } = string.Empty;
    public string ToAccountId { get; set; } = string.Empty;
    public string Rail { get; set; } = string.Empty;
    public string ChainId { get; set; } = string.Empty;
    public string JurisdictionCode { get; set; } = string.Empty;
    public long SequenceNumber { get; set; }
    public string ImmutableHash { get; set; } = string.Empty;
    public string PreviousHash { get; set; } = string.Empty;
    public string QuantumSignature { get; set; } = string.Empty;
    public string BlockchainAnchor { get; set; } = string.Empty;
    public string LICKHash { get; set; } = string.Empty;
    public DateTime RecordedAt { get; set; } = DateTime.UtcNow;
    public string SovereignAttestation { get; set; } = string.Empty;
    public string OmegaClassification { get; set; } = "INFINITY";
}

public class InfinityLedgerSnapshot
{
    public string SnapshotId { get; set; } = Guid.NewGuid().ToString();
    public string LedgerId { get; set; } = string.Empty;
    public DateTime SnapshotAt { get; set; } = DateTime.UtcNow;
    public long TotalEntries { get; set; }
    public decimal TotalDebit { get; set; }
    public decimal TotalCredit { get; set; }
    public decimal Balance { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string LedgerStateHash { get; set; } = string.Empty;
    public string QuantumProof { get; set; } = string.Empty;
    public Dictionary<string, decimal> RailBreakdown { get; set; } = new();
    public Dictionary<string, decimal> ChainBreakdown { get; set; } = new();
    public string SovereignAttestation { get; set; } = string.Empty;
}

public class LedgerSyncUniversalRequest
{
    public string EntityId { get; set; } = string.Empty;
    public List<string> LedgerIds { get; set; } = new();
    public List<string> ChainIds { get; set; } = new();
    public List<string> Rails { get; set; } = new();
    public DateTime SyncFrom { get; set; }
    public string SovereignAuth { get; set; } = string.Empty;
    public string LICKSignature { get; set; } = string.Empty;
}

public class LedgerSyncUniversal
{
    public string SyncId { get; set; } = Guid.NewGuid().ToString();
    public int LedgersSynced { get; set; }
    public int ChainsSynced { get; set; }
    public int RailsSynced { get; set; }
    public long TotalEntriesSynced { get; set; }
    public bool IsConsistent { get; set; }
    public string UniversalStateHash { get; set; } = string.Empty;
    public List<string> Discrepancies { get; set; } = new();
    public string QuantumConsistencyProof { get; set; } = string.Empty;
    public DateTime SyncedAt { get; set; } = DateTime.UtcNow;
    public string SovereignAttestation { get; set; } = string.Empty;
}

public class CrossChainLedgerResult
{
    public string ReconciliationId { get; set; } = Guid.NewGuid().ToString();
    public string[] ChainIds { get; set; } = Array.Empty<string>();
    public DateTime From { get; set; }
    public DateTime To { get; set; }
    public long TotalTransactions { get; set; }
    public decimal TotalVolume { get; set; }
    public bool IsReconciled { get; set; }
    public List<string> Discrepancies { get; set; } = new();
    public string ReconciliationProof { get; set; } = string.Empty;
    public string QuantumProof { get; set; } = string.Empty;
    public string SovereignAttestation { get; set; } = string.Empty;
}

public class InfinitySettlementRequest
{
    public string SettlementId { get; set; } = Guid.NewGuid().ToString();
    public List<string> TransactionIds { get; set; } = new();
    public string SettlementRail { get; set; } = string.Empty;
    public string SettlementCurrency { get; set; } = string.Empty;
    public bool QuantumSecured { get; set; } = true;
    public string SovereignAuth { get; set; } = string.Empty;
    public string LICKSignature { get; set; } = string.Empty;
}

public class InfinitySettlementResult
{
    public string SettlementId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public decimal TotalSettled { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string RailUsed { get; set; } = string.Empty;
    public string BlockchainTxHash { get; set; } = string.Empty;
    public string QuantumSettlementProof { get; set; } = string.Empty;
    public string SovereignAttestation { get; set; } = string.Empty;
    public DateTime SettledAt { get; set; } = DateTime.UtcNow;
}

public class LedgerProofBundle
{
    public string BundleId { get; set; } = Guid.NewGuid().ToString();
    public string LedgerId { get; set; } = string.Empty;
    public List<string> EntryIds { get; set; } = new();
    public string MerkleRoot { get; set; } = string.Empty;
    public List<string> MerkleProofs { get; set; } = new();
    public string QuantumSignature { get; set; } = string.Empty;
    public string SovereignAttestation { get; set; } = string.Empty;
    public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;
}

public class InfinityLedgerAudit
{
    public string AuditId { get; set; } = Guid.NewGuid().ToString();
    public string LedgerId { get; set; } = string.Empty;
    public DateTime From { get; set; }
    public DateTime To { get; set; }
    public long TotalEntries { get; set; }
    public bool ChainIntegrityValid { get; set; }
    public List<string> Anomalies { get; set; } = new();
    public decimal TotalDebit { get; set; }
    public decimal TotalCredit { get; set; }
    public decimal BalanceDelta { get; set; }
    public string AuditChainHash { get; set; } = string.Empty;
    public string QuantumProof { get; set; } = string.Empty;
    public string SovereignAttestation { get; set; } = string.Empty;
}

public class UniversalBalanceSheet
{
    public string EntityId { get; set; } = string.Empty;
    public DateTime AsOf { get; set; } = DateTime.UtcNow;
    public Dictionary<string, decimal> BalancesByCurrency { get; set; } = new();
    public Dictionary<string, decimal> BalancesByRail { get; set; } = new();
    public Dictionary<string, decimal> BalancesByChain { get; set; } = new();
    public Dictionary<string, decimal> BalancesByJurisdiction { get; set; } = new();
    public decimal TotalNetWorth { get; set; }
    public string BaseCurrency { get; set; } = "USD";
    public string QuantumProof { get; set; } = string.Empty;
    public string SovereignAttestation { get; set; } = string.Empty;
}

public class KoreChainLedgerSync
{
    public string SyncId { get; set; } = Guid.NewGuid().ToString();
    public string KoreChainId { get; set; } = string.Empty;
    public long BlockHeight { get; set; }
    public long TransactionsSynced { get; set; }
    public string ChainStateHash { get; set; } = string.Empty;
    public bool IsConsistent { get; set; }
    public DateTime SyncedAt { get; set; } = DateTime.UtcNow;
    public string QuantumProof { get; set; } = string.Empty;
}

public class BALKCLedgerRequest
{
    public string BALKCEntityId { get; set; } = string.Empty;
    public string BALKCNetwork { get; set; } = string.Empty;
    public DateTime SyncFrom { get; set; }
    public string SovereignAuth { get; set; } = string.Empty;
    public string LICKSignature { get; set; } = string.Empty;
}

public class BALKCIntegrationResult
{
    public string IntegrationId { get; set; } = Guid.NewGuid().ToString();
    public string BALKCEntityId { get; set; } = string.Empty;
    public long TransactionsSynced { get; set; }
    public bool IsConsistent { get; set; }
    public string BALKCStateHash { get; set; } = string.Empty;
    public string QuantumProof { get; set; } = string.Empty;
    public DateTime SyncedAt { get; set; } = DateTime.UtcNow;
    public string SovereignAttestation { get; set; } = string.Empty;
}

public class LedgerComplianceResult
{
    public string LedgerId { get; set; } = string.Empty;
    public List<string> FrameworksChecked { get; set; } = new();
    public bool FullyCompliant { get; set; }
    public Dictionary<string, bool> FrameworkResults { get; set; } = new();
    public List<string> Violations { get; set; } = new();
    public string ComplianceProof { get; set; } = string.Empty;
    public string SovereignAttestation { get; set; } = string.Empty;
    public DateTime ValidatedAt { get; set; } = DateTime.UtcNow;
}

public class QuantumSettlementProof
{
    public string SettlementId { get; set; } = string.Empty;
    public string QuantumSignature { get; set; } = string.Empty;
    public string LatticeCommitment { get; set; } = string.Empty;
    public string ZKProof { get; set; } = string.Empty;
    public string MerkleRoot { get; set; } = string.Empty;
    public string BlockchainAnchor { get; set; } = string.Empty;
    public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;
    public string SovereignAttestation { get; set; } = string.Empty;
}

public class InfinityLedgerHealth
{
    public DateTime CheckedAt { get; set; } = DateTime.UtcNow;
    public bool IsHealthy { get; set; }
    public long TotalLedgers { get; set; }
    public long TotalEntries { get; set; }
    public double WriteLatencyMs { get; set; }
    public double ReadLatencyMs { get; set; }
    public string LedgerStateHash { get; set; } = string.Empty;
    public Dictionary<string, string> RailStatus { get; set; } = new();
    public Dictionary<string, string> ChainStatus { get; set; } = new();
}

public class CrossJurisdictionLedger
{
    public string EntityId { get; set; } = string.Empty;
    public List<string> Jurisdictions { get; set; } = new();
    public Dictionary<string, InfinityLedgerSnapshot> JurisdictionSnapshots { get; set; } = new();
    public string UnifiedStateHash { get; set; } = string.Empty;
    public bool IsConsistent { get; set; }
    public string QuantumProof { get; set; } = string.Empty;
    public string SovereignAttestation { get; set; } = string.Empty;
}

public class LedgerImmutabilityProof
{
    public string LedgerId { get; set; } = string.Empty;
    public bool IsImmutable { get; set; }
    public string MerkleRoot { get; set; } = string.Empty;
    public string QuantumHashChain { get; set; } = string.Empty;
    public string BlockchainAnchor { get; set; } = string.Empty;
    public DateTime VerifiedAt { get; set; } = DateTime.UtcNow;
    public string SovereignAttestation { get; set; } = string.Empty;
}

public class InfinityLedgerStats
{
    public DateTime From { get; set; }
    public DateTime To { get; set; }
    public long TotalTransactions { get; set; }
    public decimal TotalVolume { get; set; }
    public Dictionary<string, long> TransactionsByRail { get; set; } = new();
    public Dictionary<string, decimal> VolumeByRail { get; set; } = new();
    public Dictionary<string, long> TransactionsByChain { get; set; } = new();
    public double AverageSettlementTimeMs { get; set; }
    public double SuccessRate { get; set; }
}

public class SovereignLedgerAttestation
{
    public string LedgerId { get; set; } = string.Empty;
    public string AttestationId { get; set; } = Guid.NewGuid().ToString();
    public string SovereignAuthority { get; set; } = string.Empty;
    public string AttestationProof { get; set; } = string.Empty;
    public string QuantumSignature { get; set; } = string.Empty;
    public string LedgerStateHash { get; set; } = string.Empty;
    public DateTime AttestedAt { get; set; } = DateTime.UtcNow;
    public string BlockchainAnchor { get; set; } = string.Empty;
}

public class LedgerReplayResult
{
    public string ReplayId { get; set; } = Guid.NewGuid().ToString();
    public string LedgerId { get; set; } = string.Empty;
    public long EntriesReplayed { get; set; }
    public bool IntegrityMaintained { get; set; }
    public string ReplayStateHash { get; set; } = string.Empty;
    public string QuantumProof { get; set; } = string.Empty;
    public DateTime ReplayedAt { get; set; } = DateTime.UtcNow;
}

public class InfinityLedgerExport
{
    public string ExportId { get; set; } = Guid.NewGuid().ToString();
    public string LedgerId { get; set; } = string.Empty;
    public string Format { get; set; } = string.Empty;
    public long EntryCount { get; set; }
    public string ExportHash { get; set; } = string.Empty;
    public string DownloadUrl { get; set; } = string.Empty;
    public DateTime ExpiresAt { get; set; } = DateTime.UtcNow.AddHours(24);
    public string SovereignAttestation { get; set; } = string.Empty;
}

public class MultiRailReconciliation
{
    public string EntityId { get; set; } = string.Empty;
    public DateTime Date { get; set; }
    public Dictionary<string, RailReconciliationEntry> RailResults { get; set; } = new();
    public bool AllRailsReconciled { get; set; }
    public string UnifiedReconciliationHash { get; set; } = string.Empty;
    public string QuantumProof { get; set; } = string.Empty;
    public string SovereignAttestation { get; set; } = string.Empty;
}

public class RailReconciliationEntry
{
    public string RailId { get; set; } = string.Empty;
    public decimal ExpectedBalance { get; set; }
    public decimal ActualBalance { get; set; }
    public decimal Variance { get; set; }
    public bool IsReconciled { get; set; }
    public List<string> Discrepancies { get; set; } = new();
}

// ═══════════════════════════════════════════════════════════════════
// UNIVERSAL ORACLE NETWORK MODELS
// ═══════════════════════════════════════════════════════════════════

public class OracleNetworkQuery
{
    public string QueryId { get; set; } = Guid.NewGuid().ToString();
    public string DataType { get; set; } = string.Empty;
    public string DataKey { get; set; } = string.Empty;
    public List<string> PreferredOracles { get; set; } = new();
    public int MinConsensusOracles { get; set; } = 3;
    public string QueryTier { get; set; } = "INFINITY";
    public Dictionary<string, object> QueryParameters { get; set; } = new();
    public string LICKSignature { get; set; } = string.Empty;
    public bool RequireQuantumProof { get; set; } = true;
}

public class UniversalOracleResult
{
    public string QueryId { get; set; } = string.Empty;
    public string DataType { get; set; } = string.Empty;
    public string DataKey { get; set; } = string.Empty;
    public object Data { get; set; } = new();
    public int OraclesConsulted { get; set; }
    public int OraclesAgreed { get; set; }
    public double ConsensusScore { get; set; }
    public string OracleProof { get; set; } = string.Empty;
    public string QuantumSignature { get; set; } = string.Empty;
    public DateTime FetchedAt { get; set; } = DateTime.UtcNow;
    public DateTime DataTimestamp { get; set; }
    public string SovereignAttestation { get; set; } = string.Empty;
    public string OmegaClassification { get; set; } = "INFINITY";
}

public class PriceFeedResult
{
    public string FeedId { get; set; } = Guid.NewGuid().ToString();
    public Dictionary<string, InstrumentPrice> Prices { get; set; } = new();
    public string BaseCurrency { get; set; } = string.Empty;
    public DateTime PriceTimestamp { get; set; } = DateTime.UtcNow;
    public int OracleConsensusCount { get; set; }
    public double ConsensusScore { get; set; }
    public string OracleProof { get; set; } = string.Empty;
    public string QuantumSignature { get; set; } = string.Empty;
}

public class InstrumentPrice
{
    public string Symbol { get; set; } = string.Empty;
    public decimal Bid { get; set; }
    public decimal Ask { get; set; }
    public decimal Mid { get; set; }
    public decimal Volume { get; set; }
    public string Exchange { get; set; } = string.Empty;
    public DateTime LastUpdated { get; set; }
}

public class LegalOracleQuery
{
    public string JurisdictionCode { get; set; } = string.Empty;
    public string LegalDataType { get; set; } = string.Empty;
    public string EntityId { get; set; } = string.Empty;
    public string QueryContext { get; set; } = string.Empty;
    public string LICKSignature { get; set; } = string.Empty;
}

public class LegalOracleResult
{
    public string QueryId { get; set; } = Guid.NewGuid().ToString();
    public string JurisdictionCode { get; set; } = string.Empty;
    public string LegalDataType { get; set; } = string.Empty;
    public Dictionary<string, object> LegalData { get; set; } = new();
    public string LegalAuthority { get; set; } = string.Empty;
    public DateTime DataEffectiveDate { get; set; }
    public string OracleProof { get; set; } = string.Empty;
    public string SovereignAttestation { get; set; } = string.Empty;
}

public class SovereignOracleQuery
{
    public string SovereignJurisdiction { get; set; } = string.Empty;
    public string SovereignDataType { get; set; } = string.Empty;
    public string EntityId { get; set; } = string.Empty;
    public string ClassificationLevel { get; set; } = "PRIME";
    public string SovereignAuth { get; set; } = string.Empty;
    public string LICKSignature { get; set; } = string.Empty;
}

public class SovereignOracleResult
{
    public string QueryId { get; set; } = Guid.NewGuid().ToString();
    public string SovereignJurisdiction { get; set; } = string.Empty;
    public Dictionary<string, object> SovereignData { get; set; } = new();
    public string SovereignAuthority { get; set; } = string.Empty;
    public string OracleProof { get; set; } = string.Empty;
    public string QuantumSignature { get; set; } = string.Empty;
    public string SovereignAttestation { get; set; } = string.Empty;
    public DateTime FetchedAt { get; set; } = DateTime.UtcNow;
}

public class RegulatoryOracleQuery
{
    public string Framework { get; set; } = string.Empty;
    public string JurisdictionCode { get; set; } = string.Empty;
    public string EntityId { get; set; } = string.Empty;
    public string RegulatoryDataType { get; set; } = string.Empty;
    public string LICKSignature { get; set; } = string.Empty;
}

public class RegulatoryOracleResult
{
    public string QueryId { get; set; } = Guid.NewGuid().ToString();
    public string Framework { get; set; } = string.Empty;
    public string JurisdictionCode { get; set; } = string.Empty;
    public Dictionary<string, object> RegulatoryData { get; set; } = new();
    public bool EntityCompliant { get; set; }
    public List<string> RequirementsMetFlags { get; set; } = new();
    public string OracleProof { get; set; } = string.Empty;
    public string SovereignAttestation { get; set; } = string.Empty;
}

public class OracleNetworkHealth
{
    public DateTime CheckedAt { get; set; } = DateTime.UtcNow;
    public int TotalOracles { get; set; }
    public int OnlineOracles { get; set; }
    public double ConsensusLatencyMs { get; set; }
    public double DataFreshnessScore { get; set; }
    public Dictionary<string, string> OracleStatuses { get; set; } = new();
    public string NetworkStateHash { get; set; } = string.Empty;
}

public class OracleConsensusResult
{
    public string[] OracleIds { get; set; } = Array.Empty<string>();
    public string DataKey { get; set; } = string.Empty;
    public object? ConsensusValue { get; set; }
    public int AgreementCount { get; set; }
    public int DisagreementCount { get; set; }
    public double ConsensusScore { get; set; }
    public string ConsensusProof { get; set; } = string.Empty;
    public string QuantumSignature { get; set; } = string.Empty;
    public DateTime ReachedAt { get; set; } = DateTime.UtcNow;
}

public class OracleProofBundle
{
    public string QueryId { get; set; } = string.Empty;
    public List<string> OracleProofs { get; set; } = new();
    public string AggregateProof { get; set; } = string.Empty;
    public string QuantumSignature { get; set; } = string.Empty;
    public string MerkleRoot { get; set; } = string.Empty;
    public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;
    public string SovereignAttestation { get; set; } = string.Empty;
}

public class MultiSourceOracleRequest
{
    public List<string> OracleIds { get; set; } = new();
    public string DataKey { get; set; } = string.Empty;
    public string AggregationStrategy { get; set; } = "WEIGHTED_MEDIAN";
    public Dictionary<string, double> OracleWeights { get; set; } = new();
    public string LICKSignature { get; set; } = string.Empty;
}

public class AggregatedOracleResult
{
    public string AggregationId { get; set; } = Guid.NewGuid().ToString();
    public object? AggregatedValue { get; set; }
    public string AggregationStrategy { get; set; } = string.Empty;
    public int SourcesUsed { get; set; }
    public double AggregationConfidence { get; set; }
    public string AggregationProof { get; set; } = string.Empty;
    public string QuantumSignature { get; set; } = string.Empty;
    public DateTime AggregatedAt { get; set; } = DateTime.UtcNow;
}

public class OracleFeedSubscription
{
    public string SubscriptionId { get; set; } = Guid.NewGuid().ToString();
    public string DataKey { get; set; } = string.Empty;
    public string CallbackUrl { get; set; } = string.Empty;
    public TimeSpan UpdateInterval { get; set; } = TimeSpan.FromMinutes(1);
    public string SubscriberId { get; set; } = string.Empty;
    public string LICKSignature { get; set; } = string.Empty;
}

public class OracleSubscription
{
    public string SubscriptionId { get; set; } = string.Empty;
    public string DataKey { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public DateTime SubscribedAt { get; set; } = DateTime.UtcNow;
    public DateTime? ExpiresAt { get; set; }
}

public class OracleHistoryResult
{
    public string DataKey { get; set; } = string.Empty;
    public List<OracleHistoryPoint> DataPoints { get; set; } = new();
    public DateTime From { get; set; }
    public DateTime To { get; set; }
    public long TotalPoints { get; set; }
}

public class OracleHistoryPoint
{
    public DateTime Timestamp { get; set; }
    public object? Value { get; set; }
    public double ConfidenceScore { get; set; }
    public int OraclesConsulted { get; set; }
}

public class KoreChainOracleResult
{
    public string DataType { get; set; } = string.Empty;
    public string KoreChainId { get; set; } = string.Empty;
    public object? ChainData { get; set; }
    public long BlockHeight { get; set; }
    public string ChainProof { get; set; } = string.Empty;
    public string QuantumSignature { get; set; } = string.Empty;
    public DateTime FetchedAt { get; set; } = DateTime.UtcNow;
}

public class CrossChainPriceResult
{
    public Dictionary<string, Dictionary<string, decimal>> ChainPrices { get; set; } = new();
    public string[] ChainIds { get; set; } = Array.Empty<string>();
    public string[] Symbols { get; set; } = Array.Empty<string>();
    public DateTime PriceTimestamp { get; set; } = DateTime.UtcNow;
    public string ConsensusProof { get; set; } = string.Empty;
    public string QuantumSignature { get; set; } = string.Empty;
}

public class OracleReliabilityScore
{
    public string OracleId { get; set; } = string.Empty;
    public double ReliabilityScore { get; set; }
    public double UptimePercent { get; set; }
    public double DataAccuracyScore { get; set; }
    public double ConsensusParticipationRate { get; set; }
    public long TotalQueries { get; set; }
    public long SuccessfulQueries { get; set; }
    public DateTime ScoredAt { get; set; } = DateTime.UtcNow;
}

public class OracleAnomalyAlert
{
    public string AlertId { get; set; } = Guid.NewGuid().ToString();
    public string DataKey { get; set; } = string.Empty;
    public string AnomalyType { get; set; } = string.Empty;
    public string AnomalyDescription { get; set; } = string.Empty;
    public double Severity { get; set; }
    public List<string> AffectedOracles { get; set; } = new();
    public DateTime DetectedAt { get; set; } = DateTime.UtcNow;
    public string RecommendedAction { get; set; } = string.Empty;
}

// ═══════════════════════════════════════════════════════════════════
// INFINITY PAYMENT ROUTER MODELS
// ═══════════════════════════════════════════════════════════════════

public class InfinityPaymentRequest
{
    public string PaymentId { get; set; } = $"IPR-{Guid.NewGuid():N}".ToUpper();
    public string FromAccountId { get; set; } = string.Empty;
    public string ToAccountId { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string PreferredRail { get; set; } = string.Empty;
    public List<string> AllowedRails { get; set; } = new();
    public string Purpose { get; set; } = string.Empty;
    public string JurisdictionCode { get; set; } = string.Empty;
    public bool QuantumSecured { get; set; } = true;
    public string SovereignAuth { get; set; } = string.Empty;
    public string LICKSignature { get; set; } = string.Empty;
    public bool OptimizeForCost { get; set; }
    public bool OptimizeForSpeed { get; set; } = true;
}

public class InfinityRouteResult
{
    public string PaymentId { get; set; } = string.Empty;
    public string RailSelected { get; set; } = string.Empty;
    public string RouteId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public decimal FeeCharged { get; set; }
    public string FeeCurrency { get; set; } = string.Empty;
    public TimeSpan EstimatedSettlementTime { get; set; }
    public string RoutingProof { get; set; } = string.Empty;
    public string QuantumSignature { get; set; } = string.Empty;
    public string BlockchainAnchor { get; set; } = string.Empty;
    public DateTime RoutedAt { get; set; } = DateTime.UtcNow;
    public string SovereignAttestation { get; set; } = string.Empty;
    public string OmegaClassification { get; set; } = "INFINITY";
}

public class PaymentRailQuery
{
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string FromJurisdiction { get; set; } = string.Empty;
    public string ToJurisdiction { get; set; } = string.Empty;
    public string PaymentPurpose { get; set; } = string.Empty;
    public bool OptimizeForCost { get; set; }
    public bool OptimizeForSpeed { get; set; } = true;
    public bool RequiresQuantumSecurity { get; set; } = true;
}

public class RailSelectionResult
{
    public string SelectedRail { get; set; } = string.Empty;
    public List<RailOption> AllOptions { get; set; } = new();
    public string SelectionRationale { get; set; } = string.Empty;
    public decimal EstimatedFee { get; set; }
    public TimeSpan EstimatedTime { get; set; }
    public double ConfidenceScore { get; set; }
}

public class RailOption
{
    public string RailId { get; set; } = string.Empty;
    public string RailName { get; set; } = string.Empty;
    public decimal Fee { get; set; }
    public TimeSpan SettlementTime { get; set; }
    public bool Available { get; set; }
    public double ReliabilityScore { get; set; }
    public double OptimizationScore { get; set; }
}

public class SWIFTPaymentRequest
{
    public string PaymentId { get; set; } = string.Empty;
    public string SenderBIC { get; set; } = string.Empty;
    public string ReceiverBIC { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string SWIFTMessageType { get; set; } = "MT103";
    public string Reference { get; set; } = string.Empty;
    public string LICKSignature { get; set; } = string.Empty;
}

public class SWIFTRouteResult
{
    public string PaymentId { get; set; } = string.Empty;
    public string SWIFTRef { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string RoutingPath { get; set; } = string.Empty;
    public TimeSpan EstimatedSettlement { get; set; }
    public string RoutingProof { get; set; } = string.Empty;
}

public class SEPAPaymentRequest
{
    public string PaymentId { get; set; } = string.Empty;
    public string FromIBAN { get; set; } = string.Empty;
    public string ToIBAN { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "EUR";
    public string Reference { get; set; } = string.Empty;
    public bool IsInstant { get; set; }
    public string LICKSignature { get; set; } = string.Empty;
}

public class SEPARouteResult
{
    public string PaymentId { get; set; } = string.Empty;
    public string SEPARef { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public bool IsInstantPayment { get; set; }
    public TimeSpan EstimatedSettlement { get; set; }
    public string RoutingProof { get; set; } = string.Empty;
}

public class RTGSPaymentRequest
{
    public string PaymentId { get; set; } = string.Empty;
    public string FromBankId { get; set; } = string.Empty;
    public string ToBankId { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string RTGSSystem { get; set; } = string.Empty;
    public string LICKSignature { get; set; } = string.Empty;
}

public class RTGSRouteResult
{
    public string PaymentId { get; set; } = string.Empty;
    public string RTGSRef { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public decimal FinalAmount { get; set; }
    public TimeSpan SettlementTime { get; set; }
    public string RoutingProof { get; set; } = string.Empty;
}

public class CBDCPaymentRequest
{
    public string PaymentId { get; set; } = string.Empty;
    public string FromCBDCWallet { get; set; } = string.Empty;
    public string ToCBDCWallet { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string CBDCCurrency { get; set; } = string.Empty;
    public string IssuingCentralBank { get; set; } = string.Empty;
    public string LICKSignature { get; set; } = string.Empty;
}

public class CBDCRouteResult
{
    public string PaymentId { get; set; } = string.Empty;
    public string CBDCTxHash { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public TimeSpan SettlementTime { get; set; }
    public string RoutingProof { get; set; } = string.Empty;
    public string QuantumSignature { get; set; } = string.Empty;
}

public class BlockchainPaymentRequest
{
    public string PaymentId { get; set; } = string.Empty;
    public string FromAddress { get; set; } = string.Empty;
    public string ToAddress { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string TokenSymbol { get; set; } = string.Empty;
    public string ChainId { get; set; } = string.Empty;
    public decimal GasLimit { get; set; }
    public string LICKSignature { get; set; } = string.Empty;
}

public class BlockchainRouteResult
{
    public string PaymentId { get; set; } = string.Empty;
    public string TxHash { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public decimal GasUsed { get; set; }
    public TimeSpan ConfirmationTime { get; set; }
    public string RoutingProof { get; set; } = string.Empty;
    public string QuantumSignature { get; set; } = string.Empty;
}

public class KoreChainPaymentRequest
{
    public string PaymentId { get; set; } = string.Empty;
    public string FromKoreAddress { get; set; } = string.Empty;
    public string ToKoreAddress { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string KoreToken { get; set; } = "KRPT";
    public string KoreChainId { get; set; } = string.Empty;
    public string LICKSignature { get; set; } = string.Empty;
    public bool SovereignSettlement { get; set; } = true;
}

public class KoreChainRouteResult
{
    public string PaymentId { get; set; } = string.Empty;
    public string KoreChainTxHash { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public TimeSpan SettlementTime { get; set; }
    public string SovereignAttestation { get; set; } = string.Empty;
    public string RoutingProof { get; set; } = string.Empty;
    public string QuantumSignature { get; set; } = string.Empty;
}

public class MultiRailPaymentRequest
{
    public string PaymentId { get; set; } = string.Empty;
    public decimal TotalAmount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public List<RailAllocation> RailAllocations { get; set; } = new();
    public string OptimizationGoal { get; set; } = "SPEED";
    public string LICKSignature { get; set; } = string.Empty;
    public string SovereignAuth { get; set; } = string.Empty;
}

public class RailAllocation
{
    public string RailId { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public double AllocationPercent { get; set; }
}

public class MultiRailRouteResult
{
    public string PaymentId { get; set; } = string.Empty;
    public List<InfinityRouteResult> RailResults { get; set; } = new();
    public decimal TotalAmountRouted { get; set; }
    public decimal TotalFees { get; set; }
    public bool AllRailsSucceeded { get; set; }
    public string AggregateProof { get; set; } = string.Empty;
    public string QuantumSignature { get; set; } = string.Empty;
    public DateTime CompletedAt { get; set; } = DateTime.UtcNow;
    public string SovereignAttestation { get; set; } = string.Empty;
}

public class PaymentRouterHealth
{
    public DateTime CheckedAt { get; set; } = DateTime.UtcNow;
    public bool IsHealthy { get; set; }
    public Dictionary<string, bool> RailAvailability { get; set; } = new();
    public Dictionary<string, double> RailLatency { get; set; } = new();
    public double SuccessRate { get; set; }
    public long TotalPaymentsRouted { get; set; }
    public string RouterStateHash { get; set; } = string.Empty;
}

public class RailAvailability
{
    public Dictionary<string, RailStatus> RailStatuses { get; set; } = new();
    public int AvailableRails { get; set; }
    public int TotalRails { get; set; }
    public DateTime CheckedAt { get; set; } = DateTime.UtcNow;
}

public class RailStatus
{
    public string RailId { get; set; } = string.Empty;
    public bool IsAvailable { get; set; }
    public double LatencyMs { get; set; }
    public double Throughput { get; set; }
    public string StatusMessage { get; set; } = string.Empty;
    public DateTime LastChecked { get; set; }
}

public class FeeEstimateResult
{
    public string PaymentId { get; set; } = string.Empty;
    public Dictionary<string, decimal> FeesByRail { get; set; } = new();
    public string RecommendedRail { get; set; } = string.Empty;
    public decimal LowestFee { get; set; }
    public string LowestFeeRail { get; set; } = string.Empty;
    public string FastestRail { get; set; } = string.Empty;
    public DateTime EstimatedAt { get; set; } = DateTime.UtcNow;
}

public class RoutingAnalytics
{
    public DateTime From { get; set; }
    public DateTime To { get; set; }
    public long TotalPaymentsRouted { get; set; }
    public Dictionary<string, long> PaymentsByRail { get; set; } = new();
    public Dictionary<string, decimal> VolumeByRail { get; set; } = new();
    public double OverallSuccessRate { get; set; }
    public double AverageRoutingLatencyMs { get; set; }
    public decimal TotalFeesCollected { get; set; }
}

public class PaymentTrackingResult
{
    public string PaymentId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string RailUsed { get; set; } = string.Empty;
    public List<PaymentTrackingEvent> Events { get; set; } = new();
    public DateTime? SettledAt { get; set; }
    public string SettlementProof { get; set; } = string.Empty;
}

public class PaymentTrackingEvent
{
    public string EventType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public DateTime OccurredAt { get; set; }
    public string EventHash { get; set; } = string.Empty;
}

public class FailoverRouteResult
{
    public string PaymentId { get; set; } = string.Empty;
    public string OriginalRail { get; set; } = string.Empty;
    public string FailoverRail { get; set; } = string.Empty;
    public string FailoverReason { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string RoutingProof { get; set; } = string.Empty;
    public DateTime FailedOverAt { get; set; } = DateTime.UtcNow;
}
