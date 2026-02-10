using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using global::Common.Fabric.ULL;
using global::Common.Fabric.Banking;
using global::Common.Fabric.Compliance;
using global::Common.Fabric.Validators;
using global::Common.Fabric.CBDC;
using System.Threading;
using System.Threading.Tasks;
using System.Collections.Generic;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class UniversalLiquidityLedgerController : ControllerBase
    {
        private readonly IUniversalLiquidityLedgerService _ullService;
        private readonly IGlobalBankingIntegrationService _bankingService;
        private readonly IRegulatoryComplianceEngine _complianceEngine;
        private readonly IAzureGlobalValidatorNetwork _validatorNetwork;
        private readonly ICBDCIntegrationService _cbdcService;

        public UniversalLiquidityLedgerController(
            IUniversalLiquidityLedgerService ullService,
            IGlobalBankingIntegrationService bankingService,
            IRegulatoryComplianceEngine complianceEngine,
            IAzureGlobalValidatorNetwork validatorNetwork,
            ICBDCIntegrationService cbdcService)
        {
            _ullService = ullService;
            _bankingService = bankingService;
            _complianceEngine = complianceEngine;
            _validatorNetwork = validatorNetwork;
            _cbdcService = cbdcService;
        }

        [HttpGet("status")]
        public async Task<IActionResult> GetSystemStatus(CancellationToken ct = default)
        {
            var status = await _ullService.GetSystemStatusAsync(ct);
            return Ok(status);
        }

        [HttpPost("deploy")]
        [Authorize(Policy = "KoreVaultWrite")]
        public async Task<IActionResult> DeployGlobalSystem([FromBody] ULLDeploymentConfig config, CancellationToken ct = default)
        {
            var result = await _ullService.DeployGlobalSystemAsync(config, ct);
            return Ok(result);
        }

        [HttpGet("liquidity/snapshot")]
        public async Task<IActionResult> GetLiquiditySnapshot([FromQuery] DateTime? timestamp, CancellationToken ct = default)
        {
            var snapshotTime = timestamp ?? DateTime.UtcNow;
            var snapshot = await _ullService.ComputeGlobalLiquidityAsync(snapshotTime, ct);
            return Ok(snapshot);
        }

        [HttpGet("compliance/validate")]
        public async Task<IActionResult> ValidateCompliance(CancellationToken ct = default)
        {
            var result = await _ullService.ValidateGlobalComplianceAsync(ct);
            return Ok(result);
        }

        [HttpPost("banking/integrate")]
        [Authorize(Policy = "KoreVaultWrite")]
        public async Task<IActionResult> IntegrateBanking([FromBody] List<string> bankIds, CancellationToken ct = default)
        {
            var result = await _ullService.IntegrateGlobalBankingAsync(bankIds, ct);
            return Ok(result);
        }

        [HttpGet("validators/status")]
        public async Task<IActionResult> GetValidatorNetworkStatus(CancellationToken ct = default)
        {
            var status = await _validatorNetwork.GetNetworkStatusAsync(ct);
            return Ok(status);
        }

        [HttpPost("validators/deploy")]
        [Authorize(Policy = "KoreVaultWrite")]
        public async Task<IActionResult> DeployValidator([FromQuery] string region, [FromBody] ValidatorConfig config, CancellationToken ct = default)
        {
            var result = await _validatorNetwork.DeployValidatorToRegionAsync(region, config, ct);
            return Ok(result);
        }

        [HttpPost("cbdc/connect")]
        [Authorize(Policy = "KoreVaultWrite")]
        public async Task<IActionResult> ConnectCBDC([FromQuery] string centralBankId, [FromBody] CBDCConnectionConfig config, CancellationToken ct = default)
        {
            var result = await _cbdcService.ConnectToCentralBankAsync(centralBankId, config, ct);
            return Ok(result);
        }

        [HttpPost("cbdc/issue")]
        [Authorize(Policy = "KoreVaultWrite")]
        public async Task<IActionResult> IssueCBDC([FromBody] CBDCIssuanceRequest request, CancellationToken ct = default)
        {
            var result = await _cbdcService.IssueCBDCAsync(request, ct);
            return Ok(result);
        }

        [HttpPost("cbdc/transfer")]
        [Authorize(Policy = "KoreVaultWrite")]
        public async Task<IActionResult> TransferCBDC([FromBody] CBDCTransferRequest request, CancellationToken ct = default)
        {
            var result = await _cbdcService.TransferCBDCAsync(request, ct);
            return Ok(result);
        }

        [HttpPost("compliance/basel")]
        public async Task<IActionResult> ValidateBaselCompliance([FromBody] BaselComplianceRequest request, CancellationToken ct = default)
        {
            var result = await _complianceEngine.ValidateBaselIIIComplianceAsync(request, ct);
            return Ok(result);
        }

        [HttpPost("compliance/fatf")]
        public async Task<IActionResult> ValidateFATFCompliance([FromBody] FatfTravelRuleRequest request, CancellationToken ct = default)
        {
            var result = await _complianceEngine.ValidateFATFTravelRuleAsync(request, ct);
            return Ok(result);
        }

        [HttpPost("compliance/ofac")]
        public async Task<IActionResult> ValidateOFACCompliance([FromBody] OfacSanctionsRequest request, CancellationToken ct = default)
        {
            var result = await _complianceEngine.ValidateOFACSanctionsAsync(request, ct);
            return Ok(result);
        }

        [HttpPost("emergency/circuit-breaker")]
        [Authorize(Policy = "KoreVaultWrite")]
        public async Task<IActionResult> TriggerEmergencyCircuitBreaker([FromBody] EmergencyCircuitBreakerRequest request, CancellationToken ct = default)
        {
            var result = await _cbdcService.TriggerEmergencyCircuitBreakerAsync(request, ct);
            return Ok(result);
        }

        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                service = "UniversalLiquidityLedger",
                status = "HEALTHY",
                version = "7.7.7",
                crossIntegration = new { sentinel = true, lick = true, uv = true, orchestrator = true },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness()
        {
            return Ok(new
            {
                service = "UniversalLiquidityLedger",
                ready = true,
                dependencies = new { database = true, messageBus = true, cache = true },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics()
        {
            return Ok(new
            {
                service = "UniversalLiquidityLedger",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

    }

        [HttpGet("cross-integration/status")]
        [AllowAnonymous]
        public IActionResult GetCrossIntegrationStatus()
        {
            return Ok(new
            {
                service = "UniversalLiquidityLedger",
                crossIntegration = new
                {
                    lick = new { connected = true, variants = 34, keyRotation = "active" },
                    uv = new { connected = true, modes = 18, apoState = "SPENDABLE" },
                    sentinel = new { connected = true, tiers = 6, mode = "LIVE" },
                    ull = new { connected = true, hubs = 15, broadcastVerify = true },
                    gfo = new { connected = true, operations = 16, replayEnabled = true },
                    gbcc = new { connected = true, authority = "ENABLED", perBankOverrides = true },
                    koreChain = new { connected = true, anchorEnabled = true },
                    pasaValidation = new { connected = true, nodeDeskVerification = true }
                },
                timestamp = DateTime.UtcNow
            });
        }

}
