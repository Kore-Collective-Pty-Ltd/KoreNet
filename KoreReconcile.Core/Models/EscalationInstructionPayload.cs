using System.Text.Json;
using System.Text.Json.Serialization;
using KoreReconcile.Core.Domain;
using System.Security.Cryptography;

namespace KoreReconcile.Core.Models
{
    /// <summary>
    /// Deterministic escalation instruction payload generator.
    /// Produces structured instruction payloads for incidents requiring manual intervention.
    /// </summary>
    public interface IEscalationInstructionGenerator
    {
        EscalationInstructionPayload GeneratePayload(EscalationContext context);
        string SerializePayload(EscalationInstructionPayload payload);
    }

    public class EscalationInstructionGenerator : IEscalationInstructionGenerator
    {
        public EscalationInstructionPayload GeneratePayload(EscalationContext context)
        {
            var payload = new EscalationInstructionPayload
            {
                PayloadId = $"ESC-INST-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}",
                GeneratedAt = DateTime.UtcNow,
                Version = "1.0.0",
                IncidentId = context.IncidentId,
                TransactionId = context.TransactionId,
                Category = context.Category,
                Severity = context.Severity,
                Target = context.Target
            };

            payload.TransactionDetails = new TransactionDetailsSection
            {
                CanonicalUetr = context.CanonicalUetr,
                ObservedUetrVariants = context.ObservedUetrVariants ?? new List<string>(),
                Amount = context.Amount,
                Currency = context.Currency,
                ValueDate = context.ValueDate,
                SenderBankCode = context.SenderBankCode,
                SenderBankName = context.SenderBankName,
                CorrespondentBankCode = context.CorrespondentBankCode,
                CorrespondentBankName = context.CorrespondentBankName,
                BeneficiaryBankCode = context.BeneficiaryBankCode,
                BeneficiaryBankName = context.BeneficiaryBankName,
                BeneficiaryAccountNumber = context.BeneficiaryAccountNumber,
                BeneficiaryName = context.BeneficiaryName,
                OriginatorReference = context.OriginatorReference,
                TransactionReference = context.TransactionReference
            };

            payload.MissingLegDetails = new MissingLegSection
            {
                MissingLegType = context.MissingLegType,
                LastKnownState = context.LastKnownState,
                LastKnownStateTimestamp = context.LastKnownStateTimestamp,
                ExpectedNextState = context.ExpectedNextState,
                SlaDeadline = context.SlaDeadline,
                SlaBreachDuration = context.SlaBreachDuration
            };

            payload.RequestedActions = GenerateRequestedActions(context);
            payload.DuplicateProofStatement = GenerateDuplicateProofStatement(context);
            payload.EvidenceSummary = GenerateEvidenceSummary(context);
            payload.ContactInstructions = GenerateContactInstructions(context);

            return payload;
        }

        public string SerializePayload(EscalationInstructionPayload payload)
        {
            var options = new JsonSerializerOptions
            {
                WriteIndented = true,
                PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
                DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull
            };
            return JsonSerializer.Serialize(payload, options);
        }

