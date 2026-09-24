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
    public interface IDevelopmentGrantEngine
    {
        Task<Grant> CreateGrantAsync(
            GrantType grantType,
            string title,
            string description,
            string applicantId,
            string applicantName,
            decimal requestedAmount,
            string currency,
            AllocationSegment segment,
            DisbursementSchedule schedule,
            CancellationToken ct = default);

        Task<Grant?> GetGrantAsync(
            string grantId,
            CancellationToken ct = default);

        Task<List<Grant>> GetGrantsByStatusAsync(
            GrantStatus status,
            CancellationToken ct = default);

        Task<List<Grant>> GetGrantsBySegmentAsync(
            AllocationSegment segment,
            CancellationToken ct = default);

        Task<Grant> ApproveGrantAsync(
            string grantId,
            decimal approvedAmount,
            string approvedBy,
            CancellationToken ct = default);

        Task<Grant> UpdateGrantStatusAsync(
            string grantId,
            GrantStatus newStatus,
            CancellationToken ct = default);

        Task<GrantMilestone> AddMilestoneAsync(
            string grantId,
            string title,
            string description,
            decimal allocatedAmount,
            DateTime? targetDate,
            List<string> deliverables,
            CancellationToken ct = default);

        Task<GrantMilestone> CompleteMilestoneAsync(
            string grantId,
            string milestoneId,
            CancellationToken ct = default);

        Task<GrantDisbursement> RecordDisbursementAsync(
            string grantId,
            string milestoneId,
            decimal amount,
            string currency,
            string disbursedTo,
            string transactionReference,
            string approvedBy,
            CancellationToken ct = default);

        GrantEngineConfiguration GetConfiguration();

        Task UpdateConfigurationAsync(
            GrantEngineConfiguration configuration,
            CancellationToken ct = default);
    }

    public class DevelopmentGrantEngine : IDevelopmentGrantEngine
    {
        private readonly ILogger<DevelopmentGrantEngine> _logger;
        private readonly ConcurrentDictionary<string, Grant> _grants;
        private GrantEngineConfiguration _configuration;
        private int _grantSequence;

        public DevelopmentGrantEngine(ILogger<DevelopmentGrantEngine> logger)
        {
            _logger = logger;
            _grants = new ConcurrentDictionary<string, Grant>();
            _configuration = new GrantEngineConfiguration();
            _grantSequence = 0;

            _logger.LogInformation(
                "DevelopmentGrantEngine initialized - Max grant: {MaxGrant}, Default WACC: {Rate}%",
                _configuration.MaxGrantAmount, _configuration.DefaultCostOfCapitalRate * 100);
        }

        public Task<Grant> CreateGrantAsync(
            GrantType grantType,
            string title,
            string description,
            string applicantId,
            string applicantName,
            decimal requestedAmount,
            string currency,
            AllocationSegment segment,
            DisbursementSchedule schedule,
            CancellationToken ct = default)
        {
            if (requestedAmount < _configuration.MinGrantAmount)
                throw new ArgumentOutOfRangeException(nameof(requestedAmount),
                    $"Requested amount must be at least {_configuration.MinGrantAmount} {currency}");

            if (requestedAmount > _configuration.MaxGrantAmount)
                throw new ArgumentOutOfRangeException(nameof(requestedAmount),
                    $"Requested amount cannot exceed {_configuration.MaxGrantAmount} {currency}");

            var seq = Interlocked.Increment(ref _grantSequence);
            var grantId = $"GRT-{grantType.ToString()[..4].ToUpper()}-{seq:D6}-{DateTime.UtcNow:yyyyMMdd}";

            var grant = new Grant
            {
                GrantId = grantId,
                GrantType = grantType,
                Title = title,
                Description = description,
                ApplicantId = applicantId,
                ApplicantName = applicantName,
                RequestedAmount = requestedAmount,
                Currency = currency,
                Status = GrantStatus.Draft,
                Segment = segment,
                DisbursementSchedule = schedule,
                CostOfCapitalRate = _configuration.DefaultCostOfCapitalRate,
                CostMethod = CostOfCapitalMethod.WeightedAverageCostOfCapital,
                ApplicationDate = DateTime.UtcNow,
                GenesisAnchorHash = ComputeAnchorHash(grantId, title)
            };

            _grants[grantId] = grant;

            _logger.LogInformation(
                "Created grant {GrantId} for {Applicant}: {Amount} {Currency} ({Type}/{Segment})",
                grantId, applicantName, requestedAmount, currency, grantType, segment);

            return Task.FromResult(grant);
        }

        public Task<Grant?> GetGrantAsync(
            string grantId,
            CancellationToken ct = default)
        {
            _grants.TryGetValue(grantId, out var grant);
            return Task.FromResult(grant);
        }

        public Task<List<Grant>> GetGrantsByStatusAsync(
            GrantStatus status,
            CancellationToken ct = default)
        {
            var results = _grants.Values
                .Where(g => g.Status == status)
                .OrderByDescending(g => g.ApplicationDate)
                .ToList();

            return Task.FromResult(results);
        }

        public Task<List<Grant>> GetGrantsBySegmentAsync(
            AllocationSegment segment,
            CancellationToken ct = default)
        {
            var results = _grants.Values
                .Where(g => g.Segment == segment)
                .OrderByDescending(g => g.ApplicationDate)
                .ToList();

            return Task.FromResult(results);
        }

        public Task<Grant> ApproveGrantAsync(
            string grantId,
            decimal approvedAmount,
            string approvedBy,
            CancellationToken ct = default)
        {
            if (!_grants.TryGetValue(grantId, out var grant))
                throw new InvalidOperationException($"Grant {grantId} not found");

            if (grant.Status != GrantStatus.Draft && grant.Status != GrantStatus.UnderReview)
                throw new InvalidOperationException(
                    $"Grant {grantId} cannot be approved in status {grant.Status}");

            if (approvedAmount > grant.RequestedAmount)
                throw new InvalidOperationException(
                    $"Approved amount ({approvedAmount}) cannot exceed requested amount ({grant.RequestedAmount})");

            grant.ApprovedAmount = approvedAmount;
            grant.Status = GrantStatus.Approved;
            grant.ApprovalDate = DateTime.UtcNow;
            grant.ApprovedBy = approvedBy;

            _logger.LogInformation(
                "Approved grant {GrantId}: {Amount} {Currency} by {ApprovedBy}",
                grantId, approvedAmount, grant.Currency, approvedBy);

            return Task.FromResult(grant);
        }

        public Task<Grant> UpdateGrantStatusAsync(
            string grantId,
            GrantStatus newStatus,
            CancellationToken ct = default)
        {
            if (!_grants.TryGetValue(grantId, out var grant))
                throw new InvalidOperationException($"Grant {grantId} not found");

            var previousStatus = grant.Status;
            grant.Status = newStatus;

            if (newStatus == GrantStatus.Completed)
                grant.CompletionDate = DateTime.UtcNow;

            _logger.LogInformation(
                "Updated grant {GrantId} status: {Previous} -> {New}",
                grantId, previousStatus, newStatus);

            return Task.FromResult(grant);
        }

        public Task<GrantMilestone> AddMilestoneAsync(
            string grantId,
            string title,
            string description,
            decimal allocatedAmount,
            DateTime? targetDate,
            List<string> deliverables,
            CancellationToken ct = default)
        {
            if (!_grants.TryGetValue(grantId, out var grant))
                throw new InvalidOperationException($"Grant {grantId} not found");

            if (grant.Milestones.Count >= _configuration.MaxMilestones)
                throw new InvalidOperationException(
                    $"Grant {grantId} has reached the maximum number of milestones ({_configuration.MaxMilestones})");

            var sequence = grant.Milestones.Count + 1;
            var milestoneId = $"{grantId}-MS-{sequence:D3}";

            var milestone = new GrantMilestone
            {
                MilestoneId = milestoneId,
                Title = title,
                Description = description,
                SequenceNumber = sequence,
                AllocatedAmount = allocatedAmount,
                TargetDate = targetDate,
                Deliverables = deliverables
            };

            grant.Milestones.Add(milestone);

            _logger.LogInformation(
                "Added milestone {MilestoneId} to grant {GrantId}: {Title} ({Amount} {Currency})",
                milestoneId, grantId, title, allocatedAmount, grant.Currency);

            return Task.FromResult(milestone);
        }

        public Task<GrantMilestone> CompleteMilestoneAsync(
            string grantId,
            string milestoneId,
            CancellationToken ct = default)
        {
            if (!_grants.TryGetValue(grantId, out var grant))
                throw new InvalidOperationException($"Grant {grantId} not found");

            var milestone = grant.Milestones.FirstOrDefault(m => m.MilestoneId == milestoneId)
                ?? throw new InvalidOperationException($"Milestone {milestoneId} not found in grant {grantId}");

            milestone.IsCompleted = true;
            milestone.CompletionPercentage = 100;
            milestone.CompletedDate = DateTime.UtcNow;

            _logger.LogInformation(
                "Completed milestone {MilestoneId} in grant {GrantId}",
                milestoneId, grantId);

            return Task.FromResult(milestone);
        }

        public Task<GrantDisbursement> RecordDisbursementAsync(
            string grantId,
            string milestoneId,
            decimal amount,
            string currency,
            string disbursedTo,
            string transactionReference,
            string approvedBy,
            CancellationToken ct = default)
        {
            if (!_grants.TryGetValue(grantId, out var grant))
                throw new InvalidOperationException($"Grant {grantId} not found");

            if (grant.Status != GrantStatus.Funded && grant.Status != GrantStatus.InProgress && grant.Status != GrantStatus.Approved)
                throw new InvalidOperationException(
                    $"Grant {grantId} cannot receive disbursements in status {grant.Status}");

            if (grant.Disbursements.Count >= _configuration.MaxDisbursementsPerGrant)
                throw new InvalidOperationException(
                    $"Grant {grantId} has reached the maximum number of disbursements");

            var totalDisbursed = grant.Disbursements.Sum(d => d.Amount) + amount;
            if (totalDisbursed > grant.ApprovedAmount)
                throw new InvalidOperationException(
                    $"Disbursement of {amount} would exceed approved amount ({grant.ApprovedAmount}). Already disbursed: {totalDisbursed - amount}");

            var disbursementId = $"{grantId}-DSB-{grant.Disbursements.Count + 1:D3}";

            var disbursement = new GrantDisbursement
            {
                DisbursementId = disbursementId,
                GrantId = grantId,
                MilestoneId = milestoneId,
                Amount = amount,
                Currency = currency,
                DisbursedAt = DateTime.UtcNow,
                DisbursedTo = disbursedTo,
                TransactionReference = transactionReference,
                ApprovedBy = approvedBy
            };

            grant.Disbursements.Add(disbursement);

            if (grant.Status == GrantStatus.Approved)
                grant.Status = GrantStatus.InProgress;

            _logger.LogInformation(
                "Recorded disbursement {DisbursementId} for grant {GrantId}: {Amount} {Currency} to {DisbursedTo}",
                disbursementId, grantId, amount, currency, disbursedTo);

            return Task.FromResult(disbursement);
        }

        public GrantEngineConfiguration GetConfiguration()
        {
            return _configuration;
        }

        public Task UpdateConfigurationAsync(
            GrantEngineConfiguration configuration,
            CancellationToken ct = default)
        {
            _configuration = configuration;

            _logger.LogInformation(
                "Updated grant engine configuration: Max={Max}, Min={Min}, DefaultRate={Rate}%",
                configuration.MaxGrantAmount, configuration.MinGrantAmount,
                configuration.DefaultCostOfCapitalRate * 100);

            return Task.CompletedTask;
        }

        private string ComputeAnchorHash(string identifier, string content)
        {
            using var sha256 = SHA256.Create();
            var data = $"{identifier}|{content}|KORENET_GRANT_V7";
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
            return Convert.ToHexString(hash);
        }
    }
}
