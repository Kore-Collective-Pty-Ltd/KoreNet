SET NOCOUNT ON;
SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF SCHEMA_ID(N'koreacademy') IS NULL
    THROW 51000, 'Provision the koreacademy schema through the approved migration service first.', 1;
IF OBJECT_ID(N'koreacademy.exam_forms', N'U') IS NULL
    THROW 51001, 'Apply 001_academy_mssql.sql before 002_academy_assessments_mssql.sql.', 1;

IF OBJECT_ID(N'koreacademy.proctor_sessions', N'U') IS NULL
BEGIN
    CREATE TABLE koreacademy.proctor_sessions (
        session_id nvarchar(80) COLLATE Latin1_General_100_BIN2 NOT NULL PRIMARY KEY,
        form_id nvarchar(80) COLLATE Latin1_General_100_BIN2 NOT NULL,
        candidate nvarchar(320) COLLATE Latin1_General_100_BIN2 NOT NULL,
        status nvarchar(32) COLLATE Latin1_General_100_BIN2 NOT NULL,
        verdict nvarchar(32) COLLATE Latin1_General_100_BIN2 NULL,
        integrity_score int NOT NULL CHECK (integrity_score BETWEEN 0 AND 100),
        payload_json nvarchar(max) NOT NULL CHECK (ISJSON(payload_json)=1),
        updated_at datetime2(3) NOT NULL CONSTRAINT DF_proctor_sessions_updated DEFAULT SYSUTCDATETIME(),
        FOREIGN KEY (form_id) REFERENCES koreacademy.exam_forms(form_id)
    );
    CREATE UNIQUE INDEX UX_proctor_sessions_form ON koreacademy.proctor_sessions(form_id);
    CREATE INDEX IX_proctor_sessions_candidate ON koreacademy.proctor_sessions(candidate);
END;

IF OBJECT_ID(N'koreacademy.viva_sessions', N'U') IS NULL
BEGIN
    CREATE TABLE koreacademy.viva_sessions (
        viva_id nvarchar(80) COLLATE Latin1_General_100_BIN2 NOT NULL PRIMARY KEY,
        candidate nvarchar(320) COLLATE Latin1_General_100_BIN2 NOT NULL,
        target nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
        status nvarchar(32) COLLATE Latin1_General_100_BIN2 NOT NULL,
        payload_json nvarchar(max) NOT NULL CHECK (ISJSON(payload_json)=1),
        updated_at datetime2(3) NOT NULL CONSTRAINT DF_viva_sessions_updated DEFAULT SYSUTCDATETIME()
    );
    CREATE INDEX IX_viva_sessions_candidate ON koreacademy.viva_sessions(candidate, target);
END;

IF OBJECT_ID(N'koreacademy.passport_snapshots', N'U') IS NULL
BEGIN
    CREATE TABLE koreacademy.passport_snapshots (
        passport_id nvarchar(80) COLLATE Latin1_General_100_BIN2 NOT NULL,
        version_no int NOT NULL,
        signature nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
        payload_json nvarchar(max) NOT NULL CHECK (ISJSON(payload_json)=1),
        created_at datetime2(3) NOT NULL CONSTRAINT DF_passport_snapshots_created DEFAULT SYSUTCDATETIME(),
        PRIMARY KEY (passport_id, version_no)
    );
END;
COMMIT TRANSACTION;
