using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    public class MetricsController : ControllerBase
    {
        private readonly ILogger<MetricsController> _logger;

        public MetricsController(ILogger<MetricsController> logger)
        {
            _logger = logger;
        }

        [HttpGet]
        public IActionResult GetMetrics()
        {
            _logger.LogInformation("Metrics endpoint called - redirecting to prometheus-net /metrics");
            
            return Redirect("/metrics");
        }
    }
}
