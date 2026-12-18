using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using KoreNet.Territorial.Models;

namespace KoreNet.Territorial.Engines
{
    public interface IRecognitionEscalationEngine
    {
        Task<RecognitionEscalationPlan> GenerateEscalationPlanAsync(
            DateTime baselineDate,
            CancellationToken ct = default);

        Task<RecognitionEscalationPlan?> GetCurrentPlanAsync(
            CancellationToken ct = default);

        Task<RecognitionMilestone> UpdateMilestoneStatusAsync(
            string milestoneId,
            RecognitionStatus status,
            double completionPercentage,
            CancellationToken ct = default);

        Task<List<RecognitionMilestone>> GetMilestonesByPhaseAsync(
            RecognitionPhase phase,
            CancellationToken ct = default);

        Task<RecognitionPhase> GetCurrentPhaseAsync(
            CancellationToken ct = default);
    }

    public class RecognitionEscalationEngine : IRecognitionEscalationEngine
    {
        private readonly ILogger<RecognitionEscalationEngine> _logger;
        private RecognitionEscalationPlan? _currentPlan;

        private static readonly List<DiplomaticPrinciple> _governingPrinciples = new()
        {
            DiplomaticPrinciple.NonMilitarization,
            DiplomaticPrinciple.HostLawSupremacy,
            DiplomaticPrinciple.VoluntaryJurisdiction,
            DiplomaticPrinciple.DigitalCitizenshipClarity,
            DiplomaticPrinciple.TransparencyObligation,
            DiplomaticPrinciple.PeacefulCoexistence,
            DiplomaticPrinciple.MutualBenefit,
            DiplomaticPrinciple.SovereignEquality,
            DiplomaticPrinciple.NonInterference,
            DiplomaticPrinciple.GoodFaith
        };

        public RecognitionEscalationEngine(ILogger<RecognitionEscalationEngine> logger)
        {
            _logger = logger;
            _logger.LogInformation("RecognitionEscalationEngine initialized - 20-year structured model");
        }

        public Task<RecognitionEscalationPlan> GenerateEscalationPlanAsync(
            DateTime baselineDate,
            CancellationToken ct = default)
        {
            var planId = $"REC-PLAN-{baselineDate:yyyyMMdd}-{ComputeShortHash(baselineDate.ToString("O"))}";

            var milestones = GenerateMilestones(baselineDate);

            _currentPlan = new RecognitionEscalationPlan
            {
                PlanId = planId,
                PlanName = "Kore Nation 20-Year Recognition Escalation Framework",
                TotalDurationYears = 20,
                BaselineDate = baselineDate,
                Milestones = milestones,
                GoverningPrinciples = new List<DiplomaticPrinciple>(_governingPrinciples),
                GenesisAnchorHash = ComputeAnchorHash(planId, "RECOGNITION_ESCALATION_PLAN"),
                CreatedAt = DateTime.UtcNow
            };

            _logger.LogInformation(
                "Generated 20-year recognition escalation plan {PlanId} with {Count} milestones from baseline {Baseline}",
                planId, milestones.Count, baselineDate.ToString("yyyy-MM-dd"));

            return Task.FromResult(_currentPlan);
        }

        public Task<RecognitionEscalationPlan?> GetCurrentPlanAsync(
            CancellationToken ct = default)
        {
            return Task.FromResult(_currentPlan);
        }

        public Task<RecognitionMilestone> UpdateMilestoneStatusAsync(
            string milestoneId,
            RecognitionStatus status,
            double completionPercentage,
            CancellationToken ct = default)
        {
            if (_currentPlan == null)
                throw new InvalidOperationException("No escalation plan has been generated");

            var milestone = _currentPlan.Milestones.FirstOrDefault(m => m.MilestoneId == milestoneId)
                ?? throw new InvalidOperationException($"Milestone {milestoneId} not found");

            milestone.Status = status;
            milestone.CompletionPercentage = Math.Clamp(completionPercentage, 0, 100);

            if (status == RecognitionStatus.Achieved)
                milestone.CompletedDate = DateTime.UtcNow;

            _logger.LogInformation(
                "Updated milestone {MilestoneId} to {Status} ({Completion}%)",
                milestoneId, status, completionPercentage);

            return Task.FromResult(milestone);
        }

        public Task<List<RecognitionMilestone>> GetMilestonesByPhaseAsync(
            RecognitionPhase phase,
            CancellationToken ct = default)
        {
            if (_currentPlan == null)
                return Task.FromResult(new List<RecognitionMilestone>());

            var milestones = _currentPlan.Milestones
                .Where(m => m.Phase == phase)
                .OrderBy(m => m.TargetYearOffset)
                .ToList();

            return Task.FromResult(milestones);
        }

