"""Durable SQL Server academy storage; never falls back after a SQL failure."""

import json
import os
import re
import struct
import threading
import time
from contextlib import closing, contextmanager
from typing import Any, Dict, Optional
from uuid import uuid4

from korenet_observability import KoreSovereignLogger
from store import LearnerStore

_LOGGER = KoreSovereignLogger("koreacademy-sql-store")
_EXPECTED_TABLES = 11
_SQL_SCOPE = "https://database.windows.net/.default"
_TOKEN_ATTR = 1256  # SQL_COPT_SS_ACCESS_TOKEN
_LEARNER = (
    "INSERT INTO koreacademy.learners(email) SELECT ? WHERE NOT EXISTS "
    "(SELECT 1 FROM koreacademy.learners WITH (UPDLOCK,HOLDLOCK) WHERE email=?)"
)


def _normalize_ado_to_odbc(dsn: str) -> str:
    """Translate ADO.NET-style attributes into ODBC Driver 18 equivalents."""
    if not dsn:
        return dsn
    out = dsn
    out = re.sub(
        r"(?i)(?:^|;)\s*Authentication\s*=\s*Active Directory Service Principal\s*;",
        ";Authentication=ActiveDirectoryServicePrincipal;",
        out,
    )
    out = re.sub(
        r"(?i)(?:^|;)\s*Authentication\s*=\s*Active Directory Default\s*;",
        ";Authentication=ActiveDirectoryDefault;",
        out,
    )
    out = re.sub(r"(?i)(?:^|;)\s*User Id\s*=", ";UID=", out)
    out = re.sub(r"(?i)(?:^|;)\s*Password\s*=", ";PWD=", out)
    out = re.sub(
        r"(?i)(?:^|;)\s*Encrypt\s*=\s*(True|False)\s*;",
        lambda m: f";Encrypt={'yes' if m.group(1).lower() == 'true' else 'no'};",
        out,
    )
    out = re.sub(
        r"(?i)(?:^|;)\s*TrustServerCertificate\s*=\s*(True|False)\s*;",
        lambda m: f";TrustServerCertificate={'yes' if m.group(1).lower() == 'true' else 'no'};",
        out,
    )
    out = re.sub(r"(?i)(?:^|;)\s*Server\s*=\s*tcp:", ";Server=", out)
    if not re.search(r"(?i)(?:^|;)\s*Driver\s*=", out):
        out = "Driver={ODBC Driver 18 for SQL Server};" + out.lstrip(";")
    return out


def _needs_entra_token(dsn: str) -> bool:
    """Azure SQL without an explicit auth mode or password -> token auth."""
    low = dsn.lower()
    return "database.windows.net" in low and not re.search(
        r"(?:^|;)\s*(authentication|pwd|password|trusted_connection)\s*=", low
    )


def _token_login(odbc_dsn: str) -> tuple:
    """Return (dsn, use_token, client_id, client_secret).

    ODBC Driver 18's ActiveDirectory* login modes intermittently hang until the
    login timeout (HYT00) against Azure SQL and reject the .NET
    "Active Directory Default" mode outright, so any Entra mode is served with
    an azure-identity access token instead: the service principal from the DSN
    when UID/PWD are present, otherwise DefaultAzureCredential.
    """
    parts = [part for part in odbc_dsn.split(";") if part.strip()]
    options = {
        part.split("=", 1)[0].strip().lower(): part.split("=", 1)[-1].strip()
        for part in parts
    }
    auth = options.get("authentication", "").replace(" ", "").lower()
    if not (
        auth.startswith("activedirectory")
        or (_needs_entra_token(odbc_dsn) and "uid" not in options)
    ):
        return odbc_dsn, False, None, None
    kept = [
        part
        for part in parts
        if part.split("=", 1)[0].strip().lower() not in {"authentication", "uid", "pwd"}
    ]
    return (
        ";".join(kept) + ";",
        True,
        options.get("uid") or None,
        options.get("pwd") or None,
    )


_TOKEN_CACHE: Dict[str, Any] = {}
_TOKEN_LOCK = threading.Lock()


