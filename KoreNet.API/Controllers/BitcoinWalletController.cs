using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Services;
using Common.Fabric.Audit;
using System;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/bitcoin-wallet")]
    [Authorize]
    public class BitcoinWalletController : ControllerBase
    {
        private readonly IBitcoinWalletSyncService _walletSyncService;
        private readonly IAuditTrail _auditTrail;

        public BitcoinWalletController(
            IBitcoinWalletSyncService walletSyncService,
            IAuditTrail auditTrail)
        {
            _walletSyncService = walletSyncService;
            _auditTrail = auditTrail;
        }

        [HttpPost("pair")]
        public async Task<IActionResult> PairBitcoinWallet([FromBody] PairBitcoinWalletRequest request)
        {
            try
            {
                await _auditTrail.LogAsync("PairBitcoinWalletRequest", new
                {
                    vaultId = request.VaultId,
                    bitcoinAddress = request.BitcoinAddress,
                    syncType = request.SyncType,
                    timestamp = DateTime.UtcNow
                });

                var result = await _walletSyncService.PairBitcoinWalletAsync(
                    request.VaultId,
                    request.BitcoinAddress,
                    request.SyncType);

                if (!result.Success)
                {
                    return BadRequest(new { error = result.Error });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("PairBitcoinWalletError", new { error = ex.Message });
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpGet("balance/{bitcoinAddress}")]
        public async Task<IActionResult> GetBalance(string bitcoinAddress)
        {
            try
            {
                var result = await _walletSyncService.GetBitcoinWalletBalanceAsync(bitcoinAddress);

                if (!result.Success)
                {
                    return BadRequest(new { error = result.Error });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("GetBitcoinBalanceError", new { error = ex.Message });
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpPost("sync/ledger")]
        public async Task<IActionResult> SyncWithLedgerNano([FromBody] SyncWalletRequest request)
        {
            try
            {
                var result = await _walletSyncService.SyncWithLedgerNanoAsync(request.BitcoinAddress);

                if (!result.Success)
                {
                    return BadRequest(new { error = result.Error });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("SyncLedgerNanoError", new { error = ex.Message });
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpPost("sync/exodus")]
        public async Task<IActionResult> SyncWithExodus([FromBody] SyncWalletRequest request)
        {
            try
            {
                var result = await _walletSyncService.SyncWithExodusWalletAsync(request.BitcoinAddress);

                if (!result.Success)
                {
                    return BadRequest(new { error = result.Error });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("SyncExodusError", new { error = ex.Message });
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpPost("topup/enable")]
        public async Task<IActionResult> EnableContinualTopUp([FromBody] EnableTopUpRequest request)
        {
            try
            {
                await _auditTrail.LogAsync("EnableTopUpRequest", new
                {
                    bitcoinAddress = request.BitcoinAddress,
                    targetBalance = request.TargetBalance,
                    fundingVaultId = request.FundingVaultId,
                    timestamp = DateTime.UtcNow
                });

                var result = await _walletSyncService.EnableContinualTopUpAsync(
                    request.BitcoinAddress,
                    request.TargetBalance,
                    request.FundingVaultId);

                if (!result.Success)
                {
                    return BadRequest(new { error = result.Error });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("EnableTopUpError", new { error = ex.Message });
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpPost("topup/execute")]
        public async Task<IActionResult> ExecuteTopUp([FromBody] ExecuteTopUpRequest request)
        {
            try
            {
                var result = await _walletSyncService.ExecuteTopUpAsync(
                    request.BitcoinAddress,
                    request.CurrentBalance,
                    request.TargetBalance,
                    request.FundingVaultId);

                if (!result.Success)
                {
                    return BadRequest(new { error = result.Error });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("ExecuteTopUpError", new { error = ex.Message });
                return StatusCode(500, new { error = ex.Message });
            }
        }
    }

    public class PairBitcoinWalletRequest
    {
        public string VaultId { get; set; }
        public string BitcoinAddress { get; set; }
        public WalletSyncType SyncType { get; set; } = WalletSyncType.Both;
    }

    public class SyncWalletRequest
    {
        public string BitcoinAddress { get; set; }
    }

    public class EnableTopUpRequest
    {
        public string BitcoinAddress { get; set; }
        public double TargetBalance { get; set; }
        public string FundingVaultId { get; set; }
    }

    public class ExecuteTopUpRequest
    {
        public string BitcoinAddress { get; set; }
        public double CurrentBalance { get; set; }
        public double TargetBalance { get; set; }
        public string FundingVaultId { get; set; }
    }
}
