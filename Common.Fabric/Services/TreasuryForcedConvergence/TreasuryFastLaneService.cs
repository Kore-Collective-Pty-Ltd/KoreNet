using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Messaging;
using Common.Fabric.Security;
using System.Security.Cryptography;

namespace Common.Fabric.Services.TreasuryForcedConvergence
{
    /// <summary>
    /// TREASURY-ONLY FAST LANES SERVICE
    /// Version: 7.7.7
    /// 
    /// Priority routes ONLY:
    /// - TARGET2
    /// - Fedwire
    /// - RTGS
    /// - Direct treasury counterparties
    /// 
    /// Hard bans:
    /// - Omnibus for urgent flows
    /// - Retail settlement layers when SLA < 24h
    /// - Automatic downgrade for slow counterparties
    /// </summary>
    public interface ITreasuryFastLaneService
    {
        Task<RouteSelectionResult> SelectOptimalRouteAsync(
            RouteSelectionRequest request,
            CancellationToken ct = default);

        Task<RouteValidationResult> ValidateRouteAsync(
            string routeId,
            CancellationToken ct = default);

        Task<List<TreasuryRoute>> GetAvailableRoutesAsync(
            string sourceCurrency,
            string targetCurrency,
            string? sourceRegion = null,
            string? targetRegion = null,
            CancellationToken ct = default);

        Task<TreasuryRoute> GetRouteByIdAsync(
            string routeId,
            CancellationToken ct = default);

        Task<RouteDowngradeResult> DowngradeCounterpartyAsync(
            string bankSwift,
            string reason,
            CancellationToken ct = default);

        Task<RouteUpgradeResult> UpgradeCounterpartyAsync(
            string bankSwift,
            string reason,
            CancellationToken ct = default);

        Task<List<BannedRoute>> GetBannedRoutesAsync(
            CancellationToken ct = default);

        Task<RouteBanResult> BanRouteAsync(
            string routeId,
            string reason,
            CancellationToken ct = default);

        Task<RouteUnbanResult> UnbanRouteAsync(
            string routeId,
            string reason,
            CancellationToken ct = default);

        Task<FastLaneStatusResult> GetFastLaneStatusAsync(
            CancellationToken ct = default);
    }

    /// <summary>
    /// Route types for treasury fast lanes
    /// </summary>
    public enum RouteType
    {
        TARGET2,
        FEDWIRE,
        RTGS,
        SWIFT_GPI,
        TREASURY_DIRECT,
        CORRESPONDENT,
        OMNIBUS,
        RETAIL
    }

    /// <summary>
    /// Route priority levels
    /// </summary>
    public enum RoutePriority
    {
        CRITICAL = 1,
        HIGH = 2,
        MEDIUM = 3,
        LOW = 4,
        BANNED = 99
    }

    public class TreasuryFastLaneService : ITreasuryFastLaneService
    {
        private readonly ILogger<TreasuryFastLaneService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IMessageBus _messageBus;
        private readonly ILickSigner _lickSigner;
        private readonly ISentinelExecutionAuthorityService _sentinelAuthority;

        private static readonly ConcurrentDictionary<string, TreasuryRoute> _routesById = new();
        private static readonly ConcurrentDictionary<string, BannedRoute> _bannedRoutes = new();
        private static readonly ConcurrentDictionary<string, CounterpartyStatus> _counterpartyStatuses = new();

        private const string LICK_VARIANT = "sovereign";

