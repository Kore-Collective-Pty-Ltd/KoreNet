SET NOCOUNT ON;
SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF SCHEMA_ID(N'koreacademy') IS NULL
    THROW 51000, 'Provision the koreacademy schema through the approved migration service first.', 1;

IF OBJECT_ID(N'koreacademy.learners', N'U') IS NULL
    CREATE TABLE koreacademy.learners (
        email nvarchar(320) COLLATE Latin1_General_100_BIN2 NOT NULL PRIMARY KEY
    );

IF OBJECT_ID(N'koreacademy.enrollments', N'U') IS NULL
    CREATE TABLE koreacademy.enrollments (
        email nvarchar(320) COLLATE Latin1_General_100_BIN2 NOT NULL,
        course_id nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
        PRIMARY KEY (email, course_id),
        FOREIGN KEY (email) REFERENCES koreacademy.learners(email)
    );

IF OBJECT_ID(N'koreacademy.attempts', N'U') IS NULL
    CREATE TABLE koreacademy.attempts (
        attempt_id bigint IDENTITY PRIMARY KEY,
        email nvarchar(320) COLLATE Latin1_General_100_BIN2 NOT NULL,
        course_id nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
        score int NOT NULL CHECK (score BETWEEN 0 AND 100),
        passed bit NOT NULL,
        FOREIGN KEY (email) REFERENCES koreacademy.learners(email)
    );

IF OBJECT_ID(N'koreacademy.credentials', N'U') IS NULL
    CREATE TABLE koreacademy.credentials (
        email nvarchar(320) COLLATE Latin1_General_100_BIN2 NOT NULL,
        course_id nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
        credential_id nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL UNIQUE,
        score int NOT NULL CHECK (score BETWEEN 0 AND 100),
        payload_json nvarchar(max) NOT NULL CHECK (ISJSON(payload_json)=1),
        PRIMARY KEY (email, course_id),
        FOREIGN KEY (email) REFERENCES koreacademy.learners(email)
    );

IF OBJECT_ID(N'koreacademy.exam_forms', N'U') IS NULL
    CREATE TABLE koreacademy.exam_forms (
        form_id nvarchar(80) COLLATE Latin1_General_100_BIN2 NOT NULL PRIMARY KEY,
        payload_json nvarchar(max) NOT NULL CHECK (ISJSON(payload_json)=1)
    );

IF OBJECT_ID(N'koreacademy.exam_grades', N'U') IS NULL
    CREATE TABLE koreacademy.exam_grades (
        form_id nvarchar(80) COLLATE Latin1_General_100_BIN2 NOT NULL PRIMARY KEY,
        payload_json nvarchar(max) NOT NULL CHECK (ISJSON(payload_json)=1),
        FOREIGN KEY (form_id) REFERENCES koreacademy.exam_forms(form_id)
    );

IF OBJECT_ID(N'koreacademy.exam_attempts', N'U') IS NULL
BEGIN
    CREATE TABLE koreacademy.exam_attempts (
        attempt_id bigint IDENTITY PRIMARY KEY,
        attempt_key nvarchar(512) COLLATE Latin1_General_100_BIN2 NOT NULL,
        form_id nvarchar(80) COLLATE Latin1_General_100_BIN2 NOT NULL,
        payload_json nvarchar(max) NOT NULL CHECK (ISJSON(payload_json)=1)
    );
    CREATE UNIQUE INDEX UX_exam_attempt_form ON koreacademy.exam_attempts(attempt_key,form_id);
END;
IF OBJECT_ID(N'koreacademy.exam_exposure', N'U') IS NULL
    CREATE TABLE koreacademy.exam_exposure (
        question_id nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL PRIMARY KEY,
        exposure bigint NOT NULL CHECK (exposure >= 0)
    );
COMMIT TRANSACTION;
