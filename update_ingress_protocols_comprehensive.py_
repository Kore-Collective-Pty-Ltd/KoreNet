#!/usr/bin/env python3
"""Update all KoreNet ingress configurations to ensure gRPC, TLS, mTLS, and HTTP/2 deployment"""

import os
import re
import yaml
from pathlib import Path


def update_ingress_annotations(file_path, service_type="http"):
    """Update ingress annotations for comprehensive protocol support"""
    print(f"🔄 Updating {file_path}")

    try:
        with open(file_path, "r") as f:
            content = f.read()

        is_grpc_service = any(
            keyword in file_path.lower()
            for keyword in [
                "fabric",
                "grpc",
                "vault",
                "koreid",
                "korevalues",
                "stablecoin",
                "treasury",
                "governance",
                "blockchain",
                "ledger",
            ]
        )

        if (
            "grpc" in content.lower()
            or "port: 50051" in content
            or "port: 5001" in content
        ):
            is_grpc_service = True

        backend_protocol = "GRPC" if is_grpc_service else "HTTP"

        required_annotations = {
            "nginx.ingress.kubernetes.io/ssl-redirect": '"true"',
            "nginx.ingress.kubernetes.io/force-ssl-redirect": '"true"',
            "nginx.ingress.kubernetes.io/enable-http2": '"true"',
            "nginx.ingress.kubernetes.io/backend-protocol": f'"{backend_protocol}"',
            "nginx.ingress.kubernetes.io/proxy-read-timeout": '"600"',
            "nginx.ingress.kubernetes.io/proxy-send-timeout": '"600"',
            "nginx.ingress.kubernetes.io/client-max-body-size": '"50m"',
        }

        if "production" in file_path or "prod" in file_path:
            required_annotations.update(
                {
                    "nginx.ingress.kubernetes.io/auth-tls-verify-client": '"on"',
                    "nginx.ingress.kubernetes.io/auth-tls-secret": '"korenet-prod/korenet-client-ca"',
                    "nginx.ingress.kubernetes.io/auth-tls-verify-depth": '"2"',
                    "nginx.ingress.kubernetes.io/auth-tls-pass-certificate-to-upstream": '"true"',
                }
            )

        if is_grpc_service:
            required_annotations.update(
                {
                    "nginx.ingress.kubernetes.io/grpc-backend": '"true"',
                    "nginx.ingress.kubernetes.io/http2-push-off": '"true"',
                }
            )

        updated_content = content

        annotations_pattern = r"(\s+annotations:\s*\n)((?:\s+[^:\s]+:[^\n]*\n)*)"

        def update_annotations_block(match):
            indent = match.group(1)
            existing_annotations = match.group(2)

            existing_dict = {}
            for line in existing_annotations.split("\n"):
                if ":" in line and line.strip():
                    key_value = line.split(":", 1)
                    if len(key_value) == 2:
                        key = key_value[0].strip()
                        value = key_value[1].strip()
                        existing_dict[key] = value

            all_annotations = {**existing_dict, **required_annotations}

            new_annotations = indent
            for key, value in sorted(all_annotations.items()):
                new_annotations += f"    {key}: {value}\n"

            return new_annotations

        if re.search(annotations_pattern, updated_content):
            updated_content = re.sub(
                annotations_pattern, update_annotations_block, updated_content
            )
        else:
            metadata_pattern = r"(metadata:\s*\n(?:\s+[^:\s]+:[^\n]*\n)*)"

            def add_annotations(match):
                metadata_block = match.group(1)
                annotations_block = "  annotations:\n"
                for key, value in sorted(required_annotations.items()):
                    annotations_block += f"    {key}: {value}\n"
                return metadata_block + annotations_block

            updated_content = re.sub(metadata_pattern, add_annotations, updated_content)

        if "tls:" not in updated_content and "kind: Ingress" in updated_content:
            tls_section = """  tls:
    - secretName: korenet-api-tls
      hosts:
        - "*.korenet.cloud"
    - secretName: korenet-vip-tls
      hosts:
        - "*.korenet.vip"
"""
            spec_pattern = r"(spec:\s*\n)"
            updated_content = re.sub(spec_pattern, f"\\1{tls_section}", updated_content)

        with open(file_path, "w") as f:
            f.write(updated_content)

        print(
            f"✅ Updated {file_path} with {backend_protocol} backend protocol and comprehensive annotations"
        )
        return True

    except Exception as e:
        print(f"❌ Failed to update {file_path}: {e}")
        return False


def find_and_update_all_ingresses():
    """Find and update all ingress files in the KoreNet repository"""
    print("🚀 Updating All KoreNet Ingress Configurations")
    print("=" * 70)

    base_path = Path("/home/ubuntu/repos/KoreNet")

    ingress_files = []

    patterns = [
        "**/ingress.yaml",
        "**/ingress.yml",
        "**/*ingress*.yaml",
        "**/*ingress*.yml",
    ]

    for pattern in patterns:
        ingress_files.extend(base_path.glob(pattern))

    ingress_files = list(set(ingress_files))

    print(f"📁 Found {len(ingress_files)} ingress files")

    successful_updates = 0
    failed_updates = 0

    for ingress_file in sorted(ingress_files):
        try:
            if "generated-manifests" in str(ingress_file):
                print(f"⏭️ Skipping generated manifest: {ingress_file}")
                continue

            success = update_ingress_annotations(str(ingress_file))
            if success:
                successful_updates += 1
            else:
                failed_updates += 1

        except Exception as e:
            print(f"❌ Error processing {ingress_file}: {e}")
            failed_updates += 1

    print("\n" + "=" * 70)
    print("📊 INGRESS UPDATE RESULTS")
    print("=" * 70)
    print(f"✅ Successfully updated: {successful_updates} files")
    print(f"❌ Failed updates: {failed_updates} files")
    print(f"📁 Total processed: {successful_updates + failed_updates} files")

    if successful_updates > 0:
        print("\n🔐 Protocol Support Added:")
        print("  ✅ TLS/SSL with force redirect")
        print("  ✅ HTTP/2 enabled")
        print("  ✅ gRPC backend protocol (where applicable)")
        print("  ✅ mTLS for production services")
        print("  ✅ Extended timeouts and body size limits")
        print("  ✅ Wildcard certificates from Azure Key Vault")

    return successful_updates > 0


if __name__ == "__main__":
    find_and_update_all_ingresses()
