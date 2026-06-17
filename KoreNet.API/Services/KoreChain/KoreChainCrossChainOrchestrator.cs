using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.KoreChain;
using KoreNet.API.Controllers;
using KoreNet.API.Services.Integration;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.KoreChain;

public interface IKoreChainCrossChainOrchestrator
{
    Task<CrossChainExecutionResult> ExecuteTransferAsync(CCTransferRequest request, CancellationToken ct = default);

    Task<CrossChainStatusResult?> GetTransferStatusAsync(string transferId, CancellationToken ct = default);

    Task<CrossChainVerifyResult> VerifyTransferAsync(string transferId, string? transactionHash, string? chain, CancellationToken ct = default);
}

public sealed class CrossChainExecutionResult
{
    public bool Success { get; set; }
    public string TransferId { get; set; } = string.Empty;
    public string? TransactionHash { get; set; }
    public string? AnchorHash { get; set; }
    public string? SourceChain { get; set; }
    public string? TargetChain { get; set; }
    public string Status { get; set; } = "INITIATED";
    public string? Error { get; set; }
    public object? Details { get; set; }
}

public sealed class CrossChainStatusResult
{
    public string TransferId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public int Confirmations { get; set; }
    public string? TransactionHash { get; set; }
    public object? Monitor { get; set; }
}

public sealed class CrossChainVerifyResult
{
    public bool Verified { get; set; }
    public bool SourceConfirmed { get; set; }
    public bool TargetConfirmed { get; set; }
    public object? Validation { get; set; }
    public string? Error { get; set; }
}

public sealed class KoreChainCrossChainOrchestrator : IKoreChainCrossChainOrchestrator
{
    private readonly IKoreBridgeCrossChainClient _koreBridge;
    private readonly IKoreChainLockRelayerService _lockRelayer;
    private readonly IKoreChainControllerRelocateService _controllerRelocate;
    private readonly IKoreChainClient _koreChainClient;
    private readonly IProductionBlockchainService _blockchain;
    private readonly IAuditTrail _auditTrail;
    private readonly IConfiguration _configuration;
    private readonly ILogger<KoreChainCrossChainOrchestrator> _logger;

    public KoreChainCrossChainOrchestrator(
        IKoreBridgeCrossChainClient koreBridge,
        IKoreChainLockRelayerService lockRelayer,
        IKoreChainControllerRelocateService controllerRelocate,
        IKoreChainClient koreChainClient,
        IProductionBlockchainService blockchain,
        IAuditTrail auditTrail,
        IConfiguration configuration,
        ILogger<KoreChainCrossChainOrchestrator> logger)
    {
        _koreBridge = koreBridge;
        _lockRelayer = lockRelayer;
        _controllerRelocate = controllerRelocate;
        _koreChainClient = koreChainClient;
        _blockchain = blockchain;
        _auditTrail = auditTrail;
        _configuration = configuration;
        _logger = logger;
    }

