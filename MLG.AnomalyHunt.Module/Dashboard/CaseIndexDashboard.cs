using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using MLG.AnomalyHunt.Module.Configuration;
using MLG.AnomalyHunt.Module.Data;
using MLG.AnomalyHunt.Module.Entities;
using MLG.AnomalyHunt.Module.Models;

namespace MLG.AnomalyHunt.Module.Dashboard
{
    /// <summary>
    /// Case Index Dashboard for MLG Banking Anomaly Hunt
    /// Provides console-based dashboard listing cases by bank, severity, and status
    /// </summary>
    public interface ICaseIndexDashboard
    {
        Task<DashboardData> GetDashboardDataAsync(DashboardFilter? filter = null, CancellationToken ct = default);
        Task RenderConsoleDashboardAsync(DashboardFilter? filter = null, CancellationToken ct = default);
        string RenderHtmlDashboard(DashboardData data);
    }

    public class CaseIndexDashboard : ICaseIndexDashboard
    {
        private readonly MLGAnomalyHuntDbContext _dbContext;
        private readonly ILogger<CaseIndexDashboard> _logger;
        private readonly MLGAnomalyHuntConfig _config;

        public CaseIndexDashboard(
            MLGAnomalyHuntDbContext dbContext,
            ILogger<CaseIndexDashboard> logger,
            MLGAnomalyHuntConfig config)
        {
            _dbContext = dbContext;
            _logger = logger;
            _config = config;
        }

        public async Task<DashboardData> GetDashboardDataAsync(DashboardFilter? filter = null, CancellationToken ct = default)
        {
            var query = _dbContext.Cases.AsNoTracking();

            if (filter != null)
            {
                if (filter.WindowStart.HasValue)
                    query = query.Where(c => c.DetectedAt >= filter.WindowStart.Value);

                if (filter.WindowEnd.HasValue)
                    query = query.Where(c => c.DetectedAt <= filter.WindowEnd.Value);

                if (!string.IsNullOrEmpty(filter.BankCode))
                    query = query.Where(c => c.BankCode == filter.BankCode);

                if (filter.MinSeverity.HasValue)
                    query = query.Where(c => c.Severity >= filter.MinSeverity.Value);

                if (!string.IsNullOrEmpty(filter.Status))
                    query = query.Where(c => c.Status == filter.Status);

                if (!string.IsNullOrEmpty(filter.ScenarioType))
                    query = query.Where(c => c.ScenarioType == filter.ScenarioType);
            }

            var cases = await query.ToListAsync(ct);

            var data = new DashboardData
            {
                GeneratedAt = DateTime.UtcNow,
                TotalCases = cases.Count,
                TotalAmount = cases.Sum(c => c.Amount),
                Filter = filter
            };

            data.CasesByBank = cases
                .GroupBy(c => c.BankCode)
                .Select(g => new BankSummary
                {
                    BankCode = g.Key,
                    BankName = g.First().BankName,
                    CaseCount = g.Count(),
                    TotalAmount = g.Sum(c => c.Amount),
                    CriticalCount = g.Count(c => c.Severity >= 4),
                    IOLTALimboCount = g.Count(c => c.ScenarioType == "IOLTA_LIMBO"),
                    SilentCreditRejectCount = g.Count(c => c.ScenarioType == "SILENT_CREDIT_REJECT")
                })
                .OrderByDescending(b => b.CriticalCount)
                .ThenByDescending(b => b.CaseCount)
                .ToList();

            data.CasesBySeverity = cases
                .GroupBy(c => c.Severity)
                .Select(g => new SeveritySummary
                {
                    Severity = g.Key,
                    SeverityLabel = GetSeverityLabel(g.Key),
                    CaseCount = g.Count(),
                    TotalAmount = g.Sum(c => c.Amount)
                })
                .OrderByDescending(s => s.Severity)
                .ToList();

            data.CasesByStatus = cases
                .GroupBy(c => c.Status)
                .Select(g => new StatusSummary
                {
                    Status = g.Key,
                    CaseCount = g.Count(),
                    TotalAmount = g.Sum(c => c.Amount)
                })
                .OrderBy(s => GetStatusOrder(s.Status))
                .ToList();

            data.CasesByScenario = cases
                .GroupBy(c => c.ScenarioType)
                .Select(g => new ScenarioSummary
                {
                    ScenarioType = g.Key,
                    ScenarioLabel = GetScenarioLabel(g.Key),
                    CaseCount = g.Count(),
                    TotalAmount = g.Sum(c => c.Amount)
                })
                .ToList();

            data.RecentCases = cases
                .OrderByDescending(c => c.Severity)
                .ThenByDescending(c => c.DetectedAt)
                .Take(20)
                .Select(c => new CaseIndexEntry
                {
                    CaseId = c.CaseId,
                    BankCode = c.BankCode,
                    BankName = c.BankName,
                    ScenarioType = c.ScenarioType,
                    Severity = c.Severity,
                    Status = c.Status,
                    Amount = c.Amount,
                    Currency = c.Currency,
                    DetectedAt = c.DetectedAt,
                    UETR = c.UETR,
                    ACHTraceNumber = c.ACHTraceNumber,
                    MT103Reference = c.MT103Reference,
                    CaseFolderPath = c.CaseFolderPath,
                    ExplanationSummary = c.ExplanationSummary
                })
                .ToList();

            return data;
        }