        private static readonly List<TreasuryRoute> _predefinedRoutes = new()
        {
            // TARGET2 Routes (EU)
            new TreasuryRoute
            {
                Id = "TARGET2_ECB_MAIN",
                Name = "TARGET2 ECB Main Corridor",
                RouteType = RouteType.TARGET2,
                Priority = RoutePriority.CRITICAL,
                SourceRegion = "EUROPE",
                TargetRegion = "EUROPE",
                SupportedCurrencies = new[] { "EUR" },
                SettlementSystem = "TARGET2",
                AverageSettlementMinutes = 5,
                MaxSlaHours = 2,
                IsActive = true,
                IsFastLane = true,
                RequiresTreasuryApproval = false,
                IntermediaryBanks = new[] { "ECBFDEFFXXX" }
            },
            new TreasuryRoute
            {
                Id = "TARGET2_DEUTSCHE_ABN",
                Name = "TARGET2 Deutsche-ABN Corridor",
                RouteType = RouteType.TARGET2,
                Priority = RoutePriority.HIGH,
                SourceRegion = "EUROPE",
                TargetRegion = "EUROPE",
                SupportedCurrencies = new[] { "EUR" },
                SettlementSystem = "TARGET2",
                AverageSettlementMinutes = 10,
                MaxSlaHours = 4,
                IsActive = true,
                IsFastLane = true,
                RequiresTreasuryApproval = false,
                IntermediaryBanks = new[] { "DEUTDEFFXXX", "ABNANL2AXXX" }
            },
            // Fedwire Routes (US)
            new TreasuryRoute
            {
                Id = "FEDWIRE_JPM_CITI",
                Name = "Fedwire JPM-Citi Direct",
                RouteType = RouteType.FEDWIRE,
                Priority = RoutePriority.CRITICAL,
                SourceRegion = "AMERICAS",
                TargetRegion = "AMERICAS",
                SupportedCurrencies = new[] { "USD" },
                SettlementSystem = "FEDWIRE",
                AverageSettlementMinutes = 3,
                MaxSlaHours = 1,
                IsActive = true,
                IsFastLane = true,
                RequiresTreasuryApproval = false,
                IntermediaryBanks = new[] { "CHABORNJXXX", "CITIUS33XXX" }
            },
            new TreasuryRoute
            {
                Id = "FEDWIRE_CITI_BNY",
                Name = "Fedwire Citi-BNY Direct",
                RouteType = RouteType.FEDWIRE,
                Priority = RoutePriority.HIGH,
                SourceRegion = "AMERICAS",
                TargetRegion = "AMERICAS",
                SupportedCurrencies = new[] { "USD" },
                SettlementSystem = "FEDWIRE",
                AverageSettlementMinutes = 5,
                MaxSlaHours = 2,
                IsActive = true,
                IsFastLane = true,
                RequiresTreasuryApproval = false,
                IntermediaryBanks = new[] { "CITIUS33XXX", "IRVTUS3NXXX" }
            },
            // RTGS Routes (ZA)
            new TreasuryRoute
            {
                Id = "RTGS_SARB_MAIN",
                Name = "SARB RTGS Main",
                RouteType = RouteType.RTGS,
                Priority = RoutePriority.CRITICAL,
                SourceRegion = "AFRICA",
                TargetRegion = "AFRICA",
                SupportedCurrencies = new[] { "ZAR" },
                SettlementSystem = "SAMOS",
                AverageSettlementMinutes = 10,
                MaxSlaHours = 2,
                IsActive = true,
                IsFastLane = true,
                RequiresTreasuryApproval = false,
                IntermediaryBanks = new[] { "ABORNJXXX" }
            },
            new TreasuryRoute
            {
                Id = "RTGS_FNB_ABSA",
                Name = "RTGS FNB-ABSA Direct",
                RouteType = RouteType.RTGS,
                Priority = RoutePriority.HIGH,
                SourceRegion = "AFRICA",
                TargetRegion = "AFRICA",
                SupportedCurrencies = new[] { "ZAR" },
                SettlementSystem = "SAMOS",
                AverageSettlementMinutes = 15,
                MaxSlaHours = 4,
                IsActive = true,
                IsFastLane = true,
                RequiresTreasuryApproval = false,
                IntermediaryBanks = new[] { "FIABORNJXXX", "ABSABORNJXXX" }
            },
            new TreasuryRoute
            {
                Id = "RTGS_CAPITEC_STANDARD",
                Name = "RTGS Capitec-Standard",
                RouteType = RouteType.RTGS,
                Priority = RoutePriority.MEDIUM,
                SourceRegion = "AFRICA",
                TargetRegion = "AFRICA",
                SupportedCurrencies = new[] { "ZAR" },
                SettlementSystem = "SAMOS",
                AverageSettlementMinutes = 20,
                MaxSlaHours = 6,
                IsActive = true,
                IsFastLane = false,
                RequiresTreasuryApproval = true,
                IntermediaryBanks = new[] { "CABORNJXXX", "SBZAZAJJXXX" }
            },
            // Treasury Direct Routes
            new TreasuryRoute
            {
                Id = "TREASURY_DIRECT_JPM_DEUTSCHE",
                Name = "Treasury Direct JPM-Deutsche",
                RouteType = RouteType.TREASURY_DIRECT,
                Priority = RoutePriority.CRITICAL,
                SourceRegion = "AMERICAS",
                TargetRegion = "EUROPE",
                SupportedCurrencies = new[] { "USD", "EUR" },
                SettlementSystem = "TREASURY_BILATERAL",
                AverageSettlementMinutes = 30,
                MaxSlaHours = 4,
                IsActive = true,
                IsFastLane = true,
                RequiresTreasuryApproval = false,
                IntermediaryBanks = new[] { "CHABORNJXXX", "DEUTDEFFXXX" }
            },
            new TreasuryRoute
            {
                Id = "TREASURY_DIRECT_CITI_ABN",
                Name = "Treasury Direct Citi-ABN",
                RouteType = RouteType.TREASURY_DIRECT,
                Priority = RoutePriority.HIGH,
                SourceRegion = "AMERICAS",
                TargetRegion = "EUROPE",
                SupportedCurrencies = new[] { "USD", "EUR" },
                SettlementSystem = "TREASURY_BILATERAL",
                AverageSettlementMinutes = 45,
                MaxSlaHours = 6,
                IsActive = true,
                IsFastLane = true,
                RequiresTreasuryApproval = false,
                IntermediaryBanks = new[] { "CITIUS33XXX", "ABNANL2AXXX" }
            },
            // SWIFT GPI Routes
            new TreasuryRoute
            {
                Id = "SWIFT_GPI_GLOBAL",
                Name = "SWIFT GPI Global",
                RouteType = RouteType.SWIFT_GPI,
                Priority = RoutePriority.MEDIUM,
                SourceRegion = "GLOBAL",
                TargetRegion = "GLOBAL",
                SupportedCurrencies = new[] { "USD", "EUR", "GBP", "ZAR", "CHF", "JPY" },
                SettlementSystem = "SWIFT_GPI",
                AverageSettlementMinutes = 60,
                MaxSlaHours = 24,
                IsActive = true,
                IsFastLane = false,
                RequiresTreasuryApproval = true,
                IntermediaryBanks = Array.Empty<string>()
            },
            // Correspondent Routes (Lower Priority)
            new TreasuryRoute
            {
                Id = "CORRESPONDENT_STANDARD",
                Name = "Standard Correspondent Banking",
                RouteType = RouteType.CORRESPONDENT,
                Priority = RoutePriority.LOW,
                SourceRegion = "GLOBAL",
                TargetRegion = "GLOBAL",
                SupportedCurrencies = new[] { "USD", "EUR", "GBP", "ZAR" },
                SettlementSystem = "CORRESPONDENT",
                AverageSettlementMinutes = 120,
                MaxSlaHours = 48,
                IsActive = true,
                IsFastLane = false,
                RequiresTreasuryApproval = true,
                IntermediaryBanks = Array.Empty<string>()
            },
            // Omnibus Routes (BANNED for urgent flows)
            new TreasuryRoute
            {
                Id = "OMNIBUS_POOLED",
                Name = "Omnibus Pooled Settlement",
                RouteType = RouteType.OMNIBUS,
                Priority = RoutePriority.BANNED,
                SourceRegion = "GLOBAL",
                TargetRegion = "GLOBAL",
                SupportedCurrencies = new[] { "USD", "EUR" },
                SettlementSystem = "OMNIBUS",
                AverageSettlementMinutes = 240,
                MaxSlaHours = 72,
                IsActive = false,
                IsFastLane = false,
                RequiresTreasuryApproval = true,
                IntermediaryBanks = Array.Empty<string>(),
                BanReason = "Omnibus routes banned for urgent flows"
            },
            // Retail Routes (BANNED when SLA < 24h)
            new TreasuryRoute
            {
                Id = "RETAIL_SETTLEMENT",
                Name = "Retail Settlement Layer",
                RouteType = RouteType.RETAIL,
                Priority = RoutePriority.BANNED,
                SourceRegion = "GLOBAL",
                TargetRegion = "GLOBAL",
                SupportedCurrencies = new[] { "USD", "EUR", "GBP", "ZAR" },
                SettlementSystem = "RETAIL",
                AverageSettlementMinutes = 480,
                MaxSlaHours = 96,
                IsActive = false,
                IsFastLane = false,
                RequiresTreasuryApproval = true,
                IntermediaryBanks = Array.Empty<string>(),
                BanReason = "Retail settlement layers banned when SLA < 24h"
            }
        };

