using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using KoreNet.Sovereign.Models;

namespace KoreNet.Sovereign.Engines
{
    public interface IAmendmentEngine
    {
        Task<AmendmentProposal> ProposeAmendmentAsync(
            string targetArticleId,
            string proposedChange,
            string rationale,
            string proposedBy,
            int totalEligibleVoters,
            double supermajorityThreshold,
            CancellationToken ct = default);

        Task<AmendmentProposal?> GetProposalAsync(
            string proposalId,
            CancellationToken ct = default);

        Task<AmendmentProposal> CastVoteAsync(
            string proposalId,
            bool voteFor,
            string voterId,
            CancellationToken ct = default);

        Task<AmendmentProposal> ResolveProposalAsync(
            string proposalId,
            CancellationToken ct = default);

        Task<List<AmendmentProposal>> GetPendingProposalsAsync(
            CancellationToken ct = default);

        Task<List<AmendmentProposal>> GetProposalHistoryAsync(
            CancellationToken ct = default);
    }

    public class AmendmentEngine : IAmendmentEngine
    {
        private readonly ILogger<AmendmentEngine> _logger;
        private readonly ConcurrentDictionary<string, AmendmentProposal> _proposals;
        private readonly ConcurrentDictionary<string, HashSet<string>> _voterRecords;

        public AmendmentEngine(ILogger<AmendmentEngine> logger)
        {
            _logger = logger;
            _proposals = new ConcurrentDictionary<string, AmendmentProposal>();
            _voterRecords = new ConcurrentDictionary<string, HashSet<string>>();

            _logger.LogInformation("AmendmentEngine initialized - Supermajority governance active");
        }

        public Task<AmendmentProposal> ProposeAmendmentAsync(
            string targetArticleId,
            string proposedChange,
            string rationale,
            string proposedBy,
            int totalEligibleVoters,
            double supermajorityThreshold,
            CancellationToken ct = default)
        {
            if (supermajorityThreshold < 0.5 || supermajorityThreshold > 1.0)
                throw new ArgumentOutOfRangeException(nameof(supermajorityThreshold),
                    "Supermajority threshold must be between 0.5 and 1.0");

            if (totalEligibleVoters < 1)
                throw new ArgumentOutOfRangeException(nameof(totalEligibleVoters),
                    "Total eligible voters must be at least 1");

            var proposalId = $"AMEND-{DateTime.UtcNow:yyyyMMddHHmmss}-{ComputeShortHash(targetArticleId + proposedChange)}";

            var proposal = new AmendmentProposal
            {
                ProposalId = proposalId,
                TargetArticleId = targetArticleId,
                ProposedChange = proposedChange,
                Rationale = rationale,
                ProposedBy = proposedBy,
                ProposedAt = DateTime.UtcNow,
                TotalEligibleVoters = totalEligibleVoters,
                SupermajorityThreshold = supermajorityThreshold,
                Outcome = AmendmentVoteOutcome.Pending,
                GenesisAnchorHash = ComputeAnchorHash(proposalId, proposedChange)
            };

            _proposals[proposalId] = proposal;
            _voterRecords[proposalId] = new HashSet<string>();

            _logger.LogInformation(
                "Amendment proposed: {ProposalId} targeting {TargetArticleId} by {ProposedBy} (threshold: {Threshold})",
                proposalId, targetArticleId, proposedBy, supermajorityThreshold);

            return Task.FromResult(proposal);
        }

        public Task<AmendmentProposal?> GetProposalAsync(
            string proposalId,
            CancellationToken ct = default)
        {
            _proposals.TryGetValue(proposalId, out var proposal);
            return Task.FromResult(proposal);
        }

