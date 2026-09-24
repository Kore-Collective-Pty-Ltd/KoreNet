using System;
using System.IO;

namespace KoreNet.API.Services
{
    public interface IBrandAssets
    {
        string? GetLogoDataUri();
        string? GetCallFlowDataUri();
        string? GetVerifyFlowDataUri();
    }

    public sealed class BrandAssets : IBrandAssets
    {
        private static string? ToDataUri(string path, string mime)
        {
            if (!File.Exists(path)) return null;
            var bytes = File.ReadAllBytes(path);
            var b64 = Convert.ToBase64String(bytes);
            return $"data:{mime};base64,{b64}";
        }

        public string? GetLogoDataUri()
        {
            var png = Path.Combine(AppContext.BaseDirectory, "Assets", "logo_kore_collective.png");
            var svg = Path.Combine(AppContext.BaseDirectory, "Assets", "logo_kore_collective.svg");
            return ToDataUri(png, "image/png") ?? ToDataUri(svg, "image/svg+xml");
        }

        public string? GetCallFlowDataUri()
        {
            var png = Path.Combine(AppContext.BaseDirectory, "Assets", "guides", "call_flow.png");
            var svg = Path.Combine(AppContext.BaseDirectory, "Assets", "guides", "call_flow.svg");
            return ToDataUri(png, "image/png") ?? ToDataUri(svg, "image/svg+xml");
        }

        public string? GetVerifyFlowDataUri()
        {
            var png = Path.Combine(AppContext.BaseDirectory, "Assets", "guides", "verification_flow.png");
            var svg = Path.Combine(AppContext.BaseDirectory, "Assets", "guides", "verification_flow.svg");
            return ToDataUri(png, "image/png") ?? ToDataUri(svg, "image/svg+xml");
        }
    }
}
