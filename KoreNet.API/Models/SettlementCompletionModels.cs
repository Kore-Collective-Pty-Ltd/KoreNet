using System;
using System.Collections.Generic;

namespace KoreNet.API.Models
{
    public static class SettlementEventNames
    {
        public const string DestinationCreditPosted = "DESTINATION.CREDIT.POSTED";
        public const string RecipientAvailableConfirmed = "RECIPIENT.AVAILABLE.CONFIRMED";
        public const string AntiTamperLocked = "ANTI.TAMPER.LOCKED";
        public const string ReportPackReady = "REPORT.PACK.READY";
        public const string WorkflowDone = "WORKFLOW.DONE";
    }

    public enum ArtifactType
    {
        ReleaseCode,
        DepositSlipPdf,
        PaymentConfirmationPdf,
        SwiftAckJson,
        SwiftAckPdf,
        Pacs002AckJson,
        Pacs002AckPdf,
        ComplianceBundle,
        FullReportPackPdf,
        ReconciliationLogJson,
        TamperLockCertJson
    }

    public enum OrchestrationStatus
    {
        Completed,
        Overridden,
        Pending,
        Failed,
        DryRun
    }

    public record SettlementCompleteRequest(string Uetr, string Pid, bool ForceComplete = false, bool DryRun = false);

    public record ArtifactRecord(string ArtifactId, string Type, string StorageUri, string Hash, string KoreId, DateTimeOffset CreatedAt);

    public record OrchestrationResult(string Status, string KoreId, IReadOnlyList<ArtifactRecord> Artifacts, IReadOnlyList<string> Events, IDictionary<string, string> Meta);

    public record PostPaymentReportResponse(
        string Status,
        string KoreId,
        IReadOnlyList<ArtifactRecord> Artifacts,
        IReadOnlyList<string> Events,
        IDictionary<string, string> Meta,
        string? ConsolidatedPdfUri = null,
        string? ConsolidatedPdfFilename = null
    );
}

using System;
using System.Collections.Generic;

namespace KoreNet.API.Models
{
    public static class SettlementEventNames
    {
        public const string DestinationCreditPosted = "DESTINATION.CREDIT.POSTED";
        public const string RecipientAvailableConfirmed = "RECIPIENT.AVAILABLE.CONFIRMED";
        public const string AntiTamperLocked = "ANTI.TAMPER.LOCKED";
        public const string ReportPackReady = "REPORT.PACK.READY";
        public const string WorkflowDone = "WORKFLOW.DONE";
    }

    public enum ArtifactType
    {
        ReleaseCode,
        DepositSlipPdf,
        PaymentConfirmationPdf,
        SwiftAckJson,
        SwiftAckPdf,
        Pacs002AckJson,
        Pacs002AckPdf,
        ComplianceBundle,
        FullReportPackPdf,
        ReconciliationLogJson,
        TamperLockCertJson
    }

    public enum OrchestrationStatus
    {
        Completed,
        Overridden,
        Pending,
        Failed,
        DryRun
    }

    public record SettlementCompleteRequest(string Uetr, string Pid, bool ForceComplete = false, bool DryRun = false);

    public record ArtifactRecord(string ArtifactId, string Type, string StorageUri, string Hash, string KoreId, DateTimeOffset CreatedAt);

    public record OrchestrationResult(string Status, string KoreId, IReadOnlyList<ArtifactRecord> Artifacts, IReadOnlyList<string> Events, IDictionary<string, string> Meta);
}
