using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Services;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/quantum-dns")]
    public class QuantumDNSController : ControllerBase
    {
        private readonly IQuantumDNSService _dnsService;

        public QuantumDNSController(IQuantumDNSService dnsService)
        {
            _dnsService = dnsService;
        }

        [HttpPost("resolve")]
        public async Task<IActionResult> ResolveQuantumDomain([FromBody] QuantumDNSRequest request)
        {
            var result = await _dnsService.ResolveQuantumDomainAsync(request);
            return Ok(result);
        }

        [HttpGet("resolvers")]
        public async Task<IActionResult> GetQuantumResolvers()
        {
            var result = await _dnsService.GetQuantumResolversAsync();
            return Ok(result);
        }

        [HttpPost("validate-tld")]
        public async Task<IActionResult> ValidateQuantumTLD([FromBody] string domain)
        {
            var result = await _dnsService.ValidateQuantumTLDAsync(domain);
            return Ok(new { domain, isQuantumTLD = result });
        }
    }
}
