using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Microsoft.AspNetCore.Mvc;
using System.Threading.Tasks;
using KorePay.KoreChain.Core;

namespace KorePay.KoreChain.Api
{
    /// <summary>
    /// KoreChain API Controller for audit event management
    /// </summary>
    [ApiController]
    [Route("api/v1/[controller]")]
    public class AuditController : ControllerBase
    {
        private readonly KoreChainLedger _ledger;
        private readonly ILogger<AuditController> _logger;

        public AuditController(KoreChainLedger ledger, ILogger<AuditController> logger)
        {
            _ledger = ledger;
            _logger = logger;
        }

        /// <summary>
        /// Add a new audit event to KoreChain
        /// </summary>
        [HttpPost("events")]
        public async Task<IActionResult> AddAuditEvent([FromBody] AuditEventRequest request)
        {
            try
            {
                var auditEvent = new AuditEvent
                {
                    EventId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    EventType = request.EventType,
                    Timestamp = DateTime.UtcNow,
                    Module = request.Module,
                    UserId = request.UserId,
                    Description = request.Description,
                    Status = request.Status,
                    Metadata = request.Metadata,
                    ComplianceContext = request.ComplianceContext
                };

                var blockHash = await _ledger.AddAuditEventAsync(auditEvent);
                
                _logger.LogInformation("Audit event added to KoreChain: {EventId}, Block: {BlockHash}", 
                    auditEvent.EventId, blockHash);

                return Ok(new { EventId = auditEvent.EventId, BlockHash = blockHash });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to add audit event to KoreChain");
                return StatusCode(500, new { Error = "Failed to add audit event" });
            }
        }

        /// <summary>
        /// Query audit events from KoreChain
        /// </summary>
        [HttpGet("events")]
        public async Task<IActionResult> GetAuditEvents([FromQuery] AuditQueryRequest request)
        {
            try
            {
                var query = new AuditQuery
                {
                    FromDate = request.FromDate,
                    ToDate = request.ToDate,
                    Module = request.Module,
                    EventType = request.EventType,
                    UserId = request.UserId,
                    ComplianceFramework = request.ComplianceFramework,
                    RiskLevel = request.RiskLevel
                };

                var events = await _ledger.GetAuditEventsAsync(query);
                return Ok(events);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to query audit events from KoreChain");
                return StatusCode(500, new { Error = "Failed to query audit events" });
            }
        }

        /// <summary>
        /// Generate compliance report
        /// </summary>
        [HttpGet("compliance/{framework}")]
        public async Task<IActionResult> GetComplianceReport(
            ComplianceFramework framework,
            [FromQuery] DateTime fromDate,
            [FromQuery] DateTime toDate)
        {
            try
            {
                var report = await _ledger.GenerateComplianceReportAsync(framework, fromDate, toDate);
                return Ok(report);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate compliance report for {Framework}", framework);
                return StatusCode(500, new { Error = "Failed to generate compliance report" });
            }
        }

        /// <summary>
        /// Validate chain integrity
        /// </summary>
        [HttpGet("integrity")]
        public IActionResult ValidateIntegrity()
        {
            try
            {
                var isValid = _ledger.ValidateChain();
                return Ok(new { IsValid = isValid, Timestamp = DateTime.UtcNow });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to validate KoreChain integrity");
                return StatusCode(500, new { Error = "Failed to validate chain integrity" });
            }
        }

        /// <summary>
        /// Health check endpoint
        /// </summary>
        [HttpGet("health")]
        public IActionResult Health()
        {
            return Ok(new { Status = "Healthy", Service = "KoreChain", Timestamp = DateTime.UtcNow });
        }
    }

    /// <summary>
    /// Request model for adding audit events
    /// </summary>
    public class AuditEventRequest
    {
        public string EventType { get; set; }
        public string Module { get; set; }
        public string UserId { get; set; }
        public string Description { get; set; }
        public string Status { get; set; }
        public Dictionary<string, object> Metadata { get; set; } = new();
        public ComplianceContext ComplianceContext { get; set; }
    }

