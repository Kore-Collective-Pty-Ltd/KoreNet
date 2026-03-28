#!/usr/bin/env python3

import subprocess
import concurrent.futures
import json
import os
import sys
from datetime import datetime


def log_message(message):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")
    print(f"{timestamp} {message}")


def authenticate_acr():
    """Authenticate with Azure Container Registry"""
    try:
        log_message("Authenticating with Azure Container Registry...")
        result = subprocess.run(
            ["az", "acr", "login", "--name", "korenetsacr"],
            capture_output=True,
            text=True,
            check=True,
        )
        log_message("ACR authentication successful")
        return True
    except subprocess.CalledProcessError as e:
        log_message(f"ACR authentication failed: {e.stderr}")
        return False


def get_existing_tags(service_name):
    """Get existing tags for a service in the registry"""
    try:
        result = subprocess.run(
            [
                "az",
                "acr",
                "repository",
                "show-tags",
                "--name",
                "korenetsacr",
                "--repository",
                service_name,
                "--output",
                "json",
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        tags = json.loads(result.stdout)
        return tags
    except subprocess.CalledProcessError:
        return []


def retag_image(service_name, source_tag, target_tag="77777.7.7"):
    """Retag an existing image to the target version"""
    try:
        source_image = f"korenetsacr.azurecr.io/{service_name}:{source_tag}"
        target_image = f"korenetsacr.azurecr.io/{service_name}:{target_tag}"

        log_message(f"Pulling {source_image}...")
        pull_result = subprocess.run(
            ["docker", "pull", source_image],
            capture_output=True,
            text=True,
            timeout=300,
        )

        if pull_result.returncode != 0:
            log_message(f"Failed to pull {source_image}: {pull_result.stderr}")
            return {
                "service": service_name,
                "status": "pull_failed",
                "error": pull_result.stderr,
            }

        log_message(f"Tagging {source_image} as {target_image}...")
        tag_result = subprocess.run(
            ["docker", "tag", source_image, target_image],
            capture_output=True,
            text=True,
        )

        if tag_result.returncode != 0:
            log_message(f"Failed to tag {service_name}: {tag_result.stderr}")
            return {
                "service": service_name,
                "status": "tag_failed",
                "error": tag_result.stderr,
            }

        log_message(f"Pushing {target_image}...")
        push_result = subprocess.run(
            ["docker", "push", target_image],
            capture_output=True,
            text=True,
            timeout=300,
        )

        if push_result.returncode != 0:
            log_message(f"Failed to push {target_image}: {push_result.stderr}")
            return {
                "service": service_name,
                "status": "push_failed",
                "error": push_result.stderr,
            }

        log_message(
            f"Successfully retagged {service_name} from {source_tag} to {target_tag}"
        )
        return {"service": service_name, "status": "retagged", "source_tag": source_tag}

    except subprocess.TimeoutExpired:
        log_message(f"Timeout retagging {service_name}")
        return {"service": service_name, "status": "timeout"}
    except Exception as e:
        log_message(f"Error retagging {service_name}: {str(e)}")
        return {"service": service_name, "status": "error", "error": str(e)}


def get_dockerfile_path(service_name):
    """Get the appropriate Dockerfile path for a service"""

    dockerfile_mappings = {
        "korenet-api": "KoreNet.API/Dockerfile",
        "korevault-api": "KoreVault.API/Dockerfile",
        "korevault-master": "KoreVault.Master/Dockerfile",
        "korevault-services": "KoreVault.Services/Dockerfile",
        "korevault": "KoreVault.Master/Dockerfile",
        "fabric-data": "Fabric.Data/Dockerfile",
        "common-fabric": "Common.Fabric/Dockerfile",
        "bitcoin-service": "BitcoinService.Module/Dockerfile",
        "bitcoin-node": "BitcoinService.Module/Dockerfile",
        "cryptohost-service": "CryptoHostService.Module/Dockerfile",
        "koredoctor": "KoreDoctor.Module/Dockerfile",
        "koreid": "KoreID.Module/Dockerfile",
        "korebridge": "KoreBridge.Module/Dockerfile",
        "koreoracle": "KoreOracle.Module/Dockerfile",
        "korepulse": "KorePulse.Module/Dockerfile",
        "korerouter": "KoreRouter.Module/Dockerfile",
        "korevalues": "KoreValues.Module/Dockerfile",
        "korevaultdao": "KoreVaultDAO.Module/Dockerfile",
        "lick": "LICK.Module/Dockerfile",
        "morrison": "Morrison.Module/Dockerfile",
        "stablecoin": "Stablecoin.Module/Dockerfile",
        "stripehook": "KoreNet.StripeWebhook/Dockerfile",
        "globalmesh-dashboard": "GlobalMesh.Dashboard/Dockerfile",
        "koresettlement": "KoreSettlement.Module/Dockerfile",
        "paylockx-backend": "PayLockX.Backend/Dockerfile",
        "paylockx-frontend": "PayLockX.Frontend/Dockerfile",
        "vip-vault-api": "VIPVault.API/Dockerfile",
        "sentinel-api": "Sentinel.API/Dockerfile",
        "sentinel": "Sentinel.API/Dockerfile",
        "watchdog": "Watchdog.Module/Dockerfile",
        "mesh": "Mesh.Module/Dockerfile",
        "vale": "Vale.Module/Dockerfile",
        "quest": "Quest.Module/Dockerfile",
        "postgres": "PostgreSQL.Module/Dockerfile",
        "korechain": "KoreChain.Module/Dockerfile",
        "koreconx": "KoreConX.Module/Dockerfile",
        "korebank": "KoreBank.Module/Dockerfile",
        "controlcenter-backend": "ControlCenter.Backend/Dockerfile",
        "controlcenter": "ControlCenter.Module/Dockerfile",
        "crypto": "Crypto.Module/Dockerfile",
        "charts": "KoreNet.API/Dockerfile",
        "security": "KoreNet.API/Dockerfile",
        "compliance": "KoreNet.API/Dockerfile",
        "koretunnel": "KoreNet.API/Dockerfile",
        "flashloan": "KoreNet.API/Dockerfile",
        "flashloans": "KoreNet.API/Dockerfile",
        "flashmint": "KoreNet.API/Dockerfile",
        "unify": "KoreNet.API/Dockerfile",
        "isdo": "KoreNet.API/Dockerfile",
        "keymanager": "KoreNet.API/Dockerfile",
        "smartcontract": "KoreNet.API/Dockerfile",
        "governance": "KoreNet.API/Dockerfile",
        "docs": "KoreNet.API/Dockerfile",
        "atomicswap": "KoreNet.API/Dockerfile",
        "benjii": "KoreNet.API/Dockerfile",
        "treasury": "KoreNet.API/Dockerfile",
        "korehq": "KoreNet.API/Dockerfile",
    }

    if service_name in dockerfile_mappings:
        return dockerfile_mappings[service_name]
    else:
        alt_dockerfiles = [
            f"{service_name.replace('-', '.').title()}/Dockerfile",
            f"{service_name.replace('-', '.').title()}.Module/Dockerfile",
            f"Infrastructure/helm/korenet-umbrella/charts/{service_name}/Dockerfile",
            f"modules/{service_name}/Dockerfile",
            f"src/{service_name}/Dockerfile",
        ]

        for dockerfile in alt_dockerfiles:
            if os.path.exists(dockerfile):
                return dockerfile

        return "KoreNet.API/Dockerfile"


def build_and_push_service(service_name):
    """Build and push a single service"""
    try:
        log_message(f"Starting build for {service_name}")

        dockerfile_path = get_dockerfile_path(service_name)
        image_name = f"korenetsacr.azurecr.io/{service_name}:77777.7.7"

        if not os.path.exists(dockerfile_path):
            log_message(
                f"Warning: Dockerfile not found at {dockerfile_path} for {service_name}, using KoreNet.API/Dockerfile"
            )
            dockerfile_path = "KoreNet.API/Dockerfile"

        build_cmd = [
            "docker",
            "build",
            "-t",
            image_name,
            "-f",
            dockerfile_path,
            ".",
            "--no-cache",
            "--build-arg",
            "ASPNETCORE_ENVIRONMENT=Production",
            "--build-arg",
            "BLOCKCHAIN_MODE=PRODUCTION",
        ]

        log_message(f"Building {service_name} with command: {' '.join(build_cmd)}")
        build_result = subprocess.run(
            build_cmd, capture_output=True, text=True, timeout=1800
        )

        if build_result.returncode != 0:
            log_message(f"Build failed for {service_name}: {build_result.stderr}")
            return {
                "service": service_name,
                "status": "build_failed",
                "error": build_result.stderr,
            }

        log_message(f"Build successful for {service_name}, pushing to registry...")

        push_cmd = ["docker", "push", image_name]
        push_result = subprocess.run(
            push_cmd, capture_output=True, text=True, timeout=600
        )

        if push_result.returncode != 0:
            log_message(f"Push failed for {service_name}: {push_result.stderr}")
            return {
                "service": service_name,
                "status": "push_failed",
                "error": push_result.stderr,
            }

        log_message(f"Successfully built and pushed {service_name}")
        return {"service": service_name, "status": "built"}

    except subprocess.TimeoutExpired:
        log_message(f"Timeout building {service_name}")
        return {"service": service_name, "status": "timeout"}
    except Exception as e:
        log_message(f"Error building {service_name}: {str(e)}")
        return {"service": service_name, "status": "error", "error": str(e)}


def process_service(service_name):
    """Process a single service - retag if possible, build if necessary"""
    try:
        log_message(f"Processing {service_name}...")

        existing_tags = get_existing_tags(service_name)

        if "77777.7.7" in existing_tags:
            log_message(f"Service {service_name} already has 77777.7.7 tag, skipping")
            return {"service": service_name, "status": "already_exists"}

        if "77777.7.7" in existing_tags:
            log_message(f"Found 77777.7.7 tag for {service_name}, retagging to 77777.7.7")
            return retag_image(service_name, "77777.7.7")

        timestamp_tags = [
            tag for tag in existing_tags if tag.isdigit() and len(tag) == 10
        ]
        if timestamp_tags:
            latest_timestamp = max(timestamp_tags)
            log_message(
                f"Found timestamp tag {latest_timestamp} for {service_name}, retagging to 77777.7.7"
            )
            return retag_image(service_name, latest_timestamp)

        if existing_tags:
            latest_tag = existing_tags[0]
            log_message(
                f"Found tag {latest_tag} for {service_name}, retagging to 77777.7.7"
            )
            return retag_image(service_name, latest_tag)

        log_message(
            f"No existing images found for {service_name}, building from scratch"
        )
        return build_and_push_service(service_name)

    except Exception as e:
        log_message(f"Error processing {service_name}: {str(e)}")
        return {"service": service_name, "status": "error", "error": str(e)}


def main():
    services_raw = """
    controlcenter-backend, crypto, cryptohost-service, docs, flashloan, flashloans, flashmint, 
    globalmesh-dashboard, isdo, keymanager, korebridge, korechain, koreconx, koredoctor, korehq, 
    koreid, atomicswap, benjii, charts, controlcenter, fabric-data, korebridge, koreid, korepulse, 
    korepulse, koresettlement, korevalues, lick, lick, morrison, sentinel, stablecoin, stablecoin, 
    treasury, bitcoin-node, governance, keymanager, keymanager, korebridge, korebridge, koredoctor, 
    koredoctor, koreid, koreid, koreoracle, koreoracle, korepulse, korepulse, korerouter, korevalues, 
    korevalues, korevault-api, korevault-master, lick, morrison, morrison, stablecoin, stablecoin, 
    stripehook, treasury, koreoracle, koreoracle, korepulse, korerouter, koresettlement, korevalues, 
    korevault-api, korevault-master, korevault, korevault-services, lick, mesh, morrison, 
    paylockx-backend, paylockx-frontend, postgres, quest, sentinel-api, stablecoin, treasury, 
    treasury, vale, vip-vault-api, watchdog, korebank
    """

    services_list = [
        s.strip() for s in services_raw.replace("\n", "").split(",") if s.strip()
    ]
    unique_services = list(set(services_list))
    unique_services.sort()

    log_message(f"Found {len(unique_services)} unique services to process:")
    for service in unique_services:
        log_message(f"  - {service}")

    if not authenticate_acr():
        log_message("Failed to authenticate with ACR, exiting")
        sys.exit(1)

    log_message(f"Starting parallel processing of {len(unique_services)} services...")

    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        future_to_service = {
            executor.submit(process_service, service): service
            for service in unique_services
        }

        for future in concurrent.futures.as_completed(future_to_service):
            service = future_to_service[future]
            try:
                result = future.result()
                results.append(result)
                log_message(f"Completed {service}: {result['status']}")
            except Exception as exc:
                log_message(f"Service {service} generated an exception: {exc}")
                results.append(
                    {"service": service, "status": "exception", "error": str(exc)}
                )

    log_message("=== PROCESSING SUMMARY ===")
    successful = [
        r for r in results if r["status"] in ["retagged", "built", "already_exists"]
    ]
    failed = [
        r for r in results if r["status"] not in ["retagged", "built", "already_exists"]
    ]

    log_message(f"Successful operations: {len(successful)}")
    for result in successful:
        status_msg = result["status"]
        if result["status"] == "retagged":
            status_msg = f"retagged from {result.get('source_tag', 'unknown')}"
        log_message(f"  ✓ {result['service']} ({status_msg})")

    log_message(f"Failed operations: {len(failed)}")
    for result in failed:
        log_message(f"  ✗ {result['service']} ({result['status']})")
        if "error" in result:
            log_message(f"    Error: {result['error'][:200]}...")

    log_message(f"Total: {len(results)} services processed")

    if failed:
        log_message("Some operations failed. Check the logs above for details.")
        sys.exit(1)
    else:
        log_message("All services processed successfully!")


if __name__ == "__main__":
    main()
