"""Durable SQL Server academy storage; never falls back after a SQL failure."""

from contextlib import closing, contextmanager
import json
from typing import Any, Dict, Optional
from uuid import uuid4

from korenet_observability import KoreSovereignLogger
from store import LearnerStore


_LOGGER = KoreSovereignLogger("koreacademy-sql-store")
_LEARNER = (
    "INSERT INTO koreacademy.learners(email) SELECT ? WHERE NOT EXISTS "
    "(SELECT 1 FROM koreacademy.learners WITH (UPDLOCK,HOLDLOCK) WHERE email=?)"
)


class MssqlLearnerStore(LearnerStore):
    backend = "mssql"

    def __init__(self, connection_string: str):
        if not connection_string.strip():
            raise ValueError("An ODBC SQL Server connection string is required")
        self._dsn = connection_string

    @contextmanager
    def _operation(self, operation: str, correlation_id: Optional[str] = None):
        try:
            import pyodbc

            timeout = 2 if operation == "health" else 10
            with closing(
                pyodbc.connect(self._dsn, timeout=timeout, autocommit=False)
            ) as connection:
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
                "'exam_forms','exam_grades','exam_attempts','exam_exposure')"
            ).fetchone()[0]
        return {
            "status": "ok" if count == 8 else "schema-missing",
            "backend": self.backend,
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
