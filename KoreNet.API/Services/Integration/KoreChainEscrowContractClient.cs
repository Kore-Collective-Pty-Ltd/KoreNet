using System;
using System.Linq;
using System.Numerics;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Nethereum.Hex.HexTypes;
using Nethereum.RPC.Eth.DTOs;
using Nethereum.Web3;
using Nethereum.Web3.Accounts;

namespace KoreNet.API.Services;

/// <summary>
/// Executes real escrow contract calls on KoreChain (Besu, chainId 7777) and
/// verifies the mined receipt + EscrowCreated event + on-chain escrow state.
/// Fail-closed: any missing config, failed receipt, or mismatched event/state
/// returns Success=false — a metadata anchor alone is never a lock.
/// </summary>
public interface IKoreChainEscrowContractClient
{
    Task<KoreChainEscrowLockResult> CreateFiatEscrowLockAsync(
        string koreId,
        string beneficiaryId,
        decimal amount,
        string currency,
        string contractAddress,
        CancellationToken ct = default);

    Task<KoreChainEscrowState?> GetEscrowStateAsync(
        string escrowId,
        string contractAddress,
        CancellationToken ct = default);
}

public class KoreChainEscrowState
{
    public string EscrowId { get; set; }
    public string Depositor { get; set; }
    public string Beneficiary { get; set; }
    public string Arbiter { get; set; }
    public BigInteger Amount { get; set; }
    public int AssetType { get; set; }
    public string AssetSymbol { get; set; }
    public int State { get; set; }
    public string KoreId { get; set; }
}

public class KoreChainEscrowLockResult
{
    public bool Success { get; set; }
    public string EscrowId { get; set; }
    public string ContractAddress { get; set; }
    public string TransactionHash { get; set; }
    public long BlockNumber { get; set; }
    public int EventLogIndex { get; set; }
    public string DepositorAddress { get; set; }
    public string BeneficiaryAddress { get; set; }
    public string ErrorMessage { get; set; }
}

