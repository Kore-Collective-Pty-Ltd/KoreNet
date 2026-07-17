using System;
using System.Collections.Generic;

namespace Common.Fabric.Models
{
    /// <summary>
    /// Omega Prime Infinity++ Models
    /// Production-ready, military-grade transaction processing with APO visibility,
    /// ESC anchoring, ULL-RID broadcasting, HB777 forensic packs, and cinematic graph rendering
    /// </summary>

    #region APO (Available-Pending-Outstanding) Visibility Models

    public enum ApoVisibilityState
    {
        Invisible,
        Visible,
        Dependable,
        Available,
        Spendable
    }

    public enum TransactionHoldType
    {
        None,
        FraudPending,
        AmlHold,
        InternalReview,
        SettlementOnly,
        LedgerPremerge,
        TreasuryRestriction,
        SuspenseHeld
    }

    public class ApoVisibilityRecord
    {
        public string TransactionId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public ApoVisibilityState CurrentState { get; set; } = ApoVisibilityState.Invisible;
        public ApoVisibilityState TargetState { get; set; } = ApoVisibilityState.Spendable;
        public List<TransactionHoldType> OverriddenHolds { get; set; } = new();
        public DateTime? VisibleAt { get; set; }
        public DateTime? DependableAt { get; set; }
        public DateTime? AvailableAt { get; set; }
        public DateTime? SpendableAt { get; set; }
        public string LickChainSignature { get; set; } = string.Empty;
        public string EscAnchorId { get; set; } = string.Empty;
        public string UllRidBroadcastId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Provider { get; set; } = string.Empty; // JPM, Wise, VX, KoreVault
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    #endregion

    #region ESC (Escrow Settlement Chain) Anchor Models

    public class EscAnchor
    {
        public string EscAnchorId { get; set; } = string.Empty;
        public string EscAddress { get; set; } = string.Empty;
        public string EscHash { get; set; } = string.Empty;
        public string KoreChainBlockHash { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string PostingAuthority { get; set; } = string.Empty;
        public string SettlementStatus { get; set; } = string.Empty;
        public string AnchorType { get; set; } = "OMEGA_PRIME_INFINITY";
        public Dictionary<string, string> ChainReferences { get; set; } = new();
    }

    #endregion

    #region ULL-RID (Universal Liquidity Ledger - Real-time ID) Broadcast Models

    public class UllRidBroadcast
    {
        public string BroadcastId { get; set; } = string.Empty;
        public string UllRid { get; set; } = string.Empty;
        public DateTime BroadcastTimestamp { get; set; }
        public List<string> TargetSystems { get; set; } = new()
        {
            "KoreChain",
            "KorePulse",
            "KoreRouter",
            "KoreNetFabric",
            "SentinelOps",
            "MasterVault"
        };
        public Dictionary<string, UllRidBroadcastStatus> SystemStatuses { get; set; } = new();
        public string VisibilityPacketHash { get; set; } = string.Empty;
        public ApoVisibilityRecord VisibilityRecord { get; set; } = new();
    }

    public class UllRidBroadcastStatus
    {
        public string System { get; set; } = string.Empty;
        public string Status { get; set; } = "PENDING";
        public DateTime? ReceivedAt { get; set; }
        public DateTime? AcknowledgedAt { get; set; }
        public string AckHash { get; set; } = string.Empty;
    }

    #endregion

    #region HB777 Forensic Pack Models

    public class Hb777ForensicPack
    {
        public string PackId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }

        // Complete hop pathway
        public List<Hb777HopNode> HopPathway { get; set; } = new();

        // Nostro-suspense map
        public NostroSuspenseMap NostroSuspenseMapping { get; set; } = new();

        // Wise corridor trace
        public WiseCorridorTrace WiseTrace { get; set; } = new();

        // JPM internal ledger path
        public JpmLedgerPath JpmPath { get; set; } = new();

        // Vault origin lineage
        public VaultOriginLineage VaultLineage { get; set; } = new();

        // ESC + ULL mapping
        public EscUllMapping EscUllMap { get; set; } = new();

        // Ledger to Available transformation record
        public LedgerTransformationRecord TransformationRecord { get; set; } = new();

        // Compliance and verification
        public Hb777ComplianceSection Compliance { get; set; } = new();
    }

