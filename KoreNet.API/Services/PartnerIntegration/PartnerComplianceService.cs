using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.PartnerIntegration;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Services;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Services.PartnerIntegration
{
    public interface IPartnerComplianceService
    {
        Task InitializeFrameworkMappingsAsync(string partnerId);
        Task<List<PartnerComplianceMappingEntity>> GetComplianceStatusAsync(string partnerId);
        Task<ComplianceSummary> GetComplianceSummaryAsync(string partnerId);
        Task UpdateControlStatusAsync(string mappingId, string status, List<string> evidence);
    }

    public class ComplianceSummary
    {
        public decimal OverallScore { get; set; }
        public List<FrameworkSummary> Frameworks { get; set; } = new();
    }

    public class FrameworkSummary
    {
        public string Framework { get; set; } = string.Empty;
        public int TotalControls { get; set; }
        public int Compliant { get; set; }
        public int Pending { get; set; }
        public int NonCompliant { get; set; }
        public decimal CompliancePercentage { get; set; }
    }

    public class PartnerComplianceService : IPartnerComplianceService
    {
        private readonly FabricDbContext _db;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<PartnerComplianceService> _logger;

        private static readonly Dictionary<string, List<(string controlId, string description)>> FrameworkControls = new()
        {
            ["SOC2"] = new()
            {
                ("CC1.1", "Control Environment - Integrity and Ethical Values"),
                ("CC2.1", "Information and Communication - COSO Principle 13"),
                ("CC3.1", "Risk Assessment - Specifies Suitable Objectives"),
                ("CC4.1", "Monitoring Activities - Evaluates and Communicates"),
                ("CC5.1", "Control Activities - Selects and Develops Controls"),
                ("CC6.1", "Logical and Physical Access Controls"),
                ("CC6.6", "Restricts Access to External Connections"),
                ("CC7.1", "System Operations - Monitors System Components"),
                ("CC7.2", "System Operations - Monitors for Anomalies"),
                ("CC8.1", "Change Management - Authorizes Changes"),
                ("CC9.1", "Risk Mitigation - Identifies and Assesses Risk")
            },
            ["ISO27001"] = new()
            {
                ("A.5", "Information Security Policies"),
                ("A.6", "Organization of Information Security"),
                ("A.7", "Human Resource Security"),
                ("A.8", "Asset Management"),
                ("A.9", "Access Control"),
                ("A.10", "Cryptography"),
                ("A.11", "Physical and Environmental Security"),
                ("A.12", "Operations Security"),
                ("A.13", "Communications Security"),
                ("A.14", "System Acquisition, Development and Maintenance"),
                ("A.15", "Supplier Relationships"),
                ("A.16", "Information Security Incident Management"),
                ("A.17", "Business Continuity Management"),
                ("A.18", "Compliance")
            },
            ["PCI_DSS"] = new()
            {
                ("1", "Install and Maintain Network Security Controls"),
                ("2", "Apply Secure Configurations to All System Components"),
                ("3", "Protect Stored Account Data"),
                ("4", "Protect Cardholder Data with Strong Cryptography"),
                ("5", "Protect All Systems Against Malware"),
                ("6", "Develop and Maintain Secure Systems and Software"),
                ("7", "Restrict Access to Cardholder Data"),
                ("8", "Identify Users and Authenticate Access"),
                ("9", "Restrict Physical Access to Cardholder Data"),
                ("10", "Log and Monitor All Access to System Components"),
                ("11", "Test Security of Systems and Networks Regularly"),
                ("12", "Support Information Security with Organizational Policies")
            },
            ["FAPI"] = new()
            {
                ("FAPI1-BASE", "Financial-Grade API Baseline Profile"),
                ("FAPI1-ADV", "Financial-Grade API Advanced Profile"),
                ("FAPI2-SEC", "FAPI 2.0 Security Profile"),
                ("FAPI2-MSG", "FAPI 2.0 Message Signing"),
                ("FAPI-CIBA", "Client Initiated Backchannel Authentication"),
                ("FAPI-GRANT", "Grant Management for OAuth 2.0")
            }
        };

        public PartnerComplianceService(
            FabricDbContext db,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            ILogger<PartnerComplianceService> logger)
        {
            _db = db;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task InitializeFrameworkMappingsAsync(string partnerId)
        {
            var existing = await _db.PartnerComplianceMappings
                .AnyAsync(m => m.PartnerId == partnerId);
            if (existing) return;

            foreach (var (framework, controls) in FrameworkControls)
            {
                foreach (var (controlId, description) in controls)
                {
                    var mapping = new PartnerComplianceMappingEntity
                    {
                        MappingId = _koreIdService.GenerateEntityKoreId(),
                        PartnerId = partnerId,
                        Framework = framework,
                        ControlId = controlId,
                        ControlDescription = description,
                        ComplianceStatus = "pending",
                        Evidence = "[]",
                        GapAnalysis = "{}",
                        CreatedAt = DateTime.UtcNow,
                        AuditHash = ComputeHash($"compliance:{partnerId}:{framework}:{controlId}")
                    };
                    _db.PartnerComplianceMappings.Add(mapping);
                }
            }

            await _db.SaveChangesAsync();
            await _auditTrail.LogAsync("partner_compliance_initialized", new { partnerId, frameworks = FrameworkControls.Keys.ToList() });
        }

        public async Task<List<PartnerComplianceMappingEntity>> GetComplianceStatusAsync(string partnerId)
        {
            return await _db.PartnerComplianceMappings
                .Where(m => m.PartnerId == partnerId)
                .OrderBy(m => m.Framework)
                .ThenBy(m => m.ControlId)
                .ToListAsync();
        }

        public async Task<ComplianceSummary> GetComplianceSummaryAsync(string partnerId)
        {
            var mappings = await _db.PartnerComplianceMappings
                .Where(m => m.PartnerId == partnerId)
                .ToListAsync();

            var frameworks = mappings
                .GroupBy(m => m.Framework)
                .Select(g => new FrameworkSummary
                {
                    Framework = g.Key,
                    TotalControls = g.Count(),
                    Compliant = g.Count(m => m.ComplianceStatus == "compliant"),
                    Pending = g.Count(m => m.ComplianceStatus == "pending"),
                    NonCompliant = g.Count(m => m.ComplianceStatus == "non_compliant"),
                    CompliancePercentage = g.Count() > 0
                        ? Math.Round((decimal)g.Count(m => m.ComplianceStatus == "compliant") / g.Count() * 100, 2) : 0
                })
                .ToList();

            var overallScore = frameworks.Count > 0
                ? frameworks.Average(f => f.CompliancePercentage) : 0;

            return new ComplianceSummary
            {
                OverallScore = Math.Round(overallScore, 2),
                Frameworks = frameworks
            };
        }

        public async Task UpdateControlStatusAsync(string mappingId, string status, List<string> evidence)
        {
            var mapping = await _db.PartnerComplianceMappings
                .FirstOrDefaultAsync(m => m.MappingId == mappingId);
            if (mapping == null) return;

            mapping.ComplianceStatus = status;
            mapping.Evidence = JsonSerializer.Serialize(evidence);
            mapping.LastAssessedAt = DateTime.UtcNow;
            mapping.NextReviewAt = DateTime.UtcNow.AddDays(90);

            await _db.SaveChangesAsync();

            await _auditTrail.LogAsync("partner_compliance_updated", new
            {
                mappingId, framework = mapping.Framework,
                controlId = mapping.ControlId, status
            });
        }

        private static string ComputeHash(string input)
        {
            var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(bytes).ToLower()[..16];
        }
    }
}
