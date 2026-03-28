using System;
using System.Collections.Concurrent;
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
    public interface ITerritorialEngine
    {
        Task<AcquisitionPathway> RegisterPathwayAsync(
            AcquisitionPathwayType pathwayType,
            string name,
            string description,
            string targetJurisdiction,
            string legalFramework,
            List<string> prerequisites,
            CancellationToken ct = default);

        Task<AcquisitionPathway?> GetPathwayAsync(
            string pathwayId,
            CancellationToken ct = default);

        Task<List<AcquisitionPathway>> GetAllPathwaysAsync(
            CancellationToken ct = default);

        Task<TerritorialValidationResult> ValidatePathwayAsync(
            AcquisitionPathway pathway,
            CancellationToken ct = default);

        Task<ConflictOfLawRule> RegisterConflictRuleAsync(
            string primaryJurisdiction,
            string secondaryJurisdiction,
            ConflictResolutionMethod method,
            string description,
            int priorityOrder,
            CancellationToken ct = default);

        Task<List<ConflictOfLawRule>> GetConflictRulesAsync(
            string jurisdiction,
            CancellationToken ct = default);

        Task<ConflictOfLawRule?> ResolveConflictAsync(
            string primaryJurisdiction,
            string secondaryJurisdiction,
            CancellationToken ct = default);
    }

    public class TerritorialEngine : ITerritorialEngine
    {
        private readonly ILogger<TerritorialEngine> _logger;
        private readonly ConcurrentDictionary<string, AcquisitionPathway> _pathways;
        private readonly ConcurrentDictionary<string, ConflictOfLawRule> _conflictRules;

        public TerritorialEngine(ILogger<TerritorialEngine> logger)
        {
            _logger = logger;
            _pathways = new ConcurrentDictionary<string, AcquisitionPathway>();
            _conflictRules = new ConcurrentDictionary<string, ConflictOfLawRule>();

            InitializeDefaultConflictRules();

            _logger.LogInformation("TerritorialEngine initialized - Version 7777.7.7");
        }

        public Task<AcquisitionPathway> RegisterPathwayAsync(
            AcquisitionPathwayType pathwayType,
            string name,
            string description,
            string targetJurisdiction,
            string legalFramework,
            List<string> prerequisites,
            CancellationToken ct = default)
        {
            var pathwayId = $"TERR-{pathwayType.ToString()[..4].ToUpper()}-{DateTime.UtcNow:yyyyMMddHHmmss}-{ComputeShortHash(name)}";

            var pathway = new AcquisitionPathway
            {
                PathwayId = pathwayId,
                PathwayType = pathwayType,
                Name = name,
                Description = description,
                TargetJurisdiction = targetJurisdiction,
                LegalFramework = legalFramework,
                Prerequisites = prerequisites,
                RequiresHostConsent = true,
                IsUnilateral = false,
                CreatedAt = DateTime.UtcNow,
                GenesisAnchorHash = ComputeAnchorHash(pathwayId, name)
            };

            _pathways[pathwayId] = pathway;

            _logger.LogInformation(
                "Registered territorial pathway {PathwayId} ({PathwayType}) targeting {Jurisdiction}",
                pathwayId, pathwayType, targetJurisdiction);

            return Task.FromResult(pathway);
        }

        public Task<AcquisitionPathway?> GetPathwayAsync(
            string pathwayId,
            CancellationToken ct = default)
        {
            _pathways.TryGetValue(pathwayId, out var pathway);
            return Task.FromResult(pathway);
        }

        public Task<List<AcquisitionPathway>> GetAllPathwaysAsync(
            CancellationToken ct = default)
        {
            return Task.FromResult(_pathways.Values.OrderBy(p => p.CreatedAt).ToList());
        }

        public Task<TerritorialValidationResult> ValidatePathwayAsync(
            AcquisitionPathway pathway,
            CancellationToken ct = default)
        {
            var result = new TerritorialValidationResult
            {
                IsValid = true,
                PathwayId = pathway.PathwayId,
                ValidatedAt = DateTime.UtcNow
            };

            if (pathway.IsUnilateral)
            {
                result.IsValid = false;
                result.ContainsUnilateralClaim = true;
                result.Violations.Add(
                    "UNILATERAL_CLAIM: No unilateral territorial claim is permitted in the system. " +
                    "All territorial acquisition must proceed through lawful, consensual pathways.");
            }

            if (!pathway.RequiresHostConsent)
            {
                result.Warnings.Add(
                    "HOST_CONSENT: Pathway does not require host jurisdiction consent. " +
                    "This may conflict with the Host Law Supremacy acknowledgment.");
            }

            if (string.IsNullOrEmpty(pathway.LegalFramework))
            {
                result.Warnings.Add(
                    "LEGAL_FRAMEWORK: No legal framework specified. " +
                    "All pathways should reference applicable legal frameworks.");
            }

            if (pathway.Prerequisites.Count == 0)
            {
                result.Warnings.Add(
                    "PREREQUISITES: No prerequisites defined. " +
                    "Territorial pathways should specify regulatory and legal prerequisites.");
            }

            return Task.FromResult(result);
        }

        public Task<ConflictOfLawRule> RegisterConflictRuleAsync(
            string primaryJurisdiction,
            string secondaryJurisdiction,
            ConflictResolutionMethod method,
            string description,
            int priorityOrder,
            CancellationToken ct = default)
        {
            var ruleId = $"CLR-{primaryJurisdiction}-{secondaryJurisdiction}-{priorityOrder:D3}";

            var rule = new ConflictOfLawRule
            {
                RuleId = ruleId,
                PrimaryJurisdiction = primaryJurisdiction,
                SecondaryJurisdiction = secondaryJurisdiction,
                ResolutionMethod = method,
                Description = description,
                PriorityOrder = priorityOrder,
                HostLawPrevails = method == ConflictResolutionMethod.HostLawPrevails,
                EffectiveFrom = DateTime.UtcNow,
                GenesisAnchorHash = ComputeAnchorHash(ruleId, description)
            };

            _conflictRules[ruleId] = rule;

            _logger.LogInformation(
                "Registered conflict-of-law rule {RuleId}: {Primary} vs {Secondary} -> {Method}",
                ruleId, primaryJurisdiction, secondaryJurisdiction, method);

            return Task.FromResult(rule);
        }

        public Task<List<ConflictOfLawRule>> GetConflictRulesAsync(
            string jurisdiction,
            CancellationToken ct = default)
        {
            var rules = _conflictRules.Values
                .Where(r => r.PrimaryJurisdiction == jurisdiction || r.SecondaryJurisdiction == jurisdiction)
                .OrderBy(r => r.PriorityOrder)
                .ToList();

            return Task.FromResult(rules);
        }

        public Task<ConflictOfLawRule?> ResolveConflictAsync(
            string primaryJurisdiction,
            string secondaryJurisdiction,
            CancellationToken ct = default)
        {
            var rule = _conflictRules.Values
                .Where(r =>
                    (r.PrimaryJurisdiction == primaryJurisdiction && r.SecondaryJurisdiction == secondaryJurisdiction) ||
                    (r.PrimaryJurisdiction == secondaryJurisdiction && r.SecondaryJurisdiction == primaryJurisdiction))
                .OrderBy(r => r.PriorityOrder)
                .FirstOrDefault();

            if (rule == null)
            {
                rule = _conflictRules.Values
                    .FirstOrDefault(r => r.PrimaryJurisdiction == "DEFAULT" && r.ResolutionMethod == ConflictResolutionMethod.HostLawPrevails);
            }

            return Task.FromResult(rule);
        }

        private void InitializeDefaultConflictRules()
        {
            var defaults = new[]
            {
                ("HOST", "KORE", ConflictResolutionMethod.HostLawPrevails, 1,
                    "Host jurisdiction law prevails over Kore Nation internal rules in all cases of direct conflict"),

                ("INTERNATIONAL", "KORE", ConflictResolutionMethod.InternationalArbitration, 2,
                    "International law disputes resolved through arbitration under UNCITRAL or ICC rules"),

                ("TREATY", "KORE", ConflictResolutionMethod.TreatyProvisionApplies, 3,
                    "Where a bilateral treaty exists, treaty provisions govern the specific subject matter"),

                ("DEFAULT", "KORE", ConflictResolutionMethod.HostLawPrevails, 10,
                    "Default rule: host jurisdiction law prevails in absence of specific treaty or agreement")
            };

            foreach (var (primary, secondary, method, priority, description) in defaults)
            {
                var ruleId = $"CLR-{primary}-{secondary}-{priority:D3}";
                _conflictRules[ruleId] = new ConflictOfLawRule
                {
                    RuleId = ruleId,
                    PrimaryJurisdiction = primary,
                    SecondaryJurisdiction = secondary,
                    ResolutionMethod = method,
                    Description = description,
                    PriorityOrder = priority,
                    HostLawPrevails = method == ConflictResolutionMethod.HostLawPrevails,
                    EffectiveFrom = DateTime.UtcNow,
                    GenesisAnchorHash = ComputeAnchorHash(ruleId, description)
                };
            }
        }

        private string ComputeAnchorHash(string identifier, string content)
        {
            using var sha256 = SHA256.Create();
            var data = $"{identifier}|{content}|KORENET_TERRITORIAL_V7";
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
