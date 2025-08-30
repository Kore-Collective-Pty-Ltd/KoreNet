namespace Common.Fabric.Payments
{
    public interface ISwiftMapper
    {
        InternalTransfer MapMt103(string mt103);
    }

    public class SwiftMapperStub : ISwiftMapper
    {
        public InternalTransfer MapMt103(string mt103)
        {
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
