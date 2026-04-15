namespace FlashMint.Module.Services;

public interface IFlashMintService
{
    Task<FlashResult> ExecuteFlashMintAsync(FlashMintRequest request, CancellationToken ct = default);
    Task<FlashResult> GetFlashMintStatusAsync(string operationId, CancellationToken ct = default);
    Task<List<FlashMintRecord>> GetFlashMintHistoryAsync(string? chain, int limit = 100, CancellationToken ct = default);
    Task<FlashMintConfig> GetFlashMintConfigAsync(string chain, CancellationToken ct = default);
    Task<bool> GetHealthAsync();
}

public record FlashMintRequest(string Chain, string TokenAddress, decimal Amount, string RecipientAddress, string CallbackContract, string CallbackData, string LickSignature);
public record FlashResult(bool Success, string OperationId, string Status, string? TransactionHash, decimal Amount, string Chain, DateTime Timestamp, string? ErrorMessage);
public record FlashMintRecord(string OperationId, string Chain, string TokenAddress, decimal Amount, string RecipientAddress, string Status, string? TransactionHash, DateTime ExecutedAt);
public record FlashMintConfig(string Chain, decimal MaxMintAmount, decimal Fee, List<string> SupportedTokens);
