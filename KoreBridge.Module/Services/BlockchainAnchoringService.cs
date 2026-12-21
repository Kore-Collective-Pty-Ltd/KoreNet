using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.KoreChain;
using Common.Fabric.Logging;
using Microsoft.Extensions.Logging;

namespace KoreBridge.Module.Services;

public interface IBlockchainAnchoringService
{
    Task<AnchoringResult> AnchorTransactionAsync(
        string koreId,
        string transactionHash,
        string sourceChain,
        string destinationChain,
        double amount,
        string currency,
        Dictionary<string, string>? metadata = null,
        CancellationToken ct = default);

    Task<BroadcastResult> BroadcastToExplorersAsync(
        string koreId,
        string transactionHash,
        List<string> targetChains,
        CancellationToken ct = default);
}

public record AnchoringResult(
    bool Success,
    string AnchorHash,
    string TxId,
    string Network,
    DateTimeOffset Timestamp,
    string? CertificateJson,
    string? Error = null);

public record BroadcastResult(
    bool Success,
    Dictionary<string, bool> ChainResults,
    string? Error = null);

public class BlockchainAnchoringService : IBlockchainAnchoringService
{
    private readonly IKoreChainClient _koreChainClient;
    private readonly ILogger<BlockchainAnchoringService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;

    private static readonly Dictionary<string, string> ChainExplorerUrls = new()
    {
        ["ethereum"] = "https://etherscan.io/tx/",
        ["polygon"] = "https://polygonscan.com/tx/",
        ["bsc"] = "https://bscscan.com/tx/",
        ["avalanche"] = "https://snowtrace.io/tx/",
        ["arbitrum"] = "https://arbiscan.io/tx/",
        ["optimism"] = "https://optimistic.etherscan.io/tx/",
        ["base"] = "https://basescan.org/tx/",
        ["fantom"] = "https://ftmscan.com/tx/",
        ["celo"] = "https://celoscan.io/tx/",
        ["moonbeam"] = "https://moonscan.io/tx/",
        ["cronos"] = "https://cronoscan.com/tx/",
        ["gnosis"] = "https://gnosisscan.io/tx/",
        ["aurora"] = "https://aurorascan.dev/tx/",
        ["harmony"] = "https://explorer.harmony.one/tx/",
        ["linea"] = "https://lineascan.build/tx/",
        ["scroll"] = "https://scrollscan.com/tx/",
        ["zksync"] = "https://explorer.zksync.io/tx/",
        ["mantle"] = "https://explorer.mantle.xyz/tx/",
        ["metis"] = "https://andromeda-explorer.metis.io/tx/",
        ["kava"] = "https://explorer.kava.io/tx/",
        ["klaytn"] = "https://scope.klaytn.com/tx/",
        
        ["tron"] = "https://tronscan.org/#/transaction/",
        ["solana"] = "https://solscan.io/tx/",
        ["bitcoin"] = "https://blockchair.com/bitcoin/transaction/",
        ["cardano"] = "https://cardanoscan.io/transaction/",
        ["polkadot"] = "https://polkadot.subscan.io/extrinsic/",
        ["cosmos"] = "https://www.mintscan.io/cosmos/txs/",
        ["near"] = "https://explorer.near.org/transactions/",
        ["algorand"] = "https://algoexplorer.io/tx/",
        ["stellar"] = "https://stellarchain.io/tx/",
        ["ripple"] = "https://xrpscan.com/tx/",
        ["hedera"] = "https://hashscan.io/mainnet/transaction/",
        ["aptos"] = "https://explorer.aptoslabs.com/txn/",
        ["sui"] = "https://suiscan.xyz/mainnet/tx/",
        ["ton"] = "https://tonscan.org/tx/",
        ["flow"] = "https://flowscan.org/transaction/",
        
        ["zkevm"] = "https://zkevm.polygonscan.com/tx/",
        ["starknet"] = "https://starkscan.co/tx/",
        ["immutablex"] = "https://immutascan.io/tx/",
        ["loopring"] = "https://explorer.loopring.io/tx/",
        
        ["korechain"] = "https://explorer.korenet.cloud/tx/"
    };

    public BlockchainAnchoringService(
        IKoreChainClient koreChainClient,
        ILogger<BlockchainAnchoringService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger)
    {
        _koreChainClient = koreChainClient;
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
    }

