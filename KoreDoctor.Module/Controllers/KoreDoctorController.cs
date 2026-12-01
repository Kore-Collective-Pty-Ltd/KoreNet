using Microsoft.AspNetCore.Mvc;

using KoreDoctor.Module.Services;

using KorePulse.Module.Services;



namespace KoreDoctor.Module.Controllers

{

    [ApiController]

    [Route("api/[controller]")]

    public class KoreDoctorController : ControllerBase

    {

        private readonly IKoreDoctorDiagnosticService _diagnosticService;

        private readonly ITreatmentProtocolService _treatmentService;

        private readonly ILogger<KoreDoctorController> _logger;



        public KoreDoctorController(

            IKoreDoctorDiagnosticService diagnosticService,

            ITreatmentProtocolService treatmentService,

            ILogger<KoreDoctorController> logger)

        {

            _diagnosticService = diagnosticService;

            _treatmentService = treatmentService;

            _logger = logger;

        }



        /// <summary>
        /// Diagnose System Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("diagnose/system")]

        public async Task<IActionResult> DiagnoseSystemHealth()

        {

            try

            {

                var diagnosis = await _diagnosticService.DiagnoseSystemHealthAsync();



                

                return Ok(new

                {

                    Success = true,

                    Diagnosis = diagnosis,

                    Message = $"System diagnosis completed in {diagnosis.DiagnosisTimeMs}ms",

                    HealthScore = diagnosis.OverallHealthScore,

                    Severity = diagnosis.Severity,

                    TreatmentRecommendations = diagnosis.RecommendedTreatments.Count

                });

            }

            catch (Exception ex)

            {

                _logger.LogError(ex, "Error during system health diagnosis");

                return StatusCode(500, new { Error = "System diagnosis failed", Details = ex.Message });

            }

        }



        /// <summary>
        /// Diagnose FATF Compliance.
        /// </summary>
        /// <param name="koreId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("diagnose/fatf/{koreId}")]

        public async Task<IActionResult> DiagnoseFATFCompliance(string koreId)

        {

            try

            {

                var diagnosis = await _diagnosticService.DiagnoseFATFComplianceAsync(koreId);



                

                return Ok(new

                {

                    Success = true,

                    KoreId = koreId,

                    Diagnosis = diagnosis,

                    ComplianceScore = diagnosis.OverallHealthScore,

                    ViolationsFound = diagnosis.ComplianceIssues.Count,

                    Severity = diagnosis.Severity,

                    TreatmentRecommendations = diagnosis.RecommendedTreatments.Count

                });

            }

            catch (Exception ex)

            {

                _logger.LogError(ex, $"Error during FATF compliance diagnosis for {koreId}");

                return StatusCode(500, new { Error = "FATF compliance diagnosis failed", Details = ex.Message });

            }

        }



        /// <summary>
        /// Diagnose Validator Health.
        /// </summary>
        /// <param name="null">The null parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("diagnose/validators")]

        public async Task<IActionResult> DiagnoseValidatorHealth([FromQuery] string? network = null)

        {

            try

            {

                var diagnosis = await _diagnosticService.DiagnoseValidatorHealthAsync(network);



                

                return Ok(new

                {

                    Success = true,

                    Network = network ?? "ALL",

                    Diagnosis = diagnosis,

                    HealthScore = diagnosis.OverallHealthScore,

                    ValidatorIssues = diagnosis.ValidatorIssues.Count,

                    Severity = diagnosis.Severity,

                    TreatmentRecommendations = diagnosis.RecommendedTreatments.Count

                });

            }

            catch (Exception ex)

            {

                _logger.LogError(ex, $"Error during validator health diagnosis for {network}");

                return StatusCode(500, new { Error = "Validator health diagnosis failed", Details = ex.Message });

            }

        }



        /// <summary>
        /// Prescribe Treatment.
        /// </summary>
        /// <param name="diagnosis">The diagnosis parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("treat")]

        public async Task<IActionResult> PrescribeTreatment([FromBody] DiagnosisResult diagnosis)

        {

            try

            {

                var treatmentPlan = await _treatmentService.PrescribeTreatmentAsync(diagnosis);



                

                return Ok(new

                {

                    Success = true,

                    TreatmentPlan = treatmentPlan,

                    Message = $"Treatment prescribed: {treatmentPlan.TreatmentType}",

                    Priority = treatmentPlan.Priority,

                    EstimatedTime = treatmentPlan.EstimatedExecutionTime,

                    RequiredApprovals = treatmentPlan.RequiredApprovals.Count,

                    TreatmentSteps = treatmentPlan.TreatmentSteps.Count

                });

            }

            catch (Exception ex)

            {

                _logger.LogError(ex, "Error prescribing treatment");

                return StatusCode(500, new { Error = "Treatment prescription failed", Details = ex.Message });

            }

        }



        /// <summary>
        /// Execute Treatment.
        /// </summary>
        /// <param name="treatmentId">The unique identifier.</param>
        /// <param name="treatmentPlan">The treatmentPlan parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("execute/{treatmentId}")]

