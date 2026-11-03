-- =====================================================================
-- Fragment 032 — Kore Academy integration (§50)
-- Engine: Microsoft SQL Server 2022+ / Azure SQL Database ONLY.
-- Depends on: 001_universal_onboarding_mssql.sql (registry + onboarding schemas).
-- Tables:
--   registry.training_courses      — course catalogue (course_key unique)
--   onboarding.training_assignments — trainee × course per onboarding,
--                                     blocks activation until COMPLETED
-- =====================================================================
SET NOCOUNT ON;
GO

-- ---------- registry.training_courses ----------
CREATE TABLE registry.training_courses (
    course_id        uniqueidentifier NOT NULL CONSTRAINT PK_training_courses PRIMARY KEY DEFAULT NEWID(),
    course_key       nvarchar(128)  NOT NULL,
    title            nvarchar(256)  NOT NULL,
    domain           nvarchar(64)   NOT NULL CONSTRAINT DF_tcourses_domain DEFAULT '',
    level            nvarchar(32)   NOT NULL CONSTRAINT DF_tcourses_level DEFAULT 'foundation'
                     CONSTRAINT CK_tcourses_level CHECK (level IN ('foundation','intermediate','advanced')),
    duration_minutes int            NOT NULL CONSTRAINT DF_tcourses_duration DEFAULT 0,
    active           bit            NOT NULL CONSTRAINT DF_tcourses_active DEFAULT 1,
    created_at       datetime2      NOT NULL CONSTRAINT DF_tcourses_created DEFAULT SYSUTCDATETIME(),
    updated_at       datetime2      NOT NULL CONSTRAINT DF_tcourses_updated DEFAULT SYSUTCDATETIME(),
    row_version      rowversion     NOT NULL,
    CONSTRAINT UQ_training_courses_key UNIQUE (course_key)
);
CREATE INDEX IX_training_courses_domain ON registry.training_courses (domain, active);
GO

-- ---------- onboarding.training_assignments ----------
CREATE TABLE onboarding.training_assignments (
    assignment_id  uniqueidentifier NOT NULL CONSTRAINT PK_training_assign PRIMARY KEY DEFAULT NEWID(),
    onboarding_id  nvarchar(64)   NOT NULL,
    trainee_ref    nvarchar(128)  NOT NULL CONSTRAINT DF_tassign_trainee DEFAULT '',
    role           nvarchar(64)   NOT NULL CONSTRAINT DF_tassign_role DEFAULT '',
    course_key     nvarchar(128)  NOT NULL,
    source         nvarchar(32)   NOT NULL CONSTRAINT DF_tassign_source DEFAULT 'template'
                   CONSTRAINT CK_tassign_source CHECK (source IN ('template','capability','module','role','jurisdiction')),
    state          nvarchar(16)   NOT NULL CONSTRAINT DF_tassign_state DEFAULT 'ASSIGNED'
                   CONSTRAINT CK_tassign_state CHECK (state IN ('ASSIGNED','IN_PROGRESS','COMPLETED','FAILED','EXPIRED')),
    score          int            NULL
                   CONSTRAINT CK_tassign_score CHECK (score IS NULL OR (score >= 0 AND score <= 100)),
    assigned_by    nvarchar(256)  NOT NULL CONSTRAINT DF_tassign_by DEFAULT '',
    assigned_at    datetime2      NOT NULL CONSTRAINT DF_tassign_at DEFAULT SYSUTCDATETIME(),
    completed_at   datetime2      NULL,
    row_version    rowversion     NOT NULL,
    -- Idempotent assignment: one row per onboarding × trainee × course.
    CONSTRAINT UQ_tassign_unique UNIQUE (onboarding_id, trainee_ref, course_key)
);
CREATE INDEX IX_tassign_onboarding_state ON onboarding.training_assignments (onboarding_id, state);
CREATE INDEX IX_tassign_trainee ON onboarding.training_assignments (trainee_ref);
GO