        public async Task RenderConsoleDashboardAsync(DashboardFilter? filter = null, CancellationToken ct = default)
        {
            var data = await GetDashboardDataAsync(filter, ct);

            Console.Clear();
            Console.WriteLine();
            Console.WriteLine("╔══════════════════════════════════════════════════════════════════════════════╗");
            Console.WriteLine("║           MLG BANKING ANOMALY HUNT - CASE INDEX DASHBOARD                   ║");
            Console.WriteLine("╠══════════════════════════════════════════════════════════════════════════════╣");
            Console.WriteLine($"║  Generated: {data.GeneratedAt:u}                                        ║");
            Console.WriteLine($"║  Total Cases: {data.TotalCases,-10} Total Amount: {data.TotalAmount:N2,-20}       ║");
            Console.WriteLine("╚══════════════════════════════════════════════════════════════════════════════╝");
            Console.WriteLine();

            Console.WriteLine("┌─────────────────────────────────────────────────────────────────────────────┐");
            Console.WriteLine("│ CASES BY SEVERITY                                                           │");
            Console.WriteLine("├─────────────────────────────────────────────────────────────────────────────┤");
            foreach (var severity in data.CasesBySeverity)
            {
                var bar = new string('█', Math.Min(severity.CaseCount, 40));
                var color = severity.Severity >= 4 ? ConsoleColor.Red : severity.Severity >= 3 ? ConsoleColor.Yellow : ConsoleColor.Green;
                Console.Write($"│ Level {severity.Severity} ({severity.SeverityLabel,-10}): ");
                Console.ForegroundColor = color;
                Console.Write($"{severity.CaseCount,4}");
                Console.ResetColor();
                Console.WriteLine($" cases, {severity.TotalAmount:N2} total                    │");
            }
            Console.WriteLine("└─────────────────────────────────────────────────────────────────────────────┘");
            Console.WriteLine();

            Console.WriteLine("┌─────────────────────────────────────────────────────────────────────────────┐");
            Console.WriteLine("│ CASES BY BANK                                                               │");
            Console.WriteLine("├─────────────────────────────────────────────────────────────────────────────┤");
            foreach (var bank in data.CasesByBank)
            {
                Console.WriteLine($"│ {bank.BankName,-25} │ {bank.CaseCount,4} cases │ {bank.CriticalCount,3} critical │ {bank.TotalAmount,15:N2} │");
            }
            Console.WriteLine("└─────────────────────────────────────────────────────────────────────────────┘");
            Console.WriteLine();

            Console.WriteLine("┌─────────────────────────────────────────────────────────────────────────────┐");
            Console.WriteLine("│ CASES BY SCENARIO                                                           │");
            Console.WriteLine("├─────────────────────────────────────────────────────────────────────────────┤");
            foreach (var scenario in data.CasesByScenario)
            {
                Console.WriteLine($"│ {scenario.ScenarioLabel,-35} │ {scenario.CaseCount,4} cases │ {scenario.TotalAmount,15:N2} │");
            }
            Console.WriteLine("└─────────────────────────────────────────────────────────────────────────────┘");
            Console.WriteLine();

            Console.WriteLine("┌─────────────────────────────────────────────────────────────────────────────┐");
            Console.WriteLine("│ CASES BY STATUS                                                             │");
            Console.WriteLine("├─────────────────────────────────────────────────────────────────────────────┤");
            foreach (var status in data.CasesByStatus)
            {
                Console.WriteLine($"│ {status.Status,-20} │ {status.CaseCount,4} cases │ {status.TotalAmount,15:N2}                 │");
            }
            Console.WriteLine("└─────────────────────────────────────────────────────────────────────────────┘");
            Console.WriteLine();

            Console.WriteLine("┌─────────────────────────────────────────────────────────────────────────────┐");
            Console.WriteLine("│ RECENT HIGH-PRIORITY CASES                                                  │");
            Console.WriteLine("├─────────────────────────────────────────────────────────────────────────────┤");
            Console.WriteLine("│ Sev │ Bank     │ Scenario              │ Amount          │ Detected        │");
            Console.WriteLine("├─────────────────────────────────────────────────────────────────────────────┤");
            foreach (var caseEntry in data.RecentCases.Take(10))
            {
                var severityColor = caseEntry.Severity >= 4 ? ConsoleColor.Red : caseEntry.Severity >= 3 ? ConsoleColor.Yellow : ConsoleColor.White;
                Console.Write("│ ");
                Console.ForegroundColor = severityColor;
                Console.Write($"{caseEntry.Severity,3}");
                Console.ResetColor();
                Console.WriteLine($" │ {caseEntry.BankCode,-8} │ {caseEntry.ScenarioType,-21} │ {caseEntry.Amount,15:N2} │ {caseEntry.DetectedAt:MM/dd HH:mm} │");
            }
            Console.WriteLine("└─────────────────────────────────────────────────────────────────────────────┘");
            Console.WriteLine();

            Console.WriteLine("Commands: [R]efresh | [F]ilter | [E]xport CSV | [Q]uit");
        }

