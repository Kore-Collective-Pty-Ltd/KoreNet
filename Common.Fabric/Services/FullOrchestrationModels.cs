using System;
using System.Collections.Generic;

namespace Common.Fabric.Services
{
    /// <summary>
    /// Full Orchestration Request - Complete workflow with Quantum Global Audit
    /// Triple-Flow: KoreQuantum (valuation) + KoreGlobal (routing) + KoreAudit (compliance)
    /// </summary>
    public class FullOrchestrationRequest
    {
        public string RequestedBy { get; set; } = string.Empty;
        public string OrchestrationMode { get; set; } = "FULL_ORCHESTRATION";
        
        // Phase 1: Ledger Sync Options
        public bool EnableLedgerSync { get; set; } = true;
        public bool IncludeKoreLedger { get; set; } = true;
        public bool IncludeCoreLedger { get; set; } = true;
        public bool IncludeULL { get; set; } = true;
        public bool IncludeUAL { get; set; } = true;
        public bool IncludeUBL { get; set; } = true;
        public bool IncludeKoreChain { get; set; } = true;
        public bool SyncVaults { get; set; } = true;
        
        // Phase 2: Triple-Flow Orchestration (Quantum Global Audit)
        public bool EnableTripleFlow { get; set; } = true;
        public QuantumFlowOptions QuantumOptions { get; set; } = new();
        public GlobalFlowOptions GlobalOptions { get; set; } = new();
        public AuditFlowOptions AuditOptions { get; set; } = new();
        
        // Phase 3: OmniVision GodMode
        public bool EnableOmniVisionGodMode { get; set; } = true;
        public TimeSpan GodModeDuration { get; set; } = TimeSpan.FromHours(48);
        public bool EnableExtendedGodMode12M { get; set; } = true;
        public bool EnableUniversalVisibility { get; set; } = true;
        public bool EnableOmniversalSync { get; set; } = true;
        
        // Phase 4: Sovereignty and GBCC
        public bool EnableSovereigntyAssertion { get; set; } = true;
        public bool EnableGBCCLaunch { get; set; } = true;
        public bool HandOverReigns { get; set; } = true;
        public string? HandoverTarget { get; set; } = "KoreSocietySovereignDAOCooperative";
        public List<string> AdditionalHandoverTargets { get; set; } = new() { "GeneralBenjii", "Luke" };
        
        // Phase 5: GFO Tail Operations
        public bool EnableGFOTailOperations { get; set; } = true;
        public bool ForcedIndexReset { get; set; } = true;
        public bool ForcedNodeRecalibrate { get; set; } = true;
        public bool ForcedFinalize { get; set; } = true;
        
        // Phase 6: Broadcast and Finalization
        public bool BroadcastAfterCompletion { get; set; } = true;
        public bool GenerateComprehensivePDF { get; set; } = true;
        public bool AnchorToBlockchain { get; set; } = true;
        
        // Four-Signatory Notarization
        public bool EnableFourSignatoryNotarization { get; set; } = true;
        public List<string> Signatories { get; set; } = new()
        {
            "BW Maiden Governor",
            "Kore Society Sovereign DAO Cooperative",
            "General Benjii",
            "Notary Public"
        };
        
        public Dictionary<string, object> AdditionalOptions { get; set; } = new();
    }

    /// <summary>
    /// Quantum Flow Options - KoreQuantum valuation and liquidity calculations
    /// </summary>
    public class QuantumFlowOptions
    {
        public bool Enabled { get; set; } = true;
        public string ValuationMode { get; set; } = "FULL_VALUATION";
        public bool EnableLiquidityCalculation { get; set; } = true;
        public bool EnableAssetValuation { get; set; } = true;
        public bool EnableRiskAssessment { get; set; } = true;
        public bool EnableQuantumSignatures { get; set; } = true;
        public List<string> SupportedCurrencies { get; set; } = new()
        {
            "EUR", "USD", "ZAR", "USDT", "USDC", "BTC", "ETH", "BNB", "SOL"
        };
        public Dictionary<string, object> AdditionalOptions { get; set; } = new();
    }