        public Task<RecognitionPhase> GetCurrentPhaseAsync(
            CancellationToken ct = default)
        {
            if (_currentPlan == null)
                return Task.FromResult(RecognitionPhase.Phase1_InternalFormation);

            var latestAchieved = _currentPlan.Milestones
                .Where(m => m.Status == RecognitionStatus.Achieved)
                .OrderByDescending(m => m.Phase)
                .FirstOrDefault();

            if (latestAchieved == null)
                return Task.FromResult(RecognitionPhase.Phase1_InternalFormation);

            return Task.FromResult(latestAchieved.Phase);
        }

        private List<RecognitionMilestone> GenerateMilestones(DateTime baseline)
        {
            var milestones = new List<RecognitionMilestone>();
            var seq = 0;

            milestones.AddRange(CreatePhase1Milestones(baseline, ref seq));
            milestones.AddRange(CreatePhase2Milestones(baseline, ref seq));
            milestones.AddRange(CreatePhase3Milestones(baseline, ref seq));
            milestones.AddRange(CreatePhase4Milestones(baseline, ref seq));
            milestones.AddRange(CreatePhase5Milestones(baseline, ref seq));
            milestones.AddRange(CreatePhase6Milestones(baseline, ref seq));
            milestones.AddRange(CreatePhase7Milestones(baseline, ref seq));
            milestones.AddRange(CreatePhase8Milestones(baseline, ref seq));

            return milestones;
        }

        private List<RecognitionMilestone> CreatePhase1Milestones(DateTime baseline, ref int seq)
        {
            return new List<RecognitionMilestone>
            {
                CreateMilestone(ref seq, RecognitionPhase.Phase1_InternalFormation,
                    "Constitutional Ratification",
                    "Ratify digital constitution and governance framework",
                    new List<string> { "Draft constitutional articles", "Conduct internal referendum", "Publish constitutional text" },
                    new List<string> { "Ratified constitutional document", "Genesis anchor hash", "Public record" },
                    0, 6, baseline),

                CreateMilestone(ref seq, RecognitionPhase.Phase1_InternalFormation,
                    "Governance Infrastructure Deployment",
                    "Deploy sovereign-grade digital governance infrastructure",
                    new List<string> { "Deploy KoreNet sovereign modules", "Activate monetary guardrails", "Enable amendment engine" },
                    new List<string> { "Production governance system", "Audit trail", "Compliance report" },
                    0, 12, baseline),

                CreateMilestone(ref seq, RecognitionPhase.Phase1_InternalFormation,
                    "Digital Citizenship Framework",
                    "Establish voluntary digital citizenship with clear non-territorial scope",
                    new List<string> { "Define citizenship criteria", "Build identity system", "Publish citizenship charter clarifying digital-only scope" },
                    new List<string> { "Citizenship charter", "Identity system", "Public documentation" },
                    1, 6, baseline)
            };
        }

        private List<RecognitionMilestone> CreatePhase2Milestones(DateTime baseline, ref int seq)
        {
            return new List<RecognitionMilestone>
            {
                CreateMilestone(ref seq, RecognitionPhase.Phase2_LegalEntity,
                    "Legal Entity Incorporation",
                    "Incorporate legal entities in key jurisdictions for operational capacity",
                    new List<string> { "Select incorporation jurisdictions", "Engage legal counsel", "File incorporation documents" },
                    new List<string> { "Certificate of incorporation", "Legal opinion", "Regulatory filings" },
                    1, 12, baseline),

                CreateMilestone(ref seq, RecognitionPhase.Phase2_LegalEntity,
                    "Regulatory Compliance Framework",
                    "Establish compliance with host jurisdiction regulations",
                    new List<string> { "Map applicable regulations", "Implement compliance controls", "Engage regulators" },
                    new List<string> { "Compliance matrix", "Regulatory correspondence", "Compliance audit report" },
                    2, 12, baseline)
            };
        }

        private List<RecognitionMilestone> CreatePhase3Milestones(DateTime baseline, ref int seq)
        {
            return new List<RecognitionMilestone>
            {
                CreateMilestone(ref seq, RecognitionPhase.Phase3_EconomicPresence,
                    "Economic Activity Establishment",
                    "Establish measurable economic presence and contribution in host jurisdictions",
                    new List<string> { "Launch commercial operations", "Create employment", "Generate tax revenue in host jurisdictions" },
                    new List<string> { "Economic impact report", "Employment records", "Tax compliance certificates" },
                    3, 24, baseline),

                CreateMilestone(ref seq, RecognitionPhase.Phase3_EconomicPresence,
                    "Financial Infrastructure Maturation",
                    "Achieve production-grade financial infrastructure with regulatory oversight",
                    new List<string> { "Obtain necessary licenses", "Pass regulatory audits", "Establish banking relationships" },
                    new List<string> { "License certificates", "Audit reports", "Banking agreements" },
                    3, 24, baseline)
            };
        }

