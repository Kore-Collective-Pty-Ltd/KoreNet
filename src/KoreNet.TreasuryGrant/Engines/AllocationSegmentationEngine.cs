using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using KoreNet.TreasuryGrant.Models;

namespace KoreNet.TreasuryGrant.Engines
{
    public interface IAllocationSegmentationEngine
    {
        Task<AllocationBudget> CreateBudgetAsync(
            string fiscalPeriod,
            decimal totalBudget,
            string currency,
            Dictionary<AllocationSegment, double>? customPercentages,
            CancellationToken ct = default);

        Task<AllocationBudget?> GetBudgetAsync(
            string budgetId,
            CancellationToken ct = default);

        Task<AllocationBudget?> GetBudgetByPeriodAsync(
            string fiscalPeriod,
            CancellationToken ct = default);

        Task<AllocationLine?> GetSegmentAllocationAsync(
            string budgetId,
            AllocationSegment segment,
            CancellationToken ct = default);

        Task<AllocationBudget> RecordSegmentDisbursementAsync(
            string budgetId,
            AllocationSegment segment,
            decimal amount,
            CancellationToken ct = default);

        Task<List<AllocationBudget>> GetAllBudgetsAsync(
            CancellationToken ct = default);

        Task<Dictionary<AllocationSegment, decimal>> GetSegmentUtilizationAsync(
            string budgetId,
            CancellationToken ct = default);
    }

    public class AllocationSegmentationEngine : IAllocationSegmentationEngine
    {
        private readonly ILogger<AllocationSegmentationEngine> _logger;
        private readonly ConcurrentDictionary<string, AllocationBudget> _budgets;
        private readonly ConcurrentDictionary<string, string> _periodToBudgetMap;

        private static readonly Dictionary<AllocationSegment, double> DefaultPercentages = new()
        {
            [AllocationSegment.CoreInfrastructure] = 0.25,
            [AllocationSegment.SovereignGovernance] = 0.15,
            [AllocationSegment.EconomicDevelopment] = 0.15,
            [AllocationSegment.SocialServices] = 0.10,
            [AllocationSegment.TechnologyInnovation] = 0.10,
            [AllocationSegment.OperationalReserve] = 0.08,
            [AllocationSegment.EmergencyFund] = 0.05,
            [AllocationSegment.DebtService] = 0.05,
            [AllocationSegment.PartnerDevelopment] = 0.05,
            [AllocationSegment.Contingency] = 0.02
        };

        public AllocationSegmentationEngine(ILogger<AllocationSegmentationEngine> logger)
        {
            _logger = logger;
            _budgets = new ConcurrentDictionary<string, AllocationBudget>();
            _periodToBudgetMap = new ConcurrentDictionary<string, string>();

            _logger.LogInformation("AllocationSegmentationEngine initialized with {Count} default segments",
                DefaultPercentages.Count);
        }

        public Task<AllocationBudget> CreateBudgetAsync(
            string fiscalPeriod,
            decimal totalBudget,
            string currency,
            Dictionary<AllocationSegment, double>? customPercentages,
            CancellationToken ct = default)
        {
            if (totalBudget <= 0)
                throw new ArgumentOutOfRangeException(nameof(totalBudget), "Total budget must be positive");

            var percentages = customPercentages ?? DefaultPercentages;
            var totalPercentage = percentages.Values.Sum();

            if (Math.Abs(totalPercentage - 1.0) > 0.001)
                throw new ArgumentException(
                    $"Allocation percentages must sum to 1.0 (currently {totalPercentage:F4})");

            var budgetId = $"BDG-{fiscalPeriod}-{DateTime.UtcNow:yyyyMMddHHmmss}";

            var allocations = percentages.Select(kvp => new AllocationLine
            {
                Segment = kvp.Key,
                AllocationPercentage = kvp.Value,
                AllocatedAmount = Math.Round(totalBudget * (decimal)kvp.Value, 2),
                RemainingAmount = Math.Round(totalBudget * (decimal)kvp.Value, 2)
            }).ToList();

            var budget = new AllocationBudget
            {
                BudgetId = budgetId,
                FiscalPeriod = fiscalPeriod,
                TotalBudget = totalBudget,
                Currency = currency,
                Allocations = allocations,
                TotalAllocated = allocations.Sum(a => a.AllocatedAmount),
                RemainingBudget = totalBudget,
                GenesisAnchorHash = ComputeAnchorHash(budgetId, fiscalPeriod),
                CreatedAt = DateTime.UtcNow
            };

            _budgets[budgetId] = budget;
            _periodToBudgetMap[fiscalPeriod] = budgetId;

            _logger.LogInformation(
                "Created allocation budget {BudgetId} for {Period}: {Total} {Currency} across {Segments} segments",
                budgetId, fiscalPeriod, totalBudget, currency, allocations.Count);

            return Task.FromResult(budget);
        }