        static TreasuryFastLaneService()
        {
            foreach (var route in _predefinedRoutes)
            {
                _routesById[route.Id] = route;

                if (route.Priority == RoutePriority.BANNED)
                {
                    _bannedRoutes[route.Id] = new BannedRoute
                    {
                        RouteId = route.Id,
                        RouteName = route.Name,
                        BannedAt = DateTime.UtcNow,
                        Reason = route.BanReason ?? "Route banned by policy",
                        BannedBy = "system"
                    };
                }
            }
        }

        public TreasuryFastLaneService(
            ILogger<TreasuryFastLaneService> logger,
            IAuditTrail auditTrail,
            IMessageBus messageBus,
            ILickSigner lickSigner,
            ISentinelExecutionAuthorityService sentinelAuthority)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _messageBus = messageBus;
            _lickSigner = lickSigner;
            _sentinelAuthority = sentinelAuthority;
        }

        public async Task<RouteSelectionResult> SelectOptimalRouteAsync(
            RouteSelectionRequest request,
            CancellationToken ct = default)
        {
            var result = new RouteSelectionResult
            {
                RequestId = new Guid(RandomNumberGenerator.GetBytes(16)),
                SelectedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "FAST_LANE: Selecting optimal route for {Amount} {Currency} from {Source} to {Target}",
                    request.Amount, request.Currency, request.SourceRegion, request.TargetRegion);

                var availableRoutes = await GetAvailableRoutesAsync(
                    request.Currency, request.Currency,
                    request.SourceRegion, request.TargetRegion, ct);

                var eligibleRoutes = availableRoutes
                    .Where(r => r.IsActive && r.Priority != RoutePriority.BANNED)
                    .Where(r => !_bannedRoutes.ContainsKey(r.Id))
                    .ToList();

                if (request.RequiredSlaHours.HasValue)
                {
                    eligibleRoutes = eligibleRoutes
                        .Where(r => r.MaxSlaHours <= request.RequiredSlaHours.Value)
                        .ToList();

                    eligibleRoutes = eligibleRoutes
                        .Where(r => r.RouteType != RouteType.OMNIBUS && r.RouteType != RouteType.RETAIL)
                        .ToList();
                }

                if (request.PreferFastLane)
                {
                    var fastLaneRoutes = eligibleRoutes.Where(r => r.IsFastLane).ToList();
                    if (fastLaneRoutes.Any())
                    {
                        eligibleRoutes = fastLaneRoutes;
                    }
                }

                var rankedRoutes = new List<RankedRoute>();
                foreach (var route in eligibleRoutes)
                {
                    var score = await CalculateRouteScoreAsync(route, request, ct);
                    rankedRoutes.Add(new RankedRoute
                    {
                        Route = route,
                        Score = score,
                        Rank = 0
                    });
                }

                rankedRoutes = rankedRoutes
                    .OrderByDescending(r => r.Score)
                    .Select((r, i) => { r.Rank = i + 1; return r; })
                    .ToList();

                if (!rankedRoutes.Any())
                {
                    result.ErrorCode = "NO_ELIGIBLE_ROUTES";
                    result.ErrorMessage = "No eligible routes found for the specified criteria";
                    return result;
                }

                var selectedRoute = rankedRoutes.First();
                var now = DateTime.UtcNow;
                var lickSignature = await GenerateLickSignatureAsync(selectedRoute.Route.Id, "ROUTE_SELECTED", now, ct);

                await _auditTrail.LogAsync("FastLane.RouteSelected", new
                {
                    result.RequestId,
                    RouteId = selectedRoute.Route.Id,
                    RouteName = selectedRoute.Route.Name,
                    RouteType = selectedRoute.Route.RouteType.ToString(),
                    Score = selectedRoute.Score,
                    request.Amount,
                    request.Currency,
                    lickSignature
                });

                await _messageBus.PublishAsync("fast-lane-events", new
                {
                    EventType = "ROUTE_SELECTED",
                    result.RequestId,
                    RouteId = selectedRoute.Route.Id,
                    RouteName = selectedRoute.Route.Name,
                    request.Amount,
                    request.Currency,
                    Timestamp = now
                });

                result.Success = true;
                result.SelectedRoute = selectedRoute.Route;
                result.RouteScore = selectedRoute.Score;
                result.AlternativeRoutes = rankedRoutes.Skip(1).Take(3).Select(r => r.Route).ToList();
                result.LickSignature = lickSignature;

                _logger.LogInformation(
                    "FAST_LANE: Selected route {RouteId} ({RouteName}) with score {Score}",
                    selectedRoute.Route.Id, selectedRoute.Route.Name, selectedRoute.Score);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "FAST_LANE: Route selection failed");

