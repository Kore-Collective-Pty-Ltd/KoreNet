-- 20261213_ops_snakecase_alignment.sql
-- Renames the four PascalCase ops tables to the snake_case convention already
-- used by every other ops table and by the EF entity layer (verified: all
-- entity-declared columns exist live as PascalCase counterparts; indexes
-- survive sp_rename by column_id; tables hold 1-6 rows).
-- txn_state.uetr additionally converts nvarchar->uniqueidentifier after
-- normalizing the one 32-hex value to canonical dashed GUID form.
-- Idempotent: every rename guarded by old-exists + new-absent.

IF COL_LENGTH('ops.txn_state','KoreId') IS NOT NULL AND COL_LENGTH('ops.txn_state','kore_id') IS NULL
    EXEC sp_rename 'ops.txn_state.KoreId','kore_id','COLUMN';
IF COL_LENGTH('ops.txn_state','CorrelationId') IS NOT NULL AND COL_LENGTH('ops.txn_state','correlation_id') IS NULL
    EXEC sp_rename 'ops.txn_state.CorrelationId','correlation_id','COLUMN';
IF COL_LENGTH('ops.txn_state','CurrentState') IS NOT NULL AND COL_LENGTH('ops.txn_state','current_state') IS NULL
    EXEC sp_rename 'ops.txn_state.CurrentState','current_state','COLUMN';
IF COL_LENGTH('ops.txn_state','PreviousState') IS NOT NULL AND COL_LENGTH('ops.txn_state','previous_state') IS NULL
    EXEC sp_rename 'ops.txn_state.PreviousState','previous_state','COLUMN';
IF COL_LENGTH('ops.txn_state','TransactionId') IS NOT NULL AND COL_LENGTH('ops.txn_state','transaction_id') IS NULL
    EXEC sp_rename 'ops.txn_state.TransactionId','transaction_id','COLUMN';
IF COL_LENGTH('ops.txn_state','ProviderId') IS NOT NULL AND COL_LENGTH('ops.txn_state','provider_id') IS NULL
    EXEC sp_rename 'ops.txn_state.ProviderId','provider_id','COLUMN';
IF COL_LENGTH('ops.txn_state','BankCode') IS NOT NULL AND COL_LENGTH('ops.txn_state','bank_code') IS NULL
    EXEC sp_rename 'ops.txn_state.BankCode','bank_code','COLUMN';
IF COL_LENGTH('ops.txn_state','BeneficiaryId') IS NOT NULL AND COL_LENGTH('ops.txn_state','beneficiary_id') IS NULL
    EXEC sp_rename 'ops.txn_state.BeneficiaryId','beneficiary_id','COLUMN';
IF COL_LENGTH('ops.txn_state','SourceVaultId') IS NOT NULL AND COL_LENGTH('ops.txn_state','source_vault_id') IS NULL
    EXEC sp_rename 'ops.txn_state.SourceVaultId','source_vault_id','COLUMN';
IF COL_LENGTH('ops.txn_state','CaseId') IS NOT NULL AND COL_LENGTH('ops.txn_state','case_id') IS NULL
    EXEC sp_rename 'ops.txn_state.CaseId','case_id','COLUMN';
IF COL_LENGTH('ops.txn_state','FreezeId') IS NOT NULL AND COL_LENGTH('ops.txn_state','freeze_id') IS NULL
    EXEC sp_rename 'ops.txn_state.FreezeId','freeze_id','COLUMN';
IF COL_LENGTH('ops.txn_state','SlaBreached') IS NOT NULL AND COL_LENGTH('ops.txn_state','sla_breached') IS NULL
    EXEC sp_rename 'ops.txn_state.SlaBreached','sla_breached','COLUMN';
IF COL_LENGTH('ops.txn_state','EscalationLevel') IS NOT NULL AND COL_LENGTH('ops.txn_state','escalation_level') IS NULL
    EXEC sp_rename 'ops.txn_state.EscalationLevel','escalation_level','COLUMN';
IF COL_LENGTH('ops.txn_state','MetadataJson') IS NOT NULL AND COL_LENGTH('ops.txn_state','metadata_json') IS NULL
    EXEC sp_rename 'ops.txn_state.MetadataJson','metadata_json','COLUMN';
IF COL_LENGTH('ops.txn_state','CreatedAt') IS NOT NULL AND COL_LENGTH('ops.txn_state','created_at') IS NULL
    EXEC sp_rename 'ops.txn_state.CreatedAt','created_at','COLUMN';
IF COL_LENGTH('ops.txn_state','UpdatedAt') IS NOT NULL AND COL_LENGTH('ops.txn_state','updated_at') IS NULL
    EXEC sp_rename 'ops.txn_state.UpdatedAt','updated_at','COLUMN';
IF COL_LENGTH('ops.txn_state','StateEnteredAt') IS NOT NULL AND COL_LENGTH('ops.txn_state','state_entered_at') IS NULL
    EXEC sp_rename 'ops.txn_state.StateEnteredAt','state_entered_at','COLUMN';
IF COL_LENGTH('ops.txn_state','StateExitedAt') IS NOT NULL AND COL_LENGTH('ops.txn_state','state_exited_at') IS NULL
    EXEC sp_rename 'ops.txn_state.StateExitedAt','state_exited_at','COLUMN';
