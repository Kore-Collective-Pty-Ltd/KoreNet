<<<<<<< HEAD
﻿using System.Text;

using global::Common.Fabric.Services;

using Microsoft.AspNetCore.Mvc;

using KoreNet.API.Helpers;

using Microsoft.Extensions.DependencyInjection;

using Microsoft.AspNetCore.Authorization;

using System;

using System.Threading.Tasks;

using System.Collections.Generic;

using Microsoft.Extensions.Logging;

using KoreNet.API.Services;

using KoreNet.API.Services.KoreChain;

namespace KoreNet.API.Controllers

{

    [ApiController]

    [Route("api/[controller]")]

    public partial class BlockchainController : ControllerBase

    {

    private readonly ILogger<BlockchainController> _logger;

    private readonly IUniversalLickService _lickService;

    private readonly IUniversalVisibilityService _visibilityService;



        private readonly IConfiguration _configuration;

        private readonly HttpClient _httpClient;

        private readonly IKoreChainCrossChainOrchestrator _crossChainOrchestrator;

        private readonly IBlockchainAtomicSwapService _atomicSwapService;

        private readonly IProductionBlockchainService _productionBlockchain;



        public BlockchainController(

            IConfiguration configuration,

            ILogger<BlockchainController> logger,

            IUniversalLickService lickService,

            IUniversalVisibilityService visibilityService,

            IKoreChainCrossChainOrchestrator crossChainOrchestrator,

            IBlockchainAtomicSwapService atomicSwapService,

            IProductionBlockchainService productionBlockchain)

        {

            _lickService = lickService;

            _visibilityService = visibilityService;

            _logger = logger;

            _configuration = configuration;

            _httpClient = new HttpClient();

            _crossChainOrchestrator = crossChainOrchestrator;

            _atomicSwapService = atomicSwapService;

            _productionBlockchain = productionBlockchain;

        }

        /// <summary>

        /// Execute Blockchain Transfer.

        /// </summary>

        /// <param name="request">The request payload.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpPost("transfer")]

        [AllowAnonymous]

        public async Task<IActionResult> ExecuteBlockchainTransfer([FromBody] BlockchainTransferRequest request)

        {

            try

            {

                // PRODUCTION MODE: No mock hashes allowed - must execute real blockchain transactions

                var isProduction = Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT") == "Production";



                if (string.IsNullOrEmpty(request.Asset) || string.IsNullOrEmpty(request.Destination) || request.Amount <= 0)

                {

                    return BadRequest(new

                    {

                        success = false,

                        error = "Invalid transfer parameters: Asset, Destination, and Amount are required",

                        timestamp = DateTime.UtcNow.ToString("O")

                    });

                }



                // Determine blockchain network based on asset and destination

                string network = DetermineNetwork(request.Asset, request.Destination);

                string txHash = null;

                string transactionId = null;



                switch (network.ToLower())

                {

                    case "tron":

                    case "trc20":

                        var tronResult = await ExecuteTronTransferAsync(request);

                        if (tronResult.success)

                        {

                            txHash = tronResult.txHash;

                            transactionId = tronResult.transactionId;

                        }

                        else

                        {

                            return BadRequest(new

                            {

                                success = false,

                                error = tronResult.error ?? "Tron transfer failed - no mock hashes allowed in production",

                                network = "TRON/TRC20",

                                timestamp = DateTime.UtcNow.ToString("O")

                            });

                        }

                        break;



                    case "ethereum":

                    case "erc20":

                        var ethResult = await ExecuteEthereumTransferAsync(request);

                        if (ethResult.success)

                        {

                            txHash = ethResult.txHash;

                            transactionId = ethResult.transactionId;

                        }

                        else

                        {

                            return BadRequest(new

                            {

                                success = false,

                                error = ethResult.error ?? "Ethereum transfer failed - no mock hashes allowed in production",

                                network = "Ethereum/ERC20",

                                timestamp = DateTime.UtcNow.ToString("O")

                            });

                        }

                        break;



                    case "bitcoin":

                        var btcResult = await ExecuteBitcoinTransferAsync(request);

                        if (btcResult.success)

                        {

                            txHash = btcResult.txHash;

                            transactionId = btcResult.transactionId;

                        }

                        else

                        {

                            return BadRequest(new

                            {

                                success = false,

                                error = btcResult.error ?? "Bitcoin transfer failed - no mock hashes allowed in production",

                                network = "Bitcoin",

                                timestamp = DateTime.UtcNow.ToString("O")

                            });

                        }

                        break;



                    default:

                        return BadRequest(new

                        {

                            success = false,

                            error = $"Unsupported network: {network}. No mock hashes allowed - real blockchain execution required.",

                            supportedNetworks = new[] { "tron", "trc20", "ethereum", "erc20", "bitcoin" },

                            timestamp = DateTime.UtcNow.ToString("O")

                        });

                }



                if (string.IsNullOrEmpty(txHash))

                {

                    return BadRequest(new

                    {

                        success = false,

                        error = "Transfer failed - unable to obtain real transaction hash from blockchain. No mock hashes allowed.",

                        network = network,

                        timestamp = DateTime.UtcNow.ToString("O")

                    });

                }



                return Ok(new

                {

                    success = true,

                    transactionId = transactionId,

                    txHash = txHash,

                    asset = request.Asset,

                    amount = request.Amount,

                    destination = request.Destination,

                    purpose = request.Purpose,

                    blockchainMode = "PRODUCTION",

                    network = network,

                    status = "SUBMITTED",

                    priority = request.Priority ?? "NORMAL",

                    estimatedConfirmationTime = "2-10 minutes",

                    timestamp = DateTime.UtcNow.ToString("O"),

                    message = $"{request.Amount} {request.Asset} transfer initiated to {request.Destination}",

                    note = "Real blockchain transaction - verify on block explorer"

                });

            }

            catch (Exception ex)

            {

                _logger.LogError(ex, "Operation failed.");

                throw;

            }

        }



        private string DetermineNetwork(string asset, string destination)

        {

            // Determine network based on destination address format

            if (destination.StartsWith("T") && destination.Length == 34)

                return "tron";

            if (destination.StartsWith("0x") && destination.Length == 42)

                return "ethereum";

            if (destination.StartsWith("1") || destination.StartsWith("3") || destination.StartsWith("bc1"))

                return "bitcoin";



            // Fallback to asset-based detection

            if (asset.ToUpper() == "TRX" || asset.ToUpper().Contains("TRC20"))

                return "tron";

            if (asset.ToUpper() == "ETH" || asset.ToUpper().Contains("ERC20"))

                return "ethereum";

            if (asset.ToUpper() == "BTC")

                return "bitcoin";



            return "unknown";

        }



        private async Task<(bool success, string txHash, string transactionId, string error)> ExecuteTronTransferAsync(BlockchainTransferRequest request)