    /// <summary>
    /// Global Flow Options - KoreGlobal routing and bridge selection
    /// </summary>
    public class GlobalFlowOptions
    {
        public bool Enabled { get; set; } = true;
        public string RoutingMode { get; set; } = "OPTIMAL_ROUTING";
        public bool EnableBridgeSelection { get; set; } = true;
        public bool EnableCrossChainRouting { get; set; } = true;
        public bool EnableGlobalVisibility { get; set; } = true;
        public bool EnableMasterVaultSync { get; set; } = true;
        public List<string> BroadcastTargets { get; set; } = new()
        {
            "ULL-GLOBAL-NETWORK",
            "VALIDATOR-NETWORK",
            "COMPLIANCE-MONITORING",
            "REGULATORY-AUTHORITIES",
            "BANKING-PARTNERS",
            "CBDC-INTEGRATIONS",
            "KoreNetwork",
            "KorePulse",
            "KoreGuard",
            "KoreRouter",
            "KoreSettlement",
            "BALKC",
            "MasterVault"
        };
        public Dictionary<string, object> AdditionalOptions { get; set; } = new();
    }

    /// <summary>
    /// Audit Flow Options - KoreAudit compliance verification and stamp
    /// </summary>
    public class AuditFlowOptions
    {
        public bool Enabled { get; set; } = true;
        public string AuditMode { get; set; } = "COMPREHENSIVE_AUDIT";
        public bool EnableComplianceVerification { get; set; } = true;
        public bool EnableApprovalStamp { get; set; } = true;
        public bool EnableZkProofs { get; set; } = true;
        public bool EnableQuantumResistantSignatures { get; set; } = true;
        public bool EnableAMLScreening { get; set; } = true;
        public bool EnableOFACScreening { get; set; } = true;
        public bool EnableKYCVerification { get; set; } = true;
        public bool EnableBaselIIICompliance { get; set; } = true;
        public bool EnableFATFCompliance { get; set; } = true;
        public List<string> ComplianceFrameworks { get; set; } = new()
        {
            "Basel III", "FATF", "OFAC", "KYC/AML", "SARB", "FIC", "ISO20022"
        };
        public Dictionary<string, object> AdditionalOptions { get; set; } = new();
    }

    /// <summary>
    /// Full Orchestration Result - Complete workflow results
    /// </summary>
    public class FullOrchestrationResult
    {
        public string OrchestrationId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string Status { get; set; } = string.Empty;
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan Duration { get; set; }
        
        // Phase Results
        public LedgerSyncPhaseResult? LedgerSyncPhase { get; set; }
        public TripleFlowPhaseResult? TripleFlowPhase { get; set; }
        public OmniVisionPhaseResult? OmniVisionPhase { get; set; }
        public SovereigntyPhaseResult? SovereigntyPhase { get; set; }
        public GFOTailPhaseResult? GFOTailPhase { get; set; }
        public FinalizationPhaseResult? FinalizationPhase { get; set; }
        
        // Summary
        public OrchestrationSummary Summary { get; set; } = new();
        
        // Signatures and Notarization
        public FourSignatoryNotarizationResult? NotarizationResult { get; set; }
        
        // Blockchain Anchor
        public BlockchainAnchorResult? BlockchainAnchor { get; set; }
        
        // Errors
        public List<string> Errors { get; set; } = new();
        public List<string> Warnings { get; set; } = new();
    }

    /// <summary>
    /// Ledger Sync Phase Result
    /// </summary>
    public class LedgerSyncPhaseResult
    {
        public bool Success { get; set; }
        public string SyncId { get; set; } = string.Empty;
        public int TotalLedgersSynced { get; set; }
        public long TotalEntriesSynced { get; set; }
        public DateTime CompletedAt { get; set; }
        public List<LedgerSyncStepResult> SyncSteps { get; set; } = new();
        public VaultSyncResult? VaultSyncResult { get; set; }
    }

    /// <summary>
    /// Triple-Flow Phase Result - Quantum + Global + Audit
    /// </summary>
    public class TripleFlowPhaseResult
    {
        public bool Success { get; set; }
        public string TripleFlowId { get; set; } = string.Empty;
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan Duration { get; set; }
        
        // Individual Flow Results
        public QuantumFlowResult? QuantumFlow { get; set; }
        public GlobalFlowResult? GlobalFlow { get; set; }
        public AuditFlowResult? AuditFlow { get; set; }
        