        private List<RequestedAction> GenerateRequestedActions(EscalationContext context)
        {
            var actions = new List<RequestedAction>();

            switch (context.Category)
            {
                case IncidentCategories.NOSTRO_NOT_RELEASED:
                    actions.Add(new RequestedAction
                    {
                        ActionId = "ACT-001",
                        Priority = 1,
                        ActionType = "CONFIRM_NOSTRO_DEBIT",
                        Description = "Confirm nostro debit posted and provide MT900/nostro reference",
                        DetailedInstructions = $"Please confirm that the nostro debit for UETR {context.CanonicalUetr} " +
                            $"in the amount of {context.Amount:N2} {context.Currency} has been posted to your nostro account. " +
                            $"Provide the MT900 or nostro ledger reference number as confirmation.",
                        RequiredEvidence = new List<string>
                        {
                            "MT900 message or nostro ledger reference",
                            "Posting timestamp",
                            "Nostro account number debited"
                        },
                        Deadline = context.SlaDeadline?.AddHours(4)
                    });
                    break;

                case IncidentCategories.UETR_MISMATCH:
                case IncidentCategories.UETR_TRUNCATED:
                    actions.Add(new RequestedAction
                    {
                        ActionId = "ACT-002",
                        Priority = 1,
                        ActionType = "REMAP_CANONICAL_UETR",
                        Description = "Remap canonical UETR to settlement leg; reconcile and release",
                        DetailedInstructions = $"The canonical UETR {context.CanonicalUetr} does not match the observed UETR variant(s): " +
                            $"{string.Join(", ", context.ObservedUetrVariants ?? new List<string>())}. " +
                            $"Please remap the canonical 36-character UETR to the settlement leg and release the funds.",
                        RequiredEvidence = new List<string>
                        {
                            "Confirmation of UETR remapping",
                            "Updated gpi status showing canonical UETR",
                            "Settlement leg reference"
                        },
                        Deadline = context.SlaDeadline?.AddHours(4)
                    });
                    actions.Add(new RequestedAction
                    {
                        ActionId = "ACT-003",
                        Priority = 2,
                        ActionType = "PROVIDE_UETR_MAPPING",
                        Description = "Provide canonical UETR mapping and MT900/nostro reference",
                        DetailedInstructions = "Provide documentation showing the mapping between the canonical UETR " +
                            "and any truncated or variant UETRs used in the settlement chain.",
                        RequiredEvidence = new List<string>
                        {
                            "UETR mapping documentation",
                            "MT900/nostro reference",
                            "gpi tracker status"
                        },
                        Deadline = context.SlaDeadline?.AddHours(6)
                    });
                    break;

                case IncidentCategories.CORRESPONDENT_HOLD:
                    actions.Add(new RequestedAction
                    {
                        ActionId = "ACT-004",
                        Priority = 1,
                        ActionType = "IDENTIFY_CORRESPONDENT_HOLD",
                        Description = "Identify correspondent holding funds and manually release onward settlement leg",
                        DetailedInstructions = $"The funds for UETR {context.CanonicalUetr} appear to be held at the correspondent bank. " +
                            $"Please identify which correspondent is holding the funds and manually release the onward settlement leg " +
                            $"to the beneficiary bank {context.BeneficiaryBankName} ({context.BeneficiaryBankCode}).",
                        RequiredEvidence = new List<string>
                        {
                            "Correspondent bank identification",
                            "Hold reason (if any)",
                            "Release confirmation",
                            "Onward settlement reference"
                        },
                        Deadline = context.SlaDeadline?.AddHours(4)
                    });
                    break;

                case IncidentCategories.POSSIBLE_DUPLICATE:
                    actions.Add(new RequestedAction
                    {
                        ActionId = "ACT-005",
                        Priority = 1,
                        ActionType = "VERIFY_DUPLICATE_STATUS",
                        Description = "Verify whether transaction is a duplicate and confirm appropriate action",
                        DetailedInstructions = $"A potential duplicate has been detected for UETR {context.CanonicalUetr}. " +
                            $"Please verify whether this is a genuine duplicate or a legitimate separate transaction. " +
                            $"If duplicate, confirm cancellation. If legitimate, provide differentiation evidence.",
                        RequiredEvidence = new List<string>
                        {
                            "Duplicate verification result",
                            "Original transaction reference (if duplicate)",
                            "Differentiation evidence (if not duplicate)",
                            "Cancellation confirmation (if duplicate)"
                        },
                        Deadline = context.SlaDeadline?.AddHours(2)
                    });
                    break;

                case IncidentCategories.BENEFICIARY_NOT_CREDITED:
                    actions.Add(new RequestedAction
                    {
                        ActionId = "ACT-006",
                        Priority = 1,
                        ActionType = "CONFIRM_BENEFICIARY_CREDIT",
                        Description = "Confirm beneficiary account credit and provide credit reference",
                        DetailedInstructions = $"The beneficiary account {context.BeneficiaryAccountNumber} at {context.BeneficiaryBankName} " +
                            $"has not been credited for UETR {context.CanonicalUetr}. " +
                            $"Please confirm the credit posting and provide the credit reference.",
                        RequiredEvidence = new List<string>
                        {
                            "Credit posting confirmation",
                            "Credit reference number",
                            "Posting timestamp",
                            "Beneficiary account statement excerpt"
                        },
                        Deadline = context.SlaDeadline?.AddHours(2)
                    });
                    break;

                default:
                    actions.Add(new RequestedAction
                    {
                        ActionId = "ACT-000",
                        Priority = 1,
                        ActionType = "INVESTIGATE_AND_RESOLVE",
                        Description = "Investigate the issue and provide resolution",
                        DetailedInstructions = $"Please investigate the issue with UETR {context.CanonicalUetr} " +
                            $"and provide a resolution or status update.",
                        RequiredEvidence = new List<string>
                        {
                            "Investigation findings",
                            "Resolution or status update",
                            "Supporting documentation"
                        },
                        Deadline = context.SlaDeadline?.AddHours(4)
                    });
                    break;
            }

            return actions;
        }

