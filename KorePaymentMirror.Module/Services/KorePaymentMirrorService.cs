using Common.Fabric.Audit;
using Common.Fabric.Logging;
using KorePaymentMirror.Module.Config;
using KorePaymentMirror.Module.Models;
using Microsoft.Extensions.Options;

namespace KorePaymentMirror.Module.Services;

/// <summary>
/// Orchestrates the mint / settle / redeem / burn-sell / close lifecycle across the
/// on-chain KorePaymentMirror contract, KMA resolver, CryptoHost venue router, BENJIIP
/// proceeds sweeper, FlashLoan bridge, Citibank Infinity credit-line backstop, and
/// MasterWallet receipt NFT. LICK-signed throughout; fail-closed on any invariant
/// violation or dependency failure.
/// </summary>
public class KorePaymentMirrorService : IKorePaymentMirrorService
{
    private readonly ILogger<KorePaymentMirrorService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IKmaResolverClient _kma;
    private readonly IKorePaymentMirrorChainClient _chain;
    private readonly ICryptoHostVenueRouter _venue;
    private readonly IBenjiipProceedsSweeper _benjiip;
    private readonly IFlashLoanClient _flashLoan;
    private readonly IFlashMintClient _flashMint;
    private readonly ICitibankInfinityCreditClient _infinity;
    private readonly IMasterWalletReceiptClient _receipt;
    private readonly ITrancheRepository _repo;
    private readonly KorePaymentMirrorOptions _options;

