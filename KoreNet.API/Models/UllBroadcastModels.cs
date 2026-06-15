using System;
using System.Collections.Generic;

namespace KoreNet.API.Models
{
    public class UllBroadcastRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string? Uetr { get; set; }
        public string? Pid { get; set; }
        public List<string> BroadcastSystems { get; set; } = new List<string>();
        public object? TransactionData { get; set; }
        public bool IncludeKyc { get; set; } = false;
        public bool IncludeAml { get; set; } = false;
        public bool IncludeProofOfReserves { get; set; } = false;
        public bool IncludeValidations { get; set; } = true;
        public bool IncludeCertificates { get; set; } = true;
    }

    public class UllBroadcastResult
    {
        public string KoreId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public bool Success { get; set; }
        public DateTime BroadcastedAt { get; set; }
        public List<SystemBroadcastResult> SystemResults { get; set; } = new List<SystemBroadcastResult>();
        public string? TxHash { get; set; }
        public List<string> Errors { get; set; } = new List<string>();
    }

    public class SystemBroadcastResult
    {
        public string SystemName { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime BroadcastedAt { get; set; }
        public string? MessageId { get; set; }
        public string? ErrorMessage { get; set; }
    }
}