        private List<RecognitionMilestone> CreatePhase4Milestones(DateTime baseline, ref int seq)
        {
            return new List<RecognitionMilestone>
            {
                CreateMilestone(ref seq, RecognitionPhase.Phase4_BilateralOutreach,
                    "Diplomatic Outreach Program",
                    "Initiate bilateral engagement with sovereign states on specific cooperation areas",
                    new List<string> { "Identify target partners", "Prepare bilateral treaty templates", "Begin diplomatic engagement" },
                    new List<string> { "Outreach program plan", "Treaty templates", "Engagement records" },
                    5, 36, baseline),

                CreateMilestone(ref seq, RecognitionPhase.Phase4_BilateralOutreach,
                    "First Bilateral Agreements",
                    "Execute initial bilateral cooperation agreements in non-territorial domains",
                    new List<string> { "Negotiate terms", "Legal review", "Execute agreements" },
                    new List<string> { "Signed agreements", "Legal opinions", "Public announcements" },
                    7, 24, baseline)
            };
        }

        private List<RecognitionMilestone> CreatePhase5Milestones(DateTime baseline, ref int seq)
        {
            return new List<RecognitionMilestone>
            {
                CreateMilestone(ref seq, RecognitionPhase.Phase5_ObserverStatus,
                    "International Organization Engagement",
                    "Seek observer or associate status in relevant international organizations",
                    new List<string> { "Identify target organizations", "Prepare applications", "Build sponsor relationships" },
                    new List<string> { "Applications submitted", "Sponsor endorsements", "Status updates" },
                    10, 36, baseline)
            };
        }

        private List<RecognitionMilestone> CreatePhase6Milestones(DateTime baseline, ref int seq)
        {
            return new List<RecognitionMilestone>
            {
                CreateMilestone(ref seq, RecognitionPhase.Phase6_LimitedRecognition,
                    "Limited State Recognition",
                    "Achieve limited recognition from a subset of sovereign states",
                    new List<string> { "Strengthen bilateral relationships", "Demonstrate governance maturity", "Meet recognition criteria" },
                    new List<string> { "Recognition declarations", "Bilateral treaty portfolio", "Governance maturity assessment" },
                    13, 36, baseline)
            };
        }

        private List<RecognitionMilestone> CreatePhase7Milestones(DateTime baseline, ref int seq)
        {
            return new List<RecognitionMilestone>
            {
                CreateMilestone(ref seq, RecognitionPhase.Phase7_BroadRecognition,
                    "Broad International Recognition",
                    "Achieve recognition from a significant number of sovereign states",
                    new List<string> { "Expand bilateral network", "Demonstrate sustained economic value", "Maintain compliance track record" },
                    new List<string> { "Recognition portfolio", "Economic contribution reports", "Compliance history" },
                    16, 36, baseline)
            };
        }

        private List<RecognitionMilestone> CreatePhase8Milestones(DateTime baseline, ref int seq)
        {
            return new List<RecognitionMilestone>
            {
                CreateMilestone(ref seq, RecognitionPhase.Phase8_FullRecognition,
                    "Full International Recognition",
                    "Achieve full recognition and participation in the international community",
                    new List<string> { "Meet all recognition criteria", "UN engagement", "Full treaty network" },
                    new List<string> { "Full recognition status", "International organization membership", "Comprehensive treaty network" },
                    18, 24, baseline)
            };
        }

        private RecognitionMilestone CreateMilestone(
            ref int seq,
            RecognitionPhase phase,
            string title,
            string description,
            List<string> objectives,
            List<string> deliverables,
            int yearOffset,
            int durationMonths,
            DateTime baseline)
        {
            seq++;
            var milestoneId = $"REC-MS-{phase.ToString().Split('_')[0]}-{seq:D3}";

            return new RecognitionMilestone
            {
                MilestoneId = milestoneId,
                Phase = phase,
                Title = title,
                Description = description,
                Objectives = objectives,
                Deliverables = deliverables,
                TargetYearOffset = yearOffset,
                DurationMonths = durationMonths,
                Status = RecognitionStatus.NotInitiated,
                TargetDate = baseline.AddYears(yearOffset),
                GenesisAnchorHash = ComputeAnchorHash(milestoneId, title)
            };
        }

        private string ComputeAnchorHash(string identifier, string content)
        {
            using var sha256 = SHA256.Create();
            var data = $"{identifier}|{content}|KORENET_RECOGNITION_ESCALATION_V7";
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
