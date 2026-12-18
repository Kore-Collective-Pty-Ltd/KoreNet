using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using JPMPrimevalSource.Module.Models;
using Common.Fabric.Audit;

namespace JPMPrimevalSource.Module.Services
{
    public interface IImpulseOrganizer
    {
        Task<PrimevalImpulse> CreateImpulseAsync(string transactionId, string impulseType, decimal magnitude, CancellationToken ct = default);
        Task<List<PrimevalImpulse>> GetImpulseSequenceAsync(string transactionId, CancellationToken ct = default);
        Task<bool> OrganizeImpulsesAsync(string transactionId, CancellationToken ct = default);
        Task<PrimevalImpulse> PropagateImpulseAsync(string impulseId, string direction, CancellationToken ct = default);
        Task<decimal> CalculateTotalMomentumAsync(string transactionId, CancellationToken ct = default);
        Task<bool> DampenImpulseAsync(string impulseId, decimal factor, CancellationToken ct = default);
        Task<List<PrimevalImpulse>> GetActiveImpulsesAsync(CancellationToken ct = default);
    }

    public class ImpulseOrganizer : IImpulseOrganizer
    {
        private readonly ILogger<ImpulseOrganizer> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ConcurrentDictionary<string, List<PrimevalImpulse>> _transactionImpulses = new();
        private readonly ConcurrentDictionary<string, PrimevalImpulse> _impulseRegistry = new();
        private int _globalSequence = 0;

        private static readonly string[] ImpulseTypes = new[]
        {
            "INITIATION", "VALIDATION", "AUTHORIZATION", "EXECUTION",
            "SETTLEMENT", "CONFIRMATION", "RECONCILIATION", "COMPLETION",
            "COMPLIANCE", "GOVERNANCE", "AUDIT", "NOTIFICATION"
        };

        private static readonly string[] Directions = new[]
        {
            "FORWARD", "BACKWARD", "LATERAL", "VERTICAL",
            "DIAGONAL", "SPIRAL", "RADIAL", "CONVERGENT"
        };

        public ImpulseOrganizer(
            ILogger<ImpulseOrganizer> logger,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _auditTrail = auditTrail;
        }

        public async Task<PrimevalImpulse> CreateImpulseAsync(
            string transactionId,
            string impulseType,
            decimal magnitude,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Creating impulse for transaction {TransactionId}: {Type} with magnitude {Magnitude}",
                transactionId, impulseType, magnitude);

            var sequenceNumber = Interlocked.Increment(ref _globalSequence);

            var impulse = new PrimevalImpulse
            {
                ImpulseId = $"IMP-{DateTime.UtcNow:yyyyMMddHHmmss}-{GenerateSecureId(8)}",
                TransactionId = transactionId,
                ImpulseType = impulseType,
                Magnitude = magnitude,
                Direction = DetermineInitialDirection(impulseType),
                GeneratedAt = DateTime.UtcNow,
                SequenceNumber = sequenceNumber,
                Status = "ACTIVE"
            };

            _impulseRegistry[impulse.ImpulseId] = impulse;

            _transactionImpulses.AddOrUpdate(
                transactionId,
                new List<PrimevalImpulse> { impulse },
                (_, list) => { list.Add(impulse); return list; });

            await _auditTrail.LogAsync("PrimevalImpulseCreated", new
            {
                impulse.ImpulseId,
                impulse.TransactionId,
                impulse.ImpulseType,
                impulse.Magnitude,
                impulse.Direction,
                impulse.SequenceNumber
            });

            return impulse;
        }

        public async Task<List<PrimevalImpulse>> GetImpulseSequenceAsync(
            string transactionId,
            CancellationToken ct = default)
        {
            if (_transactionImpulses.TryGetValue(transactionId, out var impulses))
            {
                return impulses.OrderBy(i => i.SequenceNumber).ToList();
            }
            return new List<PrimevalImpulse>(); // Production: empty list return
        }

        public async Task<bool> OrganizeImpulsesAsync(
            string transactionId,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Organizing impulses for transaction {TransactionId}", transactionId);

            if (!_transactionImpulses.TryGetValue(transactionId, out var impulses))
            {
                return false;
            }

            var sortedImpulses = impulses
                .OrderBy(i => GetImpulseTypePriority(i.ImpulseType))
                .ThenBy(i => i.GeneratedAt)
                .ToList();

            for (int i = 0; i < sortedImpulses.Count; i++)
            {
                sortedImpulses[i].SequenceNumber = i + 1;

                if (i > 0)
                {
                    var previousDirection = sortedImpulses[i - 1].Direction;
                    sortedImpulses[i].Direction = CalculateNextDirection(previousDirection, sortedImpulses[i].ImpulseType);
                }
            }

            _transactionImpulses[transactionId] = sortedImpulses;

            await _auditTrail.LogAsync("PrimevalImpulsesOrganized", new
            {
                transactionId,
                impulseCount = sortedImpulses.Count,
                timestamp = DateTime.UtcNow
            });

            return true;
        }