        // Aggregated Results
        public bool AllFlowsSuccessful { get; set; }
        public string AggregatedStatus { get; set; } = string.Empty;
        public bool AutoRecoilTriggered { get; set; }
    }

    /// <summary>
    /// Quantum Flow Result - KoreQuantum valuation results
    /// </summary>
    public class QuantumFlowResult
    {
        public bool Success { get; set; }
        public string FlowId { get; set; } = string.Empty;
        public string ValuationMode { get; set; } = string.Empty;
        public DateTime CompletedAt { get; set; }
        
        // Valuation Results
        public decimal TotalValuation { get; set; }
        public string ValuationCurrency { get; set; } = "USD";
        public Dictionary<string, decimal> AssetValuations { get; set; } = new();
        public decimal LiquidityScore { get; set; }
        public decimal RiskScore { get; set; }
        
        // Quantum Signatures
        public string QuantumSignature { get; set; } = string.Empty;
        public string QuantumAlgorithm { get; set; } = "Crystals-Dilithium";
        
        public List<string> Errors { get; set; } = new();
    }

    /// <summary>
    /// Global Flow Result - KoreGlobal routing results
    /// </summary>
    public class GlobalFlowResult
    {
        public bool Success { get; set; }
        public string FlowId { get; set; } = string.Empty;
        public string RoutingMode { get; set; } = string.Empty;
        public DateTime CompletedAt { get; set; }
        
        // Routing Results
        public string SelectedRoute { get; set; } = string.Empty;
        public string SelectedBridge { get; set; } = string.Empty;
        public List<string> RoutingPath { get; set; } = new();
        public decimal RoutingCost { get; set; }
        public TimeSpan EstimatedSettlementTime { get; set; }
        
        // Broadcast Results
        public int SuccessfulBroadcasts { get; set; }
        public int FailedBroadcasts { get; set; }
        public List<BroadcastTargetResult> BroadcastResults { get; set; } = new();
        
        // Master Vault Sync
        public bool MasterVaultSynced { get; set; }
        public string MasterVaultId { get; set; } = string.Empty;
        
        public List<string> Errors { get; set; } = new();
    }

    /// <summary>
    /// Audit Flow Result - KoreAudit compliance results
    /// </summary>
    public class AuditFlowResult
    {
        public bool Success { get; set; }
        public string FlowId { get; set; } = string.Empty;
        public string AuditMode { get; set; } = string.Empty;
        public DateTime CompletedAt { get; set; }
        
        // Compliance Results
        public bool ComplianceVerified { get; set; }
        public string ApprovalStamp { get; set; } = string.Empty;
        public DateTime ApprovalTimestamp { get; set; }
        
        // Screening Results
        public bool AMLCleared { get; set; }
        public bool OFACCleared { get; set; }
        public bool KYCVerified { get; set; }
        public bool BaselIIICompliant { get; set; }
        public bool FATFCompliant { get; set; }
        
        // ZK Proofs
        public string ZkProofHash { get; set; } = string.Empty;
        public string ZkProofAlgorithm { get; set; } = "Groth16";
        
        // Quantum-Resistant Signatures
        public string QuantumResistantSignature { get; set; } = string.Empty;
        public string SignatureAlgorithm { get; set; } = "SPHINCS+";
        
        // Compliance Frameworks
        public List<ComplianceFrameworkResult> FrameworkResults { get; set; } = new();
        
        public List<string> Errors { get; set; } = new();
    }

    /// <summary>
    /// Compliance Framework Result
    /// </summary>
    public class ComplianceFrameworkResult
    {
        public string Framework { get; set; } = string.Empty;
        public bool Compliant { get; set; }
        public string Status { get; set; } = string.Empty;
        public DateTime VerifiedAt { get; set; }
        public string CertificateHash { get; set; } = string.Empty;
    }

    /// <summary>
    /// OmniVision Phase Result
    /// </summary>
    public class OmniVisionPhaseResult
    {
        public bool Success { get; set; }
        public string ActivationId48H { get; set; } = string.Empty;
        public string ActivationId12M { get; set; } = string.Empty;
        public DateTime ExpiresAt48H { get; set; }
        public DateTime ExpiresAt12M { get; set; }
        public List<string> ActiveFeatures { get; set; } = new();
        public string LickSignature { get; set; } = string.Empty;
    }