IF COL_LENGTH('ops.txn_state','ProviderReference') IS NOT NULL AND COL_LENGTH('ops.txn_state','provider_reference') IS NULL
    EXEC sp_rename 'ops.txn_state.ProviderReference','provider_reference','COLUMN';
IF COL_LENGTH('ops.txn_state','BankReference') IS NOT NULL AND COL_LENGTH('ops.txn_state','bank_reference') IS NULL
    EXEC sp_rename 'ops.txn_state.BankReference','bank_reference','COLUMN';
IF COL_LENGTH('ops.txn_state','BeneficiaryName') IS NOT NULL AND COL_LENGTH('ops.txn_state','beneficiary_name') IS NULL
    EXEC sp_rename 'ops.txn_state.BeneficiaryName','beneficiary_name','COLUMN';
IF COL_LENGTH('ops.txn_state','SlaDeadlineProviderAck') IS NOT NULL AND COL_LENGTH('ops.txn_state','sla_deadline_provider_ack') IS NULL
    EXEC sp_rename 'ops.txn_state.SlaDeadlineProviderAck','sla_deadline_provider_ack','COLUMN';
IF COL_LENGTH('ops.txn_state','SlaDeadlineBankCredit') IS NOT NULL AND COL_LENGTH('ops.txn_state','sla_deadline_bank_credit') IS NULL
    EXEC sp_rename 'ops.txn_state.SlaDeadlineBankCredit','sla_deadline_bank_credit','COLUMN';
IF COL_LENGTH('ops.txn_state','SlaDeadlineStatement') IS NOT NULL AND COL_LENGTH('ops.txn_state','sla_deadline_statement') IS NULL
    EXEC sp_rename 'ops.txn_state.SlaDeadlineStatement','sla_deadline_statement','COLUMN';
IF COL_LENGTH('ops.txn_state','SlaDeadlineResolution') IS NOT NULL AND COL_LENGTH('ops.txn_state','sla_deadline_resolution') IS NULL
    EXEC sp_rename 'ops.txn_state.SlaDeadlineResolution','sla_deadline_resolution','COLUMN';
IF COL_LENGTH('ops.txn_state','SlaBreachType') IS NOT NULL AND COL_LENGTH('ops.txn_state','sla_breach_type') IS NULL
    EXEC sp_rename 'ops.txn_state.SlaBreachType','sla_breach_type','COLUMN';
IF COL_LENGTH('ops.txn_state','SlaBreachedAt') IS NOT NULL AND COL_LENGTH('ops.txn_state','sla_breached_at') IS NULL
    EXEC sp_rename 'ops.txn_state.SlaBreachedAt','sla_breached_at','COLUMN';
IF COL_LENGTH('ops.txn_state','KillSwitchId') IS NOT NULL AND COL_LENGTH('ops.txn_state','kill_switch_id') IS NULL
    EXEC sp_rename 'ops.txn_state.KillSwitchId','kill_switch_id','COLUMN';
IF COL_LENGTH('ops.txn_state','MismatchId') IS NOT NULL AND COL_LENGTH('ops.txn_state','mismatch_id') IS NULL
    EXEC sp_rename 'ops.txn_state.MismatchId','mismatch_id','COLUMN';
IF COL_LENGTH('ops.txn_state','EvidencePackId') IS NOT NULL AND COL_LENGTH('ops.txn_state','evidence_pack_id') IS NULL
    EXEC sp_rename 'ops.txn_state.EvidencePackId','evidence_pack_id','COLUMN';
IF COL_LENGTH('ops.txn_state','LastEventId') IS NOT NULL AND COL_LENGTH('ops.txn_state','last_event_id') IS NULL
    EXEC sp_rename 'ops.txn_state.LastEventId','last_event_id','COLUMN';
IF COL_LENGTH('ops.txn_state','LastEventType') IS NOT NULL AND COL_LENGTH('ops.txn_state','last_event_type') IS NULL
    EXEC sp_rename 'ops.txn_state.LastEventType','last_event_type','COLUMN';
IF COL_LENGTH('ops.txn_state','LastEventAt') IS NOT NULL AND COL_LENGTH('ops.txn_state','last_event_at') IS NULL
    EXEC sp_rename 'ops.txn_state.LastEventAt','last_event_at','COLUMN';
IF COL_LENGTH('ops.txn_state','TransitionCount') IS NOT NULL AND COL_LENGTH('ops.txn_state','transition_count') IS NULL
    EXEC sp_rename 'ops.txn_state.TransitionCount','transition_count','COLUMN';
IF COL_LENGTH('ops.txn_state','CreatedBy') IS NOT NULL AND COL_LENGTH('ops.txn_state','created_by') IS NULL
    EXEC sp_rename 'ops.txn_state.CreatedBy','created_by','COLUMN';
IF COL_LENGTH('ops.txn_state','UpdatedBy') IS NOT NULL AND COL_LENGTH('ops.txn_state','updated_by') IS NULL
    EXEC sp_rename 'ops.txn_state.UpdatedBy','updated_by','COLUMN';
IF COL_LENGTH('ops.txn_state','RowVersion') IS NOT NULL AND COL_LENGTH('ops.txn_state','row_version') IS NULL
    EXEC sp_rename 'ops.txn_state.RowVersion','row_version','COLUMN';