public class KoreChainEscrowContractClient : IKoreChainEscrowContractClient
{
    // OmniversalEscrow ABI fragment (deployed at the canonical escrow address on KoreChain).
    // createEscrow(address,address,uint256,uint8,string,uint256,uint256,bytes32,bool,uint8,string)
    private const string EscrowAbi = @"[
        {""inputs"":[
            {""name"":""beneficiary"",""type"":""address""},
            {""name"":""arbiter"",""type"":""address""},
            {""name"":""amount"",""type"":""uint256""},
            {""name"":""assetType"",""type"":""uint8""},
            {""name"":""assetSymbol"",""type"":""string""},
            {""name"":""chainId"",""type"":""uint256""},
            {""name"":""releaseTime"",""type"":""uint256""},
            {""name"":""conditionHash"",""type"":""bytes32""},
            {""name"":""requiresMultiSig"",""type"":""bool""},
            {""name"":""requiredSignatures"",""type"":""uint8""},
            {""name"":""koreId"",""type"":""string""}
        ],""name"":""createEscrow"",""outputs"":[{""name"":"""",""type"":""bytes32""}],""stateMutability"":""nonpayable"",""type"":""function""},
        {""inputs"":[{""name"":""escrowId"",""type"":""bytes32""}],""name"":""getEscrow"",""outputs"":[
            {""name"":""depositor"",""type"":""address""},
            {""name"":""beneficiary"",""type"":""address""},
            {""name"":""arbiter"",""type"":""address""},
            {""name"":""amount"",""type"":""uint256""},
            {""name"":""assetType"",""type"":""uint8""},
            {""name"":""assetSymbol"",""type"":""string""},
            {""name"":""chainId"",""type"":""uint256""},
            {""name"":""state"",""type"":""uint8""},
            {""name"":""createdAt"",""type"":""uint256""},
            {""name"":""releaseTime"",""type"":""uint256""},
            {""name"":""koreId"",""type"":""string""}
        ],""stateMutability"":""view"",""type"":""function""}
    ]";

    // keccak256("EscrowCreated(bytes32,address,address,uint256,string)")
    private static readonly string EscrowCreatedEventSignature =
        "0x" + Nethereum.Util.Sha3Keccack.Current.CalculateHash("EscrowCreated(bytes32,address,address,uint256,string)");

    private const int AssetTypeFiat = 1; // EscrowState/AssetType enum: Crypto=0, Fiat=1, CBDC=2, Token=3, NFT=4
    private const int EscrowStateCreated = 0;
    private static readonly HexBigInteger GasLimit = new HexBigInteger(3_000_000);
    private static readonly TimeSpan ReceiptTimeout = TimeSpan.FromSeconds(120);

    private readonly ILogger<KoreChainEscrowContractClient> _logger;
    private readonly IConfiguration _configuration;

    public KoreChainEscrowContractClient(
        ILogger<KoreChainEscrowContractClient> logger,
        IConfiguration configuration)
    {
        _logger = logger;
        _configuration = configuration;
    }

    public async Task<KoreChainEscrowLockResult> CreateFiatEscrowLockAsync(
        string koreId,
        string beneficiaryId,
        decimal amount,
        string currency,
        string contractAddress,
        CancellationToken ct = default)
    {
        var rpcEndpoint = _configuration["KoreChain:EvmRpcEndpoint"]
            ?? Environment.GetEnvironmentVariable("KORECHAIN_EVM_RPC_ENDPOINT");
        if (string.IsNullOrWhiteSpace(rpcEndpoint))
            return Fail(contractAddress, "KoreChain EVM RPC endpoint is not configured (KoreChain:EvmRpcEndpoint).");

        var signerKey = _configuration["KoreChain:SignerKey"]
            ?? Environment.GetEnvironmentVariable("KORECHAIN_SIGNER_KEY")
            ?? Environment.GetEnvironmentVariable("KORECHAIN_DEPLOYER_KEY");
        if (string.IsNullOrWhiteSpace(signerKey))
            return Fail(contractAddress, "KoreChain escrow signer key is not configured (KoreChain:SignerKey).");

        var beneficiaryAddress = _configuration["Blockchain:korechain:BeneficiaryAddress"];
        if (string.IsNullOrWhiteSpace(beneficiaryAddress))
            return Fail(contractAddress, "No on-chain beneficiary settlement address configured (Blockchain:korechain:BeneficiaryAddress).");

        var arbiterAddress = _configuration["Blockchain:korechain:ArbiterAddress"];
        var chainId = _configuration.GetValue<long>("KoreChain:ChainId", 7777);

        if (amount <= 0)
            return Fail(contractAddress, "Escrow amount must be positive.");
        // Fiat amounts are recorded in minor units (cents) — the contract attests
        // the lock commitment; fiat custody remains the treasury ledger reservation.
        var minorUnits = new BigInteger(decimal.Round(amount * 100m, 0, MidpointRounding.AwayFromZero));
        if (minorUnits <= 0)
            return Fail(contractAddress, "Escrow amount resolves to zero minor units.");

        if (string.IsNullOrWhiteSpace(koreId))
            return Fail(contractAddress, "koreId is required for escrow binding.");

        try
        {
            var account = new Account(signerKey.Trim().StartsWith("0x") ? signerKey.Trim() : "0x" + signerKey.Trim(), new BigInteger(chainId));
            var web3 = new Web3(account, rpcEndpoint);

            var actualChainId = await web3.Eth.ChainId.SendRequestAsync();
            if (actualChainId.Value != chainId)
                return Fail(contractAddress, $"KoreChain chainId mismatch: configured {chainId}, node reports {actualChainId.Value}.");

            var contract = web3.Eth.GetContract(EscrowAbi, contractAddress);
            var createFn = contract.GetFunction("createEscrow");

            var arbiter = string.IsNullOrWhiteSpace(arbiterAddress) ? account.Address : arbiterAddress;

            _logger.LogInformation(
                "KoreChain escrow: createEscrow on {Contract} payer={Payer} beneficiary={Beneficiary} amount={AmountMinor} {Currency} koreId={KoreId}",
                contractAddress, account.Address, beneficiaryAddress, minorUnits, currency, koreId);

            var txHash = await createFn.SendTransactionAsync(
                account.Address,
                GasLimit,
                new HexBigInteger(BigInteger.Zero),
                beneficiaryAddress,
                arbiter,
                minorUnits,
                AssetTypeFiat,
                currency,
                new BigInteger(chainId),
                BigInteger.Zero,           // no release time — arbiter/depositor gated
                new byte[32],              // conditionHash zero — conditions verified via settlement pipeline
                false,                     // requiresMultiSig
                (byte)0,
                koreId);

            TransactionReceipt receipt = null;
            var deadline = DateTime.UtcNow + ReceiptTimeout;
            while (DateTime.UtcNow < deadline)
            {
                ct.ThrowIfCancellationRequested();
                receipt = await web3.Eth.Transactions.GetTransactionReceipt.SendRequestAsync(txHash);
                if (receipt != null) break;
                await Task.Delay(2000, ct);
            }
            if (receipt == null)
                return Fail(contractAddress, $"createEscrow transaction {txHash} was not mined within {ReceiptTimeout.TotalSeconds}s.");
            if (receipt.Status.Value != 1)
                return Fail(contractAddress, $"createEscrow transaction {txHash} reverted on-chain (status=0).");
            if (!string.Equals(receipt.To, contractAddress, StringComparison.OrdinalIgnoreCase))
                return Fail(contractAddress, $"Receipt target {receipt.To} does not match escrow contract {contractAddress}.");

            // Verify EscrowCreated event in the receipt
            var log = receipt.Logs
                .Select((l, i) => (l, i))
                .FirstOrDefault(x => x.l.Topics != null && x.l.Topics.Length >= 4
                    && string.Equals(x.l.Topics[0]?.ToString(), EscrowCreatedEventSignature, StringComparison.OrdinalIgnoreCase));
            if (log.l == null)
                return Fail(contractAddress, $"No EscrowCreated event in receipt {txHash} — escrow state not attested.");

            var escrowId = log.l.Topics[1].ToString();
            var eventDepositor = "0x" + log.l.Topics[2].ToString()[^40..];
            var eventBeneficiary = "0x" + log.l.Topics[3].ToString()[^40..];
            // EscrowCreated data = abi.encode(uint256 amount, string assetSymbol):
            // first 32-byte word is the amount.
            var dataHex = (log.l.Data ?? "").Trim();
            if (dataHex.StartsWith("0x")) dataHex = dataHex[2..];
            if (dataHex.Length < 64)
                return Fail(contractAddress, $"EscrowCreated event data too short to decode amount in {txHash}.");
            var eventAmount = BigInteger.Parse("0" + dataHex[..64], System.Globalization.NumberStyles.HexNumber);
            var expectedMinorUnits = minorUnits;

            if (!string.Equals(eventDepositor, account.Address, StringComparison.OrdinalIgnoreCase))
                return Fail(contractAddress, $"EscrowCreated depositor {eventDepositor} != signer {account.Address}.");
            if (!string.Equals(eventBeneficiary, beneficiaryAddress, StringComparison.OrdinalIgnoreCase))
                return Fail(contractAddress, $"EscrowCreated beneficiary {eventBeneficiary} != configured {beneficiaryAddress}.");
            if (eventAmount != expectedMinorUnits)
                return Fail(contractAddress, $"EscrowCreated amount {eventAmount} != requested {expectedMinorUnits} minor units.");

            // Independent state read-back: getEscrow must show state=Created with matching fields
            var getEscrow = contract.GetFunction("getEscrow");
            var data = await getEscrow.CallDeserializingToObjectAsync<GetEscrowOutput>(escrowId.HexToBytes32());
            if (data == null || data.State != EscrowStateCreated)
                return Fail(contractAddress, $"getEscrow({escrowId}) did not return state=Created.");
            if (!string.Equals(data.Depositor, account.Address, StringComparison.OrdinalIgnoreCase)
                || !string.Equals(data.Beneficiary, beneficiaryAddress, StringComparison.OrdinalIgnoreCase)
                || data.Amount != expectedMinorUnits
                || !string.Equals(data.AssetSymbol, currency, StringComparison.OrdinalIgnoreCase)
                || !string.Equals(data.KoreId, koreId, StringComparison.Ordinal))
                return Fail(contractAddress, $"getEscrow({escrowId}) fields do not match the lock request.");

            _logger.LogInformation(
                "KoreChain escrow LOCK_CONFIRMED: escrowId={EscrowId} tx={Tx} block={Block} contract={Contract}",
                escrowId, txHash, receipt.BlockNumber.Value, contractAddress);

            return new KoreChainEscrowLockResult
            {
                Success = true,
                EscrowId = escrowId,
                ContractAddress = contractAddress,
                TransactionHash = txHash,
                BlockNumber = (long)receipt.BlockNumber.Value,
                EventLogIndex = log.i,
                DepositorAddress = account.Address,
                BeneficiaryAddress = beneficiaryAddress
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreChain escrow lock failed for koreId {KoreId}", koreId);
            return Fail(contractAddress, $"KoreChain escrow lock exception: {ex.Message}");
        }
    }

    /// <summary>
    /// Read-only view call: returns the on-chain escrow state for a bytes32
    /// escrow id, or null when the escrow does not exist / the call fails.
    /// </summary>
    public async Task<KoreChainEscrowState?> GetEscrowStateAsync(
        string escrowId,
        string contractAddress,
        CancellationToken ct = default)
    {
        var rpcEndpoint = _configuration["KoreChain:EvmRpcEndpoint"]
            ?? Environment.GetEnvironmentVariable("KORECHAIN_EVM_RPC_ENDPOINT");
        if (string.IsNullOrWhiteSpace(rpcEndpoint) || string.IsNullOrWhiteSpace(contractAddress))
            return null;
        if (string.IsNullOrWhiteSpace(escrowId) || !escrowId.StartsWith("0x") || escrowId.Length != 66)
            return null;

        try
        {
            var web3 = new Web3(rpcEndpoint);
            var contract = web3.Eth.GetContract(EscrowAbi, contractAddress);
            var getEscrow = contract.GetFunction("getEscrow");
            var data = await getEscrow.CallDeserializingToObjectAsync<GetEscrowOutput>(escrowId.HexToBytes32());
            if (data == null) return null;

            return new KoreChainEscrowState
            {
                EscrowId = escrowId,
                Depositor = data.Depositor,
                Beneficiary = data.Beneficiary,
                Arbiter = data.Arbiter,
                Amount = data.Amount,
                AssetType = data.AssetType,
                AssetSymbol = data.AssetSymbol,
                State = data.State,
                KoreId = data.KoreId
            };
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "getEscrow read-back failed for {EscrowId} on {Contract}", escrowId, contractAddress);
            return null;
        }
    }

    private static KoreChainEscrowLockResult Fail(string contractAddress, string error) =>
        new() { Success = false, ContractAddress = contractAddress, ErrorMessage = error };

    [Nethereum.ABI.FunctionEncoding.Attributes.FunctionOutput]
    private class GetEscrowOutput : Nethereum.ABI.FunctionEncoding.Attributes.IFunctionOutputDTO
    {
        [Nethereum.ABI.FunctionEncoding.Attributes.Parameter("address", "depositor", 1)]
        public string Depositor { get; set; }
        [Nethereum.ABI.FunctionEncoding.Attributes.Parameter("address", "beneficiary", 2)]
        public string Beneficiary { get; set; }
        [Nethereum.ABI.FunctionEncoding.Attributes.Parameter("address", "arbiter", 3)]
        public string Arbiter { get; set; }
        [Nethereum.ABI.FunctionEncoding.Attributes.Parameter("uint256", "amount", 4)]
        public BigInteger Amount { get; set; }
        [Nethereum.ABI.FunctionEncoding.Attributes.Parameter("uint8", "assetType", 5)]
        public int AssetType { get; set; }
        [Nethereum.ABI.FunctionEncoding.Attributes.Parameter("string", "assetSymbol", 6)]
        public string AssetSymbol { get; set; }
        [Nethereum.ABI.FunctionEncoding.Attributes.Parameter("uint256", "chainId", 7)]
        public BigInteger ChainId { get; set; }
        [Nethereum.ABI.FunctionEncoding.Attributes.Parameter("uint8", "state", 8)]
        public int State { get; set; }
        [Nethereum.ABI.FunctionEncoding.Attributes.Parameter("uint256", "createdAt", 9)]
        public BigInteger CreatedAt { get; set; }
        [Nethereum.ABI.FunctionEncoding.Attributes.Parameter("uint256", "releaseTime", 10)]
        public BigInteger ReleaseTime { get; set; }
        [Nethereum.ABI.FunctionEncoding.Attributes.Parameter("string", "koreId", 11)]
        public string KoreId { get; set; }
    }
}

internal static class KoreChainHexExtensions
{
    public static byte[] HexToBytes32(this string hex)
    {
        var h = hex.StartsWith("0x") ? hex[2..] : hex;
        return Enumerable.Range(0, h.Length / 2).Select(i => Convert.ToByte(h.Substring(i * 2, 2), 16)).ToArray();
    }
}