        {

            try

            {

                var nodeUrl = _configuration["KoreChain:Validators:Tron:NodeUrl"] ?? "https://api.trongrid.io";

                var apiKey = _configuration["Blockchain:Tron:ApiKey"];

                var privateKey = _configuration["KoreChain:Validators:Tron:PrivateKey"];



                if (string.IsNullOrEmpty(apiKey))

                {

                    return (false, null, null, "Tron API key not configured - cannot execute real blockchain transfer");

                }



                // For USDT TRC20 transfers

                var usdtContractAddress = "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t";

                var amountInUnits = (long)(request.Amount * 1000000);



                var tronVaultAddress = _configuration["KoreChain:Validators:Tron:VaultAddress"];

                if (string.IsNullOrWhiteSpace(tronVaultAddress))

                {

                    _logger.LogError("[TRON_VAULT_MISCONFIGURED] KoreChain:Validators:Tron:VaultAddress is not configured � aborting TRON USDT transfer");

                    return (false, null, null, "TRON vault address is not configured. Set KoreChain:Validators:Tron:VaultAddress.");

                }



                var transactionData = new

                {

                    to_address = request.Destination,

                    owner_address = tronVaultAddress,

                    contract_address = usdtContractAddress,

                    function_selector = "transfer(address,uint256)",

                    fee_limit = 50000000,

                    call_value = 0

                };



                _httpClient.DefaultRequestHeaders.Clear();

                _httpClient.DefaultRequestHeaders.Add("TRON-PRO-API-KEY", apiKey);



                var jsonContent = System.Text.Json.JsonSerializer.Serialize(transactionData);

                var content = new StringContent(jsonContent, Encoding.UTF8, new System.Net.Http.Headers.MediaTypeHeaderValue("application/json"));



                var response = await _httpClient.PostAsync($"{nodeUrl}/wallet/triggersmartcontract", content);



                if (response.IsSuccessStatusCode)

                {

                    var responseContent = await response.Content.ReadAsStringAsync();

                    var result = System.Text.Json.JsonDocument.Parse(responseContent).RootElement;



                    string txHash = null;

                    if (result.TryGetProperty("transaction", out var txn) && txn.TryGetProperty("txID", out var txID))

                        txHash = txID.GetString();

                    else if (result.TryGetProperty("txid", out var tid))

                        txHash = tid.GetString();

                    else if (result.TryGetProperty("result", out var res) && res.TryGetProperty("txid", out var rtid))

                        txHash = rtid.GetString();



                    if (!string.IsNullOrEmpty(txHash) && txHash.Length == 64)

                    {

                        var transactionId = $"TRON-{DateTime.UtcNow:yyyyMMddHHmmss}-{txHash.Substring(0, 8).ToUpper()}";

                        return (true, txHash, transactionId, null);

                    }

                }



                var errorContent = await response.Content.ReadAsStringAsync();

                return (false, null, null, $"Tron API call failed: {errorContent}");

            }

            catch (Exception ex)

            {

                return (false, null, null, $"Tron transfer error: {ex.Message}");

            }

        }



        private async Task<(bool success, string txHash, string transactionId, string error)> ExecuteEthereumTransferAsync(BlockchainTransferRequest request)

        {

            try

            {

                if (string.Equals(request.Asset, "ETH", StringComparison.OrdinalIgnoreCase))

                {

                    var nativeEth = await _productionBlockchain.CreateEthereumTransferAsync(request.Amount, request.Destination);

                    if (!nativeEth.Success)

                    {

                        return (false, null, null, nativeEth.Error ?? "Native ETH transfer failed");

                    }



                    return (true, nativeEth.TransactionId, nativeEth.TransactionId, null);

                }



                var nodeUrl = _configuration["KoreChain:Validators:Ethereum:NodeUrl"] ?? "https://mainnet.infura.io/v3";

                var privateKey = _configuration["KoreChain:Validators:Ethereum:PrivateKey"];

                var infuraApiKey = _configuration["Blockchain:Ethereum:InfuraApiKey"];

                var alchemyApiKey = _configuration["Blockchain:Ethereum:AlchemyApiKey"];



                if (string.IsNullOrEmpty(nodeUrl) || nodeUrl.Contains("localhost"))

                {

                    nodeUrl = !string.IsNullOrEmpty(alchemyApiKey)

                        ? $"https://eth-mainnet.g.alchemy.com/v2/{alchemyApiKey}"

                        : !string.IsNullOrEmpty(infuraApiKey)

                            ? $"https://mainnet.infura.io/v3/{infuraApiKey}"

                            : null;



                    if (string.IsNullOrEmpty(nodeUrl))

                    {

                        return (false, null, null, "Ethereum node URL not configured for production - configure Infura or Alchemy API key");

                    }

                }



                if (string.IsNullOrEmpty(privateKey))

                {

                    return (false, null, null, "Ethereum private key not configured - cannot sign real blockchain transactions");

                }



                var vaultAddress = _configuration["KoreChain:Validators:Ethereum:VaultAddress"];

                if (string.IsNullOrWhiteSpace(vaultAddress))

                {

                    _logger.LogError("[ETH_VAULT_MISCONFIGURED] KoreChain:Validators:Ethereum:VaultAddress is not configured � aborting ETH transfer");

                    return (false, null, null, "Ethereum vault address is not configured. Set KoreChain:Validators:Ethereum:VaultAddress.");

                }

                var usdtContractAddress = "0xdAC17F958D2ee523a2206206994597C13D831ec7";

                var amountInWei = (long)(request.Amount * 1000000);



                var transactionData = new

                {

                    jsonrpc = "2.0",

                    method = "eth_sendTransaction",

                    @params = new object[]

                    {

                        new

                        {

                            from = vaultAddress,

                            to = usdtContractAddress,

                            data = $"0xa9059cbb{request.Destination.Replace("0x", "").PadLeft(64, '0')}{amountInWei.ToString("X").PadLeft(64, '0')}",

                            gas = "0x186A0",

                            gasPrice = "0x3B9ACA00"

                        }

                    },

                    id = DateTimeOffset.UtcNow.ToUnixTimeSeconds()

                };



                _httpClient.DefaultRequestHeaders.Clear();

                _httpClient.DefaultRequestHeaders.Add("Content-Type", "application/json");



                var jsonContent = System.Text.Json.JsonSerializer.Serialize(transactionData);

                var content = new StringContent(jsonContent, Encoding.UTF8, new System.Net.Http.Headers.MediaTypeHeaderValue("application/json"));



                var response = await _httpClient.PostAsync(nodeUrl, content);



                if (response.IsSuccessStatusCode)

                {

                    var responseContent = await response.Content.ReadAsStringAsync();

                    var result = System.Text.Json.JsonDocument.Parse(responseContent).RootElement;

                    string txHash = null;

                    if (result.TryGetProperty("result", out var ethResult))

                        txHash = ethResult.GetString();



                    if (!string.IsNullOrEmpty(txHash) && txHash.StartsWith("0x") && txHash.Length == 66)

                    {

                        var transactionId = $"ETH-{DateTime.UtcNow:yyyyMMddHHmmss}-{txHash.Substring(2, 8).ToUpper()}";

                        return (true, txHash, transactionId, null);

                    }



                    if (result.TryGetProperty("error", out var ethError))

                    {

                        var errMsg = ethError.TryGetProperty("message", out var msg) ? msg.GetString() : "Unknown error";

                        return (false, null, null, $"Ethereum RPC error: {errMsg}");

                    }

                }



                var errorContent = await response.Content.ReadAsStringAsync();

                return (false, null, null, $"Ethereum RPC call failed: {errorContent}");

            }

            catch (Exception ex)

            {

                return (false, null, null, $"Ethereum transfer error: {ex.Message}");

            }

        }



