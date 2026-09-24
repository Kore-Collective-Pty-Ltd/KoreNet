using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using OmniView.Module.Controllers;
using OmniView.Module.Models;

namespace OmniView.Module.Interfaces
{
    /// <summary>
    /// OmniVision GodMode 48 Service Interface - Omega Celestial Sovereign Quantum Edition
    /// Provides comprehensive 48-hour visibility windows with mega ultra prime infinity+++ capabilities.
    /// Includes deep trace analysis (hummingbird levels 1-6, sniff sniff levels 1-6),
    /// automated PDF generation, quantum signatures, and celestial layer integration.
    /// Version 7.7.7 - GLOBALLY ACTIVATED
    /// </summary>
    public interface IOmniVisionGodMode48Service
    {
        /// <summary>
        /// Execute comprehensive 48-hour GodMode visibility sweep across all systems.
        /// </summary>
        Task<GodMode48Report> ExecuteGodMode48SweepAsync(GodMode48Request request, CancellationToken ct = default);

        /// <summary>
        /// Get real-time GodMode 48 dashboard with all visibility metrics.
        /// </summary>
        Task<GodMode48Dashboard> GetGodMode48DashboardAsync(CancellationToken ct = default);

        /// <summary>
        /// Execute deep trace analysis with hummingbird levels 1-6.
        /// </summary>
        Task<HummingbirdTraceResult> ExecuteHummingbirdTraceAsync(string transactionId, int level, CancellationToken ct = default);

        /// <summary>
        /// Execute sniff sniff trace analysis with levels 1-6.
        /// </summary>
        Task<SniffSniffTraceResult> ExecuteSniffSniffTraceAsync(string transactionId, int level, CancellationToken ct = default);

        /// <summary>
        /// Execute deep downstream trace with maximum detail.
        /// </summary>
        Task<DeepDownstreamTraceResult> ExecuteDeepDownstreamTraceAsync(string transactionId, CancellationToken ct = default);

        /// <summary>
        /// Generate comprehensive document pack for a transaction.
        /// </summary>
        Task<GodMode48DocumentPack> GenerateDocumentPackAsync(string transactionId, CancellationToken ct = default);

        /// <summary>
        /// Get 48-hour transaction visibility timeline.
        /// </summary>
        Task<GodMode48Timeline> Get48HourTimelineAsync(string vaultId, CancellationToken ct = default);

        /// <summary>
        /// Execute quantum signature verification.
        /// </summary>
        Task<QuantumSignatureResult> VerifyQuantumSignatureAsync(string entityId, string entityType, CancellationToken ct = default);

        /// <summary>
        /// Get celestial layer status and integration.
        /// </summary>
        Task<CelestialLayerStatus> GetCelestialLayerStatusAsync(CancellationToken ct = default);

        /// <summary>
        /// Execute sovereign-level visibility override.
        /// </summary>
        Task<SovereignOverrideResult> ExecuteSovereignOverrideAsync(SovereignOverrideRequest request, CancellationToken ct = default);

        /// <summary>
        /// Get APO (Available, Pending, Outstanding) visibility for 48-hour window.
        /// </summary>
        Task<GodMode48ApoVisibility> GetApoVisibility48Async(string vaultId, CancellationToken ct = default);

        /// <summary>
        /// Execute full release workflow with comprehensive documentation.
        /// </summary>
        Task<ReleaseWorkflowResult> ExecuteReleaseWorkflowAsync(ReleaseWorkflowRequest request, CancellationToken ct = default);

        /// <summary>
        /// Generate KIP Report Pack as PDF with all required sections.
        /// </summary>
        Task<KipReportPackResult> GenerateKipReportPackAsync(string transactionId, CancellationToken ct = default);

        /// <summary>
        /// Get LICK authentication status for GodMode 48 operations.
        /// </summary>
        Task<GodMode48LickStatus> GetLickStatusAsync(CancellationToken ct = default);

        /// <summary>
        /// Execute ULL broadcast to all systems.
        /// </summary>
        Task<UllBroadcastResult> ExecuteUllBroadcastAsync(string transactionId, CancellationToken ct = default);

        /// <summary>
        /// Get comprehensive bank visibility with beneficiary details.
        /// </summary>
        Task<GodMode48BankVisibility> GetBankVisibilityAsync(string bankCode, CancellationToken ct = default);

        /// <summary>
        /// Execute ledger merge with omnivision LICK authentication.
        /// </summary>
        Task<LedgerMergeResult> ExecuteLedgerMergeAsync(LedgerMergeRequest request, CancellationToken ct = default);

        /// <summary>
        /// Get all transactions within 48-hour window with full visibility.
        /// </summary>
        Task<List<GodMode48Transaction>> GetTransactions48HourAsync(GodMode48TransactionQuery query, CancellationToken ct = default);

        /// <summary>
        /// Execute global force release with omega ultra capabilities.
        /// </summary>
        Task<GlobalForceReleaseResult> ExecuteGlobalForceReleaseAsync(GlobalForceReleaseRequest request, CancellationToken ct = default);

        /// <summary>
        /// Execute comprehensive sovereign visibility enforcement using SovereignLICK and UV.
        /// Enforces visibility states (SPENDABLE, DEPENDABLE, AVAILABLE) and APO states (CREDITED, POSTED, SETTLED).
        /// When irrevocable is true, creates permanent, immutable record anchored to blockchain.
        /// </summary>
        Task<SovereignVisibilityEnforcementResult> ExecuteSovereignVisibilityEnforcementAsync(
            SovereignVisibilityEnforcementRequest request, 
            CancellationToken ct = default);

        Task<GlobalVaultSyncResult> GlobalSyncAllVaultsAsync(GlobalVaultSyncRequest request, CancellationToken ct = default);

        Task<GlobalMergeSyncResult> GlobalMergeAndSyncAsync(GlobalMergeSyncRequest request, CancellationToken ct = default);

        Task<GlobalCryptoBroadcastResult> GlobalCryptoBroadcastAsync(GlobalCryptoBroadcastRequest request, CancellationToken ct = default);

        Task<GlobalCardRepairResult> GlobalCardRepairAsync(GlobalCardRepairRequest request, CancellationToken ct = default);

        Task<GlobalKipResyncResult> GlobalKipResyncAsync(GlobalKipResyncRequest request, CancellationToken ct = default);

        Task<GlobalLiftBlanketResult> GlobalLiftBlanketAsync(GlobalLiftBlanketRequest request, CancellationToken ct = default);
    }
}
