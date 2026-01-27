using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using OmniView.Core.Models;

namespace OmniView.Core.Interfaces
{
    public interface ILickVisibilityEnforcer
    {
        Task<VisibilityEnforcementResult> EnforceVisibilityAsync(
            TransactionUnified transaction,
            VisibilityState targetState,
            LickLevel level = LickLevel.Standard,
            CancellationToken ct = default);
        
        Task<List<VisibilityEnforcementResult>> EnforceVisibilityBatchAsync(
            List<TransactionUnified> transactions,
            VisibilityState targetState,
            LickLevel level = LickLevel.Standard,
            CancellationToken ct = default);
        
        Task<AnchorResult> AnchorTransactionAsync(
            TransactionUnified transaction,
            AnchorType anchorType = AnchorType.UllAndBlockchain,
            CancellationToken ct = default);
        
                Task<LickSignatureResult> GenerateLickSignatureAsync(
                    TransactionUnified transaction,
                    LickLevel level,
                    CancellationToken ct = default);
        
                Task<LickValidationResult> ValidateLickSignatureAsync(
                    TransactionUnified transaction,
                    CancellationToken ct = default);
        
                Task<MultiSigResult> ValidateMultiSignatureAsync(
                    TransactionUnified transaction,
                    List<LickSignature> signatures,
                    int threshold,
                    CancellationToken ct = default);
    }

        public interface ISovereignLickEnforcer : ILickVisibilityEnforcer
        {
            Task<SovereignCorrectionResult> ApplySovereignCorrectionAsync(
                SovereignCorrectionRequest request,
                CancellationToken ct = default);
        
            Task<SovereignOverrideResult> ApplySovereignOverrideAsync(
                SovereignOverrideRequest request,
                CancellationToken ct = default);
        }

        public interface IUniversalLickEnforcer : ILickVisibilityEnforcer
        {
            Task<CrossSystemAssertionResult> AssertCrossSystemVisibilityAsync(
                TransactionUnified transaction,
                List<string> targetSystems,
                CancellationToken ct = default);
        
            Task<KrptTriggerResult> TriggerKrptAsync(
                KrptTriggerRequest request,
                CancellationToken ct = default);
        
            Task<UvEventResult> EmitUvEventAsync(
                TransactionUnified transaction,
                UvEventType eventType,
                CancellationToken ct = default);
        }

    public enum LickLevel
    {
        Standard,
        Sovereign,
        Universal
    }

    public enum AnchorType
    {
        UllOnly,
        BlockchainOnly,
        UllAndBlockchain
    }

        public class AnchorResult
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            public bool Success { get; set; }
            public string? ErrorMessage { get; set; }
        
            public string TransactionId { get; set; } = string.Empty;
            public string Hash { get; set; } = string.Empty;
            public string AnchorHash { get; set; } = string.Empty;
            public AnchorType AnchorType { get; set; }
        
            public bool UllAnchored { get; set; }
            public string? UllRid { get; set; }
            public List<string> UllBroadcastTargets { get; set; } = new();
            public Dictionary<string, bool> UllBroadcastStatus { get; set; } = new();
        
            public bool BlockchainAnchored { get; set; }
            public string? BlockchainNetwork { get; set; }
            public string? BlockchainTxHash { get; set; }
            public long? BlockNumber { get; set; }
        