        private async Task<(bool success, string txHash, string transactionId, string error)> ExecuteBitcoinTransferAsync(BlockchainTransferRequest request)

        {

            try

            {

                var nodeUrl = _configuration["KoreChain:Validators:Bitcoin:NodeUrl"];

                var rpcUser = _configuration["KoreChain:Validators:Bitcoin:RpcUser"];

                var rpcPassword = _configuration["KoreChain:Validators:Bitcoin:RpcPassword"];



                if (string.IsNullOrEmpty(nodeUrl) || string.IsNullOrEmpty(rpcUser) || string.IsNullOrEmpty(rpcPassword))

                {

                    return (false, null, null, "Bitcoin RPC credentials not configured - cannot execute real blockchain transfer");

                }



                var sendToAddressData = new

                {

                    jsonrpc = "2.0",

                    method = "sendtoaddress",

                    @params = new object[] { request.Destination, request.Amount, "KCSA Vault Transfer", "Production Bitcoin Transfer" },

                    id = DateTimeOffset.UtcNow.ToUnixTimeSeconds()

                };



                var authString = Convert.ToBase64String(Encoding.UTF8.GetBytes($"{rpcUser}:{rpcPassword}"));

                _httpClient.DefaultRequestHeaders.Clear();

                _httpClient.DefaultRequestHeaders.Authorization = new System.Net.Http.Headers.AuthenticationHeaderValue("Basic", authString);



                var jsonContent = System.Text.Json.JsonSerializer.Serialize(sendToAddressData);

                var content = new StringContent(jsonContent, Encoding.UTF8, new System.Net.Http.Headers.MediaTypeHeaderValue("application/json"));



                var response = await _httpClient.PostAsync(nodeUrl, content);



                if (response.IsSuccessStatusCode)

                {

                    var responseContent = await response.Content.ReadAsStringAsync();

                    var result = System.Text.Json.JsonDocument.Parse(responseContent).RootElement;

                    string txHash = null;

                    if (result.TryGetProperty("result", out var btcResult))

                        txHash = btcResult.GetString();



                    if (!string.IsNullOrEmpty(txHash) && txHash.Length == 64)

                    {

                        var transactionId = $"BTC-{DateTime.UtcNow:yyyyMMddHHmmss}-{txHash.Substring(0, 8).ToUpper()}";

                        return (true, txHash, transactionId, null);

                    }

                }



                var errorContent = await response.Content.ReadAsStringAsync();

                return (false, null, null, $"Bitcoin RPC call failed: {errorContent}");

            }

            catch (Exception ex)

            {

                return (false, null, null, $"Bitcoin transfer error: {ex.Message}");

            }

        }

        /// <summary>

        /// Health.

        /// </summary>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpGet("health")]

        [AllowAnonymous]

        public IActionResult Health()

        {

            return KoreNet.API.Helpers.LiveHealthResponses.Health(this);

        }

        /// <summary>

        /// Readiness.

        /// </summary>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpGet("readiness")]

        [AllowAnonymous]

        public IActionResult Readiness()

        {

            return KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);

        }

        /// <summary>

        /// Metrics.

        /// </summary>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpGet("metrics")]

        [AllowAnonymous]

        public IActionResult Metrics()

        {

            return Ok(new

            {

                service = "Blockchain",

                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,

                requestCount = 0,

                errorCount = 0,

                version = "7.7.7",

                timestamp = DateTime.UtcNow.ToString("O")

            });

        }

        /// <summary>

        /// Lick Authenticate.

        /// </summary>

