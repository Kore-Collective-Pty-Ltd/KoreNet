SET NOCOUNT ON;
SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF SCHEMA_ID(N'koreacademy') IS NULL
    THROW 51000, 'Provision the koreacademy schema through the approved migration service first.', 1;
IF OBJECT_ID(N'koreacademy.exam_forms', N'U') IS NULL
    THROW 51001, 'Apply 001_academy_mssql.sql before 003_academy_agent_certifications.sql.', 1;

IF OBJECT_ID(N'koreacademy.agent_certifications', N'U') IS NULL
BEGIN
    CREATE TABLE koreacademy.agent_certifications (
        certification_id nvarchar(80) COLLATE Latin1_General_100_BIN2 NOT NULL PRIMARY KEY,
        agent nvarchar(160) COLLATE Latin1_General_100_BIN2 NOT NULL,
        level nvarchar(32) COLLATE Latin1_General_100_BIN2 NOT NULL,
        status nvarchar(32) COLLATE Latin1_General_100_BIN2 NOT NULL,
        payload_json nvarchar(max) NOT NULL CHECK (ISJSON(payload_json)=1),
        updated_at datetime2(3) NOT NULL CONSTRAINT DF_agent_certifications_updated DEFAULT SYSUTCDATETIME()
    );
    CREATE INDEX IX_agent_certifications_agent ON koreacademy.agent_certifications(agent, status);
END;
COMMIT TRANSACTION;
