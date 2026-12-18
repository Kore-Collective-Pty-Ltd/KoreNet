using Microsoft.AspNetCore.Mvc;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
public class MobileAppController : ControllerBase
{
    private readonly ILogger<MobileAppController> _logger;
    private readonly IWebHostEnvironment _environment;

    public MobileAppController(ILogger<MobileAppController> logger, IWebHostEnvironment environment)
    {
        _logger = logger;
        _environment = environment;
    }

    /// <summary>
    /// Get Latest APK.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("latest-apk")]
    public IActionResult GetLatestAPK()
    {
        try
        {
            var apkDirectory = Path.Combine(_environment.WebRootPath, "mobile");
            Directory.CreateDirectory(apkDirectory);

            var apkFiles = Directory.GetFiles(apkDirectory, "*.apk")
                .OrderByDescending(f => new FileInfo(f).CreationTime)
                .ToList();

            if (!apkFiles.Any())
            {
                return NotFound(new { error = "No APK files available" });
            }

            var latestApk = apkFiles.First();
            var fileName = Path.GetFileName(latestApk);
            var fileInfo = new FileInfo(latestApk);

            return Ok(new
            {
                fileName = fileName,
                downloadUrl = $"/mobile/{fileName}",
                version = ExtractVersionFromFileName(fileName),
                size = fileInfo.Length,
                lastModified = fileInfo.LastWriteTime
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting latest APK");
            return StatusCode(500, new { error = "Failed to get APK info" });
        }
    }

    /// <summary>
    /// Download APK.
    /// </summary>
    /// <param name="fileName">The name value.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("download/{fileName}")]
    public IActionResult DownloadAPK(string fileName)
    {
        try
        {
            var apkPath = Path.Combine(_environment.WebRootPath, "mobile", fileName);
            
            if (!System.IO.File.Exists(apkPath))
            {
                return NotFound(new { error = "APK file not found" });
            }

            var fileBytes = System.IO.File.ReadAllBytes(apkPath);
            return File(fileBytes, "application/vnd.android.package-archive", fileName);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error downloading APK: {FileName}", fileName);
            return StatusCode(500, new { error = "Download failed" });
        }
    }

    private string ExtractVersionFromFileName(string fileName)
    {
        var versionMatch = System.Text.RegularExpressions.Regex.Match(fileName, @"v?(\d+\.\d+\.\d+)");
        return versionMatch.Success ? versionMatch.Groups[1].Value : "1.0.0";
    }
}