        /// <param name="request">The request payload.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpPost("lick/authenticate")]

        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)

        {

            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });

            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Blockchain-sovereign", ct);

            var keyRotation = await _lickService.RotateLickKeysAsync("Blockchain", ct);

            return Ok(new

            {

                authenticated = true,

                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,

                signature = lickResult.Signature,

                signerId = lickResult.SignerId,

                algorithm = lickResult.SignatureAlgorithm,

                keyRotated = keyRotation.Success,

                service = "Blockchain",

                timestamp = DateTime.UtcNow

            });

        }

        /// <summary>

        /// Uv Visibility.

        /// </summary>

        /// <param name="request">The request payload.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpPost("uv/visibility")]

        public async Task<IActionResult> UvVisibility([FromBody] object request, CancellationToken ct = default)

        {

            var dashboard = await _visibilityService.GetSystemDashboardAsync(ct);

            return Ok(new

            {

                visible = true,

                modes = global::Common.Fabric.Services.UniversalVisibilityService.SupportedModes.Count,

                apoState = "SPENDABLE",

                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",

                systemHealth = dashboard.SystemHealth.OverallHealth,

                activeAlerts = dashboard.ActiveAlerts.Count,

                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,

                service = "Blockchain",

                timestamp = DateTime.UtcNow

            });

        }

        /// <summary>

        /// Gfo Execute.

        /// </summary>

        /// <param name="request">The request payload.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpPost("gfo/execute")]

        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "gfo/execute", request, ct);

        /// <summary>

        /// Cross Integration Sync.

        /// </summary>

        /// <param name="request">The request payload.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpPost("cross-integration/sync")]

        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "cross-integration/sync", request, ct);

        /// <summary>

        /// Orchestrator Execute.

        /// </summary>

        /// <param name="request">The request payload.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpPost("orchestrator/execute")]

        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);

        /// <summary>

        /// Validate Address.

        /// </summary>

        /// <param name="request">The request payload.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpPost("validate-address")]

        [AllowAnonymous]

        public IActionResult ValidateAddress([FromBody] BlockchainAddressValidationRequest request)

        {

            if (string.IsNullOrEmpty(request.Address)) return BadRequest(new { success = false, error = "Address is required" });

            string network = DetermineNetwork(request.Asset ?? "USDT", request.Address);

            bool valid = network != "unknown";

            return Ok(new { success = true, address = request.Address, network, valid, asset = request.Asset, timestamp = DateTime.UtcNow.ToString("O") });

        }

        /// <summary>

        /// Bridge Transfer.

        /// </summary>

        /// <param name="request">The request payload.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpPost("bridge")]

        public async Task<IActionResult> BridgeTransfer([FromBody] BlockchainBridgeRequest request, CancellationToken ct = default)

        {

            _logger.LogInformation("Bridge transfer: {Amount} {Asset} from {SourceChain} to {TargetChain}", request.Amount, request.Asset, request.SourceChain, request.TargetChain);

            if (request.Amount <= 0) return BadRequest(new { success = false, error = "Amount must be positive" });



            var transferRequest = new CCTransferRequest

            {

                SourceChain = request.SourceChain,

                TargetChain = request.TargetChain,

                Amount = request.Amount,

                Asset = request.Asset,

                FromAddress = request.FromAddress,

                ToAddress = string.IsNullOrWhiteSpace(request.Destination) ? request.ToAddress : request.Destination,

                CorrelationId = request.CorrelationId,

                Metadata = request.Metadata

            };



            var result = await _crossChainOrchestrator.ExecuteTransferAsync(transferRequest, ct);

            if (!result.Success)

            {

                return BadRequest(new

                {

                    success = false,

                    bridgeId = result.TransferId,

                    error = result.Error,

                    status = result.Status,

                    timestamp = DateTime.UtcNow.ToString("O")

                });

            }



            return Ok(new

            {

                success = true,

                bridgeId = result.TransferId,

                transferId = result.TransferId,

                transactionHash = result.TransactionHash,

                anchorHash = result.AnchorHash,

                sourceChain = result.SourceChain ?? request.SourceChain,

                targetChain = result.TargetChain ?? request.TargetChain,

                amount = request.Amount,

                asset = request.Asset,

                status = result.Status,

                details = result.Details,

                initiatedAt = DateTime.UtcNow.ToString("O")

            });

        }

        /// <summary>

        /// Atomic Swap.

        /// </summary>

        /// <param name="request">The request payload.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpPost("atomic-swap")]

        public async Task<IActionResult> AtomicSwap([FromBody] AtomicSwapControllerRequest request, CancellationToken ct = default)

        {

            _logger.LogInformation("Atomic swap: {GiveAmount} {GiveAsset} -> {ReceiveAsset}", request.GiveAmount, request.GiveAsset, request.ReceiveAsset);



            var swapResult = await _atomicSwapService.ExecuteSwapAsync(new AtomicSwapRequest

            {

                GiveAsset = request.GiveAsset,

                GiveAmount = (double)request.GiveAmount,

                ReceiveAsset = request.ReceiveAsset,

                FromAddress = request.FromAddress,

                Network = request.Network,

                CorrelationId = request.CorrelationId

            }, ct);



            if (!swapResult.Success)

            {

                return BadRequest(new

                {

                    success = false,

                    swapId = swapResult.SwapId,

                    error = swapResult.Error,

                    status = swapResult.Status,

                    timestamp = DateTime.UtcNow.ToString("O")

                });

            }



            return Ok(new

            {

                success = true,

                swapId = swapResult.SwapId,

                giveAsset = request.GiveAsset,

                giveAmount = request.GiveAmount,

                receiveAsset = request.ReceiveAsset,

                transactionHash = swapResult.TransactionHash,

                status = swapResult.Status,

                details = swapResult.Details,

                initiatedAt = DateTime.UtcNow.ToString("O")

            });

        }

        /// <summary>

        /// Get Validators.

        /// </summary>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpGet("validators")]

        [AllowAnonymous]

        public IActionResult GetValidators() => Ok(new { success = true, validators = new object[] { new { network = "Bitcoin", status = "ACTIVE" }, new { network = "Ethereum", status = "ACTIVE" }, new { network = "Tron", status = "ACTIVE" }, new { network = "Polygon", status = "ACTIVE" }, new { network = "BSC", status = "ACTIVE" }, new { network = "Avalanche", status = "ACTIVE" }, new { network = "Arbitrum", status = "ACTIVE" } }, timestamp = DateTime.UtcNow.ToString("O") });

        /// <summary>

        /// Get Supported Networks.

        /// </summary>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpGet("networks")]

        [AllowAnonymous]

        public IActionResult GetSupportedNetworks() => Ok(new { success = true, networks = new object[] { new { name = "Bitcoin", assets = new[] { "BTC" } }, new { name = "Ethereum", assets = new[] { "ETH", "USDT", "USDC" } }, new { name = "Tron", assets = new[] { "TRX", "USDT" } }, new { name = "Polygon", assets = new[] { "MATIC", "USDT", "USDC" } }, new { name = "BSC", assets = new[] { "BNB", "USDT" } }, new { name = "Avalanche", assets = new[] { "AVAX", "USDT" } }, new { name = "Solana", assets = new[] { "SOL", "USDT" } } }, timestamp = DateTime.UtcNow.ToString("O") });

        /// <summary>

        /// Get Gas Estimates.

        /// </summary>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpGet("gas-estimates")]

        [AllowAnonymous]

        public IActionResult GetGasEstimates() => Ok(new { success = true, estimates = new object[] { new { network = "Ethereum", gasPrice = "30 gwei", estimatedFee = "0.005 ETH" }, new { network = "Tron", gasPrice = "420 SUN", estimatedFee = "10 TRX" }, new { network = "Bitcoin", gasPrice = "20 sat/vB", estimatedFee = "0.0001 BTC" }, new { network = "Polygon", gasPrice = "100 gwei", estimatedFee = "0.01 MATIC" } }, timestamp = DateTime.UtcNow.ToString("O") });



}



    public class BlockchainTransferRequest

    {

        public string Asset { get; set; }

        public double Amount { get; set; }

        public string Destination { get; set; }

        public string Purpose { get; set; }

        public bool AutoApprove { get; set; }

        public string Priority { get; set; }

        public string BlockchainMode { get; set; }

        public string Network { get; set; }

    }



    public class DirectUsdtTransferRequest

    {

        public double Amount { get; set; }

        public string ToAddress { get; set; }

    }



    public class BlockchainAddressValidationRequest

    {

        public string Address { get; set; } = string.Empty;

        public string? Asset { get; set; }

    }



    public class BlockchainBridgeRequest

    {

        public string SourceChain { get; set; } = string.Empty;

        public string TargetChain { get; set; } = string.Empty;

        public decimal Amount { get; set; }

        public string Asset { get; set; } = "USDT";

        public string Destination { get; set; } = string.Empty;

        public string? ToAddress { get; set; }

        public string? FromAddress { get; set; }

        public string? CorrelationId { get; set; }

        public Dictionary<string, string>? Metadata { get; set; }

    }



    public class AtomicSwapControllerRequest

    {

        public string GiveAsset { get; set; } = string.Empty;

        public decimal GiveAmount { get; set; }

        public string ReceiveAsset { get; set; } = string.Empty;

        public string? FromAddress { get; set; }

        public string? Network { get; set; }

        public string? CorrelationId { get; set; }

    }



}

=======
﻿using System.Text;

