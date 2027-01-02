"""Run the OMEGAFINAL / OMEGAFULL master quantum sovereign global audit in SQL.

This builder loads the canonical estate artifacts under ``estate/`` (produced by
``Scripts/build_universal_estate.py``) into a relational database and re-runs
the master audit as pure SQL. Every figure published in
``estate/master_quantum_sovereign_global_audit.json`` — and the counts embedded
in the registry, dependency graph, completion matrix, gap register, academy
catalogs and Omega manifests — is recomputed from raw relational rows and
reconciled against the JSON values.

Outputs (all generated; do not hand-edit)::

    estate/sql/estate_audit.db          SQLite database (local query surface)
    estate/sql/schema.sql               Azure SQL (T-SQL) DDL, schema estate_audit
    estate/sql/audit_queries.sql        the full audit as Azure SQL (T-SQL)
    estate/master_quantum_sovereign_global_audit_sql.json
    estate/ESTATE_SQL_AUDIT_REPORT.md

Usage::

    python Scripts/build_estate_audit_sql.py                 # SQLite (default)
    python Scripts/build_estate_audit_sql.py --azure-sql     # + Azure SQL prep
    python Scripts/build_estate_audit_sql.py --sql-artifacts-only

Every audit check is written in the SQL subset shared by SQLite and Azure SQL
(T-SQL): derived tables are aliased, GROUP BY never uses a select alias and
recursive CTEs use ``WITH ... UNION ALL`` (no ``RECURSIVE`` keyword). The
checks execute locally on SQLite; ``audit_queries.sql`` carries the very same
statements schema-qualified to ``estate_audit`` for Azure SQL (KoreNetProd).

``--azure-sql`` only *prepares* the Azure SQL load: it reports whether a
connection string is resolvable via ``Scripts/_sql_env.py`` (never printing
it) and that the load is a runbook step. This builder never executes SQL
against Azure SQL — apply ``schema.sql`` and run ``audit_queries.sql`` under
the governed runbook.

``--sql-artifacts-only`` re-emits ``schema.sql`` and ``audit_queries.sql``
without rebuilding the database, annotating each query with the
expected/observed/status of the published audit JSON snapshot. Use it when only
the SQL dialect changed and the data snapshot must not be refreshed.

Exit code is 0 when every asserted check passes, 1 on any FAIL, 2 on missing
input artifacts.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPTS_DIR.parent
ESTATE_DIR = REPO_ROOT / "estate"
SQL_DIR = ESTATE_DIR / "sql"
DB_PATH = SQL_DIR / "estate_audit.db"

ARTIFACTS = {
    "registry": ESTATE_DIR / "korenet_module_registry.json",
    "graph": ESTATE_DIR / "korenet_dependency_graph.json",
    "matrix": ESTATE_DIR / "module_completion_matrix.json",
    "gaps": ESTATE_DIR / "estate_gap_register.json",
    "courses": ESTATE_DIR / "kore_academy_course_catalog.json",
    "exams": ESTATE_DIR / "kore_academy_exam_catalog.json",
    "certs": ESTATE_DIR / "kore_academy_certification_catalog.json",
    "certgraph": ESTATE_DIR / "kore_academy_certification_graph.json",
    "qbank": ESTATE_DIR / "kore_academy_question_bank.json",
    "mockforms": ESTATE_DIR / "kore_academy_mock_exam_forms.json",
    "curation": REPO_ROOT / "config" / "academy" / "question_curation.json",
    "omegafull": ESTATE_DIR / "omega_full_capability_manifest.json",
    "omegafinal": ESTATE_DIR / "omega_final_convergence_manifest.json",
    "audit": ESTATE_DIR / "master_quantum_sovereign_global_audit.json",
}

AUDIT_JSON_OUT = ESTATE_DIR / "master_quantum_sovereign_global_audit_sql.json"
REPORT_MD = ESTATE_DIR / "ESTATE_SQL_AUDIT_REPORT.md"
SCHEMA_SQL_OUT = SQL_DIR / "schema.sql"
QUERIES_SQL_OUT = SQL_DIR / "audit_queries.sql"

# --------------------------------------------------------------------------
# Portable schema. Tri-state matrix flags are SMALLINT (0/1/NULL) so the very
# same audit SQL runs unchanged on SQLite and Azure SQL. JSON payloads stay
# TEXT in SQLite and NVARCHAR(MAX) in Azure SQL (the audit never queries
# inside them).
# --------------------------------------------------------------------------

SQLITE_SCHEMA = """
CREATE TABLE estate_module (
  module_id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  slug TEXT,
  kind TEXT,
  category TEXT,
  family TEXT,
  path TEXT,
  files INTEGER,
  size_bytes INTEGER,
  file_unit SMALLINT,
  has_entrypoint SMALLINT,
  real_src INTEGER,
  contract_lib SMALLINT,
  completion_pct REAL,
  omega_final_mechanism TEXT,
  source_ext_counts TEXT,
  contract_files TEXT,
  extra TEXT
);
CREATE TABLE estate_module_state (
  module_id TEXT NOT NULL REFERENCES estate_module(module_id),
  state TEXT NOT NULL,
  PRIMARY KEY (module_id, state)
);
CREATE TABLE estate_module_signal (
  module_id TEXT NOT NULL,
  signal TEXT NOT NULL,
  PRIMARY KEY (module_id, signal)
);
CREATE TABLE estate_module_evidence (
  module_id TEXT NOT NULL,
  state TEXT NOT NULL,
  evidence TEXT NOT NULL,
  PRIMARY KEY (module_id, state)
);
CREATE TABLE estate_module_academy_family (
  module_id TEXT NOT NULL,
  family TEXT NOT NULL,
  PRIMARY KEY (module_id, family)
);
CREATE TABLE estate_edge (
  src TEXT NOT NULL,
  dst TEXT NOT NULL,
  rel TEXT NOT NULL,
  evidence TEXT
);
CREATE TABLE estate_matrix (
  module_id TEXT PRIMARY KEY,
  name TEXT, kind TEXT, category TEXT,
  source SMALLINT, build SMALLINT, deploy_config SMALLINT, deployed SMALLINT,
  connected SMALLINT, tests SMALLINT, docs SMALLINT, academy SMALLINT,
  exam SMALLINT, certification SMALLINT, observable SMALLINT, secured SMALLINT,
  audit SMALLINT, ci SMALLINT, omega_full SMALLINT, omega_final SMALLINT,
  completion_pct REAL
);
CREATE TABLE estate_gap (
  module_id TEXT, name TEXT, kind TEXT, gap TEXT, severity TEXT,
  path TEXT, detail TEXT
);
CREATE TABLE academy_course (
  course_id TEXT PRIMARY KEY, family TEXT, level TEXT, level_num INTEGER,
  title TEXT, path TEXT, state TEXT,
  syllabus SMALLINT, handbook SMALLINT, lab_runbook SMALLINT,
  mock_exam SMALLINT, case_scenarios SMALLINT, instructor_guide SMALLINT
);
CREATE TABLE academy_exam (
  exam_id TEXT PRIMARY KEY, course_id TEXT, family TEXT, level TEXT,
  type TEXT, artifact TEXT, state TEXT
);
CREATE TABLE academy_certification (
  certification_id TEXT PRIMARY KEY, family TEXT, level TEXT, level_num INTEGER,
  title TEXT, course_id TEXT, exam_id TEXT, state TEXT, credential_service TEXT
);
CREATE TABLE academy_cert_edge (
  src TEXT NOT NULL REFERENCES academy_certification(certification_id),
  dst TEXT NOT NULL REFERENCES academy_certification(certification_id),
  rel TEXT NOT NULL,
  PRIMARY KEY (src, dst, rel)
);
CREATE TABLE academy_question (
  question_id TEXT PRIMARY KEY,
  course_id TEXT NOT NULL REFERENCES academy_course(course_id),
  family TEXT, level TEXT, level_num INTEGER,
  type TEXT, difficulty INTEGER, competency TEXT, objective TEXT,
  module_refs TEXT, stem TEXT, options TEXT, answer TEXT,
  explanation TEXT, fingerprint TEXT, signature TEXT,
  curation_state TEXT, version TEXT
);
CREATE TABLE academy_curation (
  question_id TEXT NOT NULL, fingerprint TEXT, action TEXT NOT NULL,
  reviewer TEXT, decided_at TEXT, note TEXT
);
CREATE TABLE academy_mock_form (
  form_id TEXT PRIMARY KEY,
  certification_id TEXT NOT NULL
    REFERENCES academy_certification(certification_id),
  family TEXT, type TEXT, question_count INTEGER, time_limit_min INTEGER,
  pass_mark_pct INTEGER, max_attempts INTEGER, cooldown_hours INTEGER,
  pool_families TEXT, pool_max_level INTEGER, pool_size INTEGER,
  pool_utilization_pct REAL, seed INTEGER, curation_state TEXT
);
CREATE TABLE omega_full_capability (
  module_id TEXT PRIMARY KEY, name TEXT, kind TEXT, category TEXT,
  family TEXT, path TEXT
);
CREATE TABLE omega_final_convergence (
  module_id TEXT PRIMARY KEY, name TEXT, mechanism TEXT, deployed SMALLINT
);
CREATE TABLE expected_count (
  dim TEXT NOT NULL, bucket TEXT NOT NULL, expected INTEGER NOT NULL,
  PRIMARY KEY (dim, bucket)
);
CREATE TABLE audit_reconciliation (
  check_id TEXT PRIMARY KEY, metric TEXT, expected TEXT, observed TEXT,
  status TEXT, detail TEXT
);
"""

SQLITE_INDEXES = """
CREATE INDEX idx_state_state ON estate_module_state(state);
CREATE INDEX idx_state_module ON estate_module_state(module_id);
CREATE INDEX idx_edge_rel ON estate_edge(rel);
CREATE INDEX idx_edge_src ON estate_edge(src);
CREATE INDEX idx_edge_dst ON estate_edge(dst);
CREATE INDEX idx_module_kind ON estate_module(kind);
CREATE INDEX idx_module_category ON estate_module(category);
CREATE INDEX idx_module_family ON estate_module(family);
CREATE INDEX idx_gap_gap ON estate_gap(gap);
CREATE INDEX idx_gap_severity ON estate_gap(severity);
CREATE INDEX idx_conv_mechanism ON omega_final_convergence(mechanism);
"""

AZURE_SQL_SCHEMA_NAME = "estate_audit"

# Every relation the audit queries reference. ``qualify_for_azure_sql`` prefixes
# these with the estate_audit schema when emitting audit_queries.sql.
AUDIT_TABLES = (
    "estate_module",
    "estate_module_state",
    "estate_module_signal",
    "estate_module_evidence",
    "estate_module_academy_family",
    "estate_edge",
    "estate_matrix",
    "estate_gap",
    "academy_course",
    "academy_exam",
    "academy_certification",
    "academy_cert_edge",
    "academy_question",
    "academy_curation",
    "academy_mock_form",
    "omega_full_capability",
    "omega_final_convergence",
    "expected_count",
    "audit_reconciliation",
)

# Azure SQL (T-SQL) DDL. String columns are case-sensitive
# (SQL_Latin1_General_CP1_CS_AS, the KoreNet id convention) so `=` and GROUP BY
# match SQLite's BINARY comparison; FLOAT matches SQLite's 8-byte REAL.
AZURE_SQL_SCHEMA = """-- KoreNet Estate Audit — Azure SQL (T-SQL) DDL (schema: estate_audit)
-- Generated by Scripts/build_estate_audit_sql.py — do not hand-edit.
-- Target: Azure SQL (KoreNetProd). Tri-state flags are SMALLINT (0/1/NULL) so
-- audit_queries.sql runs verbatim on this schema. String columns use the
-- case-sensitive SQL_Latin1_General_CP1_CS_AS collation (matches SQLite `=`
-- and GROUP BY; note LIKE is therefore case-sensitive — every audit pattern is
-- lower-case to match the builder's lower-case mechanism vocabulary).
-- Idempotent: guarded on SCHEMA_ID / OBJECT_ID / sys.indexes; safe to re-run.
-- Applying this DDL is a governed runbook step; the builder never executes it.

SET NOCOUNT ON;
SET XACT_ABORT ON;

IF SCHEMA_ID(N'estate_audit') IS NULL
    EXEC (N'CREATE SCHEMA [estate_audit] AUTHORIZATION [dbo]');

IF OBJECT_ID(N'estate_audit.estate_module', N'U') IS NULL
CREATE TABLE [estate_audit].[estate_module] (
    [module_id] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
    [name] nvarchar(512) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
    [slug] nvarchar(512) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [kind] nvarchar(128) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [category] nvarchar(128) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [family] nvarchar(128) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [path] nvarchar(1024) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [files] int NULL,
    [size_bytes] bigint NULL,
    [file_unit] smallint NULL,
    [has_entrypoint] smallint NULL,
    [real_src] int NULL,
    [contract_lib] smallint NULL,
    [completion_pct] float NULL,
    [omega_final_mechanism] nvarchar(256) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [source_ext_counts] nvarchar(max) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [contract_files] nvarchar(max) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [extra] nvarchar(max) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    CONSTRAINT [PK_estate_module] PRIMARY KEY ([module_id])
);

IF OBJECT_ID(N'estate_audit.estate_module_state', N'U') IS NULL
CREATE TABLE [estate_audit].[estate_module_state] (
    [module_id] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
    [state] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
    CONSTRAINT [PK_estate_module_state] PRIMARY KEY ([module_id], [state]),
    CONSTRAINT [FK_estate_module_state_estate_module] FOREIGN KEY ([module_id])
        REFERENCES [estate_audit].[estate_module] ([module_id])
);

IF OBJECT_ID(N'estate_audit.estate_module_signal', N'U') IS NULL
CREATE TABLE [estate_audit].[estate_module_signal] (
    [module_id] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
    [signal] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
    CONSTRAINT [PK_estate_module_signal] PRIMARY KEY ([module_id], [signal])
);

IF OBJECT_ID(N'estate_audit.estate_module_evidence', N'U') IS NULL
CREATE TABLE [estate_audit].[estate_module_evidence] (
    [module_id] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
    [state] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
    [evidence] nvarchar(max) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
    CONSTRAINT [PK_estate_module_evidence] PRIMARY KEY ([module_id], [state])
);

IF OBJECT_ID(N'estate_audit.estate_module_academy_family', N'U') IS NULL
CREATE TABLE [estate_audit].[estate_module_academy_family] (
    [module_id] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
    [family] nvarchar(128) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
    CONSTRAINT [PK_estate_module_academy_family] PRIMARY KEY ([module_id], [family])
);

IF OBJECT_ID(N'estate_audit.estate_edge', N'U') IS NULL
CREATE TABLE [estate_audit].[estate_edge] (
    [src] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
    [dst] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
    [rel] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
    [evidence] nvarchar(max) COLLATE SQL_Latin1_General_CP1_CS_AS NULL
);

IF OBJECT_ID(N'estate_audit.estate_matrix', N'U') IS NULL
CREATE TABLE [estate_audit].[estate_matrix] (
    [module_id] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
    [name] nvarchar(512) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [kind] nvarchar(128) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [category] nvarchar(128) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [source] smallint NULL,
    [build] smallint NULL,
    [deploy_config] smallint NULL,
    [deployed] smallint NULL,
    [connected] smallint NULL,
    [tests] smallint NULL,
    [docs] smallint NULL,
    [academy] smallint NULL,
    [exam] smallint NULL,
    [certification] smallint NULL,
    [observable] smallint NULL,
    [secured] smallint NULL,
    [audit] smallint NULL,
    [ci] smallint NULL,
    [omega_full] smallint NULL,
    [omega_final] smallint NULL,
    [completion_pct] float NULL,
    CONSTRAINT [PK_estate_matrix] PRIMARY KEY ([module_id])
);

IF OBJECT_ID(N'estate_audit.estate_gap', N'U') IS NULL
CREATE TABLE [estate_audit].[estate_gap] (
    [module_id] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [name] nvarchar(512) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [kind] nvarchar(128) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [gap] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [severity] nvarchar(32) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [path] nvarchar(1024) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [detail] nvarchar(max) COLLATE SQL_Latin1_General_CP1_CS_AS NULL
);

IF OBJECT_ID(N'estate_audit.academy_course', N'U') IS NULL
CREATE TABLE [estate_audit].[academy_course] (
    [course_id] nvarchar(128) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
    [family] nvarchar(128) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [level] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [level_num] int NULL,
    [title] nvarchar(512) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [path] nvarchar(1024) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [state] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [syllabus] smallint NULL,
    [handbook] smallint NULL,
    [lab_runbook] smallint NULL,
    [mock_exam] smallint NULL,
    [case_scenarios] smallint NULL,
    [instructor_guide] smallint NULL,
    CONSTRAINT [PK_academy_course] PRIMARY KEY ([course_id])
);

IF OBJECT_ID(N'estate_audit.academy_exam', N'U') IS NULL
CREATE TABLE [estate_audit].[academy_exam] (
    [exam_id] nvarchar(128) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
    [course_id] nvarchar(128) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [family] nvarchar(128) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [level] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [type] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [artifact] nvarchar(1024) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [state] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    CONSTRAINT [PK_academy_exam] PRIMARY KEY ([exam_id])
);

IF OBJECT_ID(N'estate_audit.academy_certification', N'U') IS NULL
CREATE TABLE [estate_audit].[academy_certification] (
    [certification_id] nvarchar(128) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
    [family] nvarchar(128) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [level] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [level_num] int NULL,
    [title] nvarchar(512) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [course_id] nvarchar(128) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [exam_id] nvarchar(128) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [state] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [credential_service] nvarchar(256) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    CONSTRAINT [PK_academy_certification] PRIMARY KEY ([certification_id])
);

IF OBJECT_ID(N'estate_audit.academy_cert_edge', N'U') IS NULL
CREATE TABLE [estate_audit].[academy_cert_edge] (
    [src] nvarchar(128) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
    [dst] nvarchar(128) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
    [rel] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
    CONSTRAINT [PK_academy_cert_edge] PRIMARY KEY ([src], [dst], [rel]),
    CONSTRAINT [FK_academy_cert_edge_src] FOREIGN KEY ([src])
        REFERENCES [estate_audit].[academy_certification] ([certification_id]),
    CONSTRAINT [FK_academy_cert_edge_dst] FOREIGN KEY ([dst])
        REFERENCES [estate_audit].[academy_certification] ([certification_id])
);

IF OBJECT_ID(N'estate_audit.academy_question', N'U') IS NULL
CREATE TABLE [estate_audit].[academy_question] (
    [question_id] nvarchar(128) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
    [course_id] nvarchar(128) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
    [family] nvarchar(128) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [level] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [level_num] int NULL,
    [type] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [difficulty] int NULL,
    [competency] nvarchar(128) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [objective] nvarchar(512) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [module_refs] nvarchar(max) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [stem] nvarchar(max) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [options] nvarchar(max) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [answer] nvarchar(max) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [explanation] nvarchar(max) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [fingerprint] nvarchar(128) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [signature] nvarchar(128) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [curation_state] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [version] nvarchar(32) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    CONSTRAINT [PK_academy_question] PRIMARY KEY ([question_id]),
    CONSTRAINT [FK_academy_question_academy_course] FOREIGN KEY ([course_id])
        REFERENCES [estate_audit].[academy_course] ([course_id])
);

IF OBJECT_ID(N'estate_audit.academy_curation', N'U') IS NULL
CREATE TABLE [estate_audit].[academy_curation] (
    [question_id] nvarchar(128) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
    [fingerprint] nvarchar(128) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [action] nvarchar(32) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
    [reviewer] nvarchar(256) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [decided_at] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [note] nvarchar(max) COLLATE SQL_Latin1_General_CP1_CS_AS NULL
);

IF OBJECT_ID(N'estate_audit.academy_mock_form', N'U') IS NULL
CREATE TABLE [estate_audit].[academy_mock_form] (
    [form_id] nvarchar(128) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
    [certification_id] nvarchar(128) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
    [family] nvarchar(128) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [type] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [question_count] int NULL,
    [time_limit_min] int NULL,
    [pass_mark_pct] int NULL,
    [max_attempts] int NULL,
    [cooldown_hours] int NULL,
    [pool_families] nvarchar(max) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [pool_max_level] int NULL,
    [pool_size] int NULL,
    [pool_utilization_pct] float NULL,
    [seed] bigint NULL,
    [curation_state] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    CONSTRAINT [PK_academy_mock_form] PRIMARY KEY ([form_id]),
    CONSTRAINT [FK_academy_mock_form_academy_certification]
        FOREIGN KEY ([certification_id])
        REFERENCES [estate_audit].[academy_certification] ([certification_id])
);

IF OBJECT_ID(N'estate_audit.omega_full_capability', N'U') IS NULL
CREATE TABLE [estate_audit].[omega_full_capability] (
    [module_id] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
    [name] nvarchar(512) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [kind] nvarchar(128) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [category] nvarchar(128) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [family] nvarchar(128) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [path] nvarchar(1024) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    CONSTRAINT [PK_omega_full_capability] PRIMARY KEY ([module_id])
);

IF OBJECT_ID(N'estate_audit.omega_final_convergence', N'U') IS NULL
CREATE TABLE [estate_audit].[omega_final_convergence] (
    [module_id] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
    [name] nvarchar(512) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [mechanism] nvarchar(256) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [deployed] smallint NULL,
    CONSTRAINT [PK_omega_final_convergence] PRIMARY KEY ([module_id])
);

IF OBJECT_ID(N'estate_audit.expected_count', N'U') IS NULL
CREATE TABLE [estate_audit].[expected_count] (
    [dim] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
    [bucket] nvarchar(256) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
    [expected] int NOT NULL,
    CONSTRAINT [PK_expected_count] PRIMARY KEY ([dim], [bucket])
);

IF OBJECT_ID(N'estate_audit.audit_reconciliation', N'U') IS NULL
CREATE TABLE [estate_audit].[audit_reconciliation] (
    [check_id] nvarchar(128) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
    [metric] nvarchar(512) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [expected] nvarchar(256) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [observed] nvarchar(256) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [status] nvarchar(16) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    [detail] nvarchar(max) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
    CONSTRAINT [PK_audit_reconciliation] PRIMARY KEY ([check_id])
);
"""

# (index, table, column) — the same set as SQLITE_INDEXES.
AZURE_SQL_INDEXES = (
    ("idx_state_state", "estate_module_state", "state"),
    ("idx_state_module", "estate_module_state", "module_id"),
    ("idx_edge_rel", "estate_edge", "rel"),
    ("idx_edge_src", "estate_edge", "src"),
    ("idx_edge_dst", "estate_edge", "dst"),
    ("idx_module_kind", "estate_module", "kind"),
    ("idx_module_category", "estate_module", "category"),
    ("idx_module_family", "estate_module", "family"),
    ("idx_gap_gap", "estate_gap", "gap"),
    ("idx_gap_severity", "estate_gap", "severity"),
    ("idx_conv_mechanism", "omega_final_convergence", "mechanism"),
)


def azure_sql_schema() -> str:
    """Full Azure SQL DDL for estate/sql/schema.sql (tables + indexes)."""
    parts = [AZURE_SQL_SCHEMA]
    for idx, table, col in AZURE_SQL_INDEXES:
        parts.append(
            f"IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'{idx}' "
            f"AND object_id = OBJECT_ID(N'estate_audit.{table}'))\n"
            f"    CREATE INDEX [{idx}] ON [estate_audit].[{table}] ([{col}]);\n"
        )
    return "\n".join(parts)


_QUALIFY_RE = re.compile(
    r"\b(FROM|JOIN)\s+("
    + "|".join(sorted(AUDIT_TABLES, key=len, reverse=True))
    + r")\b"
)


def qualify_for_azure_sql(sql: str) -> str:
    """Schema-qualify every audit relation for Azure SQL (estate_audit.*).

    The check SQL itself is dialect-neutral (SQLite + T-SQL); only the schema
    prefix differs, because Azure SQL has no per-session search_path.
    """
    return _QUALIFY_RE.sub(
        lambda m: f"{m.group(1)} {AZURE_SQL_SCHEMA_NAME}.{m.group(2)}", sql
    )


TOTAL = "(SELECT COUNT(*) FROM estate_module)"
STATE = "estate_module_state"


# ---------------------------------------------------------------------------
# Audit checks. Each check is (id, metric, sql, expected, comparator, detail).
# comparator: "eq" (exact int/str) or "pct" (float, tolerance 0.05).
# expected==None -> informational (always INFO, never FAIL).
# ---------------------------------------------------------------------------


def _checks(
    audit: Dict[str, Any],
    dg: Dict[str, Any],
    cm: Dict[str, Any],
    gaps: Dict[str, Any],
    ofn: Dict[str, Any],
    certs: Dict[str, Any],
    certgraph: Dict[str, Any],
) -> List[Tuple]:
    r = audit["reconciliation"]
    cov = audit["coveragePct"]
    agg = cm["aggregate"]
    ofc = ofn["counts"]
    n_associate = sum(
        1 for c in certs["certifications"] if c.get("level") == "associate"
    )
    n_architect = sum(
        1
        for c in certs["certifications"]
        if c.get("level") == "architect" and not c.get("capstone")
    )

    checks: List[Tuple] = [
        # ---- load integrity: relational row counts vs JSON list lengths
        (
            "load.modules",
            "modules loaded",
            f"SELECT COUNT(*) FROM estate_module",
            "__MODULES__",
            "eq",
        ),
        (
            "load.states",
            "state rows loaded",
            f"SELECT COUNT(*) FROM {STATE}",
            "__STATES__",
            "eq",
        ),
        (
            "load.edges",
            "dependency edges loaded",
            "SELECT COUNT(*) FROM estate_edge",
            "__EDGES__",
            "eq",
        ),
        (
            "load.matrix",
            "completion matrix rows loaded",
            "SELECT COUNT(*) FROM estate_matrix",
            "__MATRIX__",
            "eq",
        ),
        (
            "load.gaps",
            "gap register rows loaded",
            "SELECT COUNT(*) FROM estate_gap",
            "__GAPS__",
            "eq",
        ),
        (
            "load.courses",
            "academy courses loaded",
            "SELECT COUNT(*) FROM academy_course",
            "__COURSES__",
            "eq",
        ),
        (
            "load.exams",
            "academy exams loaded",
            "SELECT COUNT(*) FROM academy_exam",
            "__EXAMS__",
            "eq",
        ),
        (
            "load.certifications",
            "certification tracks loaded",
            "SELECT COUNT(*) FROM academy_certification",
            "__CERTS__",
            "eq",
        ),
        (
            "load.cert_edges",
            "certification graph edges loaded",
            "SELECT COUNT(*) FROM academy_cert_edge",
            "__CERTEDGES__",
            "eq",
        ),
        (
            "load.questions",
            "question-bank items loaded",
            "SELECT COUNT(*) FROM academy_question",
            "__QUESTIONS__",
            "eq",
        ),
        (
            "load.mock_forms",
            "mock-exam form specs loaded",
            "SELECT COUNT(*) FROM academy_mock_form",
            "__MOCKFORMS__",
            "eq",
        ),
        (
            "load.omegafull",
            "omega_full capabilities loaded",
            "SELECT COUNT(*) FROM omega_full_capability",
            "__OMEGAFULL__",
            "eq",
        ),
        (
            "load.omegafinal",
            "omega_final convergence rows loaded",
            "SELECT COUNT(*) FROM omega_final_convergence",
            "__OMEGAFINAL__",
            "eq",
        ),
        # ---- reconciliation: state counts vs master audit JSON
        (
            "audit.existence.verified",
            "AUDIT_EXISTENCE_VERIFIED",
            f"SELECT COUNT(*) FROM {STATE} WHERE state='AUDIT_EXISTENCE_VERIFIED'",
            r["Existence"]["verified"],
            "eq",
        ),
        (
            "audit.source.verified",
            "SOURCE_VERIFIED",
            f"SELECT COUNT(*) FROM {STATE} WHERE state='SOURCE_VERIFIED'",
            r["Source"],
            "eq",
        ),
        (
            "audit.deploy.config",
            "DEPLOY_CONFIG_PRESENT",
            f"SELECT COUNT(*) FROM {STATE} WHERE state='DEPLOY_CONFIG_PRESENT'",
            r["Deployment"]["deployConfigPresent"],
            "eq",
        ),
        (
            "audit.deploy.observed",
            "DEPLOYED (k8s snapshot)",
            f"SELECT COUNT(*) FROM {STATE} WHERE state='DEPLOYED'",
            r["Deployment"]["deployedObservedK8s"],
            "eq",
        ),
        (
            "audit.deploy.ready",
            "READY_REPLICAS_OBSERVED",
            f"SELECT COUNT(*) FROM {STATE} WHERE state='READY_REPLICAS_OBSERVED'",
            r["Deployment"]["readyReplicasObserved"],
            "eq",
        ),
        (
            "audit.integration.connected",
            "CONNECTED",
            f"SELECT COUNT(*) FROM {STATE} WHERE state='CONNECTED'",
            r["Integration"]["connectedSignal"],
            "eq",
        ),
        (
            "audit.security.secured",
            "SECURED",
            f"SELECT COUNT(*) FROM {STATE} WHERE state='SECURED'",
            r["Security"]["securedSignal"],
            "eq",
        ),
        (
            "audit.testing.artifacts",
            "TEST_ARTIFACTS_PRESENT",
            f"SELECT COUNT(*) FROM {STATE} WHERE state='TEST_ARTIFACTS_PRESENT'",
            r["Testing"]["testArtifactsPresent"],
            "eq",
        ),
        (
            "audit.build.buildable",
            "BUILDABLE",
            f"SELECT COUNT(*) FROM {STATE} WHERE state='BUILDABLE'",
            r["Build"]["buildableManifests"],
            "eq",
        ),
        (
            "audit.build.syntax",
            "SYNTAX_VERIFIED",
            f"SELECT COUNT(*) FROM {STATE} WHERE state='SYNTAX_VERIFIED'",
            r["Build"]["syntaxVerified"],
            "eq",
        ),
        (
            "audit.docs.documented",
            "DOCUMENTED",
            f"SELECT COUNT(*) FROM {STATE} WHERE state='DOCUMENTED'",
            r["Documentation"]["documented"],
            "eq",
        ),
        (
            "audit.academy.covered",
            "ACADEMY_COVERED",
            f"SELECT COUNT(*) FROM {STATE} WHERE state='ACADEMY_COVERED'",
            r["Academy"]["academyCovered"],
            "eq",
        ),
        (
            "audit.certification.covered",
            "CERTIFICATION_COVERED",
            f"SELECT COUNT(*) FROM {STATE} WHERE state='CERTIFICATION_COVERED'",
            r["Certification"]["certificationCovered"],
            "eq",
        ),
        (
            "audit.omegafull",
            "OMEGA_FULL",
            f"SELECT COUNT(*) FROM {STATE} WHERE state='OMEGA_FULL'",
            r["OmegaFull"],
            "eq",
        ),
        (
            "audit.omegafinal",
            "OMEGA_FINAL",
            f"SELECT COUNT(*) FROM {STATE} WHERE state='OMEGA_FINAL'",
            r["OmegaFinal"],
            "eq",
        ),
        (
            "audit.production_verified",
            "PRODUCTION_VERIFIED (policy: 0)",
            f"SELECT COUNT(*) FROM {STATE} WHERE state='PRODUCTION_VERIFIED'",
            0,
            "eq",
        ),
        # ---- dimension distributions (via expected_count joins)
        (
            "dim.kind.mismatch",
            "byKind distribution mismatches",
            "SELECT COUNT(*) FROM expected_count e LEFT JOIN (SELECT kind b, "
            "COUNT(*) o FROM estate_module GROUP BY kind) t ON t.b=e.bucket "
            "WHERE e.dim='kind' AND COALESCE(t.o,0)<>e.expected",
            0,
            "eq",
        ),
        (
            "dim.category.mismatch",
            "byCategory distribution mismatches",
            "SELECT COUNT(*) FROM expected_count e LEFT JOIN (SELECT category b, "
            "COUNT(*) o FROM estate_module GROUP BY category) t ON t.b=e.bucket "
            "WHERE e.dim='category' AND COALESCE(t.o,0)<>e.expected",
            0,
            "eq",
        ),
        (
            "dim.family.mismatch",
            "byFamily distribution mismatches",
            "SELECT COUNT(*) FROM expected_count e LEFT JOIN (SELECT "
            "COALESCE(family,'unclassified') b, "
            "COUNT(*) o FROM estate_module GROUP BY COALESCE(family,'unclassified')) "
            "t ON t.b=e.bucket "
            "WHERE e.dim='family' AND COALESCE(t.o,0)<>e.expected",
            0,
            "eq",
        ),
        (
            "dim.edge_rel.mismatch",
            "edge-type distribution mismatches",
            "SELECT COUNT(*) FROM expected_count e LEFT JOIN (SELECT rel b, "
            "COUNT(*) o FROM estate_edge GROUP BY rel) t ON t.b=e.bucket "
            "WHERE e.dim='edge_rel' AND COALESCE(t.o,0)<>e.expected",
            0,
            "eq",
        ),
        (
            "dim.mechanism.mismatch",
            "omegaFinal mechanism mismatches",
            "SELECT COUNT(*) FROM expected_count e LEFT JOIN (SELECT mechanism b, "
            "COUNT(*) o FROM omega_final_convergence GROUP BY mechanism) t "
            "ON t.b=e.bucket WHERE e.dim='mechanism' "
            "AND COALESCE(t.o,0)<>e.expected",
            0,
            "eq",
        ),
        (
            "dim.gap_severity.mismatch",
            "gap severity mismatches",
            "SELECT COUNT(*) FROM expected_count e LEFT JOIN (SELECT severity b, "
            "COUNT(*) o FROM estate_gap GROUP BY severity) t ON t.b=e.bucket "
            "WHERE e.dim='gap_severity' AND COALESCE(t.o,0)<>e.expected",
            0,
            "eq",
        ),
        (
            "dim.gap_type.mismatch",
            "gap type mismatches",
            "SELECT COUNT(*) FROM expected_count e LEFT JOIN (SELECT gap b, "
            "COUNT(*) o FROM estate_gap GROUP BY gap) t ON t.b=e.bucket "
            "WHERE e.dim='gap_type' AND COALESCE(t.o,0)<>e.expected",
            0,
            "eq",
        ),
        (
            "dim.cert_rel.mismatch",
            "cert-edge rel distribution mismatches",
            "SELECT COUNT(*) FROM expected_count e LEFT JOIN (SELECT rel b, "
            "COUNT(*) o FROM academy_cert_edge GROUP BY rel) t ON t.b=e.bucket "
            "WHERE e.dim='cert_rel' AND COALESCE(t.o,0)<>e.expected",
            0,
            "eq",
        ),
        # ---- coverage percentages
        (
            "coverage.documentation",
            "documentation coverage %",
            f"SELECT ROUND(100.0*COUNT(*)/{TOTAL},1) FROM {STATE} "
            "WHERE state='DOCUMENTED'",
            cov["documentation"],
            "pct",
        ),
        (
            "coverage.academy",
            "academy coverage %",
            f"SELECT ROUND(100.0*COUNT(*)/{TOTAL},1) FROM {STATE} "
            "WHERE state='ACADEMY_COVERED'",
            cov["academy"],
            "pct",
        ),
        (
            "coverage.tests",
            "test coverage %",
            f"SELECT ROUND(100.0*COUNT(*)/{TOTAL},1) FROM {STATE} "
            "WHERE state='TEST_ARTIFACTS_PRESENT'",
            cov["tests"],
            "pct",
        ),
        (
            "coverage.deployed",
            "deployed-observed coverage %",
            f"SELECT ROUND(100.0*COUNT(*)/{TOTAL},1) FROM {STATE} "
            "WHERE state='DEPLOYED'",
            cov["deployedObserved"],
            "pct",
        ),
        (
            "coverage.audit_indexed",
            "audit-indexed coverage %",
            f"SELECT ROUND(100.0*COUNT(*)/{TOTAL},1) FROM {STATE} "
            "WHERE state='AUDIT_INDEXED'",
            cov["auditIndexed"],
            "pct",
        ),
        # ---- matrix aggregates
        (
            "matrix.fully_complete",
            "modules completion_pct >= 100",
            "SELECT COUNT(*) FROM estate_matrix WHERE completion_pct>=100",
            agg["fullyComplete"],
            "eq",
        ),
        (
            "matrix.partial",
            "modules 0 < completion_pct < 100",
            "SELECT COUNT(*) FROM estate_matrix "
            "WHERE completion_pct>0 AND completion_pct<100",
            agg["partial"],
            "eq",
        ),
        (
            "matrix.avg_completion",
            "average completion %",
            "SELECT ROUND(AVG(completion_pct),1) FROM estate_matrix",
            agg["avgCompletionPct"],
            "pct",
        ),
        (
            "matrix.audit_equals_indexed",
            "matrix.audit=1 minus AUDIT_INDEXED states",
            "SELECT (SELECT COUNT(*) FROM estate_matrix WHERE audit=1) - "
            f"(SELECT COUNT(*) FROM {STATE} WHERE state='AUDIT_INDEXED')",
            0,
            "eq",
        ),
        # ---- relational integrity
        (
            "integrity.edges_dangling",
            "edges referencing unknown modules",
            "SELECT COUNT(*) FROM estate_edge e WHERE "
            "NOT EXISTS (SELECT 1 FROM estate_module m WHERE m.module_id=e.src) OR "
            "NOT EXISTS (SELECT 1 FROM estate_module m WHERE m.module_id=e.dst)",
            0,
            "eq",
        ),
        (
            "integrity.modules_no_states",
            "modules with zero truth-states",
            "SELECT COUNT(*) FROM estate_module m WHERE NOT EXISTS "
            f"(SELECT 1 FROM {STATE} s WHERE s.module_id=m.module_id)",
            0,
            "eq",
        ),
        (
            "integrity.omegafull_orphans",
            "omega_full rows without a module",
            "SELECT COUNT(*) FROM omega_full_capability c WHERE NOT EXISTS "
            "(SELECT 1 FROM estate_module m WHERE m.module_id=c.module_id)",
            0,
            "eq",
        ),
        (
            "integrity.modules_missing_omegafull",
            "modules missing from omega_full",
            "SELECT COUNT(*) FROM estate_module m WHERE NOT EXISTS "
            "(SELECT 1 FROM omega_full_capability c WHERE c.module_id=m.module_id)",
            0,
            "eq",
        ),
        (
            "integrity.certs_missing_course",
            "certifications whose course_id is unknown",
            "SELECT COUNT(*) FROM academy_certification c WHERE c.course_id IS "
            "NOT NULL AND NOT EXISTS "
            "(SELECT 1 FROM academy_course a WHERE a.course_id=c.course_id)",
            0,
            "eq",
        ),
        (
            "integrity.certs_missing_exam",
            "certifications whose exam_id is unknown",
            "SELECT COUNT(*) FROM academy_certification c WHERE c.exam_id IS "
            "NOT NULL AND NOT EXISTS "
            "(SELECT 1 FROM academy_exam x WHERE x.exam_id=c.exam_id)",
            0,
            "eq",
        ),
        (
            "integrity.capstone_pending",
            "capstone certifications awaiting course/exam content (info)",
            "SELECT COUNT(*) FROM academy_certification "
            "WHERE course_id IS NULL OR exam_id IS NULL",
            None,
            "eq",
        ),
        (
            "integrity.exams_orphan_course",
            "exams pointing at unknown course",
            "SELECT COUNT(*) FROM academy_exam x WHERE NOT EXISTS "
            "(SELECT 1 FROM academy_course a WHERE a.course_id=x.course_id)",
            0,
            "eq",
        ),
        (
            "integrity.courses_artifact_gaps",
            "course packages with a missing artefact",
            "SELECT COUNT(*) FROM academy_course WHERE syllabus=0 OR handbook=0 "
            "OR lab_runbook=0 OR mock_exam=0 OR case_scenarios=0 "
            "OR instructor_guide=0",
            0,
            "eq",
        ),
        (
            "integrity.convergence_no_mechanism",
            "convergence rows without a mechanism",
            "SELECT COUNT(*) FROM omega_final_convergence "
            "WHERE mechanism IS NULL OR mechanism=''",
            0,
            "eq",
        ),
        # ---- certification pathway graph (directive §10: deps as data)
        (
            "certgraph.dangling",
            "cert edges referencing unknown certifications",
            "SELECT COUNT(*) FROM academy_cert_edge e WHERE NOT EXISTS (SELECT 1 "
            "FROM academy_certification c WHERE c.certification_id=e.src) OR "
            "NOT EXISTS (SELECT 1 FROM academy_certification c WHERE "
            "c.certification_id=e.dst)",
            0,
            "eq",
        ),
        (
            "certgraph.isolated",
            "certifications with no prerequisite edge at all",
            "SELECT COUNT(*) FROM academy_certification c WHERE NOT EXISTS "
            "(SELECT 1 FROM academy_cert_edge e WHERE e.src=c.certification_id "
            "OR e.dst=c.certification_id)",
            0,
            "eq",
        ),
        (
            "certgraph.roots",
            "root certifications (no inbound edge; foundations)",
            "SELECT COUNT(*) FROM academy_certification c WHERE NOT EXISTS "
            "(SELECT 1 FROM academy_cert_edge e WHERE e.dst=c.certification_id)",
            n_associate,
            "eq",
        ),
        (
            "certgraph.non_root_orphan",
            "non-foundation certs lacking a prerequisite",
            "SELECT COUNT(*) FROM academy_certification c WHERE c.level <> "
            "'associate' AND NOT EXISTS (SELECT 1 FROM academy_cert_edge e "
            "WHERE e.dst=c.certification_id)",
            0,
            "eq",
        ),
        (
            "certgraph.capstone_gate",
            "requires_any edges into KCERT-MASTER-ARCHITECT",
            "SELECT COUNT(*) FROM academy_cert_edge WHERE rel='requires_any' "
            "AND dst='KCERT-MASTER-ARCHITECT'",
            n_architect,
            "eq",
        ),
        (
            "certgraph.requires_any_targets",
            "distinct requires_any targets (capstones only)",
            "SELECT COUNT(DISTINCT dst) FROM academy_cert_edge WHERE "
            "rel='requires_any'",
            1,
            "eq",
        ),
        (
            "certgraph.self_loops",
            "cert edges from a cert to itself",
            "SELECT COUNT(*) FROM academy_cert_edge WHERE src=dst",
            0,
            "eq",
        ),
        (
            "certgraph.cycle",
            "walks reaching depth cap => cycle present",
            "WITH walk(node, depth) AS (SELECT src, 1 FROM "
            "academy_cert_edge UNION ALL SELECT e.src, w.depth+1 FROM "
            "academy_cert_edge e JOIN walk w ON e.dst=w.node WHERE w.depth<60) "
            "SELECT COUNT(*) FROM walk WHERE depth>=60",
            0,
            "eq",
        ),
        (
            "certgraph.longest_path",
            "longest prerequisite chain (edges, info)",
            "WITH walk(node, depth) AS (SELECT src, 1 FROM "
            "academy_cert_edge UNION ALL SELECT e.src, w.depth+1 FROM "
            "academy_cert_edge e JOIN walk w ON e.dst=w.node WHERE w.depth<60) "
            "SELECT COALESCE(MAX(depth),0) FROM walk",
            None,
            "eq",
        ),
        # ---- question bank (directive §12) and mock-exam forms (§13)
        (
            "qbank.per_course_floor",
            "courses below the 50-question floor",
            "SELECT COUNT(*) FROM (SELECT course_id FROM academy_question "
            "GROUP BY course_id HAVING COUNT(*)<50) t",
            0,
            "eq",
        ),
        (
            "qbank.family_floor",
            "certification domains below the 100-question floor",
            "SELECT COUNT(*) FROM (SELECT family FROM academy_question "
            "GROUP BY family HAVING COUNT(*)<100) t",
            0,
            "eq",
        ),
        (
            "qbank.duplicate_fingerprints",
            "duplicate question fingerprints (semantic dup guard)",
            "SELECT COUNT(*) FROM (SELECT fingerprint FROM academy_question "
            "GROUP BY fingerprint HAVING COUNT(*)>1) t",
            0,
            "eq",
        ),
        (
            "qbank.dangling_course",
            "questions referencing unknown courses",
            "SELECT COUNT(*) FROM academy_question q WHERE NOT EXISTS "
            "(SELECT 1 FROM academy_course c WHERE c.course_id=q.course_id)",
            0,
            "eq",
        ),
        (
            "qbank.missing_tags",
            "questions missing competency/objective tagging",
            "SELECT COUNT(*) FROM academy_question WHERE competency IS NULL OR "
            "competency='' OR objective IS NULL OR objective=''",
            0,
            "eq",
        ),
        (
            "qbank.type_diversity",
            "courses with fewer than 3 question types",
            "SELECT COUNT(*) FROM (SELECT course_id FROM academy_question "
            "GROUP BY course_id HAVING COUNT(DISTINCT type)<3) t",
            0,
            "eq",
        ),
        (
            "qbank.uncurated",
            "questions awaiting curation review (info)",
            "SELECT COUNT(*) FROM academy_question WHERE curation_state="
            "'GENERATED_NEEDS_REVIEW'",
            None,
            "eq",
        ),
        (
            "qbank.exam_eligible",
            "exam-eligible (curated-approved) questions (info)",
            "SELECT COUNT(*) FROM academy_question WHERE curation_state="
            "'CURATED_APPROVED'",
            None,
            "eq",
        ),
        (
            "curation.unauthorized_eligible",
            "exam-eligible questions lacking a matching approved ledger " "fingerprint",
            "SELECT COUNT(*) FROM academy_question q WHERE q.curation_state="
            "'CURATED_APPROVED' AND NOT EXISTS (SELECT 1 FROM academy_curation "
            "c WHERE c.question_id=q.question_id AND c.fingerprint="
            "q.fingerprint AND c.action='approved')",
            0,
            "eq",
        ),
        (
            "curation.stale",
            "questions whose approval fingerprint no longer matches (info)",
            "SELECT COUNT(*) FROM academy_question WHERE curation_state="
            "'CURATED_STALE_APPROVAL'",
            None,
            "eq",
        ),
        (
            "qbank.signature_collisions",
            "per-course template-signature collisions (semantic dup surface, " "info)",
            "SELECT COUNT(*) FROM (SELECT course_id, signature FROM "
            "academy_question GROUP BY course_id, signature HAVING COUNT(*)>5) t",
            None,
            "eq",
        ),
        (
            "forms.per_cert",
            "certifications without exactly 5 exam forms",
            "SELECT COUNT(*) FROM academy_certification c WHERE (SELECT "
            "COUNT(*) FROM academy_mock_form f WHERE f.certification_id="
            "c.certification_id)<>5",
            0,
            "eq",
        ),
        (
            "forms.dangling_cert",
            "forms referencing unknown certifications",
            "SELECT COUNT(*) FROM academy_mock_form f WHERE NOT EXISTS "
            "(SELECT 1 FROM academy_certification c WHERE c.certification_id="
            "f.certification_id)",
            0,
            "eq",
        ),
        (
            "forms.pool_insufficient",
            "forms whose questionCount exceeds the tagged pool",
            "SELECT COUNT(*) FROM academy_mock_form WHERE pool_size<" "question_count",
            0,
            "eq",
        ),
        (
            "forms.max_pool_utilization",
            "highest pool draw ratio % (exposure protection, info)",
            "SELECT ROUND(MAX(pool_utilization_pct),1) FROM academy_mock_form",
            None,
            "eq",
        ),
        # ---- OmegaFinal convergence counts (disjoint classes)
        (
            "convergence.deployed",
            "convergence deployed flag",
            "SELECT COUNT(*) FROM omega_final_convergence WHERE deployed=1",
            ofc["deployedObserved"],
            "eq",
        ),
        (
            "convergence.runtime",
            "runtime-orchestrated units",
            "SELECT COUNT(*) FROM omega_final_convergence WHERE mechanism NOT "
            "LIKE 'indexed-only%' AND (mechanism LIKE '%deploy%' OR mechanism "
            "LIKE '%workload%' OR mechanism LIKE '%runtime%')",
            ofc["runtimeOrchestrated"],
            "eq",
        ),
        (
            "convergence.indexed_only",
            "indexed-only units",
            "SELECT COUNT(*) FROM omega_final_convergence WHERE mechanism LIKE "
            "'%indexed-only%'",
            ofc["indexedOnly"],
            "eq",
        ),
        (
            "convergence.unclassified",
            "units neither runtime nor indexed-only",
            "SELECT COUNT(*) FROM omega_final_convergence WHERE mechanism NOT "
            "LIKE 'indexed-only%' AND mechanism NOT LIKE '%deploy%' AND "
            "mechanism NOT LIKE '%workload%' AND mechanism NOT LIKE '%runtime%'",
            ofc.get("unclassified", 0),
            "eq",
        ),
        (
            "convergence.total_disjoint",
            "runtime + indexed + unclassified vs total",
            "SELECT (SELECT COUNT(*) FROM omega_final_convergence WHERE "
            "mechanism NOT LIKE 'indexed-only%' AND (mechanism LIKE '%deploy%' "
            "OR mechanism LIKE '%workload%' OR mechanism LIKE '%runtime%')) + "
            "(SELECT COUNT(*) FROM omega_final_convergence WHERE mechanism LIKE "
            "'%indexed-only%') + (SELECT COUNT(*) FROM omega_final_convergence "
            "WHERE mechanism NOT LIKE 'indexed-only%' AND mechanism NOT LIKE "
            "'%deploy%' AND mechanism NOT LIKE '%workload%' AND mechanism NOT "
            "LIKE '%runtime%')",
            ofc["totalConverged"],
            "eq",
        ),
        # ---- wiring / fan-out / cross-integration
        (
            "wiring.runtime_integrated",
            "runtime-integrated wired units (importable via hosts)",
            "SELECT COUNT(*) FROM omega_final_convergence WHERE mechanism LIKE "
            "'%wired%'",
            None,
            "eq",
        ),
        (
            "fanout.modules_with_edges",
            "modules incident to >=1 dependency edge (info)",
            "SELECT COUNT(*) FROM estate_module m WHERE EXISTS (SELECT 1 FROM "
            "estate_edge e WHERE e.src=m.module_id OR e.dst=m.module_id)",
            None,
            "eq",
        ),
        (
            "fanout.cross_integrated",
            "modules cross-integrated via >=2 edge types (info)",
            "SELECT COUNT(*) FROM (SELECT m.module_id FROM estate_module m "
            "JOIN estate_edge e ON e.src=m.module_id OR e.dst=m.module_id "
            "GROUP BY m.module_id HAVING COUNT(DISTINCT e.rel)>=2) t",
            None,
            "eq",
        ),
        (
            "fanout.edgeless_runtime",
            "runtime-class units with no fan-out edges (info)",
            "SELECT COUNT(*) FROM estate_module m JOIN omega_final_convergence "
            "c ON c.module_id=m.module_id WHERE c.mechanism NOT LIKE "
            "'indexed-only%' AND (c.mechanism LIKE '%deploy%' OR c.mechanism "
            "LIKE '%workload%' OR c.mechanism LIKE '%runtime%') AND NOT EXISTS "
            "(SELECT 1 FROM estate_edge e WHERE e.src=m.module_id OR "
            "e.dst=m.module_id)",
            None,
            "eq",
        ),
        # ---- validation of wired units
        (
            "validated.wired_units",
            "runtime-integrated units with no validation state at all",
            "SELECT COUNT(*) FROM omega_final_convergence c WHERE c.mechanism "
            "LIKE '%wired%' AND NOT EXISTS (SELECT 1 FROM estate_module_state s "
            "WHERE s.module_id=c.module_id AND s.state IN "
            "('SOURCE_VERIFIED','SYNTAX_VERIFIED','BUILDABLE'))",
            0,
            "eq",
        ),
        (
            "validated.wired_source",
            "wired non-code file-units w/o SOURCE_VERIFIED (info)",
            "SELECT COUNT(*) FROM omega_final_convergence c WHERE c.mechanism "
            "LIKE '%wired%' AND NOT EXISTS (SELECT 1 FROM estate_module_state s "
            "WHERE s.module_id=c.module_id AND s.state='SOURCE_VERIFIED')",
            None,
            "eq",
        ),
        (
            "validated.wired_syntax",
            "runtime-integrated units missing SYNTAX_VERIFIED (info)",
            "SELECT COUNT(*) FROM omega_final_convergence c WHERE c.mechanism "
            "LIKE '%wired%' AND NOT EXISTS (SELECT 1 FROM estate_module_state s "
            "WHERE s.module_id=c.module_id AND s.state='SYNTAX_VERIFIED')",
            None,
            "eq",
        ),
        # ---- monitoring posture
        (
            "monitored.observable_runtime",
            "runtime-class units carrying OBSERVABLE (info)",
            "SELECT COUNT(*) FROM omega_final_convergence c WHERE c.mechanism "
            "NOT LIKE 'indexed-only%' AND (c.mechanism LIKE '%deploy%' OR "
            "c.mechanism LIKE '%workload%' OR c.mechanism LIKE '%runtime%') AND "
            "EXISTS (SELECT 1 FROM estate_module_state s WHERE "
            "s.module_id=c.module_id AND s.state='OBSERVABLE')",
            None,
            "eq",
        ),
        (
            "monitored.deployed_ready_gap",
            "DEPLOYED units lacking READY_REPLICAS_OBSERVED (info)",
            "SELECT COUNT(*) FROM omega_final_convergence c WHERE c.deployed=1 "
            "AND NOT EXISTS (SELECT 1 FROM estate_module_state s WHERE "
            "s.module_id=c.module_id AND s.state='READY_REPLICAS_OBSERVED')",
            None,
            "eq",
        ),
        (
            "info.gaps_on_complete",
            "gap rows on completion_pct>=100 modules (info)",
            "SELECT COUNT(*) FROM estate_gap g JOIN estate_module m ON "
            "m.module_id=g.module_id WHERE m.completion_pct>=100",
            None,
            "eq",
        ),
    ]
    return checks


# ---------------------------------------------------------------------------


def _load_json(path: Path) -> Any:
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _b(v: Any) -> Optional[int]:
    """JSON tri-state -> SMALLINT (1/0/NULL)."""
    if v is None:
        return None
    return 1 if v else 0


def build_db(db_path: Path, artifacts: Dict[str, Any]) -> None:
    reg = artifacts["registry"]
    dg = artifacts["graph"]
    cm = artifacts["matrix"]
    gaps = artifacts["gaps"]
    courses = artifacts["courses"]
    exams = artifacts["exams"]
    certs = artifacts["certs"]
    certgraph = artifacts["certgraph"]
    qbank = artifacts["qbank"]
    mockforms = artifacts["mockforms"]
    curation = artifacts["curation"]
    ofull = artifacts["omegafull"]
    ofin = artifacts["omegafinal"]
    audit = artifacts["audit"]

    if db_path.exists():
        db_path.unlink()
    conn = sqlite3.connect(str(db_path))
    try:
        conn.executescript(SQLITE_SCHEMA)
        conn.executescript(SQLITE_INDEXES)
        cur = conn.cursor()

        modules = reg["modules"]
        cur.executemany(
            "INSERT INTO estate_module VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [
                (
                    m["moduleId"],
                    m["name"],
                    m.get("slug"),
                    m.get("kind"),
                    m.get("category"),
                    m.get("family"),
                    m.get("path"),
                    m.get("files"),
                    m.get("sizeBytes"),
                    _b(m.get("fileUnit")),
                    _b(m.get("hasEntrypoint")),
                    m.get("realSrc"),
                    _b(m.get("contractLib")),
                    m.get("completionPct"),
                    m.get("omegaFinalMechanism"),
                    json.dumps(m.get("sourceExtCounts") or {}, sort_keys=True),
                    json.dumps(m.get("contractFiles") or []),
                    json.dumps(m.get("extra") or {}, sort_keys=True),
                )
                for m in modules
            ],
        )
        cur.executemany(
            "INSERT INTO estate_module_state VALUES (?,?)",
            [(m["moduleId"], s) for m in modules for s in m.get("states", [])],
        )
        cur.executemany(
            "INSERT INTO estate_module_signal VALUES (?,?)",
            [(m["moduleId"], s) for m in modules for s in m.get("signals", [])],
        )
        cur.executemany(
            "INSERT INTO estate_module_evidence VALUES (?,?,?)",
            [
                (m["moduleId"], st, json.dumps(ev, sort_keys=True))
                for m in modules
                for st, ev in (m.get("evidence") or {}).items()
            ],
        )
        cur.executemany(
            "INSERT INTO estate_module_academy_family VALUES (?,?)",
            [(m["moduleId"], f) for m in modules for f in m.get("academyFamilies", [])],
        )
        cur.executemany(
            "INSERT INTO estate_edge VALUES (?,?,?,?)",
            [
                (
                    e["from"],
                    e["to"],
                    e["rel"],
                    json.dumps(e.get("evidence") or {}, sort_keys=True),
                )
                for e in dg["edges"]
            ],
        )
        cur.executemany(
            "INSERT INTO estate_matrix VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [
                (
                    r["moduleId"],
                    r["name"],
                    r.get("kind"),
                    r.get("category"),
                    _b(r.get("source")),
                    _b(r.get("build")),
                    _b(r.get("deployConfig")),
                    _b(r.get("deployed")),
                    _b(r.get("connected")),
                    _b(r.get("tests")),
                    _b(r.get("docs")),
                    _b(r.get("academy")),
                    _b(r.get("exam")),
                    _b(r.get("certification")),
                    _b(r.get("observable")),
                    _b(r.get("secured")),
                    _b(r.get("audit")),
                    _b(r.get("ci")),
                    _b(r.get("omegaFull")),
                    _b(r.get("omegaFinal")),
                    r.get("completionPct"),
                )
                for r in cm["rows"]
            ],
        )
        cur.executemany(
            "INSERT INTO estate_gap VALUES (?,?,?,?,?,?,?)",
            [
                (
                    g.get("moduleId"),
                    g.get("name"),
                    g.get("kind"),
                    g.get("gap"),
                    g.get("severity"),
                    g.get("path"),
                    (
                        json.dumps(g.get("detail"))
                        if g.get("detail") is not None
                        else None
                    ),
                )
                for g in gaps["items"]
            ],
        )
        cur.executemany(
            "INSERT INTO academy_course VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [
                (
                    c["courseId"],
                    c.get("family"),
                    c.get("level"),
                    c.get("levelNum"),
                    c.get("title"),
                    c.get("path"),
                    c.get("state"),
                    _b(c.get("artifactCoverage", {}).get("syllabus")),
                    _b(c.get("artifactCoverage", {}).get("handbook")),
                    _b(c.get("artifactCoverage", {}).get("labRunbook")),
                    _b(c.get("artifactCoverage", {}).get("mockExam")),
                    _b(c.get("artifactCoverage", {}).get("caseScenarios")),
                    _b(c.get("artifactCoverage", {}).get("instructorGuide")),
                )
                for c in courses["courses"]
            ],
        )
        cur.executemany(
            "INSERT INTO academy_exam VALUES (?,?,?,?,?,?,?)",
            [
                (
                    x["examId"],
                    x.get("courseId"),
                    x.get("family"),
                    x.get("level"),
                    x.get("type"),
                    x.get("artifact"),
                    x.get("state"),
                )
                for x in exams["exams"]
            ],
        )
        cur.executemany(
            "INSERT INTO academy_certification VALUES (?,?,?,?,?,?,?,?,?)",
            [
                (
                    c["certificationId"],
                    c.get("family"),
                    c.get("level"),
                    c.get("levelNum"),
                    c.get("title"),
                    c.get("courseId"),
                    c.get("examId"),
                    c.get("state"),
                    c.get("credentialService"),
                )
                for c in certs["certifications"]
            ],
        )
        cur.executemany(
            "INSERT INTO academy_cert_edge VALUES (?,?,?)",
            [(e["from"], e["to"], e["rel"]) for e in certgraph["edges"]],
        )
        cur.executemany(
            "INSERT INTO academy_question VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [
                (
                    q["questionId"],
                    q["courseId"],
                    q.get("family"),
                    q.get("level"),
                    q.get("levelNum"),
                    q.get("type"),
                    q.get("difficulty"),
                    q.get("competency"),
                    q.get("objective"),
                    json.dumps(q.get("moduleRefs") or []),
                    q.get("stem"),
                    json.dumps(q.get("options") or []),
                    (
                        json.dumps(q.get("answer"))
                        if isinstance(q.get("answer"), (list, dict))
                        else q.get("answer")
                    ),
                    q.get("explanation"),
                    q.get("fingerprint"),
                    q.get("signature"),
                    q.get("curationState"),
                    q.get("version"),
                )
                for q in qbank["questions"]
            ],
        )
        cur.executemany(
            "INSERT INTO academy_curation VALUES (?,?,?,?,?,?)",
            [
                (
                    d["questionId"],
                    d.get("fingerprint"),
                    d.get("action"),
                    d.get("reviewer"),
                    d.get("decidedAt"),
                    d.get("note"),
                )
                for d in curation.get("decisions", [])
            ],
        )
        cur.executemany(
            "INSERT INTO academy_mock_form VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [
                (
                    f["formId"],
                    f["certificationId"],
                    f.get("family"),
                    f.get("type"),
                    f.get("questionCount"),
                    f.get("timeLimitMin"),
                    f.get("passMarkPct"),
                    f.get("attemptPolicy", {}).get("maxAttempts"),
                    f.get("attemptPolicy", {}).get("cooldownHours"),
                    json.dumps(f.get("pool") or {}),
                    f.get("pool", {}).get("maxLevelNum"),
                    f.get("poolSize"),
                    f.get("poolUtilizationPct"),
                    f.get("seed"),
                    f.get("curationState"),
                )
                for f in mockforms["forms"]
            ],
        )
        cur.executemany(
            "INSERT INTO omega_full_capability VALUES (?,?,?,?,?,?)",
            [
                (
                    c["moduleId"],
                    c.get("name"),
                    c.get("kind"),
                    c.get("category"),
                    c.get("family"),
                    c.get("path"),
                )
                for c in ofull["capabilities"]
            ],
        )
        cur.executemany(
            "INSERT INTO omega_final_convergence VALUES (?,?,?,?)",
            [
                (
                    c["moduleId"],
                    c.get("name"),
                    c.get("mechanism"),
                    _b(c.get("deployed")),
                )
                for c in ofin["convergence"]
            ],
        )

        # expected_count dimension buckets
        ec: List[Tuple[str, str, int]] = []
        for dim, counts in (
            ("kind", reg["counts"]["byKind"]),
            ("category", reg["counts"]["byCategory"]),
            ("family", reg["counts"]["byFamily"]),
        ):
            ec += [(dim, k, v) for k, v in counts.items()]
        ec += [("edge_rel", k, v) for k, v in dg["edgeTypes"].items()]
        ec += [("mechanism", k, v) for k, v in ofin["mechanisms"].items()]
        ec += [("gap_severity", k, v) for k, v in gaps["counts"]["bySeverity"].items()]
        ec += [("gap_type", k, v) for k, v in gaps["counts"]["byGap"].items()]
        ec += [("cert_rel", k, v) for k, v in certgraph["counts"]["relTypes"].items()]
        cur.executemany("INSERT INTO expected_count VALUES (?,?,?)", ec)

        conn.commit()
    finally:
        conn.close()


def run_audit(db_path: Path, artifacts: Dict[str, Any]) -> Dict[str, Any]:
    reg, dg, cm = artifacts["registry"], artifacts["graph"], artifacts["matrix"]
    gaps, courses = artifacts["gaps"], artifacts["courses"]
    exams, certs = artifacts["exams"], artifacts["certs"]
    certgraph = artifacts["certgraph"]
    qbank = artifacts["qbank"]
    mockforms = artifacts["mockforms"]
    ofull, ofin = artifacts["omegafull"], artifacts["omegafinal"]
    audit = artifacts["audit"]

    subs = {
        "__MODULES__": len(reg["modules"]),
        "__STATES__": sum(len(m.get("states", [])) for m in reg["modules"]),
        "__EDGES__": len(dg["edges"]),
        "__MATRIX__": len(cm["rows"]),
        "__GAPS__": len(gaps["items"]),
        "__COURSES__": len(courses["courses"]),
        "__EXAMS__": len(exams["exams"]),
        "__CERTS__": len(certs["certifications"]),
        "__CERTEDGES__": len(certgraph["edges"]),
        "__QUESTIONS__": len(qbank["questions"]),
        "__MOCKFORMS__": len(mockforms["forms"]),
        "__OMEGAFULL__": len(ofull["capabilities"]),
        "__OMEGAFINAL__": len(ofin["convergence"]),
    }

    conn = sqlite3.connect(str(db_path))
    results: List[Dict[str, Any]] = []
    try:
        for cid, metric, sql, expected, cmp in _checks(
            audit, dg, cm, gaps, ofin, certs, certgraph
        ):
            if isinstance(expected, str) and expected in subs:
                expected = subs[expected]
            observed = conn.execute(sql).fetchone()[0]
            if expected is None:
                status = "INFO"
            elif cmp == "pct":
                status = (
                    "PASS" if abs(float(observed) - float(expected)) <= 0.05 else "FAIL"
                )
            else:
                status = "PASS" if observed == expected else "FAIL"
            results.append(
                {
                    "check_id": cid,
                    "metric": metric,
                    "sql": sql,
                    "expected": expected,
                    "observed": observed,
                    "status": status,
                }
            )
            conn.execute(
                "INSERT INTO audit_reconciliation VALUES (?,?,?,?,?,?)",
                (cid, metric, json.dumps(expected), json.dumps(observed), status, sql),
            )
        conn.commit()
    finally:
        conn.close()

    passed = sum(1 for r in results if r["status"] == "PASS")
    failed = sum(1 for r in results if r["status"] == "FAIL")
    return {
        "schema": "korenet.master-quantum-sovereign-global-audit-sql/v1",
        "generated": datetime.now(timezone.utc).isoformat(),
        "method": (
            "Relational re-verification: every estate artifact was loaded into "
            "SQL tables and every published audit figure recomputed from raw "
            "rows. Comparisons run inside SQL against expected_count buckets "
            "and the JSON-published reconciliation values."
        ),
        "engine": f"sqlite {sqlite3.sqlite_version}",
        "database": os.path.relpath(str(db_path), str(REPO_ROOT)),
        "sourceArtifacts": {
            k: os.path.relpath(str(v), str(REPO_ROOT)) for k, v in ARTIFACTS.items()
        },
        "verdict": "PASS" if failed == 0 else "FAIL",
        "totals": {
            "checks": len(results),
            "passed": passed,
            "failed": failed,
            "info": len(results) - passed - failed,
        },
        "integrityFindings": [r["check_id"] for r in results if r["status"] == "FAIL"],
        "checks": results,
    }


def emit_queries_sql(checks: List[Dict[str, Any]], path: Path) -> None:
    """Write the full audit as executable Azure SQL (T-SQL), schema-qualified."""
    lines = [
        "-- KoreNet OMEGAFINAL / OMEGAFULL master audit expressed in SQL.",
        "-- Generated by Scripts/build_estate_audit_sql.py — do not hand-edit.",
        "-- Target: Azure SQL (KoreNetProd), schema estate_audit",
        "-- (DDL: estate/sql/schema.sql). Read-only SELECTs; running them is a",
        "-- governed runbook step — the builder never executes this file.",
        "-- The same statements, unqualified, run locally on SQLite",
        "-- (estate/sql/estate_audit.db).",
        "--",
        "-- Convention: expected_count(dim,bucket,expected) carries every",
        "-- published JSON count; each SELECT returns the observed figure.",
        "",
        "SET NOCOUNT ON;",
        "",
    ]
    for c in checks:
        exp = c["expected"]
        lines.append(
            f"-- {c['check_id']} :: {c['metric']} "
            f"(expected={exp}, observed={c['observed']}, {c['status']})"
        )
        lines.append(qualify_for_azure_sql(c["sql"].rstrip(";")) + ";")
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def snapshot_checks(
    artifacts: Dict[str, Any], snapshot: Dict[str, Any]
) -> List[Dict[str, Any]]:
    """Current check SQL annotated with a published audit snapshot's results.

    Used by ``--sql-artifacts-only``: the SQL text comes from this builder, the
    expected/observed/status annotations from the snapshot (no DB rebuild).
    """
    prior = {c["check_id"]: c for c in snapshot.get("checks", [])}
    out: List[Dict[str, Any]] = []
    for cid, metric, sql, _expected, _cmp in _checks(
        artifacts["audit"],
        artifacts["graph"],
        artifacts["matrix"],
        artifacts["gaps"],
        artifacts["omegafinal"],
        artifacts["certs"],
        artifacts["certgraph"],
    ):
        p = prior.get(cid)
        out.append(
            {
                "check_id": cid,
                "metric": metric,
                "sql": sql,
                "expected": p.get("expected") if p else None,
                "observed": p.get("observed") if p else None,
                "status": p.get("status") if p else "NOT_IN_SNAPSHOT",
            }
        )
    return out


def emit_report(result: Dict[str, Any], path: Path) -> None:
    lines = [
        "# Estate SQL Audit — OMEGAFINAL / OMEGAFULL Master Quantum Sovereign Global Audit",
        "",
        f"- Generated: `{result['generated']}`",
        f"- Engine: `{result['engine']}`",
        f"- Database: `{result['database']}`",
        f"- Verdict: **{result['verdict']}** "
        f"({result['totals']['passed']}/{result['totals']['checks']} checks passed, "
        f"{result['totals']['info']} informational)",
        "",
        "| Check | Metric | Expected | Observed | Status |",
        "|---|---|---|---|---|",
    ]
    for c in result["checks"]:
        exp = c["expected"] if c["expected"] is not None else "—"
        lines.append(
            f"| `{c['check_id']}` | {c['metric']} | {exp} | "
            f"{c['observed']} | {c['status']} |"
        )
    lines += [
        "",
        "## Notes",
        "",
        "- The SQL layer is a **relational reconciliation audit**: it re-proves "
        "every published count/percentage from raw rows and enforces "
        "referential integrity across registry, graph, matrix, gap register, "
        "academy catalogs and both Omega manifests.",
        "- On-disk re-verification of evidence paths remains the job of "
        "`Scripts/build_universal_estate.py` (JSON audit). This SQL audit does "
        "not re-read the filesystem.",
        "- `PRODUCTION_VERIFIED` is asserted at **0 by policy** — external "
        "sign-off is required before any unit may claim it.",
        "- Azure SQL (KoreNetProd): apply `estate/sql/schema.sql` (schema "
        "`estate_audit`), load the tables and run `estate/sql/audit_queries.sql` "
        "under the governed runbook; `--azure-sql` reports load readiness only.",
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


def try_azure_sql_load() -> Dict[str, Any]:
    """Report Azure SQL load readiness; never connects, never executes SQL.

    Loading the estate_audit schema into Azure SQL (KoreNetProd) is a governed
    runbook step. This only resolves whether a connection string is available
    via Scripts/_sql_env.py (the value is never printed or returned).
    """
    if str(SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPTS_DIR))
    try:
        from _sql_env import try_sql_connection_string
    except ImportError:
        return {"status": "skipped", "reason": "Scripts/_sql_env.py not importable"}
    if not try_sql_connection_string():
        return {
            "status": "skipped",
            "reason": "no Azure SQL connection string resolvable "
            "(set KORENET_SQL_CONNECTION_STRING)",
        }
    return {
        "status": "prepared",
        "target": "azure-sql",
        "schema": AZURE_SQL_SCHEMA_NAME,
        "ddl": os.path.relpath(str(SCHEMA_SQL_OUT), str(REPO_ROOT)),
        "queries": os.path.relpath(str(QUERIES_SQL_OUT), str(REPO_ROOT)),
        "reason": "connection string resolvable; load is a governed runbook "
        "step and was not executed by this builder",
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "--db",
        default=str(DB_PATH),
        help="SQLite output path (default estate/sql/estate_audit.db)",
    )
    ap.add_argument(
        "--azure-sql",
        action="store_true",
        help="Report Azure SQL (estate_audit) load readiness; never executes SQL",
    )
    ap.add_argument(
        "--sql-artifacts-only",
        action="store_true",
        help="Re-emit schema.sql + audit_queries.sql only, annotated from the "
        "published audit JSON snapshot (no DB rebuild, no data refresh)",
    )
    args = ap.parse_args(argv)

    missing = [k for k, p in ARTIFACTS.items() if not p.exists()]
    if missing:
        print(json.dumps({"ok": False, "missing_artifacts": missing}))
        return 2

    artifacts = {k: _load_json(p) for k, p in ARTIFACTS.items()}
    SQL_DIR.mkdir(parents=True, exist_ok=True)

    if args.sql_artifacts_only:
        if not AUDIT_JSON_OUT.exists():
            print(json.dumps({"ok": False, "missing_artifacts": ["audit_sql_json"]}))
            return 2
        snapshot = _load_json(AUDIT_JSON_OUT)
        SCHEMA_SQL_OUT.write_text(azure_sql_schema(), encoding="utf-8")
        emit_queries_sql(snapshot_checks(artifacts, snapshot), QUERIES_SQL_OUT)
        print(
            json.dumps(
                {
                    "ok": True,
                    "mode": "sql-artifacts-only",
                    "snapshot": snapshot.get("generated"),
                    "written": [
                        os.path.relpath(str(SCHEMA_SQL_OUT), str(REPO_ROOT)),
                        os.path.relpath(str(QUERIES_SQL_OUT), str(REPO_ROOT)),
                    ],
                },
                indent=2,
            )
        )
        return 0

    db_path = Path(args.db)
    build_db(db_path, artifacts)
    result = run_audit(db_path, artifacts)

    SCHEMA_SQL_OUT.write_text(azure_sql_schema(), encoding="utf-8")
    emit_queries_sql(result["checks"], QUERIES_SQL_OUT)
    emit_report(result, REPORT_MD)

    azure = try_azure_sql_load() if args.azure_sql else {"status": "not-requested"}
    result["azure_sql_load"] = azure
    AUDIT_JSON_OUT.write_text(json.dumps(result, indent=2), encoding="utf-8")

    print(
        json.dumps(
            {
                "ok": result["verdict"] == "PASS",
                "verdict": result["verdict"],
                "checks": result["totals"],
                "database": result["database"],
                "failures": result["integrityFindings"],
                "azure_sql_load": azure,
            },
            indent=2,
        )
    )
    return 0 if result["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