        private DuplicateProofStatement GenerateDuplicateProofStatement(EscalationContext context)
        {
            var statement = new DuplicateProofStatement
            {
                StatementId = $"DPS-{DateTime.UtcNow:yyyyMMddHHmmss}",
                GeneratedAt = DateTime.UtcNow,
                CanonicalUetr = context.CanonicalUetr,
                Amount = context.Amount,
                Currency = context.Currency,
                ValueDate = context.ValueDate
            };

            if (context.DebitObserved)
            {
                statement.DebitStatus = "OBSERVED";
                statement.DebitReference = context.DebitReference;
                statement.DebitTimestamp = context.DebitTimestamp;
                statement.StatementText = $"System shows one debit observed for UETR {context.CanonicalUetr} " +
                    $"in the amount of {context.Amount:N2} {context.Currency} on {context.DebitTimestamp:yyyy-MM-dd HH:mm:ss} UTC. " +
                    $"Debit reference: {context.DebitReference}.";
            }
            else
            {
                statement.DebitStatus = "NOT_OBSERVED";
                statement.StatementText = $"System shows no debit observed for UETR {context.CanonicalUetr} " +
                    $"in the amount of {context.Amount:N2} {context.Currency}.";
            }

            if (context.CreditObserved)
            {
                statement.CreditStatus = "OBSERVED";
                statement.CreditReference = context.CreditReference;
                statement.CreditTimestamp = context.CreditTimestamp;
                statement.StatementText += $" Credit observed at beneficiary on {context.CreditTimestamp:yyyy-MM-dd HH:mm:ss} UTC. " +
                    $"Credit reference: {context.CreditReference}.";
            }
            else
            {
                statement.CreditStatus = "NOT_OBSERVED";
                statement.StatementText += " No credited inbound leg observed at beneficiary.";
            }

            return statement;
        }

        private EvidenceSummary GenerateEvidenceSummary(EscalationContext context)
        {
            return new EvidenceSummary
            {
                TotalEvidenceCount = context.EvidenceItems?.Count ?? 0,
                EvidenceItems = context.EvidenceItems ?? new List<EvidenceItem>(),
                LastEvidenceTimestamp = context.EvidenceItems?.MaxBy(e => e.ObservedAt)?.ObservedAt,
                EvidenceHash = ComputeEvidenceHash(context.EvidenceItems)
            };
        }

        private ContactInstructions GenerateContactInstructions(EscalationContext context)
        {
            return new ContactInstructions
            {
                PrimaryContact = "KoreNet Treasury Operations",
                PrimaryEmail = "treasury.ops@korenet.cloud",
                PrimaryPhone = "+1-800-KORENET",
                EscalationContact = "KoreNet Escalation Desk",
                EscalationEmail = "escalation@korenet.cloud",
                ResponseDeadline = context.SlaDeadline?.AddHours(4),
                ReferenceNumber = context.IncidentId,
                AdditionalNotes = $"Please reference incident ID {context.IncidentId} and UETR {context.CanonicalUetr} in all communications."
            };
        }

        private string ComputeEvidenceHash(List<EvidenceItem>? items)
        {
            if (items == null || items.Count == 0)
            {
                return "NO_EVIDENCE";
            }

            var combined = string.Join("|", items.OrderBy(i => i.ObservedAt).Select(i => $"{i.EvidenceType}:{i.SourceBank}:{i.ObservedAt:O}"));
            var bytes = System.Security.Cryptography.SHA256.HashData(System.Text.Encoding.UTF8.GetBytes(combined));
            return Convert.ToHexString(bytes).ToLowerInvariant();
        }
    }

    public class EscalationContext
    {
        public string IncidentId { get; set; } = string.Empty;
        public long TransactionId { get; set; }
        public string Category { get; set; } = string.Empty;
        public IncidentSeverity Severity { get; set; }
        public EscalationTarget Target { get; set; }

