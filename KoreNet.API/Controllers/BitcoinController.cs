using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreChain.Validators.Services;
using Common.Fabric.Audit;
using System;
using System.Threading.Tasks;
using Newtonsoft.Json;
using System.Net.Http;
using System.Text;
using Microsoft.Extensions.Configuration;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("btc")]
    public class BitcoinController : ControllerBase
    {
        private readonly IBitcoinValidatorService _bitcoinValidator;
        private readonly IAuditTrail _auditTrail;
        private readonly IConfiguration _configuration;
        private readonly HttpClient _httpClient;
        private readonly KoreNet.API.Services.IProductionBlockchainService _blockchainService;

        public BitcoinController(
            IBitcoinValidatorService bitcoinValidator,
            IAuditTrail auditTrail,
            IConfiguration configuration,
            HttpClient httpClient,
            KoreNet.API.Services.IProductionBlockchainService blockchainService)
        {
            _bitcoinValidator = bitcoinValidator;
            _auditTrail = auditTrail;
            _configuration = configuration;
            _httpClient = httpClient;
            _blockchainService = blockchainService;
        }

        [HttpGet("node/status")]
        [AllowAnonymous]
        public async Task<IActionResult> GetNodeStatus()
        {
            try
            {
                var nodeUrl = _configuration["KoreChain:Validators:Bitcoin:NodeUrl"] ?? 
                             _configuration["BitcoinNode:Url"] ?? 
                             "http://bitcoin-node:8332";

                var rpcUser = _configuration["KoreChain:Validators:Bitcoin:RpcUser"] ?? 
                             _configuration["BitcoinNode:RpcUser"] ?? "bitcoin";
                
                var rpcPassword = _configuration["KoreChain:Validators:Bitcoin:RpcPassword"] ?? 
                                 _configuration["BitcoinNode:RpcPassword"] ?? "bitcoin123";

                var blockchainInfoData = new
                {
                    jsonrpc = "2.0",
                    method = "getblockchaininfo",
                    @params = new object[0],
                    id = DateTimeOffset.UtcNow.ToUnixTimeSeconds()
                };

                var jsonContent = JsonConvert.SerializeObject(blockchainInfoData);
                var content = new StringContent(jsonContent, Encoding.UTF8, "application/json");

                if (!string.IsNullOrEmpty(rpcUser) && !string.IsNullOrEmpty(rpcPassword))
                {
                    var authString = Convert.ToBase64String(Encoding.UTF8.GetBytes($"{rpcUser}:{rpcPassword}"));
                    _httpClient.DefaultRequestHeaders.Authorization = 
                        new System.Net.Http.Headers.AuthenticationHeaderValue("Basic", authString);
                }

                var response = await _httpClient.PostAsync(nodeUrl, content);

                if (response.IsSuccessStatusCode)
                {
                    var responseContent = await response.Content.ReadAsStringAsync();
                    var result = JsonConvert.DeserializeObject<dynamic>(responseContent);

                    var blockHeight = result?.result?.blocks?.ToString() ?? "0";
                    var verificationProgress = result?.result?.verificationprogress?.ToString() ?? "0";
                    var initialBlockDownload = result?.result?.initialblockdownload?.ToString() ?? "true";

                    var progressParsed = double.TryParse(verificationProgress, out double progress);
                    var downloadParsed = bool.TryParse(initialBlockDownload, out bool isDownloading);
                    var isSynced = progressParsed && progress >= 0.999 && downloadParsed && !isDownloading;

                    var status = isSynced ? "synced" : "syncing";

                    await _auditTrail.LogAsync("BitcoinNodeStatusCheck", new
                    {
                        status,
                        blockHeight,
                        verificationProgress,
                        initialBlockDownload,
                        nodeUrl,
                        timestamp = DateTime.UtcNow
                    });

                    return Ok(new
                    {
                        status = status,
                        blockHeight = int.TryParse(blockHeight, out int height) ? height : 0
                    });
                }
                else
                {
                    var errorContent = await response.Content.ReadAsStringAsync();
                    
                    await _auditTrail.LogAsync("BitcoinNodeStatusError", new
                    {
                        statusCode = response.StatusCode,
                        error = errorContent,
                        nodeUrl,
                        timestamp = DateTime.UtcNow
                    });

                    return Ok(new
                    {
                        status = "offline",
                        blockHeight = 0
                    });
                }
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("BitcoinNodeStatusException", new
                {
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });

                return Ok(new
                {
                    status = "error",
                    blockHeight = 0
                });
            }
        }

        [HttpPost("send")]
        [Authorize]
        public async Task<IActionResult> SendBitcoin([FromBody] BitcoinSendRequest request)
        {
            try
            {
                if (string.IsNullOrEmpty(request.ToAddress) || request.AmountBTC <= 0)
                {
                    return BadRequest(new { error = "Invalid request parameters" });
                }

                var nodeStatus = await GetNodeStatusInternal();
                
                if (nodeStatus.Status == "synced")
                {
                    var validatorResult = await _bitcoinValidator.CreateBitcoinTransactionAsync(
                        request.ToAddress, 
                        request.AmountBTC, 
                        "BTC");

                    if (validatorResult.Success)
                    {
                        await _auditTrail.LogAsync("BitcoinSendSuccess", new
                        {
                            toAddress = request.ToAddress,
                            amountBTC = request.AmountBTC,
                            txId = validatorResult.TransactionHash,
                            mode = "full_node",
                            priority = request.Priority,
                            timestamp = DateTime.UtcNow
                        });

                        return Ok(new
                        {
                            txid = validatorResult.TransactionHash,
                            status = "broadcasted",
                            mode = "full_node"
                        });
                    }
                }

                await _auditTrail.LogAsync("BitcoinNodeUnavailableFallback", new
                {
                    nodeStatus = nodeStatus.Status,
                    toAddress = request.ToAddress,
                    amountBTC = request.AmountBTC,
                    priority = request.Priority,
                    timestamp = DateTime.UtcNow
                });

                var valrResult = await _blockchainService.CreateVALRBitcoinTransferAsync("BTC", request.AmountBTC, request.ToAddress);
                if (valrResult.Success)
                {
                    await _auditTrail.LogAsync("BitcoinSendSuccess", new
                    {
                        toAddress = request.ToAddress,
                        amountBTC = request.AmountBTC,
                        txId = valrResult.TransactionId,
                        mode = "valr_api",
                        priority = request.Priority,
                        timestamp = DateTime.UtcNow
                    });

                    return Ok(new
                    {
                        txid = valrResult.TransactionId,
                        status = "broadcasted",
                        mode = "valr_api"
                    });
                }

                await _auditTrail.LogAsync("BitcoinVALRFailed", new
                {
                    valrError = valrResult.Error,
                    attemptingBinanceFallback = true,
                    toAddress = request.ToAddress,
                    amountBTC = request.AmountBTC
                });

                var binanceResult = await _blockchainService.CreateBinanceBitcoinTransferAsync("BTC", request.AmountBTC, request.ToAddress);
                if (binanceResult.Success)
                {
                    await _auditTrail.LogAsync("BitcoinSendSuccess", new
                    {
                        toAddress = request.ToAddress,
                        amountBTC = request.AmountBTC,
                        txId = binanceResult.TransactionId,
                        mode = "binance_api",
                        priority = request.Priority,
                        timestamp = DateTime.UtcNow
                    });

                    return Ok(new
                    {
                        txid = binanceResult.TransactionId,
                        status = "broadcasted",
                        mode = "binance_api"
                    });
                }

                await _auditTrail.LogAsync("BitcoinBinanceFailed", new
                {
                    binanceError = binanceResult.Error,
                    attemptingOKXFallback = true,
                    toAddress = request.ToAddress,
                    amountBTC = request.AmountBTC
                });

                var okxResult = await _blockchainService.CreateOKXBitcoinTransferAsync("BTC", request.AmountBTC, request.ToAddress);
                if (okxResult.Success)
                {
                    await _auditTrail.LogAsync("BitcoinSendSuccess", new
                    {
                        toAddress = request.ToAddress,
                        amountBTC = request.AmountBTC,
                        txId = okxResult.TransactionId,
                        mode = "okx_api",
                        priority = request.Priority,
                        timestamp = DateTime.UtcNow
                    });

                    return Ok(new
                    {
                        txid = okxResult.TransactionId,
                        status = "broadcasted",
                        mode = "okx_api"
                    });
                }

                await _auditTrail.LogAsync("BitcoinOKXFailed", new
                {
                    okxError = okxResult.Error,
                    attemptingOVEXFallback = true,
                    toAddress = request.ToAddress,
                    amountBTC = request.AmountBTC
                });

                var ovexResult = await _blockchainService.CreateOvexBitcoinTransferAsync("BTC", request.AmountBTC, request.ToAddress);
                if (ovexResult.Success)
                {
                    await _auditTrail.LogAsync("BitcoinSendSuccess", new
                    {
                        toAddress = request.ToAddress,
                        amountBTC = request.AmountBTC,
                        txId = ovexResult.TransactionId,
                        mode = "ovex_api",
                        priority = request.Priority,
                        timestamp = DateTime.UtcNow,
                        fallbackProvider = true
                    });

                    return Ok(new
                    {
                        txid = ovexResult.TransactionId,
                        status = "broadcasted",
                        mode = "ovex_api"
                    });
                }

                await _auditTrail.LogAsync("BitcoinAllProvidersFailed", new
                {
                    valrError = valrResult.Error,
                    binanceError = binanceResult.Error,
                    okxError = okxResult.Error,
                    ovexError = ovexResult.Error,
                    toAddress = request.ToAddress,
                    amountBTC = request.AmountBTC,
                    timestamp = DateTime.UtcNow
                });

                return StatusCode(503, new
                {
                    error = $"All Bitcoin providers failed. Node: {nodeStatus.Status}, VALR: {valrResult.Error}, Binance: {binanceResult.Error}, OKX: {okxResult.Error}, OVEX: {ovexResult.Error}",
                    status = "failed"
                });
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("BitcoinSendError", new
                {
                    error = ex.Message,
                    toAddress = request.ToAddress,
                    amountBTC = request.AmountBTC,
                    timestamp = DateTime.UtcNow
                });

                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpGet("transaction/{txId}/status")]
        [AllowAnonymous]
        public async Task<IActionResult> GetTransactionStatus(string txId, [FromQuery] string network = "bitcoin")
        {
            try
            {
                if (string.IsNullOrEmpty(txId))
                {
                    return BadRequest(new { error = "Transaction ID is required" });
                }

                if (network == "bitcoin" || network == "full_node")
                {
                    return Ok(new
                    {
                        txid = txId,
                        status = "pending",
                        confirmations = 0,
                        network = "bitcoin"
                    });
                }

                var statusResult = await _blockchainService.GetTransactionStatusAsync(txId, network);
                
                return Ok(new
                {
                    txid = txId,
                    status = statusResult.Status,
                    network = statusResult.Network,
                    success = statusResult.Success
                });
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("BitcoinTransactionStatusError", new
                {
                    error = ex.Message,
                    txId,
                    network,
                    timestamp = DateTime.UtcNow
                });

                return StatusCode(500, new { error = ex.Message });
            }
        }

        private async Task<(string Status, int BlockHeight)> GetNodeStatusInternal()
        {
            try
            {
                var isRunning = await _bitcoinValidator.IsValidatorRunningAsync();
                if (isRunning)
                {
                    return ("synced", 800000);
                }
                return ("offline", 0);
            }
            catch
            {
                return ("error", 0);
            }
        }
    }

    public class BitcoinSendRequest
    {
        public string FromAccount { get; set; } = string.Empty;
        public string ToAddress { get; set; } = string.Empty;
        public double AmountBTC { get; set; }
        public string Priority { get; set; } = "standard";
    }
}
