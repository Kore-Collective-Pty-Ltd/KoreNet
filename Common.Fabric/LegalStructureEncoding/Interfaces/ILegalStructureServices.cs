// ILegalStructureServices.cs
// Version 77777.7.7 - Survivable Financial Operating System
// Phase 5: Legal Structure Encoding Interfaces
// Legal ownership graph, Insolvency waterfalls, Netting rules, Trust boundaries

using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.LegalStructureEncoding.Models;

namespace Common.Fabric.LegalStructureEncoding.Interfaces;

public interface ILegalOwnershipService
{
    Task<LegalOwnershipGraph> GetOwnershipGraphAsync(CancellationToken ct = default);
    Task<LegalEntity> GetEntityAsync(string entityId, CancellationToken ct = default);
    Task<List<OwnershipLink>> GetOwnershipChainAsync(string entityId, CancellationToken ct = default);
    Task<string> GetUltimateParentAsync(string entityId, CancellationToken ct = default);
    Task<List<LegalEntity>> GetSubsidiariesAsync(string parentId, CancellationToken ct = default);
}

public interface IInsolvencyWaterfallService
{
    Task<InsolvencyWaterfall> ComputeWaterfallAsync(string entityId, CancellationToken ct = default);
    Task<decimal> GetClientAssetRecoveryRateAsync(string entityId, CancellationToken ct = default);
    Task<List<ProtectedAsset>> GetProtectedAssetsAsync(string entityId, CancellationToken ct = default);
    Task<List<ClaimantClass>> GetClaimantClassesAsync(string entityId, CancellationToken ct = default);
    Task<string> WhatSurvivesLiquidationAsync(string entityId, CancellationToken ct = default);
}

public interface INettingService
{
    Task<NettingFramework> GetNettingFrameworkAsync(CancellationToken ct = default);
    Task<NettingAgreement> GetAgreementAsync(string agreementId, CancellationToken ct = default);
    Task<decimal> ComputeNetExposureAsync(string counterpartyId, CancellationToken ct = default);
    Task<decimal> GetNettingBenefitAsync(string agreementId, CancellationToken ct = default);
    Task<bool> IsNettingEnforceableAsync(string agreementId, JurisdictionCode jurisdiction, CancellationToken ct = default);
}

public interface ITrustBoundaryService
{
    Task<List<TrustBoundary>> GetTrustBoundariesAsync(CancellationToken ct = default);
    Task<TrustBoundary> GetBoundaryAsync(string boundaryId, CancellationToken ct = default);
    Task<bool> IsAssetWithinBoundaryAsync(string assetId, string boundaryId, CancellationToken ct = default);
    Task<bool> IsBoundaryIntactAsync(string boundaryId, CancellationToken ct = default);
    Task<List<TrustBoundaryRule>> GetBoundaryRulesAsync(string boundaryId, CancellationToken ct = default);
}

public interface ILegalStructureEncodingService
{
    Task<LegalStructureState> AssessLegalStructureAsync(CancellationToken ct = default);
    Task<bool> AreAllAssetsProperlySegregatedAsync(CancellationToken ct = default);
    Task<bool> AreAllTrustBoundariesIntactAsync(CancellationToken ct = default);
    Task<bool> AreAllNettingAgreementsEnforceableAsync(CancellationToken ct = default);
    Task<List<LegalStructureAlert>> GetActiveAlertsAsync(CancellationToken ct = default);
}