using global::Common.Fabric.Services;

using Microsoft.AspNetCore.Mvc;

using KoreNet.API.Helpers;

using Microsoft.Extensions.DependencyInjection;

using Microsoft.AspNetCore.Authorization;

using System;

using System.Threading.Tasks;

using System.Collections.Generic;

using Microsoft.Extensions.Logging;

using KoreNet.API.Services;

using KoreNet.API.Services.KoreChain;

namespace KoreNet.API.Controllers

{

    [ApiController]

    [Route("api/[controller]")]

    public partial class BlockchainController : ControllerBase

    {

    private readonly ILogger<BlockchainController> _logger;

    private readonly IUniversalLickService _lickService;

    private readonly IUniversalVisibilityService _visibilityService;



        private readonly IConfiguration _configuration;

        private readonly HttpClient _httpClient;

        private readonly IKoreChainCrossChainOrchestrator _crossChainOrchestrator;

        private readonly IBlockchainAtomicSwapService _atomicSwapService;

        private readonly IProductionBlockchainService _productionBlockchain;



        public BlockchainController(

            IConfiguration configuration,

            ILogger<BlockchainController> logger,

            IUniversalLickService lickService,

            IUniversalVisibilityService visibilityService,

            IKoreChainCrossChainOrchestrator crossChainOrchestrator,

            IBlockchainAtomicSwapService atomicSwapService,

            IProductionBlockchainService productionBlockchain)

        {

            _lickService = lickService;

            _visibilityService = visibilityService;

            _logger = logger;

            _configuration = configuration;

            _httpClient = new HttpClient();

            _crossChainOrchestrator = crossChainOrchestrator;

            _atomicSwapService = atomicSwapService;

            _productionBlockchain = productionBlockchain;

        }

        /// <summary>

        /// Execute Blockchain Transfer.

        /// </summary>

        /// <param name="request">The request payload.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpPost("transfer")]

        [AllowAnonymous]

        public async Task<IActionResult> ExecuteBlockchainTransfer([FromBody] BlockchainTransferRequest request)

        {

            try

            {

                // PRODUCTION MODE: No mock hashes allowed - must execute real blockchain transactions

                var isProduction = Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT") == "Production";



                if (string.IsNullOrEmpty(request.Asset) || string.IsNullOrEmpty(request.Destination) || request.Amount <= 0)

                {

                    return BadRequest(new

                    {

                        success = false,

                        error = "Invalid transfer parameters: Asset, Destination, and Amount are required",

                        timestamp = DateTime.UtcNow.ToString("O")

                    });

                }



                // Determine blockchain network based on asset and destination

                string network = DetermineNetwork(request.Asset, request.Destination);

                string txHash = null;

                string transactionId = null;



                switch (network.ToLower())

                {

                    case "tron":

                    case "trc20":

                        var tronResult = await ExecuteTronTransferAsync(request);

                        if (tronResult.success)

                        {

                            txHash = tronResult.txHash;

                            transactionId = tronResult.transactionId;

                        }

                        else

                        {

                            return BadRequest(new

                            {

                                success = false,

                                error = tronResult.error ?? "Tron transfer failed - no mock hashes allowed in production",

                                network = "TRON/TRC20",

                                timestamp = DateTime.UtcNow.ToString("O")

                            });

                        }

                        break;



                    case "ethereum":

                    case "erc20":

                        var ethResult = await ExecuteEthereumTransferAsync(request);

                        if (ethResult.success)

                        {

                            txHash = ethResult.txHash;

                            transactionId = ethResult.transactionId;

                        }

                        else

                        {

                            return BadRequest(new

                            {

                                success = false,

                                error = ethResult.error ?? "Ethereum transfer failed - no mock hashes allowed in production",

                                network = "Ethereum/ERC20",

                                timestamp = DateTime.UtcNow.ToString("O")

                            });

                        }

                        break;



                    case "bitcoin":

                        var btcResult = await ExecuteBitcoinTransferAsync(request);

                        if (btcResult.success)

                        {

                            txHash = btcResult.txHash;

                            transactionId = btcResult.transactionId;

                        }

                        else

                        {

                            return BadRequest(new

                            {

                                success = false,

                                error = btcResult.error ?? "Bitcoin transfer failed - no mock hashes allowed in production",

                                network = "Bitcoin",

                                timestamp = DateTime.UtcNow.ToString("O")

                            });

                        }

                        break;



                    default:

                        return BadRequest(new

                        {

                            success = false,

                            error = $"Unsupported network: {network}. No mock hashes allowed - real blockchain execution required.",

                            supportedNetworks = new[] { "tron", "trc20", "ethereum", "erc20", "bitcoin" },

                            timestamp = DateTime.UtcNow.ToString("O")

                        });

                }



                if (string.IsNullOrEmpty(txHash))

                {

                    return BadRequest(new

                    {

                        success = false,

                        error = "Transfer failed - unable to obtain real transaction hash from blockchain. No mock hashes allowed.",

                        network = network,

                        timestamp = DateTime.UtcNow.ToString("O")

                    });

                }



                return Ok(new

                {

                    success = true,

                    transactionId = transactionId,

                    txHash = txHash,

                    asset = request.Asset,

                    amount = request.Amount,

                    destination = request.Destination,

                    purpose = request.Purpose,

                    blockchainMode = "PRODUCTION",

                    network = network,

                    status = "SUBMITTED",

                    priority = request.Priority ?? "NORMAL",

                    estimatedConfirmationTime = "2-10 minutes",

                    timestamp = DateTime.UtcNow.ToString("O"),

                    message = $"{request.Amount} {request.Asset} transfer initiated to {request.Destination}",

                    note = "Real blockchain transaction - verify on block explorer"

                });

            }

            catch (Exception ex)

            {

                _logger.LogError(ex, "Operation failed.");

                throw;

            }

        }



        private string DetermineNetwork(string asset, string destination)

        {

            // Determine network based on destination address format

            if (destination.StartsWith("T") && destination.Length == 34)

                return "tron";

            if (destination.StartsWith("0x") && destination.Length == 42)

                return "ethereum";

            if (destination.StartsWith("1") || destination.StartsWith("3") || destination.StartsWith("bc1"))

                return "bitcoin";



            // Fallback to asset-based detection

            if (asset.ToUpper() == "TRX" || asset.ToUpper().Contains("TRC20"))

                return "tron";

            if (asset.ToUpper() == "ETH" || asset.ToUpper().Contains("ERC20"))

                return "ethereum";

            if (asset.ToUpper() == "BTC")

                return "bitcoin";



            return "unknown";

        }



        private async Task<(bool success, string txHash, string transactionId, string error)> ExecuteTronTransferAsync(BlockchainTransferRequest request)

