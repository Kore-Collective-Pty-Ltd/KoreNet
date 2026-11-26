using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using KoreNet.API.Services;
using Microsoft.Extensions.Logging;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Parallel 30 Execution Controller.
    /// Provides batch execution endpoints with MaxDegreeOfParallelism = 30 for treasury operations.
    /// Supports parallel linking, pairing, transfers, visibility sync, and orchestration workflows.
    /// Version 7.7.7 - Military Sovereign Omniversal Universal Passport Symbolic
    /// </summary>
    [ApiController]
    [Route("api/parallel")]
    [Authorize]
    public class Parallel30ExecutionController : ControllerBase
    {
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly IParallelBatchExecutionService _batchService;
        private readonly ILogger<Parallel30ExecutionController> _logger;
        private const int MaxParallelism = 30;

        public Parallel30ExecutionController(
            ILogger<Parallel30ExecutionController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService,
            IParallelBatchExecutionService batchService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _batchService = batchService;
            _logger = logger;
        }

        private string Actor =>
            User.FindFirst(System.Security.Claims.ClaimTypes.NameIdentifier)?.Value
            ?? User.Identity?.Name
            ?? "parallel30";

        /// <summary>
        /// Execute a batch of treasury link operations in parallel (max 30 concurrent).
        /// Route: POST /api/parallel/treasury-link-batch
        /// </summary>
        [HttpPost("treasury-link-batch")]
        public async Task<IActionResult> BatchTreasuryLink(
            [FromBody] ParallelBatchRequest<TreasuryLinkItem> request,
            CancellationToken ct = default)
        {
            var items = (request.Items ?? new List<TreasuryLinkItem>())
                .Select(i => new ParallelTreasuryLinkItem
                {
                    VaultId = i.VaultId,
                    KoreId = i.KoreId,
                    Role = i.Role,
                    Jurisdiction = i.Jurisdiction,
                    AccountNumber = i.AccountNumber,
                    AccountHolder = i.AccountHolder,
                    BankName = i.BankName,
                    BankShort = i.BankShort,
                    SwiftCode = i.SwiftCode,
                    BranchCode = i.BranchCode,
                    Currency = i.Currency,
                })
                .ToList();
            if (items.Count == 0)
                return BadRequest(new { error = "At least one item is required" });

            var result = await _batchService.RunTreasuryLinkBatchAsync(
                "parallel30", Math.Min(request.MaxParallelism ?? MaxParallelism, MaxParallelism), items, Actor, ct);
            return Ok(result);
        }

        /// <summary>
        /// Execute a batch of vault pairing operations in parallel (max 30 concurrent).
        /// Route: POST /api/parallel/vault-pair-batch
        /// </summary>
        [HttpPost("vault-pair-batch")]
        public async Task<IActionResult> BatchVaultPair(
            [FromBody] ParallelBatchRequest<VaultPairItem> request,
            CancellationToken ct = default)
        {
            var items = (request.Items ?? new List<VaultPairItem>())
                .Select(i => new ParallelVaultPairItem
                {
                    VaultId = i.VaultId,
                    Jurisdiction = i.Jurisdiction,
                    AccountNumber = i.AccountNumber,
                    AccountHolder = i.AccountHolder,
                    BankName = i.BankName,
                    SwiftCode = i.SwiftCode,
                })
                .ToList();
            if (items.Count == 0)
                return BadRequest(new { error = "At least one item is required" });

            var result = await _batchService.RunVaultPairBatchAsync(
                "parallel30", Math.Min(request.MaxParallelism ?? MaxParallelism, MaxParallelism), items, Actor, ct);
            return Ok(result);
        }

        /// <summary>
        /// Execute a batch of domestic EFT transfers in parallel (max 30 concurrent).
        /// Transfers are queued as real TreasuryTransfer rows for the movement orchestrator.
        /// Route: POST /api/parallel/transfer-batch
        /// </summary>
        [HttpPost("transfer-batch")]
        public async Task<IActionResult> BatchTransfer(
            [FromBody] ParallelBatchRequest<TransferBatchItem> request,
            CancellationToken ct = default)
        {
            var items = (request.Items ?? new List<TransferBatchItem>())
                .Select(i => new ParallelTransferItem
                {
                    Amount = i.Amount,
                    Currency = i.Currency,
                    SourceAccountNumber = i.SourceAccountNumber,
                    SourceVaultId = i.SourceVaultId,
                    RecipientCode = i.RecipientCode,
                    DestinationAccountNumber = i.DestinationAccountNumber,
                    DestinationAccountHolder = i.DestinationAccountHolder,
                    Reference = i.Reference,
                })
                .ToList();
            if (items.Count == 0)
                return BadRequest(new { error = "At least one item is required" });

            var result = await _batchService.RunTransferBatchAsync(
                "parallel30", Math.Min(request.MaxParallelism ?? MaxParallelism, MaxParallelism), items, Actor, ct);
            return Ok(result);
        }

        /// <summary>
        /// Execute a batch of visibility sync operations in parallel (max 30 concurrent).
        /// Route: POST /api/parallel/visibility-sync-batch
        /// </summary>
        [HttpPost("visibility-sync-batch")]
        public async Task<IActionResult> BatchVisibilitySync(
            [FromBody] ParallelBatchRequest<VisibilitySyncBatchItem> request,
            CancellationToken ct = default)
        {
            var items = (request.Items ?? new List<VisibilitySyncBatchItem>())
                .Select(i => new ParallelVisibilitySyncItem
                {
                    AccountId = i.AccountId,
                    VaultId = i.VaultId,
                    UvModes = i.UvModes ?? Array.Empty<string>(),
                })
                .ToList();
            if (items.Count == 0)
                return BadRequest(new { error = "At least one item is required" });

            var result = await _batchService.RunVisibilitySyncBatchAsync(
                "parallel30", Math.Min(request.MaxParallelism ?? MaxParallelism, MaxParallelism), items, Actor, ct);
            return Ok(result);
        }

        /// <summary>
        /// Execute a full orchestration workflow in parallel (max 30 concurrent).
        /// Combines treasury link + vault pair + transfer + visibility sync in a single batch.
        /// Route: POST /api/parallel/orchestrate-batch
        /// </summary>
        [HttpPost("orchestrate-batch")]
        public async Task<IActionResult> BatchOrchestrate(
            [FromBody] ParallelOrchestrationBatchRequest request,
            CancellationToken ct = default)
        {
            var items = (request.Workflows ?? new List<OrchestrationWorkflowItem>())
                .Select(i => new ParallelOrchestrationItem
                {
                    KoreId = i.KoreId,
                    SwiftCode = i.SwiftCode,
                    BranchCode = i.BranchCode,
                    Jurisdiction = i.Jurisdiction,
                    UvModes = i.UvModes,
                    AccountNumber = i.AccountNumber,
                    AccountHolder = i.AccountHolder,
                    BankName = i.BankName,
                    VaultId = i.VaultId,
                    TransferAmount = i.TransferAmount,
                    Currency = i.Currency,
                })
                .ToList();
            if (items.Count == 0)
                return BadRequest(new { error = "At least one workflow is required" });

            var result = await _batchService.RunOrchestrationBatchAsync(
                "parallel30", Math.Min(request.MaxParallelism ?? MaxParallelism, MaxParallelism), items, Actor, ct);
            return Ok(result);
        }

        /// <summary>
        /// Health.
        /// Route: GET /api/parallel/health
        /// </summary>
        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health() => KoreNet.API.Helpers.LiveHealthResponses.Health(this);

        /// <summary>
        /// Readiness.
        /// Route: GET /api/parallel/readiness
        /// </summary>
        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness() => KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);

        /// <summary>
        /// Metrics.
        /// Route: GET /api/parallel/metrics
        /// </summary>
        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics() => Ok(new { service = "Parallel30Execution", version = "7.7.7", maxParallelism = MaxParallelism, uptime = Environment.TickCount64 / 1000, timestamp = DateTime.UtcNow.ToString("O") });

        /// <summary>
        /// Lick Authenticate.
        /// Route: POST /api/parallel/lick/authenticate
        /// </summary>
        [HttpPost("lick/authenticate")]
        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Parallel30Execution-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("Parallel30Execution", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "Parallel30Execution",
                timestamp = DateTime.UtcNow
            });
        }

        /// <summary>
        /// Uv Visibility.
        /// Route: POST /api/parallel/uv/visibility
        /// </summary>
        [HttpPost("uv/visibility")]
        [AllowAnonymous]
        public async Task<IActionResult> UvVisibility([FromBody] object request, CancellationToken ct = default)
        {
            var dashboard = await _visibilityService.GetSystemDashboardAsync(ct);
            return Ok(new
            {
                visible = true,
                modes = global::Common.Fabric.Services.UniversalVisibilityService.SupportedModes.Count,
                apoState = "UNVERIFIED",
                pipeline = "UNVERIFIED",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "Parallel30Execution",
                timestamp = DateTime.UtcNow
            });
        }

        /// <summary>
        /// Gfo Execute.
        /// Route: POST /api/parallel/gfo/execute
        /// </summary>
        [HttpPost("gfo/execute")]
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "gfo/execute", request, ct);

        /// <summary>
        /// Cross Integration Sync.
        /// Route: POST /api/parallel/cross-integration/sync
        /// </summary>
        [HttpPost("cross-integration/sync")]
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "cross-integration/sync", request, ct);

        /// <summary>
        /// Orchestrator Execute.
        /// Route: POST /api/parallel/orchestrator/execute
        /// </summary>
        [HttpPost("orchestrator/execute")]
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
    }

    public class ParallelBatchRequest<T>
    {
        public List<T> Items { get; set; } = new();
        public int? MaxParallelism { get; set; } = 30;
    }

    public class TreasuryLinkItem
    {
        public string? VaultId { get; set; }
        public string? KoreId { get; set; }
        public string? Role { get; set; }
        public string? Jurisdiction { get; set; }
        public string AccountNumber { get; set; } = string.Empty;
        public string AccountHolder { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string BankShort { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string BranchCode { get; set; } = string.Empty;
        public string Currency { get; set; } = "ZAR";
    }

    public class VaultPairItem
    {
        public string VaultId { get; set; } = string.Empty;
        public string? Jurisdiction { get; set; }
        public string AccountNumber { get; set; } = string.Empty;
        public string AccountHolder { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
    }

    public class TransferBatchItem
    {
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string SourceAccountNumber { get; set; } = string.Empty;
        public string? SourceVaultId { get; set; }
        public string? RecipientCode { get; set; }
        public string DestinationAccountNumber { get; set; } = string.Empty;
        public string DestinationAccountHolder { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
    }

    public class VisibilitySyncBatchItem
    {
        public string? AccountId { get; set; }
        public string? VaultId { get; set; }
        public string[] UvModes { get; set; } = Array.Empty<string>();
    }

    public class ParallelOrchestrationBatchRequest
    {
        public List<OrchestrationWorkflowItem> Workflows { get; set; } = new();
        public int? MaxParallelism { get; set; } = 30;
    }

    public class OrchestrationWorkflowItem
    {
        public string? KoreId { get; set; }
        public string? SwiftCode { get; set; }
        public string? BranchCode { get; set; }
        public string? Jurisdiction { get; set; }
        public string[]? UvModes { get; set; }
        public string AccountNumber { get; set; } = string.Empty;
        public string AccountHolder { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public decimal TransferAmount { get; set; }
        public string Currency { get; set; } = "ZAR";
    }
}
