// ISurvivabilityServices.cs
// Version 77777.7.7 - Survivable Financial Operating System
// Phase 1: Survivability Core - Service Interfaces
// No layer may assume the existence of any other layer
// Each layer must establish and preserve its own survivability guarantees

using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.SurvivabilityCore.Models;

namespace Common.Fabric.SurvivabilityCore.Interfaces;

public interface IFinancialSurvivabilityService
{
    Task<FinancialSurvivabilityState> AssessFinancialSurvivabilityAsync(CancellationToken ct = default);
    Task<decimal> ComputeAssetsVsLiabilitiesAsync(CancellationToken ct = default);
    Task<decimal> ComputeEncumberedVsFreeCapitalAsync(CancellationToken ct = default);
    Task<LiquidityRunwayMetric> ComputeLiquidityRunwayAsync(LiquidityHorizon horizon, CancellationToken ct = default);
    Task<CounterpartyExposure> ComputeCounterpartyExposureAsync(string counterpartyId, CancellationToken ct = default);
    Task<StressSolvencyResult> RunStressSolvencyScenarioAsync(StressScenarioType scenario, CancellationToken ct = default);
    Task<bool> CanSurviveAsync(int days, CancellationToken ct = default);
}

public interface IOperationalSurvivabilityService
{
    Task<OperationalSurvivabilityState> AssessOperationalSurvivabilityAsync(CancellationToken ct = default);
    Task<EventSourcingStatus> GetEventSourcingStatusAsync(CancellationToken ct = default);
    Task<DeterministicReplayStatus> GetDeterministicReplayStatusAsync(CancellationToken ct = default);
    Task<ColdStartRecoveryStatus> GetColdStartRecoveryStatusAsync(CancellationToken ct = default);
    Task<bool> TestDeterministicReplayAsync(CancellationToken ct = default);
    Task<bool> TestColdStartRecoveryAsync(CancellationToken ct = default);
    Task<ComponentHealthStatus> GetComponentHealthAsync(string componentId, CancellationToken ct = default);
}

public interface ILegalSurvivabilityService
{
    Task<LegalSurvivabilityState> AssessLegalSurvivabilityAsync(CancellationToken ct = default);
    Task<SegregationStatus> GetSegregationStatusAsync(CancellationToken ct = default);
    Task<BankruptcyRemotenessStatus> GetBankruptcyRemotenessStatusAsync(CancellationToken ct = default);
    Task<InsolvencyAnalysis> ComputeInsolvencyAnalysisAsync(CancellationToken ct = default);
    Task<JurisdictionalOwnership> GetJurisdictionalOwnershipAsync(string jurisdiction, CancellationToken ct = default);
    Task<LegalStructure> GetLegalStructureAsync(string structureId, CancellationToken ct = default);
}

public interface IRegulatorySurvivabilityService
{
    Task<RegulatorySurvivabilityState> AssessRegulatorySurvivabilityAsync(CancellationToken ct = default);
    Task<CapitalRatios> ComputeCapitalRatiosAsync(CancellationToken ct = default);
    Task<LiquidityMetrics> ComputeLiquidityMetricsAsync(CancellationToken ct = default);
    Task<AuditTrailStatus> GetAuditTrailStatusAsync(CancellationToken ct = default);
    Task<ForensicReconstructionStatus> GetForensicReconstructionStatusAsync(CancellationToken ct = default);
    Task<bool> CanGenerateRegulatoryReportAsync(string reportType, CancellationToken ct = default);
}

public interface IEconomicSurvivabilityService
{
    Task<EconomicSurvivabilityState> AssessEconomicSurvivabilityAsync(CancellationToken ct = default);
    Task<BalanceProvabilityStatus> GetBalanceProvabilityStatusAsync(CancellationToken ct = default);
    Task<FundIntegrityStatus> GetFundIntegrityStatusAsync(CancellationToken ct = default);
    Task<WithdrawalSolvencyStatus> GetWithdrawalSolvencyStatusAsync(CancellationToken ct = default);
    Task<EconomicFinalityStatus> GetEconomicFinalityStatusAsync(CancellationToken ct = default);
    Task<ClientAssetPersistenceStatus> GetClientAssetPersistenceStatusAsync(CancellationToken ct = default);
    Task<bool> ValidateBalanceProvabilityAsync(string accountId, CancellationToken ct = default);
}

public interface ISurvivabilityCoreService
{
    Task<SurvivabilityCoreState> AssessFullSurvivabilityAsync(CancellationToken ct = default);
    Task<SurvivabilityAssessmentResult> RunSurvivabilityAssessmentAsync(SurvivabilityAssessmentRequest request, CancellationToken ct = default);
    Task<bool> CanSurviveConditionsWorseningAsync(int days, CancellationToken ct = default);
    Task<DegradationLevel> GetCurrentDegradationLevelAsync(CancellationToken ct = default);
    Task<bool> InitiateControlledWindDownAsync(string reason, CancellationToken ct = default);
}
