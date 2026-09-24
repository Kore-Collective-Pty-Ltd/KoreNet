namespace Common.Fabric.Configuration
{
    public class GlobalOperationsSequenceConfig
    {
        public const string SectionName = "GlobalOperationsSequence";

        public bool Enabled { get; set; } = true;
        public bool EnforceOrder { get; set; } = true;
        public List<OperationStep> Steps { get; set; } = new();
    }

    public class OperationStep
    {
        public string Name { get; set; } = string.Empty;
        public int Order { get; set; }
        public string Service { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
    }
}
