using System;
using System.Collections.Generic;
using Fabric.Data.Entities.Ops;

namespace Fabric.Data.Data.SeedData;

public static class SentinelRuleSeedData
{
    public static List<SentinelRuleEntity> GetSentinelRules()
    {
        return new List<SentinelRuleEntity>
        {
            new SentinelRuleEntity
            {
                Id = Guid.Parse("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"),
                RuleCode = "SLA_BREACH_PROVIDER_ACK",
                RuleName = "Provider ACK SLA Breach",
                RuleDescription = "Escalate when provider ACK SLA is breached",
                RuleCategory = SentinelRuleCategories.SLA_BREACH,
                RuleType = SentinelRuleTypes.SLA_BREACH,
                TriggerEventTypesJson = "[\"TxnSent\"]",
                ConditionExpression = "state == 'SENT' && minutesSinceStateEntry > slaProviderAckMinutes",
                ActionType = SentinelRuleActionTypes.ESCALATE,
                ActionParametersJson = "{\"escalationLevel\": 1, \"reason\": \"Provider ACK SLA breach\"}",
                Priority = 1,
                Severity = "WARNING",
                IsEnabled = true,
                CooldownSeconds = 300,
                MaxExecutionsPerHour = 10,
                NotificationChannelsJson = "[\"teams\"]",
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow
            },
            new SentinelRuleEntity
            {
                Id = Guid.Parse("bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"),
                RuleCode = "SLA_BREACH_BANK_CREDIT",
                RuleName = "Bank Credit SLA Breach",
                RuleDescription = "Escalate when bank credit SLA is breached",
                RuleCategory = SentinelRuleCategories.SLA_BREACH,
                RuleType = SentinelRuleTypes.SLA_BREACH,
                TriggerEventTypesJson = "[\"ProviderAck\"]",
                ConditionExpression = "state == 'PROVIDER_ACKED' && hoursSinceStateEntry > slaBankCreditHours",
                ActionType = SentinelRuleActionTypes.ESCALATE,
                ActionParametersJson = "{\"escalationLevel\": 1, \"reason\": \"Bank credit SLA breach\"}",
                Priority = 1,
                Severity = "WARNING",
                IsEnabled = true,
                CooldownSeconds = 600,
                MaxExecutionsPerHour = 10,
                NotificationChannelsJson = "[\"teams\"]",
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow
            },
            new SentinelRuleEntity
            {
                Id = Guid.Parse("cccccccc-cccc-cccc-cccc-cccccccccccc"),
                RuleCode = "SLA_BREACH_STATEMENT",
                RuleName = "Statement SLA Breach",
                RuleDescription = "Escalate when statement confirmation SLA is breached",
                RuleCategory = SentinelRuleCategories.SLA_BREACH,
                RuleType = SentinelRuleTypes.SLA_BREACH,
                TriggerEventTypesJson = "[\"BankCreditObserved\", \"BankDebitObserved\"]",
                ConditionExpression = "(state == 'BANK_CREDIT_OBSERVED' || state == 'BANK_DEBIT_OBSERVED') && hoursSinceStateEntry > slaStatementHours",
                ActionType = SentinelRuleActionTypes.ESCALATE,
                ActionParametersJson = "{\"escalationLevel\": 1, \"reason\": \"Statement confirmation SLA breach\"}",
                Priority = 1,
                Severity = "WARNING",
                IsEnabled = true,
                CooldownSeconds = 1800,
                MaxExecutionsPerHour = 5,
                NotificationChannelsJson = "[\"teams\", \"email\"]",
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow
            },
            new SentinelRuleEntity
            {
                Id = Guid.Parse("dddddddd-dddd-dddd-dddd-dddddddddddd"),
                RuleCode = "SLA_BREACH_RESOLUTION",
                RuleName = "Resolution SLA Breach",
                RuleDescription = "Escalate when resolution SLA is breached",
                RuleCategory = SentinelRuleCategories.SLA_BREACH,
                RuleType = SentinelRuleTypes.SLA_BREACH,
                TriggerEventTypesJson = "[\"CaseCreated\", \"CaseEscalated\"]",
                ConditionExpression = "state == 'ESCALATED' && hoursSinceStateEntry > slaResolutionHours",
                ActionType = SentinelRuleActionTypes.ESCALATE,
                ActionParametersJson = "{\"escalationLevel\": 2, \"reason\": \"Resolution SLA breach - auto-escalating\"}",
                Priority = 1,
                Severity = "ERROR",
                IsEnabled = true,
                CooldownSeconds = 3600,
                MaxExecutionsPerHour = 3,
                NotificationChannelsJson = "[\"teams\", \"email\", \"sms\"]",
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow
            },
            new SentinelRuleEntity
            {
                Id = Guid.Parse("eeeeeeee-eeee-eeee-eeee-eeeeeeeeeeee"),
                RuleCode = "BANK_CREDIT_NO_INTERNAL",
                RuleName = "Bank Credit Without Internal Post",
                RuleDescription = "Escalate when bank credit observed but no internal posting after 4 hours",
                RuleCategory = SentinelRuleCategories.RECONCILIATION,
                RuleType = SentinelRuleTypes.BANK_CREDIT_NO_INTERNAL,
                TriggerEventTypesJson = "[\"BankCreditObserved\"]",
                ConditionExpression = "state == 'BANK_CREDIT_OBSERVED' && hoursSinceStateEntry > 4 && !internalPosted",
                ActionType = SentinelRuleActionTypes.ESCALATE,
                ActionParametersJson = "{\"escalationLevel\": 2, \"reason\": \"Bank credit observed without internal posting\", \"createCrmCase\": true}",
                Priority = 2,
                Severity = "ERROR",
                IsEnabled = true,
                CooldownSeconds = 1800,
                MaxExecutionsPerHour = 5,
                NotificationChannelsJson = "[\"teams\", \"email\"]",
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow
            },
            new SentinelRuleEntity
            {
                Id = Guid.Parse("ffffffff-ffff-ffff-ffff-ffffffffffff"),
                RuleCode = "INTERNAL_NO_BANK_SIGNAL",
                RuleName = "Internal Settled Without Bank Signal",
                RuleDescription = "Escalate when internal settled but no bank signal received after 24 hours",
                RuleCategory = SentinelRuleCategories.RECONCILIATION,
                RuleType = SentinelRuleTypes.INTERNAL_NO_BANK_SIGNAL,
                TriggerEventTypesJson = "[\"InternalPosted\"]",
                ConditionExpression = "state == 'INTERNAL_POSTED' && hoursSinceStateEntry > 24 && !bankSignalReceived",
                ActionType = SentinelRuleActionTypes.ESCALATE,
                ActionParametersJson = "{\"escalationLevel\": 2, \"reason\": \"Internal settled without bank signal\", \"createCrmCase\": true}",
                Priority = 2,
                Severity = "ERROR",
                IsEnabled = true,
                CooldownSeconds = 3600,
                MaxExecutionsPerHour = 3,
                NotificationChannelsJson = "[\"teams\", \"email\"]",
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow
            },
            new SentinelRuleEntity
            {
                Id = Guid.Parse("11111111-aaaa-bbbb-cccc-dddddddddddd"),
                RuleCode = "BENEFICIARY_CHANGE_FREEZE",
                RuleName = "Beneficiary Change Freeze Request",
                RuleDescription = "Request freeze when beneficiary details changed on high-value transaction",
                RuleCategory = SentinelRuleCategories.COMPLIANCE,
                RuleType = SentinelRuleTypes.BENEFICIARY_CHANGE,
                TriggerEventTypesJson = "[\"BeneficiaryChanged\"]",
                ConditionExpression = "eventType == 'BeneficiaryChanged' && amount > 100000",
                ActionType = SentinelRuleActionTypes.FREEZE_REQUEST,
                ActionParametersJson = "{\"reason\": \"Beneficiary change detected on high-value transaction\", \"requiresDualApproval\": true}",
                Priority = 1,
                Severity = "CRITICAL",
                MinAmount = 100000,
                RequiresApproval = true,
                ApprovalRolesJson = "[\"OPS_LEAD\", \"COMPLIANCE_OFFICER\"]",
                IsEnabled = true,
                CooldownSeconds = 0,
                MaxExecutionsPerHour = 100,
                NotificationChannelsJson = "[\"teams\", \"email\", \"sms\"]",
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow
            },
            new SentinelRuleEntity
            {
                Id = Guid.Parse("22222222-aaaa-bbbb-cccc-dddddddddddd"),
                RuleCode = "NOISE_SUPPRESSION",
                RuleName = "Noise Suppression",
                RuleDescription = "Suppress duplicate events within 5-minute window",
                RuleCategory = SentinelRuleCategories.OPERATIONAL,
                RuleType = SentinelRuleTypes.NOISE_SUPPRESSION,
                TriggerEventTypesJson = "[\"*\"]",
                ConditionExpression = "isDuplicate(eventId, eventType, koreId, correlationId, 300)",
                ActionType = SentinelRuleActionTypes.SUPPRESS,
                ActionParametersJson = "{\"suppressionWindowSeconds\": 300, \"logSuppression\": true}",
                Priority = 0,
                Severity = "DEBUG",
                DedupeWindowSeconds = 300,
                IsEnabled = true,
                CooldownSeconds = 0,
                MaxExecutionsPerHour = 1000,
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow
            },
            new SentinelRuleEntity
            {
                Id = Guid.Parse("33333333-aaaa-bbbb-cccc-dddddddddddd"),
                RuleCode = "MISMATCH_AUTO_ESCALATE",
                RuleName = "Mismatch Auto-Escalate",
                RuleDescription = "Auto-escalate mismatch states after 2 hours",
                RuleCategory = SentinelRuleCategories.RECONCILIATION,
                RuleType = SentinelRuleTypes.PATTERN_MATCH,
                TriggerEventTypesJson = "[\"ReconciliationMismatch\"]",
                ConditionExpression = "state == 'MISMATCH' && hoursSinceStateEntry > 2",
                ActionType = SentinelRuleActionTypes.ESCALATE,
                ActionParametersJson = "{\"escalationLevel\": 2, \"reason\": \"Mismatch unresolved after 2 hours\", \"createCrmCase\": true, \"requestApproval\": true}",
                Priority = 2,
                Severity = "ERROR",
                RequiresApproval = true,
                ApprovalRolesJson = "[\"OPS\", \"COMPLIANCE\"]",
                IsEnabled = true,
                CooldownSeconds = 3600,
                MaxExecutionsPerHour = 5,
                NotificationChannelsJson = "[\"teams\", \"email\"]",
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow
            },
            new SentinelRuleEntity
            {
                Id = Guid.Parse("44444444-aaaa-bbbb-cccc-dddddddddddd"),
                RuleCode = "PROVIDER_NACK_IMMEDIATE",
                RuleName = "Provider NACK Immediate Escalation",
                RuleDescription = "Immediately escalate on provider NACK",
                RuleCategory = SentinelRuleCategories.OPERATIONAL,
                RuleType = SentinelRuleTypes.PATTERN_MATCH,
                TriggerEventTypesJson = "[\"ProviderNack\"]",
                ConditionExpression = "eventType == 'ProviderNack'",
                ActionType = SentinelRuleActionTypes.ESCALATE,
                ActionParametersJson = "{\"escalationLevel\": 1, \"reason\": \"Provider rejected transaction\", \"createCrmCase\": true}",
                Priority = 1,
                Severity = "ERROR",
                IsEnabled = true,
                CooldownSeconds = 0,
                MaxExecutionsPerHour = 100,
                NotificationChannelsJson = "[\"teams\"]",
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow
            }
        };
    }
}