    public KorePaymentMirrorService(
        ILogger<KorePaymentMirrorService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        IKmaResolverClient kma,
        IKorePaymentMirrorChainClient chain,
        ICryptoHostVenueRouter venue,
        IBenjiipProceedsSweeper benjiip,
        IFlashLoanClient flashLoan,
        IFlashMintClient flashMint,
        ICitibankInfinityCreditClient infinity,
        IMasterWalletReceiptClient receipt,
        ITrancheRepository repo,
        IOptions<KorePaymentMirrorOptions> options)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _kma = kma;
        _chain = chain;
        _venue = venue;
        _benjiip = benjiip;
        _flashLoan = flashLoan;
        _flashMint = flashMint;
        _infinity = infinity;
        _receipt = receipt;
        _repo = repo;
        _options = options.Value;
    }

    public async Task<MirrorOperationResult> MintForPaymentAsync(MirrorMintRequest req, CancellationToken ct = default)
    {
        _logger.LogInformation("PaymentMirror.MintForPayment uetr={Uetr} amount={Amount} dest={Dest}",
            req.Uetr, req.Amount, req.DestinationBankAccount);

        var existing = await _repo.GetAsync(req.Uetr, ct);
        if (existing is not null)
        {
            return new MirrorOperationResult(false, req.Uetr, "mint", null,
                "tranche already exists for this UETR", DateTimeOffset.UtcNow);
        }

        KmaResolutionResult resolution;
        try
        {
            resolution = await _kma.ResolveMirrorRecipientAsync(req.CustomerKoreId, req.DestinationBankAccount, ct);
        }
        catch (KmaResolutionException ex)
        {
            // Fail-closed: aborting the mint is the only safe response. Minting to any
            // fallback address would risk permanent loss of funds (no controllable key).
            _logger.LogError(ex, "PaymentMirror.MintForPayment aborted: KMA resolution failed uetr={Uetr} koreId={KoreId}",
                req.Uetr, req.CustomerKoreId);
            await _auditTrail.LogAsync("KorePaymentMirror.MintAborted.KmaResolutionFailed", new
            {
                uetr = req.Uetr,
                customer = req.CustomerKoreId,
                destinationBankAccount = req.DestinationBankAccount,
                error = ex.Message
            });
            return new MirrorOperationResult(false, req.Uetr, "mint", null,
                $"KMA resolution failed: {ex.Message}", DateTimeOffset.UtcNow);
        }

        var assetAddr = ResolveAssetAddress(req.Asset);
        var txHashMint = await _chain.MintForPaymentAsync(
            req.Uetr, resolution.OnChainRecipient, assetAddr, req.Amount,
            req.RailRef, req.LickSignature,
            resolution.VaultPaired ? resolution.VaultPairedWallet! : string.Empty, ct);

        string? receiptTokenId = null;
        if (!string.IsNullOrEmpty(_options.MasterWalletReceiptAddress))
        {
            var metadata = System.Text.Json.JsonSerializer.Serialize(new
            {
                uetr = req.Uetr,
                amount = req.Amount,
                currency = req.Currency,
                railRef = req.RailRef,
                destinationBankAccount = req.DestinationBankAccount,
                mintedAt = DateTimeOffset.UtcNow,
                evidenceType = "korenet.payment-mirror.receipt.v1"
            });
            receiptTokenId = await _receipt.MintReceiptAsync(req.Uetr, resolution.OnChainRecipient, metadata, req.LickSignature, ct);
        }

        var tranche = new Tranche(
            req.Uetr,
            req.CustomerKoreId,
            assetAddr,
            resolution.OnChainRecipient,
            resolution.VaultPaired ? resolution.VaultPairedWallet! : string.Empty,
            req.Amount,
            req.Amount,
            0m,
            0m,
            DateTimeOffset.UtcNow,
            null,
            TrancheStatus.Active,
            req.RailRef,
            txHashMint,
            null, null, null,
            receiptTokenId);
        await _repo.UpsertAsync(tranche, ct);

        await _auditTrail.LogAsync("KorePaymentMirror.Minted", new
        {
            uetr = req.Uetr,
            customer = req.CustomerKoreId,
            recipient = resolution.OnChainRecipient,
            vaultPaired = resolution.VaultPaired,
            amount = req.Amount,
            railRef = req.RailRef,
            txHash = txHashMint,
            receiptNft = receiptTokenId
        });

        return new MirrorOperationResult(true, req.Uetr, "mint", txHashMint, null, DateTimeOffset.UtcNow);
    }

    public async Task<MirrorOperationResult> RecordSettlementAsync(MirrorSettleRequest req, CancellationToken ct = default)
    {
        var tranche = await _repo.GetAsync(req.Uetr, ct)
            ?? throw new InvalidOperationException($"tranche not found: {req.Uetr}");
        if (tranche.Status != TrancheStatus.Active)
        {
            return new MirrorOperationResult(false, req.Uetr, "settle", null,
                $"bad status: {tranche.Status}", DateTimeOffset.UtcNow);
        }

        var txHash = await _chain.RecordSettlementAsync(req.Uetr, req.SettledAt, req.LickSignature, ct);

        await _repo.UpsertAsync(tranche with
        {
            Status = TrancheStatus.Settled,
            SettledAt = req.SettledAt,
            TxHashSettle = txHash
        }, ct);

        await _auditTrail.LogAsync("KorePaymentMirror.Settled", new { uetr = req.Uetr, settledAt = req.SettledAt, txHash });
        return new MirrorOperationResult(true, req.Uetr, "settle", txHash, null, DateTimeOffset.UtcNow);
    }

    public async Task<MirrorOperationResult> RedeemForFiatAsync(MirrorRedeemRequest req, CancellationToken ct = default)
    {
        var tranche = await _repo.GetAsync(req.Uetr, ct)
            ?? throw new InvalidOperationException($"tranche not found: {req.Uetr}");
        if (tranche.Status != TrancheStatus.Active && tranche.Status != TrancheStatus.Settled)
        {
            return new MirrorOperationResult(false, req.Uetr, "redeem", null,
                $"bad status: {tranche.Status}", DateTimeOffset.UtcNow);
        }
        if (req.Amount <= 0 || req.Amount > tranche.Outstanding)
        {
            return new MirrorOperationResult(false, req.Uetr, "redeem", null,
                "amount outside outstanding bounds", DateTimeOffset.UtcNow);
        }

        string? bridgeId = null;
        if (tranche.Status == TrancheStatus.Active && _options.CitibankInfinityCreditLine.Enabled)
        {
            var headroom = await _infinity.GetAvailableHeadroomAsync(ct);
            if (headroom >= req.Amount)
            {
                var bridge = await _flashLoan.OpenBridgeAsync(req.Uetr, req.Amount, tranche.Asset,
                    _options.FlashLoan.DefaultTtlSeconds, req.LickSignature, ct);
                bridgeId = bridge.BridgeId;
                await _infinity.DrawAsync(req.Uetr, req.Amount, "tombstone-gap-bridge", req.LickSignature, ct);
            }
            else
            {
                _logger.LogWarning("PaymentMirror.RedeemForFiat infinity headroom insufficient uetr={Uetr} need={Need} have={Have}",
                    req.Uetr, req.Amount, headroom);
            }
        }

        var txHash = await _chain.RedeemForFiatAsync(req.Uetr, req.Amount, req.LickSignature, ct);

        var newOutstanding = tranche.Outstanding - req.Amount;
        var newStatus = newOutstanding == 0m ? TrancheStatus.Redeemed : tranche.Status;
        await _repo.UpsertAsync(tranche with
        {
            Outstanding = newOutstanding,
            FiatRedeemed = tranche.FiatRedeemed + req.Amount,
            TxHashRedeem = txHash,
            Status = newStatus
        }, ct);

        if (bridgeId is not null)
        {
            // Intentional fire-and-forget with CancellationToken.None so an HTTP
            // client disconnect (which cancels `ct`) does not leave the bridge
            // open waiting for TTL; failures are captured via ContinueWith rather
            // than silently swallowed.
            _ = _flashLoan.CloseBridgeAsync(bridgeId, CancellationToken.None)
                .ContinueWith(tsk =>
                {
                    if (tsk.IsFaulted && tsk.Exception is not null)
                    {
                        _logger.LogError(tsk.Exception.Flatten(),
                            "PaymentMirror.RedeemForFiat flashLoan.CloseBridgeAsync failed uetr={Uetr} bridgeId={BridgeId}",
                            req.Uetr, bridgeId);
                    }
                }, TaskScheduler.Default);
        }

        await _auditTrail.LogAsync("KorePaymentMirror.Redeemed", new
        {
            uetr = req.Uetr,
            amount = req.Amount,
            destinationBankAccount = req.DestinationBankAccount,
            bridgeId,
            txHash
        });

        return new MirrorOperationResult(true, req.Uetr, "redeem", txHash, null, DateTimeOffset.UtcNow);
    }

    public async Task<ProceedsCaptureResult> BurnSellForProceedsAsync(MirrorBurnSellRequest req, CancellationToken ct = default)
    {
        var tranche = await _repo.GetAsync(req.Uetr, ct)
            ?? throw new InvalidOperationException($"tranche not found: {req.Uetr}");
        if (tranche.Status != TrancheStatus.Active && tranche.Status != TrancheStatus.Settled)
        {
            return new ProceedsCaptureResult(false, req.Uetr, req.TokenAmount, 0m,
                req.PreferredVenue, null, null, $"bad status: {tranche.Status}");
        }
        if (req.TokenAmount <= 0 || req.TokenAmount > tranche.Outstanding)
        {
            return new ProceedsCaptureResult(false, req.Uetr, req.TokenAmount, 0m,
                req.PreferredVenue, null, null, "amount outside outstanding bounds");
        }

        var sell = await _venue.SellMirrorTokensAsync(req.Uetr, req.TokenAmount, req.PreferredVenue, ct);

        var txHash = await _chain.RecordProceedsCapturedAsync(
            req.Uetr, req.TokenAmount, sell.VenuePoolAddress,
            sell.ProceedsAsset, sell.UsdcAmount, req.LickSignature, ct);

        BenjiAllocationResult? allocation = null;
        if (_options.Benjiip.Enabled)
        {
            allocation = await _benjiip.AllocateAsync(req.Uetr, sell.UsdcAmount, sell.ProceedsAsset, ct);
        }

        var newOutstanding = tranche.Outstanding - req.TokenAmount;
        var newStatus = newOutstanding == 0m ? TrancheStatus.Redeemed : tranche.Status;
        await _repo.UpsertAsync(tranche with
        {
            Outstanding = newOutstanding,
            ProceedsCaptured = tranche.ProceedsCaptured + req.TokenAmount,
            TxHashProceeds = txHash,
            Status = newStatus
        }, ct);

        await _auditTrail.LogAsync("KorePaymentMirror.ProceedsCaptured", new
        {
            uetr = req.Uetr,
            tokenAmount = req.TokenAmount,
            venue = sell.Venue,
            venuePool = sell.VenuePoolAddress,
            usdcAmount = sell.UsdcAmount,
            benjiAllocationRef = allocation?.BenjiAllocationRef,
            standardCharteredMirrorRef = allocation?.StandardCharteredMirrorRef,
            txHash
        });

        return new ProceedsCaptureResult(true, req.Uetr, req.TokenAmount, sell.UsdcAmount,
            sell.Venue, allocation?.BenjiAllocationRef, allocation?.StandardCharteredMirrorRef, null);
    }

    public async Task<MirrorOperationResult> CloseTrancheAsync(string uetr, string lickSignature, CancellationToken ct = default)
    {
        var tranche = await _repo.GetAsync(uetr, ct)
            ?? throw new InvalidOperationException($"tranche not found: {uetr}");
        if (tranche.Status != TrancheStatus.Redeemed || tranche.Outstanding != 0m)
        {
            return new MirrorOperationResult(false, uetr, "close", null, "not fully redeemed", DateTimeOffset.UtcNow);
        }

        var txHash = await _chain.CloseTrancheAsync(uetr, ct);
        await _repo.UpsertAsync(tranche with { Status = TrancheStatus.Closed }, ct);
        await _auditTrail.LogAsync("KorePaymentMirror.Closed", new { uetr, txHash, lickSignature });

        return new MirrorOperationResult(true, uetr, "close", txHash, null, DateTimeOffset.UtcNow);
    }

    public async Task<MirrorOperationResult> PauseTrancheAsync(string uetr, string reason, string lickSignature, CancellationToken ct = default)
    {
        var tranche = await _repo.GetAsync(uetr, ct)
            ?? throw new InvalidOperationException($"tranche not found: {uetr}");

        // Status guard: the on-chain pauseTranche reverts unless the tranche is in an
        // active operating state (Active/Settled/Redeemed). The chain client's CallAsync
        // path can return a synthesised tx hash on revert, so without this check the
        // off-chain repository would flip to Paused while the on-chain state stays Closed,
        // producing a silent ledger divergence. Reject early and let the caller observe
        // the failure.
        if (tranche.Status == TrancheStatus.None
            || tranche.Status == TrancheStatus.Closed
            || tranche.Status == TrancheStatus.Paused)
        {
            _logger.LogWarning("PaymentMirror.PauseTranche rejected uetr={Uetr} status={Status} reason={Reason}",
                uetr, tranche.Status, reason);
            await _auditTrail.LogAsync("KorePaymentMirror.PauseRejected", new
            {
                uetr,
                currentStatus = tranche.Status.ToString(),
                reason
            });
            return new MirrorOperationResult(false, uetr, "pause", null,
                $"cannot pause tranche in status {tranche.Status}", DateTimeOffset.UtcNow);
        }

        var txHash = await _chain.PauseTrancheAsync(uetr, reason, ct);
        await _repo.UpsertAsync(tranche with { Status = TrancheStatus.Paused }, ct);
        await _auditTrail.LogAsync("KorePaymentMirror.Paused", new { uetr, reason, txHash, lickSignature });

        return new MirrorOperationResult(true, uetr, "pause", txHash, null, DateTimeOffset.UtcNow);
    }

    public Task<Tranche?> GetTrancheAsync(string uetr, CancellationToken ct = default) => _repo.GetAsync(uetr, ct);

    public Task<IReadOnlyList<Tranche>> ListTranchesAsync(TrancheStatus? status, int limit = 100, CancellationToken ct = default)
        => _repo.ListAsync(status, limit, ct);

    public Task<bool> GetHealthAsync(CancellationToken ct = default) => Task.FromResult(true);

    private string ResolveAssetAddress(string assetSymbol)
    {
        return assetSymbol.ToUpperInvariant() switch
        {
            "KORESTABLE" or "KRSTAB" => _options.KoreStableAddress,
            _ => _options.KoreStableAddress
        };
    }
}
