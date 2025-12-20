using System;

namespace Common.Fabric.Payments
{
    public interface ISwiftMapper
    {
        InternalTransfer MapMt103(string mt103);
    }

    /// <summary>
    /// STUB CLASS - FOR DEVELOPMENT/TESTING ONLY
    /// This stub will throw in production environments to prevent accidental use.
    /// </summary>
    public class SwiftMapperStub : ISwiftMapper
    {
        private static void ThrowIfProduction()
        {
            var env = Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT") ?? "Production";
            if (env.Equals("Production", StringComparison.OrdinalIgnoreCase))
            {
                throw new InvalidOperationException("PRODUCTION ERROR: SwiftMapperStub cannot be used in production. Configure a real ISwiftMapper implementation.");
            }
        }

        public InternalTransfer MapMt103(string mt103)
        {
            ThrowIfProduction();
            return new InternalTransfer { Amount = 0m, Currency = "USD", Beneficiary = "", Debtor = "" };
        }
    }

    public class InternalTransfer
    {
        public decimal Amount { get; set; }
        public string Currency { get; set; }
        public string Beneficiary { get; set; }
        public string Debtor { get; set; }
    }
}
