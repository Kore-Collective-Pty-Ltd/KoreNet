from __future__ import annotations

import base64
import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from types import ModuleType
from unittest.mock import patch

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "Scripts" / "rb_force_settlement_m365_deploy_001.py"
RUNBOOK_ID = "RB-FORCE-SETTLEMENT-M365-DEPLOY-001"
COMMIT = "a" * 40


def load_runbook_module() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "rb_force_settlement_m365_deploy_001", SCRIPT
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("Unable to load force-settlement runbook module")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RUNBOOK = load_runbook_module()


class FakeResponse:
    def __init__(self, payload: dict[str, object] | bytes) -> None:
        content = (
            payload
            if isinstance(payload, bytes)
            else json.dumps(payload).encode("utf-8")
        )
        self._stream = io.BytesIO(content)

    def read(self, size: int = -1) -> bytes:
        return self._stream.read(size)

    def __enter__(self) -> FakeResponse:
        return self

    def __exit__(self, exc_type: object, exc_value: object, traceback: object) -> None:
        return None


def decode_jwt_part(value: str) -> dict[str, object]:
    padding_length = (-len(value)) % 4
    return json.loads(base64.urlsafe_b64decode(value + ("=" * padding_length)))


def valid_parameters() -> dict[str, object]:
    image_tag = f"force-settlement-{COMMIT[:12]}"
    api_image_tag = f"force-settlement-api-{COMMIT[:12]}"
    return {
        "entraAppId": "806affba-91cf-427b-b5bd-2442e24b4961",
        "callbackUri": "https://forcesettlement.korenet.cloud/auth/callback",
        "registry": "korenetsacr",
        "repository": "koreid-bank-settlement-control",
        "apiRepository": "korenet-api",
        "namespace": "default",
        "deployment": "koreid-bank-settlement-control",
        "container": "koreid-bank-settlement",
        "apiDeployment": "korenet-api",
        "apiContainer": "korenet-api",
        "sourceCommit": COMMIT,
        "imageTag": image_tag,
        "apiImageTag": api_image_tag,
        "migrationRunnerImage": f"korenetsacr.azurecr.io/migration-runner@sha256:{'b' * 64}",
        "executionIntentObject": {
            "runbookId": RUNBOOK_ID,
            "sourceCommit": COMMIT,
            "imageTag": image_tag,
            "apiImageTag": api_image_tag,
            "execute": False,
        },
        "execute": False,
    }


def invoke(
    parameters: dict[str, object], confirmation: str | None = None
) -> subprocess.CompletedProcess[str]:
    environment = {
        **os.environ,
        "KORENET_RUNBOOK_ID": RUNBOOK_ID,
        "KORENET_CONFIRMATION_PHRASE": confirmation
        or f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}",
        "KORENET_CORRELATION_ID": "11111111-1111-4111-8111-111111111111",
        "KORENET_RUNBOOK_PARAMETERS": json.dumps(parameters),
        "PATH": "",
    }
    for key in (
        "GITHUB_APP_ID",
        "GITHUB_APP_INSTALLATION_ID",
        "GITHUB_APP_PRIVATE_KEY",
    ):
        environment.pop(key, None)
    return subprocess.run(
        [sys.executable, str(SCRIPT)],
        cwd=REPO_ROOT,
        env=environment,
        text=True,
        capture_output=True,
        timeout=10,
        check=False,
    )