def _entra_token_attrs(
    client_id: Optional[str] = None, client_secret: Optional[str] = None
) -> Dict[int, bytes]:
    cache_key = client_id or "default"
    with _TOKEN_LOCK:
        cached = _TOKEN_CACHE.get(cache_key)
        # Refresh 5 minutes before expiry; a pooled process otherwise re-authenticates per call.
        if cached is None or time.time() > cached[1] - 300:
            if client_id and client_secret:
                from azure.identity import ClientSecretCredential

                credential = ClientSecretCredential(
                    os.environ["AZURE_TENANT_ID"], client_id, client_secret
                )
            else:
                from azure.identity import DefaultAzureCredential

                credential = DefaultAzureCredential(
                    exclude_interactive_browser_credential=True
                )
            access = credential.get_token(_SQL_SCOPE)
            cached = (access.token, access.expires_on)
            _TOKEN_CACHE[cache_key] = cached
        token = cached[0]
    exptoken = b"".join(bytes([b, 0]) for b in token.encode())
    return {_TOKEN_ATTR: struct.pack(f"<i{len(exptoken)}s", len(exptoken), exptoken)}


class MssqlLearnerStore(LearnerStore):
    backend = "mssql"

    def __init__(self, connection_string: str):
        if not connection_string.strip():
            raise ValueError("An ODBC SQL Server connection string is required")
        self._dsn, self._entra, self._client_id, self._client_secret = _token_login(
            _normalize_ado_to_odbc(connection_string)
        )

    @contextmanager
    def _operation(self, operation: str, correlation_id: Optional[str] = None):
        try:
            import pyodbc

            timeout = 2 if operation == "health" else 10
            kwargs: Dict[str, Any] = {"timeout": timeout, "autocommit": False}
            if self._entra:
                kwargs["attrs_before"] = _entra_token_attrs(
                    self._client_id, self._client_secret
                )
            with closing(pyodbc.connect(self._dsn, **kwargs)) as connection:
                connection.timeout = timeout
                with connection:
                    yield connection.cursor()
        except Exception as error:
            _LOGGER.error(
                "SQL academy operation failed; no volatile fallback",
                operation=operation,
                correlationId=correlation_id or str(uuid4()),
                category="infrastructure",
                errorType=type(error).__name__,
                backend=self.backend,
            )
            raise RuntimeError(f"SQL academy operation failed: {operation}") from None

    @staticmethod
    def _score(score):
        if type(score) is not int or not 0 <= score <= 100:
            raise ValueError("Score must be an integer between 0 and 100")
        return score

    def record_enrollment(self, email, course_id, *, correlation_id=None):
        with self._operation("record_enrollment", correlation_id) as cursor:
            cursor.execute(_LEARNER, email, email)
            cursor.execute(
                "INSERT INTO koreacademy.enrollments(email,course_id) SELECT ?,? "
                "WHERE NOT EXISTS (SELECT 1 FROM koreacademy.enrollments "
                "WITH (UPDLOCK,HOLDLOCK) WHERE email=? AND course_id=?)",
                email,
                course_id,
                email,
                course_id,
            )

    def record_attempt(self, email, course_id, score, passed, *, correlation_id=None):
        score = self._score(score)
        with self._operation("record_attempt", correlation_id) as cursor:
            cursor.execute(_LEARNER, email, email)
            cursor.execute(
                "INSERT INTO koreacademy.attempts(email,course_id,score,passed) VALUES (?,?,?,?)",
                email,
                course_id,
                score,
                bool(passed),
            )

    def save_credential(self, email, record: Dict[str, Any]):
        score = self._score(record.get("score", 0))
        if record.get("email") != email:
            raise ValueError("Credential subject does not match the learner")
        course_id = record["course_id"]
        payload = json.dumps(record)
        with self._operation("save_credential") as cursor:
            cursor.execute(_LEARNER, email, email)
            row = cursor.execute(
                "SELECT score,payload_json FROM koreacademy.credentials WITH (UPDLOCK,HOLDLOCK) "
                "WHERE email=? AND course_id=?",
                email,
                course_id,
            ).fetchone()
            if row is not None and row[0] > score:
                return json.loads(row[1])
            if row is None:
                cursor.execute(
                    "INSERT INTO koreacademy.credentials(email,course_id,credential_id,score,payload_json) "
                    "VALUES (?,?,?,?,?)",
                    email,
                    course_id,
                    record["credential_id"],
                    score,
                    payload,
                )
            else:
                cursor.execute(
                    "UPDATE koreacademy.credentials SET credential_id=?,score=?,payload_json=? "
                    "WHERE email=? AND course_id=?",
                    record["credential_id"],
                    score,
                    payload,
                    email,
                    course_id,
                )
        return dict(record)

    def get_credentials(self, email):
        with self._operation("get_credentials") as cursor:
            rows = cursor.execute(
                "SELECT course_id,payload_json FROM koreacademy.credentials WHERE email=?",
                email,
            ).fetchall()
            return {row[0]: json.loads(row[1]) for row in rows}

    def all_credentials(self):
        with self._operation("all_credentials") as cursor:
            return [
                json.loads(row[0])
                for row in cursor.execute(
                    "SELECT payload_json FROM koreacademy.credentials"
                ).fetchall()
            ]

    def progress(self, email):
        with self._operation("progress") as cursor:
            row = cursor.execute(
                "SELECT (SELECT COUNT(*) FROM koreacademy.enrollments WHERE email=?),"
                "(SELECT COUNT(DISTINCT course_id) FROM koreacademy.attempts WHERE email=? AND passed=1),"
                "(SELECT COUNT(*) FROM koreacademy.attempts WHERE email=?),"
                "(SELECT COUNT(*) FROM koreacademy.credentials WHERE email=?)",
                email,
                email,
                email,
                email,
            ).fetchone()
            return dict(zip(("enrolled", "passed", "attempts", "credentials"), row))

    def stats(self):
        with self._operation("stats") as cursor:
            row = cursor.execute(
                "SELECT (SELECT COUNT(*) FROM koreacademy.learners),"
                "(SELECT COUNT(*) FROM koreacademy.credentials),"
                "(SELECT COUNT(*) FROM koreacademy.attempts)"
            ).fetchone()
            return {
                "learners": row[0],
                "credentials_issued": row[1],
                "attempts": row[2],
                "backend": self.backend,
            }

    def health(self):
        with self._operation("health") as cursor:
            count = cursor.execute(
                "SELECT COUNT(*) FROM sys.tables WHERE schema_id=SCHEMA_ID(N'koreacademy') "
                "AND name IN ('learners','enrollments','attempts','credentials',"
                "'exam_forms','exam_grades','exam_attempts','exam_exposure',"
                "'proctor_sessions','viva_sessions','passport_snapshots')"
            ).fetchone()[0]
        return {
            "status": "ok" if count == _EXPECTED_TABLES else "schema-missing",
            "backend": self.backend,
            "tables": count,
        }

    def list(self, key):
        with self._operation("exam_attempts") as cursor:
            return [
                json.loads(row[0])
                for row in cursor.execute(
                    "SELECT payload_json FROM koreacademy.exam_attempts WHERE attempt_key=? ORDER BY attempt_id",
                    key,
                ).fetchall()
            ]

    def append(self, key, record):
        with self._operation("exam_attempt_append") as cursor:
            cursor.execute(
                "INSERT INTO koreacademy.exam_attempts(attempt_key,form_id,payload_json) SELECT ?,?,? "
                "WHERE NOT EXISTS (SELECT 1 FROM koreacademy.exam_attempts WITH (UPDLOCK,HOLDLOCK) "
                "WHERE attempt_key=? AND form_id=?)",
                key,
                record["form_id"],
                json.dumps(record),
                key,
                record["form_id"],
            )

    def save_form(self, form):
        with self._operation("exam_form_save") as cursor:
            row = cursor.execute(
                "SELECT payload_json FROM koreacademy.exam_forms WITH (UPDLOCK,HOLDLOCK) WHERE form_id=?",
                form["form_id"],
            ).fetchone()
            if row is not None:
                return json.loads(row[0])
            cursor.execute(
                "INSERT INTO koreacademy.exam_forms(form_id,payload_json) VALUES (?,?)",
                form["form_id"],
                json.dumps(form),
            )
        return dict(form)

    def get_form(self, form_id):
        with self._operation("exam_form_get") as cursor:
            row = cursor.execute(
                "SELECT payload_json FROM koreacademy.exam_forms WHERE form_id=?",
                form_id,
            ).fetchone()
            return json.loads(row[0]) if row is not None else None

    def get_grade(self, form_id):
        with self._operation("exam_grade_get") as cursor:
            row = cursor.execute(
                "SELECT payload_json FROM koreacademy.exam_grades WHERE form_id=?",
                form_id,
            ).fetchone()
            return json.loads(row[0]) if row is not None else None

    def save_grade(self, form_id, key, record):
        with self._operation("exam_grade_save") as cursor:
            row = cursor.execute(
                "SELECT payload_json FROM koreacademy.exam_grades WITH (UPDLOCK,HOLDLOCK) WHERE form_id=?",
                form_id,
            ).fetchone()
            if row is not None:
                return json.loads(row[0])
            cursor.execute(
                "INSERT INTO koreacademy.exam_grades(form_id,payload_json) VALUES (?,?)",
                form_id,
                json.dumps(record),
            )
            if key is not None:
                attempt = {
                    name: record[name]
                    for name in ("graded_at", "score", "passed", "form_id")
                }
                cursor.execute(
                    "INSERT INTO koreacademy.exam_attempts(attempt_key,form_id,payload_json) VALUES (?,?,?)",
                    key,
                    form_id,
                    json.dumps(attempt),
                )
        return dict(record)

    def exposure_counts(self):
        with self._operation("exam_exposure_get") as cursor:
            return {
                row[0]: row[1]
                for row in cursor.execute(
                    "SELECT question_id,exposure FROM koreacademy.exam_exposure"
                ).fetchall()
            }

    def record_exposure(self, question_ids):
        with self._operation("exam_exposure_record") as cursor:
            cursor.execute(
                "MERGE koreacademy.exam_exposure WITH (HOLDLOCK) AS target "
                "USING (SELECT value AS question_id FROM OPENJSON(?)) AS source "
                "ON target.question_id=source.question_id "
                "WHEN MATCHED THEN UPDATE SET exposure=target.exposure+1 "
                "WHEN NOT MATCHED THEN INSERT(question_id,exposure) VALUES(source.question_id,1);",
                json.dumps(sorted(set(question_ids))),
            )

    def exam_stats(self):
        with self._operation("exam_stats") as cursor:
            row = cursor.execute(
                "SELECT (SELECT COUNT(*) FROM koreacademy.exam_forms),"
                "(SELECT COUNT(*) FROM koreacademy.exam_grades)"
            ).fetchone()
            return {
                "forms_issued": row[0],
                "graded_forms": row[1],
                "backend": self.backend,
            }

    # -- proctoring / viva / passport (factory.assessments store protocol) -- #
    def save_proctor_session(self, session):
        with self._operation("proctor_session_save") as cursor:
            cursor.execute(
                "MERGE koreacademy.proctor_sessions WITH (HOLDLOCK) AS target "
                "USING (SELECT ? AS session_id) AS source ON target.session_id=source.session_id "
                "WHEN MATCHED THEN UPDATE SET status=?,verdict=?,integrity_score=?,payload_json=?,updated_at=SYSUTCDATETIME() "
                "WHEN NOT MATCHED THEN INSERT(session_id,form_id,candidate,status,verdict,integrity_score,payload_json) "
                "VALUES(?,?,?,?,?,?,?);",
                session["session_id"],
                session["status"],
                session.get("verdict"),
                int(session["integrity_score"]),
                json.dumps(session),
                session["session_id"],
                session["form_id"],
                session["candidate"],
                session["status"],
                session.get("verdict"),
                int(session["integrity_score"]),
                json.dumps(session),
            )
        return dict(session)

    def get_proctor_session(self, session_id):
        with self._operation("proctor_session_get") as cursor:
            row = cursor.execute(
                "SELECT payload_json FROM koreacademy.proctor_sessions WHERE session_id=?",
                session_id,
            ).fetchone()
            return json.loads(row[0]) if row is not None else None

    def get_proctor_session_for_form(self, form_id):
        with self._operation("proctor_session_for_form") as cursor:
            row = cursor.execute(
                "SELECT payload_json FROM koreacademy.proctor_sessions WHERE form_id=?",
                form_id,
            ).fetchone()
            return json.loads(row[0]) if row is not None else None

    def list_proctor_sessions(self, candidate):
        with self._operation("proctor_session_list") as cursor:
            return [
                json.loads(row[0])
                for row in cursor.execute(
                    "SELECT payload_json FROM koreacademy.proctor_sessions WHERE candidate=? ORDER BY updated_at",
                    candidate,
                ).fetchall()
            ]

    def save_viva(self, viva):
        with self._operation("viva_save") as cursor:
            cursor.execute(
                "MERGE koreacademy.viva_sessions WITH (HOLDLOCK) AS target "
                "USING (SELECT ? AS viva_id) AS source ON target.viva_id=source.viva_id "
                "WHEN MATCHED THEN UPDATE SET status=?,payload_json=?,updated_at=SYSUTCDATETIME() "
                "WHEN NOT MATCHED THEN INSERT(viva_id,candidate,target,status,payload_json) VALUES(?,?,?,?,?);",
                viva["viva_id"],
                viva["status"],
                json.dumps(viva),
                viva["viva_id"],
                viva["candidate"],
                viva["target"],
                viva["status"],
                json.dumps(viva),
            )
        return dict(viva)

    def get_viva(self, viva_id):
        with self._operation("viva_get") as cursor:
            row = cursor.execute(
                "SELECT payload_json FROM koreacademy.viva_sessions WHERE viva_id=?",
                viva_id,
            ).fetchone()
            return json.loads(row[0]) if row is not None else None

    def list_vivas(self, candidate):
        with self._operation("viva_list") as cursor:
            return [
                json.loads(row[0])
                for row in cursor.execute(
                    "SELECT payload_json FROM koreacademy.viva_sessions WHERE candidate=? ORDER BY updated_at",
                    candidate,
                ).fetchall()
            ]

    def save_passport_snapshot(self, snapshot):
        public = snapshot["public"]
        with self._operation("passport_snapshot_save") as cursor:
            row = cursor.execute(
                "SELECT MAX(version_no), MAX(CASE WHEN signature=? THEN 1 ELSE 0 END) "
                "FROM koreacademy.passport_snapshots WITH (UPDLOCK,HOLDLOCK) WHERE passport_id=?",
                public["signature"],
                public["passport_id"],
            ).fetchone()
            latest, same = row[0] or 0, bool(row[1])
            if same:
                return dict(snapshot)
            cursor.execute(
                "INSERT INTO koreacademy.passport_snapshots(passport_id,version_no,signature,payload_json) VALUES (?,?,?,?)",
                public["passport_id"],
                latest + 1,
                public["signature"],
                json.dumps(snapshot),
            )
        return dict(snapshot)

    def get_passport_snapshot(self, passport_id):
        with self._operation("passport_snapshot_get") as cursor:
            row = cursor.execute(
                "SELECT TOP 1 payload_json FROM koreacademy.passport_snapshots WHERE passport_id=? ORDER BY version_no DESC",
                passport_id,
            ).fetchone()
            return json.loads(row[0]) if row is not None else None

    # -- Sovereign Agent Certification Authority (OmegaPrime W014) ----------

    def cert_all(self):
        with self._operation("agent_certifications_list") as cursor:
            return [
                json.loads(row[0])
                for row in cursor.execute(
                    "SELECT payload_json FROM koreacademy.agent_certifications ORDER BY certification_id"
                ).fetchall()
            ]

    def cert_get(self, certification_id):
        with self._operation("agent_certification_get") as cursor:
            row = cursor.execute(
                "SELECT payload_json FROM koreacademy.agent_certifications WHERE certification_id=?",
                certification_id,
            ).fetchone()
            return json.loads(row[0]) if row is not None else None

    def cert_put(self, record):
        payload = json.dumps(record)
        with self._operation("agent_certification_put") as cursor:
            cursor.execute(
                "UPDATE koreacademy.agent_certifications SET agent=?, level=?, status=?, payload_json=?, updated_at=SYSUTCDATETIME() WHERE certification_id=?",
                record.get("agent", ""),
                record.get("level", ""),
                record.get("status", ""),
                payload,
                record["certificationId"],
            )
            if cursor.rowcount == 0:
                cursor.execute(
                    "INSERT INTO koreacademy.agent_certifications(certification_id,agent,level,status,payload_json) VALUES (?,?,?,?,?)",
                    record["certificationId"],
                    record.get("agent", ""),
                    record.get("level", ""),
                    record.get("status", ""),
                    payload,
                )
