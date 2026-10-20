"""Explicit offline-authored statements for known CRM PostgreSQL-only forms.

Mapping evidence for CRM_5021, CRM_8081, CRM_20601 and CRM_20905 is recorded in
``CRM_SQL_MAPPING_REVIEW.md``; columns without a production source return NULL.
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from main_schema import PHYSICAL_TABLES  # noqa: E402

# KoreNet.Common/Persistence/KoreDb.SchemaMap.g.cs: korenet_crm.public -> crm.
MAIN_SCHEMA = 'crm'
_DBO_CRM_TABLE = re.compile(r'\bdbo\.(\[?crm_)')


def bind_main_schema(sql):
    sql = _DBO_CRM_TABLE.sub(MAIN_SCHEMA + r'.\1', sql)
    for logical, physical in PHYSICAL_TABLES.items():
        sql = re.sub(rf'\b({MAIN_SCHEMA}\.\[?){logical}\b', rf'\g<1>{physical}', sql)
    return sql


def override(plan_id):
    if plan_id == 'CRM_5021':
        return {
            'sql': """SELECT instrument_id, name, isin, cusip, currency, face_value,
 maturity_date, CAST(NULL AS date) AS issue_date, issuer, status, bloomberg_ticker,
 euroclear_isin, clearstream_isin, notes, omega777_id
 FROM crm.crm_instruments WHERE instrument_id=__crm_parameter_1__""",
            'arrays': [], 'holes': [],
        }
    if plan_id == 'CRM_8081':
        # PostgreSQL ordering is reproduced explicitly: DESC sorts NULLs first and
        # ASC sorts NULLs last there, the reverse of SQL Server's defaults.
        return {
            'sql': """WITH dispatch AS (
 SELECT run_ref, employee_id, mt199_ref, sender_bic, receiver_bic,
 api_status, api_response, raw_mt199, narrative,
 sovereign_compensated, stubs_emitted, created_at,
 ROW_NUMBER() OVER (PARTITION BY run_ref, employee_id
 ORDER BY CASE WHEN created_at IS NULL THEN 0 ELSE 1 END, created_at DESC, id DESC) AS dispatch_rank
 FROM crm.crm_payroll_mt199_log
 WHERE run_ref = __crm_parameter_1__
)
SELECT p.payment_ref, p.amount, p.currency, p.status,
 p.payment_type, p.value_date, p.settlement_date,
 p.narrative, p.uetr, p.message_type, p.wrap_mt103,
 p.created_at, p.updated_at,
 e.employee_id, e.full_name, e.[position], e.department,
 e.email, e.bank_name, e.branch_code, e.swift_bic,
 l.mt199_ref AS dispatch_ref, l.sender_bic, l.receiver_bic,
 l.api_status AS dispatch_status, l.api_response,
 l.raw_mt199 AS supporting_document,
 l.narrative AS audit_narrative,
 l.sovereign_compensated, l.stubs_emitted,
 l.created_at AS audit_created_at
 FROM crm.crm_payments AS p
 LEFT JOIN crm.crm_payroll_employees AS e
 ON e.id = p.payroll_employee_id
 OR (p.payroll_employee_id IS NULL AND p.payment_ref = CAST(__crm_parameter_2__ AS nvarchar(max)) + e.employee_id)
 LEFT JOIN dispatch AS l
 ON l.dispatch_rank = 1
 AND l.run_ref = __crm_parameter_1__
 AND l.employee_id = e.employee_id
 WHERE p.payroll_run_ref = __crm_parameter_1__
 OR (CAST(__crm_parameter_3__ AS nvarchar(max)) IS NOT NULL
 AND p.payroll_run_ref IS NULL
 AND p.payment_ref LIKE CAST(__crm_parameter_3__ AS nvarchar(max)))
 ORDER BY CASE WHEN e.employee_id IS NULL THEN 1 ELSE 0 END, e.employee_id,
 CASE WHEN p.created_at IS NULL THEN 1 ELSE 0 END, p.created_at ASC""",
            'arrays': [], 'holes': [],
        }
    if plan_id == 'CRM_20601':
        return {
            'sql': """SELECT TOP (__crm_parameter_2__) id, name, bic AS swift_bic, country,
 CAST(NULL AS nvarchar(max)) AS tier
 FROM crm.crm_institutions
 WHERE LOWER(name) LIKE LOWER(__crm_parameter_1__) OR LOWER(bic) LIKE LOWER(__crm_parameter_1__)""",
            'arrays': [], 'holes': [],
        }
    if plan_id == 'CRM_20905':
        # korenet_fabric.public -> fabric; production also exposes dbo.ncd_issuances
        # as a synonym of fabric.ncd_issuances. No is_archived column exists there.
        return {
            'sql': """SELECT id, instrument_name, bank_name, country_name,
 currency, face_value_usd, maturity_date, RTRIM(isin) AS isin,
 status, created_at, CAST(NULL AS bit) AS is_archived
 FROM fabric.ncd_issuances""",
            'arrays': [], 'holes': [],
        }
    if plan_id == 'CRM_REMAINING_9554':
        columns = ['beneficiary_id', 'name', 'account_number', 'bic', 'bank_name', 'branch_code', 'beneficiary_type', 'status', 'country', 'currency']
        projection = ', '.join(f'j{index}.[value] AS [{column}]' for index, column in enumerate(columns))
        source = 'OPENJSON(__crm_parameter_1__) AS j0'
        for index in range(1, 10):
            prior = 'j0.[key]' if index == 1 else 'COALESCE(' + ', '.join(f'j{prior}.[key]' for prior in range(index)) + ')'
            source += f' FULL OUTER JOIN OPENJSON(__crm_parameter_{index + 1}__) AS j{index} ON j{index}.[key] = {prior}'
        sql = f'MERGE crm.crm_beneficiaries WITH (HOLDLOCK) AS target USING (SELECT {projection} FROM {source}) AS source ON target.beneficiary_id = source.beneficiary_id'
        sql += ' WHEN MATCHED THEN UPDATE SET name=source.name, bic=source.bic, updated_at=SYSUTCDATETIME()'
        sql += ' WHEN NOT MATCHED THEN INSERT (' + ', '.join('[' + column + ']' for column in columns) + ') VALUES (' + ', '.join('source.[' + column + ']' for column in columns) + ');'
        return {'sql': sql, 'arrays': list(range(10)), 'holes': []}
    if plan_id == 'CRM_20030':
        return {
            'sql': """SELECT b.*,
 (SELECT CASE WHEN COUNT(*)=0 THEN NULL ELSE
 N'[' + STRING_AGG(CONVERT(nvarchar(max), CASE WHEN accounts.account_number IS NULL THEN N'null' ELSE N'"' + STRING_ESCAPE(accounts.account_number, 'json') + N'"' END), N',') + N']' END
 FROM (SELECT DISTINCT a.account_number FROM crm.crm_accounts AS a
 WHERE a.beneficiary_id=b.id AND a.id IS NOT NULL) AS accounts) AS account_numbers
 FROM crm.crm_beneficiaries AS b WHERE b.id=CAST(__crm_parameter_1__ AS uniqueidentifier)""",
            'arrays': [], 'holes': [],
        }
    return None