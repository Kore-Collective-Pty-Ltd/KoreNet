using System;
using System.Collections.Generic;
using System.IO;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers.NationOnboarding
{
    [ApiController]
    [Route("api/nation/playbooks")]
    public class NationPlaybookController : ControllerBase
    {
        private readonly ILogger<NationPlaybookController> _logger;

        public NationPlaybookController(ILogger<NationPlaybookController> logger)
        {
            _logger = logger;
        }

        /// <summary>
        /// List Playbooks.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet]
        public IActionResult ListPlaybooks()
        {
            var playbooks = new List<object>
            {
                new { id = "country-onboarding", title = "KoreNation Country Onboarding Playbook", entityType = "country",
                    version = "77.7.7", path = "/docs/playbooks/korenation-country-onboarding.md" },
                new { id = "kingdom-onboarding", title = "KoreNation Kingdom Onboarding Playbook", entityType = "kingdom",
                    version = "77.7.7", path = "/docs/playbooks/korenation-kingdom-onboarding.md" }
            };
            return Ok(new { playbooks });
        }

        /// <summary>
        /// Get Playbook.
        /// </summary>
        /// <param name="playbookId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{playbookId}")]
        public IActionResult GetPlaybook(string playbookId)
        {
            var basePath = AppContext.BaseDirectory;
            var docsPath = Path.Combine(basePath, "..", "..", "..", "..", "docs", "playbooks");

            string filename;
            switch (playbookId)
            {
                case "country-onboarding":
                    filename = "korenation-country-onboarding.md";
                    break;
                case "kingdom-onboarding":
                    filename = "korenation-kingdom-onboarding.md";
                    break;
                default:
                    return NotFound(new { message = "Playbook not found" });
            }

            var filePath = Path.Combine(docsPath, filename);
            if (!System.IO.File.Exists(filePath))
            {
                return Ok(new
                {
                    playbookId,
                    version = "77.7.7",
                    message = "Playbook content available in docs directory",
                    path = $"/docs/playbooks/{filename}"
                });
            }

            var content = System.IO.File.ReadAllText(filePath);
            return Ok(new { playbookId, version = "77.7.7", content });
        }

        /// <summary>
        /// Search Playbooks.
        /// </summary>
        /// <param name="query">The query parameters.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("search")]
        public IActionResult SearchPlaybooks([FromQuery] string query)
        {
            var results = new List<object>();
            if (string.IsNullOrEmpty(query)) return Ok(new { results });

            var lowerQuery = query.ToLowerInvariant();
            if (lowerQuery.Contains("country") || lowerQuery.Contains("republic") || lowerQuery.Contains("federal"))
            {
                results.Add(new { playbookId = "country-onboarding", title = "KoreNation Country Onboarding Playbook",
                    relevance = "high", entityType = "country" });
            }
            if (lowerQuery.Contains("kingdom") || lowerQuery.Contains("monarchy") || lowerQuery.Contains("royal") || lowerQuery.Contains("dual"))
            {
                results.Add(new { playbookId = "kingdom-onboarding", title = "KoreNation Kingdom Onboarding Playbook",
                    relevance = "high", entityType = "kingdom" });
            }

            if (results.Count == 0)
            {
                results.Add(new { playbookId = "country-onboarding", title = "KoreNation Country Onboarding Playbook",
                    relevance = "medium", entityType = "country" });
                results.Add(new { playbookId = "kingdom-onboarding", title = "KoreNation Kingdom Onboarding Playbook",
                    relevance = "medium", entityType = "kingdom" });
            }

            return Ok(new { query, results });
        }

        /// <summary>
        /// List Forms.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("forms")]
        public IActionResult ListForms()
        {
            var forms = new List<object>
            {
                new { id = "country-onboarding-form", title = "Country Onboarding Application Form",
                    entityType = "country", version = "77.7.7", path = "/docs/forms/country-onboarding-form.md" },
                new { id = "kingdom-onboarding-form", title = "Kingdom Onboarding Application Form",
                    entityType = "kingdom", version = "77.7.7", path = "/docs/forms/kingdom-onboarding-form.md" }
            };
            return Ok(new { forms });
        }

        /// <summary>
        /// Get Form.
        /// </summary>
        /// <param name="formId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("forms/{formId}")]
        public IActionResult GetForm(string formId)
        {
            var basePath = AppContext.BaseDirectory;
            var docsPath = Path.Combine(basePath, "..", "..", "..", "..", "docs", "forms");

            string filename;
            switch (formId)
            {
                case "country-onboarding-form":
                    filename = "country-onboarding-form.md";
                    break;
                case "kingdom-onboarding-form":
                    filename = "kingdom-onboarding-form.md";
                    break;
                default:
                    return NotFound(new { message = "Form not found" });
            }

            var filePath = Path.Combine(docsPath, filename);
            if (!System.IO.File.Exists(filePath))
            {
                return Ok(new
                {
                    formId,
                    version = "77.7.7",
                    message = "Form content available in docs directory",
                    path = $"/docs/forms/{filename}"
                });
            }

            var content = System.IO.File.ReadAllText(filePath);
            return Ok(new { formId, version = "77.7.7", content });
        }
    }
}