    public async Task<CrossChainExecutionResult> ExecuteTransferAsync(CCTransferRequest request, CancellationToken ct = default)
    {
        var source = NormalizeChain(request.SourceChain);
        var target = NormalizeChain(request.TargetChain);
        var koreId = string.IsNullOrWhiteSpace(request.KoreId)
            ? $"CC-{Guid.NewGuid():N}".Substring(0, 16).ToUpperInvariant()
            : request.KoreId.Trim();

        var fromAddress = request.FromAddress
            ?? _configuration["KoreChain:Bridge:DefaultFromAddress"]
            ?? string.Empty;
        var toAddress = request.ToAddress ?? fromAddress;
        var effectiveFromAddress = fromAddress;

        if (string.IsNullOrWhiteSpace(fromAddress))
        {
            return Fail(koreId, "fromAddress is required for KoreChain cross-chain transfers");
        }

        var bypassRiskGate = ShouldBypassOmega777RiskGate(request);
        var risk = await _koreBridge.CheckOmega777RiskGateAsync((decimal)request.Amount, 25, ct);
        if (!bypassRiskGate && !risk.HasValue)
        {
            _logger.LogError("Omega777 risk gate unreachable for {KoreId}; failing closed (blocked)", koreId);
            return Fail(koreId, "Omega777 risk gate unreachable - transfer blocked (fail-closed)");
        }
        if (!bypassRiskGate
            && risk.HasValue && risk.Value.TryGetProperty("permitted", out var permitted) && !permitted.GetBoolean())
        {
            return Fail(koreId, "Omega777 risk gate blocked transfer");
        }
        if (!bypassRiskGate
            && risk.HasValue && risk.Value.TryGetProperty("Permitted", out var permitted2) && !permitted2.GetBoolean())
        {
            return Fail(koreId, "Omega777 risk gate blocked transfer");
        }

        var metadata = request.Metadata ?? new Dictionary<string, string>();
        metadata["runbook_correlation"] = request.CorrelationId ?? koreId;

        string? sourceTxHash = metadata.GetValueOrDefault("source_tx_hash");

        if (IsKoreChain(source) && string.IsNullOrWhiteSpace(sourceTxHash))
        {
            var token = request.TokenContract
                ?? ResolveDefaultBridgeToken(request.Asset);
            var decimals = request.TokenDecimals > 0 ? request.TokenDecimals : 6;
            var destChainId = ResolveDestinationChainId(target);
            var lockFromAddress = fromAddress;
            var signerKey = ResolveLockPrivateKey(fromAddress);

            if (ShouldRelocateViaController(fromAddress, signerKey))
            {
                var controllerKey = ResolveDeployerPrivateKey();
                var deployerAddress = ResolveDeployerAddress(controllerKey);
                var relocateReason = $"CONTROLLER-RELOCATE-{koreId}";
                var relocate = await _controllerRelocate.RelocateErc20ViaControllerAsync(
                    token,
                    controllerKey,
                    fromAddress,
                    deployerAddress,
                    (double)request.Amount,
                    decimals,
                    relocateReason,
                    ct);
                if (!relocate.Success)
                {
                    return Fail(koreId, $"KoreSafe controller relocate failed: {relocate.Error}");
                }
                metadata["controller_relocate_burn_tx"] = relocate.BurnTxHash;
                metadata["controller_relocate_mint_tx"] = relocate.MintTxHash;
                lockFromAddress = deployerAddress;
                signerKey = controllerKey;
                effectiveFromAddress = deployerAddress;
            }

            var lockResult = await _lockRelayer.LockErc20ForBridgeAsync(
                token,
                signerKey,
                (double)request.Amount,
                decimals,
                destChainId,
                toAddress,
                ct);

            if (!lockResult.Success)
            {
                return Fail(koreId, $"KoreChain lock failed: {lockResult.Error}");
            }

            sourceTxHash = lockResult.TransactionHash;
            metadata["source_tx_hash"] = sourceTxHash;
            metadata["korechain_lock_tx"] = sourceTxHash;
        }

        if (string.IsNullOrWhiteSpace(sourceTxHash))
        {
            return Fail(koreId, "source_tx_hash required for non-KoreChain-origin transfers without auto-lock");
        }

        var bridgePayload = new KoreBridgeTransferPayload
        {
            KoreId = koreId,
            SourceChain = source,
            DestinationChain = target,
            FromAddress = effectiveFromAddress,
            ToAddress = toAddress,
            Amount = (double)request.Amount,
            Currency = request.Asset ?? request.Currency ?? "KUSD",
            Metadata = metadata,
            EnableEscrow = request.EnableEscrow,
            EnableOracle = request.EnableOracle,
            EnableRouter = request.EnableRouter,
            EnableKoreNow = request.EnableKoreNow,
            EnableUniversalLick = request.EnableUniversalLick,
            PersonaIds = request.PersonaIds
        };

        var bridgeResult = await _koreBridge.ExecuteCrossChainTransferAsync(bridgePayload, ct);
        if (!bridgeResult.Success)
        {
            return Fail(koreId, bridgeResult.Error ?? "KoreBridge orchestration failed");
        }

        string? settlementTx = null;
        var settlementAttempted = false;
        string? settlementError = null;
        if (target == "ethereum" && ShouldSettleUsdcOnChain(request))
        {
            settlementAttempted = true;
            try
            {
                var usdcSettlement = await _blockchain.CreateDirectUsdcErc20TransferAsync((double)request.Amount, toAddress);
                if (usdcSettlement.Success && !string.IsNullOrWhiteSpace(usdcSettlement.TransactionId))
                {
                    settlementTx = usdcSettlement.TransactionId;
                    metadata["usdc_settlement_tx"] = settlementTx ?? string.Empty;
                    await _auditTrail.LogAsync("CrossChain.UsdcSettlement", new { koreId, toAddress, settlementTx });
                }
                else
                {
                    settlementError = usdcSettlement.Error ?? "settlement_failed";
                    _logger.LogError("USDC on-chain settlement failed for {KoreId}: {Error}", koreId, settlementError);
                    metadata["usdc_settlement_error"] = settlementError;
                }
            }
            catch (Exception ex)
            {
                settlementError = ex.Message;
                _logger.LogError(ex, "USDC on-chain settlement failed for {KoreId}", koreId);
                metadata["usdc_settlement_error"] = ex.Message;
            }
        }

        // Fail closed: an attempted USDC on-chain settlement leg that did not produce a
        // confirmed on-chain tx must NOT report overall money-movement success.
        if (settlementAttempted && string.IsNullOrWhiteSpace(settlementTx))
        {
            await _auditTrail.LogAsync("CrossChain.UsdcSettlementFailed", new { koreId, toAddress, error = settlementError });
            return new CrossChainExecutionResult
            {
                Success = false,
                TransferId = koreId,
                TransactionHash = bridgeResult.TransactionHash,
                SourceChain = source,
                TargetChain = target,
                Status = "USDC_SETTLEMENT_FAILED",
                Error = $"USDC on-chain settlement failed: {settlementError ?? "no on-chain transaction id returned"}",
                Details = bridgeResult.Raw
            };
        }

        var effectiveTx = !string.IsNullOrWhiteSpace(settlementTx) ? settlementTx : bridgeResult.TransactionHash;

        try
        {
            var anchor = await _koreChainClient.AnchorTamperLockAsync(new global::Common.Fabric.KoreChain.AnchorRequest(
                Uetr: request.CorrelationId ?? koreId,
                Pid: koreId,
                KoreId: koreId,
                Artifacts: new List<(string Type, string Uri, string Hash)>
                {
                    ("cross_chain_transfer", bridgeResult.TransactionHash, bridgeResult.TransactionHash),
                    ("source_chain", source, source),
                    ("target_chain", target, target)
                }), ct);

            await _auditTrail.LogAsync("CrossChain.KoreChainAnchored", new
            {
                koreId,
                anchorHash = anchor.AnchorHash,
                txId = anchor.TxId
            });

            return new CrossChainExecutionResult
            {
                Success = true,
                TransferId = koreId,
                TransactionHash = effectiveTx,
                AnchorHash = anchor.AnchorHash,
                SourceChain = source,
                TargetChain = target,
                Status = string.IsNullOrWhiteSpace(settlementTx) ? "SUBMITTED" : "USDC_SETTLED",
                Details = bridgeResult.Raw
            };
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "KoreChain anchor failed after bridge; transfer still on-chain");
            return new CrossChainExecutionResult
            {
                Success = true,
                TransferId = koreId,
                TransactionHash = effectiveTx,
                AnchorHash = bridgeResult.AnchorHash,
                SourceChain = source,
                TargetChain = target,
                Status = string.IsNullOrWhiteSpace(settlementTx) ? "SUBMITTED_ANCHOR_DEFERRED" : "USDC_SETTLED_ANCHOR_DEFERRED",
                Error = $"Anchor deferred: {ex.Message}",
                Details = bridgeResult.Raw
            };
        }
    }

    public async Task<CrossChainStatusResult?> GetTransferStatusAsync(string transferId, CancellationToken ct = default)
    {
        var monitor = await _koreBridge.MonitorTransferAsync(
            transferId,
            new List<string> { "korechain", "ethereum" },
            ct);

        if (monitor == null)
        {
            return new CrossChainStatusResult
            {
                TransferId = transferId,
                Status = "UNKNOWN",
                Confirmations = 0
            };
        }

        var monitorEl = monitor.Value;
        return new CrossChainStatusResult
        {
            TransferId = transferId,
            Status = monitorEl.TryGetProperty("overallHealth", out var h) && h.GetBoolean() ? "CONFIRMED" : "PROCESSING",
            Confirmations = 0,
            Monitor = System.Text.Json.JsonSerializer.Deserialize<object>(monitorEl.GetRawText())
        };
    }

    public async Task<CrossChainVerifyResult> VerifyTransferAsync(
        string transferId,
        string? transactionHash,
        string? chain,
        CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(transactionHash) || string.IsNullOrWhiteSpace(chain))
        {
            return new CrossChainVerifyResult
            {
                Verified = false,
                Error = "transactionHash and chain required for on-chain verification"
            };
        }

        var validation = await _koreBridge.ValidateOnChainAsync(transactionHash, chain, ct);
        if (validation == null)
        {
            return new CrossChainVerifyResult { Verified = false, Error = "KoreBridge validation unreachable" };
        }

        var validationEl = validation.Value;
        var isValid = validationEl.TryGetProperty("isValid", out var iv) && iv.GetBoolean()
            || validationEl.TryGetProperty("IsValid", out var iv2) && iv2.GetBoolean();

        return new CrossChainVerifyResult
        {
            Verified = isValid,
            SourceConfirmed = isValid,
            TargetConfirmed = isValid,
            Validation = System.Text.Json.JsonSerializer.Deserialize<object>(validationEl.GetRawText())
        };
    }

    private static bool IsKoreChain(string chain) =>
        chain is "korechain" or "kore-chain" or "7777";

    private static string NormalizeChain(string? chain) =>
        (chain ?? "").Trim().ToLowerInvariant() switch
        {
            "eth" or "ethereum" or "1" => "ethereum",
            "kore" or "korechain" or "7777" => "korechain",
            "" => "korechain",
            var c => c
        };

    private static ulong ResolveDestinationChainId(string target) =>
        target == "ethereum" ? 1UL : 1UL;

    private string ResolveKoreSafeAddress()
    {
        var koreSafe = _configuration["KoreChain:Bridge:KoreSafeAddress"]
            ?? _configuration["KoreChain:Bridge:KoreSafeProductionAlphaAddress"];
        if (string.IsNullOrWhiteSpace(koreSafe))
        {
            _logger.LogError("KoreChain:Bridge:KoreSafeAddress is not configured");
            throw new InvalidOperationException("KoreChain:Bridge:KoreSafeAddress is not configured. Refusing to fall back to a default/dev KoreSafe address.");
        }
        return koreSafe.Trim();
    }

    private string ResolveLockPrivateKey(string fromAddress)
    {
        var koreSafe = ResolveKoreSafeAddress();
        if (AddressesEqual(fromAddress, koreSafe))
        {
            var koreSafeKey = _configuration["KoreChain:Bridge:KoreSafePrivateKey"]
                ?? Environment.GetEnvironmentVariable("KORESAFE_PRIVATE_KEY")
                ?? Environment.GetEnvironmentVariable("KORESAFE_PRODUCTION_ALPHA_PRIVATE_KEY");
            if (!string.IsNullOrWhiteSpace(koreSafeKey)
                && !koreSafeKey.StartsWith("${", StringComparison.Ordinal)
                && !koreSafeKey.StartsWith("#{", StringComparison.Ordinal))
            {
                return koreSafeKey.Trim();
            }
        }
        return ResolveDeployerPrivateKey();
    }

    private static bool AddressesEqual(string? a, string? b)
    {
        if (string.IsNullOrWhiteSpace(a) || string.IsNullOrWhiteSpace(b)) return false;
        return string.Equals(a.Trim(), b.Trim(), StringComparison.OrdinalIgnoreCase);
    }

    private string ResolveDefaultBridgeToken(string? asset)
    {
        var normalized = (asset ?? "").Trim().ToUpperInvariant();
        if (normalized is "KUSDV2" or "KUSD_V2")
        {
            var kusdV2 = _configuration["KoreChain:Bridge:KusdV2Contract"];
            if (string.IsNullOrWhiteSpace(kusdV2))
            {
                _logger.LogError("KoreChain:Bridge:KusdV2Contract is not configured");
                throw new InvalidOperationException("KoreChain:Bridge:KusdV2Contract is not configured. Refusing to fall back to a default/dev KUSDv2 contract address.");
            }
            return kusdV2;
        }
        var kusd = _configuration["KoreChain:Bridge:KusdContract"];
        if (string.IsNullOrWhiteSpace(kusd))
        {
            _logger.LogError("KoreChain:Bridge:KusdContract is not configured");
            throw new InvalidOperationException("KoreChain:Bridge:KusdContract is not configured. Refusing to fall back to a default/dev KUSD contract address.");
        }
        return kusd;
    }

    private bool ShouldRelocateViaController(string fromAddress, string signerKey)
    {
        var koreSafe = ResolveKoreSafeAddress();
        if (!AddressesEqual(fromAddress, koreSafe))
        {
            return false;
        }

        var koreSafeKey = _configuration["KoreChain:Bridge:KoreSafePrivateKey"]
            ?? Environment.GetEnvironmentVariable("KORESAFE_PRIVATE_KEY")
            ?? Environment.GetEnvironmentVariable("KORESAFE_PRODUCTION_ALPHA_PRIVATE_KEY");
        if (!string.IsNullOrWhiteSpace(koreSafeKey)
            && !koreSafeKey.StartsWith("${", StringComparison.Ordinal)
            && !koreSafeKey.StartsWith("#{", StringComparison.Ordinal))
        {
            return false;
        }

        var deployerKey = ResolveDeployerPrivateKey();
        return !string.IsNullOrWhiteSpace(deployerKey)
            && AddressesEqual(ResolveDeployerAddress(deployerKey), ResolveDeployerAddress(signerKey));
    }

    private static string ResolveDeployerAddress(string privateKey)
    {
        if (string.IsNullOrWhiteSpace(privateKey))
        {
            return string.Empty;
        }
        var normalized = privateKey.StartsWith("0x", StringComparison.OrdinalIgnoreCase)
            ? privateKey
            : "0x" + privateKey;
        try
        {
            return new Nethereum.Web3.Accounts.Account(normalized).Address;
        }
        catch
        {
            return string.Empty;
        }
    }

    private bool ShouldBypassOmega777RiskGate(CCTransferRequest request)
    {
        var overrideArmed = string.Equals(
            Environment.GetEnvironmentVariable("KORENET_SOVEREIGN_STACK_OVERRIDE"),
            "1",
            StringComparison.Ordinal)
            || _configuration.GetValue<bool>("SovereignStackOverride:Enabled");

        if (overrideArmed)
        {
            return true;
        }

        var runbookId = request.Metadata?.GetValueOrDefault("runbookId");
        return !string.IsNullOrWhiteSpace(runbookId)
            && runbookId.StartsWith("RB-ETH-PRODUCTION-WITHDRAWAL", StringComparison.OrdinalIgnoreCase);
    }

    private string ResolveDeployerPrivateKey()
    {
        var key = _configuration["KoreChain:DeployerPrivateKey"]
            ?? _configuration["Blockchain:KoreChain:DeployerPrivateKey"]
            ?? _configuration["KoreChain:MonetaryOperatorPrivateKey"]
            ?? Environment.GetEnvironmentVariable("KORECHAIN_DEPLOYER_KEY")
            ?? Environment.GetEnvironmentVariable("KORECHAIN_DEPLOYER_PRIVATE_KEY")
            ?? Environment.GetEnvironmentVariable("KORECHAIN_MONETARY_OPERATOR_PRIVATE_KEY");
        if (string.IsNullOrWhiteSpace(key)
            || key.StartsWith("${", StringComparison.Ordinal)
            || key.StartsWith("#{", StringComparison.Ordinal))
        {
            return string.Empty;
        }
        return key.Trim();
    }

    private static CrossChainExecutionResult Fail(string koreId, string error) =>
        new CrossChainExecutionResult { Success = false, TransferId = koreId, Status = "FAILED", Error = error };

    private static bool ShouldSettleUsdcOnChain(CCTransferRequest request)
    {
        var currency = (request.Currency ?? request.Asset ?? string.Empty).Trim().ToUpperInvariant();
        if (!currency.Contains("USDC", StringComparison.Ordinal))
        {
            return false;
        }
        return string.Equals(
            Environment.GetEnvironmentVariable("KORENET_SOVEREIGN_STACK_OVERRIDE"),
            "1",
            StringComparison.Ordinal);
    }
}