IF COL_LENGTH('ops.txn_state','TargetVaultId') IS NOT NULL AND COL_LENGTH('ops.txn_state','target_vault_id') IS NULL
    EXEC sp_rename 'ops.txn_state.TargetVaultId','target_vault_id','COLUMN';
IF COL_LENGTH('ops.txn_state','SlaDeadlineUtc') IS NOT NULL AND COL_LENGTH('ops.txn_state','sla_deadline_utc') IS NULL
    EXEC sp_rename 'ops.txn_state.SlaDeadlineUtc','sla_deadline_utc','COLUMN';
GO
IF COL_LENGTH('ops.txn_state_history','TxnStateId') IS NOT NULL AND COL_LENGTH('ops.txn_state_history','txn_state_id') IS NULL
    EXEC sp_rename 'ops.txn_state_history.TxnStateId','txn_state_id','COLUMN';
IF COL_LENGTH('ops.txn_state_history','KoreId') IS NOT NULL AND COL_LENGTH('ops.txn_state_history','kore_id') IS NULL
    EXEC sp_rename 'ops.txn_state_history.KoreId','kore_id','COLUMN';
IF COL_LENGTH('ops.txn_state_history','CorrelationId') IS NOT NULL AND COL_LENGTH('ops.txn_state_history','correlation_id') IS NULL
    EXEC sp_rename 'ops.txn_state_history.CorrelationId','correlation_id','COLUMN';
IF COL_LENGTH('ops.txn_state_history','FromState') IS NOT NULL AND COL_LENGTH('ops.txn_state_history','from_state') IS NULL
    EXEC sp_rename 'ops.txn_state_history.FromState','from_state','COLUMN';
IF COL_LENGTH('ops.txn_state_history','ToState') IS NOT NULL AND COL_LENGTH('ops.txn_state_history','to_state') IS NULL
    EXEC sp_rename 'ops.txn_state_history.ToState','to_state','COLUMN';
IF COL_LENGTH('ops.txn_state_history','TriggerEventType') IS NOT NULL AND COL_LENGTH('ops.txn_state_history','trigger_event_type') IS NULL
    EXEC sp_rename 'ops.txn_state_history.TriggerEventType','trigger_event_type','COLUMN';
IF COL_LENGTH('ops.txn_state_history','TriggerEventId') IS NOT NULL AND COL_LENGTH('ops.txn_state_history','trigger_event_id') IS NULL
    EXEC sp_rename 'ops.txn_state_history.TriggerEventId','trigger_event_id','COLUMN';
IF COL_LENGTH('ops.txn_state_history','TransitionAt') IS NOT NULL AND COL_LENGTH('ops.txn_state_history','transition_at') IS NULL
    EXEC sp_rename 'ops.txn_state_history.TransitionAt','transition_at','COLUMN';
IF COL_LENGTH('ops.txn_state_history','IsValidTransition') IS NOT NULL AND COL_LENGTH('ops.txn_state_history','is_valid_transition') IS NULL
    EXEC sp_rename 'ops.txn_state_history.IsValidTransition','is_valid_transition','COLUMN';
IF COL_LENGTH('ops.txn_state_history','RejectionReason') IS NOT NULL AND COL_LENGTH('ops.txn_state_history','rejection_reason') IS NULL
    EXEC sp_rename 'ops.txn_state_history.RejectionReason','rejection_reason','COLUMN';
IF COL_LENGTH('ops.txn_state_history','RuleId') IS NOT NULL AND COL_LENGTH('ops.txn_state_history','rule_id') IS NULL
    EXEC sp_rename 'ops.txn_state_history.RuleId','rule_id','COLUMN';
IF COL_LENGTH('ops.txn_state_history','SnapshotJson') IS NOT NULL AND COL_LENGTH('ops.txn_state_history','snapshot_json') IS NULL
    EXEC sp_rename 'ops.txn_state_history.SnapshotJson','snapshot_json','COLUMN';
IF COL_LENGTH('ops.txn_state_history','MetadataJson') IS NOT NULL AND COL_LENGTH('ops.txn_state_history','metadata_json') IS NULL
    EXEC sp_rename 'ops.txn_state_history.MetadataJson','metadata_json','COLUMN';
IF COL_LENGTH('ops.txn_state_history','CreatedAt') IS NOT NULL AND COL_LENGTH('ops.txn_state_history','created_at') IS NULL
    EXEC sp_rename 'ops.txn_state_history.CreatedAt','created_at','COLUMN';
IF COL_LENGTH('ops.txn_state_history','TransitionDurationMs') IS NOT NULL AND COL_LENGTH('ops.txn_state_history','transition_duration_ms') IS NULL
    EXEC sp_rename 'ops.txn_state_history.TransitionDurationMs','transition_duration_ms','COLUMN';
IF COL_LENGTH('ops.txn_state_history','SlaStatusAtTransition') IS NOT NULL AND COL_LENGTH('ops.txn_state_history','sla_status_at_transition') IS NULL
    EXEC sp_rename 'ops.txn_state_history.SlaStatusAtTransition','sla_status_at_transition','COLUMN';
