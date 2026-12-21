namespace Common.Fabric.Payments
{
    public class WiseTransferResult
    {
        public string TransferId { get; set; } = "";
        public string Status { get; set; } = "";
        public string KoreId { get; set; } = "";
        public string Mt103PdfPath { get; set; } = "";
        public string Mt103Base64 { get; set; } = "";
    }
}
