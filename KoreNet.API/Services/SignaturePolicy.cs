using System;
using System.Collections.Generic;
using Microsoft.Extensions.Configuration;

namespace KoreNet.API.Services
{
    public interface ISignaturePolicy
    {
        IReadOnlyList<string> GetSigners(out bool overrideApplied);
    }

    public class SignaturePolicy : ISignaturePolicy
    {
        private static readonly string[] Required = new[]
        {
            "BW Maiden Governor",
            "Kore Society Sovereign DAO Cooperative",
            "General Benjii",
            "Notary Public"
        };

        private readonly IConfiguration _cfg;

        public SignaturePolicy(IConfiguration cfg)
        {
            _cfg = cfg;
        }

        public IReadOnlyList<string> GetSigners(out bool overrideApplied)
        {
            var enabled = (_cfg["SIGNATURE_OVERRIDE_ENABLED"] ?? "false").Trim().ToLowerInvariant() == "true";
            var allowedCsv = (_cfg["SIGNATURE_OVERRIDE_ALLOWED"] ?? "bryan,benjii").ToLowerInvariant();
            overrideApplied = enabled && allowedCsv.Contains("bryan") && allowedCsv.Contains("benjii");
            if (overrideApplied)
                return new[] { "Bryan", "General Benjii" };
            return Required;
        }
    }
}