IF COL_LENGTH('ops.txn_state_history','EscalationLevelAtTransition') IS NOT NULL AND COL_LENGTH('ops.txn_state_history','escalation_level_at_transition') IS NULL
    EXEC sp_rename 'ops.txn_state_history.EscalationLevelAtTransition','escalation_level_at_transition','COLUMN';
IF COL_LENGTH('ops.txn_state_history','TriggeredBySystem') IS NOT NULL AND COL_LENGTH('ops.txn_state_history','triggered_by_system') IS NULL
    EXEC sp_rename 'ops.txn_state_history.TriggeredBySystem','triggered_by_system','COLUMN';
IF COL_LENGTH('ops.txn_state_history','TriggeredByComponent') IS NOT NULL AND COL_LENGTH('ops.txn_state_history','triggered_by_component') IS NULL
    EXEC sp_rename 'ops.txn_state_history.TriggeredByComponent','triggered_by_component','COLUMN';
IF COL_LENGTH('ops.txn_state_history','TriggeredByUser') IS NOT NULL AND COL_LENGTH('ops.txn_state_history','triggered_by_user') IS NULL
    EXEC sp_rename 'ops.txn_state_history.TriggeredByUser','triggered_by_user','COLUMN';
IF COL_LENGTH('ops.txn_state_history','RuleName') IS NOT NULL AND COL_LENGTH('ops.txn_state_history','rule_name') IS NULL
    EXEC sp_rename 'ops.txn_state_history.RuleName','rule_name','COLUMN';
IF COL_LENGTH('ops.txn_state_history','ActorId') IS NOT NULL AND COL_LENGTH('ops.txn_state_history','actor_id') IS NULL
    EXEC sp_rename 'ops.txn_state_history.ActorId','actor_id','COLUMN';
IF COL_LENGTH('ops.txn_state_history','ActorType') IS NOT NULL AND COL_LENGTH('ops.txn_state_history','actor_type') IS NULL
    EXEC sp_rename 'ops.txn_state_history.ActorType','actor_type','COLUMN';
GO
IF COL_LENGTH('ops.sentinel_rule','RuleCode') IS NOT NULL AND COL_LENGTH('ops.sentinel_rule','rule_code') IS NULL
    EXEC sp_rename 'ops.sentinel_rule.RuleCode','rule_code','COLUMN';
IF COL_LENGTH('ops.sentinel_rule','RuleName') IS NOT NULL AND COL_LENGTH('ops.sentinel_rule','rule_name') IS NULL
    EXEC sp_rename 'ops.sentinel_rule.RuleName','rule_name','COLUMN';
IF COL_LENGTH('ops.sentinel_rule','RuleCategory') IS NOT NULL AND COL_LENGTH('ops.sentinel_rule','rule_category') IS NULL
    EXEC sp_rename 'ops.sentinel_rule.RuleCategory','rule_category','COLUMN';
IF COL_LENGTH('ops.sentinel_rule','RuleType') IS NOT NULL AND COL_LENGTH('ops.sentinel_rule','rule_type') IS NULL
    EXEC sp_rename 'ops.sentinel_rule.RuleType','rule_type','COLUMN';
IF COL_LENGTH('ops.sentinel_rule','TriggerEventTypesJson') IS NOT NULL AND COL_LENGTH('ops.sentinel_rule','trigger_event_types_json') IS NULL
    EXEC sp_rename 'ops.sentinel_rule.TriggerEventTypesJson','trigger_event_types_json','COLUMN';
IF COL_LENGTH('ops.sentinel_rule','ConditionExpression') IS NOT NULL AND COL_LENGTH('ops.sentinel_rule','condition_expression') IS NULL
    EXEC sp_rename 'ops.sentinel_rule.ConditionExpression','condition_expression','COLUMN';
IF COL_LENGTH('ops.sentinel_rule','ConditionParametersJson') IS NOT NULL AND COL_LENGTH('ops.sentinel_rule','condition_parameters_json') IS NULL
    EXEC sp_rename 'ops.sentinel_rule.ConditionParametersJson','condition_parameters_json','COLUMN';
IF COL_LENGTH('ops.sentinel_rule','ActionType') IS NOT NULL AND COL_LENGTH('ops.sentinel_rule','action_type') IS NULL
    EXEC sp_rename 'ops.sentinel_rule.ActionType','action_type','COLUMN';
IF COL_LENGTH('ops.sentinel_rule','ActionParametersJson') IS NOT NULL AND COL_LENGTH('ops.sentinel_rule','action_parameters_json') IS NULL
    EXEC sp_rename 'ops.sentinel_rule.ActionParametersJson','action_parameters_json','COLUMN';
IF COL_LENGTH('ops.sentinel_rule','BankCodesJson') IS NOT NULL AND COL_LENGTH('ops.sentinel_rule','bank_codes_json') IS NULL
    EXEC sp_rename 'ops.sentinel_rule.BankCodesJson','bank_codes_json','COLUMN';
IF COL_LENGTH('ops.sentinel_rule','ProviderIdsJson') IS NOT NULL AND COL_LENGTH('ops.sentinel_rule','provider_ids_json') IS NULL
    EXEC sp_rename 'ops.sentinel_rule.ProviderIdsJson','provider_ids_json','COLUMN';
IF COL_LENGTH('ops.sentinel_rule','CurrenciesJson') IS NOT NULL AND COL_LENGTH('ops.sentinel_rule','currencies_json') IS NULL
    EXEC sp_rename 'ops.sentinel_rule.CurrenciesJson','currencies_json','COLUMN';
