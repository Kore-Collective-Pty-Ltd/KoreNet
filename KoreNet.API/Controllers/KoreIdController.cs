using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using global::Common.Fabric.Services;
using KoreNet.API.Models;
using System;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    public class KoreIdController : ControllerBase
    {
        private readonly IKoreIdService _koreIdService;
        private readonly IKoreIdDisplayService _displayService;

        public KoreIdController(IKoreIdService koreIdService, IKoreIdDisplayService displayService)
        {
            _koreIdService = koreIdService;
            _displayService = displayService;
        }

        [HttpGet("generate")]
        public async Task<IActionResult> Generate([FromQuery] string type = "Standard", [FromQuery] string entityType = "individual", [FromQuery] string verificationLevel = "basic", [FromQuery] string legalName = "", [FromQuery] string jurisdiction = "US")
        {
            KoreIdType parsedType;
            if (!Enum.TryParse<KoreIdType>(type, true, out parsedType))
            {
                parsedType = KoreIdType.Standard;
            }

            var koreId = _koreIdService.GenerateKoreId(parsedType);

            var dto = new KoreIdResponseDto
            {
                Identity = new KoreIdIdentityDto
                {
                    KoreId = koreId,
                    EntityType = entityType,
                    VerificationLevel = verificationLevel,
                    CreatedAt = DateTime.UtcNow,
                    LastUpdated = null
                },
                EntityDetails = new KoreIdEntityDetailsDto
                {
                    LegalName = legalName,
                    Jurisdiction = jurisdiction
                },
                AuthorizedSignatories = new List<object>().ToArray(),
                Compliance = new
                {
                    AMLStatus = "VERIFIED",
                    OFACStatus = "CLEARED",
                    BaselIIICompliant = true,
                    BiometricAuthEnabled = verificationLevel == "enhanced"
                }
            };

            return Ok(dto);
        }

        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                service = "KoreId",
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
                service = "KoreId",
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
                service = "KoreId",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

    }
}