        public string? CanonicalUetr { get; set; }
        public List<string>? ObservedUetrVariants { get; set; }
        public decimal Amount { get; set; }
        public string? Currency { get; set; }
        public DateTime ValueDate { get; set; }
        public string? BeneficiaryKey { get; set; }

        public string? SenderBankCode { get; set; }
        public string? SenderBankName { get; set; }
        public string? CorrespondentBankCode { get; set; }
        public string? CorrespondentBankName { get; set; }
        public string? BeneficiaryBankCode { get; set; }
        public string? BeneficiaryBankName { get; set; }
        public string? BeneficiaryAccountNumber { get; set; }
        public string? BeneficiaryName { get; set; }
        public string? OriginatorReference { get; set; }
        public string? TransactionReference { get; set; }

        public string? CurrentState { get; set; }
        public DateTime? IncidentCreatedAt { get; set; }
        public bool SlaBreached { get; set; }
        public bool AckReceived { get; set; }
        public DateTime? AckTimestamp { get; set; }
        public bool DebitConfirmed { get; set; }
        public string? NostroReference { get; set; }
        public string? Mt900Reference { get; set; }
        public string? GpiStatus { get; set; }
        public DateTime? GpiLastUpdate { get; set; }
        public bool CorrespondentHold { get; set; }
        public string? HoldReason { get; set; }
        public bool InboundVisible { get; set; }
        public DateTime? InboundTimestamp { get; set; }
        public bool CreditPosted { get; set; }

        public LegType MissingLegType { get; set; }
        public string? LastKnownState { get; set; }
        public DateTime? LastKnownStateTimestamp { get; set; }
        public string? ExpectedNextState { get; set; }
        public DateTime? SlaDeadline { get; set; }
        public TimeSpan? SlaBreachDuration { get; set; }

        public bool DebitObserved { get; set; }
        public string? DebitReference { get; set; }
        public DateTime? DebitTimestamp { get; set; }
        public bool CreditObserved { get; set; }
        public string? CreditReference { get; set; }
        public DateTime? CreditTimestamp { get; set; }

        public List<EvidenceItem>? EvidenceItems { get; set; }
    }

    public class EscalationInstructionPayload
    {
        public string PayloadId { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public string Version { get; set; } = string.Empty;
        public string PayloadVersion { get; set; } = "1.0.0";
        public string IncidentId { get; set; } = string.Empty;
        public long TransactionId { get; set; }
        public string Category { get; set; } = string.Empty;
        public IncidentSeverity Severity { get; set; }
        public EscalationTarget Target { get; set; }

        public TransactionDetailsSection? TransactionDetails { get; set; }
        public MissingLegSection? MissingLegDetails { get; set; }
        public List<RequestedAction> RequestedActions { get; set; } = new();
        public DuplicateProofStatement? DuplicateProofStatement { get; set; }
        public EvidenceSummary? EvidenceSummary { get; set; }
        public ContactInstructions? ContactInstructions { get; set; }

        /// <summary>
        /// W7 canonical settlement-truth projection for the transaction this
        /// payload concerns. Populated by producers that can resolve the
        /// payment-truth store (KoreReconcile.Services gRPC + EscalationWorker);
        /// null when unresolved — consumers must treat absent truth as
        /// UNVERIFIED, never as settlement confirmation.
        /// </summary>
        [JsonPropertyName("settlementTruth")]
        public SettlementTruthSection? SettlementTruth { get; set; }
    }

    /// <summary>
    /// Canonical settlement-evidence projection embedded in escalation
    /// instruction payloads. Plain-DTO mirror of the Common.Fabric truth
    /// report (KoreReconcile.Core does not reference Common.Fabric); populated
    /// by the producing service. Evidence classes follow the canonical ladder:
    /// TRANSPORT_ACK &lt; RAIL_SETTLEMENT &lt; DESTINATION_POSTING &lt;
    /// BENEFICIARY_CREDIT &lt; END_TO_END. Debit/credit "OBSERVED" statements
    /// elsewhere in the payload are reconciliation-pipeline observations —
    /// this block states what the canonical evidence store actually holds.
    /// </summary>
    public class SettlementTruthSection
    {
        [JsonPropertyName("canonicalEvidenceClass")]
        public string CanonicalEvidenceClass { get; set; } = "PENDING_EVIDENCE";

        [JsonPropertyName("recordedEvidenceClasses")]
        public List<string> RecordedEvidenceClasses { get; set; } = new();

