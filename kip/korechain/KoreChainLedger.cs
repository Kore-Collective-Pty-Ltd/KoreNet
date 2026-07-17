using System;
using System.Collections.Generic;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;

namespace KorePay.KoreChain.Core
{
    /// <summary>
    /// KoreChain - Immutable Audit Ledger for KorePay Infrastructure Platform
    /// Provides blockchain-like integrity for audit events, compliance evidence, and operational logs
    /// </summary>
    public class KoreChainLedger
    {
        private readonly List<Block> _chain;
        private readonly object _lockObject = new object();
        private readonly IAuditStorage _storage;
        private readonly IComplianceValidator _complianceValidator;

        public KoreChainLedger(IAuditStorage storage, IComplianceValidator complianceValidator)
        {
            _chain = new List<Block>();
            _storage = storage ?? throw new ArgumentNullException(nameof(storage)); // Production: null guard
            _complianceValidator = complianceValidator ?? throw new ArgumentNullException(nameof(complianceValidator)); // Production: null guard
            
            // Initialize with genesis block
            InitializeGenesis();
        }

        /// <summary>
        /// Adds a new audit event to the KoreChain
        /// </summary>
        public async Task<string> AddAuditEventAsync(AuditEvent auditEvent)
        {
            if (auditEvent == null)
                throw new ArgumentNullException(nameof(auditEvent)); // Production: null guard

            // Validate compliance requirements
            await _complianceValidator.ValidateEventAsync(auditEvent);

            lock (_lockObject)
            {
                var block = CreateBlock(auditEvent);
                _chain.Add(block);
                
                // Persist to storage
                _storage.StoreBlockAsync(block);
                
                return block.Hash;
            }
        }

        /// <summary>
        /// Validates the integrity of the entire chain
        /// </summary>
        public bool ValidateChain()
        {
            lock (_lockObject)
            {
                for (int i = 1; i < _chain.Count; i++)
                {
                    var currentBlock = _chain[i];
                    var previousBlock = _chain[i - 1];

                    // Validate current block hash
                    if (currentBlock.Hash != CalculateHash(currentBlock))
                        return false;

                    // Validate previous hash link
                    if (currentBlock.PreviousHash != previousBlock.Hash)
                        return false;
                }
                return true;
            }
        }

        /// <summary>
        /// Retrieves audit events by criteria for compliance reporting
        /// </summary>
        public async Task<IEnumerable<AuditEvent>> GetAuditEventsAsync(AuditQuery query)
        {
            var events = new List<AuditEvent>();
            
            lock (_lockObject)
            {
                foreach (var block in _chain)
                {
                    if (query.MatchesBlock(block))
                    {
                        events.Add(block.AuditEvent);
                    }
                }
            }

            return events;
        }

        /// <summary>
        /// Generates compliance report for auditors
        /// </summary>
        public async Task<ComplianceReport> GenerateComplianceReportAsync(ComplianceFramework framework, DateTime fromDate, DateTime toDate)
        {
            var query = new AuditQuery
            {
                FromDate = fromDate,
                ToDate = toDate,
                ComplianceFramework = framework
            };

            var events = await GetAuditEventsAsync(query);
            return await _complianceValidator.GenerateReportAsync(framework, events);
        }

        private void InitializeGenesis()
        {
            var genesisEvent = new AuditEvent
            {
                EventId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                EventType = "genesis",
                Timestamp = DateTime.UtcNow,
                Module = "korechain",
                Description = "KoreChain genesis block initialization",
                Metadata = new Dictionary<string, object>
                {
                    ["version"] = "1.0.0",
                    ["platform"] = "KorePay Infrastructure Platform",
                    ["compliance_frameworks"] = new[] { "SOX", "PCI-DSS", "ISO27001", "Basel III" }
                }
            };

            var genesisBlock = new Block
            {
                Index = 0,
                Timestamp = DateTime.UtcNow,
                AuditEvent = genesisEvent,
                PreviousHash = "0",
                Nonce = 0
            };

            genesisBlock.Hash = CalculateHash(genesisBlock);
            _chain.Add(genesisBlock);
        }

        private Block CreateBlock(AuditEvent auditEvent)
        {
            var previousBlock = _chain[_chain.Count - 1];
            var block = new Block
            {
                Index = _chain.Count,
                Timestamp = DateTime.UtcNow,
                AuditEvent = auditEvent,
                PreviousHash = previousBlock.Hash,
                Nonce = 0
            };

            // Simple proof of work for integrity
            block.Hash = MineBlock(block);
            return block;
        }

        private string MineBlock(Block block)
        {
            string hash;
            do
            {
                block.Nonce++;
                hash = CalculateHash(block);
            } while (!hash.StartsWith("0000")); // Simple difficulty

            return hash;
        }

