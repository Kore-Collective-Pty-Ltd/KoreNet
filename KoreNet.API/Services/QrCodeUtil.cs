using System;
using System.Text;

namespace KoreNet.API.Services
{
    public static class QrCodeUtil
    {
        public static string GenerateSvgDataUri(string url)
        {
            var safe = System.Security.SecurityElement.Escape(url);
            var svg = $"<svg xmlns='http://www.w3.org/2000/svg' width='256' height='256'><rect width='100%' height='100%' fill='white'/><text x='8' y='128' font-size='12' fill='black'>{safe}</text></svg>";
            var bytes = Encoding.UTF8.GetBytes(svg);
            var base64 = Convert.ToBase64String(bytes);
            return $"data:image/svg+xml;base64,{base64}";
        }
    }
}