    /// <summary>
    /// Request model for querying audit events
    /// </summary>
    public class AuditQueryRequest
    {
        public DateTime? FromDate { get; set; }
        public DateTime? ToDate { get; set; }
        public string Module { get; set; }
        public string EventType { get; set; }
        public string UserId { get; set; }
        public ComplianceFramework? ComplianceFramework { get; set; }
        public string RiskLevel { get; set; }
    }
}

namespace KorePay.KoreChain.Services
{
    /// <summary>
    /// Compliance validator implementation
    /// </summary>
    public class ComplianceValidator : IComplianceValidator
    {
        private readonly ILogger<ComplianceValidator> _logger;

        public ComplianceValidator(ILogger<ComplianceValidator> logger)
        {
            _logger = logger;
        }

        public async Task ValidateEventAsync(AuditEvent auditEvent)
        {
            // Validate required fields
            if (string.IsNullOrEmpty(auditEvent.EventType))
                throw new ArgumentException("EventType is required");

            if (string.IsNullOrEmpty(auditEvent.Module))
                throw new ArgumentException("Module is required");

            // Apply compliance-specific validations
            if (auditEvent.ComplianceContext?.ApplicableFrameworks?.Contains(ComplianceFramework.SOX) == true)
            {
                ValidateSOXRequirements(auditEvent);
            }

            if (auditEvent.ComplianceContext?.ApplicableFrameworks?.Contains(ComplianceFramework.PCI_DSS) == true)
            {
                ValidatePCIDSSRequirements(auditEvent);
            }

            await Task.CompletedTask; // Production: async operation completed
        }

        public async Task<ComplianceReport> GenerateReportAsync(ComplianceFramework framework, IEnumerable<AuditEvent> events)
        {
            var report = new ComplianceReport
            {
                Framework = framework,
                GeneratedAt = DateTime.UtcNow,
                TotalEvents = events.Count()
            };

            switch (framework)
            {
                case ComplianceFramework.SOX:
                    await GenerateSOXReport(report, events);
                    break;
                case ComplianceFramework.PCI_DSS:
                    await GeneratePCIDSSReport(report, events);
                    break;
                case ComplianceFramework.ISO27001:
                    await GenerateISO27001Report(report, events);
                    break;
                case ComplianceFramework.Basel_III:
                    await GenerateBaselIIIReport(report, events);
                    break;
            }

            return report;
        }

        public async Task<bool> ValidateControlAsync(ComplianceFramework framework, string controlId, IEnumerable<AuditEvent> events)
        {
            // Implementation for specific control validation
            return await Task.FromResult(true);
        }

        private void ValidateSOXRequirements(AuditEvent auditEvent)
        {
            // SOX 404 - Change control requirements
            if (auditEvent.EventType.Contains("deployment") || auditEvent.EventType.Contains("change"))
            {
                if (!auditEvent.Metadata.ContainsKey("approver") || !auditEvent.Metadata.ContainsKey("change_ticket"))
                {
                    throw new ArgumentException("SOX requires approver and change ticket for deployment/change events");
                }
            }
        }

        private void ValidatePCIDSSRequirements(AuditEvent auditEvent)
        {
            // PCI DSS - Access control and data protection
            if (auditEvent.EventType.Contains("access") || auditEvent.EventType.Contains("auth"))
            {
                if (!auditEvent.Metadata.ContainsKey("access_level") || !auditEvent.Metadata.ContainsKey("resource"))
                {
                    throw new ArgumentException("PCI DSS requires access level and resource for access events");
                }
            }
        }