IF COL_LENGTH('ops.sentinel_rule','MinAmount') IS NOT NULL AND COL_LENGTH('ops.sentinel_rule','min_amount') IS NULL
    EXEC sp_rename 'ops.sentinel_rule.MinAmount','min_amount','COLUMN';
IF COL_LENGTH('ops.sentinel_rule','MaxAmount') IS NOT NULL AND COL_LENGTH('ops.sentinel_rule','max_amount') IS NULL
    EXEC sp_rename 'ops.sentinel_rule.MaxAmount','max_amount','COLUMN';
IF COL_LENGTH('ops.sentinel_rule','RequiresApproval') IS NOT NULL AND COL_LENGTH('ops.sentinel_rule','requires_approval') IS NULL
    EXEC sp_rename 'ops.sentinel_rule.RequiresApproval','requires_approval','COLUMN';
IF COL_LENGTH('ops.sentinel_rule','ApprovalRolesJson') IS NOT NULL AND COL_LENGTH('ops.sentinel_rule','approval_roles_json') IS NULL
    EXEC sp_rename 'ops.sentinel_rule.ApprovalRolesJson','approval_roles_json','COLUMN';
IF COL_LENGTH('ops.sentinel_rule','NotificationChannelsJson') IS NOT NULL AND COL_LENGTH('ops.sentinel_rule','notification_channels_json') IS NULL
    EXEC sp_rename 'ops.sentinel_rule.NotificationChannelsJson','notification_channels_json','COLUMN';
IF COL_LENGTH('ops.sentinel_rule','IsEnabled') IS NOT NULL AND COL_LENGTH('ops.sentinel_rule','is_enabled') IS NULL
    EXEC sp_rename 'ops.sentinel_rule.IsEnabled','is_enabled','COLUMN';
IF COL_LENGTH('ops.sentinel_rule','EffectiveFrom') IS NOT NULL AND COL_LENGTH('ops.sentinel_rule','effective_from') IS NULL
    EXEC sp_rename 'ops.sentinel_rule.EffectiveFrom','effective_from','COLUMN';
IF COL_LENGTH('ops.sentinel_rule','EffectiveUntil') IS NOT NULL AND COL_LENGTH('ops.sentinel_rule','effective_until') IS NULL
    EXEC sp_rename 'ops.sentinel_rule.EffectiveUntil','effective_until','COLUMN';
IF COL_LENGTH('ops.sentinel_rule','MetadataJson') IS NOT NULL AND COL_LENGTH('ops.sentinel_rule','metadata_json') IS NULL
    EXEC sp_rename 'ops.sentinel_rule.MetadataJson','metadata_json','COLUMN';
IF COL_LENGTH('ops.sentinel_rule','CreatedAt') IS NOT NULL AND COL_LENGTH('ops.sentinel_rule','created_at') IS NULL
    EXEC sp_rename 'ops.sentinel_rule.CreatedAt','created_at','COLUMN';
IF COL_LENGTH('ops.sentinel_rule','CreatedBy') IS NOT NULL AND COL_LENGTH('ops.sentinel_rule','created_by') IS NULL
    EXEC sp_rename 'ops.sentinel_rule.CreatedBy','created_by','COLUMN';
IF COL_LENGTH('ops.sentinel_rule','UpdatedAt') IS NOT NULL AND COL_LENGTH('ops.sentinel_rule','updated_at') IS NULL
    EXEC sp_rename 'ops.sentinel_rule.UpdatedAt','updated_at','COLUMN';
IF COL_LENGTH('ops.sentinel_rule','UpdatedBy') IS NOT NULL AND COL_LENGTH('ops.sentinel_rule','updated_by') IS NULL
    EXEC sp_rename 'ops.sentinel_rule.UpdatedBy','updated_by','COLUMN';
IF COL_LENGTH('ops.sentinel_rule','TargetState') IS NOT NULL AND COL_LENGTH('ops.sentinel_rule','target_state') IS NULL
    EXEC sp_rename 'ops.sentinel_rule.TargetState','target_state','COLUMN';
IF COL_LENGTH('ops.sentinel_rule','CooldownSeconds') IS NOT NULL AND COL_LENGTH('ops.sentinel_rule','cooldown_seconds') IS NULL
    EXEC sp_rename 'ops.sentinel_rule.CooldownSeconds','cooldown_seconds','COLUMN';
IF COL_LENGTH('ops.sentinel_rule','MaxExecutionsPerHour') IS NOT NULL AND COL_LENGTH('ops.sentinel_rule','max_executions_per_hour') IS NULL
    EXEC sp_rename 'ops.sentinel_rule.MaxExecutionsPerHour','max_executions_per_hour','COLUMN';
IF COL_LENGTH('ops.sentinel_rule','DedupeWindowSeconds') IS NOT NULL AND COL_LENGTH('ops.sentinel_rule','dedupe_window_seconds') IS NULL
    EXEC sp_rename 'ops.sentinel_rule.DedupeWindowSeconds','dedupe_window_seconds','COLUMN';
