using KoreNet.API.Models;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// FNB internal treasury flow — moves funds from a KoreNet vault through the
    /// FNB treasury account and into the designated corporate account in a single
    /// atomic, two-leg book transfer (T+0, same-bank settlement).
    /// </summary>
    [ApiController]
    [Route("api/v1/fnb/treasury")]
    [Authorize]
    public class FNBTreasuryController : ControllerBase
    {
        private readonly IFNBTreasuryFlowOrchestrator _orchestrator;
        private readonly ILogger<FNBTreasuryController> _logger;

        public FNBTreasuryController(
            IFNBTreasuryFlowOrchestrator orchestrator,
            ILogger<FNBTreasuryController> logger)
        {
            _orchestrator = orchestrator;
            _logger = logger;
        }
        /// <summary>
        /// Execute a two-leg FNB internal transfer:
        ///   Leg 1 — KoreNet Vault  →  FNB Treasury Account
        ///   Leg 2 — FNB Treasury Account  →  FNB Corporate Account
        ///
        /// Both legs settle T+0 as same-bank internal book transfers.
        /// Set dryRun=true to validate without moving funds.
        /// </summary>
        /// <returns>Flow result including individual leg transaction IDs.</returns>
        [HttpPost("execute-flow")]
        [ProducesResponseType(typeof(FnbTreasuryFlowResult), StatusCodes.Status200OK)]
        [ProducesResponseType(typeof(FnbTreasuryFlowResult), StatusCodes.Status422UnprocessableEntity)]
        [ProducesResponseType(StatusCodes.Status400BadRequest)]
        [ProducesResponseType(StatusCodes.Status503ServiceUnavailable)]
        public async Task<IActionResult> ExecuteFlow(
            [FromBody] FnbTreasuryFlowRequest request,
            CancellationToken cancellationToken)
        {
            if (!ModelState.IsValid)
                return BadRequest(ModelState);

            _logger.LogInformation(
                "FNB treasury flow requested. VaultId={VaultId} Amount={Amount} {Currency} DryRun={DryRun}",
                request.VaultId, request.Amount, request.Currency, request.DryRun);

            FnbTreasuryFlowResult result;
            try
            {
                result = await _orchestrator.ExecuteVaultToTreasuryToCorporateAsync(request, cancellationToken);
            }
            catch (FnbTransportNotProvisionedException ex)
            {
                return TransportNotProvisioned(ex);
            }

            if (!result.Success && !result.IsDryRun)
                return UnprocessableEntity(result);

            return Ok(result);
        }

        [HttpPost("execute-bound-flow")]
        [ProducesResponseType(typeof(FnbTreasuryFlowResult), StatusCodes.Status200OK)]
        [ProducesResponseType(typeof(FnbTreasuryFlowResult), StatusCodes.Status422UnprocessableEntity)]
        [ProducesResponseType(StatusCodes.Status400BadRequest)]
        [ProducesResponseType(StatusCodes.Status503ServiceUnavailable)]
        public async Task<IActionResult> ExecuteBoundFlow(
            [FromBody] FnbBoundTreasuryFlowRequest request,
            CancellationToken cancellationToken)
        {
            if (!ModelState.IsValid)
                return BadRequest(ModelState);

            FnbTreasuryFlowResult result;
            try
            {
                result = await _orchestrator.ExecuteBoundVaultToTreasuryToCorporateAsync(request, cancellationToken);
            }
            catch (FnbAccountBindingException ex)
            {
                _logger.LogWarning(ex, "FNB bound treasury flow rejected before execution.");
                return BadRequest(new { error = "FNB_ACCOUNT_BINDING_REJECTED" });
            }
            catch (FnbTransportNotProvisionedException ex)
            {
                return TransportNotProvisioned(ex);
            }

            if (!result.Success)
                return UnprocessableEntity(result);

            return Ok(result);
        }

        // 503 (not 500): the bank still has to issue the transport material, so this is a
        // dependency-readiness state the caller can retry once provisioning completes.
        private ObjectResult TransportNotProvisioned(FnbTransportNotProvisionedException ex)
        {
            _logger.LogError(ex, "FNB treasury flow blocked: transport authentication not provisioned.");
            return StatusCode(StatusCodes.Status503ServiceUnavailable, new
            {
                error = "FNB_TRANSPORT_NOT_PROVISIONED",
                message = ex.Message,
            });
        }
    }
}
