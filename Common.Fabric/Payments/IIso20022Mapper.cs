using System;

namespace Common.Fabric.Payments
{
    public interface IIso20022Mapper
    {
        InternalTransfer MapPacs008(string xml);
    }

    /// <summary>
    /// STUB CLASS - FOR DEVELOPMENT/TESTING ONLY
    /// This stub will throw in production environments to prevent accidental use.
    /// </summary>
    public class Iso20022MapperStub : IIso20022Mapper
    {
        private static void ThrowIfProduction()
        {
            var env = Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT") ?? "Production";
            if (env.Equals("Production", StringComparison.OrdinalIgnoreCase))
            {
                throw new InvalidOperationException("PRODUCTION ERROR: Iso20022MapperStub cannot be used in production. Configure a real IIso20022Mapper implementation.");
            }
        }

        public InternalTransfer MapPacs008(string xml)
        {
            ThrowIfProduction();
            return new InternalTransfer { Amount = 0m, Currency = "USD", Beneficiary = "", Debtor = "" };
        }
    }
}
