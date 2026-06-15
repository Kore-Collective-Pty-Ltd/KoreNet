using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.RetroOps.Models;

namespace Common.Fabric.RetroOps.Hashing
{
    public interface IReceiptHasher
    {
        string ComputeReceiptHash(RetroOpsReceipt receipt);
        string ComputeMasterHash(IEnumerable<string> perTxHashes, RetroOpsRunSummary summary);
        string CanonicalizeReceipt(RetroOpsReceipt receipt);
    }

    public interface IReceiptSigner
    {
        Task<SignatureResult> SignAsync(string data, CancellationToken cancellationToken = default);
        Task<bool> VerifyAsync(string data, string signature, CancellationToken cancellationToken = default);
        string GetSigningKeyId();
    }

    public class SignatureResult
    {
        public bool Success { get; set; }
        public string Signature { get; set; } = string.Empty;
        public string KeyId { get; set; } = string.Empty;
        public string Algorithm { get; set; } = string.Empty;
        public DateTime SignedAt { get; set; } = DateTime.UtcNow;
        public string? ErrorMessage { get; set; }
    }
}