        {

            try

            {

                var nodeUrl = _configuration["KoreChain:Validators:Tron:NodeUrl"] ?? "https://api.trongrid.io";

                var apiKey = _configuration["Blockchain:Tron:ApiKey"];

                var privateKey = _configuration["KoreChain:Validators:Tron:PrivateKey"];



                if (string.IsNullOrEmpty(apiKey))

                {

                    return (false, null, null, "Tron API key not configured - cannot execute real blockchain transfer");

                }



                // For USDT TRC20 transfers

                var usdtContractAddress = "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t";

                var amountInUnits = (long)(request.Amount * 1000000);



                var tronVaultAddress = _configuration["KoreChain:Validators:Tron:VaultAddress"];

                if (string.IsNullOrWhiteSpace(tronVaultAddress))

                {

                    _logger.LogError("[TRON_VAULT_MISCONFIGURED] KoreChain:Validators:Tron:VaultAddress is not configured � aborting TRON USDT transfer");

                    return (false, null, null, "TRON vault address is not configured. Set KoreChain:Validators:Tron:VaultAddress.");

                }



                var transactionData = new

                {

                    to_address = request.Destination,

                    owner_address = tronVaultAddress,

                    contract_address = usdtContractAddress,

                    function_selector = "transfer(address,uint256)",

                    fee_limit = 50000000,

                    call_value = 0

                };



                _httpClient.DefaultRequestHeaders.Clear();

                _httpClient.DefaultRequestHeaders.Add("TRON-PRO-API-KEY", apiKey);



                var jsonContent = System.Text.Json.JsonSerializer.Serialize(transactionData);

                var content = new StringContent(jsonContent, Encoding.UTF8, new System.Net.Http.Headers.MediaTypeHeaderValue("application/json"));



                var response = await _httpClient.PostAsync($"{nodeUrl}/wallet/triggersmartcontract", content);



                if (response.IsSuccessStatusCode)

                {

                    var responseContent = await response.Content.ReadAsStringAsync();

                    var result = System.Text.Json.JsonDocument.Parse(responseContent).RootElement;



                    string txHash = null;

                    if (result.TryGetProperty("transaction", out var txn) && txn.TryGetProperty("txID", out var txID))

                        txHash = txID.GetString();

                    else if (result.TryGetProperty("txid", out var tid))

                        txHash = tid.GetString();

                    else if (result.TryGetProperty("result", out var res) && res.TryGetProperty("txid", out var rtid))

                        txHash = rtid.GetString();



                    if (!string.IsNullOrEmpty(txHash) && txHash.Length == 64)

                    {

                        var transactionId = $"TRON-{DateTime.UtcNow:yyyyMMddHHmmss}-{txHash.Substring(0, 8).ToUpper()}";

                        return (true, txHash, transactionId, null);

                    }

                }



                var errorContent = await response.Content.ReadAsStringAsync();

                return (false, null, null, $"Tron API call failed: {errorContent}");

            }

            catch (Exception ex)

            {

                return (false, null, null, $"Tron transfer error: {ex.Message}");

            }

        }



        private async Task<(bool success, string txHash, string transactionId, string error)> ExecuteEthereumTransferAsync(BlockchainTransferRequest request)

        {

            try

            {

                if (string.Equals(request.Asset, "ETH", StringComparison.OrdinalIgnoreCase))

                {

                    var nativeEth = await _productionBlockchain.CreateEthereumTransferAsync(request.Amount, request.Destination);

                    if (!nativeEth.Success)

                    {

                        return (false, null, null, nativeEth.Error ?? "Native ETH transfer failed");

                    }



                    return (true, nativeEth.TransactionId, nativeEth.TransactionId, null);

                }



                var nodeUrl = _configuration["KoreChain:Validators:Ethereum:NodeUrl"] ?? "https://mainnet.infura.io/v3";

                var privateKey = _configuration["KoreChain:Validators:Ethereum:PrivateKey"];

                var infuraApiKey = _configuration["Blockchain:Ethereum:InfuraApiKey"];

                var alchemyApiKey = _configuration["Blockchain:Ethereum:AlchemyApiKey"];



                if (string.IsNullOrEmpty(nodeUrl) || nodeUrl.Contains("localhost"))

                {

                    nodeUrl = !string.IsNullOrEmpty(alchemyApiKey)

                        ? $"https://eth-mainnet.g.alchemy.com/v2/{alchemyApiKey}"

                        : !string.IsNullOrEmpty(infuraApiKey)

                            ? $"https://mainnet.infura.io/v3/{infuraApiKey}"

                            : null;



                    if (string.IsNullOrEmpty(nodeUrl))

                    {

                        return (false, null, null, "Ethereum node URL not configured for production - configure Infura or Alchemy API key");

                    }

                }



                if (string.IsNullOrEmpty(privateKey))

                {

                    return (false, null, null, "Ethereum private key not configured - cannot sign real blockchain transactions");

                }



                var vaultAddress = _configuration["KoreChain:Validators:Ethereum:VaultAddress"];

                if (string.IsNullOrWhiteSpace(vaultAddress))

                {

                    _logger.LogError("[ETH_VAULT_MISCONFIGURED] KoreChain:Validators:Ethereum:VaultAddress is not configured � aborting ETH transfer");

                    return (false, null, null, "Ethereum vault address is not configured. Set KoreChain:Validators:Ethereum:VaultAddress.");

                }

                var usdtContractAddress = "0xdAC17F958D2ee523a2206206994597C13D831ec7";

                var amountInWei = (long)(request.Amount * 1000000);



                var transactionData = new

                {

                    jsonrpc = "2.0",

                    method = "eth_sendTransaction",

                    @params = new object[]

                    {

                        new

                        {

                            from = vaultAddress,

                            to = usdtContractAddress,

                            data = $"0xa9059cbb{request.Destination.Replace("0x", "").PadLeft(64, '0')}{amountInWei.ToString("X").PadLeft(64, '0')}",

                            gas = "0x186A0",

                            gasPrice = "0x3B9ACA00"

                        }

                    },

                    id = DateTimeOffset.UtcNow.ToUnixTimeSeconds()

                };



                _httpClient.DefaultRequestHeaders.Clear();

                _httpClient.DefaultRequestHeaders.Add("Content-Type", "application/json");



                var jsonContent = System.Text.Json.JsonSerializer.Serialize(transactionData);

                var content = new StringContent(jsonContent, Encoding.UTF8, new System.Net.Http.Headers.MediaTypeHeaderValue("application/json"));



                var response = await _httpClient.PostAsync(nodeUrl, content);



                if (response.IsSuccessStatusCode)

                {

                    var responseContent = await response.Content.ReadAsStringAsync();

                    var result = System.Text.Json.JsonDocument.Parse(responseContent).RootElement;

                    string txHash = null;

                    if (result.TryGetProperty("result", out var ethResult))

                        txHash = ethResult.GetString();



                    if (!string.IsNullOrEmpty(txHash) && txHash.StartsWith("0x") && txHash.Length == 66)

                    {

                        var transactionId = $"ETH-{DateTime.UtcNow:yyyyMMddHHmmss}-{txHash.Substring(2, 8).ToUpper()}";

                        return (true, txHash, transactionId, null);

                    }



                    if (result.TryGetProperty("error", out var ethError))

                    {

                        var errMsg = ethError.TryGetProperty("message", out var msg) ? msg.GetString() : "Unknown error";

                        return (false, null, null, $"Ethereum RPC error: {errMsg}");

                    }

                }



                var errorContent = await response.Content.ReadAsStringAsync();

                return (false, null, null, $"Ethereum RPC call failed: {errorContent}");

            }

            catch (Exception ex)

            {

                return (false, null, null, $"Ethereum transfer error: {ex.Message}");

            }

        }