    /// <summary>
    /// Sovereignty Phase Result
    /// </summary>
    public class SovereigntyPhaseResult
    {
        public bool Success { get; set; }
        public string AssertionId { get; set; } = string.Empty;
        public string GBCCLaunchId { get; set; } = string.Empty;
        public string GBCCStatus { get; set; } = string.Empty;
        public List<string> ActiveAssertions { get; set; } = new();
        public List<string> ActiveSystems { get; set; } = new();
        public HandoverResult? HandoverResult { get; set; }
    }

    /// <summary>
    /// GFO Tail Phase Result - Global Force Operations tail operations
    /// </summary>
    public class GFOTailPhaseResult
    {
        public bool Success { get; set; }
        public string GFOId { get; set; } = string.Empty;
        public DateTime CompletedAt { get; set; }
        
        // Tail Operations (ops 14, 15, 16)
        public GFOOperationResult? ForcedIndexReset { get; set; }
        public GFOOperationResult? ForcedNodeRecalibrate { get; set; }
        public GFOOperationResult? ForcedFinalize { get; set; }
        
        // Status
        public bool CLSLFinalized { get; set; }
        public bool LCRCommitted { get; set; }
        public bool SHADETagsCleared { get; set; }
        public string FinalStatus { get; set; } = string.Empty;
    }

    /// <summary>
    /// GFO Operation Result
    /// </summary>
    public class GFOOperationResult
    {
        public int OperationNumber { get; set; }
        public string OperationName { get; set; } = string.Empty;
        public bool Success { get; set; }
        public DateTime ExecutedAt { get; set; }
        public string ResultHash { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public string Signature { get; set; } = string.Empty;
        public string Timestamp { get; set; } = string.Empty;
        public DateTime CompletedAt { get; set; }
    }

    /// <summary>
    /// Finalization Phase Result
    /// </summary>
    public class FinalizationPhaseResult
    {
        public bool Success { get; set; }
        public string FinalizationId { get; set; } = string.Empty;
        public DateTime CompletedAt { get; set; }
        
        // Broadcast
        public BroadcastResult? FinalBroadcast { get; set; }
        
        // PDF Generation
        public bool PDFGenerated { get; set; }
        public string PDFPath { get; set; } = string.Empty;
        public string PDFHash { get; set; } = string.Empty;
        
        // Blockchain Anchor
        public bool BlockchainAnchored { get; set; }
        public string BlockchainTxHash { get; set; } = string.Empty;
        public long BlockNumber { get; set; }
        public string Chain { get; set; } = string.Empty;
    }

    /// <summary>
    /// Orchestration Summary
    /// </summary>
    public class OrchestrationSummary
    {
        public int TotalPhases { get; set; }
        public int SuccessfulPhases { get; set; }
        public int FailedPhases { get; set; }
        public int TotalLedgersSynced { get; set; }
        public long TotalEntriesSynced { get; set; }
        public int ActiveFeatures { get; set; }
        public int ActiveAssertions { get; set; }
        public int ActiveSystems { get; set; }
        public int SuccessfulBroadcasts { get; set; }
        public decimal TotalValuation { get; set; }
        public string ValuationCurrency { get; set; } = "USD";
        public bool AllComplianceFrameworksPassed { get; set; }
        public bool GFOTailOperationsComplete { get; set; }
        public bool BlockchainAnchored { get; set; }
        public bool NotarizationComplete { get; set; }
    }

    /// <summary>
    /// Four-Signatory Notarization Result
    /// </summary>
    public class FourSignatoryNotarizationResult
    {
        public bool Success { get; set; }
        public string NotarizationId { get; set; } = string.Empty;
        public DateTime NotarizedAt { get; set; }
        public List<SignatoryResult> Signatories { get; set; } = new();
        public string NotarizationHash { get; set; } = string.Empty;
        public string CertificateNumber { get; set; } = string.Empty;
    }

    /// <summary>
    /// Signatory Result
    /// </summary>
    public class SignatoryResult
    {
        public string SignatoryName { get; set; } = string.Empty;
        public string SignatoryRole { get; set; } = string.Empty;
        public bool Signed { get; set; }
        public DateTime SignedAt { get; set; }
        public string SignatureHash { get; set; } = string.Empty;
    }
}
