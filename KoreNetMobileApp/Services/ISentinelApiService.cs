using KoreNetMobileApp.Models;
using KoreNetMobileApp.Services.Api;

namespace KoreNetMobileApp.Services;

/// <summary>
/// Read-only surface for the Sentinel / tenant-portal host
/// (sentinelapi.korenet.cloud — "KoreNet Tenant Portal" 7.7.12, verified
/// healthy 2026-10-03).
///
/// Probe truth:
/// - /health and /api/health return Healthy (Azure SQL + redis healthy).
/// - /api/sentinel/events exists but returned 500 anonymous — auth- or
///   parameter-dependent; treat as unverified.
/// - The /api/portal/* and /api/v1/tenants/portal/* feeds are in the deployed
///   OpenAPI spec but returned 404 anonymous — wired per spec, unverified.
/// - The /api/krpt/* trigger surface is NOT hosted here (404) — the mobile
///   app must not attempt KRPT triggers against this host.
/// </summary>
public interface ISentinelApiService
{
    /// <summary>Service health — verified 200 with full dependency detail.</summary>
    Task<ApiResult<System.Text.Json.JsonElement>> GetHealthAsync(CancellationToken cancellationToken = default);

    /// <summary>Sentinel event stream — exists; 500 anonymous in probe (unverified under auth).</summary>
    Task<ApiResult<List<SentinelEvent>>> GetSentinelEventsAsync(int count = 50,
        CancellationToken cancellationToken = default);

    // Tenant-portal feeds (in OpenAPI spec; 404 anonymous — unverified until authenticated)
    Task<ApiResult<List<PortalNotification>>> GetPortalNotificationsAsync(
        CancellationToken cancellationToken = default);
    Task<ApiResult<List<PortalFeedItem>>> GetPaymentsFeedAsync(CancellationToken cancellationToken = default);
    Task<ApiResult<List<PortalFeedItem>>> GetSettlementsFeedAsync(CancellationToken cancellationToken = default);
    Task<ApiResult<List<PortalFeedItem>>> GetDealsFeedAsync(CancellationToken cancellationToken = default);
    Task<ApiResult<List<PortalFeedItem>>> GetProofOfReservesFeedAsync(CancellationToken cancellationToken = default);
    Task<ApiResult<byte[]>> GetProofOfReservesPdfAsync(CancellationToken cancellationToken = default);
}
