namespace KoreNet.Explorer.ApiGateway.Models;

// Etherscan-compatible transaction response models

public sealed record AddressTransactionsResponse
{
    public string Status  { get; init; } = "1";
    public string Message { get; init; } = "OK";
    public required IReadOnlyList<EtherscanTx> Result { get; init; }
}

public sealed record EtherscanTx
{
    public required string BlockNumber       { get; init; }
    public required string TimeStamp         { get; init; }
    public required string Hash              { get; init; }
    public required string Nonce             { get; init; }
    public required string BlockHash         { get; init; }
    public required string TransactionIndex  { get; init; }
    public required string From              { get; init; }
    public required string To               { get; init; }
    public required string Value             { get; init; }
    public required string Gas               { get; init; }
    public required string GasPrice          { get; init; }
    public required string IsError           { get; init; }
    public required string TxReceiptStatus   { get; init; }
    public required string Input             { get; init; }
    public required string ContractAddress   { get; init; }
    public required string CumulativeGasUsed { get; init; }
    public required string GasUsed           { get; init; }
    public required string Confirmations      { get; init; }
    public required string MethodId          { get; init; }
    public required string FunctionName      { get; init; }
}

public sealed record TokenBalanceResponse
{
    public string Status  { get; init; } = "1";
    public string Message { get; init; } = "OK";
    public required string Result { get; init; }
}

public sealed record BlockNumberResponse
{
    public string Status  { get; init; } = "1";
    public string Message { get; init; } = "OK";
    public required string Result { get; init; }
}
