using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Sentinel.Core.Services.Expert.BlockchainIntegration;

public interface IMultiChainExpertService
{
    Task<CrossChainBridgeResult> ExecuteCrossChainBridgeAsync(BridgeRequest request, CancellationToken cancellationToken = default);
    Task<AtomicSwapResult> PerformAtomicSwapAsync(AtomicSwapRequest request, CancellationToken cancellationToken = default);
    Task<BlockchainAnchoringResult> AnchorToBlockchainAsync(AnchoringRequest request, CancellationToken cancellationToken = default);
    Task<SmartContractDeploymentResult> DeploySmartContractAsync(SmartContractRequest request, CancellationToken cancellationToken = default);
    Task<MultiSigTransactionResult> ExecuteMultiSigTransactionAsync(MultiSigRequest request, CancellationToken cancellationToken = default);
}

public interface IBlockchainOracleService
{
    Task<OracleDataResult> FetchOracleDataAsync(OracleRequest request, CancellationToken cancellationToken = default);
    Task<PriceFeedResult> GetRealTimePriceFeedAsync(string assetPair, CancellationToken cancellationToken = default);
    Task<CrossChainVerificationResult> VerifyCrossChainDataAsync(string sourceChain, string transactionHash, CancellationToken cancellationToken = default);
}

public class BridgeRequest
{
    public string SourceChain { get; set; } = string.Empty;
    public string DestinationChain { get; set; } = string.Empty;
    public string Asset { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string RecipientAddress { get; set; } = string.Empty;
}

public class CrossChainBridgeResult
{
    public bool Success { get; set; }
    public string SourceTxHash { get; set; } = string.Empty;
    public string DestinationTxHash { get; set; } = string.Empty;
    public TimeSpan BridgingTime { get; set; }
    public string BridgeProtocol { get; set; } = string.Empty;
}

public class AtomicSwapRequest
{
    public string ChainA { get; set; } = string.Empty;
    public string ChainB { get; set; } = string.Empty;
    public string AssetA { get; set; } = string.Empty;
    public string AssetB { get; set; } = string.Empty;
    public decimal AmountA { get; set; }
    public decimal AmountB { get; set; }
    public TimeSpan Timeout { get; set; }
}

public class AtomicSwapResult
{
    public bool Success { get; set; }
    public string HTLCAddressA { get; set; } = string.Empty;
    public string HTLCAddressB { get; set; } = string.Empty;
    public string SecretHash { get; set; } = string.Empty;
    public DateTime ExpirationTime { get; set; }
}

public class AnchoringRequest
{
    public string DataHash { get; set; } = string.Empty;
    public List<string> TargetChains { get; set; } = new();
    public Dictionary<string, object> Metadata { get; set; } = new();
}

public class BlockchainAnchoringResult
{
    public Dictionary<string, string> ChainTransactionHashes { get; set; } = new();
    public DateTime AnchoredAt { get; set; }
    public bool AllChainsSucceeded { get; set; }
}

public class SmartContractRequest
{
    public string ChainId { get; set; } = string.Empty;
    public byte[] ByteCode { get; set; } = Array.Empty<byte>();
    public string ABI { get; set; } = string.Empty;
    public Dictionary<string, object> ConstructorArgs { get; set; } = new();
}

public class SmartContractDeploymentResult
{
    public bool Success { get; set; }
    public string ContractAddress { get; set; } = string.Empty;
    public string TransactionHash { get; set; } = string.Empty;
    public long GasUsed { get; set; }
}

public class MultiSigRequest
{
    public string ChainId { get; set; } = string.Empty;
    public string ContractAddress { get; set; } = string.Empty;
    public string FunctionName { get; set; } = string.Empty;
    public List<object> Parameters { get; set; } = new();
    public List<string> RequiredSigners { get; set; } = new();
}

public class MultiSigTransactionResult
{
    public bool Success { get; set; }
    public string TransactionHash { get; set; } = string.Empty;
    public int SignaturesCollected { get; set; }
    public int SignaturesRequired { get; set; }
}

public class OracleRequest
{
    public string DataSource { get; set; } = string.Empty;
    public string QueryType { get; set; } = string.Empty;
    public Dictionary<string, string> Parameters { get; set; } = new();
}

public class OracleDataResult
{
    public object Data { get; set; } = new();
    public DateTime Timestamp { get; set; }
    public List<string> DataSources { get; set; } = new();
    public double Confidence { get; set; }
}

public class PriceFeedResult
{
    public string AssetPair { get; set; } = string.Empty;
    public decimal Price { get; set; }
    public DateTime Timestamp { get; set; }
    public List<PriceSource> Sources { get; set; } = new();
}

public class PriceSource
{
    public string SourceName { get; set; } = string.Empty;
    public decimal Price { get; set; }
    public double Weight { get; set; }
}

public class CrossChainVerificationResult
{
    public bool IsVerified { get; set; }
    public string SourceChain { get; set; } = string.Empty;
    public string TransactionHash { get; set; } = string.Empty;
    public Dictionary<string, object> VerificationData { get; set; } = new();
}
