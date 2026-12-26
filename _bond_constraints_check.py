import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

# Azure SQL: korenet_fabric.public.bond_records -> [fabric].[bond_records].
# sys.* catalog replaces pg_constraint / pg_get_constraintdef: check, key (PK/UQ),
# foreign-key and default constraints. contype is the sys.objects type code.
_SQL = """
    SELECT CAST(cc.name AS NVARCHAR(256)) AS conname, CAST(cc.type AS NVARCHAR(4)) AS contype,
           CAST(cc.definition AS NVARCHAR(4000)) AS def
    FROM sys.check_constraints cc
    WHERE cc.parent_object_id = OBJECT_ID(N'fabric.bond_records')
    UNION ALL
    SELECT CAST(kc.name AS NVARCHAR(256)), CAST(kc.type AS NVARCHAR(4)),
           CAST(STRING_AGG(CAST(c.name AS NVARCHAR(256)), ', ')
                WITHIN GROUP (ORDER BY ic.key_ordinal) AS NVARCHAR(4000))
    FROM sys.key_constraints kc
    JOIN sys.index_columns ic ON ic.object_id = kc.parent_object_id AND ic.index_id = kc.unique_index_id
    JOIN sys.columns c ON c.object_id = ic.object_id AND c.column_id = ic.column_id
    WHERE kc.parent_object_id = OBJECT_ID(N'fabric.bond_records')
    GROUP BY kc.name, kc.type
    UNION ALL
    SELECT CAST(fk.name AS NVARCHAR(256)), CAST(fk.type AS NVARCHAR(4)),
           CAST(N'REFERENCES ' + OBJECT_SCHEMA_NAME(fk.referenced_object_id) + N'.'
                + OBJECT_NAME(fk.referenced_object_id) AS NVARCHAR(4000))
    FROM sys.foreign_keys fk
    WHERE fk.parent_object_id = OBJECT_ID(N'fabric.bond_records')
    UNION ALL
    SELECT CAST(dc.name AS NVARCHAR(256)), CAST(dc.type AS NVARCHAR(4)),
           CAST(dc.definition AS NVARCHAR(4000))
    FROM sys.default_constraints dc
    WHERE dc.parent_object_id = OBJECT_ID(N'fabric.bond_records')
    ORDER BY contype, conname
"""


def main():
    c = connect()
    try:
        rows = c.fetch(_SQL)
        for r in rows:
            print(r["contype"].strip(), r["conname"], (r["def"] or "")[:80])
    finally:
        c.close()


main()
