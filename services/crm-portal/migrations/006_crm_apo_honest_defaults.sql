-- W20-BOOL: crm_card_fund_settlements defaults minted unevidenced rail
-- states ('PENDING' node desk, 'VISIBLE' APO). Fresh installs get honest
-- floors from 001_main_sqlserver.sql; this migration corrects existing
-- databases. Default constraints are auto-named, so they are located
-- dynamically via sys.default_constraints.
IF OBJECT_ID(N'crm.crm_card_fund_settlements', N'U') IS NOT NULL
BEGIN
    DECLARE @w20_dc NVARCHAR(128);

    SELECT @w20_dc = dc.name
      FROM sys.default_constraints dc
     WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_card_fund_settlements')
       AND dc.parent_column_id = COLUMNPROPERTY(
           OBJECT_ID(N'crm.crm_card_fund_settlements'), 'node_desk_status', 'ColumnId');
    IF @w20_dc IS NOT NULL
        EXEC('ALTER TABLE crm.crm_card_fund_settlements DROP CONSTRAINT ' + QUOTENAME(@w20_dc));
    IF NOT EXISTS (SELECT 1 FROM sys.default_constraints dc
                    WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_card_fund_settlements')
                      AND dc.parent_column_id = COLUMNPROPERTY(
                          OBJECT_ID(N'crm.crm_card_fund_settlements'), 'node_desk_status', 'ColumnId')
                      AND dc.definition LIKE '%UNVERIFIED%')
        ALTER TABLE crm.crm_card_fund_settlements
            ADD CONSTRAINT df_crm_cfs_node_desk_status DEFAULT 'UNVERIFIED' FOR node_desk_status;

    SELECT @w20_dc = dc.name
      FROM sys.default_constraints dc
     WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_card_fund_settlements')
       AND dc.parent_column_id = COLUMNPROPERTY(
           OBJECT_ID(N'crm.crm_card_fund_settlements'), 'apo_state', 'ColumnId');
    IF @w20_dc IS NOT NULL
        EXEC('ALTER TABLE crm.crm_card_fund_settlements DROP CONSTRAINT ' + QUOTENAME(@w20_dc));
    IF NOT EXISTS (SELECT 1 FROM sys.default_constraints dc
                    WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_card_fund_settlements')
                      AND dc.parent_column_id = COLUMNPROPERTY(
                          OBJECT_ID(N'crm.crm_card_fund_settlements'), 'apo_state', 'ColumnId')
                      AND dc.definition LIKE '%NOT_EVIDENCED%')
        ALTER TABLE crm.crm_card_fund_settlements
            ADD CONSTRAINT df_crm_cfs_apo_state DEFAULT 'NOT_EVIDENCED' FOR apo_state;
END
GO