        private string CalculateHash(Block block)
        {
            var blockData = JsonSerializer.Serialize(new
            {
                block.Index,
                block.Timestamp,
                block.AuditEvent,
                block.PreviousHash,
                block.Nonce
            });

            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(blockData));
            return Convert.ToHexString(hashBytes).ToLower();
        }
    }

    /// <summary>
    /// Represents a block in the KoreChain
    /// </summary>
    public class Block
    {
        public int Index { get; set; }
        public DateTime Timestamp { get; set; }
        public AuditEvent AuditEvent { get; set; }
        public string PreviousHash { get; set; }
        public string Hash { get; set; }
        public long Nonce { get; set; }
    }

    /// <summary>
    /// Audit event structure for KoreChain
    /// </summary>
    public class AuditEvent
    {
        public string EventId { get; set; }
        public string EventType { get; set; }
        public DateTime Timestamp { get; set; }
        public string Module { get; set; }
        public string UserId { get; set; }
        public string Description { get; set; }
        public string Status { get; set; }
        public Dictionary<string, object> Metadata { get; set; } = new();
        public ComplianceContext ComplianceContext { get; set; }
    }

    /// <summary>
    /// Compliance context for regulatory requirements
    /// </summary>
    public class ComplianceContext
    {
        public List<ComplianceFramework> ApplicableFrameworks { get; set; } = new();
        public string RiskLevel { get; set; }
        public bool RequiresAttestation { get; set; }
        public string BusinessJustification { get; set; }
        public List<string> Evidence { get; set; } = new();
    }

    /// <summary>
    /// Supported compliance frameworks
    /// </summary>
    public enum ComplianceFramework
    {
        SOX,
        PCI_DSS,
        ISO27001,
        Basel_III,
        GDPR,
        CCPA
    }

    /// <summary>
    /// Query structure for audit event retrieval
    /// </summary>
    public class AuditQuery
    {
        public DateTime? FromDate { get; set; }
        public DateTime? ToDate { get; set; }
        public string Module { get; set; }
        public string EventType { get; set; }
        public string UserId { get; set; }
        public ComplianceFramework? ComplianceFramework { get; set; }
        public string RiskLevel { get; set; }

        public bool MatchesBlock(Block block)
        {
            var evt = block.AuditEvent;
            
            if (FromDate.HasValue && block.Timestamp < FromDate.Value)
                return false;
                
            if (ToDate.HasValue && block.Timestamp > ToDate.Value)
                return false;
                
            if (!string.IsNullOrEmpty(Module) && evt.Module != Module)
                return false;
                
            if (!string.IsNullOrEmpty(EventType) && evt.EventType != EventType)
                return false;
                
            if (!string.IsNullOrEmpty(UserId) && evt.UserId != UserId)
                return false;

            if (ComplianceFramework.HasValue && 
                !evt.ComplianceContext?.ApplicableFrameworks?.Contains(ComplianceFramework.Value) == true)
                return false;

            return true;
        }
    }

    /// <summary>
    /// Compliance report structure
    /// </summary>
    public class ComplianceReport
    {
        public ComplianceFramework Framework { get; set; }
        public DateTime GeneratedAt { get; set; }
        public DateTime PeriodStart { get; set; }
        public DateTime PeriodEnd { get; set; }
        public int TotalEvents { get; set; }
        public int ComplianceViolations { get; set; }
        public List<ComplianceControl> Controls { get; set; } = new();
        public List<AuditEvent> CriticalEvents { get; set; } = new();
        public string Summary { get; set; }
        public bool IsCompliant { get; set; }
    }

    /// <summary>
    /// Compliance control validation result
    /// </summary>
    public class ComplianceControl
    {
        public string ControlId { get; set; }
        public string Description { get; set; }
        public bool IsCompliant { get; set; }
        public List<string> Evidence { get; set; } = new();
        public List<string> Findings { get; set; } = new();
    }

    /// <summary>
    /// Interface for audit storage backend
    /// </summary>
    public interface IAuditStorage
    {
        Task StoreBlockAsync(Block block);
        Task<Block> GetBlockAsync(string hash);
        Task<IEnumerable<Block>> GetBlocksAsync(AuditQuery query);
        Task<bool> ValidateIntegrityAsync();
    }

    /// <summary>
    /// Interface for compliance validation
    /// </summary>
    public interface IComplianceValidator
    {
        Task ValidateEventAsync(AuditEvent auditEvent);
        Task<ComplianceReport> GenerateReportAsync(ComplianceFramework framework, IEnumerable<AuditEvent> events);
        Task<bool> ValidateControlAsync(ComplianceFramework framework, string controlId, IEnumerable<AuditEvent> events);
    }
}