        public Task<AmendmentProposal> CastVoteAsync(
            string proposalId,
            bool voteFor,
            string voterId,
            CancellationToken ct = default)
        {
            if (!_proposals.TryGetValue(proposalId, out var proposal))
                throw new InvalidOperationException($"Proposal {proposalId} not found");

            if (proposal.Outcome != AmendmentVoteOutcome.Pending)
                throw new InvalidOperationException($"Proposal {proposalId} is already resolved with outcome {proposal.Outcome}");

            if (!_voterRecords.TryGetValue(proposalId, out var voters))
                throw new InvalidOperationException($"Voter records for proposal {proposalId} not found");

            if (!voters.Add(voterId))
                throw new InvalidOperationException($"Voter {voterId} has already cast a vote on proposal {proposalId}");

            if (voteFor)
                proposal.VotesFor++;
            else
                proposal.VotesAgainst++;

            _logger.LogInformation(
                "Vote cast on {ProposalId} by {VoterId}: {Vote} (For: {For}, Against: {Against})",
                proposalId, voterId, voteFor ? "FOR" : "AGAINST",
                proposal.VotesFor, proposal.VotesAgainst);

            return Task.FromResult(proposal);
        }

        public Task<AmendmentProposal> ResolveProposalAsync(
            string proposalId,
            CancellationToken ct = default)
        {
            if (!_proposals.TryGetValue(proposalId, out var proposal))
                throw new InvalidOperationException($"Proposal {proposalId} not found");

            if (proposal.Outcome != AmendmentVoteOutcome.Pending)
                throw new InvalidOperationException($"Proposal {proposalId} is already resolved");

            var totalVotesCast = proposal.VotesFor + proposal.VotesAgainst;
            var requiredVotes = (int)Math.Ceiling(proposal.TotalEligibleVoters * proposal.SupermajorityThreshold);

            if (proposal.VotesFor >= requiredVotes)
            {
                proposal.Outcome = AmendmentVoteOutcome.Approved;
            }
            else if (proposal.VotesAgainst > proposal.TotalEligibleVoters - requiredVotes)
            {
                proposal.Outcome = AmendmentVoteOutcome.Rejected;
            }
            else if (totalVotesCast >= proposal.TotalEligibleVoters)
            {
                proposal.Outcome = proposal.VotesFor >= requiredVotes
                    ? AmendmentVoteOutcome.Approved
                    : AmendmentVoteOutcome.Rejected;
            }
            else
            {
                _logger.LogInformation(
                    "Proposal {ProposalId} cannot be resolved yet: {Cast}/{Total} votes cast, {Required} required for supermajority",
                    proposalId, totalVotesCast, proposal.TotalEligibleVoters, requiredVotes);
                return Task.FromResult(proposal);
            }

            proposal.ResolvedAt = DateTime.UtcNow;

            _logger.LogInformation(
                "Proposal {ProposalId} resolved: {Outcome} (For: {For}, Against: {Against}, Required: {Required})",
                proposalId, proposal.Outcome, proposal.VotesFor, proposal.VotesAgainst, requiredVotes);

            return Task.FromResult(proposal);
        }

        public Task<List<AmendmentProposal>> GetPendingProposalsAsync(
            CancellationToken ct = default)
        {
            var results = _proposals.Values
                .Where(p => p.Outcome == AmendmentVoteOutcome.Pending)
                .OrderBy(p => p.ProposedAt)
                .ToList();

            return Task.FromResult(results);
        }

        public Task<List<AmendmentProposal>> GetProposalHistoryAsync(
            CancellationToken ct = default)
        {
            var results = _proposals.Values
                .OrderByDescending(p => p.ProposedAt)
                .ToList();

            return Task.FromResult(results);
        }

        private string ComputeAnchorHash(string identifier, string content)
        {
            using var sha256 = SHA256.Create();
            var data = $"{identifier}|{content}|KORENET_AMENDMENT_V7";
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
            return Convert.ToHexString(hash);
        }

        private string ComputeShortHash(string input)
        {
            using var sha256 = SHA256.Create();
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(hash)[..12].ToUpper();
        }
    }
}