    public class Hb777HopNode
    {
        public int HopNumber { get; set; }
        public string NodeType { get; set; } = string.Empty; // Vault, Nostro, Intermediary, Settlement, CommonAccount, Ledger, Beneficiary
        public string NodeId { get; set; } = string.Empty;
        public string NodeName { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public DateTime EntryTimestamp { get; set; }
        public DateTime? ExitTimestamp { get; set; }
        public decimal AmountIn { get; set; }
        public decimal AmountOut { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class NostroSuspenseMap
    {
        public string NostroAccountId { get; set; } = string.Empty;
        public string NostroSwift { get; set; } = string.Empty;
        public string SuspenseBucket { get; set; } = string.Empty;
        public decimal SuspenseAmount { get; set; }
        public string SuspenseReason { get; set; } = string.Empty;
        public DateTime? ClearedAt { get; set; }
        public string ClearanceMethod { get; set; } = string.Empty;
        public List<string> RelatedTransactions { get; set; } = new();
    }

    public class WiseCorridorTrace
    {
        public string WiseTransferId { get; set; } = string.Empty;
        public string SourceCurrency { get; set; } = string.Empty;
        public string TargetCurrency { get; set; } = string.Empty;
        public decimal ExchangeRate { get; set; }
        public string CorridorPath { get; set; } = string.Empty;
        public List<WiseCorridorHop> CorridorHops { get; set; } = new();
        public string PooledAccountId { get; set; } = string.Empty;
        public DateTime? SettledAt { get; set; }
    }

    public class WiseCorridorHop
    {
        public int Sequence { get; set; }
        public string Location { get; set; } = string.Empty;
        public string AccountType { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string Status { get; set; } = string.Empty;
    }

    public class JpmLedgerPath
    {
        public string JpmAccountId { get; set; } = string.Empty;
        public string JpmSwift { get; set; } = string.Empty;
        public List<JpmLedgerEntry> LedgerEntries { get; set; } = new();
        public string ClearingSystem { get; set; } = string.Empty;
        public string SettlementPool { get; set; } = string.Empty;
        public DateTime? PostedAt { get; set; }
    }

    public class JpmLedgerEntry
    {
        public string EntryId { get; set; } = string.Empty;
        public string EntryType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string LedgerName { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
    }

    public class VaultOriginLineage
    {
        public string OriginVaultId { get; set; } = string.Empty;
        public string VaultType { get; set; } = string.Empty;
        public string VaultJurisdiction { get; set; } = string.Empty;
        public List<string> AuthorizedSigners { get; set; } = new();
        public DateTime CreatedAt { get; set; }
        public List<VaultLineageEvent> LineageEvents { get; set; } = new();
    }

    public class VaultLineageEvent
    {
        public string EventId { get; set; } = string.Empty;
        public string EventType { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string Actor { get; set; } = string.Empty;
        public string Details { get; set; } = string.Empty;
    }

    public class EscUllMapping
    {
        public string EscAnchorId { get; set; } = string.Empty;
        public string UllRid { get; set; } = string.Empty;
        public string MappingHash { get; set; } = string.Empty;
        public DateTime MappedAt { get; set; }
        public string VerificationStatus { get; set; } = string.Empty;
    }

    public class LedgerTransformationRecord
    {
        public string TransformationId { get; set; } = string.Empty;
        public string SourceLedger { get; set; } = string.Empty;
        public string TargetLedger { get; set; } = string.Empty;
        public ApoVisibilityState FromState { get; set; }
        public ApoVisibilityState ToState { get; set; }
        public DateTime TransformedAt { get; set; }
        public string TransformationMethod { get; set; } = string.Empty;
        public List<string> AppliedOverrides { get; set; } = new();
    }

    public class Hb777ComplianceSection
    {
        public string ComplianceCertificateNumber { get; set; } = string.Empty;
        public bool AmlCleared { get; set; }
        public bool KycVerified { get; set; }
        public bool SanctionsCleared { get; set; }
        public string BaselComplianceLevel { get; set; } = string.Empty;
        public string FatfComplianceStatus { get; set; } = string.Empty;
        public List<string> PidCodes { get; set; } = new();
        public DateTime VerifiedAt { get; set; }
    }

    #endregion

    #region Sovereign LICK Chain Models

    public class SovereignLickChainSignature
    {
        public string SignatureId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string SovereignSign { get; set; } = string.Empty;
        public string UniversalVerify { get; set; } = string.Empty;
        public string StandardTag { get; set; } = string.Empty;
        public string ChainHeader { get; set; } = string.Empty;
        public DateTime SignedAt { get; set; }
        public string SignerId { get; set; } = string.Empty;
        public string SignatureAlgorithm { get; set; } = "HMAC-SHA256";
        public bool IsVerified { get; set; }
    }

    #endregion

    #region Cinematic Graph Engine Models

    public class HolographicGraphModel
    {
        public string ModelId { get; set; } = string.Empty;
        public string RunId { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public HoloMetadata Metadata { get; set; } = new();
        public List<HoloGraphNode> Nodes { get; set; } = new();
        public List<HoloGraphEdge> Edges { get; set; } = new();
        public HoloTimeline Timeline { get; set; } = new();
        public List<HoloOverlay> Overlays { get; set; } = new();
    }

    public class HoloMetadata
    {
        public string OmegaPrimeRunId { get; set; } = string.Empty;
        public DateTime GenerationTimestamp { get; set; }
        public List<string> FiltersApplied { get; set; } = new();
        public List<string> CurrenciesIncluded { get; set; } = new();
        public List<string> ProvidersIncluded { get; set; } = new();
        public int TotalTransactions { get; set; }
        public decimal TotalValueUsd { get; set; }
        public string Version { get; set; } = "1.0.0";
    }

    public class HoloGraphNode
    {
        public string Id { get; set; } = string.Empty;
        public string Type { get; set; } = string.Empty; // vault, nostro, intermediary, settlement, commonAccount, ledger, beneficiary, suspenseBucket
        public string Name { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string SwiftBic { get; set; } = string.Empty;
        public ApoVisibilityState ApoStatus { get; set; }
        public string LickSignatureId { get; set; } = string.Empty;
        public string EscAnchorId { get; set; } = string.Empty;
        public string UllRid { get; set; } = string.Empty;
        public string Provider { get; set; } = string.Empty; // JPM, Wise, VX, KoreVault
        public HoloNodeStyle Style { get; set; } = new();
        public Dictionary<string, object> DomainAnnotations { get; set; } = new();
    }

    public class HoloNodeStyle
    {
        public string DefaultColor { get; set; } = "#3498db";
        public string Shape { get; set; } = "circle";
        public string Icon { get; set; } = string.Empty;
        public int Size { get; set; } = 50;
    }

    public class HoloGraphEdge
    {
        public string Id { get; set; } = string.Empty;
        public string From { get; set; } = string.Empty;
        public string To { get; set; } = string.Empty;
        public string RelationshipType { get; set; } = string.Empty; // vaultToNostro, nostroToSettlement, wiseCorridorHop, vxToJpm, etc.
        public List<string> TransactionIds { get; set; } = new();
        public string PrimaryTransactionId { get; set; } = string.Empty;
        public List<HoloEdgeTimestamp> Timestamps { get; set; } = new();
        public string Status { get; set; } = string.Empty; // pending, visible, spendable
        public string EscAnchorRef { get; set; } = string.Empty;
        public string LickSignatureRef { get; set; } = string.Empty;
        public string UllRidRef { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public HoloEdgeStyle Style { get; set; } = new();
    }

    public class HoloEdgeTimestamp
    {
        public DateTime Timestamp { get; set; }
        public string Event { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
    }

    public class HoloEdgeStyle
    {
        public string Color { get; set; } = "#95a5a6";
        public int Width { get; set; } = 2;
        public string LineStyle { get; set; } = "solid"; // solid, dashed, dotted
        public bool Animated { get; set; } = false;
    }

    public class HoloTimeline
    {
        public DateTime StartTime { get; set; }
        public DateTime EndTime { get; set; }
        public List<HoloTimelineEvent> KeyEvents { get; set; } = new();
        public int TotalDurationSeconds { get; set; }
    }

    public class HoloTimelineEvent
    {
        public string EventId { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string EventType { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public List<string> AffectedNodeIds { get; set; } = new();
        public List<string> AffectedEdgeIds { get; set; } = new();
    }

    public class HoloOverlay
    {
        public string OverlayId { get; set; } = string.Empty;
        public string OverlayType { get; set; } = string.Empty; // lickSignatures, escAnchors, ullBroadcasts
        public string Name { get; set; } = string.Empty;
        public bool Enabled { get; set; } = true;
        public List<string> ReferencedNodeIds { get; set; } = new();
        public List<string> ReferencedEdgeIds { get; set; } = new();
        public Dictionary<string, object> OverlayData { get; set; } = new();
    }

    public class CinematicPack
    {
        public string PackId { get; set; } = string.Empty;
        public string GraphRef { get; set; } = string.Empty; // Reference to .holo.json
        public string RunId { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public List<CinematicScene> Scenes { get; set; } = new();
        public CinematicExportSettings ExportSettings { get; set; } = new();
    }

    public class CinematicScene
    {
        public string SceneId { get; set; } = string.Empty;
        public string Title { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public DateTime TimeWindowStart { get; set; }
        public DateTime TimeWindowEnd { get; set; }
        public List<string> FocusNodes { get; set; } = new();
        public List<string> FocusEdges { get; set; } = new();
        public List<CinematicAnimation> Animations { get; set; } = new();
        public Dictionary<string, string> StatusColorMap { get; set; } = new()
        {
            ["pending"] = "#f39c12",
            ["visible"] = "#3498db",
            ["dependable"] = "#9b59b6",
            ["available"] = "#2ecc71",
            ["spendable"] = "#27ae60"
        };
    }

    public class CinematicAnimation
    {
        public string AnimationId { get; set; } = string.Empty;
        public string AnimationType { get; set; } = string.Empty; // highlightEdgeSequence, pulseNodeOnEvent, fadeAllExceptGroup
        public List<string> TargetIds { get; set; } = new();
        public int DurationMs { get; set; } = 1000;
        public Dictionary<string, object> Parameters { get; set; } = new();
    }

    public class CinematicExportSettings
    {
        public bool GenerateStaticFrames { get; set; } = true;
        public List<DateTime> FrameTimestamps { get; set; } = new();
        public string OutputFormat { get; set; } = "PNG";
        public int FrameWidth { get; set; } = 1920;
        public int FrameHeight { get; set; } = 1080;
    }

    #endregion

    #region Bank Officer Pack Models

    public class BankOfficerPack
    {
        public string PackId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }

        // Posting authority letter
        public PostingAuthorityLetter PostingAuthority { get; set; } = new();

        // Visibility confirmation
        public VisibilityConfirmation VisibilityConfirm { get; set; } = new();

        // UETR + KoreID mapping sheet
        public UetrKoreIdMappingSheet MappingSheet { get; set; } = new();

        // ESC anchor summary
        public EscAnchorSummary EscSummary { get; set; } = new();

        // HB777 forensic excerpt
        public Hb777ForensicExcerpt Hb777Excerpt { get; set; } = new();

        // Spendability certificate
        public SpendabilityCertificate SpendabilityCert { get; set; } = new();
    }

    public class PostingAuthorityLetter
    {
        public string LetterId { get; set; } = string.Empty;
        public string AuthorityType { get; set; } = "OMEGA_PRIME_INFINITY";
        public string AuthorizedBy { get; set; } = string.Empty;
        public DateTime AuthorizedAt { get; set; }
        public string TransactionReference { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string PostingInstructions { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
    }

    public class VisibilityConfirmation
    {
        public string ConfirmationId { get; set; } = string.Empty;
        public ApoVisibilityState CurrentState { get; set; }
        public DateTime ConfirmedAt { get; set; }
        public string ConfirmedBy { get; set; } = string.Empty;
        public string LedgerLocation { get; set; } = string.Empty;
        public string ServerName { get; set; } = string.Empty;
        public string InterfacePath { get; set; } = string.Empty;
        public bool FundsAccessible { get; set; }
    }

    public class UetrKoreIdMappingSheet
    {
        public string SheetId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string EscAnchorId { get; set; } = string.Empty;
        public string UllRid { get; set; } = string.Empty;
        public string SettlementId { get; set; } = string.Empty;
        public List<string> AllReferences { get; set; } = new();
        public DateTime MappedAt { get; set; }
    }

    public class EscAnchorSummary
    {
        public string SummaryId { get; set; } = string.Empty;
        public string EscAnchorId { get; set; } = string.Empty;
        public string EscAddress { get; set; } = string.Empty;
        public string EscHash { get; set; } = string.Empty;
        public string KoreChainBlockHash { get; set; } = string.Empty;
        public DateTime AnchoredAt { get; set; }
        public string VerificationUrl { get; set; } = string.Empty;
    }

    public class Hb777ForensicExcerpt
    {
        public string ExcerptId { get; set; } = string.Empty;
        public string FullPackReference { get; set; } = string.Empty;
        public int TotalHops { get; set; }
        public string OriginVault { get; set; } = string.Empty;
        public string FinalDestination { get; set; } = string.Empty;
        public List<string> KeyMilestones { get; set; } = new();
        public string ComplianceStatus { get; set; } = string.Empty;
    }

    public class SpendabilityCertificate
    {
        public string CertificateId { get; set; } = string.Empty;
        public string CertificateNumber { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public bool IsSpendable { get; set; }
        public DateTime CertifiedAt { get; set; }
        public string CertifiedBy { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public string BlockchainAnchor { get; set; } = string.Empty;
        public List<string> Conditions { get; set; } = new();
    }

    #endregion

    #region Omega Prime Infinity++ Main Request/Result Models

    public class OmegaPrimeInfinityRequest
    {
        public string RequestId { get; set; } = string.Empty;
        public DateTime RequestedAt { get; set; } = DateTime.UtcNow;
        public string RequestedBy { get; set; } = string.Empty;

        // Scope configuration
        public bool IncludeJpmChase { get; set; } = true;
        public bool IncludeWise { get; set; } = true;
        public bool IncludeVxFinancial { get; set; } = true;
        public bool IncludeKoreVault { get; set; } = true;

        // Transaction filters
        public DateTime? FromDate { get; set; }
        public DateTime? ToDate { get; set; }
        public List<string> Currencies { get; set; } = new();
        public List<string> VaultIds { get; set; } = new();
        public List<string> KoreIds { get; set; } = new();

        // Processing options
        public bool EnableApoVisibility { get; set; } = true;
        public bool EnableSovereignLickChain { get; set; } = true;
        public bool EnableEscAnchoring { get; set; } = true;
        public bool EnableUllRidBroadcast { get; set; } = true;
        public bool EnableHb777ForensicPacks { get; set; } = true;
        public bool EnableCinematicGraph { get; set; } = true;
        public bool EnableBankOfficerPacks { get; set; } = true;

        // Output options
        public string OutputDirectory { get; set; } = string.Empty;
        public bool GenerateConsolidatedReport { get; set; } = true;
        public bool GenerateIndividualPacks { get; set; } = true;
    }

    public class OmegaPrimeInfinityResult
    {
        public string RunId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public int TransactionCount { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public string EscAnchor { get; set; } = string.Empty;
        public string UllRid { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public bool Success { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public TimeSpan? Duration { get; set; }

        // Processing statistics
        public int TotalTransactionsProcessed { get; set; }
        public int JpmTransactions { get; set; }
        public int WiseTransactions { get; set; }
        public int VxTransactions { get; set; }
        public int KoreVaultTransactions { get; set; }

        // APO visibility results
        public int TransactionsConvertedToSpendable { get; set; }
        public int HoldsOverridden { get; set; }
        public List<ApoVisibilityRecord> ApoRecords { get; set; } = new();

        // LICK chain results
        public int LickSignaturesGenerated { get; set; }
        public List<SovereignLickChainSignature> LickSignatures { get; set; } = new();

        // ESC anchor results
        public int EscAnchorsCreated { get; set; }
        public List<EscAnchor> EscAnchors { get; set; } = new();

        // ULL-RID broadcast results
        public int UllBroadcastsSent { get; set; }
        public List<UllRidBroadcast> UllBroadcasts { get; set; } = new();

        // HB777 forensic packs
        public int Hb777PacksGenerated { get; set; }
        public List<Hb777ForensicPack> Hb777Packs { get; set; } = new();

        // Cinematic graph outputs
        public HolographicGraphModel HolographicGraph { get; set; } = new();
        public CinematicPack CinematicPackage { get; set; } = new();

        // Bank officer packs
        public int BankOfficerPacksGenerated { get; set; }
        public List<BankOfficerPack> BankOfficerPacks { get; set; } = new();

        // Output files
        public List<string> GeneratedFiles { get; set; } = new();
        public string HoloJsonPath { get; set; } = string.Empty;
        public string CinepackPath { get; set; } = string.Empty;
        public string ConsolidatedReportPath { get; set; } = string.Empty;

        // Errors and warnings
        public List<string> Errors { get; set; } = new();
        public List<string> Warnings { get; set; } = new();
    }

    #endregion

    #region Transaction Ingest Models

    public class IngestedTransaction
    {
        public string TransactionId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Provider { get; set; } = string.Empty; // JPM, Wise, VX, KoreVault
        public string TransactionType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SourceAccount { get; set; } = string.Empty;
        public string DestinationAccount { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string OriginatorName { get; set; } = string.Empty;
        public DateTime TransactionDate { get; set; }
        public string Status { get; set; } = string.Empty;
        public TransactionHoldType HoldType { get; set; } = TransactionHoldType.None;
        public string VaultId { get; set; } = string.Empty;
        public string CorridorHash { get; set; } = string.Empty;
        public string SsiReference { get; set; } = string.Empty;

        // Raw message data
        public string Mt103Message { get; set; } = string.Empty;
        public string Mt202Message { get; set; } = string.Empty;
        public string Mt910Message { get; set; } = string.Empty;
        public string Pacs008Message { get; set; } = string.Empty;
        public string WiseJson { get; set; } = string.Empty;
        public string VaultJson { get; set; } = string.Empty;
        public string KorePulseLog { get; set; } = string.Empty;

        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    #endregion
}