IF COL_LENGTH('ops.sentinel_rule','NotificationTemplate') IS NOT NULL AND COL_LENGTH('ops.sentinel_rule','notification_template') IS NULL
    EXEC sp_rename 'ops.sentinel_rule.NotificationTemplate','notification_template','COLUMN';
IF COL_LENGTH('ops.sentinel_rule','EnabledAt') IS NOT NULL AND COL_LENGTH('ops.sentinel_rule','enabled_at') IS NULL
    EXEC sp_rename 'ops.sentinel_rule.EnabledAt','enabled_at','COLUMN';
IF COL_LENGTH('ops.sentinel_rule','DisabledAt') IS NOT NULL AND COL_LENGTH('ops.sentinel_rule','disabled_at') IS NULL
    EXEC sp_rename 'ops.sentinel_rule.DisabledAt','disabled_at','COLUMN';
IF COL_LENGTH('ops.sentinel_rule','DisabledReason') IS NOT NULL AND COL_LENGTH('ops.sentinel_rule','disabled_reason') IS NULL
    EXEC sp_rename 'ops.sentinel_rule.DisabledReason','disabled_reason','COLUMN';
IF COL_LENGTH('ops.sentinel_rule','ExecutionCount') IS NOT NULL AND COL_LENGTH('ops.sentinel_rule','execution_count') IS NULL
    EXEC sp_rename 'ops.sentinel_rule.ExecutionCount','execution_count','COLUMN';
IF COL_LENGTH('ops.sentinel_rule','LastExecutedAt') IS NOT NULL AND COL_LENGTH('ops.sentinel_rule','last_executed_at') IS NULL
    EXEC sp_rename 'ops.sentinel_rule.LastExecutedAt','last_executed_at','COLUMN';
IF COL_LENGTH('ops.sentinel_rule','LastExecutionResult') IS NOT NULL AND COL_LENGTH('ops.sentinel_rule','last_execution_result') IS NULL
    EXEC sp_rename 'ops.sentinel_rule.LastExecutionResult','last_execution_result','COLUMN';
IF COL_LENGTH('ops.sentinel_rule','RowVersion') IS NOT NULL AND COL_LENGTH('ops.sentinel_rule','row_version') IS NULL
    EXEC sp_rename 'ops.sentinel_rule.RowVersion','row_version','COLUMN';
GO
IF COL_LENGTH('ops.bank_profile','BankCode') IS NOT NULL AND COL_LENGTH('ops.bank_profile','bank_code') IS NULL
    EXEC sp_rename 'ops.bank_profile.BankCode','bank_code','COLUMN';
IF COL_LENGTH('ops.bank_profile','BankName') IS NOT NULL AND COL_LENGTH('ops.bank_profile','bank_name') IS NULL
    EXEC sp_rename 'ops.bank_profile.BankName','bank_name','COLUMN';
IF COL_LENGTH('ops.bank_profile','SwiftBic') IS NOT NULL AND COL_LENGTH('ops.bank_profile','swift_bic') IS NULL
    EXEC sp_rename 'ops.bank_profile.SwiftBic','swift_bic','COLUMN';
IF COL_LENGTH('ops.bank_profile','CountryCode') IS NOT NULL AND COL_LENGTH('ops.bank_profile','country_code') IS NULL
    EXEC sp_rename 'ops.bank_profile.CountryCode','country_code','COLUMN';
IF COL_LENGTH('ops.bank_profile','FeedType') IS NOT NULL AND COL_LENGTH('ops.bank_profile','feed_type') IS NULL
    EXEC sp_rename 'ops.bank_profile.FeedType','feed_type','COLUMN';
IF COL_LENGTH('ops.bank_profile','FeedSource') IS NOT NULL AND COL_LENGTH('ops.bank_profile','feed_source') IS NULL
    EXEC sp_rename 'ops.bank_profile.FeedSource','feed_source','COLUMN';
IF COL_LENGTH('ops.bank_profile','FeedEndpoint') IS NOT NULL AND COL_LENGTH('ops.bank_profile','feed_endpoint') IS NULL
    EXEC sp_rename 'ops.bank_profile.FeedEndpoint','feed_endpoint','COLUMN';
IF COL_LENGTH('ops.bank_profile','FeedCredentialsKeyVaultRef') IS NOT NULL AND COL_LENGTH('ops.bank_profile','feed_credentials_key_vault_ref') IS NULL
    EXEC sp_rename 'ops.bank_profile.FeedCredentialsKeyVaultRef','feed_credentials_key_vault_ref','COLUMN';
IF COL_LENGTH('ops.bank_profile','FeedPollingIntervalMinutes') IS NOT NULL AND COL_LENGTH('ops.bank_profile','feed_polling_interval_minutes') IS NULL
    EXEC sp_rename 'ops.bank_profile.FeedPollingIntervalMinutes','feed_polling_interval_minutes','COLUMN';
IF COL_LENGTH('ops.bank_profile','FeedTimezone') IS NOT NULL AND COL_LENGTH('ops.bank_profile','feed_timezone') IS NULL
    EXEC sp_rename 'ops.bank_profile.FeedTimezone','feed_timezone','COLUMN';
IF COL_LENGTH('ops.bank_profile','IsActive') IS NOT NULL AND COL_LENGTH('ops.bank_profile','is_active') IS NULL
    EXEC sp_rename 'ops.bank_profile.IsActive','is_active','COLUMN';
