"""Explicit offline-authored statements for known CRM PostgreSQL-only forms."""


def override(plan_id):
    if plan_id == 'CRM_REMAINING_9554':
        columns = ['beneficiary_id', 'name', 'account_number', 'bic', 'bank_name', 'branch_code', 'beneficiary_type', 'status', 'country', 'currency']
        projection = ', '.join(f'j{index}.[value] AS [{column}]' for index, column in enumerate(columns))
        source = 'OPENJSON(__crm_parameter_1__) AS j0'
        for index in range(1, 10):
            prior = 'j0.[key]' if index == 1 else 'COALESCE(' + ', '.join(f'j{prior}.[key]' for prior in range(index)) + ')'
            source += f' FULL OUTER JOIN OPENJSON(__crm_parameter_{index + 1}__) AS j{index} ON j{index}.[key] = {prior}'
        sql = f'MERGE dbo.crm_beneficiaries WITH (HOLDLOCK) AS target USING (SELECT {projection} FROM {source}) AS source ON target.beneficiary_id = source.beneficiary_id'
        sql += ' WHEN MATCHED THEN UPDATE SET name=source.name, bic=source.bic, updated_at=SYSUTCDATETIME()'
        sql += ' WHEN NOT MATCHED THEN INSERT (' + ', '.join('[' + column + ']' for column in columns) + ') VALUES (' + ', '.join('source.[' + column + ']' for column in columns) + ');'
        return {'sql': sql, 'arrays': list(range(10)), 'holes': []}
    if plan_id == 'CRM_20030':
        return {
            'sql': """SELECT b.*,
 (SELECT CASE WHEN COUNT(*)=0 THEN NULL ELSE
 N'[' + STRING_AGG(CONVERT(nvarchar(max), CASE WHEN accounts.account_number IS NULL THEN N'null' ELSE N'"' + STRING_ESCAPE(accounts.account_number, 'json') + N'"' END), N',') + N']' END
 FROM (SELECT DISTINCT a.account_number FROM dbo.crm_accounts AS a
 WHERE a.beneficiary_id=b.id AND a.id IS NOT NULL) AS accounts) AS account_numbers
 FROM dbo.crm_beneficiaries AS b WHERE b.id=CAST(__crm_parameter_1__ AS uniqueidentifier)""",
            'arrays': [], 'holes': [],
        }
    return None