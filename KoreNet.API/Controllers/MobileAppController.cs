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
            
            if (!System.IO.File.Exists(apkPath))
            {
                return NotFound("APK file not found");
            }
            
            var fileBytes = System.IO.File.ReadAllBytes(apkPath);
            return File(fileBytes, "application/vnd.android.package-archive", "SentinelMobileApp-latest.apk");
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
    }
}