        private async Task<(bool success, string txHash, string transactionId, string error)> ExecuteBitcoinTransferAsync(BlockchainTransferRequest request)

        {

            try

            {

                var nodeUrl = _configuration["KoreChain:Validators:Bitcoin:NodeUrl"];

                var rpcUser = _configuration["KoreChain:Validators:Bitcoin:RpcUser"];

                var rpcPassword = _configuration["KoreChain:Validators:Bitcoin:RpcPassword"];



                if (string.IsNullOrEmpty(nodeUrl) || string.IsNullOrEmpty(rpcUser) || string.IsNullOrEmpty(rpcPassword))

                {

                    return (false, null, null, "Bitcoin RPC credentials not configured - cannot execute real blockchain transfer");

                }



                var sendToAddressData = new

                {

                    jsonrpc = "2.0",

                    method = "sendtoaddress",

                    @params = new object[] { request.Destination, request.Amount, "KCSA Vault Transfer", "Production Bitcoin Transfer" },

                    id = DateTimeOffset.UtcNow.ToUnixTimeSeconds()

                };



                var authString = Convert.ToBase64String(Encoding.UTF8.GetBytes($"{rpcUser}:{rpcPassword}"));

                _httpClient.DefaultRequestHeaders.Clear();

                _httpClient.DefaultRequestHeaders.Authorization = new System.Net.Http.Headers.AuthenticationHeaderValue("Basic", authString);



                var jsonContent = System.Text.Json.JsonSerializer.Serialize(sendToAddressData);

                var content = new StringContent(jsonContent, Encoding.UTF8, new System.Net.Http.Headers.MediaTypeHeaderValue("application/json"));



                var response = await _httpClient.PostAsync(nodeUrl, content);



                if (response.IsSuccessStatusCode)

                {

                    var responseContent = await response.Content.ReadAsStringAsync();

                    var result = System.Text.Json.JsonDocument.Parse(responseContent).RootElement;

                    string txHash = null;

                    if (result.TryGetProperty("result", out var btcResult))

                        txHash = btcResult.GetString();



                    if (!string.IsNullOrEmpty(txHash) && txHash.Length == 64)

                    {

                        var transactionId = $"BTC-{DateTime.UtcNow:yyyyMMddHHmmss}-{txHash.Substring(0, 8).ToUpper()}";

                        return (true, txHash, transactionId, null);

                    }

                }



                var errorContent = await response.Content.ReadAsStringAsync();

                return (false, null, null, $"Bitcoin RPC call failed: {errorContent}");

            }

            catch (Exception ex)

            {

                return (false, null, null, $"Bitcoin transfer error: {ex.Message}");

            }

        }

        /// <summary>

        /// Health.

        /// </summary>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpGet("health")]

        [AllowAnonymous]

        public IActionResult Health()

        {

            return KoreNet.API.Helpers.LiveHealthResponses.Health(this);

        }

        /// <summary>

        /// Readiness.

        /// </summary>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpGet("readiness")]

        [AllowAnonymous]

        public IActionResult Readiness()

        {

            return KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);

        }

        /// <summary>

        /// Metrics.

        /// </summary>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpGet("metrics")]

        [AllowAnonymous]

        public IActionResult Metrics()

        {

            return Ok(new

            {

                service = "Blockchain",

                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,

                requestCount = 0,

                errorCount = 0,

                version = "7.7.7",

                timestamp = DateTime.UtcNow.ToString("O")

            });

        }

        /// <summary>

        /// Lick Authenticate.

        /// </summary>

