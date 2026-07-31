using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public class RealBitcoinCoreValidatorService : IBitcoinValidatorService
    {
        private readonly ILogger<RealBitcoinCoreValidatorService> _logger;
        private readonly IConfiguration _configuration;
        private readonly HttpClient _httpClient;
        private readonly string _rpcUrl;
        private readonly string _rpcUser;
        private readonly string _rpcPassword;
        private readonly string _walletName;
        private readonly string _walletRpcUrl;
        private readonly IAuditTrail? _auditTrail;

        public RealBitcoinCoreValidatorService(
            ILogger<RealBitcoinCoreValidatorService> logger,
            IConfiguration configuration,
            IHttpClientFactory httpClientFactory,
            IAuditTrail? auditTrail = null)
        {
            _logger = logger;
            _configuration = configuration;
            _httpClient = httpClientFactory.CreateClient();
            _auditTrail = auditTrail;
            
            // PRODUCTION ENFORCEMENT: Bitcoin RPC credentials must be explicitly configured
            _rpcUrl = _configuration["Bitcoin:RpcUrl"] ?? Environment.GetEnvironmentVariable("BITCOIN_RPC_URL") 
                ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Bitcoin:RpcUrl or BITCOIN_RPC_URL must be configured."); // Production: validation active
            _rpcUser = _configuration["Bitcoin:RpcUser"] ?? Environment.GetEnvironmentVariable("BITCOIN_RPC_USER") 
                ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Bitcoin:RpcUser or BITCOIN_RPC_USER must be configured."); // Production: validation active
            _rpcPassword = _configuration["Bitcoin:RpcPassword"] ?? Environment.GetEnvironmentVariable("BITCOIN_RPC_PASSWORD") 
                ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Bitcoin:RpcPassword or BITCOIN_RPC_PASSWORD must be configured."); // Production: validation active
            _walletName = _configuration["Bitcoin:WalletName"] ?? Environment.GetEnvironmentVariable("BITCOIN_WALLET_NAME") 
                ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Bitcoin:WalletName or BITCOIN_WALLET_NAME must be configured."); // Production: validation active
            _walletRpcUrl = $"{_rpcUrl.TrimEnd('/')}/wallet/{Uri.EscapeDataString(_walletName)}";
            
            var authBytes = Encoding.ASCII.GetBytes($"{_rpcUser}:{_rpcPassword}");
            _httpClient.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Basic", Convert.ToBase64String(authBytes));
            _httpClient.Timeout = TimeSpan.FromSeconds(60);
        }

        private async Task<JsonDocument> CallRpcAsync(string method, params object[] parameters)
        {
            var request = new
            {
                jsonrpc = "1.0",
                id = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                method = method,
                @params = parameters
            };

            var json = JsonSerializer.Serialize(request);
            var content = new StringContent(json, Encoding.UTF8, "application/json");

            try
            {
                var response = await _httpClient.PostAsync(IsWalletRpcMethod(method) ? _walletRpcUrl : _rpcUrl, content);
                var responseBody = await response.Content.ReadAsStringAsync();
                
                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogError("Bitcoin RPC call failed: {Method} - Status: {Status}", method, response.StatusCode);
                    throw new InvalidOperationException($"Bitcoin RPC method {method} returned HTTP {(int)response.StatusCode}.");
                }

                var document = JsonDocument.Parse(responseBody);
                if (document.RootElement.TryGetProperty("error", out var error) && error.ValueKind != JsonValueKind.Null)
                {
                    var message = error.TryGetProperty("message", out var messageElement)
                        ? messageElement.GetString()
                        : null;
                    document.Dispose();
                    throw new InvalidOperationException($"Bitcoin RPC method {method} failed: {SanitizeRpcMessage(message)}");
                }

                return document;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error calling Bitcoin RPC method: {Method}", method);
                throw;
            }
        }

        public async Task<bool> ValidateTransactionAsync(string transactionId)
        {
            try
            {
                if (string.IsNullOrEmpty(transactionId) || transactionId.Length != 64)
                    return false;

                var result = await CallRpcAsync("gettransaction", transactionId);
                return result.RootElement.GetProperty("result").ValueKind != JsonValueKind.Null;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating Bitcoin transaction {TransactionId}", transactionId);
                return false;
            }
        }

        public async Task<decimal> GetBalanceAsync(string address)
        {
            try
            {
                _logger.LogInformation("Getting Bitcoin balance for wallet");
                var result = await CallRpcAsync("getbalance");
                var balance = result.RootElement.GetProperty("result").GetDecimal();
                return balance;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting Bitcoin balance");
                return 0.0m;
            }
        }

        public async Task<string> CreateTransactionAsync(string fromAddress, string toAddress, decimal amount)
        {
            try
            {
                var result = await CallRpcAsync("sendtoaddress", toAddress, amount);
                var txid = result.RootElement.GetProperty("result").GetString();
                _logger.LogInformation("Created Bitcoin transaction {TransactionId} to {ToAddress} for {Amount} BTC", 
                    txid, toAddress, amount);
                return txid ?? throw new InvalidOperationException("Transaction ID was null"); // Production: configuration required
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating Bitcoin transaction to {ToAddress}", toAddress);
                throw;
            }
        }

        public async Task<bool> BroadcastTransactionAsync(string signedTransaction)
        {
            try
            {
                var result = await CallRpcAsync("sendrawtransaction", signedTransaction);
                _logger.LogInformation("Broadcasted Bitcoin transaction");
                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error broadcasting Bitcoin transaction");
                return false;
            }
        }

        public async Task<BitcoinTransactionResult> CreateBitcoinTransactionAsync(string toAddress, double amountBTC, string currency)
        {
            try
            {
                var blockchainInfo = await CallRpcAsync("getblockchaininfo");
                var verificationProgress = blockchainInfo.RootElement.GetProperty("result").GetProperty("verificationprogress").GetDouble();
                var initialBlockDownload = blockchainInfo.RootElement.GetProperty("result").GetProperty("initialblockdownload").GetBoolean();
                
                if (initialBlockDownload || verificationProgress < 0.999)
                {
                    throw new InvalidOperationException($"Bitcoin node not fully synced. Progress: {verificationProgress:P2}");
                }

                var addressValidation = await CallRpcAsync("validateaddress", toAddress);
                var isValid = addressValidation.RootElement.GetProperty("result").GetProperty("isvalid").GetBoolean();
                
                if (!isValid)
                {
                    throw new ArgumentException($"Invalid Bitcoin address: {toAddress}");
                }

                var balance = await GetBalanceAsync("");
                if ((double)balance < amountBTC)
                {
                    throw new InvalidOperationException($"Insufficient balance. Available: {balance} BTC, Required: {amountBTC} BTC");
                }

                var txid = await CreateTransactionAsync("", toAddress, (decimal)amountBTC);
                
                _logger.LogInformation("REAL Bitcoin transaction created: {TransactionId} to {ToAddress} for {Amount} BTC - MODE: PRODUCTION", 
                    txid, toAddress, amountBTC);
                
                return new BitcoinTransactionResult
                {
                    Success = true,
                    TransactionHash = txid
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating Bitcoin transaction to {ToAddress}", toAddress);
                throw;
            }
        }

        public async Task<BitcoinTransactionResult> CreateBitcoinTransactionWithCustomFeeAsync(string toAddress, double amountBTC, string currency, int feeRate)
        {
            try
            {
                _logger.LogInformation("Creating REAL Bitcoin transaction with custom fee rate {FeeRate} sat/vB", feeRate);
                
                var blockchainInfo = await CallRpcAsync("getblockchaininfo");
                var result = blockchainInfo.RootElement.GetProperty("result");
                var verificationProgress = result.GetProperty("verificationprogress").GetDouble();
                var initialBlockDownload = result.GetProperty("initialblockdownload").GetBoolean();
                var blocks = result.GetProperty("blocks").GetInt32();
                
                _logger.LogInformation("Bitcoin node status - Blocks: {Blocks}, Sync: {Progress:P2}, IBD: {IBD}", 
                    blocks, verificationProgress, initialBlockDownload);
                
                if (initialBlockDownload || verificationProgress < 0.999)
                {
                    throw new InvalidOperationException($"Bitcoin node not fully synced. Progress: {verificationProgress:P2}, IBD: {initialBlockDownload}");
                }

                var addressValidation = await CallRpcAsync("validateaddress", toAddress);
                var addressResult = addressValidation.RootElement.GetProperty("result");
                var isValid = addressResult.GetProperty("isvalid").GetBoolean();
                
                if (!isValid)
                {
                    throw new ArgumentException($"Invalid Bitcoin address: {toAddress}");
                }

                var balance = await GetBalanceAsync("");
                _logger.LogInformation("Wallet balance: {Balance} BTC, Required: {Amount} BTC", balance, amountBTC);
                
                if ((double)balance < amountBTC + 0.001)
                {
                    throw new InvalidOperationException($"Insufficient balance. Available: {balance} BTC, Required: {amountBTC} BTC + fees");
                }

                var feeRateBtcPerKb = feeRate / 100000.0;
                
                var outputs = new Dictionary<string, double> { { toAddress, amountBTC } };
                var createRawTxResult = await CallRpcAsync("createrawtransaction", new object[] { }, outputs);
                var rawTx = createRawTxResult.RootElement.GetProperty("result").GetString();

                var fundOptions = new { feeRate = feeRateBtcPerKb, subtractFeeFromOutputs = new[] { 0 } };
                var fundRawTxResult = await CallRpcAsync("fundrawtransaction", rawTx, fundOptions);
                var fundedTx = fundRawTxResult.RootElement.GetProperty("result").GetProperty("hex").GetString();

                var signRawTxResult = await CallRpcAsync("signrawtransactionwithwallet", fundedTx);
                var signedTx = signRawTxResult.RootElement.GetProperty("result").GetProperty("hex").GetString();
                var complete = signRawTxResult.RootElement.GetProperty("result").GetProperty("complete").GetBoolean();
                
                if (!complete)
                {
                    throw new InvalidOperationException("Transaction signing incomplete"); // Production: configuration required
                }

                var sendRawTxResult = await CallRpcAsync("sendrawtransaction", signedTx);
                var txid = sendRawTxResult.RootElement.GetProperty("result").GetString();
                
                _logger.LogWarning("REAL PRODUCTION Bitcoin transaction broadcasted: {TransactionId} to {ToAddress} for {Amount} BTC with {FeeRate} sat/vB", 
                    txid, toAddress, amountBTC, feeRate);
                
                return new BitcoinTransactionResult
                {
                    Success = true,
                    TransactionHash = txid ?? throw new InvalidOperationException("Transaction ID was null")
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating Bitcoin transaction with custom fee to {ToAddress}", toAddress);
                throw;
            }
        }

        public async Task<BitcoinTransactionStatusResult> GetTransactionStatusAsync(string txId)
        {
            try
            {
                _logger.LogInformation("Getting Bitcoin transaction status for {TxId}", txId);
                var result = await CallRpcAsync("gettransaction", txId);
                var tx = result.RootElement.GetProperty("result");
                var confirmations = tx.GetProperty("confirmations").GetInt32();
                var amount = Math.Abs(tx.GetProperty("amount").GetDouble());
                
                return new BitcoinTransactionStatusResult
                {
                    Status = confirmations >= 6 ? "confirmed" : "pending",
                    Confirmations = confirmations,
                    Amount = amount,
                    Fee = 0.0001
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting Bitcoin transaction status for {TxId}", txId);
                return new BitcoinTransactionStatusResult
                {
                    Status = "error",
                    Confirmations = 0,
                    Amount = 0,
                    Fee = 0
                };
            }
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            try
            {
                var result = await CallRpcAsync("getblockchaininfo");
                return result.RootElement.GetProperty("result").ValueKind != JsonValueKind.Null;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error checking Bitcoin validator status");
                return false;
            }
        }

        public async Task<BitcoinFeeEstimateResult> EstimateDynamicFeeAsync(string priority)
        {
            try
            {
                var blocks = priority switch
                {
                    "high" => 1,
                    "standard" => 6,
                    "low" => 12,
                    _ => 6
                };

                var result = await CallRpcAsync("estimatesmartfee", blocks);
                var feeRate = result.RootElement.GetProperty("result").GetProperty("feerate").GetDouble() * 100000;

                return new BitcoinFeeEstimateResult
                {
                    Success = true,
                    Priority = priority,
                    RecommendedFeeRate = feeRate,
                    EstimatedConfirmationTime = priority switch
                    {
                        "high" => "10-20 minutes",
                        "standard" => "30-60 minutes",
                        "low" => "1-3 hours",
                        _ => "30-60 minutes"
                    },
                    Timestamp = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error estimating Bitcoin fee for priority {Priority}", priority);
                throw;
            }
        }

        public async Task<BitcoinUtxoConsolidationResult> ConsolidateUtxosAsync(int minUtxoCount)
        {
            const int hardMaxInputs = 500;
            const decimal satoshisPerBitcoin = 100_000_000m;
            const decimal inputVirtualBytes = 68m;

            if (!IsLiteralTrue(GetSetting("Bitcoin:EnableUtxoConsolidation", "BITCOIN_ENABLE_UTXO_CONSOLIDATION")))
            {
                return Failure("UTXO consolidation is governance-disabled. Set Bitcoin:EnableUtxoConsolidation or BITCOIN_ENABLE_UTXO_CONSOLIDATION to the literal string 'true' to enable it.");
            }

            try
            {
                var maxInputs = GetBoundedIntSetting("Bitcoin:UtxoConsolidationMaxInputs", "BITCOIN_UTXO_CONSOLIDATION_MAX_INPUTS", 100, 2, hardMaxInputs);
                if (minUtxoCount < 2 || minUtxoCount > maxInputs)
                {
                    return Failure($"minUtxoCount must be between 2 and the configured maximum input cap of {maxInputs}.");
                }

                var minimumConfirmations = GetBoundedIntSetting("Bitcoin:UtxoConsolidationMinConfirmations", "BITCOIN_UTXO_CONSOLIDATION_MIN_CONFIRMATIONS", 1, 1, 100_000);
                var dustThreshold = GetBoundedDecimalSetting("Bitcoin:UtxoConsolidationDustThresholdBtc", "BITCOIN_UTXO_CONSOLIDATION_DUST_THRESHOLD_BTC", 0.00000546m, 0.00000001m, 1m);

                using (var blockchainInfo = await CallRpcAsync("getblockchaininfo"))
                {
                    var chain = RequireResult(blockchainInfo, "getblockchaininfo");
                    var initialBlockDownload = chain.GetProperty("initialblockdownload").GetBoolean();
                    var verificationProgress = ReadDecimal(chain.GetProperty("verificationprogress"), "verificationprogress");
                    if (initialBlockDownload || verificationProgress < 0.999m)
                    {
                        return Failure($"Bitcoin node is not fully synchronized (initialBlockDownload={initialBlockDownload}, verificationProgress={verificationProgress.ToString(CultureInfo.InvariantCulture)}).");
                    }
                }

                var feeRateSatPerVbyte = await ResolveFeeRateSatPerVbyteAsync();

                List<ConsolidationUtxo> eligibleUtxos;
                using (var listUnspent = await CallRpcAsync("listunspent", minimumConfirmations, 9_999_999, Array.Empty<string>(), false))
                {
                    var result = RequireResult(listUnspent, "listunspent");
                    if (result.ValueKind != JsonValueKind.Array)
                    {
                        throw new InvalidOperationException("Bitcoin RPC method listunspent returned a non-array result.");
                    }

                    eligibleUtxos = result.EnumerateArray()
                        .Select(ParseUtxo)
                        .Where(utxo => utxo.Spendable && utxo.Solvable && utxo.Safe && utxo.Confirmations >= minimumConfirmations)
                        .OrderBy(utxo => utxo.Amount)
                        .ThenBy(utxo => utxo.TxId, StringComparer.Ordinal)
                        .ThenBy(utxo => utxo.Vout)
                        .Take(maxInputs)
                        .ToList();
                }

                if (eligibleUtxos.Count < minUtxoCount)
                {
                    _logger.LogInformation(
                        "UTXO consolidation checked successfully but no consolidation is required. EligibleCount: {EligibleCount}, MinimumRequired: {MinimumRequired}, MinimumConfirmations: {MinimumConfirmations}",
                        eligibleUtxos.Count,
                        minUtxoCount,
                        minimumConfirmations);
                    return new BitcoinUtxoConsolidationResult { Success = true };
                }

                var selected = eligibleUtxos;
                var totalAmount = selected.Sum(utxo => utxo.Amount);
                if (totalAmount <= dustThreshold)
                {
                    return Failure("Selected UTXO total does not exceed the configured dust threshold.");
                }

                await AuditAsync("BitcoinUtxoConsolidationIntent", new
                {
                    InputCount = selected.Count,
                    TotalAmountBtc = totalAmount,
                    MinimumConfirmations = minimumConfirmations,
                    MaxInputs = maxInputs,
                    FeeRateSatPerVbyte = feeRateSatPerVbyte,
                    DustThresholdBtc = dustThreshold
                });

                string changeAddress;
                using (var addressResponse = await CallRpcAsync("getnewaddress", string.Empty, "bech32"))
                {
                    changeAddress = RequireResult(addressResponse, "getnewaddress").GetString()
                        ?? throw new InvalidOperationException("Bitcoin RPC method getnewaddress returned an empty address.");
                }

                var inputs = selected.Select(utxo => new { txid = utxo.TxId, vout = utxo.Vout }).ToArray();
                var outputs = new object[] { new Dictionary<string, decimal> { [changeAddress] = totalAmount } };
                var feeRateBtcPerKvB = feeRateSatPerVbyte * 1000m / satoshisPerBitcoin;
                var options = new
                {
                    add_inputs = false,
                    subtractFeeFromOutputs = new[] { 0 },
                    lockUnspents = false,
                    replaceable = true,
                    fee_rate = feeRateSatPerVbyte
                };

                string fundedPsbt;
                decimal actualFee;
                try
                {
                    (fundedPsbt, actualFee) = await CreateFundedPsbtAsync(inputs, outputs, options);
                }
                catch (InvalidOperationException ex) when (ex.Message.Contains("fee_rate", StringComparison.OrdinalIgnoreCase))
                {
                    var legacyOptions = new
                    {
                        add_inputs = false,
                        subtractFeeFromOutputs = new[] { 0 },
                        lockUnspents = false,
                        replaceable = true,
                        feeRate = feeRateBtcPerKvB
                    };
                    (fundedPsbt, actualFee) = await CreateFundedPsbtAsync(inputs, outputs, legacyOptions);
                }

                if (actualFee < 0m || actualFee >= totalAmount)
                {
                    return Failure("Bitcoin Core returned an invalid consolidation fee.");
                }

                var expectedOutputAmount = totalAmount - actualFee;
                if (expectedOutputAmount <= dustThreshold)
                {
                    return Failure("Consolidation output would not remain above the configured dust threshold after fees.");
                }

                string processedPsbt;
                using (var processResponse = await CallRpcAsync("walletprocesspsbt", fundedPsbt))
                {
                    var processed = RequireResult(processResponse, "walletprocesspsbt");
                    if (!processed.GetProperty("complete").GetBoolean())
                    {
                        return Failure("Bitcoin wallet could not completely sign the consolidation PSBT.");
                    }

                    processedPsbt = processed.GetProperty("psbt").GetString()
                        ?? throw new InvalidOperationException("Bitcoin RPC method walletprocesspsbt returned an empty PSBT.");
                }

                string rawTransaction;
                using (var finalizeResponse = await CallRpcAsync("finalizepsbt", processedPsbt))
                {
                    var finalized = RequireResult(finalizeResponse, "finalizepsbt");
                    if (!finalized.GetProperty("complete").GetBoolean())
                    {
                        return Failure("Bitcoin Core could not completely finalize the consolidation PSBT.");
                    }

                    rawTransaction = finalized.GetProperty("hex").GetString()
                        ?? throw new InvalidOperationException("Bitcoin RPC method finalizepsbt returned empty transaction hex.");
                }

                using (var decodeResponse = await CallRpcAsync("decoderawtransaction", rawTransaction))
                {
                    ValidateDecodedTransaction(RequireResult(decodeResponse, "decoderawtransaction"), selected, changeAddress, totalAmount, actualFee);
                }

                using (var mempoolResponse = await CallRpcAsync("testmempoolaccept", new[] { rawTransaction }))
                {
                    var acceptance = RequireResult(mempoolResponse, "testmempoolaccept");
                    if (acceptance.ValueKind != JsonValueKind.Array || acceptance.GetArrayLength() != 1)
                    {
                        throw new InvalidOperationException("Bitcoin RPC method testmempoolaccept returned an invalid result.");
                    }

                    var verdict = acceptance[0];
                    if (!verdict.GetProperty("allowed").GetBoolean())
                    {
                        var rejectReason = verdict.TryGetProperty("reject-reason", out var reason) ? reason.GetString() : "unspecified";
                        return Failure($"Bitcoin mempool rejected the consolidation transaction: {SanitizeRpcMessage(rejectReason)}");
                    }
                }

                string transactionId;
                using (var sendResponse = await CallRpcAsync("sendrawtransaction", rawTransaction))
                {
                    transactionId = RequireResult(sendResponse, "sendrawtransaction").GetString() ?? string.Empty;
                    if (!IsHexTransactionId(transactionId))
                    {
                        return Failure("Bitcoin Core returned a malformed transaction id after broadcast.");
                    }
                }

                var estimatedFeeSaved = (selected.Count - 1) * inputVirtualBytes * feeRateSatPerVbyte / satoshisPerBitcoin;
                await TryAuditAsync("BitcoinUtxoConsolidationBroadcast", new
                {
                    InputCount = selected.Count,
                    TotalAmountBtc = totalAmount,
                    TransactionId = transactionId,
                    ActualFeeBtc = actualFee,
                    EstimatedFeeSavedBtc = estimatedFeeSaved,
                    MinimumConfirmations = minimumConfirmations,
                    MaxInputs = maxInputs,
                    FeeRateSatPerVbyte = feeRateSatPerVbyte
                });

                _logger.LogWarning(
                    "Governed Bitcoin UTXO consolidation broadcast. TransactionId: {TransactionId}, InputCount: {InputCount}, TotalAmountBtc: {TotalAmountBtc}, FeeBtc: {FeeBtc}",
                    transactionId,
                    selected.Count,
                    totalAmount,
                    actualFee);

                return new BitcoinUtxoConsolidationResult
                {
                    Success = true,
                    ConsolidatedUtxoCount = selected.Count,
                    TotalAmountConsolidated = DecimalToFiniteDouble(totalAmount, "total consolidated amount"),
                    ConsolidationTxHash = transactionId,
                    EstimatedFeeSaved = DecimalToFiniteDouble(estimatedFeeSaved, "estimated fee saved")
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Bitcoin UTXO consolidation failed before a valid result could be returned");
                return Failure($"Bitcoin UTXO consolidation failed: {SanitizeRpcMessage(ex.Message)}");
            }
        }

        private async Task<(string Psbt, decimal Fee)> CreateFundedPsbtAsync(object inputs, object outputs, object options)
        {
            using var response = await CallRpcAsync("walletcreatefundedpsbt", inputs, outputs, 0, options, true);
            var funded = RequireResult(response, "walletcreatefundedpsbt");
            var psbt = funded.GetProperty("psbt").GetString();
            if (string.IsNullOrWhiteSpace(psbt))
            {
                throw new InvalidOperationException("Bitcoin RPC method walletcreatefundedpsbt returned an empty PSBT.");
            }

            return (psbt, ReadDecimal(funded.GetProperty("fee"), "walletcreatefundedpsbt fee"));
        }

        private void ValidateDecodedTransaction(
            JsonElement transaction,
            IReadOnlyCollection<ConsolidationUtxo> selected,
            string changeAddress,
            decimal totalAmount,
            decimal fee)
        {
            var decodedInputs = transaction.GetProperty("vin").EnumerateArray()
                .Select(input => (TxId: input.GetProperty("txid").GetString() ?? string.Empty, Vout: input.GetProperty("vout").GetInt32()))
                .ToList();
            var expectedInputs = selected.Select(utxo => (utxo.TxId, utxo.Vout)).ToHashSet();
            if (decodedInputs.Count != selected.Count || decodedInputs.Any(input => !expectedInputs.Contains(input)) || decodedInputs.Distinct().Count() != decodedInputs.Count)
            {
                throw new InvalidOperationException("Finalized consolidation transaction inputs do not exactly match the selected UTXOs.");
            }

            var outputTotal = 0m;
            foreach (var output in transaction.GetProperty("vout").EnumerateArray())
            {
                outputTotal += ReadDecimal(output.GetProperty("value"), "decoded transaction output");
                if (!output.TryGetProperty("scriptPubKey", out var scriptPubKey))
                {
                    continue;
                }

                var addresses = new List<string>();
                if (scriptPubKey.TryGetProperty("address", out var address) && address.ValueKind == JsonValueKind.String)
                {
                    addresses.Add(address.GetString() ?? string.Empty);
                }
                if (scriptPubKey.TryGetProperty("addresses", out var addressArray) && addressArray.ValueKind == JsonValueKind.Array)
                {
                    addresses.AddRange(addressArray.EnumerateArray().Select(value => value.GetString() ?? string.Empty));
                }
                if (addresses.Any(addressValue => !string.Equals(addressValue, changeAddress, StringComparison.Ordinal)))
                {
                    throw new InvalidOperationException("Finalized consolidation transaction contains an output to an external address.");
                }
            }

            if (outputTotal <= 0m || outputTotal + fee > totalAmount || totalAmount - (outputTotal + fee) > 0.00000001m)
            {
                throw new InvalidOperationException("Finalized consolidation transaction output total and fee are inconsistent with selected inputs.");
            }
        }

        private async Task<decimal> ResolveFeeRateSatPerVbyteAsync()
        {
            var configured = GetSetting("Bitcoin:UtxoConsolidationFeeRateSatPerVbyte", "BITCOIN_UTXO_CONSOLIDATION_FEE_RATE_SAT_PER_VBYTE");
            var minimum = GetBoundedDecimalSetting("Bitcoin:UtxoConsolidationMinFeeRateSatPerVbyte", "BITCOIN_UTXO_CONSOLIDATION_MIN_FEE_RATE_SAT_PER_VBYTE", 1m, 0.1m, 10_000m);
            var maximum = GetBoundedDecimalSetting("Bitcoin:UtxoConsolidationMaxFeeRateSatPerVbyte", "BITCOIN_UTXO_CONSOLIDATION_MAX_FEE_RATE_SAT_PER_VBYTE", 500m, minimum, 10_000m);
            decimal feeRate;
            if (!string.IsNullOrWhiteSpace(configured))
            {
                if (!decimal.TryParse(configured, NumberStyles.Number, CultureInfo.InvariantCulture, out feeRate))
                {
                    throw new InvalidOperationException("Configured Bitcoin UTXO consolidation fee rate is not a valid decimal value.");
                }
            }
            else
            {
                using var response = await CallRpcAsync("estimatesmartfee", 6, "conservative");
                var estimate = RequireResult(response, "estimatesmartfee");
                if (!estimate.TryGetProperty("feerate", out var feeRateElement))
                {
                    throw new InvalidOperationException("Bitcoin Core did not return a usable conservative fee estimate.");
                }
                feeRate = ReadDecimal(feeRateElement, "estimated fee rate") * 100_000m;
            }

            if (feeRate < minimum || feeRate > maximum)
            {
                throw new InvalidOperationException($"Bitcoin UTXO consolidation fee rate must be between {minimum} and {maximum} sat/vB.");
            }
            return feeRate;
        }

        private async Task AuditAsync(string action, object data)
        {
            if (_auditTrail != null)
            {
                await _auditTrail.LogAsync(action, data);
            }
        }

        private async Task TryAuditAsync(string action, object data)
        {
            try
            {
                await AuditAsync(action, data);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Audit write failed after Bitcoin UTXO consolidation broadcast. Action: {Action}", action);
            }
        }

        private string? GetSetting(string configurationKey, string environmentKey) =>
            _configuration[configurationKey] ?? Environment.GetEnvironmentVariable(environmentKey);

        private int GetBoundedIntSetting(string configurationKey, string environmentKey, int defaultValue, int minimum, int maximum)
        {
            var value = GetSetting(configurationKey, environmentKey);
            if (string.IsNullOrWhiteSpace(value))
            {
                return defaultValue;
            }
            if (!int.TryParse(value, NumberStyles.Integer, CultureInfo.InvariantCulture, out var parsed) || parsed < minimum || parsed > maximum)
            {
                throw new InvalidOperationException($"Configuration {configurationKey} must be an integer between {minimum} and {maximum}.");
            }
            return parsed;
        }

        private decimal GetBoundedDecimalSetting(string configurationKey, string environmentKey, decimal defaultValue, decimal minimum, decimal maximum)
        {
            var value = GetSetting(configurationKey, environmentKey);
            if (string.IsNullOrWhiteSpace(value))
            {
                return defaultValue;
            }
            if (!decimal.TryParse(value, NumberStyles.Number, CultureInfo.InvariantCulture, out var parsed) || parsed < minimum || parsed > maximum)
            {
                throw new InvalidOperationException($"Configuration {configurationKey} must be a decimal between {minimum} and {maximum}.");
            }
            return parsed;
        }

        private static ConsolidationUtxo ParseUtxo(JsonElement value)
        {
            return new ConsolidationUtxo(
                value.GetProperty("txid").GetString() ?? string.Empty,
                value.GetProperty("vout").GetInt32(),
                ReadDecimal(value.GetProperty("amount"), "UTXO amount"),
                value.TryGetProperty("confirmations", out var confirmations) ? confirmations.GetInt32() : 0,
                value.TryGetProperty("spendable", out var spendable) && spendable.GetBoolean(),
                value.TryGetProperty("solvable", out var solvable) && solvable.GetBoolean(),
                value.TryGetProperty("safe", out var safe) && safe.GetBoolean());
        }

        private static JsonElement RequireResult(JsonDocument document, string method)
        {
            if (!document.RootElement.TryGetProperty("result", out var result) || result.ValueKind == JsonValueKind.Null)
            {
                throw new InvalidOperationException($"Bitcoin RPC method {method} returned no result.");
            }
            return result;
        }

        private static decimal ReadDecimal(JsonElement value, string fieldName)
        {
            if (!value.TryGetDecimal(out var result) || result < 0m)
            {
                throw new InvalidOperationException($"Bitcoin RPC field {fieldName} must be a non-negative finite decimal value.");
            }
            return result;
        }

        private static bool IsLiteralTrue(string? value) => string.Equals(value, "true", StringComparison.Ordinal);

        private static bool IsWalletRpcMethod(string method) => method is
            "gettransaction" or
            "getbalance" or
            "sendtoaddress" or
            "getnewaddress" or
            "listunspent" or
            "walletcreatefundedpsbt" or
            "walletprocesspsbt" or
            "getbalances";

        private static bool IsHexTransactionId(string value) =>
            value.Length == 64 && value.All(character => Uri.IsHexDigit(character));

        private static double DecimalToFiniteDouble(decimal value, string fieldName)
        {
            var result = (double)value;
            if (!double.IsFinite(result) || result < 0d)
            {
                throw new InvalidOperationException($"The {fieldName} cannot be represented as a finite non-negative result value.");
            }
            return result;
        }

        private static string SanitizeRpcMessage(string? message)
        {
            if (string.IsNullOrWhiteSpace(message))
            {
                return "unspecified RPC error";
            }
            var sanitized = message.Replace('\r', ' ').Replace('\n', ' ').Trim();
            return sanitized.Length <= 300 ? sanitized : sanitized[..300];
        }

        private static BitcoinUtxoConsolidationResult Failure(string error) => new()
        {
            Success = false,
            ConsolidationTxHash = string.Empty,
            Error = error
        };

        private sealed record ConsolidationUtxo(
            string TxId,
            int Vout,
            decimal Amount,
            int Confirmations,
            bool Spendable,
            bool Solvable,
            bool Safe);

        public async Task<BitcoinAddressValidationResult> ValidateBitcoinAddressAsync(string address)
        {
            try
            {
                try
                {
                    _logger.LogInformation("Validating Bitcoin address via Bitcoin Core RPC: {Address}", address);
                    var result = await CallRpcAsync("validateaddress", address);
                    var validation = result.RootElement.GetProperty("result");
                    var isValid = validation.GetProperty("isvalid").GetBoolean();
                    
                    var addressType = "Unknown";
                    if (isValid && validation.TryGetProperty("address_type", out var typeElement))
                    {
                        addressType = typeElement.GetString() ?? "Unknown";
                    }

                    _logger.LogInformation("Bitcoin Core RPC validation result for {Address}: {IsValid}", address, isValid);
                    return new BitcoinAddressValidationResult
                    {
                        Address = address,
                        IsValid = isValid,
                        AddressType = addressType,
                        Success = true
                    };
                }
                catch (Exception rpcEx)
                {
                    _logger.LogWarning(rpcEx, "Bitcoin Core RPC unavailable for address validation, using offline validation for {Address}", address);
                    
                    var offlineResult = ValidateBitcoinAddressOffline(address);
                    _logger.LogInformation("Offline Bitcoin address validation result for {Address}: {IsValid}", address, offlineResult.IsValid);
                    return offlineResult;
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating Bitcoin address {Address}", address);
                throw;
            }
        }

        private BitcoinAddressValidationResult ValidateBitcoinAddressOffline(string address)
        {
            if (string.IsNullOrEmpty(address))
            {
                return new BitcoinAddressValidationResult
                {
                    Address = address,
                    IsValid = false,
                    AddressType = "Empty",
                    Success = true
                };
            }

            if (address.StartsWith("bc1") || address.StartsWith("tb1"))
            {
                if (address.Length < 42 || address.Length > 90)
                {
                    return new BitcoinAddressValidationResult
                    {
                        Address = address,
                        IsValid = false,
                        AddressType = "Bech32-Invalid",
                        Success = true
                    };
                }
                
                var validChars = "qpzry9x8gf2tvdw0s3jn54khce6mua7l";
                foreach (char c in address.Substring(3)) // Skip "bc1" or "tb1"
                {
                    if (!validChars.Contains(char.ToLower(c)))
                    {
                        return new BitcoinAddressValidationResult
                        {
                            Address = address,
                            IsValid = false,
                            AddressType = "Bech32-Invalid",
                            Success = true
                        };
                    }
                }
                
                return new BitcoinAddressValidationResult
                {
                    Address = address,
                    IsValid = true,
                    AddressType = "Bech32-Offline",
                    Success = true
                };
            }

            if (address.StartsWith("1"))
            {
                if (address.Length < 26 || address.Length > 35)
                {
                    return new BitcoinAddressValidationResult
                    {
                        Address = address,
                        IsValid = false,
                        AddressType = "P2PKH-Invalid",
                        Success = true
                    };
                }
                
                var validChars = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";
                foreach (char c in address)
                {
                    if (!validChars.Contains(c))
                    {
                        return new BitcoinAddressValidationResult
                        {
                            Address = address,
                            IsValid = false,
                            AddressType = "P2PKH-Invalid",
                            Success = true
                        };
                    }
                }
                
                return new BitcoinAddressValidationResult
                {
                    Address = address,
                    IsValid = true,
                    AddressType = "P2PKH-Offline",
                    Success = true
                };
            }

            if (address.StartsWith("3"))
            {
                if (address.Length < 26 || address.Length > 35)
                {
                    return new BitcoinAddressValidationResult
                    {
                        Address = address,
                        IsValid = false,
                        AddressType = "P2SH-Invalid",
                        Success = true
                    };
                }
                
                var validChars = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";
                foreach (char c in address)
                {
                    if (!validChars.Contains(c))
                    {
                        return new BitcoinAddressValidationResult
                        {
                            Address = address,
                            IsValid = false,
                            AddressType = "P2SH-Invalid",
                            Success = true
                        };
                    }
                }
                
                return new BitcoinAddressValidationResult
                {
                    Address = address,
                    IsValid = true,
                    AddressType = "P2SH-Offline",
                    Success = true
                };
            }

            return new BitcoinAddressValidationResult
            {
                Address = address,
                IsValid = false,
                AddressType = "Unknown",
                Success = true
            };
        }

        public async Task<BitcoinWalletBalanceResult> GetWalletBalanceAsync()
        {
            try
            {
                var result = await CallRpcAsync("getbalances");
                var balances = result.RootElement.GetProperty("result").GetProperty("mine");
                var trusted = balances.GetProperty("trusted").GetDouble();
                var untrustedPending = balances.GetProperty("untrusted_pending").GetDouble();
                
                return new BitcoinWalletBalanceResult
                {
                    Success = true,
                    ConfirmedBalance = trusted,
                    UnconfirmedBalance = untrustedPending,
                    TotalBalance = trusted + untrustedPending
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting Bitcoin wallet balance");
                throw;
            }
        }

        public async Task<BitcoinMempoolInfoResult> GetMempoolInfoAsync()
        {
            try
            {
                var result = await CallRpcAsync("getmempoolinfo");
                var mempool = result.RootElement.GetProperty("result");
                
                return new BitcoinMempoolInfoResult
                {
                    Success = true,
                    TransactionCount = mempool.GetProperty("size").GetInt32(),
                    MempoolSizeBytes = mempool.GetProperty("bytes").GetInt64(),
                    MinimumFeeRate = mempool.GetProperty("mempoolminfee").GetDouble() * 100000
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting Bitcoin mempool info");
                throw;
            }
        }
    }
}
