"""Sign a standard KoreNet Mobile APK on an isolated Android SDK runner."""

import argparse
import base64
import hashlib
import json
import os
import re
import secrets
import subprocess
import tempfile
import zipfile
from pathlib import Path


def run(*cmd, env=None):
    result = subprocess.run(
        cmd, capture_output=True, check=False, env=env, stdin=subprocess.DEVNULL
    )
    if result.returncode:
        # Do not print subprocess output, arguments or credentials.
        raise RuntimeError(f"{Path(cmd[0]).name} {cmd[1]} failed ({result.returncode})")
    return result.stdout


def vault(suffix):
    return (
        run(
            "az",
            "keyvault",
            "secret",
            "show",
            "--vault-name",
            "koreconfigsa",
            "--name",
            "KORENET-CHAT-ANDROID-KEYSTORE-" + suffix,
            "--query",
            "value",
            "--output",
            "tsv",
            "--only-show-errors",
        )
        .decode()
        .strip()
    )


def properties(text):
    if text.startswith("{"):
        props = json.loads(text)
    else:
        props = dict(
            re.findall(
                r"^\s*(storePassword|keyPassword|keyAlias)[ \t]*[=:][ \t]*(.+)$",
                text,
                flags=re.MULTILINE,
            )
        )
        props = {key: value.strip() for key, value in props.items()}
    if props.get("keyAlias") != "korenet-chat" or not all(
        isinstance(props.get(key), str) and props[key]
        for key in ("storePassword", "keyPassword")
    ):
        raise ValueError("Unexpected signing identity or missing properties")
    return props


def sdk_tools():
    root = Path(os.environ["ANDROID_HOME"]) / "build-tools"
    choices = [
        p
        for p in root.iterdir()
        if re.fullmatch(r"\d+\.\d+\.\d+", p.name)
        and all((p / cmd).is_file() for cmd in ("aapt", "apksigner", "zipalign"))
    ]
    return max(choices, key=lambda p: tuple(map(int, p.name.split("."))))


def sign(apk, output, rehearse):
    if not rehearse and (
        os.environ.get("GITHUB_EVENT_NAME") != "workflow_dispatch"
        or os.environ.get("GITHUB_REF") != "refs/heads/main"
        or os.environ.get("GITHUB_REPOSITORY") != "Kore-Collective-Pty-Ltd/KoreNet"
    ):
        raise RuntimeError("Release signing requires a manual run on main")

    tools = sdk_tools()
    package = "cloud.korenet.mobile"
    badging = run(tools / "aapt", "dump", "badging", apk).decode()
    if (
        not badging.startswith(f"package: name='{package}' ")
        or "application-debuggable" in badging
    ):
        raise ValueError("Expected the standard non-debuggable package")
    with zipfile.ZipFile(apk) as archive:
        if not any(name.startswith("lib/arm64-v8a/") for name in archive.namelist()):
            raise ValueError("Missing ARM64 libraries")

    with tempfile.TemporaryDirectory() as folder:
        store = Path(folder) / "release.p12"
        signed = Path(folder) / "signed.apk"
        env = os.environ.copy()
        if rehearse:
            alias = "rehearsal"
            env["STORE_PASS"] = env["KEY_PASS"] = secrets.token_hex(24)
            run(
                "keytool",
                "-genkeypair",
                "-keystore",
                store,
                "-storetype",
                "PKCS12",
                "-storepass:env",
                "STORE_PASS",
                "-alias",
                alias,
                "-keyalg",
                "RSA",
                "-keysize",
                "2048",
                "-validity",
                "2",
                "-dname",
                "CN=CI rehearsal",
                env=env,
            )
        else:
            props = properties(vault("PROPERTIES"))
            alias = props["keyAlias"]
            env["STORE_PASS"] = props["storePassword"]
            env["KEY_PASS"] = props["keyPassword"]
            store.write_bytes(
                base64.b64decode("".join(vault("B64").split()), validate=True)
            )

        cert = run(
            "keytool",
            "-exportcert",
            "-alias",
            alias,
            "-keystore",
            store,
            "-storetype",
            "PKCS12",
            "-storepass:env",
            "STORE_PASS",
            env=env,
        )
        expected = hashlib.sha256(cert).hexdigest()
        run(
            tools / "apksigner",
            "sign",
            "--ks",
            store,
            "--ks-type",
            "PKCS12",
            "--ks-key-alias",
            alias,
            "--ks-pass",
            "env:STORE_PASS",
            "--key-pass",
            "env:KEY_PASS",
            "--out",
            signed,
            apk,
            env=env,
        )
        store.unlink()
        report = run(
            tools / "apksigner", "verify", "--verbose", "--print-certs", signed
        ).decode()
        # Android emits "Signer #1" or a versioned label such as "V3.0 Signer:".
        signers = re.findall(
            r"^(?:Signer #\d+|V[\d.]+ Signer:) certificate SHA-256 digest: "
            r"([a-fA-F0-9]{64})$",
            report,
            re.M,
        )
        if not re.search(r"^Number of signers: 1$", report, re.M):
            raise RuntimeError("Expected exactly one APK signer")
        if {value.lower() for value in signers} != {expected}:
            raise RuntimeError("APK certificate does not match the keystore alias")
        run(tools / "zipalign", "-c", "4", signed)
        if rehearse:
            print("ARM64 package, alignment and disposable signing rehearsal passed.")
            return
        output.mkdir(mode=0o700, parents=True, exist_ok=False)
        final = output / "KoreNetMobile-Production-ARM64.apk"
        final.write_bytes(signed.read_bytes())
        digest = hashlib.sha256(final.read_bytes()).hexdigest()
        (output / "SHA256SUMS").write_text(f"{digest}  {final.name}\n")
        receipt = {
            "applicationId": package,
            "abi": "arm64-v8a",
            "sha256": digest,
            "certificateSha256": expected,
            "commit": os.environ["GITHUB_SHA"],
        }
        (output / "signing.json").write_text(json.dumps(receipt, indent=2) + "\n")
        print(json.dumps(receipt))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("apk", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--rehearse", action="store_true")
    args = parser.parse_args()
    try:
        sign(args.apk, args.output, args.rehearse)
    except Exception as error:
        # Never echo Key Vault data, JSON parser context or tool output.
        if args.rehearse:
            raise
        detail = str(error) if type(error) is RuntimeError else type(error).__name__
        raise SystemExit("Android signing stopped: " + detail) from None