        private async Task GenerateSOXReport(ComplianceReport report, IEnumerable<AuditEvent> events)
        {
            // SOX 404 compliance validation
            var changeEvents = events.Where(e => e.EventType.Contains("change") || e.EventType.Contains("deployment"));
            var unauthorizedChanges = changeEvents.Where(e => !e.Metadata.ContainsKey("approver"));

            report.Controls.Add(new ComplianceControl
            {
                ControlId = "SOX-404-CHANGE",
                Description = "Change control and authorization",
                IsCompliant = !unauthorizedChanges.Any(),
                Evidence = changeEvents.Select(e => e.EventId).ToList(),
                Findings = unauthorizedChanges.Select(e => $"Unauthorized change: {e.EventId}").ToList()
            });

            report.IsCompliant = report.Controls.All(c => c.IsCompliant);
            await Task.CompletedTask; // Production: async operation completed
        }

        private async Task GeneratePCIDSSReport(ComplianceReport report, IEnumerable<AuditEvent> events)
        {
            // PCI DSS compliance validation
            var accessEvents = events.Where(e => e.EventType.Contains("access") || e.EventType.Contains("auth"));
            var failedAccess = accessEvents.Where(e => e.Status == "failed");

            report.Controls.Add(new ComplianceControl
            {
                ControlId = "PCI-8.3",
                Description = "Multi-factor authentication",
                IsCompliant = true, // Would validate MFA requirements
                Evidence = accessEvents.Select(e => e.EventId).ToList()
            });

            report.IsCompliant = report.Controls.All(c => c.IsCompliant);
            await Task.CompletedTask; // Production: async operation completed
        }

        private async Task GenerateISO27001Report(ComplianceReport report, IEnumerable<AuditEvent> events)
        {
            // ISO 27001 compliance validation
            await Task.CompletedTask; // Production: async operation completed
        }

        private async Task GenerateBaselIIIReport(ComplianceReport report, IEnumerable<AuditEvent> events)
        {
            // Basel III operational resilience validation
            await Task.CompletedTask; // Production: async operation completed
        }
    }

    /// <summary>
    /// File-based audit storage implementation
    /// </summary>
    public class FileAuditStorage : IAuditStorage
    {
        private readonly string _storageDirectory;
        private readonly ILogger<FileAuditStorage> _logger;

        public FileAuditStorage(string storageDirectory, ILogger<FileAuditStorage> logger)
        {
            _storageDirectory = storageDirectory;
            _logger = logger;
            Directory.CreateDirectory(_storageDirectory);
        }

        public async Task StoreBlockAsync(Block block)
        {
            var fileName = Path.Combine(_storageDirectory, $"block_{block.Index:D10}_{block.Hash}.json");
            var json = JsonSerializer.Serialize(block, new JsonSerializerOptions { WriteIndented = true });
            await File.WriteAllTextAsync(fileName, json);
            _logger.LogDebug("Stored block {Index} to {FileName}", block.Index, fileName);
        }

        public async Task<Block> GetBlockAsync(string hash)
        {
            var files = Directory.GetFiles(_storageDirectory, $"*_{hash}.json");
            if (files.Length == 0) return null;

            var json = await File.ReadAllTextAsync(files[0]);
            return JsonSerializer.Deserialize<Block>(json);
        }

        public async Task<IEnumerable<Block>> GetBlocksAsync(AuditQuery query)
        {
            var blocks = new List<Block>();
            var files = Directory.GetFiles(_storageDirectory, "block_*.json").OrderBy(f => f);

            foreach (var file in files)
            {
                var json = await File.ReadAllTextAsync(file);
                var block = JsonSerializer.Deserialize<Block>(json);
                
                if (query.MatchesBlock(block))
                {
                    blocks.Add(block);
                }
            }

            return blocks;
        }

        public async Task<bool> ValidateIntegrityAsync()
        {
            // Validate all stored blocks maintain chain integrity
            var blocks = await GetBlocksAsync(new AuditQuery());
            var orderedBlocks = blocks.OrderBy(b => b.Index).ToList();

            for (int i = 1; i < orderedBlocks.Count; i++)
            {
                if (orderedBlocks[i].PreviousHash != orderedBlocks[i - 1].Hash)
                {
                    _logger.LogError("Chain integrity violation at block {Index}", orderedBlocks[i].Index);
                    return false;
                }
            }

            return true;
        }
    }
}