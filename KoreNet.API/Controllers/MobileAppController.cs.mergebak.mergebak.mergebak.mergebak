using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    public class MobileAppController : ControllerBase
    {
        [HttpGet("latest-apk")]
        [AllowAnonymous]
        public IActionResult GetLatestApk()
        {
            var apkPath = Path.Combine(Directory.GetCurrentDirectory(), "wwwroot", "mobile", "SentinelMobileApp-latest.apk");
<<<<<<< HEAD

=======
            
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
            if (!System.IO.File.Exists(apkPath))
            {
                return NotFound("APK file not found");
            }
<<<<<<< HEAD

=======
            
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
            var fileBytes = System.IO.File.ReadAllBytes(apkPath);
            return File(fileBytes, "application/vnd.android.package-archive", "SentinelMobileApp-latest.apk");
        }

<<<<<<< HEAD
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

=======
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
        [HttpGet("apk-info")]
        [AllowAnonymous]
        public IActionResult GetApkInfo()
        {
            var apkPath = Path.Combine(Directory.GetCurrentDirectory(), "wwwroot", "mobile", "SentinelMobileApp-latest.apk");
<<<<<<< HEAD

=======
            
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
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
<<<<<<< HEAD

        private string ExtractConfiguration(string fileName)
        {
            if (fileName.Contains("Release")) return "release";
            if (fileName.Contains("FullBuild")) return "fullbuild";
            if (fileName.Contains("RestrictedBuild")) return "restrictedbuild";
            if (fileName.Contains("SuperAdmin")) return "superadmin";
            return "latest";
        }
=======
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
    }
}