IF COL_LENGTH('ops.bank_profile','SlaProviderAckMinutes') IS NOT NULL AND COL_LENGTH('ops.bank_profile','sla_provider_ack_minutes') IS NULL
    EXEC sp_rename 'ops.bank_profile.SlaProviderAckMinutes','sla_provider_ack_minutes','COLUMN';
IF COL_LENGTH('ops.bank_profile','SlaBankCreditMinutes') IS NOT NULL AND COL_LENGTH('ops.bank_profile','sla_bank_credit_minutes') IS NULL
    EXEC sp_rename 'ops.bank_profile.SlaBankCreditMinutes','sla_bank_credit_minutes','COLUMN';
IF COL_LENGTH('ops.bank_profile','SlaStatementMinutes') IS NOT NULL AND COL_LENGTH('ops.bank_profile','sla_statement_minutes') IS NULL
    EXEC sp_rename 'ops.bank_profile.SlaStatementMinutes','sla_statement_minutes','COLUMN';
IF COL_LENGTH('ops.bank_profile','SlaResolutionMinutes') IS NOT NULL AND COL_LENGTH('ops.bank_profile','sla_resolution_minutes') IS NULL
    EXEC sp_rename 'ops.bank_profile.SlaResolutionMinutes','sla_resolution_minutes','COLUMN';
IF COL_LENGTH('ops.bank_profile','CorrelationOrderJson') IS NOT NULL AND COL_LENGTH('ops.bank_profile','correlation_order_json') IS NULL
    EXEC sp_rename 'ops.bank_profile.CorrelationOrderJson','correlation_order_json','COLUMN';
IF COL_LENGTH('ops.bank_profile','ParsingRegexJson') IS NOT NULL AND COL_LENGTH('ops.bank_profile','parsing_regex_json') IS NULL
    EXEC sp_rename 'ops.bank_profile.ParsingRegexJson','parsing_regex_json','COLUMN';
IF COL_LENGTH('ops.bank_profile','EscalationMatrixJson') IS NOT NULL AND COL_LENGTH('ops.bank_profile','escalation_matrix_json') IS NULL
    EXEC sp_rename 'ops.bank_profile.EscalationMatrixJson','escalation_matrix_json','COLUMN';
IF COL_LENGTH('ops.bank_profile','CircuitBreakerEnabled') IS NOT NULL AND COL_LENGTH('ops.bank_profile','circuit_breaker_enabled') IS NULL
    EXEC sp_rename 'ops.bank_profile.CircuitBreakerEnabled','circuit_breaker_enabled','COLUMN';
IF COL_LENGTH('ops.bank_profile','CircuitBreakerFailureThreshold') IS NOT NULL AND COL_LENGTH('ops.bank_profile','circuit_breaker_failure_threshold') IS NULL
    EXEC sp_rename 'ops.bank_profile.CircuitBreakerFailureThreshold','circuit_breaker_failure_threshold','COLUMN';
IF COL_LENGTH('ops.bank_profile','CircuitBreakerRecoveryTimeoutSeconds') IS NOT NULL AND COL_LENGTH('ops.bank_profile','circuit_breaker_recovery_timeout_seconds') IS NULL
    EXEC sp_rename 'ops.bank_profile.CircuitBreakerRecoveryTimeoutSeconds','circuit_breaker_recovery_timeout_seconds','COLUMN';
IF COL_LENGTH('ops.bank_profile','CircuitBreakerState') IS NOT NULL AND COL_LENGTH('ops.bank_profile','circuit_breaker_state') IS NULL
    EXEC sp_rename 'ops.bank_profile.CircuitBreakerState','circuit_breaker_state','COLUMN';
IF COL_LENGTH('ops.bank_profile','CircuitBreakerFailureCount') IS NOT NULL AND COL_LENGTH('ops.bank_profile','circuit_breaker_failure_count') IS NULL
    EXEC sp_rename 'ops.bank_profile.CircuitBreakerFailureCount','circuit_breaker_failure_count','COLUMN';
IF COL_LENGTH('ops.bank_profile','CircuitBreakerLastFailureAt') IS NOT NULL AND COL_LENGTH('ops.bank_profile','circuit_breaker_last_failure_at') IS NULL
    EXEC sp_rename 'ops.bank_profile.CircuitBreakerLastFailureAt','circuit_breaker_last_failure_at','COLUMN';
IF COL_LENGTH('ops.bank_profile','MaxTransactionAmount') IS NOT NULL AND COL_LENGTH('ops.bank_profile','max_transaction_amount') IS NULL
    EXEC sp_rename 'ops.bank_profile.MaxTransactionAmount','max_transaction_amount','COLUMN';
IF COL_LENGTH('ops.bank_profile','DailyLimit') IS NOT NULL AND COL_LENGTH('ops.bank_profile','daily_limit') IS NULL
    EXEC sp_rename 'ops.bank_profile.DailyLimit','daily_limit','COLUMN';
IF COL_LENGTH('ops.bank_profile','SupportedCurrenciesJson') IS NOT NULL AND COL_LENGTH('ops.bank_profile','supported_currencies_json') IS NULL
    EXEC sp_rename 'ops.bank_profile.SupportedCurrenciesJson','supported_currencies_json','COLUMN';