class ForceSettlementM365DeployRunbookTests(unittest.TestCase):
    def test_rejects_inexact_confirmation_phrase(self) -> None:
        result = invoke(valid_parameters(), "CONFIRM RUNBOOK EXECUTION: WRONG")
        self.assertEqual(result.returncode, 2)
        self.assertIn("Confirmation phrase mismatch", result.stdout)

    def test_rejects_missing_parameter(self) -> None:
        parameters = valid_parameters()
        del parameters["migrationRunnerImage"]
        result = invoke(parameters)
        self.assertEqual(result.returncode, 2)
        self.assertIn("exact runbook schema", result.stdout)

    def test_rejects_tag_not_derived_from_source_commit(self) -> None:
        parameters = valid_parameters()
        parameters["imageTag"] = "force-settlement-stale"
        result = invoke(parameters)
        self.assertEqual(result.returncode, 2)
        self.assertIn("derived from sourceCommit", result.stdout)

    def test_missing_github_app_environment_fails_before_mutation(self) -> None:
        parameters = valid_parameters()
        parameters["execute"] = True
        parameters["executionIntentObject"]["execute"] = True
        result = invoke(parameters)
        self.assertEqual(result.returncode, 3)
        self.assertIn("GitHub App credentials are required", result.stdout)
        self.assertNotIn("Command completed", result.stdout)

    def test_creates_canonical_rs256_github_app_jwt(self) -> None:
        private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        private_pem = private_key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        ).decode("ascii")
        token = RUNBOOK.create_github_app_jwt("12345", private_pem, now=1_700_000_000)
        header_segment, payload_segment, signature_segment = token.split(".")
        self.assertEqual(
            decode_jwt_part(header_segment), {"alg": "RS256", "typ": "JWT"}
        )
        self.assertEqual(
            decode_jwt_part(payload_segment),
            {"exp": 1_700_000_540, "iat": 1_699_999_940, "iss": "12345"},
        )
        signature = base64.urlsafe_b64decode(
            signature_segment + ("=" * ((-len(signature_segment)) % 4))
        )
        private_key.public_key().verify(
            signature,
            f"{header_segment}.{payload_segment}".encode("ascii"),
            padding.PKCS1v15(),
            hashes.SHA256(),
        )

    def test_mints_github_installation_token_with_app_jwt(self) -> None:
        installation_token = "ghs_" + ("x" * 36)
        with (
            patch.object(
                RUNBOOK, "create_github_app_jwt", return_value="signed-app-jwt"
            ),
            patch.object(
                RUNBOOK.urllib.request,
                "urlopen",
                return_value=FakeResponse({"token": installation_token}),
            ) as urlopen,
        ):
            token = RUNBOOK.mint_github_installation_token(
                "12345", "67890", "private-key"
            )
        self.assertEqual(token, installation_token)
        request = urlopen.call_args.args[0]
        self.assertEqual(
            request.full_url,
            "https://api.github.com/app/installations/67890/access_tokens",
        )
        self.assertEqual(request.method, "POST")
        self.assertEqual(request.get_header("Authorization"), "Bearer signed-app-jwt")

    def test_secret_values_are_redacted_from_command_logs(self) -> None:
        token = "ghs_" + ("secret" * 8)
        completed = subprocess.CompletedProcess(
            args=["az"],
            returncode=1,
            stdout=f"echoed {token}",
            stderr=f"failed with {token}",
        )
        output = io.StringIO()
        with (
            patch.object(RUNBOOK.subprocess, "run", return_value=completed),
            contextlib.redirect_stdout(output),
        ):
            RUNBOOK.run(["az", "acr", "build", "--git-access-token", token])
        emitted = output.getvalue()
        self.assertNotIn(token, emitted)
        self.assertIn("[REDACTED]", emitted)

    def test_command_logging_preserves_result_without_exposing_unlabelled_values(
        self,
    ) -> None:
        secret = "synthetic-unlabelled-sensitive-value"
        for return_code in (0, 1):
            with self.subTest(return_code=return_code):
                completed = subprocess.CompletedProcess(
                    args=["tool", secret],
                    returncode=return_code,
                    stdout=secret,
                    stderr=secret,
                )
                output = io.StringIO()
                with (
                    patch.object(RUNBOOK.subprocess, "run", return_value=completed),
                    contextlib.redirect_stdout(output),
                ):
                    result = RUNBOOK.run(["tool", secret])
                self.assertIs(result, completed)
                self.assertEqual(result.stdout, secret)
                event = json.loads(output.getvalue())
                self.assertEqual(event["returnCode"], return_code)
                self.assertEqual(event["command"], ["tool", "[REDACTED]"])
                self.assertNotIn(secret, output.getvalue())

    def test_direct_failure_emission_redacts_output_tails(self) -> None:
        output = io.StringIO()
        with (
            contextlib.redirect_stdout(output),
            self.assertRaises(SystemExit) as caught,
        ):
            RUNBOOK.fail(
                "Synthetic command failure",
                5,
                stdoutTail="private-output",
                stderrTail="private-error",
            )
        self.assertEqual(caught.exception.code, 5)
        event = json.loads(output.getvalue())
        self.assertEqual(event["stdoutTail"], "[REDACTED]")
        self.assertEqual(event["stderrTail"], "[REDACTED]")
        self.assertNotIn("private-", output.getvalue())

    def test_timeout_exception_does_not_expose_arguments_or_output(self) -> None:
        secret = "synthetic-timeout-sensitive-value"
        failure = subprocess.TimeoutExpired(
            ["tool", secret], 1, output=secret, stderr=secret
        )
        output = io.StringIO()
        with (
            patch.object(RUNBOOK.subprocess, "run", side_effect=failure),
            contextlib.redirect_stdout(output),
        ):
            with self.assertRaises(subprocess.TimeoutExpired) as caught:
                RUNBOOK.run(["tool", secret], timeout=1)
        self.assertNotIn(secret, str(caught.exception))
        self.assertIsNone(caught.exception.output)
        self.assertIsNone(caught.exception.stderr)
        self.assertTrue(caught.exception.__suppress_context__)
        self.assertNotIn(secret, output.getvalue())
        self.assertEqual(json.loads(output.getvalue())["timeoutSeconds"], 1)

    def test_initializes_writable_azure_config_and_federated_login(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            config_dir = Path(temp_dir) / ".azure"
            token_path = Path(temp_dir) / "federated-token"
            token_path.write_text("federated-secret", encoding="utf-8")
            completed = subprocess.CompletedProcess(
                args=["az"], returncode=0, stdout="", stderr=""
            )
            with (
                patch.dict(
                    os.environ,
                    {
                        "AZURE_CONFIG_DIR": str(config_dir),
                        "AZURE_CLIENT_ID": "client-id",
                        "AZURE_TENANT_ID": "tenant-id",
                        "AZURE_FEDERATED_TOKEN_FILE": str(token_path),
                        "AZURE_SUBSCRIPTION_ID": "subscription-id",
                    },
                    clear=False,
                ),
                patch.object(RUNBOOK, "run", return_value=completed) as run,
            ):
                RUNBOOK.initialize_azure_cli()
            self.assertTrue(config_dir.is_dir())
            login_command = run.call_args_list[0].args[0]
            self.assertIn("--federated-token", login_command)
            self.assertIn("federated-secret", login_command)
            self.assertEqual(
                run.call_args_list[1].args[0][0:4],
                ["az", "account", "set", "--subscription"],
            )

    def test_resolves_current_main_through_mocked_github_api(self) -> None:
        with patch.object(
            RUNBOOK.urllib.request,
            "urlopen",
            return_value=FakeResponse({"object": {"sha": COMMIT}}),
        ) as urlopen:
            self.assertEqual(RUNBOOK.resolve_current_main("installation-token"), COMMIT)
        request = urlopen.call_args.args[0]
        self.assertEqual(
            request.full_url,
            "https://api.github.com/repos/Kore-Collective-Pty-Ltd/KoreNet/git/ref/heads/main",
        )
        self.assertEqual(
            request.get_header("Authorization"), "Bearer installation-token"
        )

    def test_stages_exact_commit_archive_with_installation_token(self) -> None:
        archive_buffer = io.BytesIO()
        with tarfile.open(fileobj=archive_buffer, mode="w:gz") as archive:
            content = b"FROM scratch\n"
            member = tarfile.TarInfo("KoreNet-test/KoreNet.API/Dockerfile")
            member.size = len(content)
            archive.addfile(member, io.BytesIO(content))

        with patch.object(
            RUNBOOK.urllib.request,
            "urlopen",
            return_value=FakeResponse(archive_buffer.getvalue()),
        ) as urlopen:
            with RUNBOOK.github_source_context(
                "installation-token", COMMIT
            ) as source_root:
                self.assertEqual(
                    (Path(source_root) / "KoreNet.API" / "Dockerfile").read_bytes(),
                    b"FROM scratch\n",
                )
        request = urlopen.call_args.args[0]
        self.assertEqual(
            request.full_url,
            f"https://api.github.com/repos/Kore-Collective-Pty-Ltd/KoreNet/tarball/{COMMIT}",
        )
        self.assertEqual(
            request.get_header("Authorization"), "Bearer installation-token"
        )

    def test_dry_run_is_offline_and_has_no_side_effects(self) -> None:
        result = invoke(valid_parameters())
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('"mode": "DRY_RUN"', result.stdout)
        self.assertIn(COMMIT, result.stdout)
        source = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("KoreNet.API/Dockerfile", source)
        self.assertIn("KoreIdBankSettlement.Module/Dockerfile", source)
        self.assertIn("sourceCommit is not the current main commit", source)


if __name__ == "__main__":
    unittest.main()
