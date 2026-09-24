using System;
using System.Collections.Generic;

namespace Sentinel.Core.Models
{
    public class GovernanceFramework
    {
        public string FrameworkId { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public string Version { get; set; } = string.Empty;
        public Dictionary<string, GovernanceArticle> Articles { get; set; } = new();
        public double ComplianceThreshold { get; set; }
        public bool IsActive { get; set; }
    }

    public class GovernanceArticle
    {
        public string ArticleId { get; set; } = string.Empty;
        public string Title { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public double ComplianceWeight { get; set; }
        public List<string> RequiredCriteria { get; set; } = new();
    }

    public class GovernanceValidationRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public List<string> Frameworks { get; set; } = new();
        public Dictionary<string, object> ComplianceData { get; set; } = new();
    }

    public class GovernanceValidationResult
    {
        public string ValidationId { get; set; } = string.Empty;
        public bool IsCompliant { get; set; }
        public double ComplianceScore { get; set; }
        public Dictionary<string, FrameworkValidationResult> FrameworkResults { get; set; } = new();
        public List<string> Recommendations { get; set; } = new();
        public bool SniffSniffValidated { get; set; }
        public DateTime ValidationTimestamp { get; set; }
    }

    public class FrameworkValidationResult
    {
        public string FrameworkId { get; set; } = string.Empty;
        public double ComplianceScore { get; set; }
        public bool IsCompliant { get; set; }
        public Dictionary<string, ArticleValidationResult> ArticleResults { get; set; } = new();
        public DateTime ValidationTimestamp { get; set; }
    }

    public class ArticleValidationResult
    {
        public string ArticleId { get; set; } = string.Empty;
        public double Score { get; set; }
        public bool IsCompliant { get; set; }
        public double Weight { get; set; }
    }

    public class GovernanceProposal
    {
        public string ProposalId { get; set; } = string.Empty;
        public string SubmitterId { get; set; } = string.Empty;
        public string Title { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public ProposalType Type { get; set; }
        public ProposalStatus Status { get; set; }
        public DateTime SubmissionDate { get; set; }
        public DateTime VotingDeadline { get; set; }
        public List<Vote> Votes { get; set; } = new();
    }

    public class Vote
    {
        public string VoteId { get; set; } = string.Empty;
        public string ProposalId { get; set; } = string.Empty;
        public string VoterId { get; set; } = string.Empty;
        public VoteType VoteType { get; set; }
        public double StakeWeight { get; set; }
        public DateTime Timestamp { get; set; }
        public bool IsFlagged { get; set; }
    }

    public class VotingRequest
    {
        public string ProposalId { get; set; } = string.Empty;
        public string VoterId { get; set; } = string.Empty;
        public VoteType VoteType { get; set; }
        public double StakeWeight { get; set; }
    }

    public class VotingResult
    {
        public bool Success { get; set; }
        public string VoteId { get; set; } = string.Empty;
        public ProposalVotingResult? CurrentResults { get; set; }
        public string Message { get; set; } = string.Empty;
    }

    public class ProposalVotingResult
    {
        public int TotalVotes { get; set; }
        public double TotalStake { get; set; }
        public double ApprovalPercentage { get; set; }
        public bool IsApproved { get; set; }
        public int ApproveVotes { get; set; }
        public int RejectVotes { get; set; }
    }

    public class ComplianceRecord
    {
        public string RecordId { get; set; } = string.Empty;
        public string EntityId { get; set; } = string.Empty;
        public DateTime ValidationTimestamp { get; set; }
        public bool OverallCompliance { get; set; }
        public double ComplianceScore { get; set; }
        public Dictionary<string, FrameworkValidationResult> FrameworkResults { get; set; } = new();
        public bool SniffSniffValidated { get; set; }
    }

    public class ComplianceReport
    {
        public string ReportId { get; set; } = string.Empty;
        public string Jurisdiction { get; set; } = string.Empty;
        public DateTime GenerationDate { get; set; }
        public int TotalValidations { get; set; }
        public int CompliantValidations { get; set; }
        public double OverallComplianceRate { get; set; }
        public double AverageComplianceScore { get; set; }
        public Dictionary<string, FrameworkComplianceStats> FrameworkBreakdown { get; set; } = new();
        public List<string> Recommendations { get; set; } = new();
    }

    public class FrameworkComplianceStats
    {
        public int TotalValidations { get; set; }
        public int CompliantValidations { get; set; }
        public double AverageScore { get; set; }
        public double ComplianceRate { get; set; }
    }

    public enum ProposalType
    {
        PolicyChange,
        ResourceAllocation,
        ComplianceUpdate,
        FrameworkAmendment
    }

    public enum ProposalStatus
    {
        Active,
        UnderReview,
        Approved,
        Rejected,
        Expired
    }

    public enum VoteType
    {
        Approve,
        Reject,
        Abstain
    }

    public class TriggerAnalysisRequest
    {
        public Guid TriggerId { get; set; }
        public System.Text.Json.JsonElement Data { get; set; }
        public string TriggerType { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    }
}
