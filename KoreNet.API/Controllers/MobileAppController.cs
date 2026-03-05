using Common.Fabric.Services;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Threading.Tasks;
using System.Collections.Generic;
using Microsoft.Extensions.Logging;
using KoreNet.API.Services;
namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    public class MobileAppController : ControllerBase
    {
    private readonly IUniversalLickService _lickService;
    private readonly IUniversalVisibilityService _visibilityService;
    public MobileAppController(IUniversalLickService lickService, IUniversalVisibilityService visibilityService)
    {
        _lickService = lickService;
        _visibilityService = visibilityService;
    }

        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                service = "MobileApp",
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
                service = "MobileApp",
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
                service = "MobileApp",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("latest-apk")]
        [AllowAnonymous]
        public IActionResult GetLatestApk()
        {
            var apkPath = Path.Combine(Directory.GetCurrentDirectory(), "wwwroot", "mobile", "SentinelMobileApp-latest.apk");
            if (!System.IO.File.Exists(apkPath))
            {
                return NotFound("APK file not found");
            }
            var fileBytes = System.IO.File.ReadAllBytes(apkPath);
            return File(fileBytes, "application/vnd.android.package-archive", "SentinelMobileApp-latest.apk");
        }

        [HttpGet("apk/{configuration}")]
        [AllowAnonymous]
        public IActionResult GetApk(string configuration)
        {
            var validConfigurations = new[] { "release", "fullbuild", "restrictedbuild", "superadmin", "latest" };
            if (!validConfigurations.Contains(configuration.ToLower()))
            {
                return BadRequest("Invalid configuration. Valid options: release, fullbuild, restrictedbuild, superadmin, latest");
            }
            var fileName = configuration.ToLower() == "latest"
                ? "SentinelMobileApp-latest.apk"
                : $"SentinelMobile-{configuration}-latest.apk";
            var apkPath = Path.Combine(Directory.GetCurrentDirectory(), "wwwroot", "mobile", fileName);
            if (!System.IO.File.Exists(apkPath))
            {
                return NotFound($"APK file not found: {fileName}");
            }
            var fileBytes = System.IO.File.ReadAllBytes(apkPath);
            return File(fileBytes, "application/vnd.android.package-archive", fileName);
        }

        [HttpGet("apk-versions")]
        [AllowAnonymous]
        public IActionResult GetAvailableVersions()
        {
            var mobileDir = Path.Combine(Directory.GetCurrentDirectory(), "wwwroot", "mobile");
            if (!Directory.Exists(mobileDir))
            {
                return Ok(new { AvailableVersions = new List<object>(), TotalCount = 0 });
            }
            var apkFiles = Directory.GetFiles(mobileDir, "*.apk")
                .Select(f => new FileInfo(f))
                .Select(fi => new
                {
                    FileName = fi.Name,
                    Configuration = ExtractConfiguration(fi.Name),
                    Size = fi.Length,
                    LastModified = fi.LastWriteTime,
                    DownloadUrl = $"/api/mobileapp/apk/{ExtractConfiguration(fi.Name)}"
                })
                .ToList();
            return Ok(new { AvailableVersions = apkFiles, TotalCount = apkFiles.Count });
        }

        [HttpGet("apk-info")]
        [AllowAnonymous]
        public IActionResult GetApkInfo()
        {
            var apkPath = Path.Combine(Directory.GetCurrentDirectory(), "wwwroot", "mobile", "SentinelMobileApp-latest.apk");
            if (!System.IO.File.Exists(apkPath))
            {
                return NotFound("APK file not found");
            }
            var fileInfo = new FileInfo(apkPath);
            return Ok(new
            {
                FileName = "SentinelMobileApp-latest.apk",
                Size = fileInfo.Length,
                LastModified = fileInfo.LastWriteTime,
                DownloadUrl = "/api/mobileapp/latest-apk"
            });
        }

        private string ExtractConfiguration(string fileName)
        {
            if (fileName.Contains("Release")) return "release";
            if (fileName.Contains("FullBuild")) return "fullbuild";
            if (fileName.Contains("RestrictedBuild")) return "restrictedbuild";
            if (fileName.Contains("SuperAdmin")) return "superadmin";
            return "latest";
        }

    }
}
