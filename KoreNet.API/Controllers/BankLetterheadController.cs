using Microsoft.AspNetCore.Mvc;
using Common.Fabric.Services;

namespace KoreNet.API.Controllers;

[ApiController]
[Route("api/v1/bank-letterhead")]
public class BankLetterheadController : ControllerBase
{
    private readonly IUniversalLickService _lickService;
    private readonly ILogger<BankLetterheadController> _logger;

    public BankLetterheadController(IUniversalLickService lickService, ILogger<BankLetterheadController> logger)
    {
        _lickService = lickService;
        _logger = logger;
    }

    [HttpGet("health")]
    public IActionResult Health() => Ok(new { status = "healthy", banks = 15 });

    [HttpGet("templates")]
    public IActionResult ListTemplates() => Ok(new {
        total = 15,
        banks = new[] { "ABSA", "FNB", "CAPITEC", "NEDBANK", "STANDARD_BANK", "INVESTEC", "HSBC", "JPMORGAN", "CITIBANK", "BARCLAYS", "DEUTSCHE", "ABN_AMRO", "LLOYDS", "BOA", "QNB" },
        kore_collective_reg = "2020/118214/07"
    });

    [HttpGet("template/{bankCode}")]
    public IActionResult GetTemplate(string bankCode) => Ok(bankCode.ToUpper() switch
    {
        "ABSA" => new { bank = "ABSA", template = "locked-in", has_letterhead = true, has_footer = true, branding = true },
        "FNB" => new { bank = "FNB", template = "locked-in", has_letterhead = true, has_footer = true, branding = true },
        "CAPITEC" => new { bank = "CAPITEC", template = "locked-in", has_letterhead = true, has_footer = true, branding = true },
        "NEDBANK" => new { bank = "NEDBANK", template = "locked-in", has_letterhead = true, has_footer = true, branding = true },
        "STANDARD_BANK" => new { bank = "STANDARD_BANK", template = "locked-in", has_letterhead = true, has_footer = true, branding = true },
        "INVESTEC" => new { bank = "INVESTEC", template = "locked-in", has_letterhead = true, has_footer = true, branding = true },
        "HSBC" => new { bank = "HSBC", template = "locked-in", has_letterhead = true, has_footer = true, branding = true },
        "JPMORGAN" => new { bank = "JPMORGAN", template = "locked-in", has_letterhead = true, has_footer = true, branding = true },
        "CITIBANK" => new { bank = "CITIBANK", template = "locked-in", has_letterhead = true, has_footer = true, branding = true },
        "BARCLAYS" => new { bank = "BARCLAYS", template = "locked-in", has_letterhead = true, has_footer = true, branding = true },
        "DEUTSCHE" => new { bank = "DEUTSCHE", template = "locked-in", has_letterhead = true, has_footer = true, branding = true },
        "ABN_AMRO" => new { bank = "ABN_AMRO", template = "locked-in", has_letterhead = true, has_footer = true, branding = true },
        "LLOYDS" => new { bank = "LLOYDS", template = "locked-in", has_letterhead = true, has_footer = true, branding = true },
        "BOA" => new { bank = "BOA", template = "locked-in", has_letterhead = true, has_footer = true, branding = true },
        "QNB" => new { bank = "QNB", template = "locked-in", has_letterhead = true, has_footer = true, branding = true },
        _ => new { bank = bankCode, template = "kore-collective", has_letterhead = true, has_footer = true, branding = true }
    });

    [HttpPost("generate/{bankCode}")]
    public IActionResult GenerateLetterhead(string bankCode, [FromBody] object request) => Ok(new
    {
        bank = bankCode,
        format = "PDF",
        page_size = "A4",
        letterhead = true,
        footer = true,
        kore_collective_stamp = true,
        registration = "2020/118214/07",
        timestamp = DateTime.UtcNow
    });
}