IF COL_LENGTH('ops.bank_profile','NotificationChannelsJson') IS NOT NULL AND COL_LENGTH('ops.bank_profile','notification_channels_json') IS NULL
    EXEC sp_rename 'ops.bank_profile.NotificationChannelsJson','notification_channels_json','COLUMN';
IF COL_LENGTH('ops.bank_profile','ContactEmail') IS NOT NULL AND COL_LENGTH('ops.bank_profile','contact_email') IS NULL
    EXEC sp_rename 'ops.bank_profile.ContactEmail','contact_email','COLUMN';
IF COL_LENGTH('ops.bank_profile','ContactPhone') IS NOT NULL AND COL_LENGTH('ops.bank_profile','contact_phone') IS NULL
    EXEC sp_rename 'ops.bank_profile.ContactPhone','contact_phone','COLUMN';
IF COL_LENGTH('ops.bank_profile','OperationsHoursJson') IS NOT NULL AND COL_LENGTH('ops.bank_profile','operations_hours_json') IS NULL
    EXEC sp_rename 'ops.bank_profile.OperationsHoursJson','operations_hours_json','COLUMN';
IF COL_LENGTH('ops.bank_profile','HolidayCalendarJson') IS NOT NULL AND COL_LENGTH('ops.bank_profile','holiday_calendar_json') IS NULL
    EXEC sp_rename 'ops.bank_profile.HolidayCalendarJson','holiday_calendar_json','COLUMN';
IF COL_LENGTH('ops.bank_profile','MetadataJson') IS NOT NULL AND COL_LENGTH('ops.bank_profile','metadata_json') IS NULL
    EXEC sp_rename 'ops.bank_profile.MetadataJson','metadata_json','COLUMN';
IF COL_LENGTH('ops.bank_profile','CreatedAt') IS NOT NULL AND COL_LENGTH('ops.bank_profile','created_at') IS NULL
    EXEC sp_rename 'ops.bank_profile.CreatedAt','created_at','COLUMN';
IF COL_LENGTH('ops.bank_profile','CreatedBy') IS NOT NULL AND COL_LENGTH('ops.bank_profile','created_by') IS NULL
    EXEC sp_rename 'ops.bank_profile.CreatedBy','created_by','COLUMN';
IF COL_LENGTH('ops.bank_profile','UpdatedAt') IS NOT NULL AND COL_LENGTH('ops.bank_profile','updated_at') IS NULL
    EXEC sp_rename 'ops.bank_profile.UpdatedAt','updated_at','COLUMN';
IF COL_LENGTH('ops.bank_profile','UpdatedBy') IS NOT NULL AND COL_LENGTH('ops.bank_profile','updated_by') IS NULL
    EXEC sp_rename 'ops.bank_profile.UpdatedBy','updated_by','COLUMN';
IF COL_LENGTH('ops.bank_profile','DeactivatedAt') IS NOT NULL AND COL_LENGTH('ops.bank_profile','deactivated_at') IS NULL
    EXEC sp_rename 'ops.bank_profile.DeactivatedAt','deactivated_at','COLUMN';
IF COL_LENGTH('ops.bank_profile','DeactivatedReason') IS NOT NULL AND COL_LENGTH('ops.bank_profile','deactivated_reason') IS NULL
    EXEC sp_rename 'ops.bank_profile.DeactivatedReason','deactivated_reason','COLUMN';
IF COL_LENGTH('ops.bank_profile','RowVersion') IS NOT NULL AND COL_LENGTH('ops.bank_profile','row_version') IS NULL
    EXEC sp_rename 'ops.bank_profile.RowVersion','row_version','COLUMN';
GO
-- uetr type alignment (entity: Guid?). Normalize non-dashed 32-hex, then convert.
UPDATE [ops].[txn_state]
SET [uetr] = STUFF(STUFF(STUFF(STUFF([uetr],21,0,'-'),17,0,'-'),13,0,'-'),9,0,'-')
WHERE [uetr] IS NOT NULL
  AND LEN([uetr]) = 32
  AND [uetr] NOT LIKE '%[^0-9a-fA-F]%'
  AND TRY_CONVERT(uniqueidentifier,[uetr]) IS NULL;
GO
IF EXISTS (SELECT 1 FROM sys.columns c JOIN sys.tables t ON c.object_id=t.object_id JOIN sys.schemas s ON s.schema_id=t.schema_id JOIN sys.types ty ON c.user_type_id=ty.user_type_id WHERE s.name='ops' AND t.name='txn_state' AND c.name='uetr' AND ty.name <> 'uniqueidentifier')
   AND NOT EXISTS (SELECT 1 FROM [ops].[txn_state] WHERE [uetr] IS NOT NULL AND TRY_CONVERT(uniqueidentifier,[uetr]) IS NULL)
BEGIN
    IF EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('ops.txn_state') AND name='IX_txn_state_uetr')
        DROP INDEX [IX_txn_state_uetr] ON [ops].[txn_state];
    ALTER TABLE [ops].[txn_state] ALTER COLUMN [uetr] uniqueidentifier NULL;
END;
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('ops.txn_state') AND name='IX_txn_state_uetr')
   AND COL_LENGTH('ops.txn_state','uetr') IS NOT NULL
    CREATE INDEX [IX_txn_state_uetr] ON [ops].[txn_state]([uetr]);
GO