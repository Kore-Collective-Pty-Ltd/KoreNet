// KoreChainAnchorSubmitter.cs
// Real IChainAnchorSubmitter: signs and broadcasts an anchor transaction to KoreChain
// and returns the confirmed receipt. Never synthesises a hash - a failure returns null
// so callers fail closed.

using System;
using System.Numerics;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.FinancialTruthEnforcement.Interfaces;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Nethereum.Hex.HexConvertors.Extensions;
using Nethereum.Hex.HexTypes;
using Nethereum.Web3;
using Nethereum.Web3.Accounts;

namespace KoreNet.API.Services.KoreChain;

/// <summary>
/// Anchors a hash on KoreChain via the KoreChainNotary contract. The transaction hash
/// and block number returned come from the mined receipt, and the record is readable
/// back out of contract storage, so both are independently verifiable on-chain.
/// </summary>
public sealed class KoreChainAnchorSubmitter : IChainAnchorSubmitter
{
    // anchorDocumentSet(bytes32 rootHash, string refId, string metaJsonCid)
    private const string NotaryAbi =
        "[{\"inputs\":[{\"name\":\"rootHash\",\"type\":\"bytes32\"}," +
        "{\"name\":\"refId\",\"type\":\"string\"}," +
        "{\"name\":\"metaJsonCid\",\"type\":\"string\"}]," +
        "\"name\":\"anchorDocumentSet\",\"outputs\":[]," +
        "\"stateMutability\":\"nonpayable\",\"type\":\"function\"}]";

    private readonly IConfiguration _configuration;
    private readonly ILogger<KoreChainAnchorSubmitter> _logger;

    public KoreChainAnchorSubmitter(
        IConfiguration configuration,
        ILogger<KoreChainAnchorSubmitter> logger)
    {
        _configuration = configuration;
        _logger = logger;
    }

    public async Task<ChainAnchorResult?> SubmitAnchorAsync(
        string anchorHashHex,
        string transactionId,
        CancellationToken ct = default)
    {
        var rpcUrl = _configuration["KoreChain:RpcUrl"];
        var privateKey = _configuration["KoreChain:AnchorSignerPrivateKey"];
        var notaryAddress = _configuration["KoreChain:NotaryAddress"];
        var network = _configuration["KoreChain:Network"] ?? "korechain-7777";

        if (string.IsNullOrWhiteSpace(rpcUrl)
            || string.IsNullOrWhiteSpace(privateKey)
            || string.IsNullOrWhiteSpace(notaryAddress))
        {
            _logger.LogError(
                "Anchor submitter not configured (KoreChain:RpcUrl / AnchorSignerPrivateKey / NotaryAddress). " +
                "Refusing to report {TransactionId} as anchored.", transactionId);
            return null;
        }

        try
        {
            var key = privateKey.StartsWith("0x", StringComparison.OrdinalIgnoreCase)
                ? privateKey
                : "0x" + privateKey;

            var chainId = _configuration.GetValue<long?>("KoreChain:ChainId") ?? 7777L;
            var account = new Account(key, chainId);
            var web3 = new Web3(account, rpcUrl);

            var digest = anchorHashHex.StartsWith("0x", StringComparison.OrdinalIgnoreCase)
                ? anchorHashHex
                : "0x" + anchorHashHex;
            var rootBytes = digest.HexToByteArray();
            if (rootBytes.Length != 32)
            {
                _logger.LogError(
                    "Anchor hash for {TransactionId} is {Length} bytes; bytes32 required.",
                    transactionId, rootBytes.Length);
                return null;
            }

            var fn = web3.Eth.GetContract(NotaryAbi, notaryAddress)
                          .GetFunction("anchorDocumentSet");

            var gas = await fn.EstimateGasAsync(
                account.Address, null, null, rootBytes, transactionId, string.Empty)
                .ConfigureAwait(false);

            var receipt = await fn.SendTransactionAndWaitForReceiptAsync(
                account.Address,
                new HexBigInteger(gas.Value * 130 / 100),
                new HexBigInteger(BigInteger.Zero),
                null,
                rootBytes, transactionId, string.Empty).ConfigureAwait(false);

            if (receipt is null || receipt.Status is null || receipt.Status.Value != BigInteger.One)
            {
                _logger.LogError(
                    "Anchor tx {TxHash} for {TransactionId} did not succeed (status={Status})",
                    receipt?.TransactionHash, transactionId, receipt?.Status?.Value.ToString() ?? "null");
                return null;
            }

            var head = await web3.Eth.Blocks.GetBlockNumber.SendRequestAsync().ConfigureAwait(false);
            var blockNumber = (long)receipt.BlockNumber.Value;
            var confirmations = (int)Math.Max(0, (long)head.Value - blockNumber + 1);

            _logger.LogInformation(
                "Anchored {TransactionId} on {Network}: tx={TxHash} block={Block} confirmations={Confirmations}",
                transactionId, network, receipt.TransactionHash, blockNumber, confirmations);

            return new ChainAnchorResult(receipt.TransactionHash, blockNumber, confirmations, network);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Anchor submission to KoreChain failed for {TransactionId}", transactionId);
            return null;
        }
    }
}
