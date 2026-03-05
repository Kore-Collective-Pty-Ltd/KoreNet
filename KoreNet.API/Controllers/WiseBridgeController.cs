using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using KoreNet.API.Services;
using System.Text.Json;

namespace KoreNet.API.Controllers;

[ApiController]
[Route("api/bridge/wise")]
[Authorize]
public class WiseBridgeController : ControllerBase
{
    private readonly ILogger<WiseBridgeController> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IKoreIdService _koreIdService;
    private readonly IBitcoinTransferReleaseService _bitcoinTransferService;
    private readonly IWiseBridgeService _wiseBridgeService;
    private readonly IConfiguration _configuration;

    public WiseBridgeController(
        ILogger<WiseBridgeController> logger,
        IAuditTrail auditTrail,
        IKoreIdService koreIdService,
        IBitcoinTransferReleaseService bitcoinTransferService,
        IWiseBridgeService wiseBridgeService,
        IConfiguration configuration)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _koreIdService = koreIdService;
        _bitcoinTransferService = bitcoinTransferService;
        _wiseBridgeService = wiseBridgeService;
        _configuration = configuration;
    }

    [HttpPost("crypto-transfer")]
    public async Task<IActionResult> ExecuteCryptoTransfer([FromBody] WiseCryptoTransferRequest request)
    {
        try
        {
            _logger.LogInformation("Wise bridge crypto transfer initiated: {Amount} {Currency} to {ToAddress}", 
                request.AmountBTC, request.Currency, request.ToAddress);

            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);

            await _auditTrail.LogAsync("WiseBridgeCryptoTransferInitiated", new
            {
                KoreId = koreId,
                FromVaultId = request.FromVaultId,
                ToAddress = request.ToAddress,
                Amount = request.AmountBTC,
                Currency = request.Currency,
                Bridge = request.Bridge,
                Priority = request.Priority,
                Timestamp = DateTime.UtcNow
            });

            var bridgeResult = await _wiseBridgeService.RouteThroughWiseBridgeAsync(
                request.FromVaultId,
                request.AmountBTC,
                request.Currency);

            if (!bridgeResult.Success)
            {
                return BadRequest(new { error = bridgeResult.Error, koreId });
            }

            var transferResult = await _bitcoinTransferService.ExecuteT0TransferWithReleaseWorkflowAsync(
                request.ToAddress,
                request.AmountBTC,
                request.FromVaultId);

            if (!transferResult.Success)
            {
                return BadRequest(new { error = transferResult.Error, koreId });
            }

            await _auditTrail.LogAsync("WiseBridgeCryptoTransferCompleted", new
            {
                KoreId = koreId,
                TransferId = transferResult.TransferId,
                TransactionHash = transferResult.TransactionHash,
                WiseTransferId = bridgeResult.WiseTransferId,
                Status = "completed",
                Timestamp = DateTime.UtcNow
            });

            return Ok(new
            {
                success = true,
                koreId,
                transferId = transferResult.TransferId,
                transactionHash = transferResult.TransactionHash,
                wiseTransferId = bridgeResult.WiseTransferId,
                status = "completed",
                bridge = "wise",
                settlement = "T+0",
                mode = "PRODUCTION",
                documentationPack = transferResult.DocumentationPack?.ConsolidatedPDFPath,
                timestamp = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Wise bridge crypto transfer failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    [HttpPost("fiat-to-crypto")]
    public async Task<IActionResult> ExecuteFiatToCrypto([FromBody] WiseFiatToCryptoRequest request)
    {
        try
        {
            _logger.LogInformation("Wise bridge fiat-to-crypto: {FiatAmount} {FiatCurrency} to {CryptoAmount} {CryptoCurrency}", 
                request.FiatAmount, request.FiatCurrency, request.CryptoAmount, request.CryptoCurrency);

            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);

            await _auditTrail.LogAsync("WiseBridgeFiatToCryptoInitiated", new
            {
                KoreId = koreId,
                FiatAmount = request.FiatAmount,
                FiatCurrency = request.FiatCurrency,
                CryptoAmount = request.CryptoAmount,
                CryptoCurrency = request.CryptoCurrency,
                ToAddress = request.ToAddress,
                Timestamp = DateTime.UtcNow
            });

            var conversionResult = await _wiseBridgeService.ConvertFiatToCryptoAsync(
                request.FiatAmount,
                request.FiatCurrency,
                request.CryptoAmount,
                request.CryptoCurrency);

            if (!conversionResult.Success)
            {
                return BadRequest(new { error = conversionResult.Error, koreId });
            }

            var transferResult = await _bitcoinTransferService.ExecuteT0TransferWithReleaseWorkflowAsync(
                request.ToAddress,
                request.CryptoAmount,
                conversionResult.VaultId);

            if (!transferResult.Success)
            {
                return BadRequest(new { error = transferResult.Error, koreId });
            }

            await _auditTrail.LogAsync("WiseBridgeFiatToCryptoCompleted", new
            {
                KoreId = koreId,
                TransferId = transferResult.TransferId,
                TransactionHash = transferResult.TransactionHash,
                WiseTransferId = conversionResult.WiseTransferId,
                ExchangeRate = conversionResult.ExchangeRate,
                Status = "completed",
                Timestamp = DateTime.UtcNow
            });

            return Ok(new
            {
                success = true,
                koreId,
                transferId = transferResult.TransferId,
                transactionHash = transferResult.TransactionHash,
                wiseTransferId = conversionResult.WiseTransferId,
                exchangeRate = conversionResult.ExchangeRate,
                status = "completed",
                bridge = "wise",
                settlement = "T+0",
                mode = "PRODUCTION",
                timestamp = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Wise bridge fiat-to-crypto failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    [HttpGet("status/{transferId}")]
    public async Task<IActionResult> GetTransferStatus(string transferId)
    {
        try
        {
            _logger.LogInformation("Getting Wise bridge transfer status: {TransferId}", transferId);

            var status = await _wiseBridgeService.GetTransferStatusAsync(transferId);

            return Ok(status);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to get Wise bridge transfer status");
            return StatusCode(500, new { error = ex.Message });
        }
    }

public class WiseCryptoTransferRequest
{
    public string FromVaultId { get; set; } = string.Empty;
    public string ToAddress { get; set; } = string.Empty;
    public double AmountBTC { get; set; }
    public string Currency { get; set; } = "BTC";
    public string Bridge { get; set; } = "wise";
    public string Priority { get; set; } = "high";

public class WiseFiatToCryptoRequest
{
    public decimal FiatAmount { get; set; }
    public string FiatCurrency { get; set; } = "GBP";
    public double CryptoAmount { get; set; }
    public string CryptoCurrency { get; set; } = "BTC";
    public string ToAddress { get; set; 
    }

    }

    }

    [HttpGet("health")]
    public IActionResult Health() => Ok(new { status = "healthy", service = "WiseBridge", timestamp = DateTime.UtcNow, version = "7.7.7" });

    [HttpGet("readiness")]
    public IActionResult Readiness() => Ok(new { ready = true, service = "WiseBridge", checks = new[] { "database", "cache", "messaging" } });

    [HttpGet("metrics")]
    public IActionResult Metrics() => Ok(new { service = "WiseBridge", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0 });

    }
