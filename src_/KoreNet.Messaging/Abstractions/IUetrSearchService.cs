using KoreNet.Messaging.Models;

namespace KoreNet.Messaging.Abstractions;

/// <summary>
/// Base UETR search interface — all module-specific UETR search services extend this contract
/// </summary>
public interface IUetrSearchService
{
    Task<UetrSearchResult> SearchByUetrAsync(string uetr, CancellationToken cancellationToken = default);
    Task<UetrSearchResult> SearchByKoreIdAsync(string koreId, CancellationToken cancellationToken = default);
    Task<IEnumerable<UetrSearchResult>> BatchSearchByUetrAsync(IEnumerable<string> uetrs, CancellationToken cancellationToken = default);
    Task<UetrSyncStatus> GetUetrSyncStatusAsync(CancellationToken cancellationToken = default);
    Task<UvSyncStatus> GetUvSyncStatusAsync(CancellationToken cancellationToken = default);
    Task<RailSyncStatus> GetRailSyncStatusAsync(CancellationToken cancellationToken = default);
    Task<LedgerSyncStatus> GetLedgerSyncStatusAsync(CancellationToken cancellationToken = default);
    Task<TopologySyncValidation> ValidateTopologySyncAsync(CancellationToken cancellationToken = default);
}

public interface IKorePulseUetrSearchService : IUetrSearchService { }
public interface IKoreValuesUetrSearchService : IUetrSearchService { }
public interface IKoreIDUetrSearchService : IUetrSearchService { }
public interface IKoreNowUetrSearchService : IUetrSearchService { }
public interface IKoreRouterUetrSearchService : IUetrSearchService { }
public interface IKoreOrchestratorUetrSearchService : IUetrSearchService { }
public interface IKorePayUetrSearchService : IUetrSearchService { }
public interface IKoreVaultUetrSearchService : IUetrSearchService { }
public interface IKoreLedgerUetrSearchService : IUetrSearchService { }
public interface IKoreSettlementUetrSearchService : IUetrSearchService { }
public interface IKoreTunnelUetrSearchService : IUetrSearchService { }
public interface IEscrowUetrSearchService : IUetrSearchService { }
public interface IKORSUetrSearchService : IUetrSearchService { }
public interface IULLUetrSearchService : IUetrSearchService { }
public interface ITreasuryUetrSearchService : IUetrSearchService { }
public interface IStablecoinUetrSearchService : IUetrSearchService { }
public interface IRailSyncUetrSearchService : IUetrSearchService { }
public interface IPaymentFinalityUetrSearchService : IUetrSearchService { }