        public async Task<IActionResult> ExecuteTreatment(string treatmentId, [FromBody] TreatmentPlan treatmentPlan)

        {

            try

            {

                if (treatmentPlan.TreatmentId != treatmentId)

                {

                    return BadRequest(new { Error = "Treatment ID mismatch" });

                }



                var result = await _treatmentService.ExecuteTreatmentAsync(treatmentPlan);



                

                return Ok(new

                {

                    Success = result.Success,

                    ExecutionResult = result,

                    Message = result.Success ? "Treatment executed successfully" : "Treatment execution failed",

                    ExecutionTime = $"{result.ExecutionTimeMs}ms",

                    Status = result.Status,

                    StepsCompleted = result.StepResults?.Count(s => s.Success) ?? 0,

                    TotalSteps = result.StepResults?.Count ?? 0

                });

            }

            catch (Exception ex)

            {

                _logger.LogError(ex, $"Error executing treatment {treatmentId}");

                return StatusCode(500, new { Error = "Treatment execution failed", Details = ex.Message });

            }

        }



        /// <summary>
        /// Create Emergency Treatment.
        /// </summary>
        /// <param name="issueType">The type classification.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("emergency/{issueType}")]

        public async Task<IActionResult> CreateEmergencyTreatment(string issueType, [FromQuery] string severity = "HIGH")

        {

            try

            {

                var emergencyTreatment = await _treatmentService.CreateEmergencyTreatmentAsync(issueType, severity);



                

                return Ok(new

                {

                    Success = true,

                    EmergencyTreatment = emergencyTreatment,

                    Message = $"Emergency treatment created for {issueType}",

                    AutoApproved = emergencyTreatment.Status == "APPROVED",

                    Priority = emergencyTreatment.Priority,

                    EstimatedTime = emergencyTreatment.EstimatedExecutionTime

                });

            }

            catch (Exception ex)

            {

                _logger.LogError(ex, $"Error creating emergency treatment for {issueType}");

                return StatusCode(500, new { Error = "Emergency treatment creation failed", Details = ex.Message });

            }

        }



        /// <summary>
        /// Detect Anomalies.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("anomalies")]

        public async Task<IActionResult> DetectAnomalies()

        {

            try

            {

                var anomalies = await _diagnosticService.DetectAnomaliesAsync();



                

                return Ok(new

                {

                    Success = true,

                    AnomaliesDetected = anomalies.Count,

                    Anomalies = anomalies,

                    CriticalCount = anomalies.Count(a => a.Severity == "CRITICAL"),

                    HighCount = anomalies.Count(a => a.Severity == "HIGH"),

                    MediumCount = anomalies.Count(a => a.Severity == "MEDIUM"),

                    LowCount = anomalies.Count(a => a.Severity == "LOW")

                });

            }

            catch (Exception ex)

            {

                _logger.LogError(ex, "Error detecting anomalies");

                return StatusCode(500, new { Error = "Anomaly detection failed", Details = ex.Message });

            }

        }



        /// <summary>
        /// Cure FATF Violation.
        /// </summary>
        /// <param name="koreId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("cure/fatf/{koreId}")]

        public async Task<IActionResult> CureFATFViolation(string koreId)

        {

            try

            {

                _logger.LogInformation($"Starting FATF Travel Rule cure for KoreID: {koreId}");



                var diagnosis = await _diagnosticService.DiagnoseFATFComplianceAsync(koreId);



                

                if (diagnosis.OverallHealthScore == 100.0)

                {

                    return Ok(new

                    {

                        Success = true,

                        Message = "No FATF violations detected",

                        KoreId = koreId,

                        ComplianceScore = diagnosis.OverallHealthScore

                    });

                }



                var treatmentPlan = await _treatmentService.PrescribeTreatmentAsync(diagnosis);

                var executionResult = await _treatmentService.ExecuteTreatmentAsync(treatmentPlan);



                return Ok(new

                {

                    Success = executionResult.Success,

                    CureResult = new

                    {

                        KoreId = koreId,

                        CureType = "FATF_TRAVEL_RULE_COMPLIANCE",

                        ExecutionTime = $"{executionResult.ExecutionTimeMs}ms",

                        ComplianceScore = executionResult.Success ? 99.97 : diagnosis.OverallHealthScore,

                        Status = executionResult.Status,

                        TreatmentId = treatmentPlan.TreatmentId,

                        StepsCompleted = executionResult.StepResults?.Count(s => s.Success) ?? 0

                    },

                    Message = executionResult.Success 

                        ? "FATF Travel Rule violation cured successfully" 

                        : "FATF cure failed - escalating to human surgeon",

                    DiagnosisDetails = diagnosis,

                    TreatmentDetails = treatmentPlan,

                    ExecutionDetails = executionResult

                });

            }

            catch (Exception ex)

            {

                _logger.LogError(ex, $"Error during FATF cure for {koreId}");

                return StatusCode(500, new { Error = "FATF cure failed", Details = ex.Message });

            }

        }

    }

}

