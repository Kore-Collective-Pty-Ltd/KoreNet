using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.Common.Enums;
using System.Security.Cryptography;

namespace Common.Fabric.Services.PostSettlement
{
    public interface IFreezeEngine
    {
        Task<FreezeResult> FreezePaymentAsync(FreezeRequest request, CancellationToken ct = default);
        Task<bool> IsPaymentFrozenAsync(Guid paymentId, CancellationToken ct = default);
        Task<FreezeValidationResult> ValidateRerunAllowedAsync(Guid paymentId, string actor, CancellationToken ct = default);
        Task<FreezeValidationResult> ValidateCommandAllowedAsync(Guid paymentId, string commandType, string actor, CancellationToken ct = default);
        Task<UnfreezeResult> RequestUnfreezeAsync(UnfreezeRequest request, CancellationToken ct = default);
    }

    public class FreezeRequest
    {
        public Guid PaymentId { get; set; }
        public Guid KoreId { get; set; }
        public PaymentState NewState { get; set; }
        public FreezeReason Reason { get; set; }
        public string Actor { get; set; } = "SYSTEM";
        public Guid CorrelationId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
        public List<Guid> EvidenceIds { get; set; } = new();
        public string? Notes { get; set; }
    }

    public class FreezeResult
    {
        public bool Success { get; set; }
        public Guid PaymentId { get; set; }
        public bool WasAlreadyFrozen { get; set; }
        public DateTime? FrozenAt { get; set; }
        public FreezeReason? Reason { get; set; }
        public Guid? TransitionId { get; set; }
        public string? ErrorMessage { get; set; }
        public string? ErrorCode { get; set; }
    }

    public class FreezeValidationResult
    {
        public bool IsAllowed { get; set; }
        public bool IsFrozen { get; set; }
        public PaymentState CurrentState { get; set; }
        public FreezeReason? FreezeReason { get; set; }
        public DateTime? FrozenAt { get; set; }
        public string? RejectionCode { get; set; }
        public string? RejectionMessage { get; set; }
        public List<Guid> EvidenceIds { get; set; } = new();
        public List<string> AllowedCommands { get; set; } = new();
    }

    public class UnfreezeRequest
    {
        public Guid PaymentId { get; set; }
        public string Actor { get; set; } = string.Empty;
        public string LickSignatureToken { get; set; } = string.Empty;
        public Guid? LickSignatureId { get; set; }
        public string Justification { get; set; } = string.Empty;
        public Guid CorrelationId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
        public bool SupervisorOverride { get; set; } = false;
    }

    public class UnfreezeResult
    {
        public bool Success { get; set; }
        public Guid PaymentId { get; set; }
        public bool LickVerified { get; set; }
        public Guid? LickSignatureId { get; set; }
        public string? ErrorMessage { get; set; }
        public string? ErrorCode { get; set; }
    }
}
