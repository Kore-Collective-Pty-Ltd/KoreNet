namespace KoreOrch.Module.Services;

public interface IKoreOrchService
{
    Task<ConvertResult> ConvertAsync(string valuationId);
    Task<AuditResult> AuditAsync(string token, string profile);
    Task<PostResult> PostAsync(string token, string auditId, string[] flows, string release);
    Task<RevokeResult> RevokeAsync(string postId, string reason, string operatorId);
    Task<RecursiveMirrorResult> RecursiveMirrorAsync(string postId, int maxAttempts, int backoffMs);
}

public record ConvertResult(string LiquidityToken, string Status, string Signed);
public record AuditResult(string AuditId, string Status, string Signature);
public record PostResult(string PostId, string Status);
public record RevokeResult(string PostId, string Status, string ReversalInstructions);
public record RecursiveMirrorResult(string PostId, string Status, int AttemptsUsed);