        public Task<AllocationBudget?> GetBudgetAsync(
            string budgetId,
            CancellationToken ct = default)
        {
            _budgets.TryGetValue(budgetId, out var budget);
            return Task.FromResult(budget);
        }

        public Task<AllocationBudget?> GetBudgetByPeriodAsync(
            string fiscalPeriod,
            CancellationToken ct = default)
        {
            if (_periodToBudgetMap.TryGetValue(fiscalPeriod, out var budgetId))
            {
                _budgets.TryGetValue(budgetId, out var budget);
                return Task.FromResult(budget);
            }

            return Task.FromResult<AllocationBudget?>(null);
        }

        public Task<AllocationLine?> GetSegmentAllocationAsync(
            string budgetId,
            AllocationSegment segment,
            CancellationToken ct = default)
        {
            if (!_budgets.TryGetValue(budgetId, out var budget))
                return Task.FromResult<AllocationLine?>(null);

            var line = budget.Allocations.FirstOrDefault(a => a.Segment == segment);
            return Task.FromResult(line);
        }

        public Task<AllocationBudget> RecordSegmentDisbursementAsync(
            string budgetId,
            AllocationSegment segment,
            decimal amount,
            CancellationToken ct = default)
        {
            if (!_budgets.TryGetValue(budgetId, out var budget))
                throw new InvalidOperationException($"Budget {budgetId} not found");

            var line = budget.Allocations.FirstOrDefault(a => a.Segment == segment)
                ?? throw new InvalidOperationException($"Segment {segment} not found in budget {budgetId}");

            if (amount > line.RemainingAmount)
                throw new InvalidOperationException(
                    $"Disbursement of {amount} exceeds remaining allocation of {line.RemainingAmount} for segment {segment}");

            line.DisbursedAmount += amount;
            line.RemainingAmount -= amount;
            line.GrantCount++;

            budget.TotalDisbursed += amount;
            budget.RemainingBudget -= amount;

            _logger.LogInformation(
                "Recorded disbursement of {Amount} in segment {Segment} of budget {BudgetId}. Remaining: {Remaining}",
                amount, segment, budgetId, line.RemainingAmount);

            return Task.FromResult(budget);
        }

        public Task<List<AllocationBudget>> GetAllBudgetsAsync(
            CancellationToken ct = default)
        {
            return Task.FromResult(_budgets.Values.OrderByDescending(b => b.CreatedAt).ToList());
        }

        public Task<Dictionary<AllocationSegment, decimal>> GetSegmentUtilizationAsync(
            string budgetId,
            CancellationToken ct = default)
        {
            if (!_budgets.TryGetValue(budgetId, out var budget))
                throw new InvalidOperationException($"Budget {budgetId} not found");

            var utilization = budget.Allocations.ToDictionary(
                a => a.Segment,
                a => a.AllocatedAmount > 0
                    ? Math.Round(a.DisbursedAmount / a.AllocatedAmount * 100, 2)
                    : 0m
            );

            return Task.FromResult(utilization);
        }

        private string ComputeAnchorHash(string identifier, string content)
        {
            using var sha256 = SHA256.Create();
            var data = $"{identifier}|{content}|KORENET_ALLOCATION_V7";
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
            return Convert.ToHexString(hash);
        }
    }
}
