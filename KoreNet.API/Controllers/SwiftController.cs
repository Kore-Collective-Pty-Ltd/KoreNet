using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Models;
using KoreNet.API.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/swift")]
    [Authorize]
    public class SwiftController : ControllerBase
    {
        private readonly ISwiftMessageService _swiftService;
        private readonly ILogger<SwiftController> _logger;

        public SwiftController(
            ISwiftMessageService swiftService,
            ILogger<SwiftController> logger)
        {
            _swiftService = swiftService;
            _logger = logger;
        }

        [HttpPost("mt199")]
        public async Task<IActionResult> ProcessMT199([FromBody] MT199Request request)
        {
            try
            {
                _logger.LogInformation("Received MT199 message: {MessageId}", request.MessageId);
                
                var result = await _swiftService.ProcessMT199Async(request);
                
                if (result.Success)
                {
                    return Ok(result);
                }
                
                return BadRequest(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in MT199 endpoint");
                return StatusCode(500, new { error = "Internal error processing MT199 message" });
            }
        }
    }
}
