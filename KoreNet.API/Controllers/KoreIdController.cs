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
    }
}
