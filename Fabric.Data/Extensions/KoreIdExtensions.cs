using System;
using System.Threading.Tasks;
using Common.Fabric.Services;
using Fabric.Data.Data.Models;
using Fabric.Data.Services;

namespace Fabric.Data.Extensions
{
    public static class KoreIdExtensions
    {
        public static async Task<Guid> ToGuidAsync(this string koreId, IKoreGuidRegistryService registryService)
        {
            var mapping = await registryService.GetByDisplayIdAsync(koreId);
            return mapping?.FullGuid ?? Guid.Empty;
        }

        public static async Task<string> ToKoreIdAsync(this Guid guid, IKoreGuidRegistryService registryService, IKoreIdService koreIdService)
        {
            var mapping = await registryService.GetByGuidAsync(guid);
            return mapping?.DisplayId ?? koreIdService.GenerateEntityKoreId();
        }

        public static bool IsValidKoreId(this string value)
        {
            if (string.IsNullOrWhiteSpace(value) || value.Length != 34)
                return false;

            var pdfPattern = @"^[0-9]{6}[0-9a-f]{2}/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$";
            return System.Text.RegularExpressions.Regex.IsMatch(value, pdfPattern);
        }
    }
}
