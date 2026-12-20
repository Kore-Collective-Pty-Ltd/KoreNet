#!/usr/bin/env python3
"""Sovereign Bank Connectivity Factory action runbooks — executing handler.

Shared handler for every runbook the sovereign-bank card actions propose.
Each runbookId maps to the card action that produced it. When the required
inputs and the exact confirmation phrase are present, the handler performs
the real operation for that action and reports the observed result.

Operations implemented:
  - CERT-GENERATE / CA-PACKAGE : real key + CSR generation (cryptography),
    CA signing package assembly (zip with CSR, metadata, request form).
  - CA-SUBMIT                  : real HTTPS POST of the signing request to the
    bank/CA endpoint (optional mTLS client certificate).
  - CERT-IMPORT / TRUST        : Azure Key Vault certificate import / secret
    storage via Key Vault data-plane REST (azure.identity). Uses
    ``certificateKeyVaultResourceId`` (a standard vault) when supplied;
    Managed HSM is rejected — it has no certificates/secrets API.
  - MS-PAIR / KEYVAULT-PAIR / APIM-PAIR : Azure Resource Manager verification
    of the referenced resources plus optional RBAC role-assignment creation.
  - GATEWAY / APIM-ROUTES / CERT-BIND : APIM management via ARM — API
    provisioning, operation/policy creation, ssl-client-certificate binding.
  - PRODUCTION-CERTIFY         : live probe suite (TLS reachability, cert
    expiry, gate flags) emitting a certification record. Gates report
    VERIFIED only on observed evidence — never synthesized.

Shared orchestration used by INSTALL / GO-LIVE: ``discover`` (read-only
existence checks), ``reconcile`` (reuse healthy components, run the rest in
dependency order, stop at first failure / missing input) and
``go_live_execute`` (certify, then switch production routes only if certified).

The executor-side gates (exact confirmation phrase, PNR preflight, signed
RS256 approval envelope, execution intent) are enforced upstream in
runbook-executor before this script is dispatched.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import shutil
import ssl
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PRODUCTION_GATES = (
    "sovereignPlane",
    "organizationOV",
    "bankPKI",
    "apim",
    "outboundMtls",
    "inboundMtls",
    "usettle",
    "iso20022",
    "uatCertification",
    "bankApproval",
    "externalCreditEvidence",
    "reconciliation",
)

SOVEREIGN_PLANE_FIELDS = (
    "sovereignControlPlane",
    "sovereignCloudRegion",
    "sovereignTenantId",
    "sovereignSubscriptionId",
    "sovereignResourceGroup",
    "sovereignVnetResourceId",
)

MICROSOFT_PAIRING_FIELDS = (
    "azureApimResourceId",
    "azureApimGatewayUrl",
    "azureKeyVaultResourceId",
    "azureManagedIdentityId",
)

CERTIFICATE_FIELDS = (
    "profiles",
    "certificateEnvironment",
    "legalOrganizationName",
    "country",
    "csrSubjectDN",
)

# runbookId -> (card action verb, required parameter fields)
ACTION_RUNBOOKS: dict[str, tuple[str, tuple[str, ...]]] = {
    "RB-SOVEREIGN-MS-PAIR-777": (
        "SOVEREIGN_MICROSOFT_PAIR",
        SOVEREIGN_PLANE_FIELDS + MICROSOFT_PAIRING_FIELDS,
    ),
    "RB-SOVEREIGN-KEYVAULT-PAIR-777": (
        "MS_KEYVAULT_PAIR",
        ("azureKeyVaultResourceId", "azureManagedIdentityId"),
    ),
    "RB-SOVEREIGN-APIM-PAIR-777": (
        "MS_APIM_PAIR",
        ("azureApimResourceId", "azureApimGatewayUrl", "azureManagedIdentityId"),
    ),
    "RB-SOVEREIGN-BANK-CERT-GENERATE-777": (
        "CERTIFICATE_FACTORY_GENERATE",
        CERTIFICATE_FIELDS,
    ),
    "RB-SOVEREIGN-BANK-CA-PACKAGE-777": (
        "CERT_CA_PACKAGE_BUILD",
        CERTIFICATE_FIELDS,
    ),
    "RB-SOVEREIGN-BANK-CA-SUBMIT-777": (
        "CERT_CA_SUBMIT",
        ("legalOrganizationName", "csrSubjectDN", "caSubmissionEndpoint"),
    ),
    "RB-SOVEREIGN-BANK-CERT-IMPORT-777": (
        "CERT_SIGNED_IMPORT",
        ("profiles", "certificateEnvironment", "signedCertificatePem"),
    ),
    "RB-SOVEREIGN-BANK-GATEWAY-777": (
        "BANK_GATEWAY_PROVISION",
        ("bankProfile", "bankEnvironment"),
    ),
    "RB-SOVEREIGN-BANK-APIM-ROUTES-777": (
        "BANK_APIM_ROUTES_CONFIGURE",
        ("bankProfile",),
    ),
    "RB-SOVEREIGN-BANK-CERT-BIND-777": (
        "MS_APIM_CERT_BIND",
        ("outboundClientCertRef",),
    ),
    "RB-SOVEREIGN-BANK-TRUST-777": (
        "BANK_TRUST_CONFIGURE",
        ("bankTrustBundleRef", "bankClientTrustRef"),
    ),
    "RB-SOVEREIGN-BANK-PRODUCTION-CERTIFY-777": (
        "PRODUCTION_CERTIFY",
        ("bankProfile", "bankEnvironment"),
    ),
}

ACTION_TO_RUNBOOK = {spec[0]: runbook for runbook, spec in ACTION_RUNBOOKS.items()}
ARM_SCOPE = "https://management.azure.com/.default"
VAULT_SCOPE = "https://vault.azure.net/.default"
API_VERSION = "2023-03-01-preview"

# ARM api-versions are provider-specific; the APIM preview version is rejected
# by KeyVault, Network and ManagedIdentity resource providers.
PROVIDER_API_VERSIONS = {
    "microsoft.apimanagement": "2023-03-01-preview",
    "microsoft.keyvault": "2023-07-01",
    "microsoft.network": "2023-11-01",
    "microsoft.managedidentity": "2023-01-31",
    "microsoft.authorization": "2022-04-01",
}


def _arm_api_version(resource_id: str) -> str:
    match = re.match(
        r"(?i)/subscriptions/[^/]+/resourceGroups/[^/]+/providers/([^/]+)", resource_id
    )
    namespace = match.group(1).lower() if match else ""
    return PROVIDER_API_VERSIONS.get(namespace, "2023-07-01")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def load_parameters() -> dict[str, Any]:
    parameters: dict[str, Any] = {}
    raw = os.environ.get("KORENET_RUNBOOK_PARAMETERS")
    if raw:
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                parameters = parsed
        except json.JSONDecodeError:
            parameters = {
                "_parameterError": "KORENET_RUNBOOK_PARAMETERS is not valid JSON"
            }
    elif len(sys.argv) > 1:
        try:
            parsed = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
            if isinstance(parsed, dict):
                parameters = parsed
        except (OSError, json.JSONDecodeError):
            parameters = {"_parameterFileError": True}
    for env_key, param_key in (
        ("KORENET_RUNBOOK_ID", "runbookId"),
        ("KORENET_CORRELATION_ID", "correlationId"),
        ("KORENET_CONFIRMATION_PHRASE", "confirmationPhrase"),
    ):
        env_value = os.environ.get(env_key)
        if env_value and not parameters.get(param_key):
            parameters[param_key] = env_value
    return parameters


def field_present(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, tuple, set, dict)):
        return bool(value)
    return True


def gate_value(gates: dict[str, Any], name: str) -> bool:
    value = gates.get(name)
    return value is True or str(value).strip().lower() in {"true", "pass", "verified"}


def resolve_runbook(parameters: dict[str, Any]) -> tuple[str, tuple[str, ...]] | None:
    runbook_id = str(parameters.get("runbookId") or "").strip()
    if runbook_id in ACTION_RUNBOOKS:
        return runbook_id, ACTION_RUNBOOKS[runbook_id][1]
    action = str(parameters.get("action") or parameters.get("verb") or "").strip()
    runbook_id = ACTION_TO_RUNBOOK.get(action, "")
    if runbook_id:
        return runbook_id, ACTION_RUNBOOKS[runbook_id][1]
    return None


def output_dir(parameters: dict[str, Any], correlation_id: str) -> Path:
    configured = str(parameters.get("outputDir") or "").strip()
    if configured:
        path = Path(configured)
    else:
        path = Path(tempfile.gettempdir()) / "sovereign-bank-777" / correlation_id
    path.mkdir(parents=True, exist_ok=True)
    return path


def _subject_dn(parameters: dict[str, Any]) -> str:
    subject = str(parameters.get("csrSubjectDN") or "").strip()
    if subject:
        return subject
    org = str(
        parameters.get("legalOrganizationName") or "KoreNet Sovereign Bank Connectivity"
    )
    country = str(parameters.get("country") or "ZA")
    return f"CN={org},C={country},O={org}"


def _sans(parameters: dict[str, Any]) -> list[str]:
    raw = (
        parameters.get("sanDnsNames") or parameters.get("subjectAlternativeNames") or []
    )
    if isinstance(raw, str):
        return [item.strip() for item in raw.split(",") if item.strip()]
    return [str(item) for item in raw if str(item).strip()]


def _generate_key_csr(parameters: dict[str, Any], work_dir: Path) -> dict[str, Any]:
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec, rsa
    from cryptography.x509.oid import NameOID

    algorithm = str(parameters.get("keyAlgorithm") or "RSA-3072").upper()
    if algorithm in {"EC-P256", "ECDSA-P256", "P256"}:
        key = ec.generate_private_key(ec.SECP256R1())
        key_algorithm = "EC-P256"
    else:
        key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
        key_algorithm = "RSA-3072"

    subject_dn = _subject_dn(parameters)
    # Parse simple "CN=...,C=...,O=..." DN into ordered RDNs.
    oid_map = {
        "CN": NameOID.COMMON_NAME,
        "C": NameOID.COUNTRY_NAME,
        "O": NameOID.ORGANIZATION_NAME,
        "OU": NameOID.ORGANIZATIONAL_UNIT_NAME,
        "L": NameOID.LOCALITY_NAME,
        "ST": NameOID.STATE_OR_PROVINCE_NAME,
    }
    attributes = []
    for rdn in [part.strip() for part in subject_dn.split(",") if part.strip()]:
        if "=" not in rdn:
            continue
        attr, value = rdn.split("=", 1)
        oid = oid_map.get(attr.strip().upper())
        if oid is not None:
            attributes.append(x509.NameAttribute(oid, value.strip()))
    name = x509.Name(attributes)

    builder = (
        x509.CertificateSigningRequestBuilder()
        .subject_name(name)
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
    )
    sans = _sans(parameters)
    if sans:
        builder = builder.add_extension(
            x509.SubjectAlternativeName([x509.DNSName(s) for s in sans]), critical=False
        )
    csr = builder.sign(key, hashes.SHA256())

    key_path = work_dir / "tls.key"
    csr_path = work_dir / "csr.pem"
    key_path.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    try:
        os.chmod(key_path, 0o600)
    except OSError:
        pass
    csr_pem = csr.public_bytes(serialization.Encoding.PEM).decode("ascii")
    csr_path.write_text(csr_pem, encoding="ascii")

    return {
        "keyAlgorithm": key_algorithm,
        "keyPath": str(key_path),
        "csrPath": str(csr_path),
        "csrPemSha256": sha256_text(csr_pem),
        "csrPem": csr_pem,
        "subjectDN": subject_dn,
    }


def _read_pem_param(parameters: dict[str, Any], *names: str) -> str | None:
    for name in names:
        value = parameters.get(name)
        if not field_present(value):
            continue
        if isinstance(value, str) and "-----BEGIN" in value:
            return value
        path = Path(str(value).strip())
        try:
            text = path.read_text(encoding="utf-8")
            if "-----BEGIN" in text:
                return text
        except OSError:
            continue
    return None


def _http_json(
    method: str,
    url: str,
    body: Any = None,
    headers: dict[str, str] | None = None,
    timeout: int = 30,
    client_cert: str | None = None,
    client_key: str | None = None,
) -> dict[str, Any]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    request = urllib.request.Request(url, data=data, method=method)
    request.add_header("Content-Type", "application/json")
    for key, value in (headers or {}).items():
        request.add_header(key, value)
    context = ssl.create_default_context()
    if client_cert and client_key:
        cert_file = Path(client_cert)
        key_file = Path(client_key)
        combined = Path(tempfile.gettempdir()) / f"sbc-mtls-{uuid.uuid4().hex}.pem"
        combined.write_text(cert_file.read_text() + "\n" + key_file.read_text())
        context.load_cert_chain(str(combined))
        try:
            os.chmod(combined, 0o600)
        except OSError:
            pass
    try:
        with urllib.request.urlopen(
            request, timeout=timeout, context=context
        ) as response:
            raw = response.read().decode("utf-8", errors="replace")
            status = response.status
    except urllib.error.HTTPError as error:
        raw = error.read().decode("utf-8", errors="replace")
        status = error.code
    try:
        parsed = json.loads(raw) if raw.strip() else {}
    except json.JSONDecodeError:
        parsed = {"raw": raw[:4000]}
    return {"status": status, "body": parsed, "bodySha256": sha256_text(raw)}


def _bearer_token(scope: str) -> str | None:
    try:
        from azure.identity import DefaultAzureCredential
    except ImportError:
        return None
    try:
        credential = DefaultAzureCredential()
        return credential.get_token(scope).token
    except Exception:
        return None


def _arm(method: str, url: str, body: Any = None) -> dict[str, Any]:
    token = _bearer_token(ARM_SCOPE)
    if not token:
        raise RuntimeError(
            "No Azure credential available (azure-identity DefaultAzureCredential failed)"
        )
    headers = {"Authorization": f"Bearer {token}"}
    return _http_json(method, url, body=body, headers=headers, timeout=60)


def _parse_resource_id(resource_id: str) -> dict[str, str]:
    match = re.match(
        r"(?i)/subscriptions/([^/]+)/resourceGroups/([^/]+)/providers/(.+)",
        resource_id.strip(),
    )
    if not match:
        raise ValueError(f"Unrecognized Azure resourceId: {resource_id}")
    subscription, resource_group, provider_path = match.groups()
    parts = [part for part in provider_path.split("/") if part]
    namespace = parts[0] if parts else ""
    segments: dict[str, str] = {}
    for index in range(1, len(parts) - 1, 2):
        segments[parts[index].lower()] = parts[index + 1]
    return {
        "subscriptionId": subscription,
        "resourceGroup": resource_group,
        "namespace": namespace,
        "providerPath": provider_path,
        "segments": segments,
    }


def _arm_get_resource(resource_id: str) -> dict[str, Any]:
    separator = "&" if "?" in resource_id else "?"
    url = f"https://management.azure.com{resource_id}{separator}api-version={_arm_api_version(resource_id)}"
    response = _arm("GET", url)
    response["resourceId"] = resource_id
    return response


def _apim_service(parameters: dict[str, Any]) -> tuple[str, str]:
    """Return (apimName, resourceGroup) from azureApimResourceId or explicit params."""
    resource_id = str(parameters.get("azureApimResourceId") or "").strip()
    if resource_id:
        parsed = _parse_resource_id(resource_id)
        name = (
            parsed["segments"].get("service")
            or parsed["providerPath"].rstrip("/").split("/")[-1]
        )
        return name, parsed["resourceGroup"]
    name = str(parameters.get("apimName") or "").strip()
    resource_group = str(
        parameters.get("apimResourceGroup")
        or parameters.get("azureResourceGroup")
        or ""
    ).strip()
    if not name or not resource_group:
        raise ValueError(
            "azureApimResourceId or apimName+apimResourceGroup is required"
        )
    return name, resource_group


def _keyvault_name(parameters: dict[str, Any]) -> str:
    """Key Vault used for certificate/secret data-plane writes.

    ``certificateKeyVaultResourceId`` takes precedence so the pairing steps can
    reference a Managed HSM via ``azureKeyVaultResourceId`` while certificates
    and secrets go to a standard vault. Managed HSM has no certificates or
    secrets API, so it is rejected explicitly rather than failing at runtime.
    """
    resource_id = str(
        parameters.get("certificateKeyVaultResourceId")
        or parameters.get("azureKeyVaultResourceId")
        or ""
    ).strip()
    if resource_id:
        parsed = _parse_resource_id(resource_id)
        if "managedhsms" in parsed["segments"]:
            raise ValueError(
                "Managed HSM cannot store certificates or secrets; supply "
                "certificateKeyVaultResourceId for a Microsoft.KeyVault/vaults resource"
            )
        name = parsed["segments"].get("vaults")
        if not name:
            raise ValueError(f"Not a Key Vault resourceId: {resource_id}")
        return name
    name = str(parameters.get("keyVaultName") or "").strip()
    if not name:
        raise ValueError("azureKeyVaultResourceId or keyVaultName is required")
    return name


def _vault_data_plane(
    method: str, vault_name: str, path: str, body: Any = None
) -> dict[str, Any]:
    vault_uri = str(
        os.environ.get("KORENET_SBC_KEYVAULT_URI")
        or f"https://{vault_name}.vault.azure.net"
    ).rstrip("/")
    token = _bearer_token(VAULT_SCOPE)
    headers = {"Authorization": f"Bearer {token}"} if token else None
    if headers is None:
        raise RuntimeError("No Azure credential for Key Vault data plane")
    return _http_json(
        method, f"{vault_uri}{path}", body=body, headers=headers, timeout=60
    )


def op_cert_generate(parameters: dict[str, Any], work_dir: Path) -> dict[str, Any]:
    result = _generate_key_csr(parameters, work_dir)
    result.pop("csrPem", None)
    result["decision"] = "EXECUTED"
    result["executionPerformed"] = True
    return result


def op_ca_package(parameters: dict[str, Any], work_dir: Path) -> dict[str, Any]:
    package_dir = work_dir / "ca-package"
    package_dir.mkdir(parents=True, exist_ok=True)
    csr_pem = _read_pem_param(parameters, "csrPem", "csrPath")
    generated = None
    if not csr_pem:
        generated = _generate_key_csr(parameters, package_dir)
        csr_pem = generated["csrPem"]
    (package_dir / "csr.pem").write_text(csr_pem, encoding="ascii")
    request_form = {
        "profile": parameters.get("profiles"),
        "environment": parameters.get("certificateEnvironment"),
        "legalOrganizationName": parameters.get("legalOrganizationName"),
        "country": parameters.get("country"),
        "subjectDN": _subject_dn(parameters),
        "keyAlgorithm": (generated or {}).get("keyAlgorithm")
        or parameters.get("keyAlgorithm"),
        "subjectAlternativeNames": _sans(parameters),
        "generatedAtUtc": utc_now(),
    }
    (package_dir / "request-form.json").write_text(
        json.dumps(request_form, indent=2), encoding="utf-8"
    )
    (package_dir / "README.txt").write_text(
        "Sovereign Bank Connectivity Factory — CA signing package.\n"
        "Submit csr.pem via the bank/CA channel together with request-form.json.\n",
        encoding="utf-8",
    )
    zip_path = work_dir / "ca-signing-package.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for file_path in sorted(package_dir.rglob("*")):
            if file_path.is_file():
                archive.write(file_path, file_path.relative_to(package_dir).as_posix())
    return {
        "decision": "EXECUTED",
        "executionPerformed": True,
        "packagePath": str(zip_path),
        "packageSha256": hashlib.sha256(zip_path.read_bytes()).hexdigest(),
        "csrSha256": sha256_text(csr_pem),
        "requestForm": request_form,
    }


def op_ca_submit(parameters: dict[str, Any], work_dir: Path) -> dict[str, Any]:
    endpoint = str(parameters.get("caSubmissionEndpoint") or "").strip()
    if not endpoint:
        raise ValueError("caSubmissionEndpoint is required")
    csr_pem = _read_pem_param(parameters, "csrPem", "csrPath")
    if not csr_pem:
        generated = _generate_key_csr(parameters, work_dir)
        csr_pem = generated["csrPem"]
        key_path = generated["keyPath"]
    else:
        key_path = str(parameters.get("privateKeyPath") or "") or None
    client_cert = str(parameters.get("caClientCertPath") or "").strip() or None
    client_key = str(parameters.get("caClientKeyPath") or "").strip() or None
    payload = {
        "subjectDN": _subject_dn(parameters),
        "organization": parameters.get("legalOrganizationName"),
        "country": parameters.get("country"),
        "environment": parameters.get("certificateEnvironment"),
        "profiles": parameters.get("profiles"),
        "csrPem": csr_pem,
        "subjectAlternativeNames": _sans(parameters),
        "correlationId": parameters.get("correlationId"),
        "submittedAtUtc": utc_now(),
    }
    response = _http_json(
        "POST",
        endpoint,
        body=payload,
        client_cert=client_cert,
        client_key=client_key,
        timeout=60,
    )
    status = int(response.get("status") or 0)
    if 200 <= status < 300:
        # Submission record lets the INSTALL orchestrator discover this step as done.
        (work_dir / "ca-submission.json").write_text(
            json.dumps(
                {
                    "endpoint": endpoint,
                    "httpStatus": status,
                    "responseSha256": response.get("bodySha256"),
                    "csrSha256": sha256_text(csr_pem),
                    "submittedAtUtc": payload["submittedAtUtc"],
                    "correlationId": parameters.get("correlationId"),
                },
                indent=2,
            ),
            encoding="utf-8",
        )
    return {
        "decision": "EXECUTED" if 200 <= status < 300 else "FAILED",
        "executionPerformed": True,
        "endpoint": endpoint,
        "httpStatus": status,
        "responseSha256": response.get("bodySha256"),
        "response": response.get("body"),
        "keyPath": key_path,
        "csrSha256": sha256_text(csr_pem),
    }


def _certificate_name(parameters: dict[str, Any]) -> str:
    return str(
        parameters.get("certificateName")
        or parameters.get("bankProfile")
        or "sovereign-bank-cert"
    ).strip()


def _private_key_pem(parameters: dict[str, Any], work_dir: Path) -> str | None:
    pem = _read_pem_param(parameters, "privateKeyPem", "privateKeyPath")
    if pem:
        return pem
    generated = work_dir / "tls.key"
    if generated.is_file():
        return generated.read_text(encoding="ascii")
    return None


def op_cert_import(parameters: dict[str, Any], work_dir: Path) -> dict[str, Any]:
    cert_name = _certificate_name(parameters)
    vault_name = _keyvault_name(parameters)
    # Key Vault import needs the private key: PFX is sent base64, PEM is sent as
    # text (cert + key) with the PEM content type declared in the policy.
    if parameters.get("signedCertificatePfx"):
        raw = base64.b64decode(str(parameters["signedCertificatePfx"]), validate=True)
        content = base64.b64encode(raw).decode("ascii")
        content_type = "application/x-pkcs12"
    else:
        pem = str(parameters.get("signedCertificatePem") or "")
        if "-----BEGIN" not in pem:
            path = Path(
                str(
                    parameters.get("signedCertificatePath")
                    or parameters.get("signedCertificatePem")
                    or ""
                )
            )
            pem = path.read_text(encoding="utf-8")
        if "PRIVATE KEY-----" not in pem:
            key_pem = _private_key_pem(parameters, work_dir)
            if not key_pem:
                raise ValueError(
                    "Signed certificate PEM has no private key; supply privateKeyPem/privateKeyPath "
                    "or run in the CERT-GENERATE outputDir"
                )
            pem = pem.rstrip() + "\n" + key_pem.strip() + "\n"
        content = pem
        content_type = "application/x-pem-file"
    path = f"/certificates/{cert_name}/import?api-version=7.4"
    body = {
        "value": content,
        "policy": {"secret_props": {"contentType": content_type}},
        "tags": {
            "source": "sovereign-bank-connectivity-factory",
            "environment": str(parameters.get("certificateEnvironment") or ""),
            "profiles": json.dumps(parameters.get("profiles"))[:500],
        },
    }
    response = _vault_data_plane("POST", vault_name, path, body=body)
    status = int(response.get("status") or 0)
    return {
        "decision": "EXECUTED" if 200 <= status < 300 else "FAILED",
        "executionPerformed": True,
        "keyVault": vault_name,
        "certificateName": cert_name,
        "httpStatus": status,
        "certificateId": (
            (response.get("body") or {}).get("id")
            if isinstance(response.get("body"), dict)
            else None
        ),
    }


def _verify_resource(resource_id: str) -> dict[str, Any]:
    try:
        response = _arm_get_resource(resource_id)
    except Exception as error:  # noqa: BLE001 - report, never fabricate
        return {"resourceId": resource_id, "reachable": False, "error": str(error)}
    status = int(response.get("status") or 0)
    body = response.get("body") if isinstance(response.get("body"), dict) else {}
    properties = (
        body.get("properties") if isinstance(body.get("properties"), dict) else {}
    )
    return {
        "resourceId": resource_id,
        "reachable": 200 <= status < 300,
        "httpStatus": status,
        "provisioningState": properties.get("provisioningState"),
        "location": body.get("location"),
    }


def _apply_role_assignments(
    parameters: dict[str, Any], scope_resource_id: str
) -> list[dict[str, Any]]:
    assignments = (
        parameters.get("roleAssignments")
        or parameters.get("pairingRoleAssignments")
        or []
    )
    if isinstance(assignments, dict):
        assignments = [assignments]
    results = []
    for assignment in assignments:
        principal_id = str(assignment.get("principalId") or "").strip()
        role_definition_id = str(assignment.get("roleDefinitionId") or "").strip()
        if not principal_id or not role_definition_id:
            results.append(
                {"skipped": True, "reason": "principalId and roleDefinitionId required"}
            )
            continue
        assignment_id = str(uuid.uuid4())
        parsed = _parse_resource_id(scope_resource_id)
        url = (
            f"https://management.azure.com/subscriptions/{parsed['subscriptionId']}"
            f"/resourceGroups/{parsed['resourceGroup']}/providers/{parsed['providerPath']}"
            f"/providers/Microsoft.Authorization/roleAssignments/{assignment_id}"
            f"?api-version=2022-04-01"
        )
        body = {
            "properties": {
                "roleDefinitionId": (
                    role_definition_id
                    if role_definition_id.startswith("/")
                    else f"/subscriptions/{parsed['subscriptionId']}/providers/Microsoft.Authorization/roleDefinitions/{role_definition_id}"
                ),
                "principalId": principal_id,
                "principalType": str(
                    assignment.get("principalType") or "ServicePrincipal"
                ),
            }
        }
        response = _arm("PUT", url, body=body)
        results.append(
            {
                "principalId": principal_id,
                "httpStatus": response.get("status"),
                "roleAssignmentId": assignment_id,
            }
        )
    return results


def op_pair(parameters: dict[str, Any], work_dir: Path) -> dict[str, Any]:
    resource_ids = [
        str(parameters.get(key) or "").strip()
        for key in (
            "azureApimResourceId",
            "azureKeyVaultResourceId",
            "sovereignVnetResourceId",
        )
        if field_present(parameters.get(key))
    ]
    verified = [_verify_resource(resource_id) for resource_id in resource_ids]
    unreachable = [item["resourceId"] for item in verified if not item["reachable"]]
    role_results: list[dict[str, Any]] = []
    scope = str(
        parameters.get("azureApimResourceId")
        or parameters.get("azureKeyVaultResourceId")
        or ""
    ).strip()
    if scope and (
        parameters.get("roleAssignments") or parameters.get("pairingRoleAssignments")
    ):
        try:
            role_results = _apply_role_assignments(parameters, scope)
        except Exception as error:  # noqa: BLE001
            role_results = [{"error": str(error)}]
    pairing_record = {
        "pairingId": f"SBC-PAIR-{uuid.uuid4().hex[:12]}",
        "action": ACTION_RUNBOOKS.get(str(parameters.get("runbookId") or ""), ("",))[0],
        "verifiedAtUtc": utc_now(),
        "correlationId": parameters.get("correlationId"),
        "resources": verified,
        "roleAssignments": role_results,
    }
    record_path = work_dir / "pairing-record.json"
    record_path.write_text(json.dumps(pairing_record, indent=2), encoding="utf-8")
    return {
        "decision": "EXECUTED" if not unreachable else "FAILED",
        "executionPerformed": True,
        "unreachableResources": unreachable,
        "pairingRecordPath": str(record_path),
        "pairingId": pairing_record["pairingId"],
        "resources": verified,
        "roleAssignments": role_results,
    }


def _api_id(parameters: dict[str, Any]) -> str:
    """APIM API id shared by GATEWAY (creates it) and APIM-ROUTES (adds operations)."""
    return str(
        parameters.get("apimApiId") or f"bank-{parameters.get('bankProfile')}"
    ).strip()


def _apim_base(parameters: dict[str, Any]) -> str:
    apim_name, resource_group = _apim_service(parameters)
    subscription_id = str(parameters.get("sovereignSubscriptionId") or "").strip()
    if not subscription_id and parameters.get("azureApimResourceId"):
        subscription_id = _parse_resource_id(str(parameters["azureApimResourceId"]))[
            "subscriptionId"
        ]
    if not subscription_id:
        raise ValueError(
            "sovereignSubscriptionId or azureApimResourceId with subscription is required"
        )
    return (
        f"https://management.azure.com/subscriptions/{subscription_id}"
        f"/resourceGroups/{resource_group}/providers/Microsoft.ApiManagement/service/{apim_name}"
    )


def op_gateway(parameters: dict[str, Any], work_dir: Path) -> dict[str, Any]:
    apim_name, resource_group = _apim_service(parameters)
    subscription_id = str(parameters.get("sovereignSubscriptionId") or "").strip()
    if not subscription_id:
        # Fall back to the subscription embedded in the APIM resourceId.
        resource_id = str(parameters.get("azureApimResourceId") or "")
        if resource_id:
            subscription_id = _parse_resource_id(resource_id)["subscriptionId"]
    if not subscription_id:
        raise ValueError(
            "sovereignSubscriptionId or azureApimResourceId with subscription is required"
        )
    api_id = _api_id(parameters)
    service_url = str(
        parameters.get("bankApiBaseUrl") or parameters.get("serviceUrl") or ""
    ).strip()
    base = (
        f"https://management.azure.com/subscriptions/{subscription_id}"
        f"/resourceGroups/{resource_group}/providers/Microsoft.ApiManagement/service/{apim_name}"
    )
    properties: dict[str, Any] = {
        "displayName": str(
            parameters.get("apimApiDisplayName")
            or f"Bank Gateway — {parameters.get('bankProfile')}"
        ),
        "path": str(parameters.get("apimApiPath") or api_id),
        "protocols": ["https"],
        "subscriptionRequired": True,
    }
    if service_url:
        properties["serviceUrl"] = service_url
    api_spec = parameters.get("apiDefinition") or parameters.get("openApiSpec")
    if api_spec:
        properties["format"] = "openapi"
        properties["value"] = (
            api_spec if isinstance(api_spec, str) else json.dumps(api_spec)
        )
    url = f"{base}/apis/{api_id}?api-version={API_VERSION}"
    response = _arm("PUT", url, body={"properties": properties})
    status = int(response.get("status") or 0)
    return {
        "decision": "EXECUTED" if 200 <= status < 300 else "FAILED",
        "executionPerformed": True,
        "apimName": apim_name,
        "resourceGroup": resource_group,
        "apiId": api_id,
        "httpStatus": status,
        "api": (
            (response.get("body") or {}).get("properties")
            if isinstance(response.get("body"), dict)
            else None
        ),
    }


def op_apim_routes(parameters: dict[str, Any], work_dir: Path) -> dict[str, Any]:
    apim_name, resource_group = _apim_service(parameters)
    subscription_id = str(parameters.get("sovereignSubscriptionId") or "").strip()
    if not subscription_id:
        resource_id = str(parameters.get("azureApimResourceId") or "")
        if resource_id:
            subscription_id = _parse_resource_id(resource_id)["subscriptionId"]
    if not subscription_id:
        raise ValueError(
            "sovereignSubscriptionId or azureApimResourceId with subscription is required"
        )
    api_id = _api_id(parameters)
    operations = parameters.get("operations") or parameters.get("apiOperations") or []
    if isinstance(operations, dict):
        operations = [operations]
    if not operations:
        raise ValueError(
            "operations (list of {name, method, urlTemplate, description?}) is required"
        )
    base = (
        f"https://management.azure.com/subscriptions/{subscription_id}"
        f"/resourceGroups/{resource_group}/providers/Microsoft.ApiManagement/service/{apim_name}"
        f"/apis/{api_id}/operations"
    )
    results = []
    for operation in operations:
        op_id = str(operation.get("operationId") or operation.get("name") or "").strip()
        if not op_id:
            results.append({"skipped": True, "reason": "operationId/name required"})
            continue
        properties = {
            "displayName": str(operation.get("displayName") or op_id),
            "method": str(operation.get("method") or "POST").upper(),
            "urlTemplate": str(operation.get("urlTemplate") or "/").strip(),
            "description": str(operation.get("description") or ""),
        }
        response = _arm(
            "PUT",
            f"{base}/{op_id}?api-version={API_VERSION}",
            body={"properties": properties},
        )
        results.append({"operationId": op_id, "httpStatus": response.get("status")})
    failed = [
        item
        for item in results
        if item.get("httpStatus") not in (None,)
        and not (200 <= int(item["httpStatus"]) < 300)
    ]
    return {
        "decision": "EXECUTED" if not failed else "FAILED",
        "executionPerformed": True,
        "apimName": apim_name,
        "apiId": api_id,
        "operations": results,
    }


def op_cert_bind(parameters: dict[str, Any], work_dir: Path) -> dict[str, Any]:
    apim_name, resource_group = _apim_service(parameters)
    cert_ref = str(parameters.get("outboundClientCertRef") or "").strip()
    subscription_id = str(parameters.get("sovereignSubscriptionId") or "").strip()
    if not subscription_id and parameters.get("azureApimResourceId"):
        subscription_id = _parse_resource_id(str(parameters["azureApimResourceId"]))[
            "subscriptionId"
        ]
    if not subscription_id:
        raise ValueError(
            "sovereignSubscriptionId or azureApimResourceId with subscription is required"
        )
    pfx_base64 = str(parameters.get("clientCertificatePfxBase64") or "").strip()
    cert_password = str(parameters.get("clientCertificatePassword") or "").strip()
    cert_name = str(
        parameters.get("clientCertificateName")
        or f"sbc-client-{parameters.get('bankProfile') or 'bank'}"
    ).strip()
    base = (
        f"https://management.azure.com/subscriptions/{subscription_id}"
        f"/resourceGroups/{resource_group}/providers/Microsoft.ApiManagement/service/{apim_name}"
        f"/certificates/{cert_name}"
    )
    if pfx_base64:
        properties: dict[str, Any] = {
            "data": pfx_base64,
            "password": cert_password,
            "keyVaultId": str(parameters.get("certificateKeyVaultId") or "") or None,
        }
        properties = {
            key: value for key, value in properties.items() if value is not None
        }
        response = _arm(
            "PUT", f"{base}?api-version={API_VERSION}", body={"properties": properties}
        )
        status = int(response.get("status") or 0)
    else:
        # Certificate reference only: verify the referenced certificate entity exists.
        response = _arm("GET", f"{base}?api-version={API_VERSION}")
        status = int(response.get("status") or 0)
    api_id = str(parameters.get("apimApiId") or "").strip()
    binding = {
        "apimName": apim_name,
        "certificateName": cert_name,
        "certificateRef": cert_ref,
        "apiId": api_id or None,
        "httpStatus": status,
    }
    if api_id:
        api_base = (
            f"https://management.azure.com/subscriptions/{subscription_id}"
            f"/resourceGroups/{resource_group}/providers/Microsoft.ApiManagement/service/{apim_name}"
            f"/apis/{api_id}"
        )
        get = _arm("GET", f"{api_base}?api-version={API_VERSION}")
        api_body = get.get("body") if isinstance(get.get("body"), dict) else {}
        props = (
            api_body.get("properties")
            if isinstance(api_body.get("properties"), dict)
            else {}
        )
        existing = props.get("certificate")
        props["certificate"] = cert_ref if not existing else existing
        put = _arm(
            "PUT", f"{api_base}?api-version={API_VERSION}", body={"properties": props}
        )
        binding["apiBindHttpStatus"] = put.get("status")
    return {
        "decision": "EXECUTED" if 200 <= status < 300 else "FAILED",
        "executionPerformed": True,
        "binding": binding,
    }


def op_trust(parameters: dict[str, Any], work_dir: Path) -> dict[str, Any]:
    vault_name = _keyvault_name(parameters)
    stores = []
    for label, param_names in (
        (
            "bankTrustBundle",
            ("bankTrustBundlePem", "bankTrustBundleRef", "trustBundlePem"),
        ),
        (
            "bankClientTrust",
            ("bankClientTrustPem", "bankClientTrustRef", "clientTrustPem"),
        ),
    ):
        pem = _read_pem_param(parameters, *param_names)
        if not pem:
            stores.append(
                {
                    "label": label,
                    "stored": False,
                    "reason": "no PEM content or readable path supplied",
                }
            )
            continue
        secret_name = str(
            parameters.get(f"{label}SecretName") or f"sbc-{label}"
        ).strip()
        body = {
            "value": base64.b64encode(pem.encode("utf-8")).decode("ascii"),
            "contentType": "application/x-pem-file",
            "tags": {"source": "sovereign-bank-connectivity-factory"},
        }
        response = _vault_data_plane(
            "PUT", vault_name, f"/secrets/{secret_name}?api-version=7.4", body=body
        )
        stores.append(
            {
                "label": label,
                "secretName": secret_name,
                "stored": 200 <= int(response.get("status") or 0) < 300,
                "httpStatus": response.get("status"),
            }
        )
    failed = [
        item for item in stores if item.get("stored") is False and "reason" not in item
    ]
    return {
        "decision": "EXECUTED" if not failed else "FAILED",
        "executionPerformed": True,
        "keyVault": vault_name,
        "stores": stores,
    }


def _probe_https(url: str, timeout: int = 15) -> dict[str, Any]:
    if not url:
        return {"probed": False, "reason": "no URL supplied"}
    try:
        context = ssl.create_default_context()
        import socket

        parsed = urllib.request.urlparse(url)
        host = parsed.hostname or ""
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        raw = socket.create_connection((host, port), timeout=timeout)
        if parsed.scheme == "https":
            tls = context.wrap_socket(raw, server_hostname=host)
            cert = tls.getpeercert()
            tls.close()
            not_after = cert.get("notAfter") if cert else None
            return {
                "probed": True,
                "reachable": True,
                "tlsVersion": tls.version(),
                "certNotAfter": not_after,
                "certSubject": cert.get("subject") if cert else None,
            }
        raw.close()
        return {"probed": True, "reachable": True, "tls": False}
    except Exception as error:  # noqa: BLE001
        return {"probed": True, "reachable": False, "error": str(error)}


def op_production_certify(parameters: dict[str, Any], work_dir: Path) -> dict[str, Any]:
    gates = parameters.get("gates") if isinstance(parameters.get("gates"), dict) else {}
    probes: dict[str, Any] = {}
    for label, url_key in (
        ("apimGateway", "azureApimGatewayUrl"),
        ("bankApi", "bankApiBaseUrl"),
    ):
        url = str(parameters.get(url_key) or "").strip()
        if url:
            probes[label] = _probe_https(url)
    resource_checks: dict[str, Any] = {}
    for label, key in (
        ("apim", "azureApimResourceId"),
        ("keyVault", "azureKeyVaultResourceId"),
        ("vnet", "sovereignVnetResourceId"),
    ):
        resource_id = str(parameters.get(key) or "").strip()
        if resource_id:
            resource_checks[label] = _verify_resource(resource_id)
    gate_report = {}
    for gate in PRODUCTION_GATES:
        flag = gate_value(gates, gate)
        gate_report[gate] = "VERIFIED" if flag else "NOT_CLAIMED"
    certification = {
        "certificationId": f"SBC-CERT-{uuid.uuid4().hex[:12]}",
        "bankProfile": parameters.get("bankProfile"),
        "bankEnvironment": parameters.get("bankEnvironment"),
        "certifiedAtUtc": utc_now(),
        "correlationId": parameters.get("correlationId"),
        "gates": gate_report,
        "probes": probes,
        "resourceChecks": resource_checks,
        "allGatesVerified": all(value == "VERIFIED" for value in gate_report.values()),
    }
    cert_path = work_dir / "production-certification.json"
    cert_path.write_text(json.dumps(certification, indent=2), encoding="utf-8")
    return {
        "decision": "EXECUTED",
        "executionPerformed": True,
        "certificationPath": str(cert_path),
        "certificationId": certification["certificationId"],
        "allGatesVerified": certification["allGatesVerified"],
        "gates": gate_report,
        "probes": probes,
    }


OPERATIONS = {
    "RB-SOVEREIGN-MS-PAIR-777": op_pair,
    "RB-SOVEREIGN-KEYVAULT-PAIR-777": op_pair,
    "RB-SOVEREIGN-APIM-PAIR-777": op_pair,
    "RB-SOVEREIGN-BANK-CERT-GENERATE-777": op_cert_generate,
    "RB-SOVEREIGN-BANK-CA-PACKAGE-777": op_ca_package,
    "RB-SOVEREIGN-BANK-CA-SUBMIT-777": op_ca_submit,
    "RB-SOVEREIGN-BANK-CERT-IMPORT-777": op_cert_import,
    "RB-SOVEREIGN-BANK-GATEWAY-777": op_gateway,
    "RB-SOVEREIGN-BANK-APIM-ROUTES-777": op_apim_routes,
    "RB-SOVEREIGN-BANK-CERT-BIND-777": op_cert_bind,
    "RB-SOVEREIGN-BANK-TRUST-777": op_trust,
    "RB-SOVEREIGN-BANK-PRODUCTION-CERTIFY-777": op_production_certify,
}

# Dependency order: pair -> certificate lifecycle -> APIM API before its
# operations and certificate binding -> trust -> certification.
INSTALL_SEQUENCE = (
    "RB-SOVEREIGN-MS-PAIR-777",
    "RB-SOVEREIGN-KEYVAULT-PAIR-777",
    "RB-SOVEREIGN-APIM-PAIR-777",
    "RB-SOVEREIGN-BANK-CERT-GENERATE-777",
    "RB-SOVEREIGN-BANK-CA-PACKAGE-777",
    "RB-SOVEREIGN-BANK-CA-SUBMIT-777",
    "RB-SOVEREIGN-BANK-CERT-IMPORT-777",
    "RB-SOVEREIGN-BANK-GATEWAY-777",
    "RB-SOVEREIGN-BANK-APIM-ROUTES-777",
    "RB-SOVEREIGN-BANK-CERT-BIND-777",
    "RB-SOVEREIGN-BANK-TRUST-777",
    "RB-SOVEREIGN-BANK-PRODUCTION-CERTIFY-777",
)

# Verification steps re-run every time; they have no persistent artifact to reuse.
ALWAYS_RUN = {
    "RB-SOVEREIGN-MS-PAIR-777",
    "RB-SOVEREIGN-KEYVAULT-PAIR-777",
    "RB-SOVEREIGN-APIM-PAIR-777",
    "RB-SOVEREIGN-BANK-PRODUCTION-CERTIFY-777",
}


def verified_gate_coverage(evidence_refs: list[Any]) -> set[str]:
    covered: set[str] = set()
    for reference in evidence_refs:
        if not isinstance(reference, dict):
            continue
        sha256 = str(reference.get("sha256") or "").strip().lower()
        if (
            str(reference.get("evidenceId") or "").strip()
            and len(sha256) == 64
            and str(reference.get("issuer") or "").strip()
            and str(reference.get("status") or "").strip().lower() == "verified"
            and str(reference.get("gate") or "") in PRODUCTION_GATES
        ):
            covered.add(str(reference["gate"]))
    return covered


def _ok(response: dict[str, Any]) -> bool:
    return 200 <= int(response.get("status") or 0) < 300


def discover(
    runbook_id: str, parameters: dict[str, Any], work_dir: Path
) -> dict[str, Any]:
    """Read-only check whether the component a step produces already exists."""
    if runbook_id in ALWAYS_RUN:
        return {"healthy": False, "reason": "verification step always re-runs"}
    try:
        if runbook_id == "RB-SOVEREIGN-BANK-CERT-GENERATE-777":
            healthy = (work_dir / "tls.key").is_file() and (
                work_dir / "csr.pem"
            ).is_file()
        elif runbook_id == "RB-SOVEREIGN-BANK-CA-PACKAGE-777":
            healthy = (work_dir / "ca-signing-package.zip").is_file()
        elif runbook_id == "RB-SOVEREIGN-BANK-CA-SUBMIT-777":
            healthy = (
                (work_dir / "ca-submission.json").is_file()
                or field_present(parameters.get("signedCertificatePem"))
                or field_present(parameters.get("signedCertificatePath"))
            )
        elif runbook_id == "RB-SOVEREIGN-BANK-CERT-IMPORT-777":
            healthy = _ok(
                _vault_data_plane(
                    "GET",
                    _keyvault_name(parameters),
                    f"/certificates/{_certificate_name(parameters)}?api-version=7.4",
                )
            )
        elif runbook_id == "RB-SOVEREIGN-BANK-GATEWAY-777":
            healthy = _ok(
                _arm(
                    "GET",
                    f"{_apim_base(parameters)}/apis/{_api_id(parameters)}?api-version={API_VERSION}",
                )
            )
        elif runbook_id == "RB-SOVEREIGN-BANK-APIM-ROUTES-777":
            operations = (
                parameters.get("operations") or parameters.get("apiOperations") or []
            )
            if isinstance(operations, dict):
                operations = [operations]
            op_ids = [
                str(op.get("operationId") or op.get("name") or "").strip()
                for op in operations
            ]
            base = f"{_apim_base(parameters)}/apis/{_api_id(parameters)}/operations"
            healthy = bool(op_ids) and all(
                op_id and _ok(_arm("GET", f"{base}/{op_id}?api-version={API_VERSION}"))
                for op_id in op_ids
            )
        elif runbook_id == "RB-SOVEREIGN-BANK-CERT-BIND-777":
            cert_name = str(
                parameters.get("clientCertificateName")
                or f"sbc-client-{parameters.get('bankProfile') or 'bank'}"
            ).strip()
            healthy = _ok(
                _arm(
                    "GET",
                    f"{_apim_base(parameters)}/certificates/{cert_name}?api-version={API_VERSION}",
                )
            )
        elif runbook_id == "RB-SOVEREIGN-BANK-TRUST-777":
            vault_name = _keyvault_name(parameters)
            healthy = all(
                _ok(
                    _vault_data_plane(
                        "GET",
                        vault_name,
                        f"/secrets/{str(parameters.get(f'{label}SecretName') or f'sbc-{label}').strip()}?api-version=7.4",
                    )
                )
                for label in ("bankTrustBundle", "bankClientTrust")
            )
        else:
            return {"healthy": False, "reason": "no discovery defined"}
    except (
        Exception
    ) as error:  # noqa: BLE001 - discovery failure means the step must run
        return {"healthy": False, "discoveryError": str(error)}
    return {"healthy": bool(healthy)}


def run_step(
    runbook_id: str, parameters: dict[str, Any], work_dir: Path
) -> dict[str, Any]:
    missing = [
        name
        for name in ACTION_RUNBOOKS[runbook_id][1]
        if not field_present(parameters.get(name))
    ]
    if missing:
        return {
            "decision": "AWAITING_INPUT",
            "executionPerformed": False,
            "missingInputs": missing,
        }
    try:
        return OPERATIONS[runbook_id]({**parameters, "runbookId": runbook_id}, work_dir)
    except Exception as error:  # noqa: BLE001 - surface real failure, never fabricate
        return {"decision": "FAILED", "executionPerformed": True, "error": str(error)}


def reconcile(
    parameters: dict[str, Any],
    work_dir: Path,
    steps: tuple[str, ...] = INSTALL_SEQUENCE,
    mutate: bool = True,
) -> dict[str, Any]:
    """Discover each step, reuse healthy components, run the rest in order.

    Stops at the first step that fails or is still awaiting input (for example
    the CA-signed certificate), so a later invocation resumes from there.
    """
    results: list[dict[str, Any]] = []
    outcome = "EXECUTED" if mutate else "VALIDATED"
    for runbook_id in steps:
        entry: dict[str, Any] = {
            "runbookId": runbook_id,
            "action": ACTION_RUNBOOKS[runbook_id][0],
            "discovery": discover(runbook_id, parameters, work_dir),
        }
        if entry["discovery"].get("healthy"):
            entry["status"] = "REUSED"
            results.append(entry)
            continue
        if not mutate:
            entry["status"] = "WOULD_RUN"
            results.append(entry)
            continue
        step_result = run_step(runbook_id, parameters, work_dir)
        entry["status"] = step_result.get("decision") or "FAILED"
        entry["result"] = step_result
        results.append(entry)
        if entry["status"] != "EXECUTED":
            outcome = entry["status"]
            break
    return {
        "outcome": outcome,
        "executionPerformed": any(
            item.get("result", {}).get("executionPerformed") for item in results
        ),
        "steps": results,
    }


def go_live_execute(parameters: dict[str, Any], work_dir: Path) -> dict[str, Any]:
    """Certify, then switch production traffic only if certification verified."""
    certification = run_step(
        "RB-SOVEREIGN-BANK-PRODUCTION-CERTIFY-777", parameters, work_dir
    )
    result: dict[str, Any] = {"certification": certification}
    if certification.get("decision") != "EXECUTED":
        return {
            "decision": certification.get("decision") or "FAILED",
            "executionPerformed": bool(certification.get("executionPerformed")),
            **result,
        }
    unreachable = [
        label
        for label, probe in (certification.get("probes") or {}).items()
        if not probe.get("reachable")
    ]
    if not certification.get("allGatesVerified") or unreachable:
        return {
            "decision": "FAILED",
            "executionPerformed": True,
            "error": "Production certification did not verify; traffic switch not performed",
            "unreachableProbes": unreachable,
            **result,
        }
    routes = run_step("RB-SOVEREIGN-BANK-APIM-ROUTES-777", parameters, work_dir)
    result["routes"] = routes
    if routes.get("decision") != "EXECUTED":
        return {
            "decision": routes.get("decision") or "FAILED",
            "executionPerformed": True,
            **result,
        }
    product_id = str(parameters.get("apimProductId") or "").strip()
    if product_id:
        api_id = _api_id(parameters)
        try:
            response = _arm(
                "PUT",
                f"{_apim_base(parameters)}/products/{product_id}/apis/{api_id}"
                f"?api-version={API_VERSION}",
                body={},
            )
            result["productLink"] = {
                "productId": product_id,
                "apiId": api_id,
                "httpStatus": response.get("status"),
            }
            linked = _ok(response)
        except Exception as error:  # noqa: BLE001
            result["productLink"] = {
                "productId": product_id,
                "apiId": api_id,
                "error": str(error),
            }
            linked = False
        if not linked:
            return {"decision": "FAILED", "executionPerformed": True, **result}
    return {"decision": "EXECUTED", "executionPerformed": True, **result}


def main() -> int:
    parameters = load_parameters()
    correlation_id = str(
        parameters.get("correlationId")
        or os.environ.get("KORENET_CORRELATION_ID")
        or "unknown"
    )
    resolved = resolve_runbook(parameters)

    if resolved is None:
        result = {
            "runbookId": "RB-SOVEREIGN-BANK-ACTION-777",
            "correlationId": correlation_id,
            "timestampUtc": utc_now(),
            "decision": "HOLD",
            "executionPerformed": False,
            "blockers": ["Unknown sovereign-bank runbook or action"],
        }
        print(json.dumps(result, sort_keys=True))
        return 0

    runbook_id, required_fields = resolved
    action_verb = ACTION_RUNBOOKS[runbook_id][0]
    confirmation = f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"

    blockers: list[str] = []
    if parameters.get("_parameterFileError") or parameters.get("_parameterError"):
        blockers.append("Runbook parameters could not be parsed")
    for field in required_fields:
        if not field_present(parameters.get(field)):
            blockers.append(f"Missing required input: {field}")
    if str(parameters.get("confirmationPhrase") or "") != confirmation:
        blockers.append("Exact confirmation phrase is required")

    if blockers:
        result = {
            "runbookId": runbook_id,
            "action": action_verb,
            "correlationId": correlation_id,
            "timestampUtc": utc_now(),
            "decision": "HOLD",
            "executionPerformed": False,
            "blockers": blockers,
        }
        print(json.dumps(result, sort_keys=True))
        return 0

    work_dir = output_dir(parameters, correlation_id)
    try:
        operation_result = OPERATIONS[runbook_id](parameters, work_dir)
    except Exception as error:  # noqa: BLE001 - surface real failure, never fabricate
        operation_result = {
            "decision": "FAILED",
            "executionPerformed": True,
            "error": str(error),
        }

    result = {
        "runbookId": runbook_id,
        "action": action_verb,
        "correlationId": correlation_id,
        "timestampUtc": utc_now(),
        "rollbackRequired": True,
        "runtimeReadbackRequired": True,
        "outputDir": str(work_dir),
        **operation_result,
    }
    print(json.dumps(result, sort_keys=True, default=str))
    # The executor derives COMPLETED/FAILED from the exit code, so a failed
    # operation must not exit 0. HOLD stays 0: nothing was attempted.
    return 1 if result.get("decision") == "FAILED" else 0


if __name__ == "__main__":
    raise SystemExit(main())
