using System.Text.Json;

namespace Sentinel.Core.Models;

public class ProcessResult
{
    public bool IsSuccess { get; set; }
    public ProcessStatus Status { get; set; }
    public string Message { get; set; } = string.Empty;
    public JsonElement? Data { get; set; }
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string? ErrorCode { get; set; }
    public Dictionary<string, object> Metadata { get; set; } = new();

    public static ProcessResult Success(string message = "Operation completed successfully", JsonElement? data = null)
    {
        return new ProcessResult
        {
            IsSuccess = true,
            Status = ProcessStatus.Success,
            Message = message,
            Data = data
        };
    }

    public static ProcessResult Success(object? data = null)
    {
        return new ProcessResult
        {
            IsSuccess = true,
            Status = ProcessStatus.Success,
            Message = "Operation completed successfully",
            Data = data != null ? JsonSerializer.SerializeToElement(data) : null
        };
    }

    public static ProcessResult Failed(string message, string? errorCode = null)
    {
        return new ProcessResult
        {
            IsSuccess = false,
            Status = ProcessStatus.Failed,
            Message = message,
            ErrorCode = errorCode
        };
    }

    public static ProcessResult Failure(string message, string? errorCode = null)
        => Failed(message, errorCode);

    public static ProcessResult Rejected(string reason)
    {
        return new ProcessResult
        {
            IsSuccess = false,
            Status = ProcessStatus.Rejected,
            Message = reason
        };
    }

    public static ProcessResult Pending(string message = "Operation is pending")
    {
        return new ProcessResult
        {
            IsSuccess = false,
            Status = ProcessStatus.Pending,
            Message = message
        };
    }
}

public enum ProcessStatus
{
    Success,
    Failed,
    Rejected,
    Pending,
    InProgress,
    Cancelled,
    Timeout
}

public class SignatureValidationResult
{
    public bool IsValid { get; set; }
    public string Reason { get; set; } = string.Empty;
}

public class PersonaSignatureRequirements
{
    public string RequiredSignatureLevel { get; set; } = string.Empty;
    public int MinKeyStrength { get; set; }
    public int RequiredApprovers { get; set; } = 1;
    public string[] AllowedOperations { get; set; } = Array.Empty<string>();
}