            public DateTime AnchoredAt { get; set; } = DateTime.UtcNow;
            public string AnchoredBy { get; set; } = string.Empty;
        }

    public class LickSignatureResult
    {
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        
        public string Signature { get; set; } = string.Empty;
        public string Timestamp { get; set; } = string.Empty;
        public string Nonce { get; set; } = string.Empty;
        public string SignerId { get; set; } = string.Empty;
        public LickLevel Level { get; set; }
        public string Algorithm { get; set; } = "HMAC-SHA256";
        
        public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;
    }

        public class LickValidationResult
        {
            public bool IsValid { get; set; }
            public string? ErrorMessage { get; set; }
        
            public string TransactionId { get; set; } = string.Empty;
            public string SignerId { get; set; } = string.Empty;
            public LickLevel Level { get; set; }
            public string ValidationMethod { get; set; } = string.Empty;
            public string ComplianceLevel { get; set; } = string.Empty;
            public DateTime? SignedAt { get; set; }
        
            public DateTime ValidatedAt { get; set; } = DateTime.UtcNow;
        }

    public class LickSignature
    {
        public string SignerId { get; set; } = string.Empty;
        public string Signature { get; set; } = string.Empty;
        public string Payload { get; set; } = string.Empty;
        public string Timestamp { get; set; } = string.Empty;
        public LickLevel Level { get; set; }
    }

        public class MultiSigResult
        {
            public bool IsValid { get; set; }
            public string? ErrorMessage { get; set; }
        
            public string TransactionId { get; set; } = string.Empty;
            public int RequiredThreshold { get; set; }
            public int ProvidedSignatures { get; set; }
            public int RequiredSignatures { get; set; }
            public int ReceivedSignatures { get; set; }
            public int ValidSignatures { get; set; }
            public int ValidSignatureCount { get; set; }
            public List<string> ValidSignerIds { get; set; } = new();
            public List<string> ValidSigners { get; set; } = new();
            public List<string> InvalidSignerIds { get; set; } = new();
        
            public DateTime ValidatedAt { get; set; } = DateTime.UtcNow;
        }

        public class SovereignCorrectionRequest
        {
            public string TransactionId { get; set; } = string.Empty;
            public TransactionUnified Transaction { get; set; } = new();
            public string CorrectionType { get; set; } = string.Empty;
            public string Reason { get; set; } = string.Empty;
            public string AuthorizedBy { get; set; } = string.Empty;
            public Dictionary<string, object> Corrections { get; set; } = new();
            public List<LickSignature> AuthorizationSignatures { get; set; } = new();
        }

        public class SovereignCorrectionResult
        {
            public bool Success { get; set; }
            public string? ErrorMessage { get; set; }
        
            // PRODUCTION: ID generation requires real KoreID service integration
            // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            public string TransactionId { get; set; } = string.Empty;
            public string CorrectionType { get; set; } = string.Empty;
            public Dictionary<string, object> AppliedCorrections { get; set; } = new();
        
            public string? SovereignSignature { get; set; }
            public string? SovereignSignerId { get; set; }
            public List<string> AuditTrail { get; set; } = new();
        
            public string AuthorizedBy { get; set; } = string.Empty;
            public DateTime AppliedAt { get; set; } = DateTime.UtcNow;
        }

        public class SovereignOverrideRequest
        {
            public string TransactionId { get; set; } = string.Empty;
            public TransactionUnified Transaction { get; set; } = new();
            public string OverrideType { get; set; } = string.Empty;
            public string Reason { get; set; } = string.Empty;
            public string AuthorizedBy { get; set; } = string.Empty;
            public VisibilityState TargetState { get; set; }
            public HoldState? TargetHoldState { get; set; }
            public List<LickSignature> AuthorizationSignatures { get; set; } = new();
        }

        public class SovereignOverrideResult
        {
            public bool Success { get; set; }
            public string? ErrorMessage { get; set; }
        
            // PRODUCTION: ID generation requires real KoreID service integration
            // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            public string TransactionId { get; set; } = string.Empty;
            public string OverrideType { get; set; } = string.Empty;
        
            public string? SovereignSignature { get; set; }
            public string? PreviousState { get; set; }
            public string? NewState { get; set; }
        
            public string AuthorizedBy { get; set; } = string.Empty;
            public DateTime AppliedAt { get; set; } = DateTime.UtcNow;
        }

        public class CrossSystemAssertionResult
        {
            public bool Success { get; set; }
            public string? ErrorMessage { get; set; }
        
            // PRODUCTION: ID generation requires real KoreID service integration
            // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            public string TransactionId { get; set; } = string.Empty;
            public string? UniversalSignature { get; set; }
            public List<string> TargetSystems { get; set; } = new();
            public Dictionary<string, bool> SystemAssertions { get; set; } = new();
        
            public DateTime AssertedAt { get; set; } = DateTime.UtcNow;
        }

        public class KrptTriggerRequest
        {
            public string TransactionId { get; set; } = string.Empty;
            public string TriggerType { get; set; } = string.Empty;
            public string Payload { get; set; } = string.Empty;
            public Dictionary<string, object> Parameters { get; set; } = new();
        }

        public class KrptTriggerResult
        {
            public bool Success { get; set; }
            public string? ErrorMessage { get; set; }
        
            // PRODUCTION: ID generation requires real KoreID service integration
            // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            public string TransactionId { get; set; } = string.Empty;
            public string TriggerType { get; set; } = string.Empty;
            public string? Response { get; set; }
        
            public DateTime TriggeredAt { get; set; } = DateTime.UtcNow;
        }

    public enum UvEventType
    {
        TransactionCreated,
        TransactionUpdated,
        VisibilityChanged,
        HoldApplied,
        HoldReleased,
        ComplianceValidated,
        Anchored,
        Settled,
        Completed
    }

    public class UvEventResult
    {
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        
        // PRODUCTION: ID generation requires real KoreID service integration
        // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
        public string TransactionId { get; set; } = string.Empty;
        public UvEventType EventType { get; set; }
        
        public List<string> BroadcastTargets { get; set; } = new();
        public Dictionary<string, bool> BroadcastStatus { get; set; } = new();
        
        public DateTime EmittedAt { get; set; } = DateTime.UtcNow;
    }
}
