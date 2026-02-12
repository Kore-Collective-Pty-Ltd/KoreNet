using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using StackExchange.Redis;
using KoreNet.JPM.CallbackUnifier.Models;

namespace KoreNet.JPM.CallbackUnifier.Services
{
    public interface ICallbackRouterService
    {
        Task<RoutingResult> RouteCallbackAsync(Callback callback, CancellationToken ct = default);
        Task<RoutingRuleResult> AddRoutingRuleAsync(RoutingRule rule, CancellationToken ct = default);
        Task<RoutingRuleResult> GetRoutingRuleAsync(string ruleId, CancellationToken ct = default);
        Task<RoutingRuleResult> DeleteRoutingRuleAsync(string ruleId, CancellationToken ct = default);
        Task<List<RoutingRule>> ListRoutingRulesAsync(CancellationToken ct = default);
    }

    public class CallbackRouterService : ICallbackRouterService
    {
        private readonly ILogger<CallbackRouterService> _logger;
        private readonly IConnectionMultiplexer _redis;

        private static readonly Dictionary<CallbackType, string[]> DefaultRoutes = new()
        {
            { CallbackType.PaymentStatus, new[] { "payment-service", "notification-service", "audit-service" } },
            { CallbackType.SettlementConfirmation, new[] { "settlement-service", "ledger-service", "notification-service" } },
            { CallbackType.ComplianceAlert, new[] { "compliance-service", "alert-service", "audit-service" } },
            { CallbackType.SWIFTgpi, new[] { "swift-service", "payment-service", "visibility-service" } },
            { CallbackType.LedgerUpdate, new[] { "ledger-service", "reconciliation-service" } },
            { CallbackType.FraudAlert, new[] { "fraud-service", "compliance-service", "alert-service" } },
            { CallbackType.RegulatoryNotification, new[] { "regulatory-service", "compliance-service", "audit-service" } }
        };

        public CallbackRouterService(
            ILogger<CallbackRouterService> logger,
            IConnectionMultiplexer redis)
        {
            _logger = logger;
            _redis = redis;
        }