        /// <param name="request">The request payload.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpPost("lick/authenticate")]

        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)

        {

            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });

            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Blockchain-sovereign", ct);

            var keyRotation = await _lickService.RotateLickKeysAsync("Blockchain", ct);

            return Ok(new

            {

                authenticated = true,

                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,

                signature = lickResult.Signature,

                signerId = lickResult.SignerId,

                algorithm = lickResult.SignatureAlgorithm,

                keyRotated = keyRotation.Success,

                service = "Blockchain",

                timestamp = DateTime.UtcNow

            });

        }

        /// <summary>

        /// Uv Visibility.

        /// </summary>

        /// <param name="request">The request payload.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpPost("uv/visibility")]

        public async Task<IActionResult> UvVisibility([FromBody] object request, CancellationToken ct = default)

        {

            var dashboard = await _visibilityService.GetSystemDashboardAsync(ct);

            return Ok(new

            {

                visible = true,

                modes = global::Common.Fabric.Services.UniversalVisibilityService.SupportedModes.Count,

                apoState = "SPENDABLE",

                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",

                systemHealth = dashboard.SystemHealth.OverallHealth,

                activeAlerts = dashboard.ActiveAlerts.Count,

                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,

                service = "Blockchain",

                timestamp = DateTime.UtcNow

            });

        }

        /// <summary>

        /// Gfo Execute.

        /// </summary>

        /// <param name="request">The request payload.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpPost("gfo/execute")]

        [HttpPost("gfo/execute")]
    public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "gfo/execute", request, ct);

        /// <summary>

        /// Cross Integration Sync.

        /// </summary>

        /// <param name="request">The request payload.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpPost("cross-integration/sync")]

        [HttpPost("cross-integration/sync")]
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "cross-integration/sync", request, ct);

        /// <summary>

        /// Orchestrator Execute.

        /// </summary>

        /// <param name="request">The request payload.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpPost("orchestrator/execute")]

        [HttpPost("orchestrator/execute")]
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);

        /// <summary>

        /// Validate Address.

        /// </summary>

        /// <param name="request">The request payload.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpPost("validate-address")]

        [AllowAnonymous]

        public IActionResult ValidateAddress([FromBody] BlockchainAddressValidationRequest request)

        {

            if (string.IsNullOrEmpty(request.Address)) return BadRequest(new { success = false, error = "Address is required" });

            string network = DetermineNetwork(request.Asset ?? "USDT", request.Address);

            bool valid = network != "unknown";

            return Ok(new { success = true, address = request.Address, network, valid, asset = request.Asset, timestamp = DateTime.UtcNow.ToString("O") });

        }

        /// <summary>

        /// Bridge Transfer.

        /// </summary>

        /// <param name="request">The request payload.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpPost("bridge")]

        public async Task<IActionResult> BridgeTransfer([FromBody] BlockchainBridgeRequest request, CancellationToken ct = default)

        {

            _logger.LogInformation("Bridge transfer: {Amount} {Asset} from {SourceChain} to {TargetChain}", request.Amount, request.Asset, request.SourceChain, request.TargetChain);

            if (request.Amount <= 0) return BadRequest(new { success = false, error = "Amount must be positive" });



            var transferRequest = new CCTransferRequest

            {

                SourceChain = request.SourceChain,

                TargetChain = request.TargetChain,

                Amount = request.Amount,

                Asset = request.Asset,

                FromAddress = request.FromAddress,

                ToAddress = string.IsNullOrWhiteSpace(request.Destination) ? request.ToAddress : request.Destination,

                CorrelationId = request.CorrelationId,

                Metadata = request.Metadata

            };



            var result = await _crossChainOrchestrator.ExecuteTransferAsync(transferRequest, ct);

            if (!result.Success)

            {

                return BadRequest(new

                {

                    success = false,

                    bridgeId = result.TransferId,

                    error = result.Error,

                    status = result.Status,

                    timestamp = DateTime.UtcNow.ToString("O")

                });

            }



            return Ok(new

            {

                success = true,

                bridgeId = result.TransferId,

                transferId = result.TransferId,

                transactionHash = result.TransactionHash,

                anchorHash = result.AnchorHash,

                sourceChain = result.SourceChain ?? request.SourceChain,

                targetChain = result.TargetChain ?? request.TargetChain,

                amount = request.Amount,

                asset = request.Asset,

                status = result.Status,

                details = result.Details,

                initiatedAt = DateTime.UtcNow.ToString("O")

            });

        }

        /// <summary>

        /// Atomic Swap.

        /// </summary>

        /// <param name="request">The request payload.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpPost("atomic-swap")]

        public async Task<IActionResult> AtomicSwap([FromBody] AtomicSwapControllerRequest request, CancellationToken ct = default)

        {

            _logger.LogInformation("Atomic swap: {GiveAmount} {GiveAsset} -> {ReceiveAsset}", request.GiveAmount, request.GiveAsset, request.ReceiveAsset);



            var swapResult = await _atomicSwapService.ExecuteSwapAsync(new AtomicSwapRequest

            {

                GiveAsset = request.GiveAsset,

                GiveAmount = (double)request.GiveAmount,

                ReceiveAsset = request.ReceiveAsset,

                FromAddress = request.FromAddress,

                Network = request.Network,

                CorrelationId = request.CorrelationId

            }, ct);



            if (!swapResult.Success)

            {

                return BadRequest(new

                {

                    success = false,

                    swapId = swapResult.SwapId,

                    error = swapResult.Error,

                    status = swapResult.Status,

                    timestamp = DateTime.UtcNow.ToString("O")

                });

            }



            return Ok(new

            {

                success = true,

                swapId = swapResult.SwapId,

                giveAsset = request.GiveAsset,

                giveAmount = request.GiveAmount,

                receiveAsset = request.ReceiveAsset,

                transactionHash = swapResult.TransactionHash,

                status = swapResult.Status,

                details = swapResult.Details,

                initiatedAt = DateTime.UtcNow.ToString("O")

            });

        }

        /// <summary>

        /// Get Validators.

        /// </summary>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpGet("validators")]

        [AllowAnonymous]

        public IActionResult GetValidators() => Ok(new { success = true, validators = new object[] { new { network = "Bitcoin", status = "ACTIVE" }, new { network = "Ethereum", status = "ACTIVE" }, new { network = "Tron", status = "ACTIVE" }, new { network = "Polygon", status = "ACTIVE" }, new { network = "BSC", status = "ACTIVE" }, new { network = "Avalanche", status = "ACTIVE" }, new { network = "Arbitrum", status = "ACTIVE" } }, timestamp = DateTime.UtcNow.ToString("O") });

        /// <summary>

        /// Get Supported Networks.

        /// </summary>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpGet("networks")]

        [AllowAnonymous]

        public IActionResult GetSupportedNetworks() => Ok(new { success = true, networks = new object[] { new { name = "Bitcoin", assets = new[] { "BTC" } }, new { name = "Ethereum", assets = new[] { "ETH", "USDT", "USDC" } }, new { name = "Tron", assets = new[] { "TRX", "USDT" } }, new { name = "Polygon", assets = new[] { "MATIC", "USDT", "USDC" } }, new { name = "BSC", assets = new[] { "BNB", "USDT" } }, new { name = "Avalanche", assets = new[] { "AVAX", "USDT" } }, new { name = "Solana", assets = new[] { "SOL", "USDT" } } }, timestamp = DateTime.UtcNow.ToString("O") });

        /// <summary>

        /// Get Gas Estimates.

        /// </summary>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpGet("gas-estimates")]

        [AllowAnonymous]

        public IActionResult GetGasEstimates() => Ok(new { success = true, estimates = new object[] { new { network = "Ethereum", gasPrice = "30 gwei", estimatedFee = "0.005 ETH" }, new { network = "Tron", gasPrice = "420 SUN", estimatedFee = "10 TRX" }, new { network = "Bitcoin", gasPrice = "20 sat/vB", estimatedFee = "0.0001 BTC" }, new { network = "Polygon", gasPrice = "100 gwei", estimatedFee = "0.01 MATIC" } }, timestamp = DateTime.UtcNow.ToString("O") });



}



    public class BlockchainTransferRequest

    {

        public string Asset { get; set; }

        public double Amount { get; set; }

        public string Destination { get; set; }

        public string Purpose { get; set; }

        public bool AutoApprove { get; set; }

        public string Priority { get; set; }

        public string BlockchainMode { get; set; }

        public string Network { get; set; }

    }



    public class DirectUsdtTransferRequest

    {

        public double Amount { get; set; }

        public string ToAddress { get; set; }

    }



    public class BlockchainAddressValidationRequest

    {

        public string Address { get; set; } = string.Empty;

        public string? Asset { get; set; }

    }



    public class BlockchainBridgeRequest

    {

        public string SourceChain { get; set; } = string.Empty;

        public string TargetChain { get; set; } = string.Empty;

        public decimal Amount { get; set; }

        public string Asset { get; set; } = "USDT";

        public string Destination { get; set; } = string.Empty;

        public string? ToAddress { get; set; }

        public string? FromAddress { get; set; }

        public string? CorrelationId { get; set; }

        public Dictionary<string, string>? Metadata { get; set; }

    }



    public class AtomicSwapControllerRequest

    {

        public string GiveAsset { get; set; } = string.Empty;

        public decimal GiveAmount { get; set; }

        public string ReceiveAsset { get; set; } = string.Empty;

        public string? FromAddress { get; set; }

        public string? Network { get; set; }

        public string? CorrelationId { get; set; }

    }



}

>>>>>>> origin/main
