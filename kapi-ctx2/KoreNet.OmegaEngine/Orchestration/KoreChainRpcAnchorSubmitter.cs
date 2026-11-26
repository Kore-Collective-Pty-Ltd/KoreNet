using System.Numerics;
using Common.Fabric.FinancialTruthEnforcement.Interfaces;
using Nethereum.Hex.HexConvertors.Extensions;
using Nethereum.Web3;
using Nethereum.Web3.Accounts;

namespace KoreNet.OmegaEngine.Orchestration;

/// <summary>
/// Anchors seal commitments on KoreChain via the KoreChainNotary contract
/// (<c>anchorDocumentSet(bytes32,string,string)</c>). Returns null on any
/// failure — a missing receipt is reported, never synthesised. The signer
/// key is supplied by the host (Key Vault / workload identity), never
/// stored or logged here.
/// </summary>
public sealed class KoreChainRpcAnchorSubmitter : global::Common.Fabric.FinancialTruthEnforcement.Interfaces.IChainAnchorSubmitter
{
    private const string AbiJson = """
        [{"inputs":[{"internalType":"bytes32","name":"rootHash","type":"bytes32"},{"internalType":"string","name":"refId","type":"string"},{"internalType":"string","name":"metaJsonCid","type":"string"}],"name":"anchorDocumentSet","outputs":[],"stateMutability":"nonpayable","type":"function"}]
        """;

    private readonly Web3 _web3;
    private readonly Nethereum.Contracts.Contract _contract;
    private readonly string _network;

    public KoreChainRpcAnchorSubmitter(
        string rpcUrl,
        string privateKeyHex,
        string contractAddress,
        long chainId,
        string network)
    {
        var account = new Account(privateKeyHex, new BigInteger(chainId));
        _web3 = new Web3(account, rpcUrl);
        // KoreChain is a gasless legacy-transaction chain.
        _web3.TransactionManager.UseLegacyAsDefault = true;
        _web3.TransactionManager.DefaultGasPrice = BigInteger.Zero;
        _contract = _web3.Eth.GetContract(AbiJson, contractAddress);
        _network = network;
    }

    public async Task<ChainAnchorResult?> SubmitAnchorAsync(
        string anchorHashHex, string transactionId, CancellationToken ct = default)
    {
        try
        {
            var rootHash = anchorHashHex.HexToByteArray();
            if (rootHash.Length != 32)
                return null;

            var receipt = await _contract
                .GetFunction("anchorDocumentSet")
                .SendTransactionAndWaitForReceiptAsync(
                    _web3.TransactionManager.Account.Address,
                    gas: new Nethereum.Hex.HexTypes.HexBigInteger(500_000),
                    value: null,
                    receiptRequestCancellationToken: ct,
                    functionInput: new object[] { rootHash, transactionId, string.Empty });

            if (receipt is null || receipt.Status.Value != 1)
                return null;

            var latest = await _web3.Eth.Blocks.GetBlockNumber.SendRequestAsync();
            var confirmations = (int)(latest.Value - receipt.BlockNumber.Value + 1);

            return new ChainAnchorResult(
                TxHash: receipt.TransactionHash,
                BlockNumber: (long)receipt.BlockNumber.Value,
                Confirmations: confirmations,
                Network: _network);
        }
        catch (Exception ex)
        {
            Console.Error.WriteLine($"[KoreChainRpcAnchorSubmitter] anchor submit failed: {ex.GetType().Name}: {ex.Message}");
            return null;
        }
    }
}
