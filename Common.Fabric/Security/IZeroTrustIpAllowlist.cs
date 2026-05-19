using System.Collections.Generic;
using System.Net;

namespace Common.Fabric.Security
{
    /// <summary>
    /// Static (config) + dynamic (runtime) IP allowlist for Zero Trust middleware.
    /// </summary>
    public interface IZeroTrustIpAllowlist
    {
        bool IsAllowed(IPAddress? clientIp);

        bool TryRegister(string ipAddress, string? registeredBy, out string message);

        IReadOnlyCollection<string> GetAllowedEntries();
    }

}