        public async Task<PrimevalImpulse> PropagateImpulseAsync(
            string impulseId,
            string direction,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Propagating impulse {ImpulseId} in direction {Direction}", impulseId, direction);

            if (!_impulseRegistry.TryGetValue(impulseId, out var sourceImpulse))
            {
                throw new InvalidOperationException($"Impulse {impulseId} not found");
            }

            var propagatedImpulse = new PrimevalImpulse
            {
                ImpulseId = $"IMP-{DateTime.UtcNow:yyyyMMddHHmmss}-{GenerateSecureId(8)}",
                TransactionId = sourceImpulse.TransactionId,
                ImpulseType = $"PROPAGATED_{sourceImpulse.ImpulseType}",
                Magnitude = sourceImpulse.Magnitude * 0.9m,
                Direction = direction,
                GeneratedAt = DateTime.UtcNow,
                SequenceNumber = Interlocked.Increment(ref _globalSequence),
                Status = "PROPAGATING"
            };

            _impulseRegistry[propagatedImpulse.ImpulseId] = propagatedImpulse;

            if (_transactionImpulses.TryGetValue(sourceImpulse.TransactionId, out var impulses))
            {
                impulses.Add(propagatedImpulse);
            }

            await _auditTrail.LogAsync("PrimevalImpulsePropagated", new
            {
                sourceImpulseId = impulseId,
                propagatedImpulseId = propagatedImpulse.ImpulseId,
                direction,
                newMagnitude = propagatedImpulse.Magnitude
            });

            return propagatedImpulse;
        }

        public async Task<decimal> CalculateTotalMomentumAsync(
            string transactionId,
            CancellationToken ct = default)
        {
            if (!_transactionImpulses.TryGetValue(transactionId, out var impulses))
            {
                return 0m;
            }

            var totalMomentum = impulses
                .Where(i => i.Status == "ACTIVE" || i.Status == "PROPAGATING")
                .Sum(i => i.Magnitude * GetDirectionMultiplier(i.Direction));

            await _auditTrail.LogAsync("PrimevalMomentumCalculated", new
            {
                transactionId,
                totalMomentum,
                activeImpulses = impulses.Count(i => i.Status == "ACTIVE"),
                timestamp = DateTime.UtcNow
            });

            return totalMomentum;
        }

        public async Task<bool> DampenImpulseAsync(
            string impulseId,
            decimal factor,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Dampening impulse {ImpulseId} by factor {Factor}", impulseId, factor);

            if (!_impulseRegistry.TryGetValue(impulseId, out var impulse))
            {
                return false;
            }

            var originalMagnitude = impulse.Magnitude;
            impulse.Magnitude *= (1 - factor);

            if (impulse.Magnitude < 0.01m)
            {
                impulse.Status = "DAMPENED";
                impulse.Magnitude = 0m;
            }

            await _auditTrail.LogAsync("PrimevalImpulseDampened", new
            {
                impulseId,
                originalMagnitude,
                newMagnitude = impulse.Magnitude,
                factor,
                newStatus = impulse.Status
            });

            return true;
        }

        public async Task<List<PrimevalImpulse>> GetActiveImpulsesAsync(CancellationToken ct = default)
        {
            return _impulseRegistry.Values
                .Where(i => i.Status == "ACTIVE" || i.Status == "PROPAGATING")
                .OrderBy(i => i.SequenceNumber)
                .ToList();
        }

        private string DetermineInitialDirection(string impulseType)
        {
            return impulseType.ToUpper() switch
            {
                "INITIATION" => "FORWARD",
                "VALIDATION" => "LATERAL",
                "AUTHORIZATION" => "VERTICAL",
                "EXECUTION" => "FORWARD",
                "SETTLEMENT" => "CONVERGENT",
                "CONFIRMATION" => "RADIAL",
                "RECONCILIATION" => "SPIRAL",
                "COMPLETION" => "CONVERGENT",
                "COMPLIANCE" => "LATERAL",
                "GOVERNANCE" => "VERTICAL",
                "AUDIT" => "BACKWARD",
                "NOTIFICATION" => "RADIAL",
                _ => "FORWARD"
            };
        }

        private int GetImpulseTypePriority(string impulseType)
        {
            return impulseType.ToUpper() switch
            {
                "INITIATION" => 1,
                "VALIDATION" => 2,
                "COMPLIANCE" => 3,
                "AUTHORIZATION" => 4,
                "GOVERNANCE" => 5,
                "EXECUTION" => 6,
                "SETTLEMENT" => 7,
                "RECONCILIATION" => 8,
                "CONFIRMATION" => 9,
                "AUDIT" => 10,
                "NOTIFICATION" => 11,
                "COMPLETION" => 12,
                _ => 99
            };
        }

        private string CalculateNextDirection(string previousDirection, string impulseType)
        {
            var directionIndex = Array.IndexOf(Directions, previousDirection);
            if (directionIndex < 0) directionIndex = 0;

            var typeOffset = GetImpulseTypePriority(impulseType) % Directions.Length;
            var newIndex = (directionIndex + typeOffset) % Directions.Length;

            return Directions[newIndex];
        }

        private decimal GetDirectionMultiplier(string direction)
        {
            return direction.ToUpper() switch
            {
                "FORWARD" => 1.0m,
                "BACKWARD" => -0.5m,
                "LATERAL" => 0.7m,
                "VERTICAL" => 0.8m,
                "DIAGONAL" => 0.85m,
                "SPIRAL" => 0.9m,
                "RADIAL" => 0.75m,
                "CONVERGENT" => 1.2m,
                _ => 1.0m
            };
        }

        private static string GenerateSecureId(int length)
        {
            var bytes = new byte[length / 2];
            RandomNumberGenerator.Fill(bytes);
            return Convert.ToHexString(bytes).ToUpperInvariant();
        }
    }
}
