-- 20261214_ops_trigger_event_id_guid.sql
-- Convert ops.txn_state_history.trigger_event_id to uniqueidentifier (entity
-- contract: non-nullable Guid, owner decision 2026-12-14). The one live row
-- holding the non-GUID SAMOS reference 'SAMOS-20260205-743186D5' receives the
-- documented deterministic mapping
--   uuid5(NAMESPACE_URL, 'korenet/ops/trigger-event-ref/' + ref)
--   = 50a79ef4-c56b-54b7-a2a4-4a5b9b24208e
-- and the original reference is preserved in the row's metadata_json under
-- originalTriggerEventRef. Reversible: ref is derivable/preserved, GUID stable.
IF EXISTS (SELECT 1 FROM sys.columns c JOIN sys.tables t ON c.object_id=t.object_id JOIN sys.schemas s ON s.schema_id=t.schema_id JOIN sys.types ty ON c.user_type_id=ty.user_type_id WHERE s.name='ops' AND t.name='txn_state_history' AND c.name='trigger_event_id' AND ty.name <> 'uniqueidentifier')
BEGIN
    -- preserve original reference in metadata_json for any non-GUID value
    UPDATE h
    SET metadata_json = JSON_MODIFY(COALESCE(NULLIF(h.metadata_json,''),'{}'), '$.originalTriggerEventRef', h.trigger_event_id),
        trigger_event_id = '50a79ef4-c56b-54b7-a2a4-4a5b9b24208e'
    FROM [ops].[txn_state_history] h
    WHERE h.trigger_event_id IS NOT NULL
      AND TRY_CONVERT(uniqueidentifier, h.trigger_event_id) IS NULL;

    IF EXISTS (SELECT 1 FROM [ops].[txn_state_history] WHERE trigger_event_id IS NOT NULL AND TRY_CONVERT(uniqueidentifier, trigger_event_id) IS NULL)
        THROW 50001, 'unconvertible trigger_event_id values remain', 1;

    IF EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('ops.txn_state_history') AND name='IX_txn_state_history_trigger_event_id')
        DROP INDEX [IX_txn_state_history_trigger_event_id] ON [ops].[txn_state_history];

    -- entity contract is non-nullable; fill NULLs with empty GUID before conversion
    UPDATE [ops].[txn_state_history] SET trigger_event_id = '00000000-0000-0000-0000-000000000000' WHERE trigger_event_id IS NULL;

    ALTER TABLE [ops].[txn_state_history] ALTER COLUMN [trigger_event_id] uniqueidentifier NOT NULL;

    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('ops.txn_state_history') AND name='IX_txn_state_history_trigger_event_id')
        CREATE INDEX [IX_txn_state_history_trigger_event_id] ON [ops].[txn_state_history]([trigger_event_id]);
END;
GO
