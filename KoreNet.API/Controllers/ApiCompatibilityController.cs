<<<<<<< HEAD
﻿using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using KoreNet.API.Services;
using Microsoft.EntityFrameworkCore;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// API Compatibility Controller - Provides alternative route aliases for existing endpoints
    /// to ensure backward compatibility and support multiple API path conventions.
    /// </summary>
    [ApiController]
    [AllowAnonymous]
    public class ApiCompatibilityController : ControllerBase
        {
            private readonly ILogger<ApiCompatibilityController> _logger;
    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly FabricDbContext _context;
        private readonly ITreasuryTransferService _transferService;
        private readonly ITreasuryRecipientService _recipientService;

        public ApiCompatibilityController(
            FabricDbContext context,
            ITreasuryTransferService transferService,
            ITreasuryRecipientService recipientService,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _context = context;
            _transferService = transferService;
            _recipientService = recipientService;
        }

        #region Treasury Transfers - Alternative Routes
        /// <summary>
        /// Get Transfers Compat.
        /// </summary>
        /// <param name="null">The null parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("api/treasury/transfers")]
        public async Task<IActionResult> GetTransfersCompat([FromQuery] string from_date = null)
        {
            try
            {
                var query = _context.TreasuryTransfers.AsQueryable();
                
                if (!string.IsNullOrEmpty(from_date) && DateTime.TryParse(from_date, out var fromDate))
                {
                    query = query.Where(t => t.CreatedAt >= fromDate);
                }

                var transfers = await query.ToListAsync();

                var result = transfers.Select(t => new
                {
                    transfer_id = t.TransferId,
                    from_vault_id = t.FromVaultId,
                    to_recipient_code = t.ToRecipientCode,
                    amount = t.Amount,
                    currency = t.Currency,
                    transfer_type = t.TransferType,
                    status = t.Status,
                    provider_reference = t.ProviderReference,
                    created_at = t.CreatedAt,
                    completed_at = t.CompletedAt
                }).ToList();

                return Ok(new { transfers = result });
            }
            catch (Exception ex)
            {
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Get Transfer Compat.
        /// </summary>
        /// <param name="transferId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("api/treasury/transfers/{transferId}")]
        public async Task<IActionResult> GetTransferCompat(string transferId)
        {
            var transfer = await _transferService.GetTransferAsync(transferId);
            if (transfer == null)
                return NotFound(new { error = "Transfer not found" });

            return Ok(transfer);
        }

        #endregion

        #region Treasury Recipients - Alternative Routes
        /// <summary>
        /// Get Recipients Compat.
        /// </summary>
        /// <param name="null">The null parameter.</param>
        /// <param name="null">The null parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("api/treasury/recipients")]
        public async Task<IActionResult> GetRecipientsCompat([FromQuery] string external_reference = null, [FromQuery] string recipient_code = null)
        {
            if (!string.IsNullOrEmpty(external_reference))
            {
                var recipient = await _recipientService.GetRecipientByExternalReferenceAsync(external_reference);
                if (recipient == null)
                    return NotFound(new { error = "Recipient not found" });

                return Ok(recipient);
            }

            if (!string.IsNullOrEmpty(recipient_code))
            {
                var recipient = await _recipientService.GetRecipientByCodeAsync(recipient_code);
                if (recipient == null)
                    return NotFound(new { error = "Recipient not found" });

                return Ok(recipient);
            }

            return Ok(new { recipients = new List<object>(), message = "Provide external_reference or recipient_code to filter" });
        }

        #endregion

        #region Treasury Webhook - Alternative Routes
        /// <summary>
        /// Treasury Webhook Compat.
        /// </summary>
        /// <param name="payload">The payload parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("api/treasury/webhook")]
        public IActionResult TreasuryWebhookCompat([FromBody] object payload)
        {
            return Ok(new { 
                received = true, 
                message = "Webhook received. Use /api/treasury/ipn for authenticated webhook processing.",
                timestamp = DateTime.UtcNow
            });
        }

        #endregion

        #region Wallet - Alternative Routes
        /// <summary>
        /// Get Wallets Compat.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("api/wallet")]
        [HttpGet("api/wallets")]
        public IActionResult GetWalletsCompat([FromQuery] int page = 1, [FromQuery] int perPage = 25)
        {
            return Ok(new
            {
                wallets = new List<object>(),
                pagination = new { page, perPage, total = 0 },
                message = "Use /wallets endpoint with KoreVaultRead authorization for full wallet listing"
            });
        }
        /// <summary>
        /// Create Wallet Compat.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("api/wallet")]
        [HttpPost("api/wallets")]
        public IActionResult CreateWalletCompat([FromBody] object request)
        {
            return StatusCode(401, new
            {
                code = "AUTHORIZATION_REQUIRED",
                message = "Wallet creation requires KoreVaultWrite authorization. Use /wallets endpoint with proper authentication."
            });
        }

        #endregion

        #region Two Phase Transactions - Alternative Routes
        /// <summary>
        /// Two Phase Compat.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("api/twophase")]
        [HttpPost("api/two-phase")]
        public IActionResult TwoPhaseCompat([FromBody] object request)
        {
            return Ok(new
            {
                message = "Two-phase transactions require vault context. Use /api/v1/vaults/{vaultId}/transactions endpoint.",
                example_endpoint = "/api/v1/vaults/{vaultId}/transactions",
                supported_operations = new[] { "prepare", "commit", "abort" }
            });
        }

        #endregion
    /// <summary>
    /// Readiness.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("readiness")]
    public IActionResult Readiness() => KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
    /// <summary>
    /// Metrics.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("api/compatibility/metrics")]
    public IActionResult Metrics() => Ok(new { service = "ApiCompatibility", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0 });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "ApiCompatibility-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("ApiCompatibility", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "ApiCompatibility",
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
                service = "ApiCompatibility",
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

}
}
=======
﻿using Microsoft.AspNetCore.Authorization;

using Microsoft.AspNetCore.Mvc;

using KoreNet.API.Helpers;

using Microsoft.Extensions.DependencyInjection;

using System;

using System.Collections.Generic;

using System.Threading;

using System.Threading.Tasks;

using Fabric.Data.Data;

using Fabric.Data.Data.Models;

using KoreNet.API.Services;

using Microsoft.EntityFrameworkCore;

using global::Common.Fabric.Services;



namespace KoreNet.API.Controllers

{

    /// <summary>

    /// API Compatibility Controller - Provides alternative route aliases for existing endpoints

    /// to ensure backward compatibility and support multiple API path conventions.

    /// </summary>

    [ApiController]

    [AllowAnonymous]

    public class ApiCompatibilityController : ControllerBase

        {

            private readonly ILogger<ApiCompatibilityController> _logger;

    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;

        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;

        private readonly FabricDbContext _context;

        private readonly ITreasuryTransferService _transferService;

        private readonly ITreasuryRecipientService _recipientService;



        public ApiCompatibilityController(

            FabricDbContext context,

            ITreasuryTransferService transferService,

            ITreasuryRecipientService recipientService,

            global::Common.Fabric.Services.IUniversalLickService lickService,

            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)

        {

            _lickService = lickService;

            _visibilityService = visibilityService;

            _context = context;

            _transferService = transferService;

            _recipientService = recipientService;

        }



        #region Treasury Transfers - Alternative Routes

        /// <summary>

        /// Get Transfers Compat.

        /// </summary>

        /// <param name="null">The null parameter.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpGet("api/treasury/transfers")]

        public async Task<IActionResult> GetTransfersCompat([FromQuery] string from_date = null)

        {

            try

            {

                var query = _context.TreasuryTransfers.AsQueryable();

                

                if (!string.IsNullOrEmpty(from_date) && DateTime.TryParse(from_date, out var fromDate))

                {

                    query = query.Where(t => t.CreatedAt >= fromDate);

                }



                var transfers = await query.ToListAsync();



                var result = transfers.Select(t => new

                {

                    transfer_id = t.TransferId,

                    from_vault_id = t.FromVaultId,

                    to_recipient_code = t.ToRecipientCode,

                    amount = t.Amount,

                    currency = t.Currency,

                    transfer_type = t.TransferType,

                    status = t.Status,

                    provider_reference = t.ProviderReference,

                    created_at = t.CreatedAt,

                    completed_at = t.CompletedAt

                }).ToList();



                return Ok(new { transfers = result });

            }

            catch (Exception ex)

            {

                return StatusCode(500, new { error = ex.Message });

            }

        }

        /// <summary>

        /// Get Transfer Compat.

        /// </summary>

        /// <param name="transferId">The unique identifier.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpGet("api/treasury/transfers/{transferId}")]

        public async Task<IActionResult> GetTransferCompat(string transferId)

        {

            var transfer = await _transferService.GetTransferAsync(transferId);

            if (transfer == null)

                return NotFound(new { error = "Transfer not found" });



            return Ok(transfer);

        }



        #endregion



        #region Treasury Recipients - Alternative Routes

        /// <summary>

        /// Get Recipients Compat.

        /// </summary>

        /// <param name="null">The null parameter.</param>

        /// <param name="null">The null parameter.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpGet("api/treasury/recipients")]

        public async Task<IActionResult> GetRecipientsCompat([FromQuery] string external_reference = null, [FromQuery] string recipient_code = null)

        {

            if (!string.IsNullOrEmpty(external_reference))

            {

                var recipient = await _recipientService.GetRecipientByExternalReferenceAsync(external_reference);

                if (recipient == null)

                    return NotFound(new { error = "Recipient not found" });



                return Ok(recipient);

            }



            if (!string.IsNullOrEmpty(recipient_code))

            {

                var recipient = await _recipientService.GetRecipientByCodeAsync(recipient_code);

                if (recipient == null)

                    return NotFound(new { error = "Recipient not found" });



                return Ok(recipient);

            }



            return Ok(new { recipients = new List<object>(), message = "Provide external_reference or recipient_code to filter" });

        }



        #endregion



        #region Treasury Webhook - Alternative Routes

        /// <summary>

        /// Treasury Webhook Compat.

        /// </summary>

        /// <param name="payload">The payload parameter.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpPost("api/treasury/webhook")]

        public IActionResult TreasuryWebhookCompat([FromBody] object payload)

        {

            return Ok(new { 

                received = true, 

                message = "Webhook received. Use /api/treasury/ipn for authenticated webhook processing.",

                timestamp = DateTime.UtcNow

            });

        }



        #endregion



        #region Wallet - Alternative Routes

        /// <summary>

        /// Get Wallets Compat.

        /// </summary>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpGet("api/wallet")]

        [HttpGet("api/wallets")]

        public IActionResult GetWalletsCompat([FromQuery] int page = 1, [FromQuery] int perPage = 25)

        {

            return Ok(new

            {

                wallets = new List<object>(),

                pagination = new { page, perPage, total = 0 },

                message = "Use /wallets endpoint with KoreVaultRead authorization for full wallet listing"

            });

        }

        /// <summary>

        /// Create Wallet Compat.

        /// </summary>

        /// <param name="request">The request payload.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpPost("api/wallet")]

                public IActionResult CreateWalletCompat([FromBody] object request)

        {

            return StatusCode(401, new

            {

                code = "AUTHORIZATION_REQUIRED",

                message = "Wallet creation requires KoreVaultWrite authorization. Use /wallets endpoint with proper authentication."

            });

        }



        #endregion



        #region Two Phase Transactions - Alternative Routes

        /// <summary>

        /// Two Phase Compat.

        /// </summary>

        /// <param name="request">The request payload.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpPost("api/twophase")]

                public IActionResult TwoPhaseCompat([FromBody] object request)

        {

            return Ok(new

            {

                message = "Two-phase transactions require vault context. Use /api/v1/vaults/{vaultId}/transactions endpoint.",

                example_endpoint = "/api/v1/vaults/{vaultId}/transactions",

                supported_operations = new[] { "prepare", "commit", "abort" }

            });

        }



        #endregion

    /// <summary>

    /// Readiness.

    /// </summary>

    /// <returns>An IActionResult with the operation result.</returns>

    /// <response code="200">Success</response>

    /// <response code="400">Bad Request</response>

    /// <response code="401">Unauthorized</response>

    /// <response code="500">Internal Server Error</response>

    [HttpGet("readiness")]

    public IActionResult Readiness() => KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);

    /// <summary>

    /// Metrics.

    /// </summary>

    /// <returns>An IActionResult with the operation result.</returns>

    /// <response code="200">Success</response>

    /// <response code="400">Bad Request</response>

    /// <response code="401">Unauthorized</response>

    /// <response code="500">Internal Server Error</response>

    [HttpGet("api/compatibility/metrics")]

    public IActionResult Metrics() => Ok(new { service = "ApiCompatibility", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0 });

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

            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "ApiCompatibility-sovereign", ct);

            var keyRotation = await _lickService.RotateLickKeysAsync("ApiCompatibility", ct);

            return Ok(new

            {

                authenticated = true,

                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,

                signature = lickResult.Signature,

                signerId = lickResult.SignerId,

                algorithm = lickResult.SignatureAlgorithm,

                keyRotated = keyRotation.Success,

                service = "ApiCompatibility",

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

                service = "ApiCompatibility",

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



}

}

>>>>>>> origin/main
