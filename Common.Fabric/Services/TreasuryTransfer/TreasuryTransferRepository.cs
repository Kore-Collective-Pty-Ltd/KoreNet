using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;

namespace Common.Fabric.Services.TreasuryTransfer
{
    /// <summary>
    /// In-memory repository implementation for treasury transfers.
    /// In production, this would be backed by SQL Server via Entity Framework.
    /// </summary>
    public class TreasuryTransferRepository : ITreasuryTransferRepository
    {
        private readonly ILogger<TreasuryTransferRepository> _logger;
        private readonly IAuditTrail _auditTrail;

        private readonly Dictionary<string, TreasuryTransferInstruction> _instructions = new();
        private readonly Dictionary<string, List<TreasuryTransferEvent>> _events = new();
        private readonly Dictionary<string, List<TreasuryTransferAuditArtifact>> _artifacts = new();
        private readonly Dictionary<string, string> _idempotencyIndex = new();

        private readonly object _lock = new();

        public TreasuryTransferRepository(
            ILogger<TreasuryTransferRepository> logger,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _auditTrail = auditTrail;
        }

        public async Task SaveInstructionAsync(TreasuryTransferInstruction instruction, CancellationToken ct = default)
        {
            lock (_lock)
            {
                _instructions[instruction.TransferId] = instruction;
                if (!string.IsNullOrEmpty(instruction.IdempotencyKey))
                {
                    _idempotencyIndex[instruction.IdempotencyKey] = instruction.TransferId;
                }
                _events[instruction.TransferId] = new List<TreasuryTransferEvent>();
                _artifacts[instruction.TransferId] = new List<TreasuryTransferAuditArtifact>();
            }

            await _auditTrail.LogAsync("TreasuryTransferRepository.InstructionSaved", new
            {
                instruction.TransferId,
                instruction.IdempotencyKey,
                instruction.Status
            });

            _logger.LogInformation(
                "TreasuryTransferRepository: Saved instruction {TransferId}",
                instruction.TransferId);
        }

        public async Task UpdateInstructionAsync(TreasuryTransferInstruction instruction, CancellationToken ct = default)
        {
            lock (_lock)
            {
                if (_instructions.ContainsKey(instruction.TransferId))
                {
                    _instructions[instruction.TransferId] = instruction;
                }
            }

            await _auditTrail.LogAsync("TreasuryTransferRepository.InstructionUpdated", new
            {
                instruction.TransferId,
                instruction.Status
            });

            _logger.LogInformation(
                "TreasuryTransferRepository: Updated instruction {TransferId} to status {Status}",
                instruction.TransferId, instruction.Status);
        }

        public Task<TreasuryTransferInstruction?> GetInstructionAsync(string transferId, CancellationToken ct = default)
        {
            lock (_lock)
            {
                _instructions.TryGetValue(transferId, out var instruction);
                return Task.FromResult(instruction); // Production: sync result wrapped
            }
        }

        public Task<TreasuryTransferInstruction?> FindByIdempotencyKeyAsync(string idempotencyKey, CancellationToken ct = default)
        {
            lock (_lock)
            {
                if (_idempotencyIndex.TryGetValue(idempotencyKey, out var transferId))
                {
                    _instructions.TryGetValue(transferId, out var instruction);
                    return Task.FromResult(instruction); // Production: sync result wrapped
                }
                return Task.FromResult<TreasuryTransferInstruction?>(null);
            }
        }

        public Task<List<TreasuryTransferEvent>> GetEventsAsync(string transferId, CancellationToken ct = default)
        {
            lock (_lock)
            {
                if (_events.TryGetValue(transferId, out var events))
                {
                    return Task.FromResult(events.ToList());
                }
                return Task.FromResult(new List<TreasuryTransferEvent>());
            }
        }

        public async Task SaveEventAsync(TreasuryTransferEvent evt, CancellationToken ct = default)
        {
            lock (_lock)
            {
                if (!_events.ContainsKey(evt.TransferId))
                {
                    _events[evt.TransferId] = new List<TreasuryTransferEvent>();
                }
                _events[evt.TransferId].Add(evt);
            }

            await _auditTrail.LogAsync("TreasuryTransferRepository.EventSaved", new
            {
                evt.EventId,
                evt.TransferId,
                evt.EventType,
                evt.Step
            });
        }

        public async Task SaveAuditArtifactAsync(TreasuryTransferAuditArtifact artifact, CancellationToken ct = default)
        {
            lock (_lock)
            {
                if (!_artifacts.ContainsKey(artifact.TransferId))
                {
                    _artifacts[artifact.TransferId] = new List<TreasuryTransferAuditArtifact>();
                }
                _artifacts[artifact.TransferId].Add(artifact);
            }

            await _auditTrail.LogAsync("TreasuryTransferRepository.AuditArtifactSaved", new
            {
                artifact.ArtifactId,
                artifact.TransferId,
                artifact.ArtifactType,
                artifact.ChainHash
            });

            _logger.LogInformation(
                "TreasuryTransferRepository: Saved audit artifact {ArtifactId} for {TransferId}",
                artifact.ArtifactId, artifact.TransferId);
        }

        public Task<List<TreasuryTransferAuditArtifact>> GetAuditArtifactsAsync(string transferId, CancellationToken ct = default)
        {
            lock (_lock)
            {
                if (_artifacts.TryGetValue(transferId, out var artifacts))
                {
                    return Task.FromResult(artifacts.ToList());
                }
                return Task.FromResult(new List<TreasuryTransferAuditArtifact>());
            }
        }
    }

    /// <summary>
    /// Factory for creating bank treasury connectors.
    /// </summary>
    public class BankTreasuryConnectorFactory : IBankTreasuryConnectorFactory
    {
        private readonly ILogger<BankTreasuryConnectorFactory> _logger;
        private readonly Dictionary<string, IBankTreasuryConnector> _connectors = new(StringComparer.OrdinalIgnoreCase);
        private readonly IBankTreasuryConnector _defaultConnector;

        public BankTreasuryConnectorFactory(
            ILogger<BankTreasuryConnectorFactory> logger,
            GenericManualOpsConnector defaultConnector)
        {
            _logger = logger;
            _defaultConnector = defaultConnector;
        }

        public IBankTreasuryConnector GetConnector(string bankName)
        {
            if (_connectors.TryGetValue(bankName, out var connector))
            {
                _logger.LogInformation(
                    "BankTreasuryConnectorFactory: Using registered connector for {BankName}",
                    bankName);
                return connector;
            }

            _logger.LogInformation(
                "BankTreasuryConnectorFactory: No specific connector for {BankName}, using GenericManualOpsConnector",
                bankName);
            return _defaultConnector;
        }

        public void RegisterConnector(string bankName, IBankTreasuryConnector connector)
        {
            _connectors[bankName] = connector;
            _logger.LogInformation(
                "BankTreasuryConnectorFactory: Registered connector {ConnectorType} for {BankName}",
                connector.GetType().Name, bankName);
        }
    }
}