        public string RenderHtmlDashboard(DashboardData data)
        {
            var sb = new StringBuilder();

            sb.AppendLine("<!DOCTYPE html>");
            sb.AppendLine("<html lang=\"en\">");
            sb.AppendLine("<head>");
            sb.AppendLine("    <meta charset=\"UTF-8\">");
            sb.AppendLine("    <meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\">");
            sb.AppendLine("    <title>MLG Banking Anomaly Hunt - Case Index Dashboard</title>");
            sb.AppendLine("    <style>");
            sb.AppendLine("        body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; margin: 0; padding: 20px; background: #f5f5f5; }");
            sb.AppendLine("        .container { max-width: 1400px; margin: 0 auto; }");
            sb.AppendLine("        .header { background: linear-gradient(135deg, #1a237e 0%, #0d47a1 100%); color: white; padding: 30px; border-radius: 10px; margin-bottom: 20px; }");
            sb.AppendLine("        .header h1 { margin: 0 0 10px 0; }");
            sb.AppendLine("        .stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 20px; margin-bottom: 20px; }");
            sb.AppendLine("        .stat-card { background: white; padding: 20px; border-radius: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }");
            sb.AppendLine("        .stat-card h3 { margin: 0 0 10px 0; color: #666; font-size: 14px; }");
            sb.AppendLine("        .stat-card .value { font-size: 32px; font-weight: bold; color: #1a237e; }");
            sb.AppendLine("        .section { background: white; padding: 20px; border-radius: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); margin-bottom: 20px; }");
            sb.AppendLine("        .section h2 { margin: 0 0 20px 0; color: #333; border-bottom: 2px solid #1a237e; padding-bottom: 10px; }");
            sb.AppendLine("        table { width: 100%; border-collapse: collapse; }");
            sb.AppendLine("        th, td { padding: 12px; text-align: left; border-bottom: 1px solid #eee; }");
            sb.AppendLine("        th { background: #f8f9fa; font-weight: 600; }");
            sb.AppendLine("        .severity-5 { background: #ffebee; color: #c62828; }");
            sb.AppendLine("        .severity-4 { background: #fff3e0; color: #e65100; }");
            sb.AppendLine("        .severity-3 { background: #fff8e1; color: #f57f17; }");
            sb.AppendLine("        .severity-2 { background: #e8f5e9; color: #2e7d32; }");
            sb.AppendLine("        .severity-1 { background: #e3f2fd; color: #1565c0; }");
            sb.AppendLine("        .badge { display: inline-block; padding: 4px 8px; border-radius: 4px; font-size: 12px; font-weight: 600; }");
            sb.AppendLine("    </style>");
            sb.AppendLine("</head>");
            sb.AppendLine("<body>");
            sb.AppendLine("    <div class=\"container\">");

            sb.AppendLine("        <div class=\"header\">");
            sb.AppendLine("            <h1>MLG Banking Anomaly Hunt</h1>");
            sb.AppendLine("            <p>Case Index Dashboard</p>");
            sb.AppendLine($"            <p>Generated: {data.GeneratedAt:u}</p>");
            sb.AppendLine("        </div>");

            sb.AppendLine("        <div class=\"stats\">");
            sb.AppendLine("            <div class=\"stat-card\">");
            sb.AppendLine("                <h3>Total Cases</h3>");
            sb.AppendLine($"                <div class=\"value\">{data.TotalCases}</div>");
            sb.AppendLine("            </div>");
            sb.AppendLine("            <div class=\"stat-card\">");
            sb.AppendLine("                <h3>Total Amount</h3>");
            sb.AppendLine($"                <div class=\"value\">{data.TotalAmount:N0}</div>");
            sb.AppendLine("            </div>");
            sb.AppendLine("            <div class=\"stat-card\">");
            sb.AppendLine("                <h3>Critical Cases</h3>");
            sb.AppendLine($"                <div class=\"value\">{data.CasesBySeverity.Where(s => s.Severity >= 4).Sum(s => s.CaseCount)}</div>");
            sb.AppendLine("            </div>");
            sb.AppendLine("            <div class=\"stat-card\">");
            sb.AppendLine("                <h3>Banks Affected</h3>");
            sb.AppendLine($"                <div class=\"value\">{data.CasesByBank.Count}</div>");
            sb.AppendLine("            </div>");
            sb.AppendLine("        </div>");

            sb.AppendLine("        <div class=\"section\">");
            sb.AppendLine("            <h2>Cases by Bank</h2>");
            sb.AppendLine("            <table>");
            sb.AppendLine("                <thead><tr><th>Bank</th><th>Cases</th><th>Critical</th><th>IOLTA Limbo</th><th>Silent Credit-Reject</th><th>Total Amount</th></tr></thead>");
            sb.AppendLine("                <tbody>");
            foreach (var bank in data.CasesByBank)
            {
                sb.AppendLine($"                    <tr><td>{bank.BankName}</td><td>{bank.CaseCount}</td><td>{bank.CriticalCount}</td><td>{bank.IOLTALimboCount}</td><td>{bank.SilentCreditRejectCount}</td><td>{bank.TotalAmount:N2}</td></tr>");
            }
            sb.AppendLine("                </tbody>");
            sb.AppendLine("            </table>");
            sb.AppendLine("        </div>");

            sb.AppendLine("        <div class=\"section\">");
            sb.AppendLine("            <h2>Recent High-Priority Cases</h2>");
            sb.AppendLine("            <table>");
            sb.AppendLine("                <thead><tr><th>Severity</th><th>Case ID</th><th>Bank</th><th>Scenario</th><th>Amount</th><th>Detected</th><th>Status</th></tr></thead>");
            sb.AppendLine("                <tbody>");
            foreach (var caseEntry in data.RecentCases)
            {
                sb.AppendLine($"                    <tr class=\"severity-{caseEntry.Severity}\"><td><span class=\"badge\">{caseEntry.Severity}</span></td><td>{caseEntry.CaseId}</td><td>{caseEntry.BankCode}</td><td>{caseEntry.ScenarioType}</td><td>{caseEntry.Amount:N2} {caseEntry.Currency}</td><td>{caseEntry.DetectedAt:u}</td><td>{caseEntry.Status}</td></tr>");
            }
            sb.AppendLine("                </tbody>");
            sb.AppendLine("            </table>");
            sb.AppendLine("        </div>");

            sb.AppendLine("    </div>");
            sb.AppendLine("</body>");
            sb.AppendLine("</html>");

            return sb.ToString();
        }

