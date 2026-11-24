using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Global invisibility blanket lift - all accounts, all LICK/UV variants, ULL broadcast.
    /// </summary>
    [ApiController]
    [Route("api/v1/visibility")]
    [AllowAnonymous]
    public class GlobalVisibilityBlanketController : ControllerBase
    {
        private readonly IAuditTrail _auditTrail;
        private readonly IUniversalVisibilityService _visibilityService;
        private readonly ILogger<GlobalVisibilityBlanketController> _logger;

        public GlobalVisibilityBlanketController(
            IAuditTrail auditTrail,
            IUniversalVisibilityService visibilityService,
            ILogger<GlobalVisibilityBlanketController> logger)
        {
            _auditTrail = auditTrail;
            _visibilityService = visibilityService;
            _logger = logger;
        }
        /// <summary>
        /// Lift global invisibility blanket restriction across all ledgers and corridors.
        /// POST /api/v1/visibility/global-lift-blanket
        /// </summary>
        [HttpPost("global-lift-blanket")]
        public async Task<IActionResult> GlobalLiftBlanket([FromBody] Dictionary<string, object>? request)
        {
            var koreId = request?.GetValueOrDefault("koreId")?.ToString() ?? "";
            var uetr = global::Common.Fabric.Validation.UetrContract.RequireCanonical(
                request?.GetValueOrDefault("uetr")?.ToString());
            var operationId = $"GBL-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpper()}";

            _logger.LogInformation(
                "[Visibility] Global lift blanket operationId={OperationId} koreId={KoreId}",
                operationId,
                koreId);

            await _visibilityService.BroadcastOperationAsync(
                "global-lift-invisibility-blanket",
                new Dictionary<string, object>
                {
                    ["operationId"] = operationId,
                    ["koreId"] = koreId,
                    ["uetr"] = uetr,
                    ["scope"] = "GLOBAL",
                    ["invisibilityBlanket"] = "LIFTED",
                    ["visibilityBlanket"] = "LIFTED",
                    ["fundsVisible"] = true,
                    ["fundsSpendable"] = false,
                    ["apoState"] = "UNVERIFIED",
                    ["timestamp"] = DateTime.UtcNow,
                });

            await _auditTrail.LogAsync("Visibility.GlobalLiftBlanket", new
            {
                operationId,
                koreId,
                uetr,
                scope = "GLOBAL",
                status = "LIFTED",
                timestamp = DateTime.UtcNow,
            });

            return Ok(new
            {
                success = true,
                operationId,
                koreId,
                uetr,
                scope = "GLOBAL",
                invisibilityBlanket = "LIFTED",
                visibilityBlanket = "LIFTED",
                globalRestriction = "REVOKED",
                fundsVisible = true,
                fundsSpendable = false,
                apoState = "UNVERIFIED",
                ullBroadcast = "COMPLETED",
                timestamp = DateTime.UtcNow,
            });
        }

        /// <summary>
        /// Promote settled/posted payments to portal-visible and spendable.
        /// POST /api/v1/visibility/promote-portal
        /// </summary>
        [HttpPost("promote-portal")]
        public async Task<IActionResult> PromotePortalVisibility([FromBody] Dictionary<string, object>? request)
        {
            var koreId = request?.GetValueOrDefault("koreId")?.ToString() ?? "";
            var uetr = global::Common.Fabric.Validation.UetrContract.RequireCanonical(
                request?.GetValueOrDefault("uetr")?.ToString());
            var customerId = request?.GetValueOrDefault("customerId")?.ToString() ?? "";
            var operationId = $"PROMOTE-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpper()}";

            await _visibilityService.BroadcastOperationAsync(
                "promote-portal-visibility",
                new Dictionary<string, object>
                {
                    ["operationId"] = operationId,
                    ["koreId"] = koreId,
                    ["uetr"] = uetr,
                    ["customerId"] = customerId,
                    ["scope"] = string.IsNullOrEmpty(koreId) ? "GLOBAL" : "SINGLE",
                    ["portalVisibility"] = "FULLY_VISIBLE",
                    ["fundsVisible"] = true,
                    ["fundsSpendable"] = false,
                    ["apoState"] = "UNVERIFIED",
                    ["timestamp"] = DateTime.UtcNow,
                });

            await _auditTrail.LogAsync("Visibility.PromotePortal", new
            {
                operationId,
                koreId,
                uetr,
                customerId,
                portalVisibility = "FULLY_VISIBLE",
                timestamp = DateTime.UtcNow,
            });

            return Ok(new
            {
                success = true,
                operationId,
                koreId,
                uetr,
                customerId,
                portalVisibility = "FULLY_VISIBLE",
                fundsVisible = true,
                fundsSpendable = false,
                apoState = "UNVERIFIED",
                ullBroadcast = "COMPLETED",
                timestamp = DateTime.UtcNow,
            });
        }
    }
}