        public async Task<RoutingResult> RouteCallbackAsync(Callback callback, CancellationToken ct = default)
        {
            _logger.LogInformation("Routing callback {CallbackId} of type {Type}", callback.CallbackId, callback.CallbackType);

            try
            {
                var customRules = await GetMatchingRulesAsync(callback, ct);
                var routedTo = new List<string>();

                if (customRules.Count > 0)
                {
                    foreach (var rule in customRules)
                    {
                        routedTo.AddRange(rule.Destinations);
                        await RouteToDestinationsAsync(callback, rule.Destinations, ct);
                    }
                }
                else if (DefaultRoutes.TryGetValue(callback.CallbackType, out var defaultDestinations))
                {
                    routedTo.AddRange(defaultDestinations);
                    await RouteToDestinationsAsync(callback, defaultDestinations, ct);
                }
                else
                {
                    routedTo.Add("default-handler");
                    await RouteToDestinationsAsync(callback, new[] { "default-handler" }, ct);
                }

                var db = _redis.GetDatabase();
                await db.PublishAsync($"callback:routed:{callback.CallbackType}", JsonSerializer.Serialize(new
                {
                    callbackId = callback.CallbackId,
                    transactionId = callback.TransactionId,
                    routedTo,
                    timestamp = DateTime.UtcNow
                }));

                return new RoutingResult
                {
                    Success = true,
                    CallbackId = callback.CallbackId,
                    RoutedTo = routedTo
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to route callback {CallbackId}", callback.CallbackId);
                return new RoutingResult
                {
                    Success = false,
                    CallbackId = callback.CallbackId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<RoutingRuleResult> AddRoutingRuleAsync(RoutingRule rule, CancellationToken ct = default)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            _logger.LogInformation("Adding routing rule {RuleId}: {Name}", ruleId, rule.Name);

            try
            {
                rule.RuleId = ruleId;
                rule.CreatedAt = DateTime.UtcNow;
                rule.Status = RuleStatus.Active;

                var db = _redis.GetDatabase();
                await db.StringSetAsync(
                    $"routing:rule:{ruleId}",
                    JsonSerializer.Serialize(rule),
                    TimeSpan.FromDays(365));

                await db.ListRightPushAsync("routing:rules:all", ruleId);

                return new RoutingRuleResult
                {
                    Success = true,
                    RuleId = ruleId,
                    Rule = rule
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to add routing rule {RuleId}", ruleId);
                return new RoutingRuleResult
                {
                    Success = false,
                    RuleId = ruleId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<RoutingRuleResult> GetRoutingRuleAsync(string ruleId, CancellationToken ct = default)
        {
            _logger.LogInformation("Getting routing rule {RuleId}", ruleId);

            try
            {
                var db = _redis.GetDatabase();
                var ruleJson = await db.StringGetAsync($"routing:rule:{ruleId}");

                if (!ruleJson.HasValue)
                {
                    return new RoutingRuleResult
                    {
                        Success = false,
                        RuleId = ruleId,
                        ErrorMessage = "Routing rule not found"
                    };
                }

                var rule = JsonSerializer.Deserialize<RoutingRule>(ruleJson!);
                return new RoutingRuleResult
                {
                    Success = true,
                    RuleId = ruleId,
                    Rule = rule
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get routing rule {RuleId}", ruleId);
                return new RoutingRuleResult
                {
                    Success = false,
                    RuleId = ruleId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<RoutingRuleResult> DeleteRoutingRuleAsync(string ruleId, CancellationToken ct = default)
        {
            _logger.LogInformation("Deleting routing rule {RuleId}", ruleId);

            try
            {
                var db = _redis.GetDatabase();
                await db.KeyDeleteAsync($"routing:rule:{ruleId}");
                await db.ListRemoveAsync("routing:rules:all", ruleId);

                return new RoutingRuleResult
                {
                    Success = true,
                    RuleId = ruleId
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to delete routing rule {RuleId}", ruleId);
                return new RoutingRuleResult
                {
                    Success = false,
                    RuleId = ruleId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<List<RoutingRule>> ListRoutingRulesAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("Listing routing rules");

            try
            {
                var db = _redis.GetDatabase();
                var ruleIds = await db.ListRangeAsync("routing:rules:all");

                var rules = new List<RoutingRule>();
                foreach (var ruleId in ruleIds)
                {
                    var ruleJson = await db.StringGetAsync($"routing:rule:{ruleId}");
                    if (ruleJson.HasValue)
                    {
                        var rule = JsonSerializer.Deserialize<RoutingRule>(ruleJson!);
                        if (rule != null)
                        {
                            rules.Add(rule);
                        }
                    }
                }

                return rules;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to list routing rules");
                return new List<RoutingRule>(); // Production: empty list return
            }
        }

        private async Task<List<RoutingRule>> GetMatchingRulesAsync(Callback callback, CancellationToken ct)
        {
            var allRules = await ListRoutingRulesAsync(ct);
            var matchingRules = new List<RoutingRule>();

            foreach (var rule in allRules)
            {
                if (rule.Status != RuleStatus.Active) continue;

                if (rule.Conditions == null || rule.Conditions.Count == 0)
                {
                    matchingRules.Add(rule);
                    continue;
                }

                var allConditionsMet = true;
                foreach (var condition in rule.Conditions)
                {
                    if (!EvaluateCondition(callback, condition))
                    {
                        allConditionsMet = false;
                        break;
                    }
                }

                if (allConditionsMet)
                {
                    matchingRules.Add(rule);
                }
            }

            return matchingRules;
        }

        private bool EvaluateCondition(Callback callback, RoutingCondition condition)
        {
            var value = condition.Field switch
            {
                "callbackType" => callback.CallbackType.ToString(),
                "source" => callback.Source,
                "transactionId" => callback.TransactionId,
                _ => callback.Metadata?.GetValueOrDefault(condition.Field, "")
            };

            return condition.Operator switch
            {
                "equals" => value == condition.Value,
                "contains" => value?.Contains(condition.Value ?? "") ?? false,
                "startsWith" => value?.StartsWith(condition.Value ?? "") ?? false,
                "endsWith" => value?.EndsWith(condition.Value ?? "") ?? false,
                _ => false
            };
        }

        private async Task RouteToDestinationsAsync(Callback callback, IEnumerable<string> destinations, CancellationToken ct)
        {
            var db = _redis.GetDatabase();

            foreach (var destination in destinations)
            {
                await db.ListRightPushAsync($"callback:queue:{destination}", JsonSerializer.Serialize(new
                {
                    callbackId = callback.CallbackId,
                    transactionId = callback.TransactionId,
                    callbackType = callback.CallbackType.ToString(),
                    payload = callback.Payload,
                    timestamp = DateTime.UtcNow
                }));

                _logger.LogDebug("Routed callback {CallbackId} to {Destination}", callback.CallbackId, destination);
            }
        }
    }
}