                result.ErrorCode = "SELECTION_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<RouteValidationResult> ValidateRouteAsync(
            string routeId,
            CancellationToken ct = default)
        {
            var result = new RouteValidationResult
            {
                RouteId = routeId,
                ValidatedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                if (!_routesById.TryGetValue(routeId, out var route))
                {
                    result.ErrorCode = "NOT_FOUND";
                    result.ErrorMessage = $"Route {routeId} not found";
                    return result;
                }

                var validationIssues = new List<string>();

                if (!route.IsActive)
                {
                    validationIssues.Add("Route is not active");
                }

                if (route.Priority == RoutePriority.BANNED)
                {
                    validationIssues.Add("Route is banned");
                }

                if (_bannedRoutes.ContainsKey(routeId))
                {
                    validationIssues.Add($"Route is banned: {_bannedRoutes[routeId].Reason}");
                }

                foreach (var bankSwift in route.IntermediaryBanks)
                {
                    var bankIndex = await _sentinelAuthority.GetBankBehaviorIndexAsync(bankSwift, ct);
                    if (bankIndex.RiskTier == "HIGH" || !bankIndex.PreferredForRouting)
                    {
                        validationIssues.Add($"Intermediary bank {bankSwift} has elevated risk or is not preferred");
                    }
                }

                result.Success = !validationIssues.Any();
                result.IsValid = result.Success;
                result.ValidationIssues = validationIssues;
                result.Route = route;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "FAST_LANE: Route validation failed for {RouteId}",
                    routeId);

                result.ErrorCode = "VALIDATION_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<List<TreasuryRoute>> GetAvailableRoutesAsync(
            string sourceCurrency,
            string targetCurrency,
            string? sourceRegion = null,
            string? targetRegion = null,
            CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed

            var query = _routesById.Values.AsEnumerable();

            query = query.Where(r => r.SupportedCurrencies.Contains(sourceCurrency) ||
                                    r.SupportedCurrencies.Contains(targetCurrency) ||
                                    r.SourceRegion == "GLOBAL" ||
                                    r.TargetRegion == "GLOBAL");

            if (!string.IsNullOrEmpty(sourceRegion))
            {
                query = query.Where(r => r.SourceRegion == sourceRegion || r.SourceRegion == "GLOBAL");
            }

            if (!string.IsNullOrEmpty(targetRegion))
            {
                query = query.Where(r => r.TargetRegion == targetRegion || r.TargetRegion == "GLOBAL");
            }

            return query
                .OrderBy(r => r.Priority)
                .ThenBy(r => r.AverageSettlementMinutes)
                .ToList();
        }

        public async Task<TreasuryRoute> GetRouteByIdAsync(
            string routeId,
            CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed
            _routesById.TryGetValue(routeId, out var route);
            return route;
        }

        public async Task<RouteDowngradeResult> DowngradeCounterpartyAsync(
            string bankSwift,
            string reason,
            CancellationToken ct = default)
        {
            var result = new RouteDowngradeResult
            {
                BankSwift = bankSwift,
                DowngradedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "FAST_LANE: Downgrading counterparty {BankSwift}. Reason: {Reason}",
                    bankSwift, reason);

                var status = _counterpartyStatuses.GetOrAdd(bankSwift, _ => new CounterpartyStatus
                {
                    BankSwift = bankSwift,
                    IsPreferred = true,
                    DowngradeCount = 0
                });

                status.IsPreferred = false;
                status.DowngradeCount++;
                status.LastDowngradedAt = DateTime.UtcNow;
                status.LastDowngradeReason = reason;

                var affectedRoutes = _routesById.Values
                    .Where(r => r.IntermediaryBanks.Contains(bankSwift))
                    .ToList();

                foreach (var route in affectedRoutes)
                {
                    if (route.Priority < RoutePriority.LOW)
                    {
                        route.Priority = (RoutePriority)((int)route.Priority + 1);
                    }
                }

                var lickSignature = await GenerateLickSignatureAsync(bankSwift, "COUNTERPARTY_DOWNGRADED", DateTime.UtcNow, ct);

                await _auditTrail.LogAsync("FastLane.CounterpartyDowngraded", new
                {
                    bankSwift,
                    reason,
                    AffectedRoutes = affectedRoutes.Select(r => r.Id).ToList(),
                    lickSignature
                });

                await _messageBus.PublishAsync("fast-lane-events", new
                {
                    EventType = "COUNTERPARTY_DOWNGRADED",
                    bankSwift,
                    reason,
                    AffectedRoutes = affectedRoutes.Select(r => r.Id).ToList(),
                    Timestamp = DateTime.UtcNow
                });

                result.Success = true;
                result.AffectedRoutes = affectedRoutes;
                result.LickSignature = lickSignature;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "FAST_LANE: Counterparty downgrade failed for {BankSwift}",
                    bankSwift);

                result.ErrorCode = "DOWNGRADE_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<RouteUpgradeResult> UpgradeCounterpartyAsync(
            string bankSwift,
            string reason,
            CancellationToken ct = default)
        {
            var result = new RouteUpgradeResult
            {
                BankSwift = bankSwift,
                UpgradedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "FAST_LANE: Upgrading counterparty {BankSwift}. Reason: {Reason}",
                    bankSwift, reason);

                var status = _counterpartyStatuses.GetOrAdd(bankSwift, _ => new CounterpartyStatus
                {
                    BankSwift = bankSwift,
                    IsPreferred = false,
                    DowngradeCount = 0
                });

                status.IsPreferred = true;
                status.LastUpgradedAt = DateTime.UtcNow;
                status.LastUpgradeReason = reason;

                var lickSignature = await GenerateLickSignatureAsync(bankSwift, "COUNTERPARTY_UPGRADED", DateTime.UtcNow, ct);

                await _auditTrail.LogAsync("FastLane.CounterpartyUpgraded", new
                {
                    bankSwift,
                    reason,
                    lickSignature
                });

                result.Success = true;
                result.LickSignature = lickSignature;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "FAST_LANE: Counterparty upgrade failed for {BankSwift}",
                    bankSwift);

                result.ErrorCode = "UPGRADE_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<List<BannedRoute>> GetBannedRoutesAsync(
            CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed
            return _bannedRoutes.Values.ToList();
        }

        public async Task<RouteBanResult> BanRouteAsync(
            string routeId,
            string reason,
            CancellationToken ct = default)
        {
            var result = new RouteBanResult
            {
                RouteId = routeId,
                BannedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                if (!_routesById.TryGetValue(routeId, out var route))
                {
                    result.ErrorCode = "NOT_FOUND";
                    result.ErrorMessage = $"Route {routeId} not found";
                    return result;
                }

                var bannedRoute = new BannedRoute
                {
                    RouteId = routeId,
                    RouteName = route.Name,
                    BannedAt = DateTime.UtcNow,
                    Reason = reason,
                    BannedBy = "system"
                };

                _bannedRoutes[routeId] = bannedRoute;
                route.Priority = RoutePriority.BANNED;
                route.IsActive = false;
                route.BanReason = reason;

                var lickSignature = await GenerateLickSignatureAsync(routeId, "ROUTE_BANNED", DateTime.UtcNow, ct);

                await _auditTrail.LogAsync("FastLane.RouteBanned", new
                {
                    routeId,
                    RouteName = route.Name,
                    reason,
                    lickSignature
                });

                await _messageBus.PublishAsync("fast-lane-events", new
                {
                    EventType = "ROUTE_BANNED",
                    routeId,
                    RouteName = route.Name,
                    reason,
                    Timestamp = DateTime.UtcNow
                });

                result.Success = true;
                result.BannedRoute = bannedRoute;
                result.LickSignature = lickSignature;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "FAST_LANE: Route ban failed for {RouteId}",
                    routeId);

                result.ErrorCode = "BAN_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<RouteUnbanResult> UnbanRouteAsync(
            string routeId,
            string reason,
            CancellationToken ct = default)
        {
            var result = new RouteUnbanResult
            {
                RouteId = routeId,
                UnbannedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                if (!_routesById.TryGetValue(routeId, out var route))
                {
                    result.ErrorCode = "NOT_FOUND";
                    result.ErrorMessage = $"Route {routeId} not found";
                    return result;
                }

                _bannedRoutes.TryRemove(routeId, out _);
                route.Priority = RoutePriority.MEDIUM;
                route.IsActive = true;
                route.BanReason = null;

                var lickSignature = await GenerateLickSignatureAsync(routeId, "ROUTE_UNBANNED", DateTime.UtcNow, ct);

                await _auditTrail.LogAsync("FastLane.RouteUnbanned", new
                {
                    routeId,
                    RouteName = route.Name,
                    reason,
                    lickSignature
                });

                result.Success = true;
                result.Route = route;
                result.LickSignature = lickSignature;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "FAST_LANE: Route unban failed for {RouteId}",
                    routeId);

                result.ErrorCode = "UNBAN_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<FastLaneStatusResult> GetFastLaneStatusAsync(
            CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed

            var allRoutes = _routesById.Values.ToList();

            return new FastLaneStatusResult
            {
                GeneratedAt = DateTime.UtcNow,
                Success = true,
                TotalRoutes = allRoutes.Count,
                ActiveRoutes = allRoutes.Count(r => r.IsActive),
                FastLaneRoutes = allRoutes.Count(r => r.IsFastLane && r.IsActive),
                BannedRoutes = _bannedRoutes.Count,
                RoutesByType = allRoutes
                    .GroupBy(r => r.RouteType)
                    .ToDictionary(g => g.Key.ToString(), g => g.Count()),
                RoutesByPriority = allRoutes
                    .GroupBy(r => r.Priority)
                    .ToDictionary(g => g.Key.ToString(), g => g.Count())
            };
        }

        private async Task<double> CalculateRouteScoreAsync(
            TreasuryRoute route,
            RouteSelectionRequest request,
            CancellationToken ct)
        {
            var score = 100.0;

            score -= (int)route.Priority * 10;

            if (route.IsFastLane) score += 20;

            score -= route.AverageSettlementMinutes / 10.0;

            foreach (var bankSwift in route.IntermediaryBanks)
            {
                var bankIndex = await _sentinelAuthority.GetBankBehaviorIndexAsync(bankSwift, ct);
                score += bankIndex.OverallScore / 10.0;
            }

            if (route.RequiresTreasuryApproval) score -= 10;

            return Math.Max(0, Math.Min(100, score));
        }

        private Task<string> GenerateLickSignatureAsync(
            string identifier,
            string action,
            DateTime timestamp,
            CancellationToken ct)
        {
            var payload = $"{identifier}|{action}|{timestamp:O}";
            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var signature = _lickSigner.Sign(payload, ts);
            return Task.FromResult(signature); // Production: sync result wrapped
        }
    }

    #region Models

    public class TreasuryRoute
    {
        public string Id { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public RouteType RouteType { get; set; }
        public RoutePriority Priority { get; set; }
        public string SourceRegion { get; set; } = string.Empty;
        public string TargetRegion { get; set; } = string.Empty;
        public string[] SupportedCurrencies { get; set; } = Array.Empty<string>();
        public string SettlementSystem { get; set; } = string.Empty;
        public int AverageSettlementMinutes { get; set; }
        public int MaxSlaHours { get; set; }
        public bool IsActive { get; set; }
        public bool IsFastLane { get; set; }
        public bool RequiresTreasuryApproval { get; set; }
        public string[] IntermediaryBanks { get; set; } = Array.Empty<string>();
        public string? BanReason { get; set; }
    }

    public class RouteSelectionRequest
    {
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string? SourceRegion { get; set; }
        public string? TargetRegion { get; set; }
        public string? SourceBankSwift { get; set; }
        public string? TargetBankSwift { get; set; }
        public int? RequiredSlaHours { get; set; }
        public bool PreferFastLane { get; set; } = true;
        public Dictionary<string, object>? Metadata { get; set; }
    }

    public class RouteSelectionResult
    {
        public Guid RequestId { get; set; }
        public DateTime SelectedAt { get; set; }
        public bool Success { get; set; }
        public TreasuryRoute? SelectedRoute { get; set; }
        public double RouteScore { get; set; }
        public List<TreasuryRoute>? AlternativeRoutes { get; set; }
        public string? LickSignature { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class RouteValidationResult
    {
        public string RouteId { get; set; } = string.Empty;
        public DateTime ValidatedAt { get; set; }
        public bool Success { get; set; }
        public bool IsValid { get; set; }
        public TreasuryRoute? Route { get; set; }
        public List<string>? ValidationIssues { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class BannedRoute
    {
        public string RouteId { get; set; } = string.Empty;
        public string RouteName { get; set; } = string.Empty;
        public DateTime BannedAt { get; set; }
        public string Reason { get; set; } = string.Empty;
        public string BannedBy { get; set; } = string.Empty;
    }

    public class CounterpartyStatus
    {
        public string BankSwift { get; set; } = string.Empty;
        public bool IsPreferred { get; set; }
        public int DowngradeCount { get; set; }
        public DateTime? LastDowngradedAt { get; set; }
        public string? LastDowngradeReason { get; set; }
        public DateTime? LastUpgradedAt { get; set; }
        public string? LastUpgradeReason { get; set; }
    }

    public class RouteDowngradeResult
    {
        public string BankSwift { get; set; } = string.Empty;
        public DateTime DowngradedAt { get; set; }
        public bool Success { get; set; }
        public List<TreasuryRoute>? AffectedRoutes { get; set; }
        public string? LickSignature { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class RouteUpgradeResult
    {
        public string BankSwift { get; set; } = string.Empty;
        public DateTime UpgradedAt { get; set; }
        public bool Success { get; set; }
        public string? LickSignature { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class RouteBanResult
    {
        public string RouteId { get; set; } = string.Empty;
        public DateTime BannedAt { get; set; }
        public bool Success { get; set; }
        public BannedRoute? BannedRoute { get; set; }
        public string? LickSignature { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class RouteUnbanResult
    {
        public string RouteId { get; set; } = string.Empty;
        public DateTime UnbannedAt { get; set; }
        public bool Success { get; set; }
        public TreasuryRoute? Route { get; set; }
        public string? LickSignature { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class RankedRoute
    {
        public TreasuryRoute Route { get; set; } = null!;
        public double Score { get; set; }
        public int Rank { get; set; }
    }

    public class FastLaneStatusResult
    {
        public DateTime GeneratedAt { get; set; }
        public bool Success { get; set; }
        public int TotalRoutes { get; set; }
        public int ActiveRoutes { get; set; }
        public int FastLaneRoutes { get; set; }
        public int BannedRoutes { get; set; }
        public Dictionary<string, int>? RoutesByType { get; set; }
        public Dictionary<string, int>? RoutesByPriority { get; set; }
    }

    #endregion
}