        [JsonPropertyName("transportAckVerified")]
        public bool TransportAckVerified { get; set; }

        [JsonPropertyName("railSettlementVerified")]
        public bool RailSettlementVerified { get; set; }

        [JsonPropertyName("destinationPostingVerified")]
        public bool DestinationPostingVerified { get; set; }

        [JsonPropertyName("beneficiaryCreditVerified")]
        public bool BeneficiaryCreditVerified { get; set; }

        [JsonPropertyName("endToEndVerified")]
        public bool EndToEndVerified { get; set; }

        [JsonPropertyName("partialOutcome")]
        public bool PartialOutcome { get; set; }

        [JsonPropertyName("settlementTruthStoreAvailable")]
        public bool SettlementTruthStoreAvailable { get; set; }

        [JsonPropertyName("settlementTruthNote")]
        public string? SettlementTruthNote { get; set; }
    }

    public class TransactionDetailsSection
    {
        public string? CanonicalUetr { get; set; }
        public List<string> ObservedUetrVariants { get; set; } = new();
        public decimal Amount { get; set; }
        public string? Currency { get; set; }
        public DateTime ValueDate { get; set; }
        public string? SenderBankCode { get; set; }
        public string? SenderBankName { get; set; }
        public string? CorrespondentBankCode { get; set; }
        public string? CorrespondentBankName { get; set; }
        public string? BeneficiaryBankCode { get; set; }
        public string? BeneficiaryBankName { get; set; }
        public string? BeneficiaryAccountNumber { get; set; }
        public string? BeneficiaryName { get; set; }
        public string? OriginatorReference { get; set; }
        public string? TransactionReference { get; set; }
    }

    public class MissingLegSection
    {
        public LegType MissingLegType { get; set; }
        public string? LastKnownState { get; set; }
        public DateTime? LastKnownStateTimestamp { get; set; }
        public string? ExpectedNextState { get; set; }
        public DateTime? SlaDeadline { get; set; }
        public TimeSpan? SlaBreachDuration { get; set; }
    }

    public class RequestedAction
    {
        public string ActionId { get; set; } = string.Empty;
        public int Priority { get; set; }
        public string ActionType { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string DetailedInstructions { get; set; } = string.Empty;
        public string Instructions { get; set; } = string.Empty;
        public List<string> RequiredEvidence { get; set; } = new();
        public DateTime? Deadline { get; set; }
    }

    public class DuplicateProofStatement
    {
        public string StatementId { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public string? CanonicalUetr { get; set; }
        public decimal Amount { get; set; }
        public string? Currency { get; set; }
        public DateTime ValueDate { get; set; }
        public string DebitStatus { get; set; } = string.Empty;
        public string? DebitReference { get; set; }
        public DateTime? DebitTimestamp { get; set; }
        public string CreditStatus { get; set; } = string.Empty;
        public string? CreditReference { get; set; }
        public DateTime? CreditTimestamp { get; set; }
        public string StatementText { get; set; } = string.Empty;
    }

    public class EvidenceSummary
    {
        public int TotalEvidenceCount { get; set; }
        public List<EvidenceItem> EvidenceItems { get; set; } = new();
        public DateTime? LastEvidenceTimestamp { get; set; }
        public string EvidenceHash { get; set; } = string.Empty;
    }

    public class EvidenceItem
    {
        public string EvidenceId { get; set; } = string.Empty;
        public string EvidenceType { get; set; } = string.Empty;
        public string SourceType { get; set; } = string.Empty;
        public string SourceBank { get; set; } = string.Empty;
        public DateTime ObservedAt { get; set; }
        public string? Reference { get; set; }
        public string? Summary { get; set; }
        public string? ParsedUetr { get; set; }
        public decimal? ParsedAmount { get; set; }
        public string? ParsedCurrency { get; set; }
    }

    public class ContactInstructions
    {
        public string PrimaryContact { get; set; } = string.Empty;
        public string PrimaryEmail { get; set; } = string.Empty;
        public string? PrimaryPhone { get; set; }
        public string EscalationContact { get; set; } = string.Empty;
        public string EscalationEmail { get; set; } = string.Empty;
        public DateTime? ResponseDeadline { get; set; }
        public string ReferenceNumber { get; set; } = string.Empty;
        public string? AdditionalNotes { get; set; }
    }
}