    public async Task<AnchoringResult> AnchorTransactionAsync(
        string koreId,
        string transactionHash,
        string sourceChain,
        string destinationChain,
        double amount,
        string currency,
        Dictionary<string, string>? metadata = null,
        CancellationToken ct = default)
    {
        try
        {
            await _structuredLogger.LogInformationAsync("BlockchainAnchoring.Start", new
            {
                koreId,
                transactionHash,
                sourceChain,
                destinationChain,
                amount,
                currency
            });

            var uetr = GenerateUetr(koreId, transactionHash);
            
            var pid = GeneratePid(sourceChain, destinationChain);

            var artifacts = new List<(string Type, string Uri, string Hash)>
            {
                ("transaction", $"{GetExplorerUrl(sourceChain)}{transactionHash}", ComputeHash(transactionHash)),
                ("korenet_metadata", $"korenet://transactions/{koreId}", ComputeHash(koreId))
            };

            if (metadata != null)
            {
                foreach (var (key, value) in metadata)
                {
                    artifacts.Add(("metadata", $"korenet://metadata/{key}", ComputeHash(value)));
                }
            }

            artifacts.Add(("bridge", $"korenet://bridge/{sourceChain}-{destinationChain}", 
                ComputeHash($"{sourceChain}-{destinationChain}-{amount}-{currency}")));

            var anchorRequest = new AnchorRequest(uetr, pid, koreId, artifacts);
            var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorRequest, ct);

            await _auditTrail.LogAsync("BlockchainAnchoring.Success", new
            {
                koreId,
                transactionHash,
                anchorHash = anchorResult.AnchorHash,
                txId = anchorResult.TxId,
                network = anchorResult.Network,
                timestamp = anchorResult.Timestamp,
                sourceChain,
                destinationChain,
                amount,
                currency,
                uetr,
                pid
            });

            await _structuredLogger.LogInformationAsync("BlockchainAnchoring.Complete", new
            {
                koreId,
                anchorHash = anchorResult.AnchorHash,
                txId = anchorResult.TxId
            });

            return new AnchoringResult(
                Success: true,
                AnchorHash: anchorResult.AnchorHash,
                TxId: anchorResult.TxId,
                Network: anchorResult.Network,
                Timestamp: anchorResult.Timestamp,
                CertificateJson: anchorResult.CertificateJson);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error anchoring transaction {TransactionHash} for KoreID {KoreId}", 
                transactionHash, koreId);
            
            await _auditTrail.LogAsync("BlockchainAnchoring.Error", new
            {
                koreId,
                transactionHash,
                error = ex.Message,
                stackTrace = ex.StackTrace
            });

            return new AnchoringResult(
                Success: false,
                AnchorHash: string.Empty,
                TxId: string.Empty,
                Network: string.Empty,
                Timestamp: DateTimeOffset.UtcNow,
                CertificateJson: null,
                Error: ex.Message);
        }
    }

    public async Task<BroadcastResult> BroadcastToExplorersAsync(
        string koreId,
        string transactionHash,
        List<string> targetChains,
        CancellationToken ct = default)
    {
        try
        {
            await _structuredLogger.LogInformationAsync("BlockchainBroadcast.Start", new
            {
                koreId,
                transactionHash,
                targetChains = string.Join(",", targetChains)
            });

            var chainResults = new Dictionary<string, bool>();

            var broadcastTasks = targetChains.Select(async chain =>
            {
                try
                {
                    var uetr = GenerateUetr(koreId, transactionHash);
                    var pid = GeneratePid("korenet", chain);

                    await _koreChainClient.BroadcastAsync(koreId, uetr, pid, transactionHash, ct);
                    
                    await _auditTrail.LogAsync("BlockchainBroadcast.ChainSuccess", new
                    {
                        koreId,
                        transactionHash,
                        chain,
                        explorerUrl = GetExplorerUrl(chain) + transactionHash
                    });

                    return (chain, success: true);
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Failed to broadcast to {Chain} for transaction {TransactionHash}", 
                        chain, transactionHash);
                    
                    await _auditTrail.LogAsync("BlockchainBroadcast.ChainError", new
                    {
                        koreId,
                        transactionHash,
                        chain,
                        error = ex.Message
                    });

                    return (chain, success: false);
                }
            });

            var results = await Task.WhenAll(broadcastTasks);
            
            foreach (var (chain, success) in results)
            {
                chainResults[chain] = success;
            }

            var overallSuccess = chainResults.Values.Any(s => s);

            await _structuredLogger.LogInformationAsync("BlockchainBroadcast.Complete", new
            {
                koreId,
                transactionHash,
                successfulChains = chainResults.Count(kvp => kvp.Value),
                totalChains = chainResults.Count
            });

            return new BroadcastResult(
                Success: overallSuccess,
                ChainResults: chainResults);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error broadcasting transaction {TransactionHash} for KoreID {KoreId}", 
                transactionHash, koreId);
            
            await _auditTrail.LogAsync("BlockchainBroadcast.Error", new
            {
                koreId,
                transactionHash,
                error = ex.Message
            });

            return new BroadcastResult(
                Success: false,
                ChainResults: new Dictionary<string, bool>(),
                Error: ex.Message);
        }
    }

    private string GenerateUetr(string koreId, string transactionHash)
    {
        var combined = $"{koreId}-{transactionHash}";
        var hash = System.Security.Cryptography.SHA256.HashData(
            System.Text.Encoding.UTF8.GetBytes(combined));
        var hex = BitConverter.ToString(hash).Replace("-", "").ToLower();
        
        return $"{hex.Substring(0, 8)}-{hex.Substring(8, 4)}-{hex.Substring(12, 4)}-{hex.Substring(16, 4)}-{hex.Substring(20, 12)}";
    }

    private string GeneratePid(string sourceChain, string destinationChain)
    {
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var combined = $"{sourceChain}-{destinationChain}-{timestamp}";
        var hash = System.Security.Cryptography.SHA256.HashData(
            System.Text.Encoding.UTF8.GetBytes(combined));
        return BitConverter.ToString(hash).Replace("-", "").Substring(0, 16).ToUpper();
    }

    private string ComputeHash(string input)
    {
        var hash = System.Security.Cryptography.SHA256.HashData(
            System.Text.Encoding.UTF8.GetBytes(input));
        return BitConverter.ToString(hash).Replace("-", "").ToLower();
    }

    private string GetExplorerUrl(string chain)
    {
        var chainLower = chain.ToLower();
        return ChainExplorerUrls.TryGetValue(chainLower, out var url) 
            ? url 
            : $"https://{chainLower}scan.com/tx/";
    }
}