        private string GetSeverityLabel(int severity)
        {
            return severity switch
            {
                5 => "CRITICAL",
                4 => "HIGH",
                3 => "MEDIUM",
                2 => "LOW",
                1 => "INFO",
                _ => "UNKNOWN"
            };
        }

        private string GetScenarioLabel(string scenarioType)
        {
            return scenarioType switch
            {
                "IOLTA_LIMBO" => "Scenario A: IOLTA Limbo / Bank-Held Block",
                "SILENT_CREDIT_REJECT" => "Scenario B: Silent Credit → Reject",
                _ => scenarioType
            };
        }

        private int GetStatusOrder(string status)
        {
            return status switch
            {
                "DETECTED" => 1,
                "INVESTIGATING" => 2,
                "EVIDENCE_COLLECTED" => 3,
                "BANK_CONTACTED" => 4,
                "AWAITING_RESPONSE" => 5,
                "RESOLVED" => 6,
                "CLOSED" => 7,
                _ => 99
            };
        }
    }

    public class DashboardData
    {
        public DateTime GeneratedAt { get; set; }
        public int TotalCases { get; set; }
        public decimal TotalAmount { get; set; }
        public DashboardFilter? Filter { get; set; }
        public List<BankSummary> CasesByBank { get; set; } = new();
        public List<SeveritySummary> CasesBySeverity { get; set; } = new();
        public List<StatusSummary> CasesByStatus { get; set; } = new();
        public List<ScenarioSummary> CasesByScenario { get; set; } = new();
        public List<CaseIndexEntry> RecentCases { get; set; } = new();
    }

    public class DashboardFilter
    {
        public DateTime? WindowStart { get; set; }
        public DateTime? WindowEnd { get; set; }
        public string? BankCode { get; set; }
        public int? MinSeverity { get; set; }
        public string? Status { get; set; }
        public string? ScenarioType { get; set; }
    }

    public class BankSummary
    {
        public string BankCode { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public int CaseCount { get; set; }
        public decimal TotalAmount { get; set; }
        public int CriticalCount { get; set; }
        public int IOLTALimboCount { get; set; }
        public int SilentCreditRejectCount { get; set; }
    }

    public class SeveritySummary
    {
        public int Severity { get; set; }
        public string SeverityLabel { get; set; } = string.Empty;
        public int CaseCount { get; set; }
        public decimal TotalAmount { get; set; }
    }

    public class StatusSummary
    {
        public string Status { get; set; } = string.Empty;
        public int CaseCount { get; set; }
        public decimal TotalAmount { get; set; }
    }

    public class ScenarioSummary
    {
        public string ScenarioType { get; set; } = string.Empty;
        public string ScenarioLabel { get; set; } = string.Empty;
        public int CaseCount { get; set; }
        public decimal TotalAmount { get; set; }
    }
}
